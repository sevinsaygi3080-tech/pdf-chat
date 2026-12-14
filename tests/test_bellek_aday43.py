"""aday-43 bellek-pinleri: semantik fp16 yerleşik-depolama + yerinde normalizasyon.

Ölçüm-girvi (tests/benchmark_fp16_recall.py): gerçek modelle recall@10
100/100, maks-skor-delta 5.4e-5 — eşik 1e-3'ün altında. Bu dosya davranış
değişmezlerini pinler:
- build: FAISS varsa yerinde normalizasyon (normed geçici-kopyası yok);
  her iki yolda da yerleşik vektörler fp16.
- cache: disk anlık görüntüsü fp32 (birebir yükseltme); okuyucu fp16'ya
  indirger — eski (ham-fp32) önbellekler de yüklenir.
- NumPy-fallback sorgu-yolu fp32'ye yükseltir; fp16 ↔ fp32 sonuçlar uyumlu.
"""
import numpy as np
import pytest

import pdf_chat_app_v44 as app


def _bos_semantik():
    idx = object.__new__(app.SemanticIndex)  # __init__'i atla (model yok)
    idx.embeddings = None
    idx._chunks = []
    idx._page_map = []
    idx._chunk_metadata = []
    idx._faiss_index = None
    idx._faiss_norm = False
    idx._cache_signature = None
    idx._cache_dimension = None
    return idx


def _stub_model(dim=4):
    """Deterministik sahte embedding modeli: cümle → sabit birim vektör."""

    class _Model:
        def embed(self, texts, batch_size=16):
            import hashlib as _hl
            for t in texts:
                v = np.zeros(dim, dtype=np.float32)
                # hash() rastgele-tohumlu — PYTHONHASHSEED koşumdan koşuma
                # vektörleri değiştirip score>0 süzgecini boşaltıyordu.
                kare = int.from_bytes(_hl.sha256(t.encode("utf-8")).digest()[:4], "big")
                v[kare % dim] = 1.0
                v[(len(t) * 7) % dim] += 0.5
                yield v / (np.linalg.norm(v) + 1e-9)
    return _Model()


def _hazir_idx(satir=5, dim=4, dtype=np.float32):
    idx = _bos_semantik()
    rng = np.random.default_rng(11)
    ham = rng.standard_normal((satir, dim)).astype(np.float32)
    idx.embeddings = ham.astype(dtype)
    idx._chunks = [f"parça {i} içeriği" for i in range(satir)]
    idx._page_map = [0] * satir
    idx._chunk_metadata = [{} for _ in range(satir)]
    idx.model = _stub_model(dim)
    return idx, ham


# ── fallback arama: fp16 ↔ fp32 sonuç uyumu ──────────────────────────

def test_fallback_arama_fp16_fp32_uyumlu():
    idx32, ham32 = _hazir_idx(dtype=np.float32)
    idx16, ham16 = _hazir_idx(dtype=np.float16)
    s32 = idx32.search_detailed("parça arama sorgusu", 5)
    s16 = idx16.search_detailed("parça arama sorgusu", 5)
    assert [r[0] for r in s32] == [r[0] for r in s16]      # aynı sıra
    assert [r[2] for r in s32] == pytest.approx([r[2] for r in s16], abs=1e-3)
    # yerleşik fp16 gerçekten fp16
    assert idx16.embeddings.dtype == np.float16
    # sorgu-yolunda yerleşik dizi değişmiyor (upcast kopya)
    once = idx16.embeddings.copy()
    idx16.search_detailed("başka sorgu", 3)
    assert idx16.embeddings.dtype == np.float16
    assert idx16.embeddings.tobytes() == once.tobytes()


def test_fallback_arama_fp16_normlar_dogru():
    """Upcast normları fp32 hassasiyetinde: cosine skorlar fp32 tabanla eş."""
    idx32, _ = _hazir_idx(dtype=np.float32)
    idx16, _ = _hazir_idx(dtype=np.float16)
    r32 = idx32.search_detailed("deterministik sorgu", 5)
    r16 = idx16.search_detailed("deterministik sorgu", 5)
    for (_i32, _p32, sk32, _t32), (_i16, _p16, sk16, _t16) in zip(r32, r16):
        assert sk32 == pytest.approx(sk16, rel=2e-3, abs=2e-3)  # fp16 ham-gürültü bandı


