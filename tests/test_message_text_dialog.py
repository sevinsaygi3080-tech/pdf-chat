"""Yanıt içeriğinin seçilebilirliği ve kısmen kopyalanması.

Tk etiketleri metin seçimi desteklemediğinden içerik, yazımı engellenen ama
fare seçimi ve Ctrl+kısayolları açık bir tk.Text penceresinde açılır. Gerçek
CTk penceresiyle Xvfb altında sınanır.
"""
from __future__ import annotations

import os
import types

import pytest

import pdf_chat_app_v44 as app

customtkinter = pytest.importorskip("customtkinter")
tkinter = pytest.importorskip("tkinter")

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')

CONTENT = "ilk satır\nikinci satır: seçilecek kısm burada\nson satır"


@pytest.fixture()
def root():
    value = customtkinter.CTk()
    value.withdraw()
    value._set_status = lambda *a, **k: None
    value._safe_grab = lambda win: None
    value._copy_to_clipboard = types.MethodType(app.App._copy_to_clipboard, value)
    yield value
    try:
        app.flush_pending_tk_deletions()
    finally:
        value.destroy()


def _find_text_widget(widget):
    if isinstance(widget, tkinter.Text):
        return widget
    for child in widget.winfo_children():
        found = _find_text_widget(child)
        if found is not None:
            return found
    return None


@GUI
def test_dialog_shows_content_and_blocks_typing(root):
    app.App._open_message_text_dialog(root, "İçerik seç ve kopyala", CONTENT)
    root.update()
    top = next(w for w in root.winfo_children() if isinstance(w, customtkinter.CTkToplevel))
    try:
        body = _find_text_widget(top)
        assert body is not None
        root.update()
        assert body.get("1.0", "end-1c") == CONTENT
        # Düz tuş yazımı engellenmeli (break), içerik değişmemeli
        body.event_generate("<Key-a>")
        root.update()
        assert body.get("1.0", "end-1c") == CONTENT
    finally:
        top.destroy()
        root.update()


@GUI
def test_partial_selection_is_copied(root):
    app.App._open_message_text_dialog(root, "İçerik seç ve kopyala", CONTENT)
    root.update()
    top = next(w for w in root.winfo_children() if isinstance(w, customtkinter.CTkToplevel))
    try:
        body = _find_text_widget(top)
        root.update()
        body.tag_remove("sel", "1.0", "end")
        body.tag_add("sel", "2.0", "2.6")  # "ikinci" sözcüğü
        root.update()
        app.App._copy_widget_selection(root, body)
        root.update()
        assert root.clipboard_get() == "ikinci"
        # Seçim kaldırılınca tüm içerik kopyalanır (kullanıcı dostu geri düşme)
        body.tag_remove("sel", "1.0", "end")
        app.App._copy_widget_selection(root, body)
        root.update()
        assert root.clipboard_get() == CONTENT
    finally:
        top.destroy()
        root.update()


# ── Temiz görünüm: markdown işaretleri sökülür, ham kopya ayrıca alınır ──

MARKDOWN = (
    "# Başlık\n\n**kalın** ve *italik* ve `kod`\n\n"
    "| Madde | Miktar |\n|---|---|\n| Elma | 3 |\n\n"
    "```python\nprint('merhaba')\n```\n\nKapanış paragrafı."
)


def test_plain_text_strips_all_marks():
    plain = app._markdown_to_plain_text(MARKDOWN)
    assert "**" not in plain and "```" not in plain and "|" not in plain
    assert "#" not in plain.split()[0]
    assert "kalın" in plain and "Elma" in plain and "3" in plain
    assert "print('merhaba')" in plain  # kod içeriği korunur, çit atılır


def test_plain_text_is_noop_on_plain_input():
    raw = "── Sayfa 3 ──\nsade metin satırı\nikinci satır"
    assert app._markdown_to_plain_text(raw) == raw


def test_plain_text_keeps_untouched_content():
    raw = "kısa yanıt"
    assert app._markdown_to_plain_text(raw) == "kısa yanıt"


@GUI
def test_dialog_shows_clean_text_and_offers_raw_copy(root):
    app.App._open_message_text_dialog(root, "İçerik seç ve kopyala", MARKDOWN)
    root.update()
    top = next(w for w in root.winfo_children() if isinstance(w, customtkinter.CTkToplevel))
    try:
        body = _find_text_widget(top)
        root.update()
        shown = body.get("1.0", "end-1c")
        assert "**" not in shown and "|" not in shown and "```" not in shown
        assert "kalın" in shown
        # Ham kopyala düğmesi görünür ve ham markdown'ı panoya alır
        ham = next(b for b in _all_buttons(top) if b.cget("text") == "≡ Ham kopyala")
        ham.invoke()
        root.update()
        assert root.clipboard_get() == MARKDOWN
    finally:
        top.destroy()
        root.update()


@GUI
def test_verbatim_dialog_hides_raw_copy(root):
    app.App._open_message_text_dialog(root, "İçerik seç ve kopyala", "sayfa metni", plain="sayfa metni")
    root.update()
    top = next(w for w in root.winfo_children() if isinstance(w, customtkinter.CTkToplevel))
    try:
        assert not [b for b in _all_buttons(top) if b.cget("text") == "≡ Ham kopyala"]
    finally:
        top.destroy()
        root.update()


def _all_buttons(widget):
    out = []
    stack = [widget]
    while stack:
        node = stack.pop()
        if isinstance(node, customtkinter.CTkButton):
            out.append(node)
        stack.extend(node.winfo_children())
    return out
