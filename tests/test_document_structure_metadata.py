"""Page-provenanced heading and table metadata for retrieval, no API calls."""
import types
import pytest
import numpy as np
import pdf_chat_app_v44 as app
from pdfchat_chunking import split_document_with_metadata,metadata_search_text


def structured_document():
    header='| Yıl | Gelir |\n| --- | --- |'
    rows='\n'.join(f'| {1970+i} | {500+i} |' for i in range(50))
    return ('--- Sayfa 1 ---\n# İklim Raporu\n\nGenel giriş ve yöntem.\f'
            '--- Sayfa 2 ---\n## Bölgesel Ölçümler\n\n'+header+'\n'+rows+'\f'
            '--- Sayfa 3 ---\n# Sonuçlar\n\nUzun dönem sonuçlarının değerlendirilmesi.'),header


def test_headings_and_tables_keep_physical_page_provenance():
    text,header=structured_document();chunks,pages,meta=split_document_with_metadata(text)
    table_parts=[(chunk,m) for chunk,p,m in zip(chunks,pages,meta) if p==1 and m['table_header']]
    assert len(table_parts)>2
    assert all(m['table_header']==header for _,m in table_parts)
    assert all(m['headings']==((1,1,'İklim Raporu'),(2,2,'Bölgesel Ölçümler')) for _,m in table_parts)
    assert any(header not in chunk for chunk,_ in table_parts)
    last=next(m for p,m in zip(pages,meta) if p==2)
    assert last['headings']==((1,3,'Sonuçlar'),) and last['table_header']==''
    assert all(len(chunk.encode('utf-8'))<=480 for chunk in chunks)


def test_heading_plus_paragraph_without_blank_line_and_empty_page():
    text='--- Sayfa 1 ---\n# Başlık\nParagraf içeriği\f--- Sayfa 2 ---\n\f--- Sayfa 3 ---\nDevam metni'
    chunks,pages,metadata=split_document_with_metadata(text)
    i=next(i for i,c in enumerate(chunks) if 'Devam metni' in c)
    assert pages[i]==2 and metadata[i]['headings']==((1,1,'Başlık'),)
    assert '[boş sayfa]' in chunks and len(chunks)==len(pages)==len(metadata)


def test_heading_and_table_provenance_reaches_retrieval_without_faking_page():
    text,header=structured_document();chunks,pages,metadata=split_document_with_metadata(text)
    selected=next(i for i,(c,m) in enumerate(zip(chunks,metadata))
                  if m['table_header'] and header not in c)
    class BM:
        _chunks=chunks;_page_map=pages;_chunk_metadata=metadata
        def get_top_chunks(self,query,top_k):return [(selected,1,2.,chunks[selected])]
    bm=BM();engine=app.ChatEngine('ollama','','model')
    result=engine._bm25_smart_context('Gelir ne kadar?',2000,bm)
    assert '--- Sayfa 2 ---' in result
    assert 'Bölüm başlığı [Sayfa 1]: İklim Raporu' in result
    assert 'Bölüm başlığı [Sayfa 2]: Bölgesel Ölçümler' in result
    assert 'sütun başlığı' in result and header in result
    assert app._validate_context_sources([1,2],result,3)==([1,2],'')
    assert 'gelir' in metadata_search_text(metadata[selected]).lower()


def test_fake_or_wrong_page_metadata_is_never_attached():
    text='orijinal içerik'
    idx=types.SimpleNamespace(_chunks=[text],_page_map=[0],
                              _chunk_metadata=[{'headings':((1,3,'Gizli başlık'),),'table_header':''}])
    assert app._evidence_chunk(idx,0,1,text,1000)==text
    assert app._evidence_chunk(idx,1,0,text,1000)==text
    assert app._evidence_chunk(idx,0,0,'farklı içerik',1000)=='farklı içerik'


def test_metadata_survives_bm25_cache_roundtrip(monkeypatch,tmp_path):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    stem=app.TurkishLemmatizer();assert stem._ensure_loaded()
    index=app.BM25PageIndex(stem);text,_=structured_document();index.build(text)
    assert len(index._chunks)==len(index._page_map)==len(index._chunk_metadata)
    meta=index._chunk_metadata
    serialized=app._serialize_index(index,'bm25')
    restored=app._deserialize_index(serialized,'bm25',stem)
    assert restored is not None and restored._chunk_metadata==meta
    serialized['_chunk_metadata']=[]
    assert app._deserialize_index(serialized,'bm25',stem) is None


