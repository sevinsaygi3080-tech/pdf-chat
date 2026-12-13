"""Fast BM25, offline token data, provided patch and optional GGUF regressions."""
import logging
import sys
import types
import pytest
import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app
import vnlp_patch as vnlp


class Echo:
    is_active = False
    def get_stem(self, text):
        return text


def sample_index():
    index = aux.BM25PageIndexFast(Echo())
    index.build(('kitap ansiklopedi okuma kütüphane ' * 4) + '\f' +
                ('deniz balık mercan kıyı ' * 4) + '\f' +
                ('dağ orman patika ağaç ' * 4))
    return index


def test_bm25s_retrieval_real_library_with_large_k_and_no_match():
    pytest.importorskip("bm25s")
    assert aux.BM25S_AVAILABLE, 'bm25s must be installed by default'
    index = sample_index()
    assert index.get_stats()['engine'] == 'bm25s'
    chunks = index.get_top_chunks('kitap', top_k=100)
    assert len(chunks) == 1
    assert chunks[0][1] == 0 and chunks[0][2] > 0
    assert index.get_top_pages('deniz', top_k=100) == [1]
    assert index.get_top_chunks('kelimebulunmuyor') == []
    assert index.get_top_chunks('kitap', top_k=0) == []


def test_old_rank_cache_is_upgraded_to_bm25s(monkeypatch):
    pytest.importorskip("rank_bm25")
    pytest.importorskip("bm25s")
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', False)
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    old = aux.BM25PageIndexFast(lemma)
    old.build(('kitap ansiklopedi okuma kütüphane ' * 4) + '\f' +
              ('deniz balık mercan kıyı ' * 4) + '\f' + ('dağ orman patika ağaç ' * 4))
    assert old.get_stats()['engine'] == 'rank_bm25_fallback'
    data = app._serialize_index(old, 'bm25')
    assert '_bm25_raw' in data
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', True)
    new = app._deserialize_index(data, 'bm25', lemma)
    assert new and new.get_stats()['engine'] == 'bm25s'
    assert new.get_top_pages('balık', 10) == [1]


def test_failed_bm25s_falls_back_and_empty_rebuild_clears_old(monkeypatch):
    pytest.importorskip("rank_bm25")
    class BadBM25:
        def index(self, *args, **kwargs): raise ValueError('broken index')
    monkeypatch.setattr(aux, 'bm25s', types.SimpleNamespace(BM25=BadBM25), raising=False)
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', True)
    index = sample_index()
    assert index.get_stats()['engine'] == 'rank_bm25_fallback'
    index.build('')
    assert not index.is_ready
    assert index.get_top_chunks('kitap') == []


def test_tiktoken_load_failure_falls_back(monkeypatch):
    def fail(*args, **kwargs): raise OSError('network unavailable')
    monkeypatch.setitem(sys.modules, 'tiktoken', types.SimpleNamespace(get_encoding=fail))
    monkeypatch.setattr(app, '_HF_TOKENIZER', None)
    monkeypatch.setattr(app, '_HF_TOKENIZER_CHECKED', False)
    assert app.estimate_tokens('Türkçe deneme metni') > 0


def test_tiktoken_encoding_is_available_offline(monkeypatch):
    import os
    tiktoken = pytest.importorskip("tiktoken")
    # Paketli önbellek yoksa (çıplak geliştirme ortamı) test anlamısızdır: atla.
    # Paketli ortamda env uygulama tarafından ayarlanır ve guard aynen geçerli kalır.
    if not os.environ.get("TIKTOKEN_CACHE_DIR"):
        pytest.skip("TIKTOKEN_CACHE_DIR paketli önbelleğe işaretlemiyor; çevrimdışı doğrulama paketli koşumda anlamlı (aday 28)")
    # Docker/AppImage set TIKTOKEN_CACHE_DIR to the packaged, hash-verified file.
    # This test harness sets it too; forbid any HTTP request during first load.
    import requests
    def no_network(*args, **kwargs): raise AssertionError('unexpected network')
    monkeypatch.setattr(requests, 'get', no_network)
    encoder = tiktoken.get_encoding('cl100k_base')
    assert encoder.decode(encoder.encode('Türkçe kitap')) == 'Türkçe kitap'


def test_user_vnlp_patch_import_and_script_detection():
    assert app.VNLP_PATCH_AVAILABLE
    assert app.vnlp_patch is vnlp
    assert vnlp.detect_script_type('Merhaba') == 'latin'
    assert vnlp.detect_script_type('مرحبا') == 'arabic'
    assert vnlp.detect_script_type('你好') == 'cjk'


def test_missing_gguf_is_informational_no_download(monkeypatch, caplog):
    monkeypatch.setattr(app, '_discover_gguf_models', lambda: [])
    p = app.SystemDataPreloader()
    with caplog.at_level(logging.INFO):
        p._check_gguf_model()
    assert p.results['GGUF model'].startswith('yok (isteğe bağlı')
    assert 'indirmek' not in caplog.text.lower()


def test_gguf_detection_is_file_presence_not_execution(monkeypatch, tmp_path):
    monkeypatch.setattr(app, '_SYSTEM_MODELS_DIR', str(tmp_path))
    monkeypatch.setattr(app, '_resolve_gguf_model_path', lambda *args: (False, ''))
    (tmp_path / 'model.GGUF').write_bytes(b'example-not-a-real-model')
    (tmp_path / 'not-a-file.gguf').mkdir()
    p = app.SystemDataPreloader()
    p._check_gguf_model()
    assert p.results['GGUF model'].startswith('bulundu (1 dosya:')
    assert 'çalışma doğrulanmadı' in p.results['GGUF model']
