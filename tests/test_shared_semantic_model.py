"""Reuse verified FastEmbed sessions safely while keeping document indexes separate."""
import gc
import threading
import time
import weakref
import pytest
import numpy as np


def test_reuses_only_same_configuration_and_current_fingerprint():
    from pdfchat_embedding_pool import acquire_embedding
    made=[];state={'signature':'a'*64}
    class Engine:
        def __init__(self,**kw):self.kw=kw;made.append(kw)
        def embed(self,texts,**kw):return iter([np.array([float(len(t))]) for t in texts])
    def identify(model):return (state['signature'],1)
    a,ia=acquire_embedding(Engine,{'model_name':'m','threads':2},identify)
    b,ib=acquire_embedding(Engine,{'threads':2,'model_name':'m'},identify)
    assert a is b and ia==ib and len(made)==1
    other,_=acquire_embedding(Engine,{'model_name':'m','threads':1},identify)
    assert other is not a and len(made)==2
    state['signature']='b'*64
    newer,_=acquire_embedding(Engine,{'model_name':'m','threads':2},identify)
    assert newer is not a and len(made)==3
    assert list(a.embed(['hello']))[0][0]==5 and list(newer.embed(['hi']))[0][0]==2


def test_unidentifiable_model_not_shared_and_failures_are_nonfatal():
    from pdfchat_embedding_pool import acquire_embedding
    made=[]
    class Engine:
        def __init__(self,**kw):made.append(1)
        def embed(self,texts,**kw):return iter([[1] for _ in texts])
    def failed(_):raise ValueError('unknown')
    a,ident=acquire_embedding(Engine,{},failed);b,ident2=acquire_embedding(Engine,{},failed)
    assert a is not b and ident is None and ident2 is None and len(made)==2
    assert list(a.embed(['x']))==[[1]]


def test_pool_does_not_keep_session_alive_without_users():
    from pdfchat_embedding_pool import acquire_embedding
    class Engine:
        def __init__(self,**kw):pass
        def embed(self,items):return iter(items)
    def identity(m):return ('a'*64,1)
    obj,_=acquire_embedding(Engine,{},identity);ref=weakref.ref(obj)
    del obj;gc.collect();assert ref() is None


def test_concurrent_consumers_do_not_run_engine_at_same_time_and_lock_not_held_at_yield():
    from pdfchat_embedding_pool import acquire_embedding
    active=0;max_active=0;state_lock=threading.Lock()
    class Engine:
        def __init__(self,**kw):pass
        def embed(self,items,**kw):
            nonlocal active,max_active
            for item in items:
                with state_lock:active+=1;max_active=max(active,max_active)
                time.sleep(.005)
                with state_lock:active-=1
                yield item
    model,_=acquire_embedding(Engine,{},lambda x:('a'*64,1))
    results=[]
    def run(data):results.append(list(model.embed(data)))
    threads=[threading.Thread(target=run,args=([f'{i}-{j}' for j in range(15)],)) for i in range(3)]
    for t in threads:t.start()
    for t in threads:t.join(10);assert not t.is_alive()
    assert max_active==1 and len(results)==3 and all(len(a)==15 for a in results)
    gen=model.embed(['first','second']);assert next(gen)=='first'
    got=[];t=threading.Thread(target=lambda:got.extend(model.embed(['other'])))
    t.start();t.join(2);assert got==['other'];gen.close()


def test_concurrent_acquisition_creates_one_session():
    from pdfchat_embedding_pool import acquire_embedding
    calls=[];barrier=threading.Barrier(5);found=[]
    class Engine:
        def __init__(self,**kwargs):calls.append(1);time.sleep(.03)
        def embed(self,items):return iter(items)
    def run():
        barrier.wait();found.append(acquire_embedding(Engine,{'name':'x'},lambda m:('a'*64,1))[0])
    ts=[threading.Thread(target=run) for _ in range(5)]
    for t in ts:t.start()
    for t in ts:t.join(5);assert not t.is_alive()
    assert len(calls)==1 and len(found)==5 and all(x is found[0] for x in found)


def test_indexes_share_session_but_not_vectors_or_document_content(monkeypatch):
    pytest.importorskip('fastembed')
    import pdf_chat_app_v44 as app
    import pdfchat_semantic_compat as compat
    from tokenizers import Tokenizer,models
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=32)
    calls=[]
    class Engine:
        model_name='fake'
        def __init__(self,**kwargs):self.model=type('Backend',(),{'tokenizer':tokenizer})();calls.append(1)
        def embed(self,texts,batch_size=16):
            for text in texts:yield np.array([float(len(text)),float(text.count('deniz'))+1],dtype=np.float32)
    monkeypatch.setattr(app,'TextEmbedding',Engine);monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)
    # aday-49: sahte-Engine app.TextEmbedding'i değiştirir — süreç-yolu kapalı.
    monkeypatch.setenv('PDFCHAT_EMBED_ISLEM', 'yerel')
    monkeypatch.setattr(compat,'embedding_identity',lambda *a,**k:('a'*64,2))
    a=app.SemanticIndex();b=app.SemanticIndex()
    assert a.model is b.model and len(calls)==1
    a.build('--- Sayfa 1 ---\ndeniz su');b.build('--- Sayfa 1 ---\norman ağaç')
    assert a.is_ready and b.is_ready and not np.shares_memory(a.embeddings,b.embeddings)
    assert 'deniz' in a.search_detailed('deniz')[0][3] and 'orman' in b.search_detailed('deniz')[0][3]


