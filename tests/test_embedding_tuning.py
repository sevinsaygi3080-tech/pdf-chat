"""Embedding ayarları ve semantic unload testleri (işlik 5).

Ayar önceliği (env > config > varsayılan), pool batch enjeksiyonu,
ONNX oturumunun boşta bırakılıp lazy yeniden yüklenmesi ve disk cache
kimliğinin korunması (build kaynak koduna dokunulmama garantisi).
"""
import inspect
import os
from pathlib import Path

import pytest

import pdfchat_embedding_pool as pool
import pdfchat_models
import pdf_chat_app_v44 as v44

ROOT = Path(__file__).resolve().parent.parent


def os_environ_has(name: str) -> bool:
    return bool(os.environ.get(name))


@pytest.fixture
def clean_embedding_env(monkeypatch):
    names = ('PDFCHAT_EMBEDDING_THREADS', 'PDFCHAT_EMBEDDING_BATCH_SIZE',
             'PDFCHAT_EMBEDDING_IDLE_MINUTES')
    before = {n: os.environ.get(n) for n in names}
    for n in names:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setattr(v44, 'load_settings', lambda: {})
    yield
    # monkeypatch, test içinde izlenmeyen os.environ.setdefault değerlerini
    # geri almaz (kayıt yokken delenv undo'su atlar) → önceki durumu biz
    # geri yüklüyoruz; aksi halde ortam sonraki test dosyalarına sızar.
    for n in names:
        old = before[n]
        if old is None:
            os.environ.pop(n, None)
        else:
            os.environ[n] = old


def test_fastembed_kwargs_threads_env_ve_varsayilan(monkeypatch):
    monkeypatch.delenv('PDFCHAT_EMBEDDING_THREADS', raising=False)
    assert pdfchat_models.fastembed_kwargs()['threads'] == 2
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '1')
    assert pdfchat_models.fastembed_kwargs()['threads'] == 1
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '999')
    assert pdfchat_models.fastembed_kwargs()['threads'] == 16  # clamp
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', 'geçersiz')
    assert pdfchat_models.fastembed_kwargs()['threads'] == 2
    # Açık parametre env'den önceliklidir.
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '1')
    assert pdfchat_models.fastembed_kwargs(threads=4)['threads'] == 4


def test_embedding_settings_env_onceligi_ve_clamp(clean_embedding_env, monkeypatch):
    assert v44._embedding_settings() == (2, None, 10)  # varsayılanlar

    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '3')
    monkeypatch.setenv('PDFCHAT_EMBEDDING_BATCH_SIZE', '32')
    monkeypatch.setenv('PDFCHAT_EMBEDDING_IDLE_MINUTES', '0')
    assert v44._embedding_settings() == (3, 32, 0)

    monkeypatch.setenv('PDFCHAT_EMBEDDING_BATCH_SIZE', '9999')
    assert v44._embedding_settings()[1] == 512  # clamp
    monkeypatch.setenv('PDFCHAT_EMBEDDING_IDLE_MINUTES', 'cğer')
    assert v44._embedding_settings()[2] == 10  # geçersiz → varsayılan


def test_embedding_settings_config_ve_env_onceligi(clean_embedding_env, monkeypatch):
    monkeypatch.setattr(v44, 'load_settings',
                        lambda: {'embedding_threads': 1, 'embedding_batch_size': 8,
                                 'embedding_idle_minutes': 5})
    assert v44._embedding_settings() == (1, 8, 5)
    # Env varsa config yok sayılır.
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '4')
    assert v44._embedding_settings()[0] == 4


def test_apply_embedding_env_configten_env_yazar(clean_embedding_env, monkeypatch):
    monkeypatch.setattr(v44, 'load_settings',
                        lambda: {'embedding_threads': 2, 'embedding_batch_size': 24})
    v44._apply_embedding_env()
    import os
    assert os.environ['PDFCHAT_EMBEDDING_BATCH_SIZE'] == '24'
    assert 'PDFCHAT_EMBEDDING_IDLE_MINUTES' not in os.environ  # config'de yok
    # Env önceliği korunur: mevcut değer ezilmez.
    monkeypatch.setenv('PDFCHAT_EMBEDDING_THREADS', '7')
    v44._apply_embedding_env()
    assert os.environ['PDFCHAT_EMBEDDING_THREADS'] == '7'


