"""Compact float32 cache snapshots, backward-compatible and independent."""
import pickle
import types
import numpy as np
import pytest
import pdf_chat_app_v44 as app
from test_semantic_cache_compatibility import stub_live_index


def sample():
    class Index:
        _cache_signature='a'*64
        _cache_dimension=3
        _chunks=['deniz','orman']
        _page_map=[0,1]
        _chunk_metadata=[{},{}]
        embeddings=np.array([[1.,.5,0.],[0.,1.,.25]],dtype=np.float32)
        @property
        def _pages(self):pytest.fail('unused page aggregation must not run during serialization')
    return Index()


def test_compact_cache_keeps_independent_float32_snapshot_without_duplicated_pages(monkeypatch):
    pytest.importorskip('fastembed')
    idx=sample();data=app._serialize_index(idx,'semantic')
    assert data['_ver']==3 and '_pages' not in data
    assert isinstance(data['_embeddings'],np.ndarray) and data['_embeddings'].dtype==np.float32
    assert data['_embeddings'].flags.c_contiguous and not np.shares_memory(data['_embeddings'],idx.embeddings)
    old=data['_embeddings'].copy();idx.embeddings[0,0]=42
    np.testing.assert_array_equal(data['_embeddings'],old)
    stub_live_index(monkeypatch);restored=app._deserialize_index(pickle.loads(pickle.dumps(data)),'semantic')
    assert restored is not None and restored.is_ready
    np.testing.assert_array_equal(restored.embeddings,old)
    assert restored._chunks==['deniz','orman'] and restored._page_map==[0,1]


def test_previously_saved_v3_list_cache_still_loads(monkeypatch):
    pytest.importorskip('fastembed')
    stub_live_index(monkeypatch);idx=sample();data=app._serialize_index(idx,'semantic')
    data['_embeddings']=idx.embeddings.tolist();data['_pages']=['deniz','orman']
    result=app._deserialize_index(data,'semantic')
    assert result is not None and result.is_ready
    np.testing.assert_array_equal(result.embeddings,idx.embeddings)


@pytest.mark.parametrize('value', [None, [[1,2,3]], [[1,2],[3,4,5]], [[1,2,3],[4,5,float('nan')]]])
def test_invalid_vectors_are_not_written(tmp_path,monkeypatch,value):
    idx=sample();idx.embeddings=value
    monkeypatch.setattr(app,'_INDEX_CACHE_DIR',str(tmp_path))
    assert not app.save_index_to_disk('a.pdf',idx,'semantic','text')
    assert not list(tmp_path.iterdir())


def test_float64_noncontiguous_embeddings_are_converted_independently(monkeypatch):
    pytest.importorskip('fastembed')
    idx=sample();idx.embeddings=np.array([[1.,2.,3.,4.,5.,6.],[7.,8.,9.,10.,11.,12.]],dtype=np.float64)[:,::2]
    data=app._serialize_index(idx,'semantic')
    assert data['_embeddings'].dtype==np.float32 and data['_embeddings'].flags.c_contiguous
    np.testing.assert_array_equal(data['_embeddings'],idx.embeddings.astype(np.float32))
    stub_live_index(monkeypatch);result=app._deserialize_index(data,'semantic')
    assert result is not None


def test_storage_avoids_per_float_python_objects():
    pytest.importorskip('fastembed')
    idx=sample();idx._chunks=['c']*2000;idx._page_map=[0]*2000;idx._chunk_metadata=[{} for _ in idx._chunks]
    idx._cache_dimension=384;idx.embeddings=np.arange(2000*384,dtype=np.float32).reshape(2000,384)
    data=app._serialize_index(idx,'semantic')
    compact=pickle.dumps(data,protocol=pickle.HIGHEST_PROTOCOL)
    old=dict(data);old['_embeddings']=idx.embeddings.tolist()
    previous=pickle.dumps(old,protocol=pickle.HIGHEST_PROTOCOL)
    assert len(compact) < len(previous)*.55
