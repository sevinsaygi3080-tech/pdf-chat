"""aday-41 bellek-tepesi pinleri: _pages birleşim-önbelleği + belge-çeviri akış-yazıcı.

Kurallar:
- _pages önbelleği: içerik eski algoritmayla birebir; dönüş kopya; build()
  önbelleği düşürür; table_candidate satırları sayfa metnine karışmaz.
- BelgeCeviriAkisYazici çıktısı belge_ceviri_html_yaz ile BAYT-birebir aynı
  (normal, boş ve 150+ sayfa grup-çipli yollar); vazgec() .part'ı siler.
"""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux


# ── yardımcılar ──────────────────────────────────────────────────────

def _eski_pages_algoritmasi(chunks, page_map, chunk_metadata):
    """Önbelleksiz referans: aday-41 öncesi _pages gövdesinin aynısı."""
    if not page_map:
        return list(chunks)
    max_page = max(page_map)
    page_texts = {}
    for i, page_idx in enumerate(page_map):
        if i < len(chunk_metadata) and chunk_metadata[i].get("table_candidate"):
            continue
        page_texts.setdefault(page_idx, "")
        page_texts[page_idx] += chunks[i] + "\n"
    return [page_texts.get(p, "").strip() for p in range(max_page + 1)]


def _bm25_kur(metin):
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    idx.build(metin)
    assert idx.is_ready
    return idx


METIN = ("--- Sayfa 1 ---\nKitaplar ve kitapların dünyası hakkında yazılar.\n\n"
         "İkinci paragraf: deniz ve orman ekosistemi.\f"
         "--- Sayfa 2 ---\nDeniz ve orman hakkında farklı bilgiler.\f"
         "--- Sayfa 3 ---\nDağ köylerinde yaşam farklıdır.")


# ── _pages birleşim-önbelleği: BM25PageIndexFast (canlı sınıf) ────────

def test_pages_onbellek_bm25_icerik_eski_algoritmayla_birebir():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx = _bm25_kur(METIN)
    beklenen = _eski_pages_algoritmasi(idx._chunks, idx._page_map, idx._chunk_metadata)
    assert idx._pages == beklenen
    assert idx._pages == idx._pages  # iki erişim aynı


def test_pages_onbellek_bm25_donus_kopyadir():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx = _bm25_kur(METIN)
    pages = idx._pages
    pages[0] = "BOZULDU"
    assert idx._pages[0] != "BOZULDU"      # çağıran mutasyonu önbelleği bozmaz
    assert idx._pages is not idx._pages    # her erişimde taze liste


def test_pages_onbellek_bm25_build_onbelleği_düşürür():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx = _bm25_kur(METIN)
    ilk = idx._pages
    assert len(ilk) >= 3
    baska = ("--- Sayfa 1 ---\nTamamen başka konu: uzay gözlemleri.\f"
             "--- Sayfa 2 ---\nTeleskop ve yıldızlar hakkında.")
    idx.build(baska)
    son = idx._pages
    assert son != ilk
    beklenen = _eski_pages_algoritmasi(idx._chunks, idx._page_map, idx._chunk_metadata)
    assert son == beklenen


def test_pages_onbellek_bm25_table_candidate_sayfaya_karışmaz():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx = _bm25_kur(METIN)
    # İlk chunk'a table_candidate işareti koy: sayfa-1 metninden düşmeli
    idx._chunk_metadata[0] = dict(idx._chunk_metadata[0])
    idx._chunk_metadata[0]["table_candidate"] = True
    idx._pages_onbellek = None
    pages = idx._pages
    assert idx._chunks[0] not in pages[0]
    beklenen = _eski_pages_algoritmasi(idx._chunks, idx._page_map, idx._chunk_metadata)
    assert pages == beklenen


# ── _pages birleşim-önbelleği: SemanticIndex ─────────────────────────

def test_pages_onbellek_semantik_icerik_ve_kopya_koruma():
    pytest.importorskip("fastembed")
    idx = object.__new__(app.SemanticIndex)  # __init__'i atla (model yükleme yok)
    idx._chunks = ["A metni", "B metni", "C satırı"]
    idx._page_map = [0, 0, 1]
    idx._chunk_metadata = [{}, {"table_candidate": True}, {}]
    beklenen = _eski_pages_algoritmasi(idx._chunks, idx._page_map, idx._chunk_metadata)
    assert beklenen[0] == "A metni" and "B metni" not in beklenen[0]
    pages = idx._pages
    assert pages == beklenen
    pages[1] = "BOZULDU"
    assert idx._pages[1] != "BOZULDU"