# ── cache: fp32 anlık-görüntü, fp16 yerleşik ─────────────────────────

def test_serialize_fp16_den_fp32_anlik_goruntu(monkeypatch, tmp_path):
    pytest.importorskip("fastembed")
    idx, _ = _hazir_idx(dtype=np.float16)
    idx._cache_signature = "a" * 64
    idx._cache_dimension = 4
    data = app._serialize_index(idx, "semantic")
    emb = data["_embeddings"]
    assert emb.dtype == np.float32                      # disk hep fp32
    assert np.array_equal(emb, idx.embeddings.astype(np.float32))
    assert not np.shares_memory(emb, idx.embeddings)    # bağımsız kopya


def test_reader_fp16_indirger_ve_eski_fp32_yukler(monkeypatch):
    pytest.importorskip("fastembed")
    from test_semantic_cache_compatibility import stub_live_index
    stub_live_index(monkeypatch)  # SemanticIndex.__init__ stub (dim 3, imza a*64)
    ham = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.5], [0.25, 0.0, 1.0]], dtype=np.float16)
    idx = object.__new__(app.SemanticIndex)
    idx.embeddings = ham
    idx._chunks = ["deniz", "orman", "dağ"]
    idx._page_map = [0, 1, 1]
    idx._chunk_metadata = [{}, {}, {}]
    idx._cache_signature = "a" * 64
    idx._cache_dimension = 3
    data = app._serialize_index(idx, "semantic")
    assert data["_embeddings"].dtype == np.float32   # disk hep fp32

    restored = app._deserialize_index(data, "semantic")
    assert restored is not None and restored.is_ready
    assert restored.embeddings.dtype == np.float16   # okuyucu fp16'ya indirger
    assert np.array_equal(restored.embeddings.astype(np.float32),
                          ham.astype(np.float16).astype(np.float32))
    # eski fp32 önbellek (ham değerler) da fp16'ya iner
    eski = dict(data)
    eski["_embeddings"] = np.array([[2.0, 0.0, 1.0], [0.0, 3.0, 0.0],
                                    [1.0, 1.0, 1.0]], dtype=np.float32)
    restored2 = app._deserialize_index(eski, "semantic")
    assert restored2 is not None and restored2.embeddings.dtype == np.float16
    assert np.array_equal(restored2.embeddings.astype(np.float32), eski["_embeddings"])


# ── build: yerinde normalizasyon + fp16 (FAISS dalı sözlü incelenir) ─

def test_build_fp16_yerlestirir_ve_is_ready(monkeypatch):
    pytest.importorskip("fastembed")
    idx = _bos_semantik()
    idx.model = _stub_model(4)
    idx._cache_signature = None
    idx._cache_dimension = None
    metin = ("--- Sayfa 1 ---\nKitaplar ve kitapların dünyası hakkında yazılar.\n\n"
             "İkinci paragraf: deniz ve orman.\f"
             "--- Sayfa 2 ---\nDeniz ve orman hakkında farklı bilgiler.")
    idx.build(metin)
    assert idx.is_ready
    assert idx.embeddings.dtype == np.float16
    assert idx.embeddings.shape[0] == len(idx._chunks)
    assert np.isfinite(idx.embeddings.astype(np.float32)).all()
    sorgu = idx.search_detailed("parça 2 içeriği", 3)  # chunk-metniyle eş → kosinüs 1.0
    assert sorgu and all(isinstance(r[3], str) for r in sorgu)


def test_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app)
    # yerinde normalizasyon yalnız FAISS dalında, bir kez
    assert src.count("self.embeddings /= norms") == 1
    # eski 'normed' geçici-kopyası build'den kalktı
    assert "normed = (self.embeddings / norms).astype(np.float32)" not in src
    # fp16 yerleşimleri: build + reader (tam iki site)
    assert src.count("astype(np.float16)") == 2
    # fallback upcast
    assert src.count("np.asarray(self.embeddings, dtype=np.float32)") == 1
    # serialize fp32 anlık görüntüsü korunuyor
    assert "dtype=np.float32, order=\"C\", copy=True" in src
