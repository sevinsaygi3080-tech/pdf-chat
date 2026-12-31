"""aday-210c: SemanticIntentResolver reload model çakışması testi.

`SemanticIntentResolver._ensure_loaded()` şablonları her zaman MiniLM (384-boyut)
ile embed eder. `resolve()` içindeki `release_model()` recovery yolu önce
`MODEL_NAME` (env, e5-large olabilir) ile modeli yeniden yükleyordu →
384-boyutlu şablonlar 1024-boyutlu sorguyle çarpardı.

Bu test gerçek model yüklemesini gerektirmez: `TextEmbedding` mock'lanır ve
hiçbir durumda `MODEL_NAME`'den (env) farklı bir modelin yüklenmediği
doğrulanır.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

pytest.importorskip("fastembed")

import numpy as np
import merged_auxiliary_modules as aux
import pdfchat_models as m


class _SahteModel:
    """Mock fastembed TextEmbedding: model_name'i kaydeder, embed sabit döner."""

    def __init__(self, model_name: str, **kwargs):
        self.model_name = model_name
        self.kwargs = kwargs
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        return iter([[0.1, 0.2]] * len(texts))


def _kur(resolver: aux.SemanticIntentResolver, env_model: str | None):
    """Ortamı ve mock modeli kur."""
    import os

    if env_model is None:
        os.environ.pop("PDFCHAT_EMBEDDING_MODEL", None)
    else:
        os.environ["PDFCHAT_EMBEDDING_MODEL"] = env_model

    # importlib.reload ile MODEL_NAME env'den okunsun
    import importlib
    importlib.reload(m)

    # TextEmbedding mock'la
    aux.TextEmbedding = _SahteModel  # type: ignore[assignment]
    m.TextEmbedding = _SahteModel  # fastembed_kwargs içinde kullanılır

    resolver._model = None
    resolver._loaded = False
    resolver._template_embeddings = None
    resolver._template_labels = []

    return resolver


def teardown_module():
    import importlib
    import pdfchat_models as pm
    importlib.reload(pm)
    import merged_auxiliary_modules as am
    # Gerçek import'a geri dön (testler arasında sızdırmamak için)
    import pdfchat_models as m2
    am.TextEmbedding = m2.TextEmbedding  # type: ignore[assignment]


def test_ensure_loaded_her_zaman_minilm():
    """`_ensure_loaded()` env MODEL_NAME ne olursa olsun MiniLM yükler."""
    resolver = _kur(aux.SemanticIntentResolver(), "intfloat/multilingual-e5-large")

    assert resolver._ensure_loaded() is True
    assert resolver._model is not None
    assert resolver._model.model_name == (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    ), resolver._model.model_name
    assert resolver._loaded is True
    assert resolver._template_embeddings is not None
    assert len(resolver._template_labels) > 0


def test_release_model_sonrasi_reload_minilm():
    """`release_model()` sonrası `resolve()` MiniLM ile reload eder (e5 seçiliyken)."""
    resolver = _kur(aux.SemanticIntentResolver(), "intfloat/multilingual-e5-large")

    # İlk yükleme MiniLM olmalı
    assert resolver._ensure_loaded() is True
    assert resolver._model.model_name == (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )

    # Boşalt
    resolver.release_model()
    assert resolver._model is None

    # resolve reload yola çıkmalı, MiniLM ile
    resolver._loaded = True  # _ensure_loaded'ı atla, direkt reload yoluna gir
    resolver._template_embeddings = np.array([[0.1, 0.2], [0.3, 0.4]])
    resolver._template_labels = [("page_write", 1.0), ("general_search", 1.0)]

    sonuc = resolver.resolve("merhaba", top_k=2)
    assert isinstance(sonuc, list)
    assert resolver._model is not None
    assert resolver._model.model_name == (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    ), resolver._model.model_name


def test_model_name_degisikliginde_reload_minilm():
    """Env MODEL_NAME değiştirilse bile resolver şablonlarını MiniLM ile embed eder."""
    # Önce MiniLM
    resolver = _kur(aux.SemanticIntentResolver(), None)
    assert resolver._ensure_loaded() is True
    assert resolver._model.model_name == (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    resolver.release_model()

    # Sonra e5
    resolver2 = _kur(aux.SemanticIntentResolver(), "intfloat/multilingual-e5-large")
    assert resolver2._ensure_loaded() is True
    assert resolver2._model.model_name == (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    ), resolver2._model.model_name
