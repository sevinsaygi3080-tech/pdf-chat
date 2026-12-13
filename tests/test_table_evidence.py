import concurrent.futures
import threading
import time
from types import SimpleNamespace

import fitz
import pytest

import pdf_chat_app_v44 as app
import pdfchat_table_evidence as te
from pdfchat_chunking import split_document_with_metadata


def create_grid(path, *, continuation=False, merged=False):
    doc=fitz.open();page=doc.new_page(width=400,height=300)
    xs=[30,130,230,330];ys=[30,60,90,120,150]
    for x in xs:
        # One missing border produces an ambiguous spanning cell.
        if merged and x==230:
            page.draw_line((x,30),(x,60)); page.draw_line((x,90),(x,150))
        else:
            page.draw_line((x,30),(x,150))
    for y in ys:page.draw_line((30,y),(330,y))
    data=([['2020','12','23'],['2021','13','24'],['2022','14','25'],['2023','15','26']]
          if continuation else [['Yil','Gelir','Kar'],['2020','12','23'],['2021','13','24'],['2022','14','25']])
    for y,row in zip(ys,data):
        for x,word in zip(xs,row):page.insert_text((x+5,y+20),word,fontsize=10)
    doc.save(path);doc.close()
    return '\n'.join(' '.join(row) for row in data)


def test_real_grid_adds_only_index_candidate_original_text_unchanged(tmp_path):
    path=str(tmp_path/'grid.pdf');body=create_grid(path)
    original='--- Sayfa 1 ---\n'+body
    augmented=te.add_table_candidates(path,original)
    assert augmented != original and body in augmented
    assert te.TABLE_MARKER in augmented
    assert '| 2021 | 13 | 24 |' in augmented
    assert original == '--- Sayfa 1 ---\n'+body
    chunks, pages, metas=split_document_with_metadata(augmented)
    matches=[(c,p,m) for c,p,m in zip(chunks,pages,metas) if m.get('table_candidate')]
    assert matches and all(p==0 and not m['headings'] for _,p,m in matches)
    assert all(te.TABLE_MARKER in m['table_header'] for _,_,m in matches)
    assert any('| 2021 | 13 | 24 |' in c for c,_,_ in matches)


def test_continuation_and_merged_cells_not_fabricated(tmp_path):
    for kind in ('continuation','merged'):
        path=str(tmp_path/(kind+'.pdf'))
        body=create_grid(path, continuation=kind=='continuation', merged=kind=='merged')
        text='--- Sayfa 1 ---\n'+body
        assert te.add_table_candidates(path,text)==text


def test_original_text_kept_on_page_mismatch_and_prefilter(tmp_path):
    path=str(tmp_path/'grid.pdf');body=create_grid(path)
    original='--- Sayfa 1 ---\n'+body+'\f--- Sayfa 2 ---\ntext'
    assert te.add_table_candidates(path,original)==original
    assert te.add_table_candidates(path,'Text only.')=='Text only.'


def test_table_chunks_keep_whole_rows_and_no_wrong_heading():
    head='| '+te.TABLE_MARKER+'Yil | Gelir | Kar |\n| --- | --- | --- |'
    rows=['| %s | %s | %s |'%(2000+i,10+i,20+i) for i in range(30)]
    text='--- Sayfa 1 ---\n## Sonraki bölüm\n\nParagraf.\n\n'+head+'\n'+'\n'.join(rows)
    chunks,pages,metas=split_document_with_metadata(text)
    generated=[(c,m) for c,m in zip(chunks,metas) if m.get('table_candidate')]
    emitted=[]
    for c,m in generated:
        assert not m['headings'] and m['table_header']==head
        emitted.extend(c.split('\n[...]')[0].splitlines())
    assert emitted==rows
    assert all(len(c.split('\n[...]')[0].encode())<=360 for c,_ in generated)


def test_generated_evidence_never_truncated_before_header_or_row():
    table='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    row='| 2020 | 123 |'
    idx=SimpleNamespace(_chunks=[row],_page_map=[0],_chunk_metadata=[{'headings':(), 'table_header':table,'table_candidate':True}])
    assert app._evidence_chunk(idx,0,0,row,20)==''
    evidence=app._evidence_chunk(idx,0,0,row,1000)
    assert te.TABLE_MARKER in evidence and row in evidence
    assert app._select_ranked_evidence([(0,evidence)],len(evidence)-10) is None
    selected=app._select_ranked_evidence([(0,evidence)],1000)
    assert te.TABLE_MARKER in selected and row in selected


def test_parallel_index_builds_share_one_scan_and_fallback(tmp_path, monkeypatch):
    f=tmp_path/'a.pdf';f.write_bytes(b'fake');calls=[]
    def prepare(path,text):
        calls.append((path,text));time.sleep(.05);return text+' augmented'
    monkeypatch.setattr(te,'add_table_candidates',prepare)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(lambda _:te.index_text(str(f),'ordinary text'),range(2)))
    assert result==['ordinary text augmented']*2 and len(calls)==1
    f2=tmp_path/'bad.pdf';f2.write_bytes(b'bad')
    def broken(*args):raise RuntimeError('do not expose internals')
    monkeypatch.setattr(te,'add_table_candidates',broken)
    assert te.index_text(str(f2),'source')=='source'


