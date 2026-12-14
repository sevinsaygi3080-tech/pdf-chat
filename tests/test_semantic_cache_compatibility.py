"""A persisted semantic vector index must match its live embedding pipeline."""
import copy
import types
import numpy as np
import pytest
import pdf_chat_app_v44 as app


def fake_index(signature='a'*64):
    return types.SimpleNamespace(_chunks=['deniz','orman'],_page_map=[0,1],
        _chunk_metadata=[{},{}],_pages=['deniz','orman'],
        embeddings=np.array([[1.,0.,0.],[0.,1.,0.]],dtype=np.float32),
        _cache_signature=signature,_cache_dimension=3)


def stub_live_index(monkeypatch, signature='a'*64):
    def init(self):
        self._cache_signature=signature;self._cache_dimension=3
        self.model=types.SimpleNamespace(embed=lambda texts: iter([np.array([1.,0.,0.])]))
        self._faiss_index=None;self._faiss_norm=False;self.embeddings=None;self._chunks=[];self._page_map=[]
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app.SemanticIndex,'__init__',init)
    monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)


def test_legacy_semantic_cache_is_not_accepted(monkeypatch):
    stub_live_index(monkeypatch)
    legacy={'_type':'semantic','_ver':2,'_chunks':['one'], '_page_map':[0],
            '_chunk_metadata':[{}], '_embeddings':[[1.,2.,3.]]}
    assert app._deserialize_index(legacy,'semantic') is None


def test_cache_restores_only_matching_signature_and_reuses_verified_model(monkeypatch):
    pytest.importorskip('fastembed')
    stub_live_index(monkeypatch)
    data=app._serialize_index(fake_index(),'semantic')
    assert data['_ver']==3 and data['_embedding_signature']=='a'*64
    restored=app._deserialize_index(data,'semantic')
    assert restored is not None and restored.model is not None and restored.is_ready
    assert restored.search('deniz',1)==[0]
    stub_live_index(monkeypatch,'b'*64)
    incompatible=app._deserialize_index(data,'semantic')
    assert incompatible._semantic_cache_rebuild and not incompatible.is_ready and incompatible.embeddings is None
    stub_live_index(monkeypatch,None)
    incompatible=app._deserialize_index(data,'semantic')
    assert incompatible._semantic_cache_rebuild and not incompatible.is_ready


def test_uncertain_signature_is_never_serialized(monkeypatch,tmp_path):
    monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    assert app.save_index_to_disk('a.pdf',fake_index(None),'semantic','text') is False
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('value',[None,'',5,'a'*63,'g'*64,[]])
def test_bad_signature_rejected_before_loading_model(monkeypatch,value):
    data={'_type':'semantic','_ver':3,'_embedding_signature':value}
    def fail(self):pytest.fail('malformed cache must not instantiate embedding model')
    monkeypatch.setattr(app.SemanticIndex,'__init__',fail)
    assert app._deserialize_index(data,'semantic') is None


@pytest.mark.parametrize('broken', ['shape','width','nonfinite','chunks','pages','metadata'])
def test_semantic_cache_rejects_malformed_vectors_and_mapping(monkeypatch,broken):
    stub_live_index(monkeypatch);data=app._serialize_index(fake_index(),'semantic')
    if broken=='shape':data['_embeddings']=[[1,2,3]]
    elif broken=='width':data['_embeddings']=[[1,2],[1,2,3]]
    elif broken=='nonfinite':data['_embeddings'][0][0]=float('nan')
    elif broken=='chunks':data['_chunks']=['deniz',None]
    elif broken=='pages':data['_page_map']=[0,-1]
    else:data['_chunk_metadata']=[]
    assert app._deserialize_index(data,'semantic') is None


def test_signature_covers_real_model_files_backend_tokenizer_and_probe(tmp_path,monkeypatch):
    pytest.importorskip('fastembed')
    import pdfchat_semantic_compat as sc
    from tokenizers import Tokenizer,models
    tok=Tokenizer(models.WordLevel({'[UNK]':0,'one':1},unk_token='[UNK]'))
    tok.enable_truncation(max_length=128)
    for filename in ('weights.onnx','config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json'):
        (tmp_path/filename).write_text(filename)
    inner=types.SimpleNamespace(_model_dir=tmp_path,model_description=types.SimpleNamespace(model_file='weights.onnx'),tokenizer=tok)
    class Model:
        model_name=sc.MODEL_NAME
        model=inner
        offset=0
        def embed(self, texts, **kwargs):
            return iter([np.array([1.,2.,float(i+self.offset)],dtype=np.float32) for i,_ in enumerate(texts)])
    m=Model();a=sc.embedding_signature(m)
    assert len(a)==64 and sc.embedding_signature(m)==a
    m.offset=1;assert sc.embedding_signature(m)!=a;m.offset=0
    (tmp_path/'weights.onnx').write_text('changed');assert sc.embedding_signature(m)!=a
    (tmp_path/'weights.onnx').write_text('weights.onnx')
    tok.enable_truncation(max_length=64);assert sc.embedding_signature(m)!=a
    (tmp_path/'tokenizer.json').unlink()
    with pytest.raises((ValueError,OSError)):sc.embedding_signature(m)


