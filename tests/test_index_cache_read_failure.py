"""A failed old reader must not remove a newer cache at the same path."""
import builtins
import pickle
import threading
import types
import numpy as np
import pytest
import pdf_chat_app_v44 as app


@pytest.fixture
def cache(monkeypatch,tmp_path):
    import pdfchat_bm25_compat as compat
    # These tests isolate the read/write race with a synthetic index.
    monkeypatch.setattr(compat,'pipeline_signature',lambda *args:'f'*64)
    monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    monkeypatch.setattr(app,'_lemmatizer',types.SimpleNamespace(is_active=True))
    return tmp_path


def index(kind):
    if kind=='semantic':
        return types.SimpleNamespace(_cache_signature='a'*64,_cache_dimension=2,_chunks=['new'],
            _page_map=[0],_chunk_metadata=[{}],embeddings=np.array([[1,2]],dtype=np.float32))
    return types.SimpleNamespace(_lemmatizer=types.SimpleNamespace(is_active=True),_chunks=['new'],
        _bm25_cache_signature='f'*64,_page_map=[0],_chunk_metadata=[{}],_corpus_tokens=[['new']],_bm25=None)


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_failed_old_read_does_not_delete_successful_new_write(monkeypatch,cache,kind):
    if kind=='semantic':
        pytest.importorskip('fastembed')
    path=cache/app._index_cache_key('a.pdf',kind,'same');path.write_bytes(b'corrupt old cache')
    entered=threading.Event();release=threading.Event()
    # aday-57: yükleme-artık _KisitliUnpickler.load (aday-53 G1) — pin-hedefi
    # güncellendi (eski app.pickle.load hedefi artık çağrılmıyordu).
    def slow_load(self,*args,**kwargs):
        if threading.current_thread().name=='old-reader':
            entered.set();assert release.wait(5);raise pickle.UnpicklingError('old corrupt bytes')
        return pickle.Unpickler.load(self)
    monkeypatch.setattr(app._KisitliUnpickler,'load',slow_load)
    monkeypatch.setattr(app,'_deserialize_index',lambda data,*a,**k:data)
    out=[]
    reader=threading.Thread(name='old-reader',target=lambda:out.append(app.load_index_from_disk('a.pdf',kind,'same')))
    reader.start();assert entered.wait(3)
    try:
        assert app.save_index_to_disk('a.pdf',index(kind),kind,'same')
        assert path.exists()
    finally:release.set();reader.join(5)
    assert not reader.is_alive() and out==[None] and path.exists()
    data=app.load_index_from_disk('a.pdf',kind,'same')
    assert data['_chunks']==['new']


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_transient_deserialization_error_does_not_delete_cache(monkeypatch,cache,kind):
    if kind=='semantic':
        pytest.importorskip('fastembed')
    assert app.save_index_to_disk('a.pdf',index(kind),kind,'same')
    path=cache/app._index_cache_key('a.pdf',kind,'same');before=path.read_bytes()
    monkeypatch.setattr(app,'_deserialize_index',lambda *a,**k:(_ for _ in ()).throw(RuntimeError('temporary error')))
    assert app.load_index_from_disk('a.pdf',kind,'same') is None
    assert path.read_bytes()==before
    monkeypatch.setattr(app,'_deserialize_index',lambda data,*a,**k:data)
    assert app.load_index_from_disk('a.pdf',kind,'same')['_chunks']==['new']


def test_permission_error_does_not_delete_existing_cache(monkeypatch,cache):
    pytest.importorskip('fastembed')
    assert app.save_index_to_disk('a.pdf',index('semantic'),'semantic','same')
    path=cache/app._index_cache_key('a.pdf','semantic','same');original=builtins.open
    def fail_read(file,mode='r',*args,**kwargs):
        if str(file)==str(path) and mode=='rb':raise PermissionError('transient permission issue')
        return original(file,mode,*args,**kwargs)
    monkeypatch.setattr(builtins,'open',fail_read)
    assert app.load_index_from_disk('a.pdf','semantic','same') is None
    assert path.exists()


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_corrupt_cache_is_kept_until_successful_rebuild_replaces_it(monkeypatch,cache,kind):
    if kind=='semantic':
        pytest.importorskip('fastembed')
    path=cache/app._index_cache_key('a.pdf',kind,'same');path.write_bytes(b'not pickle')
    assert app.load_index_from_disk('a.pdf',kind,'same') is None
    assert path.read_bytes()==b'not pickle'
    assert app.save_index_to_disk('a.pdf',index(kind),kind,'same')
    monkeypatch.setattr(app,'_deserialize_index',lambda data,*a,**k:data)
    assert app.load_index_from_disk('a.pdf',kind,'same')['_chunks']==['new']
    assert list(cache.glob('*.tmp'))==[]


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_background_worker_rebuilds_corrupt_cache_and_installs_it(monkeypatch,cache,kind):
    import pdfchat_table_evidence as table
    path=cache/app._index_cache_key('a.pdf',kind,'same');path.write_bytes(b'bad cache')
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    lemma=types.SimpleNamespace(is_active=True,_ensure_loaded=lambda:None,_loading=False)
    monkeypatch.setattr(app,'_lemmatizer',lemma);monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    class Fake:
        def __init__(self,*args):
            self.__dict__.update(index(kind).__dict__);self.is_ready=False
        def build(self,text):self.is_ready=True
    monkeypatch.setattr(app,'SemanticIndex',Fake);monkeypatch.setattr(app,'BM25PageIndex',Fake)
    rec={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':rec})
    worker=getattr(app.App,'_build_'+('semantic_index' if kind=='semantic' else 'bm25_index'))
    worker(w,'a.pdf','same')
    assert rec[kind+'_index'].is_ready
    with path.open('rb') as f:data=pickle.load(f)
    assert data['_type']==kind and data['_chunks']==['new']
    assert not list(cache.glob('.index-*.tmp'))
