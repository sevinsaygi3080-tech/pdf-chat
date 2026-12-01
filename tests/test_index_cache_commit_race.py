"""Cache publication must respect the live job and use isolated temporary files."""
import pickle
import threading
import types
import numpy as np
import pytest
import pdf_chat_app_v44 as app


@pytest.fixture
def indexes(monkeypatch, tmp_path):
    import pdfchat_table_evidence as table
    import pdfchat_bm25_compat as compat
    # These scheduling tests use synthetic indexes, not a real stemmer.
    monkeypatch.setattr(compat, 'pipeline_signature', lambda *args: 'f'*64)
    monkeypatch.setattr(app, '_INDEX_CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(table, 'index_text', lambda path, text: text)
    monkeypatch.setattr(app, 'load_index_from_disk', lambda *args: None)
    monkeypatch.setattr(app, 'SEMANTIC_SEARCH_AVAILABLE', True)
    lemma=types.SimpleNamespace(_ensure_loaded=lambda:None, _loading=False, is_active=True)
    monkeypatch.setattr(app, '_lemmatizer', lemma)
    counter={'semantic':0, 'bm25':0}
    class Semantic:
        def __init__(self):
            counter['semantic']+=1; self.label=counter['semantic']; self.is_ready=False
            self._cache_signature='a'*64;self._cache_dimension=2
            self._chunks=[str(self.label)];self._page_map=[0];self._chunk_metadata=[{}]
            self.embeddings=np.array([[self.label,2]],dtype=np.float32)
        def build(self, text):self.is_ready=True
    class BM:
        def __init__(self, lemma):
            counter['bm25']+=1;self.label=counter['bm25'];self.is_ready=False
            self._lemmatizer=lemma;self._chunks=[str(self.label)];self._page_map=[0]
            self._bm25_cache_signature='f'*64
            self._chunk_metadata=[{}];self._corpus_tokens=[[str(self.label)]];self._bm25=None
        def build(self,text):self.is_ready=True
    monkeypatch.setattr(app,'SemanticIndex',Semantic);monkeypatch.setattr(app,'BM25PageIndex',BM)
    return counter


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_replaced_record_during_cache_write_does_not_publish(monkeypatch,tmp_path,indexes,kind):
    entered=threading.Event();release=threading.Event();original=pickle.dump
    def slow_dump(data,f,*args,**kwargs):
        original(data,f,*args,**kwargs);entered.set();assert release.wait(5)
    monkeypatch.setattr(app.pickle,'dump',slow_dump)
    rec={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':rec})
    worker=getattr(app.App,'_build_'+('semantic_index' if kind=='semantic' else 'bm25_index'))
    t=threading.Thread(target=worker,args=(w,'a.pdf','same'));t.start();assert entered.wait(4)
    try:
        with app.lock_mgr.acquire('pdf'):w.pdfs['a.pdf']={'text':'same'}
    finally:release.set();t.join(5)
    assert not t.is_alive() and not list(tmp_path.glob('*.pkl'))
    assert not list(tmp_path.glob('*.tmp')) and not list(tmp_path.glob('.*.tmp'))


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_old_writer_cannot_overwrite_newer_job(monkeypatch,tmp_path,indexes,kind):
    entered=threading.Event();release=threading.Event();original=pickle.dump
    def slow_first(data,f,*args,**kwargs):
        original(data,f,*args,**kwargs)
        if threading.current_thread().name=='old-writer':entered.set();assert release.wait(5)
    monkeypatch.setattr(app.pickle,'dump',slow_first)
    rec={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':rec})
    worker=getattr(app.App,'_build_'+('semantic_index' if kind=='semantic' else 'bm25_index'))
    old=threading.Thread(name='old-writer',target=worker,args=(w,'a.pdf','same'));old.start();assert entered.wait(4)
    new=threading.Thread(name='new-writer',target=worker,args=(w,'a.pdf','same'));new.start();new.join(4)
    try:assert not new.is_alive()
    finally:release.set();old.join(5);new.join(5)
    assert not old.is_alive() and not new.is_alive()
    files=list(tmp_path.glob('*.pkl'));assert len(files)==1
    with files[0].open('rb') as f:data=pickle.load(f)
    assert data['_chunks']==['2'] and rec[kind+'_index'].label==2
    assert not list(tmp_path.glob('*.tmp')) and not list(tmp_path.glob('.*.tmp'))


def test_concurrent_direct_writers_use_unique_temporary_paths(monkeypatch,tmp_path,indexes):
    barrier=threading.Barrier(2);original=pickle.dump
    def simultaneous(data,f,*args,**kwargs):
        original(data,f,*args,**kwargs);f.flush();barrier.wait(timeout=5)
    monkeypatch.setattr(app.pickle,'dump',simultaneous)
    results=[]
    def write(n):
        obj=types.SimpleNamespace(_cache_signature='a'*64,_cache_dimension=2,_chunks=[str(n)],
          _page_map=[0],_chunk_metadata=[{}],embeddings=np.array([[n,2]],dtype=np.float32))
        results.append(app.save_index_to_disk('a.pdf',obj,'semantic','same'))
    threads=[threading.Thread(target=write,args=(n,)) for n in (1,2)]
    for t in threads:t.start()
    for t in threads:t.join(6)
    assert all(not t.is_alive() for t in threads) and results==[True,True]
    files=list(tmp_path.glob('*.pkl'));assert len(files)==1
    with files[0].open('rb') as f:assert pickle.load(f)['_chunks'] in (['1'],['2'])
    assert not list(tmp_path.glob('*.tmp')) and not list(tmp_path.glob('.*.tmp'))


def test_failed_write_cleans_private_temporary_file(monkeypatch,tmp_path,indexes):
    def fail(*args,**kwargs):raise OSError('disk full')
    monkeypatch.setattr(app.pickle,'dump',fail)
    obj=types.SimpleNamespace(_cache_signature='a'*64,_cache_dimension=2,_chunks=['1'],
          _page_map=[0],_chunk_metadata=[{}],embeddings=np.array([[1,2]],dtype=np.float32))
    assert app.save_index_to_disk('a.pdf',obj,'semantic','same') is False
    assert list(tmp_path.iterdir())==[]


def test_remove_invalidates_record_before_clearing_disk_cache(monkeypatch):
    class Stopped(Exception):pass
    record={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':record},active_pdf_path='a.pdf')
    monkeypatch.setattr(app,'invalidate_pdf_cache',lambda path:None)
    def clear(path):
        assert path not in w.pdfs
        raise Stopped()
    monkeypatch.setattr(app,'clear_index_cache',clear)
    with pytest.raises(Stopped):app.App._remove_pdf(w,'a.pdf')


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_replaced_bound_index_during_write_leaves_existing_cache_untouched(monkeypatch,tmp_path,indexes,kind):
    entered=threading.Event();release=threading.Event();original=pickle.dump
    existing=tmp_path/app._index_cache_key('a.pdf',kind,'same');existing.write_bytes(b'PREVIOUS')
    def slow(data,f,*args,**kwargs):
        original(data,f,*args,**kwargs);entered.set();assert release.wait(5)
    monkeypatch.setattr(app.pickle,'dump',slow)
    rec={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':rec})
    worker=getattr(app.App,'_build_'+('semantic_index' if kind=='semantic' else 'bm25_index'))
    t=threading.Thread(target=worker,args=(w,'a.pdf','same'));t.start();assert entered.wait(4)
    try:
        with app.lock_mgr.acquire('pdf'):rec[kind+'_index']=object()
    finally:release.set();t.join(5)
    assert not t.is_alive() and existing.read_bytes()==b'PREVIOUS'
    assert sorted(tmp_path.iterdir())==[existing]


@pytest.mark.parametrize('kind',['semantic','bm25'])
def test_real_remove_during_write_cleans_published_and_staged_files(monkeypatch,tmp_path,indexes,kind):
    entered=threading.Event();release=threading.Event();original=pickle.dump
    def slow(data,f,*args,**kwargs):
        original(data,f,*args,**kwargs);entered.set();assert release.wait(5)
    monkeypatch.setattr(app.pickle,'dump',slow)
    rec={'text':'same'};w=types.SimpleNamespace(pdfs={'a.pdf':rec},active_pdf_path='a.pdf')
    worker=getattr(app.App,'_build_'+('semantic_index' if kind=='semantic' else 'bm25_index'))
    t=threading.Thread(target=worker,args=(w,'a.pdf','same'));t.start();assert entered.wait(4)
    monkeypatch.setattr(app,'invalidate_pdf_cache',lambda path:None)
    real_clear=app.clear_index_cache
    class Stopped(Exception):pass
    def clear_then_stop(path):real_clear(path);raise Stopped()
    monkeypatch.setattr(app,'clear_index_cache',clear_then_stop)
    try:
        with pytest.raises(Stopped):app.App._remove_pdf(w,'a.pdf')
    finally:release.set();t.join(5)
    assert not t.is_alive() and not w.pdfs and list(tmp_path.iterdir())==[]


def test_failed_atomic_replace_preserves_old_cache_and_cleans_temp(monkeypatch,tmp_path,indexes):
    obj=types.SimpleNamespace(_cache_signature='a'*64,_cache_dimension=2,_chunks=['1'],
          _page_map=[0],_chunk_metadata=[{}],embeddings=np.array([[1,2]],dtype=np.float32))
    existing=tmp_path/app._index_cache_key('a.pdf','semantic','same');existing.write_bytes(b'PREVIOUS')
    def fail(*args):raise OSError('rename failed')
    monkeypatch.setattr(app.os,'replace',fail)
    assert app.save_index_to_disk('a.pdf',obj,'semantic','same') is False
    assert existing.read_bytes()==b'PREVIOUS' and list(tmp_path.iterdir())==[existing]
