"""aday-91 F0+F1+F2: AGPL-göçü kapısı — fitz-yüzey-pini + pypdfium2 open + metin-çekirdeği.

F0 (yüzey-pini): src'teki ``fitz.*`` kullanım-envanteri KİLİTLİDİR (kurulu-
pymupdf'ten-okunan-sabitler + göç-kapsamı). Göç-sırasında-yeni-fitz-kullanımı
bu-pini-kırar → shim+test-bilinçli-güncellenir.
F1 (open-parite): PDFCHAT_PDF_ENGINE=pypdfium2 iken sys.modules['fitz'] =
pdfchat_pdfium_compat; open/len/page_count/[i]/is_encrypted/close/with +
istisna-hiyerarşisi pymupdf ile BİREBİR (subprocess — sys.modules-binding
süreç-geneldir). Fixture pypdf ile üretilir (göç-kanıtlı-araç).
Varsayılan-regresyon: PDFCHAT_PDF_ENGINE-yok → fitz is pymupdf (duran-davranış).
"""
import io
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest
from pypdf import PdfWriter

KOK = pathlib.Path(__file__).resolve().parents[1]
SRC = KOK / "src"


def _fixture_2sayfa() -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=200, height=300)
    w.add_blank_page(width=150, height=250)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def _fixture_sifreli() -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=200, height=300)
    w.encrypt("gizli")
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def _sp(kod: str, motor: str | None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    env["PDFCHAT_AUTO_DOWNLOAD"] = "0"
    if motor is None:
        env.pop("PDFCHAT_PDF_ENGINE", None)
    else:
        env["PDFCHAT_PDF_ENGINE"] = motor
    return subprocess.run([sys.executable, "-c", kod], capture_output=True,
                          text=True, env=env, timeout=120, cwd=str(KOK))


PARITE_KOD = """
import pdfchat_fitz_compat as fc
durum = fc.uygula()
import fitz
print("MOTOR:", fitz.__name__)
print("DURUM:", durum)
d = fitz.open(__import__("sys").argv[1])
assert len(d) == 2, len(d)
assert d.page_count == 2, d.page_count
assert d[0].number == 0 and d[1].number == 1
assert d.is_encrypted is False
r = d[0].rect
assert (r.x0, r.y0, r.x1, r.y1) == (0.0, 0.0, 200.0, 300.0), tuple(r)
# with-blok + close-paritesi
d.close()
d2 = fitz.open(__import__("sys").argv[1])
with d2 as _dok:
    assert len(_dok) == 2
print("PARITE-OK")
"""

ISTISNA_KOD = """
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
try:
    fitz.open(__import__("sys").argv[1])
    print("ISTISNA: YOK")
except Exception as e:
    print("ISTISNA:", type(e).__name__)
# hiyerarşi-pinleri (pymupdf-parite: Empty → FileData → RuntimeError)
assert issubclass(fitz.EmptyFileError, fitz.FileDataError)
assert issubclass(fitz.FileDataError, RuntimeError)
print("HIER-OK")
"""


# ════════════════ F0: yüzey-pini ════════════════

def test_91_f0_fitz_yuzey_envanteri_kilitli():
    envanter: dict[str, int] = {}
    for yol in SRC.glob("*.py"):
        if yol.name == "pdfchat_pdfium_compat.py":
            continue  # shim kendisi fitz-literali İÇERMEZ ama sınır-net
        for m in re.finditer(r"fitz\.([A-Za-z_]+)", yol.read_text(encoding="utf-8")):
            envanter[m.group(1)] = envanter.get(m.group(1), 0) + 1
    beklenen = {
        "open": 36, "Rect": 7, "TEXT_PRESERVE_WHITESPACE": 5,
        "TEXT_DEHYPHENATE": 5, "LINK_NAMED": 5, "TEXTFLAGS_TEXT": 4,
        "LINK_GOTO": 4, "Matrix": 5, "csRGB": 3, "csGRAY": 1,
        "FileDataError": 2, "EmptyFileError": 1,
    }
    assert envanter == beklenen, f"fitz-yüzeyi-değişti: {envanter}"


def test_91_f0_govde_methodlarini_sayar():
    # Document/Page-method yüzeyi (shim-yükümlülükleri): get_text/get_pixmap/
    # search_for/rect/number/page_count/is_encrypted kullanan-dosya-sayısı
    govde = {}
    for yol in SRC.glob("*.py"):
        if yol.name == "pdfchat_pdfium_compat.py":
            continue
        t = yol.read_text(encoding="utf-8")
        for ad in ("get_text(", "get_pixmap(", "search_for(", ".page_count",
                   "is_encrypted", ".rect"):
            govde.setdefault(ad, 0)
            govde[ad] += t.count(ad)
    assert govde["get_text("] >= 20        # metin-çekirdeği → F2
    assert govde["get_pixmap("] == 5       # render → F3 (yüzey-kilitli)
    assert govde["search_for("] >= 1       # görüntüleyici-araması → F2
    assert govde[".page_count"] >= 3       # F1-doküman-modeli
    assert govde["is_encrypted"] >= 2      # F1-open-parite


# ════════════════ F1: open-parite (subprocess) ════════════════

def test_91_f1_varyantli_motor_gatisi(tmp_path):
    pdf = tmp_path / "iki.pdf"
    pdf.write_bytes(_fixture_2sayfa())
    # varsayılan: pymupdf (duran-davranış)
    r0 = _sp(f"import sys; {PARITE_KOD}", motor=None)
    # sys.argv-karışıklığı: kod argv-kullanıyor → -c-arg şekli
    r0 = subprocess.run(
        [sys.executable, "-c",
         "import sys\n" + PARITE_KOD, str(pdf)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PDFCHAT_AUTO_DOWNLOAD": "0"})
    assert r0.returncode == 0, r0.stderr
    assert "MOTOR: pymupdf" in r0.stdout
    assert "PARITE-OK" in r0.stdout
    # pypdfium2-motoru: kapı-shim'e-bağlar; aynı-parite
    r1 = subprocess.run(
        [sys.executable, "-c",
         "import sys\n" + PARITE_KOD, str(pdf)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PDFCHAT_AUTO_DOWNLOAD": "0",
             "PDFCHAT_PDF_ENGINE": "pypdfium2"})
    assert r1.returncode == 0, r1.stderr
    assert "MOTOR: pdfchat_pdfium_compat" in r1.stdout
    assert "fitz → pypdfium2 bağlandı (aday-91 F1)" in r1.stdout
    assert "PARITE-OK" in r1.stdout


def test_91_f1_istisna_paritesi(tmp_path):
    bos = tmp_path / "bos.pdf"; bos.write_bytes(b"")
    bozuk = tmp_path / "bozuk.pdf"; bozuk.write_bytes(b"bu bir PDF degil - aday91")
    yok = tmp_path / "yok.pdf"
    for yol, beklenen in ((bos, "EmptyFileError"), (bozuk, "FileDataError"),
                          (yok, "FileNotFoundError")):
        for motor in (None, "pypdfium2"):
            r = subprocess.run(
                [sys.executable, "-c",
                 "import sys\n" + ISTISNA_KOD, str(yol)],
                capture_output=True, text=True,
                env={**os.environ, "PYTHONPATH": str(SRC),
                     "PDFCHAT_AUTO_DOWNLOAD": "0",
                     **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
            assert r.returncode == 0, r.stderr
            assert f"ISTISNA: {beklenen}" in r.stdout, (motor, yol, r.stdout)
            assert "HIER-OK" in r.stdout


def test_91_f1_sifreli_pdf_paritesi(tmp_path):
    sifreli = tmp_path / "sifreli.pdf"
    sifreli.write_bytes(_fixture_sifreli())
    kod = """
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(__import__("sys").argv[1])
assert d.is_encrypted is True
try:
    d[0]
    print("SAYFA: AÇILDI")
except ValueError:
    print("SAYFA: KİLİTLİ")
print("SIFRE-OK")
"""
    r0 = subprocess.run([sys.executable, "-c", kod, str(sifreli)],
                        capture_output=True, text=True,
                        env={**os.environ, "PYTHONPATH": str(SRC),
                             "PDFCHAT_AUTO_DOWNLOAD": "0"})
    r1 = subprocess.run([sys.executable, "-c", kod, str(sifreli)],
                        capture_output=True, text=True,
                        env={**os.environ, "PYTHONPATH": str(SRC),
                             "PDFCHAT_AUTO_DOWNLOAD": "0",
                             "PDFCHAT_PDF_ENGINE": "pypdfium2"})
    assert r0.returncode == 0 and r1.returncode == 0, (r0.stderr, r1.stderr)
    assert "SIFRE-OK" in r0.stdout and "SIFRE-OK" in r1.stdout
    # pymupdf kilitli-sayfa-erişiminde de Exception atar; shim ValueError
    assert "SAYFA:" in r0.stdout and "SAYFA: KİLİTLİ" in r1.stdout


def test_91_f1_metin_render_sinir_acikca():
    kaynak = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    for ad, faz in (("get_text", "F2"), ("search_for", "F2"),
                    ("get_pixmap", "F3")):
        assert f"aday-91 {faz}" in kaynak  # açık-sınır + faz-işareti


def test_91_f1_kapi_varyantli_idempotent(tmp_path):
    kod = """
import pdfchat_fitz_compat as fc
s1 = fc.uygula(); s2 = fc.uygula()
import fitz
print("IDEMP:", s1, "|", s2, "|", fitz.__name__)
"""
    r = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                       text=True,
                       env={**os.environ, "PYTHONPATH": str(SRC),
                            "PDFCHAT_AUTO_DOWNLOAD": "0",
                            "PDFCHAT_PDF_ENGINE": "pypdfium2"})
    assert r.returncode == 0, r.stderr
    assert "fitz → pypdfium2 bağlandı (aday-91 F1)" in r.stdout
    # ikinci-çağrı: idempotent — mevcut-kimliği-yeniden-bağlamaz (eski-pin-anlamı)
    assert "| fitz → pypdfium2 bağlı |" in r.stdout
    assert "| pdfchat_pdfium_compat" in r.stdout


# ════════════════ F2: metin-çekirdeği-paritesi ════════════════

def _f2_fixture() -> bytes:
    """88c-deseni: başlık/gövde-hiyerarşisi — fitz-ÜRETİM-kullanımı-ok (test-fikstürü)."""
    import fitz
    doc = fitz.open()
    sayfa = doc.new_page(width=420, height=600)
    sayfa.insert_text((40, 60), "Ana Bolum", fontsize=26, fontname="hebo")
    sayfa.insert_text((40, 130), "Alt Bolum", fontsize=20, fontname="hebo")
    sayfa.insert_text((40, 200), "Orta Baslik", fontsize=16)
    sayfa.insert_text((40, 340), "Kalin Kisa Satir", fontsize=13, fontname="hebo")
    sayfa.insert_text((40, 410), "Bu normal bir govde paragrafidir ve birkac kelime icerir.", fontsize=12)
    doc.save("/tmp/f2_fixture_91.pdf" if False else "/dev/null") if False else None
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        doc.save(tf.name, deflate=False)
        yol = tf.name
    doc.close()
    return pathlib.Path(yol).read_bytes()


F2_KOD = """
import json, sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1]); p = d[0]
t = p.get_text("text")
words = p.get_text("words")
dct = p.get_text("dict")
spans = [s for b in dct["blocks"] for l in b.get("lines", []) for s in l.get("spans", [])]
arama = [(round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)) for r in p.search_for("Bolum")]
print("F2JSON:" + json.dumps({
    "text": t.strip(),
    "words_text": [w[4] for w in words],
    "spans": [{"text": s["text"], "size": round(float(s["size"]), 1),
               "flags": int(s.get("flags", 0)), "font": s.get("font", "")} for s in spans],
    "arama": arama,
}, ensure_ascii=False))
d.close()
"""


def _f2_kos(motor: str | None, pdf_yolu: pathlib.Path) -> dict:
    r = subprocess.run(
        [sys.executable, "-c", "import sys\n" + F2_KOD, str(pdf_yolu)],
        capture_output=True, text=True, timeout=120,
        env={**os.environ, "PYTHONPATH": str(SRC),
             "PDFCHAT_AUTO_DOWNLOAD": "0",
             **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
    assert r.returncode == 0, r.stderr
    satir = [x for x in r.stdout.splitlines() if x.startswith("F2JSON:")]
    assert satir, r.stdout
    return json.loads(satir[0][7:])


def test_91_f2_metin_words_span_paritesi():
    import tempfile
    pdf_yolu = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    pdf_yolu.write_bytes(_f2_fixture())
    fitz_s = _f2_kos(None, pdf_yolu)
    shim_s = _f2_kos("pypdfium2", pdf_yolu)
    # 'text': normalize edilmiş-aynı
    assert fitz_s["text"] == shim_s["text"]
    # 'words': kelime-metinleri-sırayla-aynı
    assert fitz_s["words_text"] == shim_s["words_text"]
    # 'dict' span-analizi: size/font/flags-paritesi (88c-girdisi)
    assert fitz_s["spans"] == shim_s["spans"], (fitz_s["spans"], shim_s["spans"])
    # search_for: tek-esleşme; kutu-merkezleri-6pt-içinde
    assert len(fitz_s["arama"]) == len(shim_s["arama"]) >= 1
    (fx0, fy0, fx1, fy1), (sx0, sy0, sx1, sy1) = fitz_s["arama"][0], shim_s["arama"][0]
    assert abs((fx0 + fx1) / 2 - (sx0 + sx1) / 2) < 6
    assert abs((fy0 + fy1) / 2 - (sy0 + sy1) / 2) < 6
    pdf_yolu.unlink(missing_ok=True)


def test_91_f2_88c_pipeline_paritesi_html():
    """GERÇEK-88c: convert_pdf_to_html İKİ-motorla → aynı-başlık-etiket-dizisi."""
    import re as _re
    import subprocess as _sp
    import tempfile
    sys.path.insert(0, str(SRC))
    pdf_yolu = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    pdf_yolu.write_bytes(_f2_fixture())
    etiketler: dict[str, list[str]] = {}
    for motor in (None, "pypdfium2"):
        cikti = pdf_yolu.with_suffix(f".{motor or 'pymupdf'}.html")
        r = _sp.run(
            [sys.executable, "-c",
             "import sys\n"
             "import pdfchat_pdf_html as phtml\n"
             "ok, hata, n = phtml.convert_pdf_to_html(sys.argv[1], sys.argv[2])\n"
             "print('OK:', ok, '|', hata, '|', n)\n",
             str(pdf_yolu), str(cikti)],
            capture_output=True, text=True, timeout=180,
            env={**os.environ, "PYTHONPATH": str(SRC),
                 "PDFCHAT_AUTO_DOWNLOAD": "0",
                 "TIKTOKEN_CACHE_DIR": "/home/user/tiktoken-test",
                 **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
        assert r.returncode == 0, r.stderr
        assert "OK: True" in r.stdout, r.stdout
        html = cikti.read_text(encoding="utf-8")
        etiketler[str(motor)] = _re.findall(r"<(h1|h2|h3|h4|strong)[ >]", html)
    assert "h1" in etiketler["None"], etiketler["None"]
    assert etiketler["None"] == etiketler["pypdfium2"], etiketler
    pdf_yolu.unlink(missing_ok=True)


def test_91_f2_render_siniri_duyarli():
    kaynak = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert "aday-91 F3" in kaynak  # get_pixmap-hâlâ-F3 (açık-sınır)


# ════════════════ F3: render-paritesi ════════════════

F3_KOD = """
import sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1]); p = d[0]
pix = p.get_pixmap(matrix=fitz.Matrix(2, 2), colorspace=fitz.csRGB, alpha=False)
pix.set_dpi(150, 150)
png = pix.tobytes("png")
open(sys.argv[2], "wb").write(png)
print(f"BOYUT:{pix.width}x{pix.height}|N:{pix.n}|ROT:{p.rotation}")
d.close()
"""


def _f3_kos(motor: str | None, pdf_yolu: pathlib.Path, png_yolu: pathlib.Path) -> str:
    r = subprocess.run(
        [sys.executable, "-c", "import sys\n" + F3_KOD, str(pdf_yolu), str(png_yolu)],
        capture_output=True, text=True, timeout=180,
        env={**os.environ, "PYTHONPATH": str(SRC),
             "PDFCHAT_AUTO_DOWNLOAD": "0",
             **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
    assert r.returncode == 0, r.stderr
    return [x for x in r.stdout.splitlines() if x.startswith("BOYUT:")][0]


def _f3_fixture_ures(ret: pathlib.Path) -> pathlib.Path:
    # render-fikstürü: fitz-ÜRETİM-(test-fikstürü)
    import fitz
    doc = fitz.open()
    sayfa = doc.new_page(width=420, height=600)
    sayfa.insert_text((40, 60), "Ana Bolum", fontsize=26, fontname="hebo")
    sayfa.insert_text((40, 410),
                      "Bu normal bir govde paragrafidir ve birkac kelime icerir.",
                      fontsize=12)
    doc.save(str(ret))
    doc.close()
    return ret


def test_91_f3_render_paritesi_dpi():
    import tempfile
    pdf_yolu = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    _f3_fixture_ures(pdf_yolu)
    p1 = pdf_yolu.with_suffix(".fitz.png")
    p2 = pdf_yolu.with_suffix(".pdfium.png")
    b1 = _f3_kos(None, pdf_yolu, p1)
    b2 = _f3_kos("pypdfium2", pdf_yolu, p2)
    assert b1 == b2, (b1, b2)                      # boyut/n/rotation-parite
    assert "BOYUT:840x1200|N:3|ROT:0" == b1
    from PIL import Image
    import numpy as np
    i1 = Image.open(p1); i2 = Image.open(p2)
    assert i1.size == i2.size == (840, 1200)
    # tesseract-DPI-yolu: set_dpi → PNG pHYs-İKİ-motorda (150±%1)
    for img in (i1, i2):
        dpi = img.info.get("dpi", (0, 0))
        assert 148 <= dpi[0] <= 152 and 148 <= dpi[1] <= 152, dpi
    # piksel-parite: fitz ile pdfium aynı-başlık/gövde-sayfası
    a1 = np.asarray(i1.convert("L"), dtype=np.int16)
    a2 = np.asarray(i2.convert("L"), dtype=np.int16)
    fark = float(abs(a1 - a2).mean())
    assert fark < 15.0, fark                        # rasterizer-uyum toleransı
    assert float(a1.std()) > 1.0                    # boş-değil (gerçek-içerik)
    assert p1.read_bytes()[:4] == b"\x89PNG" and p2.read_bytes()[:4] == b"\x89PNG"
    pdf_yolu.unlink(missing_ok=True); p1.unlink(missing_ok=True); p2.unlink(missing_ok=True)


def test_91_f3_alpha_ve_rend_kilidi():
    kaynak = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert "REND_KILIDI = threading.RLock()" in kaynak
    assert "with REND_KILIDI:" in kaynak            # get_pixmap-kilit-altında
    # aday-82 v44-pini-DOKUNULMADI (ayrı-Lock; literal-korunur)
    v44 = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "_PDFIUM_REND_KILIDI = threading.Lock()" in v44
    # alpha-True-toleransı (RGBA; hiçbir-tüketici-kullanmıyor — sapma-belgeli)
    app = __import__("pdfchat_pdfium_compat")
    assert app.REND_KILIDI.__class__.__name__ == "RLock"


def test_91_f3_shim_pixmap_yuzeyi():
    """_Pixmap yüzeyi: width/height/n/set_dpi/tobytes-pHYs (tesseract-yolu)."""
    import io as _io
    from PIL import Image as _Image
    sys.path.insert(0, str(SRC))
    import pdfchat_pdfium_compat as uyum
    resim = _Image.new("RGB", (20, 10), (255, 255, 255))
    pix = uyum._Pixmap(resim)
    assert (pix.width, pix.height, pix.n, pix.alpha) == (20, 10, 3, False)
    pix.set_dpi(300, 300)
    png = pix.tobytes("png")
    bilgi = _Image.open(_io.BytesIO(png)).info
    assert 298 <= bilgi["dpi"][0] <= 302, bilgi


# ════════════════ F4: geometri + bağlantılar-paritesi ════════════════

def _f4_fixture_ures(ret: pathlib.Path) -> None:
    """Linkli+metinli-fixtürü (fitz-ÜRETİM — test-fikstürü)."""
    import fitz
    doc = fitz.open()
    doc.new_page(width=300, height=400)
    doc.new_page(width=300, height=400)
    p0 = doc[0]; p0.insert_text((40, 60), "Sayfa Bir baslik", fontsize=20)
    p1 = doc[1]; p1.insert_text((40, 60), "Sayfa Iki baslik", fontsize=20)
    p0.insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(40, 80, 200, 100),
                    "page": 1, "to": fitz.Point(0, 0)})
    p1.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(40, 80, 220, 100),
                    "uri": "https://ornek.example"})
    doc.save(str(ret)); doc.close()


F4_KOD = """
import json, sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1])
cikti = []
for pi in range(2):
    p = d[pi]
    links = []
    for lnk in p.get_links():
        fr = lnk["from"]
        giris = {"kind": int(lnk["kind"]), "page": lnk.get("page"),
                 "from": (round(fr.x0, 1), round(fr.y0, 1),
                          round(fr.x1, 1), round(fr.y1, 1))}
        if "uri" in lnk:
            giris["uri"] = lnk["uri"]
        links.append(giris)
    # Rect-ops (navigation_audit-_rectangle-mantığı)
    import math
    link0 = p.get_links()[0] if p.get_links() else None
    rect_ops = None
    if link0:
        r_ = fitz.Rect(link0["from"])
        rect_ops = {"iter": list(r_), "empty": bool(r_.is_empty),
                    "infinite": bool(r_.is_infinite)}
    # 89c-seçim-mantığı: kelime-merkezi-kesişimi (Rect-&-Rect)
    words = p.get_text("words")
    secim = fitz.Rect(30, 50, 180, 70)  # 'Sayfa ...' satırı
    kalan = secim & fitz.Rect(0, 0, 300, 400)
    secili = sorted(w[4] for w in words
                    if not kalan.is_empty
                    and kalan.x0 <= (w[0] + w[2]) / 2 <= kalan.x1
                    and kalan.y0 <= (w[1] + w[3]) / 2 <= kalan.y1)
    cikti.append({"links": links, "rect_ops": rect_ops, "secili": secili})
d.close()
print("F4JSON:" + json.dumps(cikti, ensure_ascii=False))
"""


def test_91_f4_getlinks_rectops_secim_paritesi():
    import json as _json
    import tempfile
    pdf_yolu = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    _f4_fixture_ures(pdf_yolu)
    ciktilar: dict[str, object] = {}
    for motor in (None, "pypdfium2"):
        r = subprocess.run(
            [sys.executable, "-c", "import sys\n" + F4_KOD, str(pdf_yolu)],
            capture_output=True, text=True, timeout=180,
            env={**os.environ, "PYTHONPATH": str(SRC),
                 "PDFCHAT_AUTO_DOWNLOAD": "0",
                 **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
        assert r.returncode == 0, r.stderr
        satir = [x for x in r.stdout.splitlines() if x.startswith("F4JSON:")]
        assert satir, r.stdout
        ciktilar[str(motor)] = _json.loads(satir[0][7:])
    f = ciktilar["None"]; s = ciktilar["pypdfium2"]
    # get_links: GOTO-parite (kind+page+from-birebir)
    assert f[0]["links"] == s[0]["links"], (f[0]["links"], s[0]["links"])
    assert f[0]["links"][0]["kind"] == 1 and f[0]["links"][0]["page"] == 1
    # URI-parite (kind-eşleme: PDFium-3→LINK_URI-2)
    assert f[1]["links"][0]["kind"] == 2
    assert f[1]["links"][0]["uri"] == s[1]["links"][0]["uri"]
    # Rect-ops: iter/empty/infinite
    assert f[0]["rect_ops"] == s[0]["rect_ops"]
    assert f[0]["rect_ops"]["iter"] == [40.0, 80.0, 200.0, 100.0]
    assert f[0]["rect_ops"]["infinite"] is False
    # 89c-seçim-mantığı: aynı-kelime-seti-İKİ-motorda
    assert f[0]["secili"] == s[0]["secili"] and len(f[0]["secili"]) == 3
    pdf_yolu.unlink(missing_ok=True)


def test_91_f4_shim_yuzey_kalinti():
    kaynak = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert "def get_links" in kaynak                     # navigation_audit-170
    assert 'kaynak["from"]' in kaynak                    # pymupdf-'from'-kurucu
    assert "def __iter__" in kaynak                      # all(isfinite(v) yolu)
    assert "is_infinite" in kaynak


# ════════════════ F5: geniş-parite süiti + kilit-orkestrasyonu ════════════════

F5_KOD = """
import json, sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz

metin_yolu, linkli_yolu, dizin, etiket = sys.argv[1:5]


def raporla(pdf_yolu, ad):
    d = fitz.open(pdf_yolu)
    sayfalar = []
    for pi in range(d.page_count):
        p = d[pi]
        r = p.rect
        kutu = {"rect": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2),
                         round(r.y1, 2)],
                "rotation": p.rotation,
                "text": p.get_text("text").strip(),
                "words": [w[4] for w in p.get_text("words")],
                "spans": [{"text": s["text"], "size": round(float(s["size"]), 1),
                           "flags": int(s.get("flags", 0)), "font": s.get("font", "")}
                          for b in p.get_text("dict")["blocks"]
                          for l in b.get("lines", [])
                          for s in l.get("spans", [])],
                "links": [{"kind": int(l["kind"]), "page": l.get("page"),
                           "from": [round(l["from"].x0, 1), round(l["from"].y0, 1),
                                    round(l["from"].x1, 1), round(l["from"].y1, 1)],
                           **({"uri": l["uri"]} if "uri" in l else {})}
                          for l in p.get_links()]}
        for k in ("Bolum", "Sayfa"):
            kutu["ara_" + k] = [round((q.x0 + q.x1) / 2.0, 0)
                                for q in p.search_for(k)]
        png = f"{dizin}/{ad}_{etiket}_{pi}.png"
        with open(png, "wb") as fh:
            fh.write(p.get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes("png"))
        kutu["png"] = png
        sayfalar.append(kutu)
    cikti = {"page_count": d.page_count, "is_encrypted": d.is_encrypted,
             "pages": sayfalar}
    d.close()
    return cikti


cikti = {"metin": raporla(metin_yolu, "metin"),
         "linkli": raporla(linkli_yolu, "linkli")}
print("F5JSON:" + json.dumps(cikti, ensure_ascii=False))
"""


def test_91_f5_genis_parite_suiti():
    """F5-süit: F2-metin + F4-linkli-fikstürü → GENİŞ-JSON-parite (rect/
    text/words/spans/links/rotation; search-merkez<6pt) + render piksel-
    farkı<15 (aday-82-EVRE-B-hash-altyapısının-jenerik-şekli)."""
    import json as _json
    import tempfile
    metin = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    metin.write_bytes(_f2_fixture())
    linkli = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    _f4_fixture_ures(linkli)
    dizin = pathlib.Path(tempfile.mkdtemp())

    def kos(etiket: str):
        r = subprocess.run(
            [sys.executable, "-c", "import sys\n" + F5_KOD,
             str(metin), str(linkli), str(dizin), etiket],
            capture_output=True, text=True, timeout=300,
            env={**os.environ, "PYTHONPATH": str(SRC),
                 "PDFCHAT_AUTO_DOWNLOAD": "0",
                 **({} if etiket == "fitz"
                    else {"PDFCHAT_PDF_ENGINE": "pypdfium2"})})
        assert r.returncode == 0, r.stderr
        satir = [x for x in r.stdout.splitlines() if x.startswith("F5JSON:")]
        assert satir, r.stdout
        return _json.loads(satir[0][7:])

    f = kos("fitz")
    s = kos("pdfium")
    for ad in ("metin", "linkli"):
        assert f[ad]["page_count"] == s[ad]["page_count"], ad
        assert f[ad]["is_encrypted"] == s[ad]["is_encrypted"], ad
    from PIL import Image
    import numpy as np
    for ad in ("metin", "linkli"):
        for a, b in zip(f[ad]["pages"], s[ad]["pages"]):
            assert a["rect"] == b["rect"] and a["rotation"] == b["rotation"]
            assert a["text"] == b["text"], (ad, a["text"][:80], b["text"][:80])
            assert a["words"] == b["words"]
            assert a["spans"] == b["spans"], (ad, a["spans"], b["spans"])
            assert a["links"] == b["links"], (ad, a["links"], b["links"])
            for k in ("Bolum", "Sayfa"):
                assert len(a["ara_" + k]) == len(b["ara_" + k]), (ad, k)
                for cx, cy in zip(a["ara_" + k], b["ara_" + k]):
                    assert abs(cx - cy) < 6.0, (ad, k, cx, cy)
            ia = Image.open(a["png"]); ib = Image.open(b["png"])
            assert ia.size == ib.size, (ad, ia.size, ib.size)
            o1 = np.asarray(ia.convert("L"), dtype=np.int16)
            o2 = np.asarray(ib.convert("L"), dtype=np.int16)
            fark = float(abs(o1 - o2).mean())
            assert fark < 15.0, (ad, fark)          # rasterizer-toleransı
            assert float(o1.std()) > 1.0            # boş-değil
    metin.unlink(missing_ok=True); linkli.unlink(missing_ok=True)


F5_KAPALI_KOD = """
import json, sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1])
p = d[0]
d.close()
sonuc = {}
for ad, kod in [("len", "len(d)"), ("page_count", "d.page_count"),
                ("getitem", "d[0]"), ("load_page", "d.load_page(0)"),
                ("text", "p.get_text()"), ("rect", "p.rect"),
                ("search", "p.search_for('x')"), ("links", "p.get_links()"),
                ("encrypted", "d.is_encrypted")]:
    try:
        v = eval(kod)
        sonuc[ad] = ["OK", repr(v)[:40]]
    except Exception as e:
        sonuc[ad] = [type(e).__name__, str(e)[:60]]
print("F5KAPALI:" + json.dumps(sonuc))
"""


def test_91_f5_kapali_belge_paritesi():
    """kapalı-belge-semantiği İKİ-motorda-birebir (pymupdf-probe-kanıtı:
    ValueError 'document closed'; sayfa-yolu AssertionError 'page is None')."""
    import json as _json
    import tempfile
    pdf_yolu = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    pdf_yolu.write_bytes(_fixture_2sayfa())
    ciktilar: dict[str, object] = {}
    for motor in (None, "pypdfium2"):
        r = subprocess.run(
            [sys.executable, "-c", "import sys\n" + F5_KAPALI_KOD, str(pdf_yolu)],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "PYTHONPATH": str(SRC),
                 "PDFCHAT_AUTO_DOWNLOAD": "0",
                 **({} if motor is None else {"PDFCHAT_PDF_ENGINE": motor})})
        assert r.returncode == 0, r.stderr
        satir = [x for x in r.stdout.splitlines() if x.startswith("F5KAPALI:")]
        assert satir, r.stdout
        ciktilar[str(motor)] = _json.loads(satir[0][9:])
    # links/pixmap-HARİÇ-birebir: pymupdf-kapalı-sayfada-links/pixmap
    # sürüm-özel-TYPEError('invalid null reference...') verir → shim
    # AssertionError; TİP-düzeyi-dürüst-sapma (her-ikisi-de-raise-eder).
    for ad in ("len", "page_count", "getitem", "load_page", "text",
               "rect", "search", "encrypted"):
        assert ciktilar["None"][ad] == ciktilar["pypdfium2"][ad], (ad, ciktilar)
    for ad in ("links",):
        assert ciktilar["None"][ad][0] != "OK" and ciktilar["pypdfium2"][ad][0] != "OK"
    kapali = ciktilar["None"]
    assert kapali["len"][0] == "ValueError" and "document closed" in kapali["len"][1]
    assert kapali["page_count"][0] == "ValueError"
    assert kapali["getitem"][0] == "ValueError"
    assert kapali["load_page"][0] == "ValueError"
    assert kapali["text"][0] == "AssertionError" and "page is None" in kapali["text"][1]
    assert kapali["rect"][0] == "AssertionError"
    assert kapali["encrypted"][0] == "OK"
    pdf_yolu.unlink(missing_ok=True)


def test_91_f5_kilit_orkestrasyonu():
    """F5-kilit-KARARI: tek-global-kilit. (a) kaynak-pinleri (shim 11×_kilitli;
    v44-OCR-yolu nested-alır: v44→shim-sırası; 82-literal-DOKUNULMADI);
    (b) çalışma-zamanı-dışlama: REND_KILIDI tutulunca get_pixmap bekler
    (OCR-thread ↔ ana-thread-PDFium-kesitleri-dışlanır); kilitlenme-yok."""
    import re as _re
    import tempfile
    import threading as _th
    import time as _time
    kaynak = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert len(_re.findall(r"^\s*@_kilitli\s*$", kaynak, _re.M)) == 11
    for ad in ("_karakterler", "_line_rect_top", "get_text", "get_links",
               "search_for", "__getitem__", "close", "open"):
        assert _re.search(rf"@_kilitli\s*\n\s*def {re.escape(ad)}\(", kaynak), ad
    v44 = (SRC / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "_PDFIUM_REND_KILIDI = threading.Lock()" in v44   # 82-pini-yerinde
    assert "from pdfchat_pdfium_compat import REND_KILIDI as _shim_kilit" in v44
    assert "with _shim_kilit:" in v44
    assert v44.index("with _PDFIUM_REND_KILIDI:") < v44.index("with _shim_kilit:")
    sys.path.insert(0, str(SRC))
    import pdfchat_pdfium_compat as uyum
    import fitz as _uretim                                    # fikstür-üretimi
    doc = _uretim.open()
    doc.new_page(width=300, height=400)
    doc[0].insert_text((40, 60), "Selam", fontsize=20)
    yol = pathlib.Path(tempfile.mkstemp(suffix=".pdf")[1])
    doc.save(str(yol)); doc.close()
    d = uyum.open(str(yol))
    tutuldu = _th.Event()

    def tut():
        with uyum.REND_KILIDI:
            tutuldu.set()
            _time.sleep(0.4)

    t = _th.Thread(target=tut)
    t.start()
    assert tutuldu.wait(timeout=2)
    bas = _time.perf_counter()
    d[0].get_pixmap(uyum.Matrix(1, 1))
    sure = _time.perf_counter() - bas
    t.join()
    assert sure >= 0.3, sure                        # dışlama-kanıtı
    assert sure < 3.0, sure                         # kilitlenme-yok
    d.close()
    yol.unlink(missing_ok=True)


# ════════════════ F6: paket-kararı — requirements + otomatik-geri-düşme ════════════════

def test_91_f6_requirements_motor_fallback():
    """F6-paket-kararı pinleri: PyMuPDF requirements'tan ÇIKTI; pypdfium2
    girdi; PyMuPDF yalnız requirements-dev.txt'de (test-fikstürü). Kapı
    otomatik-geri-düşme + v44-kimlik-seçimi + saglik-denetimi."""
    req = (KOK / "requirements.txt").read_text(encoding="utf-8")
    assert not re.search(r"^PyMuPDF", req, re.M)    # gereksinim-satırı-YOK
    assert "pypdfium2>=4.30,<8" in req
    dev = (KOK / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "PyMuPDF==1.28.2" in dev      # koşum-106-dersi: sürüm-sabiti
    assert "test-fikstürü" in dev
    kapı = (SRC / "pdfchat_fitz_compat.py").read_text(encoding="utf-8")
    assert "fitz → pypdfium2 düşüldü (aday-91 F6: pymupdf yok)" in kapı
    assert "_pymupdf_bagla" in kapı                      # pymupdf-şeridi-korunur
    v44 = (SRC / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert 'PDF_ENGINE = "pymupdf"' in v44               # aday82-pini-yerinde
    assert '== "pdfchat_pdfium_compat"' in v44           # F6-kimlik-seçimi
    assert 'PDF_ENGINE = "pypdfium2"' in v44
    assert 'missing.append("pypdfium2")' in v44          # missing-listesi-F6
    assert "pymupdf" not in v44.split('missing.append("pypdfium2")')[1][:60]
    sag = (SRC / "pdfchat_saglik.py").read_text(encoding="utf-8")
    assert "pypdfium2-uyum-katmanı (aday-91 F6" in sag   # sağlık-ayrıntısı
    # AGPL-ölçüt-hesabı: doğrudan-pymupdf-import-0 (fitz-adı-kapıyla-shim'e);
    # istisna-KAPI'nın-kendisi (kurulu-pymupdf'i-ETİŞİ İÇİN-import-eder).
    for yol in SRC.glob("*.py"):
        if yol.name == "pdfchat_fitz_compat.py":
            continue
        t = yol.read_text(encoding="utf-8")
        # \b: pymupdf4llm-alt-dizesi-sayılmaz (yalnız gerçek-pymupdf-import)
        assert not re.search(r"^(?:import|from)\s+pymupdf\b", t, re.M), yol.name


F6_TUZAK_PY = 'raise ImportError("F6-simulasyon: pymupdf yok")\n'
F6_TUZAK_FITZ = 'raise ImportError("F6-simulasyon: fitz yok")\n'
F6_KOD = """
import sys
import pdfchat_fitz_compat as fc
print("KAPI:", fc.uygula())
import pdf_chat_app_v44 as v44
print("ENGINE:", v44.PDF_ENGINE)
import fitz
print("FITZ-ADI:", fitz.__name__)
"""


def test_91_f6_temiz_kurulum_motoru():
    """temiz-kurulum-simülasyonu (subprocess): pymupdf+fitz-import-TUZAKLA
    engelli → kapı-otomatik-shim'e-DÜŞER ('... düşüldü (aday-91 F6: pymupdf
    yok)'); v44.PDF_ENGINE='pypdfium2'; fitz.__name__=shim. Kullanıcı-
    kararı: otomatik-geri-düşme (2026-11-17 F6-sorusu)."""
    import tempfile
    tuzak = pathlib.Path(tempfile.mkdtemp())
    (tuzak / "pymupdf.py").write_text(F6_TUZAK_PY, encoding="utf-8")
    (tuzak / "fitz.py").write_text(F6_TUZAK_FITZ, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": f"{tuzak}{os.pathsep}{SRC}",
           "PDFCHAT_AUTO_DOWNLOAD": "0",
           "TIKTOKEN_CACHE_DIR": "/home/user/tiktoken-test"}
    env.pop("PDFCHAT_PDF_ENGINE", None)
    r = subprocess.run([sys.executable, "-c", "import sys\n" + F6_KOD],
                       capture_output=True, text=True, timeout=300, env=env)
    assert r.returncode == 0, r.stderr
    satir = {x.split(":")[0]: x.split(":", 1)[1].strip()
             for x in r.stdout.splitlines() if ":" in x}
    assert satir["KAPI"] == "fitz → pypdfium2 düşüldü (aday-91 F6: pymupdf yok)", satir
    assert satir["ENGINE"] == "pypdfium2", satir
    assert satir["FITZ-ADI"] == "pdfchat_pdfium_compat", satir


def test_91_f6_shim_paket_bagimsizlik():
    """shim-pdfchat_pdfium_compat gerçek-fitz/pymupdf-İÇE-AKTARMAZ (dağıtım-
    paketi-AGPL-sız) + F5-kilit-düzeni-yerinde + kapı-idempotent-düşüş."""
    shim = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert "import pymupdf" not in shim and "from pymupdf" not in shim
    assert "import fitz" not in shim and "from fitz" not in shim
    assert len(re.findall(r"^\s*@_kilitli\s*$", shim, re.M)) == 11    # F5-yerinde
    sys.path.insert(0, str(SRC))
    import pdfchat_fitz_compat as fc
    import pdfchat_pdfium_compat as uyum
    import os as _os
    eski = _os.environ.get("PDFCHAT_PDF_ENGINE")
    try:
        _os.environ["PDFCHAT_PDF_ENGINE"] = "pymupdf"
        d1 = fc.uygula()                      # gerçek-pymupdf-kurulu → pymupdf
        _os.environ["PDFCHAT_PDF_ENGINE"] = "pypdfium2"
        d2 = fc.uygula()                      # idempotent-ikinci-çağrı
    finally:
        if eski is None:
            _os.environ.pop("PDFCHAT_PDF_ENGINE", None)
        else:
            _os.environ["PDFCHAT_PDF_ENGINE"] = eski
    assert d1 in ("fitz → pymupdf bağlandı", "fitz → pymupdf bağlı",
                  "atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)"), d1
    assert d2 in ("fitz → pypdfium2 bağlı",
                  "fitz → pypdfium2 bağlandı (aday-91 F1)",
                  "atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)"), d2


# ════════════════ F7: lisans-katmanı — MIT + THIRD_PARTY + EbookLib ════════════════

def test_91_f7_lisans_katmani():
    """Lisans-katmanı: LICENSE-(MIT)+THIRD_PARTY_NOTICES-dosyaları-var;
    ZORUNLU-bağımlılık-tablosu-AGPL-sız (EbookLib AGPLv3+ bulgusu — kurulu-
    kopya LICENSE.txt kanıtı — isteğe-bağlıya taşındı); v44-missing-listesi
    yumuşattı."""
    lic = (KOK / "LICENSE").read_text(encoding="utf-8")
    beklenen = """MIT License

Copyright (c) 2026-2027 VEDAT ŞAHBAZ

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""
    assert lic.strip() == beklenen
    readme = (KOK / "README.md").read_text(encoding="utf-8")
    assert "Yazılım [`MIT Lisansı`](LICENSE) ile lisanslanmıştır." in readme
    appdir = (KOK / "scripts" / "appdir_builder.sh").read_text(encoding="utf-8")
    assert "<project_license>MIT</project_license>" in appdir
    assert "/app/LICENSE" in appdir and "/app/THIRD_PARTY_NOTICES.md" in appdir
    spec = (KOK / "scripts" / "pdfchat_exe.spec").read_text(encoding="utf-8")
    assert 'os.path.join(kok, "LICENSE")' in spec
    assert 'os.path.join(kok, "THIRD_PARTY_NOTICES.md")' in spec
    dockerfile = (KOK / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY LICENSE THIRD_PARTY_NOTICES.md /app/" in dockerfile
    tp = (KOK / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    zorunlu_tablo = tp.split("## İsteğe bağlı")[0]
    assert "AGPL" not in zorunlu_tablo, "zorunlu-tablo-AGPL-sız-olmalı"
    assert "EbookLib" in tp.split("## İsteğe bağlı")[1]
    assert "AGPL NOTU" in tp and "pymupdf4llm" in tp
    req = (KOK / "requirements.txt").read_text(encoding="utf-8")
    assert not re.search(r"^EbookLib", req, re.M)     # F7-taşıma-kanıtı
    assert "pypdfium2>=4.30,<8" in req                # F6-yerinde
    opt = (KOK / "requirements-optional.txt").read_text(encoding="utf-8")
    assert re.search(r"^EbookLib", opt, re.M) and "AGPLv3+" in opt
    v44 = (SRC / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert 'missing.append("ebooklib")' not in v44
    assert "aday-91 F7: ebooklib (EPUB) isteğe-bağlıdır" in v44


# ════════════════ F8: modül-seviyesi kapı-kapsama (standalone motor-seçimi) ════════════════

F8_KOD = """
import sys
import pdfchat_navigation_audit
import pdfchat_table_evidence
import fitz
print("F8MOTOR:", fitz.__name__)
"""


def test_91_f8_modul_seviyesi_kapi_kapsama():
    """aday-91 F8: fitz-importlu-HER-src-modülü modül-seviyesi-kapı-çağırır
    — modül tek-başına import edildiğinde bile PDFCHAT_PDF_ENGINE geçerli
    (v44/pdf_html zaten kapsamdaydı; 19-modül-yaması F8). Probe: iki-
    subprocess-standalone-import → pymupdf / pdfchat_pdfium_compat."""
    moduller = []
    for yol in SRC.glob("*.py"):
        if yol.name in ("pdfchat_pdfium_compat.py", "pdfchat_fitz_compat.py"):
            continue
        t = yol.read_text(encoding="utf-8")
        if not re.search(r"^\s*import fitz\b|^\s*from fitz\b", t, re.M):
            continue
        moduller.append(yol.name)
        assert re.search(r"^import pdfchat_fitz_compat as _fitz_compat$", t, re.M), yol.name
        assert "_fitz_compat.uygula()" in t, yol.name
    assert len(moduller) == 23, moduller
    import tempfile
    env = {**os.environ, "PYTHONPATH": str(SRC),
           "PDFCHAT_AUTO_DOWNLOAD": "0",
           "TIKTOKEN_CACHE_DIR": "/home/user/tiktoken-test"}
    env.pop("PDFCHAT_PDF_ENGINE", None)
    r1 = subprocess.run([sys.executable, "-c", "import sys\n" + F8_KOD],
                        capture_output=True, text=True, timeout=180, env=env)
    assert r1.returncode == 0, r1.stderr
    assert "F8MOTOR: pymupdf" in r1.stdout
    r2 = subprocess.run([sys.executable, "-c", "import sys\n" + F8_KOD],
                        capture_output=True, text=True, timeout=180,
                        env={**env, "PDFCHAT_PDF_ENGINE": "pypdfium2"})
    assert r2.returncode == 0, r2.stderr
    assert "F8MOTOR: pdfchat_pdfium_compat" in r2.stdout