def test_metadata_survives_semantic_cache_roundtrip(monkeypatch):
    if not app.SEMANTIC_SEARCH_AVAILABLE: pytest.skip('FastEmbed yok')
    text,_=structured_document();chunks,pages,metadata=split_document_with_metadata(text)
    index=app.SemanticIndex.__new__(app.SemanticIndex)
    index._chunks=chunks;index._page_map=pages;index._chunk_metadata=metadata
    index.embeddings=np.zeros((len(chunks),384),dtype=np.float32)
    index._cache_signature='a'*64;index._cache_dimension=384
    def init(self):
        self._cache_signature='a'*64;self._cache_dimension=384
        self.model=object();self._faiss_index=None;self._faiss_norm=False
    monkeypatch.setattr(app.SemanticIndex,'__init__',init)
    monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)
    restored=app._deserialize_index(app._serialize_index(index,'semantic'),'semantic')
    assert restored is not None and restored._chunk_metadata==metadata


def test_metadata_cache_validation_rejects_missing_or_bad_values():
    assert not app._valid_chunk_metadata(None,1)
    assert not app._valid_chunk_metadata([None],1)
    assert not app._valid_chunk_metadata([{'headings':None}],1)
    assert not app._valid_chunk_metadata([{'headings':[(1,'1','title')]}],1)
    assert not app._valid_chunk_metadata([{'table_header':'x'*801}],1)
    assert app._valid_chunk_metadata([{'headings':((1,1,'title'),),'table_header':''}],1)


def test_bm25_search_uses_heading_and_table_metadata():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    text,header=structured_document()
    class Stem:
        is_active=False
        def get_stem(self,w): return w.lower()
    idx=app.BM25PageIndex(Stem());idx.build(text)
    matches=idx.get_top_chunks('gelir',100)
    assert any(header not in chunk and idx._chunk_metadata[i]['table_header']==header
               for i,_,_,chunk in matches)
    hits=idx.get_top_chunks('iklim',100)
    assert any(page==1 and 'İklim Raporu' not in chunk for _,page,_,chunk in hits)


def test_hybrid_semantic_only_and_deduplication_show_correct_metadata():
    text,header=structured_document();chunks,pages,metadata=split_document_with_metadata(text)
    selected=next(i for i,(c,m) in enumerate(zip(chunks,metadata)) if m['table_header'] and header not in c)
    class Indices:
        _chunks=chunks;_page_map=pages;_chunk_metadata=metadata
        def __init__(self,active):self.active=active
        def get_top_chunks(self,q,top_k):return [(selected,1,2.,chunks[selected])] if self.active else []
        def search_detailed(self,q,top_k):return [(selected,1,.7,chunks[selected])] if self.active else []
    eng=app.ChatEngine('ollama','','model')
    only_semantic=eng._hybrid_smart_context('Gelir ne kadar?',2000,Indices(False),Indices(True))
    both=eng._hybrid_smart_context('Gelir ne kadar?',2000,Indices(True),Indices(True))
    for context in (only_semantic,both):
        assert 'Bölüm başlığı [Sayfa 1]: İklim Raporu' in context
        assert header in context and 1 <= context.count('sütun başlığı') <= 2
        assert len(context)<=2000
    assert only_semantic.count('sütun başlığı') == both.count('sütun başlığı')


def test_no_guessing_table_header_from_previous_page():
    text='--- Sayfa 1 ---\n| Ad | Sayı |\n| --- | --- |\n| A | 1 |\f--- Sayfa 2 ---\n| B | 2 |\n| C | 3 |'
    chunks,pages,metadata=split_document_with_metadata(text)
    assert any(m['table_header'] for m,p in zip(metadata,pages) if p==0)
    assert all(not m['table_header'] for m,p in zip(metadata,pages) if p==1)


def test_plain_text_without_metadata_has_no_added_labels():
    text='--- Sayfa 1 ---\nNormal, başlıksız paragraf. İçeriği belgede geçtiği gibidir.'
    chunks,pages,metadata=split_document_with_metadata(text)
    index=types.SimpleNamespace(_chunks=chunks,_page_map=pages,_chunk_metadata=metadata)
    assert app._evidence_chunk(index,0,0,chunks[0],1000)==chunks[0].split('\n[...]')[0]


def test_all_heading_levels_kept_if_the_budget_allows():
    text='--- Sayfa 1 ---\n# Ana\n\n## Alt\n\n### Üçüncü\n\n#### Dördüncü\n\nGörünür paragraf.'
    chunks,pages,metadata=split_document_with_metadata(text)
    i=next(i for i,c in enumerate(chunks) if 'Görünür paragraf' in c and not c.startswith('#'))
    idx=types.SimpleNamespace(_chunks=chunks,_page_map=pages,_chunk_metadata=metadata)
    result=app._evidence_chunk(idx,i,0,chunks[i],2000)
    assert all(f': {name}' in result for name in ('Ana','Alt','Üçüncü','Dördüncü'))


