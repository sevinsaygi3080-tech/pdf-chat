"""Regression cases: actual tables, ordinary pipes, code, and no lost lines."""
import os
import time

import pytest
import customtkinter as ctk
import merged_auxiliary_modules as aux


def text_blocks(blocks):
    return [b.content for b in blocks if isinstance(b, aux.TextBlock)]


def test_code_with_pipes_is_not_a_table():
    text = 'Önce\n```sh\ncat a | grep x\nls | sort\n```\nSonra'
    blocks = aux.parse_message_blocks(text)
    assert len(blocks) == 1
    assert text_blocks(blocks) == [text]


def test_plain_pipe_lines_and_isolated_pipes_stay_text():
    for text in ('A | B\nC | D\nSon', '|', '| --- | --- |\n| --- | --- |',
                 'A | B\nSon', 'Metin |\nSon'):
        assert text_blocks(aux.parse_message_blocks(text)) == [text]


def test_actual_markdown_table_with_text_and_escaped_pipes():
    text = ('Önceki metin\n\n| İsim | Değer |\n| :--- | ---: |\n'
            '| Ahmet \\| Ayşe | 42 |\n| --- | --- |\n\nSonraki metin')
    blocks = aux.parse_message_blocks(text)
    assert [type(b) for b in blocks] == [aux.TextBlock, aux.TableBlock, aux.TextBlock]
    assert blocks[1].header == ['İsim', 'Değer']
    assert blocks[1].rows == [['Ahmet | Ayşe', '42'], ['---', '---']]
    assert 'Önceki metin' in blocks[0].content and 'Sonraki metin' in blocks[2].content
    assert blocks[1].raw_markdown in text


def test_loose_markdown_and_explicit_rows_remain_supported():
    for text in ('A | B\n--- | ---\n1 | 2', '| A | B |\n| 1 | 2 |'):
        blocks = aux.parse_message_blocks(text)
        assert len(blocks) == 1 and isinstance(blocks[0], aux.TableBlock)
        assert blocks[0].rows == [['1', '2']]


@pytest.fixture
def root():
    if not os.environ.get('DISPLAY'):
        pytest.skip('X11 gerekli')
    window = ctk.CTk()
    window.geometry('900x700')
    window.update()
    yield window
    window.destroy()


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def boxes(widget):
    return [w for w in descendants(widget) if isinstance(w, ctk.CTkTextbox)]


def check_visible_last_line(box):
    inner = box._textbox
    assert inner.dlineinfo('end-1c') is not None
    used = inner.count('1.0', 'end', 'update', 'ypixels')
    if isinstance(used, (list, tuple)):
        used = used[0]
    assert inner.winfo_height() >= used


@pytest.mark.parametrize('count', [6, 120])
def test_mixed_table_and_text_resize(root, count):
    scroller = ctk.CTkScrollableFrame(root)
    scroller.pack(fill='both', expand=True)
    bubble = ctk.CTkFrame(scroller)
    text = ('ÖNCE ' + 'İlk uzun paragraf ve ayrıntıları. ' * count +
            '\n\n| Ad | Değer |\n| --- | --- |\n| DENEME_HÜCRE | 42 |\n\n'
            + 'Sonraki uzun paragraf ve açıklama. ' * count + 'SON_KELİME')
    aux.render_rich_bubble(bubble, text, {})
    bubble.pack(fill='x')
    root.update()
    tbs = boxes(bubble)
    assert len(tbs) == 2
    assert tbs[0]._textbox.get('1.0', 'end-1c').startswith('ÖNCE')
    assert tbs[1]._textbox.get('1.0', 'end-1c').endswith('SON_KELİME')
    labels = [w.cget('text') for w in descendants(bubble) if isinstance(w, ctk.CTkLabel)]
    assert 'DENEME_HÜCRE' in labels and '42' in labels
    for size in ('900x700', '360x700', '900x700'):
        root.geometry(size)
        root.update()
        for tb in tbs:
            check_visible_last_line(tb)
        # The cells must fit horizontally within the actual message width.
        cells = [w for w in descendants(bubble) if isinstance(w, ctk.CTkLabel) and w.cget('text') in ('DENEME_HÜCRE', '42')]
        for cell in cells:
            assert cell.winfo_rootx() + cell.winfo_width() <= bubble.winfo_rootx() + bubble.winfo_width()


def test_code_and_plain_pipe_in_single_textbox(root):
    bubble = ctk.CTkFrame(root)
    text = 'Önce\nA | B\nC | D\n```sh\ncat a | grep x\nls | sort\n```\nSon satır'
    aux.render_rich_bubble(bubble, text, {})
    bubble.pack(fill='x')
    root.update()
    tb, = boxes(bubble)
    output = tb._textbox.get('1.0', 'end-1c')
    assert 'A | B\nC | D' in output
    assert 'cat a | grep x\nls | sort' in output
    assert output.endswith('Son satır')
    check_visible_last_line(tb)


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 ekranı gerekli')
def test_real_app_table_and_text():
    import pdf_chat_app_v44 as app
    window = app.App()
    try:
        for _ in range(50):
            window.update()
            time.sleep(0.01)
        text = 'Başlangıç\n\n| İsim | Bilgi |\n| --- | --- |\n| TEST_DEĞER | 23 |\n\n' + ('Tam yanıt. ' * 100) + 'BİTİŞ'
        window._add_msg('assistant', text, _scroll=False)
        window.update()
        outer = window.msg_area._msg_widgets[-1]
        tbs = boxes(outer)
        assert len(tbs) == 2
        assert tbs[-1]._textbox.get('1.0', 'end-1c').endswith('BİTİŞ')
        check_visible_last_line(tbs[-1])
        assert any(isinstance(w, ctk.CTkLabel) and w.cget('text') == 'TEST_DEĞER' for w in descendants(outer))
        assert window._all_visible_messages[-1]['content'] == text
    finally:
        window.destroy()


