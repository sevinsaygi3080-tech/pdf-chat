"""A bounded lexical complement must never fabricate or relabel source text."""
import re
import types
import pytest
import pdf_chat_app_v44 as app


class Lemmatizer:
    def get_stem(self,w):
        return {'makinelerle':'makine', 'gramscinin':'gramsci', 'konusunu':'konu',
                'işaret':'işaret', 'yazarı':'yazar'}.get(w,w)


def index_for(candidate='bozulmayacak makine EŞSİZ_HEDEF', n=60, index=40):
    chunks=[f'sıradan belge metni numara{i}' for i in range(n)]
    chunks[index]=candidate
    obj=types.SimpleNamespace(_chunks=chunks,_page_map=list(range(n)),
                              _chunk_metadata=[{} for _ in chunks],_lemmatizer=Lemmatizer())
    return obj


def test_candidate_requires_rare_exact_anchor_and_separate_similar_term():
    idx=index_for();row=(40,40,0.1,idx._chunks[40])
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle ilgili bilgi',idx,[row])==row


@pytest.mark.parametrize('text,query',[
    ('bozulmayacak başka bir şey var', 'bozulmayacak makinelerle ilgili bilgi'),
    ('çalışabilir makine bilgisi', 'bozulmayacak makinelerle ilgili bilgi'),
    ('bozulmayacak gramer bilgisi', 'bozulmayacak gramsci'),
    ('bozulmayacak başka içerik\n[...]makine', 'bozulmayacak makinelerle ilgili bilgi'),
])
def test_single_anchor_or_misleading_prefix_is_not_enough(text,query):
    idx=index_for(text);row=(40,40,.1,text)
    assert app._conjunctive_surface_candidate(query,idx,[row]) is None


def test_common_exact_word_is_not_an_anchor():
    idx=index_for();row=(40,40,.1,idx._chunks[40])
    for i in range(8):idx._chunks[i] += ' bozulmayacak'
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle',idx,[row]) is None


def test_candidate_rejects_mismatched_source_and_provenance():
    idx=index_for();text=idx._chunks[40]
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle',idx,[(40,39,.1,text)]) is None
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle',idx,[(40,40,.1,text+' tahrif')]) is None
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle',object(),[(40,40,.1,text)]) is None


def test_candidate_selection_retains_first_three_and_respects_budget(monkeypatch):
    idx=index_for();idx.get_top_chunks=lambda query,top_k: [(i,i,1-i*.01,idx._chunks[i]) for i in range(50)]
    semantic=types.SimpleNamespace(search_detailed=lambda *a,**kw:[])
    e=app.ChatEngine('ollama','','test')
    result=e._hybrid_smart_context('bozulmayacak makinelerle ilgili bilgi',1200,idx,semantic)
    assert 'EŞSİZ_HEDEF' in result and '--- Sayfa 41 ---' in result
    assert all(f'sıradan belge metni numara{i}' in result for i in range(3))
    assert len(result)<=int(1200*.95)
    assert result.count('EŞSİZ_HEDEF')==1


def test_broken_candidate_check_falls_back_to_original_retrieval(monkeypatch):
    idx=index_for();idx.get_top_chunks=lambda query,top_k:[(0,0,1,idx._chunks[0])]
    sem=types.SimpleNamespace(search_detailed=lambda *a,**k:[])
    def fail(*args):raise RuntimeError('malformed optional index')
    monkeypatch.setattr(app,'_conjunctive_surface_candidate',fail)
    out=app.ChatEngine('ollama','','test')._hybrid_smart_context('soru',1000,idx,sem)
    assert 'sıradan belge metni numara0' in out


def test_optional_surface_scan_is_bounded_for_very_large_indices():
    idx=index_for(n=25001)
    row=(40,40,.1,idx._chunks[40])
    assert app._conjunctive_surface_candidate('bozulmayacak makinelerle',idx,[row]) is None