def test_restore_heading_only_from_unique_complete_raw_line():
    from pdfchat_full_summary import annotate_exact_headings
    raw='Başlangıç paragrafı\nKesin Başlık\nGövde metni\nTekrar\nTekrar\nSatır içi bir ifade ve uzun başlık\n'
    out,count=annotate_exact_headings(raw,[(2,'Kesin Başlık'),(1,'Tekrar'),(3,'uzun başlık'),(2,'Yok')])
    assert count==1 and '\n## Kesin Başlık\n' in out
    assert out.replace('## ','',1)==raw
    assert '\n# Tekrar' not in out and '### uzun başlık' not in out


def test_retrieval_selects_globally_before_grouping_pages():
    ranked=[(0,'ilk kanıt '+('a'*480)),(1,'ÖNEMLİ HEDEF '+('b'*180)),
            (0,'düşük puan '+('c'*480)),(0,'daha düşük '+('d'*480))]
    context=app._select_ranked_evidence(ranked,1300)
    assert 'ÖNEMLİ HEDEF' in context and '--- Sayfa 2 ---' in context
    assert len(context)<=int(1300*.95)


def test_ranked_selection_accounts_for_page_markers_and_oversized_candidate():
    assert app._select_ranked_evidence([(0,'a'*500)],5) is None
    context=app._select_ranked_evidence([(0,'a'*2000),(1,'b'*10)],500)
    assert len(context)<=int(500*.95) and '--- Sayfa 1 ---' in context


def test_recovered_heading_does_not_replace_raw_content():
    from pdfchat_full_summary import annotate_exact_headings
    raw='Satır 1\nBir Bölüm\nSatır 2\n';out,_=annotate_exact_headings(raw,[(2,'Bir Bölüm')])
    chunks,pages,meta=split_document_with_metadata('--- Sayfa 4 ---\n'+out)
    i=next(i for i,c in enumerate(chunks) if 'Satır 2' in c)
    # Given a single isolated page this splitter counts from physical page 1;
    # in the application all pages are supplied together.
    assert meta[i]['headings']==((2,1,'Bir Bölüm'),)
    assert out.replace('## ','',1)==raw


def test_only_verified_same_page_neighbor_with_same_heading_is_included():
    first='Metafor örneği.\n[...]Pascal düşüncesi'
    second='Pascal düşüncesi burada açıklanıyor.'
    idx=types.SimpleNamespace(_chunks=[first,second],_page_map=[0,0],
            _chunk_metadata=[{'headings':((1,1,'Bölüm'),)}, {'headings':((1,1,'Bölüm'),)}])
    assert app._verified_next_chunk(idx,0,0,first)==(1,second)
    idx._page_map[1]=1
    assert app._verified_next_chunk(idx,0,0,first) is None
    idx._page_map[1]=0;idx._chunk_metadata[1]={'headings':((1,1,'Başka'),)}
    assert app._verified_next_chunk(idx,0,0,first) is None
    idx._chunk_metadata[1]=idx._chunk_metadata[0];idx._chunks[1]='başka metin'
    assert app._verified_next_chunk(idx,0,0,first) is None


def test_neighbor_continuation_in_hybrid_and_bm25_only_context():
    first='Rüzgardaki kamış betimlemesi.\n[...]Pascal düşüncesi'
    second='Pascal düşüncesi insanın ikiliğini vurgular.'
    class I:
        _chunks=[first,second];_page_map=[0,0];_chunk_metadata=[{},{}]
        def get_top_chunks(self,q,top_k):return [(0,0,1.,first)]
        def search_detailed(self,q,top_k):return [(0,0,.8,first)]
    e=app.ChatEngine('ollama','','model')
    assert second in e._hybrid_smart_context('kamış',2000,I(),I())
    assert second in e._bm25_smart_context('kamış',2000,I())


