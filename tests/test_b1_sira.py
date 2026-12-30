"""B1: HTML görüntüleyicide kelime sırası bozukluğu (aday-96 kalanı).

Kök (dis-rapor aday-95/96): shim'de (1) `_satir_gruplari` round(oy/2)
anahtarı ±1.4pt baseline-jitter'ı yanlış satırlara bölüyordu;
(2) dict-span'ları tek run altında toplayıp bbox-x ile sıralamak
karışık fontlu satırda kelimeleri taşıyordu. Düzeltme: oy-farkı
toleransıyla zincirleme satır gruplama + ardışık-run span'ları.
Kanıt fikstürü: 5-parça insert_text (±1.4pt jitter, normal/bold karışık).
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

pytest.importorskip("pypdfium2")
KOK = pathlib.Path(__file__).resolve().parents[1]

# pypdfium2 bu makinede /tmp altında olabilir; yoksa test skip (aday96 deseni)
_SATIR = "vurgulu kelime Bu cumlede sonunda nokta. daha bold kisim normal akis ve"


@pytest.fixture(scope="module")
def jitter_fixture(tmp_path_factory):
    import fitz as pymupdf
    d = pymupdf.open()
    p = d.new_page(width=600, height=300)
    p.insert_text((40, 60.0), "vurgulu kelime ", fontsize=12)
    p.insert_text((170, 61.4), "Bu", fontsize=12, fontname="hebo")
    p.insert_text((195, 58.6), " cumlede ", fontsize=12)
    p.insert_text((265, 60.7), "sonunda", fontsize=12, fontname="hebo")
    p.insert_text((330, 59.3), " nokta.  daha ", fontsize=12)
    p.insert_text((430, 61.0), "bold kisim", fontsize=12, fontname="hebo")
    p.insert_text((500, 60.0), " normal akis ve", fontsize=12)
    p.insert_text((40, 100), "Duz satir referans metin burada.", fontsize=12)
    yol = tmp_path_factory.mktemp("b1") / "jitter.pdf"
    d.save(str(yol))
    d.close()
    return str(yol)


def _shim_cikti(yol):
    kod = """
import sys, json
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1])
dct = d[0].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
spanlar = [s["text"] for b in dct["blocks"] if b.get("type") == 0
           for l in b.get("lines", []) for s in l.get("spans", [])]
words = [w[4] for w in d[0].get_text("words")]
print("B1S:" + json.dumps(spanlar, ensure_ascii=False))
print("B1W:" + json.dumps(words, ensure_ascii=False))
"""
    r = subprocess.run([sys.executable, "-c", kod, yol],
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(KOK / "src"),
                            "PDFCHAT_PDF_ENGINE": "pypdfium2",
                            "PDFCHAT_AUTO_DOWNLOAD": "0"})
    assert r.returncode == 0, r.stderr[-500:]
    spans, words = [], []
    for satir in r.stdout.splitlines():
        if satir.startswith("B1S:"):
            spans = json.loads(satir[4:])
        if satir.startswith("B1W:"):
            words = json.loads(satir[4:])
    return spans, words


def test_b1_jitterli_satirda_kelime_sirasi(jitter_fixture):
    spans, words = _shim_cikti(jitter_fixture)
    # span'lar: pad'li parçalar — tek boşluklara normalize ederek karşılaştır
    import re
    tum = re.sub(r"\s+", " ", " ".join(spans)).strip()
    assert _SATIR in tum, spans
    assert words[:11] == _SATIR.split()[:11], words


def test_b1_kaynak_pinleri():
    s = (KOK / "src" / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert "def _satir_gruplari" in s
    assert "round(kb[\"oy\"] / 2.0)" not in s          # eski sabit-bölme yok
    assert "spans.sort(key=lambda s: s[\"bbox\"][0])" not in s  # bbox-sıralama yok
    assert "parcalar" in s                             # ardışık-run span'ları


def test_b1_html_e2e_sira(jitter_fixture, tmp_path):
    kod = """
import sys
import pdfchat_pdf_html as phtml
ok, hata, n = phtml.convert_pdf_to_html(sys.argv[1], sys.argv[2])
print('B1H:', ok, hata, n)
"""
    hedef = tmp_path / "cikti.html"
    r = subprocess.run([sys.executable, "-c", kod, jitter_fixture, str(hedef)],
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(KOK / "src"),
                            "PDFCHAT_PDF_ENGINE": "pypdfium2",
                            "PDFCHAT_AUTO_DOWNLOAD": "0"})
    assert r.returncode == 0, r.stderr[-500:]
    t = hedef.read_text(encoding="utf-8")
    import re
    metin = re.sub(r"<[^>]+>", "", t)  # <strong> gibi biçim etiketleri sırayı etkilemez
    assert _SATIR in re.sub(r"\s+", " ", metin), t[:2000]
