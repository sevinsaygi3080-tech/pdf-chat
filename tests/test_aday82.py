"""aday-82: Poppler/PyPDF2 göçü (kullanıcı-getirilen dış-analiz; kod-kanıtı +
kullanıcı-onayı; iki-evre).

EVRE-A: PyPDF2 ölü-fallback → pypdf (requirements'ta zaten pypdf var;
PyPDF2 hiçbir requirements-dosyasında yoktu → üretimde zaten kurulu-değildi).
EVRE-B: pdf2image/Poppler → pypdfium2 (wheel-gömülü PDFium; BSD/Apache;
Dockerfile poppler-utils kalktı; 3-guard pypdfium2+yalnız-tesseract-sıçrar;
DPI-lever PDFCHAT_OCR_DPI korunur; PDFium thread-güvenliği →
_PDFIUM_REND_KILIDI ile tüm-çağrılar kilit-altında).

FONKSİYONEL-KANIT (analiz-tablosu sandbox-tekrarı): Türkçe-gömülü-font PDF
(DejaVuSans) → pypdf extract_text TAM (analiz: "tam eşleşti") + pypdfium2
render boyut=width*scale ve piksel-değişkenliği. Not: gömülü-olmayan
Helvetica'da her-iki-kütüphane bozuk-verir (analizin adil-değil-dersi) —
testler gömülü-font kullanır.
"""
import sys
import threading
import types
from pathlib import Path

import pytest

import pdf_chat_app_v44 as v44

V44SRC = Path(v44.__file__).read_text(encoding="utf-8")
BETIK = Path(v44.__file__).resolve().parents[1] / "pdf-chat.sh"
BETIKSRC = BETIK.read_text(encoding="utf-8")


# ── EVRE-A pinleri ──────────────────────────────────────────────────
def test_pypdf2_tamamen_gitti():
    assert "PyPDF2" not in V44SRC.replace("aday-82: PyPDF2 → pypdf", "")
    assert 'PDF_ENGINE = "pypdf"' in V44SRC
    assert 'elif PDF_ENGINE == "pypdf":' in V44SRC
    assert "_PypdfReader(f)" in V44SRC


def test_pdf2image_tamamen_gitti():
    temiz = "\n".join(l for l in V44SRC.splitlines()
                      if "# aday-82" not in l)
    assert "pdf2image" not in temiz
    assert "import pypdfium2 as pdfium" in V44SRC


def test_pdfium_kilidi_ve_dpi_lever():
    assert "_PDFIUM_REND_KILIDI = threading.Lock()" in V44SRC
    assert "with _PDFIUM_REND_KILIDI:" in V44SRC
    assert "scale=_ocr_dpi() / 72.0" in V44SRC  # PDFCHAT_OCR_DPI leveri yaşıyor


def test_dagitim_katmani():
    assert 'import pytesseract, pypdfium2, shutil; assert shutil.which("tesseract")' in BETIKSRC
    assert 'import pytesseract, pypdfium2, pymupdf4llm, shutil; assert shutil.which("tesseract")' in BETIKSRC
    assert "pdftoppm" not in BETIKSRC and "pdfinfo" not in BETIKSRC
    dockerfile = (BETIK.parent / "Dockerfile").read_text(encoding="utf-8")
    temiz_df = "\n".join(l for l in dockerfile.splitlines() if "# aday-82" not in l)
    assert "poppler-utils" not in temiz_df
    isteg = (BETIK.parent / "requirements-optional.txt").read_text(encoding="utf-8")
    assert "pdf2image>=" not in isteg  # eski-pin-gitti
    assert "pypdfium2>=" in isteg      # yeni-pin-var (yorum-filtresiz sürüm-satırı)


