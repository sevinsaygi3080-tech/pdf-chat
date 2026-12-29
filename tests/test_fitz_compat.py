"""fitz → pymupdf uyum katmanı testleri (fitz deprecation uyarısı kapanışı).

Kullanıcı bildirimi: her açılışta "warning: The `fitz` API is deprecated…
Use `import pymupdf` instead." uyarısı çıkıyor. Kod tabanında 90+ `import
fitz` noktası olduğundan hepsi yerine, tek noktadan sys.modules bağlaması
kullanılır (pdfchat_fitz_compat). Bu test katmanın bağlantısını, kimlik
eşliğini ve uyarının gerçekten bastığını sınar.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def test_uygula_kimlik_baglar_ve_idempotent():
    sys.path.insert(0, str(SRC))
    import pdfchat_fitz_compat

    sys.modules.pop("fitz", None)  # temiz süreç durumu
    durum1 = pdfchat_fitz_compat.uygula()
    assert durum1 == "fitz → pymupdf bağlandı"
    import fitz
    import pymupdf

    assert fitz is pymupdf  # tek modül kimliği; sınıflar/istisnalar aynı
    durum2 = pdfchat_fitz_compat.uygula()
    assert durum2 == "fitz → pymupdf bağlı"  # idempotent: yeniden bağlamaz


def test_fitz_istisnasi_pymupdf_ile_ayni():
    sys.path.insert(0, str(SRC))
    import pdfchat_fitz_compat

    pdfchat_fitz_compat.uygula()
    import fitz
    import pymupdf

    assert fitz.FileDataError is pymupdf.FileDataError


def test_kaynak_capalari_uc_noktada():
    """v44 (uygulama), pdfchat_pdf_html (tek başına modül) ve conftest
    (test süreçleri) katmanı fitz kullanımından ÖNCE çağırır."""
    app_src = (SRC / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    html_src = (SRC / "pdfchat_pdf_html.py").read_text(encoding="utf-8")
    conftest = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    # v44: katman çağrısı ilk pdfchat kardeş importundan önce olmalı
    uyum_ix = app_src.index("import pdfchat_fitz_compat")
    ilk_kardes_ix = app_src.index("from pdfchat_local_actions import (")
    assert uyum_ix < ilk_kardes_ix
    assert "log.info(\"fitz uyum katmanı: %s\", _fitz_compat.uygula())" in app_src
    # pdf_html: kendi `import fitz`'inden önce
    html_ix = html_src.index("import pdfchat_fitz_compat")
    fitz_ix = html_src.index("import fitz  # PyMuPDF")
    assert html_ix < fitz_ix
    # conftest: test süreçleri baştan sessiz
    assert "pdfchat_fitz_compat.uygula()" in conftest


def test_app_importinda_uyari_yok_subprocess(tmp_path):
    """Gerçek kanıt: temiz subprocess'ta v44 import edilir; stderr'de
    'fitz` API is deprecated' uyarısı OLMAMALI (düzeltme öncesi çıkardı)."""
    kod = (
        "import sys; sys.path.insert(0, {src!r});"
        "import pdf_chat_app_v44; print('IMPORT_OK')"
    ).format(src=str(SRC))
    sonuc = subprocess.run(
        [sys.executable, "-c", kod],
        capture_output=True, text=True, timeout=180,
        env={**__import__("os").environ,
             "PDFCHAT_SYSTEM_DIR": str(tmp_path / "fitz-uyum-test"),
             "PDFCHAT_AUTO_DOWNLOAD": "0"},
    )
    assert sonuc.returncode == 0, sonuc.stderr[-800:]
    assert "IMPORT_OK" in sonuc.stdout
    assert "fitz` API is deprecated" not in sonuc.stderr
    assert "fitz uyum katmanı: fitz → pymupdf bağlandı" in sonuc.stderr or \
        "fitz uyum katmanı" in sonuc.stderr
