"""Model setup exercises offline paths and failures without network access."""
import sys
import types
import pytest
import pdfchat_models as m


def fake_nltk(monkeypatch, tmp_path, download_result=True, create=False):
    monkeypatch.setenv('NLTK_DATA', str(tmp_path))
    # Ayna zinciri (pinli GitHub/Drive indirmesi) bu sözleşme testlerinde
    # bilinçli KAPALI: testler ağ erişemez; yalnız nltk.download davranışı
    # sınanır (ayna yolu ayrı testlerle sahte ağ üzerinden pinlenir).
    monkeypatch.setattr(m, '_nltk_aynadan_kopyala', lambda *a, **k: False)
    data = types.SimpleNamespace(path=[])
    calls = []
    def find(resource, paths):
        calls.append(('find', resource, paths))
        if not (tmp_path / resource).exists():
            raise LookupError(resource)
        return resource
    def download(package, **kwargs):
        calls.append(('download', package, kwargs))
        if create:
            (tmp_path / 'tokenizers/punkt_tab/turkish').mkdir(parents=True)
        return download_result
    data.find = find
    monkeypatch.setitem(sys.modules, 'nltk', types.SimpleNamespace(data=data, download=download))
    return calls


def test_nltk_false_return_is_not_success(monkeypatch, tmp_path):
    calls = fake_nltk(monkeypatch, tmp_path, False)
    with pytest.raises(RuntimeError, match='başarısız'):
        m.ensure_nltk()
    assert calls[-1][0] == 'download'


def test_nltk_download_must_be_findable_and_offline_never_downloads(monkeypatch, tmp_path):
    calls = fake_nltk(monkeypatch, tmp_path, True)
    with pytest.raises(LookupError):
        m.ensure_nltk()
    calls.clear()
    with pytest.raises(RuntimeError, match='bulunamadı'):
        m.ensure_nltk(download=False)
    assert not any(call[0] == 'download' for call in calls)


def test_nltk_success_and_reuse(monkeypatch, tmp_path):
    calls = fake_nltk(monkeypatch, tmp_path, True, create=True)
    assert m.ensure_nltk() == 'indirildi'
    assert m.ensure_nltk() == 'yüklü'
    assert sum(c[0] == 'download' for c in calls) == 1


def test_nltk_ayna_zinciri_tercih_edilir(monkeypatch, tmp_path):
    """Ayna varsa nltk.download (pinsiz sunucu) HİÇ çağrılmaz (2026-11-09)."""
    monkeypatch.setenv('NLTK_DATA', str(tmp_path))
    data = types.SimpleNamespace(path=[])
    calls = []
    def find(resource, paths):
        if not (tmp_path / resource).exists():
            raise LookupError(resource)
        return resource
    def download(package, **kwargs):
        calls.append(('download', package))
        return True
    data.find = find
    monkeypatch.setitem(sys.modules, 'nltk', types.SimpleNamespace(data=data, download=download))
    def sahte_ayna(package, dest):
        (tmp_path / 'tokenizers' / 'punkt_tab' / 'turkish').mkdir(parents=True, exist_ok=True)
        return True  # gerçek zincir zip'i açar; sözleşme için yeterli
    monkeypatch.setattr(m, '_nltk_aynadan_kopyala', sahte_ayna)
    assert m.ensure_nltk() == 'indirildi'
    assert not calls  # ayna kurtardı; pinsiz sunucuya çıkılmadı


def test_fastembed_download_then_local_and_real_vector_check(monkeypatch, tmp_path):
    monkeypatch.setenv('FASTEMBED_CACHE_DIR', str(tmp_path))
    calls = []
    available = False
    class Embedding:
        def __init__(self, **kw):
            nonlocal available
            calls.append(kw)
            if kw.get('local_files_only') and not available:
                raise ValueError('no cached snapshot')
            available = True
        def embed(self, texts):
            return iter([[1.0, 2.0]])
    monkeypatch.setitem(sys.modules, 'fastembed', types.SimpleNamespace(TextEmbedding=Embedding))
    assert m.ensure_fastembed() == 'indirildi'
    assert m.ensure_fastembed(download=False) == 'yüklü'
    assert all(c['cache_dir'] == str(tmp_path) for c in calls)
    assert [c.get('local_files_only', False) for c in calls] == [False, True]


def test_fastembed_offline_does_not_retry_network(monkeypatch, tmp_path):
    monkeypatch.setenv('FASTEMBED_CACHE_DIR', str(tmp_path))
    calls = []
    def fail(**kwargs):
        calls.append(kwargs)
        raise ValueError('missing tokenizer or model')
    monkeypatch.setitem(sys.modules, 'fastembed', types.SimpleNamespace(TextEmbedding=fail))
    with pytest.raises(RuntimeError, match='yerel önbellekte'):
        m.ensure_fastembed(False)
    assert len(calls) == 1 and calls[0]['local_files_only']


def test_fastembed_empty_vector_is_not_success(monkeypatch, tmp_path):
    monkeypatch.setenv('FASTEMBED_CACHE_DIR', str(tmp_path))
    class Embedding:
        def __init__(self, **kw): pass
        def embed(self, texts): return iter([])
    monkeypatch.setitem(sys.modules, 'fastembed', types.SimpleNamespace(TextEmbedding=Embedding))
    with pytest.raises(RuntimeError, match='boş vektör'):
        m.ensure_fastembed()


def test_spacy_model_is_loaded_not_just_meta_file(monkeypatch):
    def fail(name):
        raise OSError('model is broken')
    mod = types.ModuleType('spacy')
    mod.load = fail
    # Model kurulu görünür: bozuk model 'yok' sayılmamalı, hata yükselmeli.
    mod.util = types.SimpleNamespace(get_installed_models=lambda: ['xx_sent_ud_sm'])
    monkeypatch.setitem(sys.modules, 'spacy', mod)
    monkeypatch.setitem(sys.modules, 'spacy.util', mod.util)
    with pytest.raises(OSError):
        m.ensure_spacy()


def test_preloader_reports_model_failure(monkeypatch):
    import pdf_chat_app_v44 as app
    p = app.SystemDataPreloader()
    def fail(): raise ValueError('disk full')
    p._run_model_check('FastEmbed ONNX', fail)
    assert p.results['FastEmbed ONNX'].startswith('başarısız')
    assert 'disk full' in p.results['FastEmbed ONNX']


def test_semantic_download_error_releases_loading_flag(monkeypatch):
    import merged_auxiliary_modules as aux
    monkeypatch.setattr(aux, 'FASTEMBED_AVAILABLE', True)
    monkeypatch.setattr(aux, 'NUMPY_AVAILABLE', True)
    monkeypatch.setenv('PDFCHAT_AUTO_DOWNLOAD', '0')
    captured = []
    def fail(**kwargs):
        captured.append(kwargs)
        raise ValueError('bad cache')
    monkeypatch.setattr(aux, 'TextEmbedding', fail)
    engine = aux.SemanticSearchEngine(aux.TurkishLemmatizer())
    assert engine._ensure_loaded() is False
    assert engine._loading is False
    assert captured[0]['local_files_only'] is True
