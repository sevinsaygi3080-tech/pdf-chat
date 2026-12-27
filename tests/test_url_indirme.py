"""aday-38 pinleri: URL indirme — işçi-thread (donma-yok), bayt-sınırı,
content-type denetimi, üzerine-yazma-yok (_copy_file_to_user_dir).

Dış-rapor #4 (GERÇEK doğrulandı): requests.get ana-thread'de 30 sn donduruyor,
gövde sınırsız (header yoksa), içerik-tipi denetimsiz, mevcut belge sessizce
eziliyordu.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import pdf_chat_app_v44 as app

REPO_KOK = Path(__file__).resolve().parents[1]


def test_hedef_uretimi_content_type_pdf_ve_sorgu_soyulur():
    yol, ad = app._url_indirme_hedefi(
        "/tmp/pdfdir", "https://ornek.com/rapor.pdf?token=x", "application/pdf")
    assert yol == "/tmp/pdfdir/rapor.pdf"
    assert ad == "rapor.pdf"


def test_hedef_uretimi_octet_stream_ama_uzanti_pdf_kabul():
    _, ad = app._url_indirme_hedefi(
        "/tmp/pdfdir", "https://ornek.com/dosya.PDF", "application/octet-stream")
    assert ad == "dosya.PDF"


def test_hedef_uretimi_pdf_olmayan_icerik_reddedilir():
    with pytest.raises(ValueError):
        app._url_indirme_hedefi(
            "/tmp/pdfdir", "https://ornek.com/sayfa", "text/html; charset=utf-8")


def test_hedef_uretimi_uzantisiz_ada_pdf_ekler():
    _, ad = app._url_indirme_hedefi(
        "/tmp/pdfdir", "https://ornek.com/indir?file=rapor", "application/pdf")
    assert ad == "indir.pdf"


def test_hedef_uretimi_tehlikeli_karakterleri_temizler():
    _, ad = app._url_indirme_hedefi(
        "/tmp/pdfdir", "https://ornek.com/a<b>c.pdf", "application/pdf")
    assert ad == "a_b_c.pdf"


def test_hedef_uretimi_adsiz_yol_yedek_ad_uretir():
    _, ad = app._url_indirme_hedefi("/tmp/pdfdir", "https://ornek.com/", "application/pdf")
    assert ad.startswith("downloaded_") and ad.endswith(".pdf")


def test_kaynak_pinleri_isici_thread_sinir_ve_uzerine_yazma_yok():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    ui_src = (REPO_KOK / "src" / "pdfchat_url_indirme_ui.py").read_text(encoding="utf-8")
    assert 'name="url_indirici"' in ui_src                            # indirme işçi-thread'de
    assert "requests.get(url, timeout=30, stream=True)" not in src     # eski ana-thread çağrısı yok
    assert "requests.get(url, timeout=30, stream=True)" not in ui_src
    assert "_copy_file_to_user_dir(tmp_adi)" in ui_src                 # üzerine-yazmayan hedef
    assert "toplam > ust_sinir" in ui_src                              # bayt-sayaç sınırı
    assert "iscten_after(self, 0, _yukle)" in ui_src                   # UI köprüsü (aday-21)