# ── FONKSİYONEL: Türkçe gömülü-font PDF ─────────────────────────────
def _turkce_pdf(tmp_path):
    import fitz
    font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if not font.exists():
        pytest.skip("DejaVu yok")
    yol = tmp_path / "turkce.pdf"
    doc = fitz.open()
    sayfa = doc.new_page()  # A4: 595×842 pt
    sayfa.insert_font(fontname="dv", fontfile=str(font))
    sayfa.insert_text((72, 100), "ğüşıöçİĞÜŞÖÇ Merhaba Çarşamba", fontname="dv", fontsize=14)
    doc.save(str(yol))
    doc.close()
    return yol


def test_pypdf_turkce_oku(tmp_path):
    import pypdf
    yol = _turkce_pdf(tmp_path)
    okuyucu = pypdf.PdfReader(str(yol))
    assert not okuyucu.is_encrypted
    metin = okuyucu.pages[0].extract_text()
    assert "ğüşıöç" in metin and "Çarşamba" in metin


def test_pypdfium2_render_boyut_ve_piksel(tmp_path):
    import pypdfium2 as pdfium
    yol = _turkce_pdf(tmp_path)
    olcek = 150 / 72.0
    belge = pdfium.PdfDocument(str(yol))
    try:
        assert len(belge) == 1
        resim = belge[0].render(scale=olcek).to_pil()
    finally:
        belge.close()
    beklenen = (round(595 * olcek), round(842 * olcek))
    assert abs(resim.width - beklenen[0]) <= 1 and abs(resim.height - beklenen[1]) <= 1
    gri = resim.convert("L")
    dusuk, yuksek = gri.getextrema()
    assert dusuk < yuksek  # boş-değil: piksel-değişkenliği var


def test_ocr_fallback_pypdfium2_ile_ugrar(monkeypatch):
    # sahte pytesseract + GERÇEK pypdfium2 (fitz-PDF ile) → uçtan-uca yol
    fake_pt = types.ModuleType("pytesseract")
    fake_pt.get_tesseract_version = lambda: "5.0"
    fake_pt.image_to_string = lambda img, **kw: "OCR ÇIKTI ğüşıöç"
    monkeypatch.setitem(sys.modules, "pytesseract", fake_pt)
    monkeypatch.setattr(v44, "iscten_after", lambda w, ms, fn, *a: None)
    yol = _turkce_pdf(Path(temp_dir := __import__("tempfile").mkdtemp()))
    try:
        pencere = types.SimpleNamespace(_show_prog_indeterminate=None)
        sonuc = v44.App._try_ocr_fallback(pencere, str(yol), "", 1)
        assert "OCR ÇIKTI ğüşıöç" in sonuc and "--- Sayfa 1 ---" in sonuc
    finally:
        yol.unlink(missing_ok=True)


def test_dockerfile_devam_satiri_yorum_yasak():
    """aday-82a (kullanıcı-build-hatası): Dockerfile'da "\\"-sonlu satırdan sonra
    yorum olamaz (satır-ortası '#' yorum-değildir; BuildKit parse-error).
    İki-kural: (1) "\\"-sonlu satırda son "\\"-sonrası yalnız boşluk;
    (2) devam-beklerken '\\' ile BAŞLAYAN satır geçersiz (aday-82-L15-repro)."""
    satirlar = BETIK.with_name("Dockerfile").read_text(encoding="utf-8").splitlines()
    devam = False
    for no, satir in enumerate(satirlar, 1):
        temiz = satir.rstrip()
        if (not devam) and temiz.lstrip().startswith(("&&", "||")):
            raise AssertionError(f"Dockerfile L{no}: açık-devam yokken '&&/||' "
                                 f"ile başladı → {satir!r}")
        if temiz.endswith("\\"):
            kuyruk = temiz[temiz.rfind("\\") + 1:]
            assert kuyruk.strip() == "", (f"Dockerfile L{no}: '\\' sonrası "
                                          f"yorum/metin yasak → {satir!r}")
            devam = True
        elif temiz.lstrip() and not temiz.lstrip().startswith("#"):
            devam = False
