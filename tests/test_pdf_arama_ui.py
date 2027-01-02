"""PDF içi kelime arama Türkçe büyük/küçük harf katlamasını korumalı."""
from __future__ import annotations

from pdfchat_arama_ui import _pdf_arama_eslesmeleri


def test_pdf_aramasi_turkce_buyuk_harfleri_eslestirir():
    pdfs = {
        "a.pdf": {"text": "İSTANBUL ve IŞIK üzerine bir not"},
        "b.pdf": {"text": "başka bir belge"},
    }

    eslesmeler = _pdf_arama_eslesmeleri(pdfs, "istanbul")

    assert len(eslesmeler) == 1
    yol, metin, konum = eslesmeler[0]
    assert yol == "a.pdf"
    assert metin.startswith("İSTANBUL")
    assert konum == 0


def test_pdf_aramasi_turkce_i_ve_noktasiz_i_eslestirir():
    pdfs = {"a.pdf": {"text": "Işık hızı ve ısı"}}

    eslesmeler = _pdf_arama_eslesmeleri(pdfs, "ışık")

    assert len(eslesmeler) == 1
    assert eslesmeler[0][0] == "a.pdf"
    assert eslesmeler[0][1] == "Işık hızı ve ısı"


def test_pdf_aramasi_ingilizce_buyuk_i_eslestirir():
    pdfs = {"a.pdf": {"text": "Istanbul is a city"}}

    eslesmeler = _pdf_arama_eslesmeleri(pdfs, "istanbul")

    assert len(eslesmeler) == 1
    assert eslesmeler[0][0] == "a.pdf"


def test_pdf_aramasi_ayristirilmis_noktali_i_eslestirir_ve_konumu_dogru_verir():
    metin = "önce " + "I\u0307STANBUL" + " sonra"
    pdfs = {"a.pdf": {"text": metin}}

    eslesmeler = _pdf_arama_eslesmeleri(pdfs, "istanbul")

    assert len(eslesmeler) == 1
    assert eslesmeler[0][2] == metin.index("I\u0307STANBUL")


def test_pdf_aramasi_bos_sorgu_ve_bozuk_kayitlarda_guvenli():
    pdfs = {
        "bozuk.pdf": {"text": 123},
        "bos.pdf": {"text": ""},
        "normal.pdf": {"text": "aranan kelime"},
    }

    assert _pdf_arama_eslesmeleri(pdfs, "   ") == []
    assert [e[0] for e in _pdf_arama_eslesmeleri(pdfs, "aranan")] == ["normal.pdf"]