def test_old_runtime_and_file_mutation_do_not_install_semantic_cache(monkeypatch,tmp_path):
    stub_live_index(monkeypatch,'a'*64);monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    path=tmp_path/'a.pdf';path.write_bytes(b'pdf'); index_text='document text'
    assert app.save_index_to_disk(str(path),fake_index(),'semantic',index_text)
    assert app.load_index_from_disk(str(path),'semantic',index_text) is not None
    stub_live_index(monkeypatch,'b'*64)
    incompatible=app.load_index_from_disk(str(path),'semantic',index_text)
    assert incompatible._semantic_cache_rebuild and incompatible.embeddings is None


def test_worker_reuses_checked_model_for_rebuild_not_stale_vectors(monkeypatch):
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    candidate=types.SimpleNamespace(is_ready=False,_semantic_cache_rebuild=True,model=object())
    built=[];saved=[]
    def build(text):built.append(text);candidate.is_ready=True
    candidate.build=build
    monkeypatch.setattr(app,'load_index_from_disk',lambda *args:candidate)
    monkeypatch.setattr(app,'SemanticIndex',lambda:pytest.fail('should reuse checked ONNX session'))
    monkeypatch.setattr(app,'save_index_to_disk',lambda *args, **kwargs:saved.append(args) or True)
    import pdfchat_table_evidence as table
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    record={'text':'loaded text'};window=types.SimpleNamespace(pdfs={'test.pdf':record})
    app.App._build_semantic_index(window,'test.pdf','loaded text')
    assert built==['loaded text'] and record['semantic_index'] is candidate and len(saved)==1
    assert not candidate._semantic_cache_rebuild


def test_failed_compat_check_keeps_in_memory_search_but_does_not_persist(monkeypatch,tmp_path):
    pytest.importorskip('fastembed')
    from tokenizers import Tokenizer,models
    import pdfchat_semantic_compat as sc
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=32)
    class FakeModel:
        model=types.SimpleNamespace(tokenizer=tokenizer)
        def embed(self,texts,batch_size=16):return iter([np.array([1.,2.,3.],dtype=np.float32) for _ in texts])
    monkeypatch.setenv('PDFCHAT_EMBED_ISLEM', 'yerel')  # aday-49: sahte-Engine yolu
    monkeypatch.setattr(app,'TextEmbedding',lambda **kwargs:FakeModel())
    monkeypatch.setattr(sc,'embedding_identity',lambda *a,**k: (_ for _ in ()).throw(ValueError('unverifiable')))
    monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)
    idx=app.SemanticIndex();idx.build('--- Sayfa 1 ---\nBir deneme metni.')
    assert idx.is_ready and idx._cache_signature is None and idx.search('deneme')
    monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    assert not app.save_index_to_disk('file.pdf',idx,'semantic','text')


def test_changed_after_build_disables_disk_caching(monkeypatch,tmp_path):
    pytest.importorskip('fastembed')
    from tokenizers import Tokenizer,models
    import pdfchat_semantic_compat as sc
    tokenizer=Tokenizer(models.WordLevel({'[UNK]':0},unk_token='[UNK]'));tokenizer.enable_truncation(max_length=32)
    class FakeModel:
        model=types.SimpleNamespace(tokenizer=tokenizer)
        def embed(self,texts,batch_size=16):return iter([np.array([1.,2.,3.],dtype=np.float32) for _ in texts])
    monkeypatch.setenv('PDFCHAT_EMBED_ISLEM', 'yerel')  # aday-49: sahte-Engine yolu
    monkeypatch.setattr(app,'TextEmbedding',lambda **kwargs:FakeModel());monkeypatch.setattr(app,'_FAISS_AVAILABLE',False)
    values=iter([('a'*64,3),('b'*64,3)])
    monkeypatch.setattr(sc,'embedding_identity',lambda *a,**k:next(values))
    idx=app.SemanticIndex();idx.build('--- Sayfa 1 ---\nBir deneme metni.')
    assert idx.is_ready and idx._cache_signature is None
    monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    assert not app.save_index_to_disk('file.pdf',idx,'semantic','text')
