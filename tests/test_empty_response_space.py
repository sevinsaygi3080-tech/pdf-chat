"""Streaming and final/history rendering: no spurious text or large empty footer."""
import os
import pytest
import customtkinter as ctk
import pdf_chat_app_v44 as app


def test_streaming_tokens_are_emitted_once_and_tail_whitespace_is_not_shown():
    displayed = []
    stream = app.StreamingTableBuffer(displayed.append)
    for token in ('Mer', 'haba', '\n', 'İyi', ' gün', '\n', '\n', ' \t\n' * 80):
        stream.feed(token)
    assert ''.join(displayed) == 'Merhaba\nİyi gün'
    stream.finalize()
    assert ''.join(displayed) == 'Merhaba\nİyi gün'


@pytest.mark.parametrize('source,chunk', [
    ('Başlık\n\nBir paragraf.\n\nİkinci paragraf.', 1),
    ('A | B\n--- | ---\n1 | 2\nSonuç', 3),
    ('```python\n    x = 1\n\n    print(x)\n```\nBitti', 2),
    ('Metin\n\n\n\nSon', 7),
])
def test_stream_preserves_internal_whitespace_and_table_characters(source, chunk):
    displayed = []
    stream = app.StreamingTableBuffer(displayed.append)
    for n in range(0, len(source), chunk):
        stream.feed(source[n:n+chunk])
    stream.finalize()
    assert ''.join(displayed) == source


def all_children(widget):
    for child in widget.winfo_children():
        yield child
        yield from all_children(child)


def geometry_info(outer):
    textbox, = [w for w in all_children(outer) if isinstance(w, ctk.CTkTextbox)]
    inner = textbox._textbox
    used = inner.count('1.0', 'end', 'update', 'ypixels')
    used = used if isinstance(used, int) else used[0]
    return textbox, used


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
def test_empty_sources_do_not_create_200_pixel_footer_in_live_or_history():
    window = app.App()
    try:
        window.active_pdf_path = '/tmp/aktif-belge.pdf'
        message = 'Bu normal bir yanıttır.\n\nSon paragraf.' + '\n' * 80
        window._add_msg('assistant', message, None, None, _scroll=False)
        window._add_msg('assistant', message, [], '', _scroll=False)
        window.update()
        normal, empty = window.msg_area._msg_widgets[-2:]
        normal_height = normal.winfo_height()
        assert empty.winfo_height() <= normal_height + 10
        tb, used = geometry_info(empty)
        assert 0 <= tb._textbox.winfo_height() - used < 35
        assert tb._textbox.get('1.0', 'end-1c').endswith('Son paragraf.')
        window._rebuild_chat_ui([{'role': 'assistant', 'content': message,
                                  'sources': [], 'confidence': ''}])
        window.update()
        history_outer = window.msg_area._msg_widgets[-1]
        assert history_outer.winfo_height() <= normal_height + 10
        assert window._all_visible_messages[-1]['content'] == message
    finally:
        window.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
def test_real_stream_widget_shows_text_once_and_no_trailing_blanks():
    window = app.App()
    try:
        outer, widget = window._add_streaming_bubble()
        stream = app.StreamingTableBuffer(lambda text: window._update_streaming_ui(widget, text))
        for token in ['Met', 'in', '\n', '\n', 'Son', '\n' * 100]:
            stream.feed(token)
        stream.finalize()
        window.update()
        assert widget._textbox.get('1.0', 'end-1c') == 'Metin\n\nSon'
        window._streaming_finalize_scroll(widget)
        window.msg_area.remove_widget(outer)
        window._add_msg('assistant', 'Metin\n\nSon' + '\n' * 100, [], '', _scroll=False)
        window.update()
        tb, used = geometry_info(window.msg_area._msg_widgets[-1])
        assert tb._textbox.get('1.0', 'end-1c') == 'Metin\n\nSon'
        assert 0 <= tb._textbox.winfo_height() - used < 35
        assert window.msg_area._msg_widgets[-1].winfo_height() < 180
    finally:
        window.destroy()


