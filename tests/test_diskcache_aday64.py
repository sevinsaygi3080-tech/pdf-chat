"""aday-64: A1-diskcache hardening — (b) pickle-çıkar + (a) 0700 + kapsama.

Kanıt-dosyası: dogrulama/dis-rapor-5-dogrulamasi-20261111.md (A1-bölümü).
- _pdf_cache değerleri artık JSON-string ("pdf-pages-v4:json:" kimliği);
  eski v3/pickle girdileri okunmaz (anahtar değişti; üzerine yazılır).
- _VectorDiskCache meta yalnız meta.json (diskcache/pickle yolu kalktı);
  bozuk meta.json → (None, None) güvenli-yeniden-build.
- cache-dizinleri 0700 (çok-kullanıcılı-okuma-sızıntısı kapanır).
AYNI-process kuralı: lifecycle + inceleme_yamalari ile birlikte koşulmalı.
"""
import json
import os
import stat as _stat
import sys
import types
from pathlib import Path

import pytest

import merged_auxiliary_modules as aux

ROOT = Path(__file__).resolve().parent.parent

try:
    import diskcache
    _DISKCACHE_VAR = True
except ImportError:  # Docker'da var; sandbox-testinde kurulur
    _DISKCACHE_VAR = False

pytestmark = pytest.mark.skipif(not _DISKCACHE_VAR, reason="diskcache gerekli")


def _mini_pdf(yol, etiket):
    import fitz
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), etiket)
        doc.save(str(yol))


def _cache_kur(monkeypatch, tmp_path):
    cache = diskcache.Cache(str(tmp_path / "cache"))
    monkeypatch.setattr(aux, "_pdf_cache", cache)
    monkeypatch.setattr(aux, "DISKCACHE_PATCH_AVAILABLE", True)
    return cache


def test_pdf_cache_json_roundtrip_ve_pickle_yok(monkeypatch, tmp_path):
    pdf = tmp_path / "belge.pdf"
    _mini_pdf(pdf, "ADAY64 ICERIK")
    cache = _cache_kur(monkeypatch, tmp_path)
    metin, sayfa = aux.read_pdf_cached(str(pdf))
    assert "ADAY64 ICERIK" in metin and sayfa == 1
    _, _, anahtar = aux._pdf_text_cache_identity(str(pdf))
    ham = cache.get(anahtar)
    assert isinstance(ham, str), "değer JSON-string olmalı (pickle-yok)"
    kayit = json.loads(ham)
    assert kayit["pages"] == 1 and "ADAY64 ICERIK" in kayit["text"]
    # ikinci-okuma cache'ten (kimlik-anahtarı değişmedi) aynı-sonuç
    metin2, sayfa2 = aux.read_pdf_cached(str(pdf))
    assert (metin2, sayfa2) == (metin, sayfa)


def test_pdf_cache_bozuk_json_guvenli_rebuild(monkeypatch, tmp_path):
    pdf = tmp_path / "belge.pdf"
    _mini_pdf(pdf, "REBUILD HEDEFI")
    cache = _cache_kur(monkeypatch, tmp_path)
    aux.read_pdf_cached(str(pdf))
    _, _, anahtar = aux._pdf_text_cache_identity(str(pdf))
    cache.set(anahtar, "{BOZUK-JSON", expire=86400 * 7)
    metin, sayfa = aux.read_pdf_cached(str(pdf))
    assert "REBUILD HEDEFI" in metin and sayfa == 1
    assert isinstance(cache.get(anahtar), str)  # üzerine-temiz-JSON-yazıldı


def test_v3_pickle_girdileri_asla_oku(monkeypatch, tmp_path):
    """Eski pickle-türünde v3 girdisi: yeni kod anahtar-düzeyinde yok-sayar."""
    pdf = tmp_path / "belge.pdf"
    _mini_pdf(pdf, "YENI KIMLIK")
    cache = _cache_kur(monkeypatch, tmp_path)
    bayat = dict(cache)
    cache.set("pdf-pages-v3:saldirgan-anahtari",
              {"text": "<enjekte-edilen>", "pages": 999}, expire=86400 * 7)
    metin, sayfa = aux.read_pdf_cached(str(pdf))
    assert "<enjekte-edilen>" not in metin and sayfa == 1
    assert "YENI KIMLIK" in metin


def test_vector_cache_json_roundtrip_ve_corrupt_recovery(tmp_path):
    cache = aux._VectorDiskCache(str(tmp_path))
    assert _stat.S_IMODE(cache._dir.stat().st_mode) & 0o077 == 0, "0700-olmalı"
    vektor = [[0.1, 0.2], [0.3, 0.4]]
    parcalar = [{"text": "parça-1", "page": 1}]
    cache.save("/yol/kitap.pdf", vektor, parcalar)
    meta_dosya = cache._dir / "meta.json"
    assert meta_dosya.exists()
    icerik = json.loads(meta_dosya.read_text(encoding="utf-8"))
    assert all(isinstance(v, (list, dict, str, int, float)) or v is None
               for v in _derin(icerik)), "meta.json yalnız JSON-türleri"
    vec, chunks = cache.load("/yol/kitap.pdf")
    assert chunks == parcalar and vec is not None
    cache.delete("/yol/kitap.pdf")
    assert cache.load("/yol/kitap.pdf") == (None, None)
    # bozuk meta.json → güvenli-boş-dönüş (recovery)
    meta_dosya.write_text("{BOZUK", encoding="utf-8")
    assert aux._VectorDiskCache(str(tmp_path))._meta == {}


def _derin(nesne):
    if isinstance(nesne, dict):
        for v in nesne.values():
            yield from _derin(v)
    elif isinstance(nesne, (list, tuple)):
        for v in nesne:
            yield from _derin(v)
    else:
        yield nesne


def test_gercek_cache_dizini_0700_ve_kaynak_pinleri():
    from merged_auxiliary_modules import _cache_dir
    mod = _stat.S_IMODE(_cache_dir.stat().st_mode)
    assert mod & 0o077 == 0, f"cache-dizini-{oct(mod)} — 0700-olmalı"
    kaynak = (ROOT / "src" / "merged_auxiliary_modules.py").read_text(encoding="utf-8")
    assert kaynak.count("_cache_dir.chmod(0o700)") == 1
    assert kaynak.count("self._dir.chmod(0o700)") == 1
    assert '"pdf-pages-v4:json:" + identity' in kaynak
    assert '"pdf-pages-v3:"' not in kaynak
    assert "kayit = json.dumps({\"text\": text, \"pages\": pages})" in kaynak
    # _VectorDiskCache gövdesinde diskcache-referansı kalmadı
    sinir_basi = kaynak.index("class _VectorDiskCache")
    sinir_sonu = kaynak.index("# RERANKER MANAGER", sinir_basi)
    assert "DISKCACHE_AVAILABLE" not in kaynak[sinir_basi:sinir_sonu]
    assert "diskcache.Cache(str(self._dir" not in kaynak[sinir_basi:sinir_sonu]
