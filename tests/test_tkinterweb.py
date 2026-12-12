"""Docker/AppDir PDF HTML viewer and safe Canvas fallback."""
import os
import tkinter as tk
import pytest
import customtkinter as ctk
import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app

pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 ekranı gerekli')


@pytest.fixture
def pdf_file(tmp_path):
    # Fikstür yazımı gerçek pymupdf ister; modül-seviyesi import PDFium-only
    # kurulumda toplama (collection) hatası verir. Skip burada, temiz.
    fitz = pytest.importorskip('pymupdf',
        reason='fikstür yazımı için pymupdf gerekli (PDFium shim yazamaz)')
    path = tmp_path / 'belge.pdf'
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), 'PDF goruntuleme testi')
    doc.save(str(path))
    doc.close()
    return path


def test_pdf_visual_viewer_uses_real_tkinterweb(pdf_file):
    assert aux.TKWEB_AVAILABLE
    root = ctk.CTk()
    viewer = None
    try:
        viewer = aux.PdfVisualViewer(root, str(pdf_file), app.C)
        root.update()
        assert viewer._web_viewer
        assert viewer._html_frame.winfo_exists()
        data = viewer._render_page_to_b64(str(pdf_file), 0, 1.0)
        viewer._display_b64(data, 0)
        root.update()
    finally:
        if viewer is not None:
            viewer._on_close()
        root.destroy()


def test_pdf_visual_viewer_falls_back_if_tkhtml_fails(pdf_file, monkeypatch):
    monkeypatch.setattr(aux, 'TKWEB_AVAILABLE', True)
    def broken(*args, **kwargs):
        raise tk.TclError('Tkhtml yüklenemedi')
    monkeypatch.setattr(aux, 'HtmlFrame', broken)
    root = ctk.CTk()
    viewer = None
    try:
        viewer = aux.PdfVisualViewer(root, str(pdf_file), app.C)
        root.update()
        assert not viewer._web_viewer and viewer._canvas.winfo_exists()
        data = viewer._render_page_to_b64(str(pdf_file), 0, 1.0)
        viewer._display_b64(data, 0)
        assert viewer._canvas.find_all()
    finally:
        if viewer is not None:
            viewer._on_close()
        root.destroy()