def test_stream_unicode_whitespace_and_text_after_many_blank_lines():
    displayed = []
    stream = app.StreamingTableBuffer(displayed.append)
    chunks = ['İlk', '\u00a0', 'içerik', '\n' * 300, '    ', 'Son.', '\n' * 200]
    for chunk in chunks:
        stream.feed(chunk)
    stream.finalize()
    assert ''.join(displayed) == 'İlk\u00a0içerik' + '\n' * 300 + '    Son.'


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
def test_real_sources_and_confidence_footer_are_still_visible():
    window = app.App()
    try:
        window._add_msg('assistant', 'Normal yanıt', sources=[3, 8], confidence='YÜKSEK', _scroll=False)
        window.update()
        outer = window.msg_area._msg_widgets[-1]
        labels = [w.cget('text') for w in all_children(outer) if isinstance(w, ctk.CTkLabel)]
        assert any('Etiket: YÜKSEK' in t and 'doğrulama değil' in t for t in labels)
        assert not any('Belgeden doğrulandı' in t for t in labels)
        assert any('Aday sayfa' in t for t in labels)
        # 2026-11-09 A: kaynaklar tıklanabilir S.N CTkButton'larıdır; sayfa
        # numarası düğme metnindedir (etiket yalnız '▤ Aday sayfa:' taşır).
        dugmeler = [w.cget('text') for w in all_children(outer) if isinstance(w, ctk.CTkButton)]
        assert any('S.3' in t for t in dugmeler) and any('S.8' in t for t in dugmeler)
        tb, _ = geometry_info(outer)
        assert tb._textbox.get('1.0', 'end-1c') == 'Normal yanıt'
    finally:
        window.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
@pytest.mark.parametrize('confidence', ['YÜKSEK', 'ORTA', 'DÜŞÜK'])
def test_confidence_footer_is_unverified_for_new_and_restored_messages(confidence):
    window = app.App()
    try:
        for is_history in (False, True):
            if is_history:
                outer = window._render_msg_widget({'role': 'assistant', 'content': 'Eski yanıt',
                                                   'confidence': confidence, 'sources': [2]})
            else:
                window._add_msg('assistant', 'Yeni yanıt', confidence=confidence, sources=[2], _scroll=False)
                outer = window.msg_area._msg_widgets[-1]
            labels = [w.cget('text') for w in all_children(outer) if isinstance(w, ctk.CTkLabel)]
            assert any(f'Etiket: {confidence}' in label and 'doğrulama değil' in label for label in labels)
            # S.N 2026-11-09 A'dan beri CTkButton'dır; etiket+düğme metinlerini birlikte ara.
            metinler = labels + [w.cget('text') for w in all_children(outer)
                                 if isinstance(w, ctk.CTkButton)]
            assert any('Aday sayfa' in t for t in metinler)
            assert any('S.2' in t for t in metinler)
            assert not any(any(claim in label for claim in ('Belgeden doğrulandı', 'Belgeden çıkarım', 'Belgede bulunamadı')) for label in labels)
    finally:
        window.destroy()


def test_html_export_does_not_claim_confidence_is_verified(tmp_path):
    path = tmp_path / 'chat.html'
    history = [{'role': 'assistant', 'content': 'Test', 'confidence': level, 'sources': [2]}
               for level in ('YÜKSEK', 'ORTA', 'DÜŞÜK')]
    app.export_chat_to_html(history, str(path))
    html = path.read_text(encoding='utf-8')
    for level in ('YÜKSEK', 'ORTA', 'DÜŞÜK'):
        assert f'Etiket: {level} · doğrulama değil' in html
    assert 'Aday sayfalar: 2' in html
    assert 'Belgeden doğrulandı' not in html


def test_html_export_escapes_source_and_role(tmp_path):
    path = tmp_path / 'chat.html'
    app.export_chat_to_html([{'role': 'assistant" onmouseover="alert(1)', 'content': 'test',
                              'sources': ['<script>alert(2)</script>']}], str(path))
    html = path.read_text(encoding='utf-8')
    assert '<script>alert(2)</script>' not in html
    assert '&lt;script&gt;' in html
    assert 'assistant" onmouseover="alert(1)' not in html


def test_direct_page_display_does_not_invent_confidence():
    class Button:
        def configure(self, **kw): pass
    class Window:
        _shutting_down = False
        active_pdf_path = '/test.pdf'
        _response_counter = 0
        pdf_histories = {'/test.pdf': []}
        history = []
        send_btn = Button()
        def _add_msg(self, *args, **kwargs): self.message = (args, kwargs)
        def _autosave_async(self): pass
        def _update_token_label(self): pass
        def _update_pdf_msg_badges(self): pass
        def _set_status(self, *args): pass
        def _send(self): pass
    window = Window()
    app.App._display_page_directly(window, 'metin', [3], '3. sayfayı göster')
    assert not window.pdf_histories['/test.pdf'][0]['confidence']
    assert not window.message[1].get('confidence')
