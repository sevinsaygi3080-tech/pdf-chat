"""Tarama kalitesi + OCR ön kapısı testleri (sentetik PDF, gerçek ağ yok)."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pdfchat_tarama_kalitesi as t  # noqa: E402

fitz = pytest.importorskip("fitz")


def _metin_goruntusu(w=800, h=1100, *, blur=0.0, low_contrast=False):
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 18)
    except Exception:
        f = ImageFont.load_default()
    for i in range(24):
        d.text((50, 55 + i * 35),
               "Bu bir deneme metnidir; OCR kalite olcumu icin ornek satir.",
               fill=20, font=f)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    if low_contrast:
        im = Image.fromarray((128 + 0.2 * (np.asarray(im, dtype=np.float32) - 128))
                             .clip(0, 255).astype(np.uint8))
    return im


def _pdf_yaz(yol: Path, im: Image.Image, dpi: int = 150) -> None:
    doc = fitz.open()
    gen = im.width / dpi * 72
    yuk = im.height / dpi * 72
    page = doc.new_page(width=gen, height=yuk)
    pix = fitz.Pixmap(fitz.csGRAY, im.width, im.height, im.tobytes(), 0)
    page.insert_image(page.rect, pixmap=pix)
    doc.save(str(yol))
    doc.close()


def test_temiz_ve_bulanik_goruntu_metrikleri():
    temiz = t.goruntu_analiz(np.asarray(_metin_goruntusu()), dpi=300)
    assert temiz.status == "iyi" and temiz.score >= 80
    bulanik = t.goruntu_analiz(np.asarray(_metin_goruntusu(blur=2)), dpi=300)
    assert bulanik.status == "dusuk" and "bulanık" in " ".join(bulanik.issues)
    kontrast = t.goruntu_analiz(np.asarray(_metin_goruntusu(low_contrast=True)), dpi=300)
    assert kontrast.status in ("orta", "dusuk")
    bos = t.goruntu_analiz(np.full((800, 1000), 255, dtype=np.uint8), dpi=300)
    assert bos.status == "dusuk"


def test_pdf_metin_katmani_ve_taranmis_sayfa_ayrimi(tmp_path):
    metin_pdf = tmp_path / "metin.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Bu bir metin katmanli PDF sayfasidir. " * 4)
    doc.save(str(metin_pdf))
    doc.close()
    toplam, metinler, taranmis = t.pdf_sayfa_dokumu(metin_pdf)
    assert toplam == 1 and not taranmis and "metin" in metinler[0]

    tarama_pdf = tmp_path / "tarama.pdf"
    _pdf_yaz(tarama_pdf, _metin_goruntusu(), dpi=150)
    toplam, metinler, taranmis = t.pdf_sayfa_dokumu(tarama_pdf)
    assert toplam == 1 and taranmis == [1] and not metinler[0].strip()
    rapor = t.tarama_raporu(tarama_pdf, pages=taranmis)
    assert rapor.status in ("orta", "dusuk")
    assert rapor.pages[0].dpi is not None and 120 <= rapor.pages[0].dpi <= 170


def test_ocr_sayfa_ve_kapi(tmp_path):
    if not shutil.which("tesseract"):
        pytest.skip("tesseract yok")
    pdf_yol = tmp_path / "tarama.pdf"
    _pdf_yaz(pdf_yol, _metin_goruntusu(), dpi=250)
    toplam, metinler, taranmis = t.pdf_sayfa_dokumu(pdf_yol)
    assert taranmis == [1]
    sonuc = t.ocr_sayfa(pdf_yol, 1)
    assert not sonuc.bos and sonuc.error == ""
    assert sonuc.confidence > 40
    metin, rapor = t.ocr_ve_metin_birlestir(pdf_yol, metinler, taranmis)
    assert "deneme" in metin.lower() or "metnidir" in metin.lower()
    assert rapor.hedef_sayfa == 1 and rapor.ok_sayfa == 1
    assert rapor.durum in ("iyi", "orta")
    assert rapor.kapsama == 1.0


def test_ocr_bos_sayfa_kapisi(tmp_path):
    if not shutil.which("tesseract"):
        pytest.skip("tesseract yok")
    pdf_yol = tmp_path / "bos.pdf"
    _pdf_yaz(pdf_yol, Image.new("L", (500, 700), 255), dpi=150)
    sonuc = t.ocr_sayfa(pdf_yol, 1)
    assert sonuc.bos
    _, rapor = t.ocr_ve_metin_birlestir(pdf_yol, [""], [1])
    assert rapor.durum == "dusuk" and rapor.ok_sayfa == 0
