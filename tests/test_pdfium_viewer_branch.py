"""PDFium viewer branch: PdfVisualViewer must work on the pypdfium2 engine.

The viewer already calls the shared ``fitz`` layer (open / get_pixmap /
search_for / get_text("words") / Rect). The missing piece was Rect.get_area,
which the selection test uses. This file pins that surface and the
engine-neutral error text.
"""
import pathlib

import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]
SRC = KOK / "src"
MAM = (SRC / "merged_auxiliary_modules.py").read_text(encoding="utf-8")
SHIM = (SRC / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")


def test_rect_get_area_parity():
    # pypdfium2 is not installed on every machine; the shim module cannot be
    # imported there. Pin the method by source text and, when the library is
    # present, by behaviour.
    assert "def get_area(self) -> float:" in SHIM
    pytest.importorskip("pypdfium2")
    import pdfchat_pdfium_compat as shim

    r = shim.Rect(0, 0, 10, 5)
    assert r.get_area() == 50.0
    assert shim.Rect(5, 5, 5, 9).get_area() == 0.0
    inter = shim.Rect(0, 0, 10, 10) & shim.Rect(5, 0, 15, 10)
    assert inter.get_area() == 50.0


def test_viewer_uses_shared_fitz_layer():
    # Open, render, search, words, Rect intersection: all through ``fitz``.
    assert "self._doc = fitz.open(pdf_path)" in MAM
    assert "page.get_pixmap(matrix=mat, alpha=False)" in MAM
    assert ".search_for(metin)" in MAM
    assert 'get_text("words")' in MAM
    assert "rect.get_area()" in MAM
    assert "def get_area(self)" in SHIM


def test_viewer_error_text_is_engine_neutral():
    assert "PDF motoru bulunamadı" in MAM
    # The viewer must not tell a pypdfium2 user to install PyMuPDF.
    viewer_section = MAM[MAM.index("class PdfVisualViewer"):]
    assert "pip install pymupdf" not in viewer_section


def test_viewer_surface_skips_without_pypdfium2():
    pytest.importorskip("pypdfium2")
    import pdfchat_pdfium_compat as shim

    assert hasattr(shim, "open")
    assert hasattr(shim, "Matrix")
    assert hasattr(shim, "Rect")
