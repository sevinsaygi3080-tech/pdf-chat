"""HTML metin düzeni: kelime sınırları, aralık ve baskın font seçimi."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))

import pdfchat_pdf_html as ph  # noqa: E402


def test_span_sinirlari_kelime_bozmaz_ve_aralik_ekler():
    spanlar = [
        {"text": "Keli", "bbox": (0, 0, 20, 10), "size": 12, "flags": 0},
        {"text": "me", "bbox": (20, 0, 40, 10), "size": 12, "flags": 0},
        {"text": "son", "bbox": (55, 0, 75, 10), "size": 12, "flags": 0},
    ]
    assert ph._spanlari_birlestir(spanlar) == "Kelime son"


def test_span_html_kalin_ve_egik_bicimi_korur():
    spanlar = [
        {"text": "kalin", "bbox": (0, 0, 30, 10), "size": 12, "flags": 16},
        {"text": "normal", "bbox": (34, 0, 70, 10), "size": 12, "flags": 0},
        {"text": "egik", "bbox": (76, 0, 100, 10), "size": 12, "flags": 2},
    ]
    assert ph._spanlari_birlestir(spanlar, html=True) == (
        "<strong>kalin</strong> normal <em>egik</em>"
    )


def test_rtl_ve_dikey_yonde_span_araligi():
    rtl = [
        {"text": "ikinci", "bbox": (50, 0, 80, 10), "size": 12, "flags": 0},
        {"text": "birinci", "bbox": (10, 0, 40, 10), "size": 12, "flags": 0},
    ]
    assert ph._spanlari_birlestir(rtl, yon=(-1.0, 0.0)) == "ikinci birinci"
    dikey = [
        {"text": "ust", "bbox": (0, 0, 10, 20), "size": 12, "flags": 0},
        {"text": "alt", "bbox": (0, 35, 10, 55), "size": 12, "flags": 0},
    ]
    assert ph._spanlari_birlestir(dikey, yon=(0.0, 1.0)) == "ust alt"


def test_font_adindan_kalin_algilanir():
    span = {"text": "kalin", "bbox": (0, 0, 30, 10), "size": 12,
            "flags": 0, "font": "DejaVuSans-Bold"}
    assert ph._spanlari_birlestir([span], html=True) == "<strong>kalin</strong>"


def test_ligaturler_normalize_edilir():
    assert ph._normalize_text("ﬁnal ﬀ ﬂ ﬃ") == "final ff fl ffi"


def test_css_araliklari_sola_hizali_ve_sade():
    kaynak = (KOK / "src" / "pdfchat_pdf_html.py").read_text(encoding="utf-8")
    assert "text-align: left" in kaynak
    assert "text-align: justify" not in kaynak
    assert "text-indent" not in kaynak
    assert "font-variant-ligatures: none" in kaynak
    assert '"serif":' in kaynak and '"sans":' in kaynak and '"mono":' in kaynak