def test_pool_batch_enjeksiyonu_build_varsayilanini_korur(monkeypatch):
    captured = []

    class FakeEngine:
        def embed(self, documents, *args, **kwargs):
            captured.append(dict(kwargs))
            return iter([])

    handle = pool.SharedEmbedding(FakeEngine())
    monkeypatch.setattr(pool, '_batch_size_default', None)
    list(handle.embed(['x'], batch_size=16))
    assert captured[-1] == {'batch_size': 16}  # ayar yok → çağıranın değeri

    list(handle.embed(['x']))
    assert 'batch_size' not in captured[-1]  # ayarsız enjeksiyon yok

    pool.set_embedding_batch_default(8)
    try:
        list(handle.embed(['x'], batch_size=16))
        assert captured[-1] == {'batch_size': 8}  # ayar override eder
        list(handle.embed(['x']))
        assert captured[-1] == {'batch_size': 8}
    finally:
        pool.set_embedding_batch_default(None)
    assert pool._batch_size_default is None


def test_semantic_cache_tarifi_dokunulmaz_kalir():
    """Batch/thread ayarları build kaynak kodunu değiştirmemeli (disk cache korunur).

    SemanticIndex.build kaynağı embedding kimliğine girer; 'batch_size=16'
    sabiti yerinde kalmalı. Batch ayarı SharedEmbedding katmanında uygulanır.
    """
    pytest.importorskip('fastembed')
    source = inspect.getsource(v44.SemanticIndex.build)
    assert 'batch_size=16' in source
    assert '_embedding_settings' not in source
    import pdfchat_semantic_compat
    assert pdfchat_semantic_compat.SEMANTIC_BUILD_RECIPE == \
        'token-bounded-weighted-by-codepoints-v2+e5-prefix-v1'


def test_unload_entegrasyonu_kaynak_duzeyinde():
    source = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'def _schedule_semantic_model_unload' in source
    assert 'def _unload_semantic_model' in source
    # Kurulum noktaları: build başlangıcı, install ve her gönderim (korunaklı).
    assert source.count('getattr(self, "_schedule_semantic_model_unload"') == 3
    assert 'from merged_auxiliary_modules import release_resolver_model' in source
    resolver = (ROOT / 'src' / 'merged_auxiliary_modules.py').read_text(encoding='utf-8')
    assert 'def release_model' in resolver and 'def release_resolver_model' in resolver
    # Resolver artık thread sayısını env'den alır (sabit 2 zorunlu değil).
    assert 'fastembed_kwargs(model_name, threads=2)' not in resolver


def test_gercek_model_release_ve_lazy_yeniden_yukleme(monkeypatch):
    """Gerçek ONNX oturumu: build → release → arama otomatik yeniden yükler.

    Koşturucu model yolunu PDFCHAT_TEST_FASTEMBED ile verir (conftest
    PDFCHAT_BUNDLED_FASTEMBED'i test başına temizlediği için).
    """
    bundled = os.environ.get('PDFCHAT_TEST_FASTEMBED', '').strip()
    if not bundled or not Path(bundled).is_dir():
        pytest.skip('Gömülü model yolu yok (PDFCHAT_TEST_FASTEMBED)')
    monkeypatch.setenv('PDFCHAT_BUNDLED_FASTEMBED', bundled)
    idx = v44.SemanticIndex()
    idx.build('Deniz kıyısı uzundur. Dalga sesi yükselir.\fİkinci sayfada orman başlar. Ağaçlar yeşildir.')
    assert idx.is_ready
    assert idx.model is not None
    idx.model = None  # unload benzetimi
    results = idx.search_detailed('deniz kıyısı', 3)
    assert results, 'unload sonrası arama boş döndü'
    assert idx.model is not None  # lazy yeniden yüklendi