def test_pages_onbellek_semantik_eski_pickle_uyumlulugu():
    pytest.importorskip("fastembed")
    """_pages_onbellek alanı olmayan örnek (eski pickle) de çalışmalı."""
    idx = object.__new__(app.SemanticIndex)
    idx._chunks = ["tek"]
    idx._page_map = [0]
    idx._chunk_metadata = [{}]
    assert not hasattr(idx, "_pages_onbellek")
    assert idx._pages == ["tek"]
    assert idx._pages == ["tek"]


def test_pages_onbellek_semantik_bos_page_map_chunks_dondurur():
    pytest.importorskip("fastembed")
    idx = object.__new__(app.SemanticIndex)
    idx._chunks = ["x", "y"]
    idx._page_map = []
    idx._chunk_metadata = []
    assert idx._pages == ["x", "y"]


# ── BelgeCeviriAkisYazici: bayt-birebir çıktı ────────────────────────

SATIRLAR = [
    (1, "Kitaplar ve kitapların <dünyası> & 'yazılar'.\n\nİkinci paragraf.",
     "Books and the <world> & 'writings'."),
    (2, "", "Boş özgün sayfa."),
    (3, "Üçüncü sayfa © ümidi 100%", "Third page © hope 100%"),
]


def _iki_yolla_yaz(tmp_path, pdf_adi, kaynak, hedef, satirlar):
    eski = tmp_path / "eski.html"
    akis = tmp_path / "akis.html"
    assert app.belge_ceviri_html_yaz(pdf_adi, kaynak, hedef, satirlar, eski)
    yaz = app.BelgeCeviriAkisYazici()
    for n, o, c in satirlar:
        yaz.satir_ekle(n, o, c)
    assert yaz.bitir(pdf_adi, kaynak, hedef, akis)
    return eski.read_bytes(), akis.read_bytes()


def test_akis_yazici_bayt_birebir(tmp_path):
    eski, akis = _iki_yolla_yaz(tmp_path, "Deneme Belge.pdf", "tr", "en", SATIRLAR)
    assert eski == akis


def test_akis_yazici_bos_satirlar_bayt_birebir(tmp_path):
    eski, akis = _iki_yolla_yaz(tmp_path, "X.pdf", "tr", "en", [])
    assert eski == akis
    assert "Çevrilecek sayfa yok" in eski.decode("utf-8")


def test_akis_yazici_200_sayfa_grup_cipleri_bayt_birebir(tmp_path):
    buyuk = [(i, f"sayfa {i} özgün", f"page {i} trans") for i in range(1, 201)]
    eski, akis = _iki_yolla_yaz(tmp_path, "B.pdf", "tr", "en", buyuk)
    assert eski == akis
    # grup çipi gerçekten var (150+ yolu)
    assert "&ndash;" in eski.decode("utf-8")


def test_akis_yazici_sonra_part_kalmaz(tmp_path):
    _iki_yolla_yaz(tmp_path, "Deneme Belge.pdf", "tr", "en", SATIRLAR)
    parcalar = list(Path(app._belge_ceviri_klasoru()).glob(".belge-ceviri-*.part"))
    assert parcalar == []


def test_akis_yazici_vazgec_part_siler(tmp_path):
    yaz = app.BelgeCeviriAkisYazici()
    yaz.satir_ekle(1, "selam", "hello")
    assert yaz._part.exists()
    yaz.vazgec()
    assert not yaz._part.exists()
    parcalar = list(Path(app._belge_ceviri_klasoru()).glob(".belge-ceviri-*.part"))
    assert parcalar == []


def test_akis_yazici_sayfa_no_normalizasyonu_bayt_birebir(tmp_path):
    karisik = [(1, "a", "a"), ("2", "b", "b"), (None, "c", "c")]
    eski, akis = _iki_yolla_yaz(tmp_path, "K.pdf", "tr", "en", karisik)
    assert eski == akis


# ── kaynak-pinleri: worker akış-yazıcıyı kullanıyor ───────────────────

def test_belge_ceviri_worker_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app) + "\n" + Path(app.__file__).with_name(
        "pdfchat_belge_cevirisi_worker.py").read_text(encoding="utf-8")
    assert "yazici = BelgeCeviriAkisYazici()" in src
    assert "yazici.satir_ekle(sayfa_no, metin, cevirilen)" in src
    assert "satirlar.append((sayfa_no, metin, cevirilen))" not in src
    assert "if not yazici.bitir(" in src
    # yardımcılar tekdefalı: satır biçimi iki yerde kopyalanmamış
    assert src.count('f\'<tr id="sayfa-{sayfa_no}"><td class="s">\'') == 1
    # _pages önbelleği: üç sınıfta da getattr-korumalı giriş
    assert src.count('getattr(self, "_pages_onbellek", None)') == 2   # v44: semantic + yedek
    assert aux.BM25PageIndexFast._pages is not None
