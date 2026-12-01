"""Closed/replaced PDF records should release semantic work without publishing."""
import threading
import time
import types
import numpy as np
import pytest
import pdf_chat_app_v44 as app
from pdfchat_embedding_pool import acquire_embedding


def test_queued_build_exits_after_replacement_before_running_job_releases_slot(monkeypatch):
    import pdfchat_table_evidence as table
    entered=threading.Event();release=threading.Event();second_started=threading.Event();attempts=[];saved=[]
    class Engine:
        def __init__(self,**kw):pass
        def embed(self,items):return iter(items)
    shared,_=acquire_embedding(Engine,{},lambda m:('a'*64,1))
    class Index:
        def __init__(self):self.model=shared;self.is_ready=False
        def build(self,text):
            attempts.append(text)
            if text=='first':entered.set();assert release.wait(6)
            else:second_started.set()
            self.is_ready=True
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Index)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a) or True)
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    first_rec={'text':'first'};second_rec={'text':'second'};w=types.SimpleNamespace(pdfs={'a':first_rec,'b':second_rec})
    t1=threading.Thread(target=app.App._build_semantic_index,args=(w,'a','first'))
    t2=threading.Thread(target=app.App._build_semantic_index,args=(w,'b','second'))
    t1.start();assert entered.wait(5);t2.start()
    try:
        end=time.monotonic()+5
        while '_semantic_build_token' not in second_rec and time.monotonic()<end:time.sleep(.01)
        assert '_semantic_build_token' in second_rec
        with app.lock_mgr.acquire('pdf'):w.pdfs['b']={'text':'replacement'}
        t2.join(1.5)
        assert not t2.is_alive() and t1.is_alive() and not second_started.is_set()
        assert 'semantic_index' not in second_rec and 'semantic_index' not in w.pdfs['b'] and not saved
    finally:
        release.set();t1.join(5);t2.join(5)
    assert attempts==['first'] and len(saved)==1


def test_active_embedding_stops_after_record_change_without_install_or_save(monkeypatch):
    import pdfchat_semantic_compat as compat
    import pdfchat_table_evidence as table
    from tokenizers import Tokenizer,models
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=32)
    entered=threading.Event();release=threading.Event();seen=[];closed=[]
    class Engine:
        def __init__(self,**kw):self.model=types.SimpleNamespace(tokenizer=tokenizer)
        def embed(self,texts,batch_size=16):
            try:
                for idx,txt in enumerate(texts):
                    seen.append(txt)
                    if idx==0:entered.set();assert release.wait(5)
                    yield np.array([1.,2.],dtype=np.float32)
            finally:closed.append(True)
    monkeypatch.setattr(app,'TextEmbedding',Engine);monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    # aday-49: SurecEmbedding süreç-yolunu devre-dışı bırak (sahte-Engine
    # app.TextEmbedding patch'i ancak süreç-içi dalda kullanılır).
    monkeypatch.setenv('PDFCHAT_EMBED_ISLEM', 'yerel')
    monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)
    monkeypatch.setattr(compat,'embedding_identity',lambda *a,**kw:('b'*64,2))
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    saved=[];monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a) or True)
    text='--- Sayfa 1 ---\n'+('\n\n'.join(('unique paragraph %03d '%i)*30 for i in range(50)))
    record={'text':text};w=types.SimpleNamespace(pdfs={'file.pdf':record})
    t=threading.Thread(target=app.App._build_semantic_index,args=(w,'file.pdf',text));t.start();assert entered.wait(5)
    try:
        with app.lock_mgr.acquire('pdf'):w.pdfs['file.pdf']={'text':text}
        release.set();t.join(5)
        assert not t.is_alive() and len(seen)==1 and closed and not saved
        assert 'semantic_index' not in record and 'semantic_index' not in w.pdfs['file.pdf']
    finally:release.set();t.join(5)


def test_check_is_scoped_to_current_build_thread_and_generator_is_closed():
    seen=[];closed=[]
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):
            try:
                for x in items:seen.append(x);yield x
            finally:closed.append(True)
    model,_=acquire_embedding(Engine,{},lambda m:('a'*64,1));current=[True]
    with pytest.raises(InterruptedError):
        with model.build_scope(lambda:current[0]):
            it=model.embed([1,2,3]);assert next(it)==1;current[0]=False;next(it)
    assert seen==[1] and closed and list(model.embed([9]))==[9]


def test_scope_and_queue_allow_reentrant_separate_threads():
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    model,_=acquire_embedding(Engine,{},lambda m:('a'*64,1));out=[];ready=threading.Event()
    def other():ready.set();out.extend(model.embed(['other']))
    current=[True]
    with pytest.raises(InterruptedError):
        with model.build_scope(lambda:current[0]):
            current[0]=False
            t=threading.Thread(target=other);t.start();assert ready.wait(1);t.join(1)
            with pytest.raises(InterruptedError):list(model.embed(['cancelled']))
    assert out==['other'] and list(model.embed(['next']))==['next']