def test_preparation_recovers_exact_heading_when_raw_page_is_safer(monkeypatch,tmp_path):
    import merged_auxiliary_modules as aux
    from types import SimpleNamespace
    path=tmp_path/'test.pdf';path.write_bytes(b'test')
    paragraph='Bu sayfadaki veriler ve açıklamalar belgenin çeşitli yönlerini yansıtmaktadır. '*4
    raw='--- Sayfa 1 ---\nGerçek Başlık\n'+paragraph+'Ek kayıp kelime.'
    heading=SimpleNamespace(type='heading',page=1,level=2,text='Gerçek Başlık',
                            to_markdown=lambda:'## Gerçek Başlık')
    body=SimpleNamespace(type='paragraph',page=1,to_markdown=lambda:paragraph)
    doc=SimpleNamespace(elements=[heading,body])
    monkeypatch.setattr(aux,'PYDANTIC_AVAILABLE',True)
    monkeypatch.setattr(aux,'load_document_cache',lambda *args:None)
    monkeypatch.setattr(aux,'save_document_cache',lambda *args:None)
    monkeypatch.setattr(aux,'parse_pdf_with_font_info',lambda **kwargs:doc)
    text=app.App._prepare_structured_pdf_text(str(path),raw,1)
    assert '## Gerçek Başlık' in text and 'Ek kayıp kelime.' in text
    assert text.replace('## ','',1)==raw.strip()


def test_repeated_generated_heading_chain_is_deduplicated_per_page():
    headings=((1,1,'Ana başlık'),(2,2,'Alt başlık'))
    bodies=['Birinci belgenin özgün cümlesi.', 'İkinci belgenin özgün cümlesi.']
    index=types.SimpleNamespace(_chunks=bodies,_page_map=[1,1],
          _chunk_metadata=[{'headings':headings},{'headings':headings}])
    decorated=[app._evidence_chunk(index,i,1,text,1000) for i,text in enumerate(bodies)]
    result=app._select_ranked_evidence([(1,decorated[0]),(1,decorated[1])],1000)
    assert all(body in result for body in bodies)
    assert result.count('Bölüm başlığı [Sayfa 1]: Ana başlık')==1
    assert result.count('Bölüm başlığı [Sayfa 2]: Alt başlık')==1
    assert len(result)<=950


def test_changed_heading_or_unknown_chunk_requires_labels_again():
    a=app._EvidenceText('Bölüm başlığı [Sayfa 1]: A\nİlk','Bölüm başlığı [Sayfa 1]: A\n')
    b=app._EvidenceText('Bölüm başlığı [Sayfa 1]: B\nİkinci','Bölüm başlığı [Sayfa 1]: B\n')
    c=app._EvidenceText('Bölüm başlığı [Sayfa 1]: A\nÜçüncü','Bölüm başlığı [Sayfa 1]: A\n')
    result=app._select_ranked_evidence([(0,a),(0,b),(0,c),(0,'Başlığı bilinmeyen gerçek metin'),(0,c)],1500)
    assert result.count('Bölüm başlığı [Sayfa 1]: A')==3
    assert result.count('Bölüm başlığı [Sayfa 1]: B')==1


def test_source_text_that_looks_like_a_heading_label_is_never_removed():
    source='Bölüm başlığı [Sayfa 4]: Üst\nBu satırlar PDF metnidir.'
    meta={'headings':((1,4,'Üst'),),'table_header':''}
    index=types.SimpleNamespace(_chunks=[source,source],_page_map=[4,4],_chunk_metadata=[meta,meta])
    result=app._select_ranked_evidence([(4,app._evidence_chunk(index,i,4,source,1500)) for i in range(2)],1500)
    assert result.count(source)==2
    assert result.count('Bölüm başlığı [Sayfa 4]: Üst')==3


def test_table_header_is_not_deduplicated_when_headings_repeat():
    heading='Bölüm başlığı [Sayfa 1]: Başlık\n'
    table='Bu tablo parçasının aynı sayfadaki sütun başlığı:\n| Ad | Değer |\n| --- | --- |\n'
    a=app._EvidenceText(heading+table+'| A | 1 |',heading)
    b=app._EvidenceText(heading+table+'| B | 2 |',heading)
    result=app._select_ranked_evidence([(0,a),(0,b)],1000)
    assert result.count(heading)==1
    assert result.count('| Ad | Değer |')==2
    assert '| A | 1 |' in result and '| B | 2 |' in result


def test_heading_dedup_frees_budget_for_another_complete_chunk():
    heading='Bölüm başlığı [Sayfa 1]: ' + 'Başlık-'*20 + '\n'
    first=app._EvidenceText(heading+'A'*140,heading)
    second=app._EvidenceText(heading+'B'*140,heading)
    result=app._select_ranked_evidence([(0,first),(0,second)],550)
    assert result.count(heading)==1
    assert 'A'*140 in result and 'B'*140 in result
    assert len(result)<=int(550*.95)