def test_background_builds_share_slot_and_queued_replaced_record_is_not_built(monkeypatch):
    import types
    import pdf_chat_app_v44 as app
    from pdfchat_embedding_pool import acquire_embedding
    import pdfchat_table_evidence as table
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    shared,_=acquire_embedding(Engine,{},lambda m:('a'*64,1))
    entered=threading.Event();release=threading.Event();attempts=[];saved=[]
    class Index:
        def __init__(self):self.model=shared;self.is_ready=False
        def build(self,text):
            attempts.append(text)
            if text=='first':entered.set();assert release.wait(5)
            self.is_ready=True
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app,'SemanticIndex',Index)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a) or True)
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    old={'text':'second'};window=types.SimpleNamespace(pdfs={'a':{'text':'first'},'b':old})
    first=threading.Thread(target=app.App._build_semantic_index,args=(window,'a','first'))
    second=threading.Thread(target=app.App._build_semantic_index,args=(window,'b','second'))
    first.start();assert entered.wait(5);second.start()
    deadline=time.monotonic()+5
    while '_semantic_build_token' not in old and time.monotonic()<deadline:time.sleep(.01)
    assert '_semantic_build_token' in old
    with app.lock_mgr.acquire('pdf'):window.pdfs['b']={'text':'replacement'}
    release.set();first.join(5);second.join(5)
    assert not first.is_alive() and not second.is_alive()
    assert attempts==['first'] and len(saved)==1 and 'semantic_index' not in old and 'semantic_index' not in window.pdfs['b']
    assert window.pdfs['a']['semantic_index'].is_ready


def test_background_builds_for_two_current_records_complete_separately(monkeypatch):
    import types
    import pdf_chat_app_v44 as app
    from pdfchat_embedding_pool import acquire_embedding
    import pdfchat_table_evidence as table
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    shared,_=acquire_embedding(Engine,{},lambda m:('a'*64,1))
    active=0;maximum=0;guard=threading.Lock()
    class Index:
        def __init__(self):self.model=shared;self.is_ready=False
        def build(self,text):
            nonlocal active,maximum
            with guard:active+=1;maximum=max(maximum,active)
            time.sleep(.05)
            with guard:active-=1
            self.is_ready=True;self.data=text
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Index)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:True)
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    recs={'a':{'text':'first'},'b':{'text':'second'}};window=types.SimpleNamespace(pdfs=recs)
    threads=[threading.Thread(target=app.App._build_semantic_index,args=(window,p,r['text'])) for p,r in recs.items()]
    for t in threads:t.start()
    for t in threads:t.join(5);assert not t.is_alive()
    assert maximum==1 and recs['a']['semantic_index'].data=='first' and recs['b']['semantic_index'].data=='second'
    assert recs['a']['semantic_index'] is not recs['b']['semantic_index']


def test_safe_tokenizer_clone_is_reused_and_source_config_is_not_mutated():
    from pdfchat_embedding_pool import acquire_embedding
    from tokenizers import Tokenizer,models
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=64)
    class Engine:
        def __init__(self,**kwargs):self.model=type('B',(),{'tokenizer':tokenizer})()
        def embed(self,items):return iter(items)
    handle,_=acquire_embedding(Engine,{},lambda m:('a'*64,1))
    a,limit=handle.get_safe_tokenizer();b,second_limit=handle.get_safe_tokenizer()
    assert a is b and limit==second_limit==64 and a.truncation is None and tokenizer.truncation['max_length']==64
    tokenizer.enable_truncation(max_length=32)
    c,new_limit=handle.get_safe_tokenizer()
    assert c is not a and new_limit==32 and c.truncation is None and tokenizer.truncation['max_length']==32


def test_safe_tokenizer_clone_initialized_once_across_threads():
    from pdfchat_embedding_pool import acquire_embedding
    from tokenizers import Tokenizer,models
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=64)
    class Engine:
        def __init__(self,**kwargs):self.model=type('B',(),{'tokenizer':tokenizer})()
        def embed(self,items):return iter(items)
    handle,_=acquire_embedding(Engine,{},lambda m:('a'*64,1));barrier=threading.Barrier(4);results=[]
    def run():barrier.wait();results.append(handle.get_safe_tokenizer())
    threads=[threading.Thread(target=run) for _ in range(4)]
    for t in threads:t.start()
    for t in threads:t.join(5);assert not t.is_alive()
    assert len(results)==4 and all(x[0] is results[0][0] and x[1]==64 for x in results)
