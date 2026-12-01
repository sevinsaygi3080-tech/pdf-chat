"""Render must size to the actual wrapped content after mapping and resizing."""
import os
import pytest
import customtkinter as ctk
import merged_auxiliary_modules as aux

pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 ekranı gerekli (xvfb-run ile çalıştırın)')


@pytest.fixture
def root():
    ctk.set_widget_scaling(1.0)
    window = ctk.CTk()
    window.geometry('900x700')
    window.update()
    yield window
    window.update_idletasks()
    window.destroy()
    ctk.set_widget_scaling(1.0)


def textbox_of(parent):
    return next(w for w in parent.winfo_children() if isinstance(w, ctk.CTkTextbox))


def measured_pixels(textbox):
    result = textbox._textbox.count('1.0', 'end', 'update', 'ypixels')
    return result[0] if isinstance(result, (tuple, list)) else result


def assert_content_fits_without_large_blank(textbox):
    inner = textbox._textbox
    used = measured_pixels(textbox)
    assert inner.winfo_height() >= used
    # A few pixels for borders/padding are fine, multiple blank lines are not.
    assert inner.winfo_height() - used < 35 * textbox._get_widget_scaling()
    assert inner.dlineinfo('end-1c') is not None


def test_summary_with_trailing_separator_has_no_huge_blank(root):
    # Build before mapping, like App._add_bubble does.
    parent = ctk.CTkFrame(root)
    bubble = ctk.CTkFrame(parent)
    bubble.pack(fill='x')
    content = ('**Kısa özet:**\n\n' +
               'Bu belge, dayanıklılık ve güçlüklerle başa çıkma hakkında bilgiler içerir. ' * 8 +
               '\n\n---\n' + (' \t\n' * 100))
    aux.render_rich_bubble(bubble, content, colors={}, wrap=580)
    parent.pack(fill='x')
    root.update()
    tb = textbox_of(bubble)
    rendered = tb._textbox.get('1.0', 'end-1c')
    assert rendered.endswith('---')
    assert 'dayanıklılık' in rendered
    assert '\n\n' in rendered  # paragraph separation is preserved
    assert_content_fits_without_large_blank(tb)
    assert tb.cget('height') < 600
    assert content.endswith(' \t\n')  # original is untouched


def test_reflow_on_resize_preserves_all_text(root):
    parent = ctk.CTkFrame(root)
    bubble = ctk.CTkFrame(parent)
    bubble.pack(fill='x')
    text = 'Metin sonunu korumak gerekir. ' * 45 + 'SON_KELİME'
    aux.render_rich_bubble(bubble, text, colors={}, wrap=580)
    parent.pack(fill='x')
    root.update()
    tb = textbox_of(bubble)
    before = tb._textbox.winfo_width()
    assert_content_fits_without_large_blank(tb)
    root.geometry('360x700')
    root.update()
    assert tb._textbox.winfo_width() < before
    assert tb._textbox.get('1.0', 'end-1c').endswith('SON_KELİME')
    assert_content_fits_without_large_blank(tb)
    root.geometry('900x700')
    root.update()
    assert_content_fits_without_large_blank(tb)


def test_inline_text_also_fits_wrapped_content(root):
    parent = ctk.CTkFrame(root)
    text = '**Başlık** ' + ('uzun içerik ' * 100) + 'SON_KELİME'
    tb = aux._render_inline_markdown_label(parent, text, {})
    tb.pack(fill='x')
    parent.pack(fill='x')
    root.update()
    assert tb._textbox.get('1.0', 'end-1c').endswith('SON_KELİME')
    assert_content_fits_without_large_blank(tb)


def test_content_sizing_uses_logical_pixels_with_scaling(root):
    ctk.set_widget_scaling(1.5)
    parent = ctk.CTkFrame(root)
    bubble = ctk.CTkFrame(parent)
    bubble.pack(fill='x')
    aux.render_rich_bubble(bubble, '# Özet\n\n' + 'Ölçeklenmiş metin. ' * 35 + '\n\n---', {})
    parent.pack(fill='x')
    root.update()
    tb = textbox_of(bubble)
    assert tb._get_widget_scaling() == 1.5
    assert_content_fits_without_large_blank(tb)


def test_long_response_keeps_last_line_accessible(root):
    parent = ctk.CTkFrame(root)
    bubble = ctk.CTkFrame(parent)
    bubble.pack(fill='x')
    text = ('Satır içeriği.\n' * 2200) + 'SON_KELİME'
    aux.render_rich_bubble(bubble, text, colors={})
    parent.pack(fill='x')
    root.update()
    tb = textbox_of(bubble)
    assert tb._textbox.get('1.0', 'end-1c').endswith('SON_KELİME')
    assert tb.cget('height') == 30000
    assert tb._scrollbars_activated
    assert tb._y_scrollbar.winfo_ismapped()
    tb._textbox.yview_moveto(1.0)
    root.update()
    assert tb._textbox.dlineinfo('end-1c') is not None


def test_destroy_before_first_layout_is_safe(root):
    parent = ctk.CTkFrame(root)
    tb = aux._render_inline_markdown_label(parent, 'Deneme', {})
    tb.pack()
    tb.destroy()
    parent.destroy()
    root.update()


def test_code_block_and_intermediate_separator_are_preserved(root):
    parent = ctk.CTkFrame(root)
    bubble = ctk.CTkFrame(parent)
    bubble.pack(fill='x')
    content = 'Önceki metin\n\n---\n\n```\nbirinci\n\nikinci\n```\n\nSonraki metin\n\n---\n\n'
    aux.render_rich_bubble(bubble, content, colors={})
    parent.pack(fill='x')
    root.update()
    tb = textbox_of(bubble)
    rendered = tb._textbox.get('1.0', 'end-1c')
    assert 'Önceki metin' in rendered and 'Sonraki metin' in rendered
    assert rendered.count('---') == 2
    assert 'birinci\n\nikinci' in rendered
    assert_content_fits_without_large_blank(tb)


def test_real_app_summary_bubble_keeps_text_and_height():
    import pdf_chat_app_v44 as app
    window = app.App()
    try:
        content = '**Kısa özet:**\n\n' + 'Bu belgede temel bulgular anlatılır. ' * 15 + '\n\n---\n\n'
        window._add_msg('assistant', content, _scroll=False)
        window.update()
        outer = window.msg_area._msg_widgets[-1]
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)
        boxes = [w for w in descendants(outer) if isinstance(w, ctk.CTkTextbox)]
        assert len(boxes) == 1
        assert boxes[0]._textbox.get('1.0', 'end-1c').endswith('---')
        assert_content_fits_without_large_blank(boxes[0])
        assert outer.winfo_reqheight() < 700  # no oversized empty message row
        assert window._all_visible_messages[-1]['content'] == content
    finally:
        window.destroy()
