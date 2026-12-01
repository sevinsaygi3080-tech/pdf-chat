"""aday-59: markdown→HTML sertleştirmesi (dış-rapor-6'dan seçili-giriş).

Canlı-repro kanıtları (dış-rapor-6-dogrulamasi-20261112.md):
- RA1: ham <img>/<script> zaten kaçırılıyordu (XSS-yok; koruma-korunur)
- RA2: NUL-yer-tutucu-sahteciliği GERÇEK'ti → giriş-NUL-strip + satır-içi
  _MD_STASH_RE-doğrulaması ile kapanır
- RA3: kontrol-karakterleri (\\x07, \\x0b) çıktıya sızıyordu → giriş-strip
Kaynak: uploads/pdf_chat_app_v44-2.py hunk'ları (kopyalama-değil, seçili-giriş).
AYNI-process kuralı: bu-dosya + test_markdown_html_xss birlikte koşulmalı.
"""
from pathlib import Path

import pdf_chat_app_v44 as app

ROOT = Path(__file__).resolve().parent.parent


# ─────────────── canlı-repro regresyonları ───────────────

def test_ra1_html_kaçış_korunur():
    out = app._markdown_to_html_content(
        '<img src=x onerror=alert(1)> x\n<script>a</script>')
    assert "<img" not in out and "<script" not in out


def test_ra2_stash_sahteciliği_kapandı():
    # Kod-bloğu YOK: meşru <pre> üretilemez — sahte-anahtar stash'i tetikleyemez.
    out = app._markdown_to_html_content("satır-1\n\x00STASH0\x00\nson")
    assert "<pre>" not in out, "sahte-yer-tutucu gerçek-stash-HTML'ine dönüşemez"
    assert "<table" not in out and "<code>" not in out


def test_ra3_kontrol_karakterleri_atılır():
    out = app._markdown_to_html_content("a\x07b\x0bc")
    assert "\x07" not in out and "\x0b" not in out


def test_tablo_ve_kod_bloğu_yer_tutucusu_sağlam():
    out = app._markdown_to_html_content("| a | b |\n|---|---|\n| 1 | <x> |")
    assert "<th>a</th>" in out and "<td>&lt;x&gt;</td>" in out


# ─────────────── kaynak-pinleri ───────────────

def test_kaynak_pini():
    kaynak = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "_MD_STASH_RE = re.compile" in kaynak
    assert "_MD_KONTROL_RE = re.compile" in kaynak
    assert 'text = _MD_KONTROL_RE.sub("", str(text or ""))' in kaynak
    assert 'if "\\x00STASH" in line:' not in kaynak  # eski ham-kapı kalktı
    assert "def satir_isle(" in kaynak and "def metin_kacir(" in kaynak
    assert kaynak.count("def _markdown_to_html_content(") == 1
    assert 'log.debug("Semantik model bırakılamadı", exc_info=True)' in kaynak