def test_wide_table_cells_not_clipped_when_window_narrows(root):
    scroller = ctk.CTkScrollableFrame(root)
    scroller.pack(fill='both', expand=True)
    bubble = ctk.CTkFrame(scroller)
    text = ('Giriş\n| Kolon bir | Kolon iki | Kolon üç | Kolon dört |\n'
            '| --- | --- | --- | --- |\n'
            '| UZUN_HÜCRE_BİR | UZUN_HÜCRE_İKİ | UZUN_HÜCRE_ÜÇ | SON_HÜCRE |\n\nSonuç')
    aux.render_rich_bubble(bubble, text, {})
    bubble.pack(fill='x')
    root.geometry('360x700')
    root.update()
    cells = [w for w in descendants(bubble) if isinstance(w, ctk.CTkLabel) and w.cget('text') == 'SON_HÜCRE']
    assert len(cells) == 1
    cell = cells[0]
    assert cell.winfo_rootx() + cell.winfo_width() <= bubble.winfo_rootx() + bubble.winfo_width()
    assert boxes(bubble)[-1]._textbox.get('1.0', 'end-1c').endswith('Sonuç')


def test_wrapped_table_cell_keeps_all_lines_visible(root):
    scroller = ctk.CTkScrollableFrame(root)
    scroller.pack(fill='both', expand=True)
    bubble = ctk.CTkFrame(scroller)
    payload = 'Bu uzun hücre açıklaması çok sayıda kelime içerir ve son cümlesi mutlaka görünmelidir.'
    text = f'Önce\n| Alan | Açıklama |\n| --- | --- |\n| X | {payload} |\n\nSON'
    aux.render_rich_bubble(bubble, text, {})
    bubble.pack(fill='x')
    for size in ('360x700', '900x700'):
        root.geometry(size)
        root.update()
        cell, = [w for w in descendants(bubble) if isinstance(w, ctk.CTkLabel) and w.cget('text') == payload]
        assert cell._label.winfo_height() >= cell._label.winfo_reqheight()
        assert cell.winfo_height() >= cell._label.winfo_reqheight()
        assert cell.winfo_rootx() + cell.winfo_width() <= bubble.winfo_rootx() + bubble.winfo_width()


def test_provider_length_limit_is_not_mistaken_for_complete():
    import pdf_chat_app_v44 as app
    health = app.StreamingHealthCheck
    for text in ('Bu yanıt bir cümleyle bitiyor.', '| Tablo | son |'):
        assert not health.check_stream_complete(text, finish_reason='length')
        assert not health.check_stream_complete(text, finish_reason='max_tokens')
        assert health.check_stream_complete(text, finish_reason='stop')


def test_table_layout_respects_display_scaling(root):
    ctk.set_widget_scaling(1.5)
    try:
        scroller = ctk.CTkScrollableFrame(root)
        scroller.pack(fill='both', expand=True)
        bubble = ctk.CTkFrame(scroller)
        text = ('Başlangıç\n| Başlık bir | Başlık iki | Başlık üç |\n'
                '| --- | --- | --- |\n| Bir | İki | Son hücrenin uzun içeriği |\n\nBitiş')
        aux.render_rich_bubble(bubble, text, {})
        bubble.pack(fill='x')
        root.geometry('450x700')
        root.update()
        cell, = [w for w in descendants(bubble) if isinstance(w, ctk.CTkLabel) and w.cget('text') == 'Son hücrenin uzun içeriği']
        assert cell.winfo_rootx() + cell.winfo_width() <= bubble.winfo_rootx() + bubble.winfo_width()
        assert cell.winfo_height() >= cell._label.winfo_reqheight()
    finally:
        ctk.set_widget_scaling(1.0)


def test_extremely_wide_table_uses_scrollable_text_without_losing_data(root):
    bubble = ctk.CTkFrame(root)
    header = '| ' + ' | '.join('Kolon' + str(i) for i in range(9)) + ' |'
    sep = '| ' + ' | '.join('---' for _ in range(9)) + ' |'
    row = '| ' + ' | '.join('Hücre' + str(i) for i in range(9)) + ' |'
    aux.render_rich_bubble(bubble, 'Önce\n' + header + '\n' + sep + '\n' + row + '\nSon', {})
    bubble.pack(fill='x')
    root.update()
    tbs = boxes(bubble)
    assert len(tbs) == 3
    assert 'Hücre8' in tbs[1]._textbox.get('1.0', 'end-1c')
    assert tbs[1]._scrollbars_activated
    assert tbs[2]._textbox.get('1.0', 'end-1c') == 'Son'
