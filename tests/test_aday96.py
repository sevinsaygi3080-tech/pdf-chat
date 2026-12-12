"""aday-96: B1 — shim-dict kelime-boşluğu-paritesi (kullanıcı-raporu:
"HTML görüntüleyicide kelimeler bitişik" — gerçek-145-sayfa-tez-kanıtı).

Kök-neden-1 (B1-a): pdfium gap-uzayları font='' size=1.0 döndürür → run-key
('' ,1.0,0) metin-run'ından AYRI → harfler span-içinde BİTİŞİK, boşluklar
ayrı-boş-span'a düşüyordu. Yama: whitespace-ve-font'suz charlar önceki-
gerçek-charın font/size/flags'ını alır.
Kök-neden-2 (B1): pdfium'un boşluk-üretmediği kelime-gap'leri için ölçümlü
sentez (pymupdf-boşluk-kararları yer-kanıtı; gerçek-tez 4-sayfa; 10.748-
etiketli-çift; esik=0.18×size → FP=7/FN=6 = %0.121 hata; gerçek-boşluk-ch'si
VARKEN sentez-yok). dict-rect-sayımı yalnız-gerçek-charlarla.
Ölçüm (gerçek-tez, HTML-kelime-düzeyi): yama-öncesi shim=7.195 kelime /
pymupdf=60.929 / parity=0.0027; yama-sonrası shim=60.676 / parity=0.8809;
sayfa-paritesi: ham medyan=0.9985, dict medyan=0.9700 (145-sayfa; yalnız
Arapça-RTL-sayfa-71-outlier — bilinçli-sapma, dis-rapor-aday-96).
"""
import os
import pathlib
import subprocess
import sys

import pytest

pytest.importorskip("pypdfium2")
KOK = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def gap_fixture(tmp_path_factory):
    """Kelime-gap'li-ama-saklı-space-glyph'siz-metin: iki-parça-insert_text
    (arada ~10pt-gap; pdfium-gap-uzayı-üretilir VE/VEYA B1-sentezi-ateşlenir)."""
    import fitz as pymupdf
    d = pymupdf.open()
    p = d.new_page(width=420, height=200)
    p.insert_text((40, 60), "KelimeBir", fontsize=12)
    p.insert_text((110, 60), "KelimeIki", fontsize=12)   # arada büyük-gap
    p.insert_text((40, 90), "Gerçek Bosluklu Satir", fontsize=12)  # gerçek-space-glyph
    yol = tmp_path_factory.mktemp("f96") / "gapli.pdf"
    d.save(str(yol))
    d.close()
    return str(yol)


def _shim_dict_spanlar(yol, env_extra=None):
    kod = """
import sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz, json
d = fitz.open(sys.argv[1])
dct = d[0].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE)
spanlar = [s["text"] for b in dct["blocks"] if b.get("type") == 0
           for l in b.get("lines", []) for s in l.get("spans", [])]
d.close()
print("F96T:" + json.dumps(spanlar, ensure_ascii=False))
"""
    r = subprocess.run([sys.executable, "-c", kod, yol], capture_output=True,
                       text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(KOK / "src"),
                            "PDFCHAT_PDF_ENGINE": "pypdfium2",
                            "PDFCHAT_AUTO_DOWNLOAD": "0", **(env_extra or {})})
    assert r.returncode == 0, r.stderr[-500:]
    for satir in r.stdout.splitlines():
        if satir.startswith("F96T:"):
            import json as _j
            return _j.loads(satir[5:])
    raise AssertionError("F96T-çıktısı-yok")


def test_96_b1_gap_sonrasi_span_bosluklu(gap_fixture):
    spanlar = _shim_dict_spanlar(gap_fixture)
    tum = " | ".join(spanlar)
    # B1-sıra (2026-12-12, tests/test_b1_sira.py): gap-komşuları ayrı span
    # olabilir; koşul = bitişik YAZILMAMIŞ olmaları (arada boşluk/sınır):
    aday = tum.replace(" | ", " ")
    assert "KelimeBir KelimeIki" in aday, spanlar
    assert "KelimeBirKelimeIki" not in aday, spanlar
    # gerçek-space-glyph'li satır: TEK-boşluklar (çift-boşluk-sentez-engeli)
    assert "Gerçek Bosluklu Satir" in tum, spanlar


def test_96_b1_cift_bosluk_yok(gap_fixture):
    spanlar = _shim_dict_spanlar(gap_fixture)
    for s in spanlar:
        assert "  " not in s.strip(), spanlar


def test_96_b1_html_e2e_kelime_paritesi(gap_fixture, tmp_path):
    kod = """
import sys
import pdfchat_pdf_html as phtml
ok, hata, n = phtml.convert_pdf_to_html(sys.argv[1], sys.argv[2])
print('F96H:', ok, hata, n)
"""
    hedef = tmp_path / "cikti.html"
    r = subprocess.run([sys.executable, "-c", kod, gap_fixture, str(hedef)],
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(KOK / "src"),
                            "PDFCHAT_PDF_ENGINE": "pypdfium2",
                            "PDFCHAT_AUTO_DOWNLOAD": "0"})
    assert r.returncode == 0, r.stderr[-500:]
    t = hedef.read_text(encoding="utf-8")
    assert "KelimeBir KelimeIki" in t
    assert "KelimeBirKelimeIki" not in t
    assert "Gerçek Bosluklu Satir" in t


def test_96_b1a_kaynak_pinleri():
    s = (KOK / "src" / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    # B1-a: üretilmiş-boşluk-run-katılımı
    assert "aday-96 B1-a" in s
    assert 'if (not kb["font"]) and kb["ch"] and kb["ch"].isspace():' in s
    # B1: ölçümlü-sentez (kalibrasyon-sabitleri-pinned)
    assert "esik = max(0.5, 0.18 * min(onceki[\"size\"], kb[\"size\"]))" in s
    # rect-sayımı gerçek-charlarla
    assert 'gercek = [k for k in kb_listesi if not k.get("_sentez")]' in s
    # sentez-char index'siz-işaretli
    assert '"_sentez": True' in s


def test_96_b1_pymupdf_motoru_etkilenmez(gap_fixture):
    """Dürüst-regresyon: pymupdf-yolunda-davranış-değişmedi (motor-kapısı
    yalnız-shim'i-düzenler) — aynı-fikstür pymupdf'le-boşluklu."""
    kod = """
import sys
import fitz, json
d = fitz.open(sys.argv[1])
dct = d[0].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE)
spanlar = [s["text"] for b in dct["blocks"] if b.get("type") == 0
           for l in b.get("lines", []) for s in l.get("spans", [])]
d.close()
print("F96M:" + json.dumps(spanlar, ensure_ascii=False))
"""
    r = subprocess.run([sys.executable, "-c", kod, gap_fixture],
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PDFCHAT_AUTO_DOWNLOAD": "0"})
    assert r.returncode == 0, r.stderr[-500:]
    import json as _j
    for satir in r.stdout.splitlines():
        if satir.startswith("F96M:"):
            spanlar = _j.loads(satir[5:])
    tum = " ".join(spanlar)
    assert "KelimeBir KelimeIki" in tum