def test_waiting_for_inference_lock_can_cancel_without_waiting_for_other_query():
    entered=threading.Event();release=threading.Event();started=threading.Event();cancelled=threading.Event()
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):
            for x in items:
                if x=='query':
                    entered.set();assert release.wait(5)
                yield x
    model,_=acquire_embedding(Engine,{},lambda m:('c'*64,1));current=[True];results=[]
    def query():results.extend(model.embed(['query']))
    def build():
        try:
            with model.build_scope(lambda:current[0]):
                started.set();results.extend(model.embed(['stale']))
        except InterruptedError:cancelled.set()
    q=threading.Thread(target=query);q.start();assert entered.wait(2)
    b=threading.Thread(target=build);b.start();assert started.wait(2)
    try:
        current[0]=False
        assert cancelled.wait(1.5) and q.is_alive()
    finally:
        release.set();q.join(5);b.join(5)
    assert not q.is_alive() and not b.is_alive() and results==['query']


def test_nested_scope_restores_outer_check():
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    model,_=acquire_embedding(Engine,{},lambda m:('d'*64,1));current=[True]
    with pytest.raises(InterruptedError):
        with model.build_scope(lambda:current[0]):
            with model.build_scope(lambda:True):
                current[0]=False
                assert list(model.embed(['inner']))==['inner']
            list(model.embed(['outer']))
    assert list(model.embed(['normal']))==['normal']


def test_window_keeps_verified_session_after_last_build_is_cancelled(monkeypatch):
    import gc
    import weakref
    import pdfchat_table_evidence as table
    entered=threading.Event();release=threading.Event();made=[];refs=[]
    class Engine:
        def __init__(self,**kwargs):made.append(1)
        def embed(self,items):return iter(items)
    def identity(model):return ('e'*64,1)
    class Index:
        def __init__(self):
            self.model,_=acquire_embedding(Engine,{},identity);refs.append(weakref.ref(self.model));self.is_ready=False
        def build(self,text):
            entered.set();assert release.wait(5);self.is_ready=True
    monkeypatch.setattr(app,'SemanticIndex',Index);monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:pytest.fail('stale index saved'))
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    w=types.SimpleNamespace(pdfs={'a':{'text':'first'}})
    worker=threading.Thread(target=app.App._build_semantic_index,args=(w,'a','first'))
    worker.start();assert entered.wait(5)
    with app.lock_mgr.acquire('pdf'):w.pdfs.pop('a')
    release.set();worker.join(5);assert not worker.is_alive()
    del worker;gc.collect()
    assert refs[0]() is w._semantic_model_keepalive
    later,_=acquire_embedding(Engine,{},identity)
    assert later is refs[0]() and made==[1]
    ref=refs[0];del later;del w;gc.collect();assert ref() is None


def test_cache_hit_keeps_only_verified_shared_session(monkeypatch):
    import pdfchat_table_evidence as table
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    verified,_=acquire_embedding(Engine,{},lambda m:('f'*64,1))
    unknown,_=acquire_embedding(Engine,{'other':1},lambda m:None)
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    w=types.SimpleNamespace(pdfs={'a':{'text':'a'},'b':{'text':'b'}})
    cache={'a':types.SimpleNamespace(is_ready=True,model=verified),'b':types.SimpleNamespace(is_ready=True,model=unknown)}
    monkeypatch.setattr(app,'load_index_from_disk',lambda path,*args:cache[path])
    app.App._build_semantic_index(w,'a','a')
    assert w.pdfs['a']['semantic_index'] is cache['a'] and w._semantic_model_keepalive is verified
    app.App._build_semantic_index(w,'b','b')
    assert w.pdfs['b']['semantic_index'] is cache['b'] and w._semantic_model_keepalive is verified


def test_new_job_for_same_record_supersedes_running_job(monkeypatch):
    import pdfchat_table_evidence as table
    entered=threading.Event();release=threading.Event();calls=[];saved=[]
    class Engine:
        def __init__(self,**kwargs):pass
        def embed(self,items):return iter(items)
    model,_=acquire_embedding(Engine,{},lambda m:('1'*64,1))
    class Index:
        def __init__(self):self.model=model;self.is_ready=False
        def build(self,text):
            calls.append(self)
            if len(calls)==1:entered.set();assert release.wait(5)
            self.is_ready=True
    monkeypatch.setattr(app,'SemanticIndex',Index);monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *args, **kwargs:saved.append(args[1]) or True)
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    record={'text':'same'};w=types.SimpleNamespace(pdfs={'a':record})
    one=threading.Thread(target=app.App._build_semantic_index,args=(w,'a','same'))
    two=threading.Thread(target=app.App._build_semantic_index,args=(w,'a','same'))
    one.start();assert entered.wait(3);token=record['_semantic_build_token'];two.start()
    deadline=time.monotonic()+3
    while record.get('_semantic_build_token') is token and time.monotonic()<deadline:time.sleep(.01)
    try:assert record.get('_semantic_build_token') is not token
    finally:release.set();one.join(5);two.join(5)
    assert not one.is_alive() and not two.is_alive() and len(calls)==2
    assert record['semantic_index'] is calls[1] and saved==[calls[1]]