def test_malformed_cells_and_false_headers_fail_closed(tmp_path):
    path=str(tmp_path/'grid.pdf');create_grid(path)
    with fitz.open(path) as d:
        p=d[0]; t=te.find_line_tables(p).tables[0]
        assert te._candidate_table(p,t,fitz)
        rows=t.rows
        rows[1].cells[1]=None
        broken=SimpleNamespace(row_count=t.row_count,col_count=t.col_count,
                               header=t.header,rows=rows,extract=t.extract)
        assert not te._candidate_table(p,broken,fitz)


def test_disk_metadata_round_trip():
    table='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    data=[{'headings':(), 'table_header':table,'table_candidate':True}]
    assert app._valid_chunk_metadata(data,1)


def test_index_workers_use_same_supplement_but_keep_document_source(monkeypatch):
    calls=[]
    monkeypatch.setattr(te,'index_text',lambda path,text:text+'\n\nsupplement')
    monkeypatch.setattr(app, 'SEMANTIC_SEARCH_AVAILABLE', True)
    monkeypatch.setattr(app, '_lemmatizer', SimpleNamespace(_ensure_loaded=lambda: None, _loading=False))
    monkeypatch.setattr(app,'load_index_from_disk',lambda path,kind,text: calls.append(('load',kind,text)))
    monkeypatch.setattr(app,'save_index_to_disk',lambda path,idx,kind,text,**kwargs:calls.append(('save',kind,text)))
    class Index:
        is_ready=True
        def __init__(self,*args): pass
        def build(self,text):calls.append(('build',text))
    monkeypatch.setattr(app,'BM25PageIndex',Index);monkeypatch.setattr(app,'SemanticIndex',Index)
    window=SimpleNamespace(pdfs={'p.pdf':{'text':'raw'}})
    app.App._build_bm25_index(window,'p.pdf','raw')
    app.App._build_semantic_index(window,'p.pdf','raw')
    assert window.pdfs['p.pdf']['text']=='raw'
    assert 'bm25_index' in window.pdfs['p.pdf'] and 'semantic_index' in window.pdfs['p.pdf']
    assert all(event[-1]=='raw\n\nsupplement' for event in calls)


@pytest.mark.parametrize('source_contains_row',[True,False])
def test_normal_qa_sends_one_request_with_candidate_and_scope_note(monkeypatch,source_contains_row):
    header='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    row='| 2020 | 123 |'
    class Index:
        is_ready=True
        _chunks=[row]; _page_map=[0]
        _chunk_metadata=[{'headings':(), 'table_header':header, 'table_candidate':True}]
        def get_top_chunks(self,query,top_k=50):return [(0,0,1.0,row)]
    index=Index();requests=[]
    monkeypatch.setattr(app,'calc_context_budget',lambda *args:(1000,200,[]))
    def mock(*args,**kwargs):
        requests.append(args);return 'Taklit yanıt.\nKAYNAKLAR: Sayfa 1, 999\nBELGE_KAPAĞI: ORTA'
    monkeypatch.setattr(app,'call_api',mock)
    monkeypatch.setattr(app,'SPACY_AVAILABLE',False)
    answer,sources,_=app.ChatEngine('ollama','','test').send_message(
        '2020 geliri neydi?', '--- Sayfa 1 ---\n'+(row+'\n' if source_contains_row else '')+('Kaynak metni. '*250),
        'example.pdf',1,[],bm25_index=index)
    assert len(requests)==1 and te.TABLE_MARKER in requests[0][4]
    assert row in requests[0][4]
    # A fabricated/stale candidate not present in the loaded source is not verified.
    assert sources==([1] if source_contains_row else None)
    assert 'Kapsam notu' in answer and 'Kaynak uyarısı' in answer


def test_candidate_cache_metadata_and_prompt_are_defensive():
    good='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    assert not app._valid_chunk_metadata([{'headings':(), 'table_header':good,'table_candidate':'true'}],1)
    assert not app._valid_chunk_metadata([{'headings':((1,1,'After'),), 'table_header':good,'table_candidate':True}],1)
    assert not app._valid_chunk_metadata([{'headings':(), 'table_header':'bad','table_candidate':True}],1)
    e=app.ChatEngine('ollama','','test')
    plain=e.build_system_prompt('a',1,'ordinary source')
    candidate=e.build_system_prompt('a',1,good+'\n| 2020 | 123 |')
    assert 'Tablo adayları PDF geometrisinden' not in plain
    assert 'Tablo adayları PDF geometrisinden' in candidate
    assert 'başlıkları tahmin etme' in candidate


def test_oversized_row_cannot_emit_truncated_candidate():
    head='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    text='unrelated source\n\n'+head+'\n| 20 | 30 |\n| 21 | '+('5'*80)+' |'
    chunks,pages,meta=split_document_with_metadata(text,base_limit=40)
    assert not any(m.get('table_candidate') for m in meta)
    assert any('unrelated source' in c for c in chunks)


def test_generated_candidates_do_not_leak_into_page_fallback():
    header='| '+te.TABLE_MARKER+'Yil | Gelir |\n| --- | --- |'
    raw='Kaynak paragrafı' * 10
    augmented='--- Sayfa 1 ---\n'+raw+'\n\n'+header+'\n| 2020 | 123 |\n| 2021 | 124 |'
    class Stem:
        def get_stem(self,w):return w
        is_active=False
    index=app.BM25PageIndex(Stem());index.build(augmented)
    assert any(m.get('table_candidate') for m in index._chunk_metadata)
    assert '| 2020 | 123 |' not in index._pages[0]
    assert all('| 2020 |' not in c.split('\n[...]',1)[-1]
               for c,m in zip(index._chunks,index._chunk_metadata) if not m.get('table_candidate'))
