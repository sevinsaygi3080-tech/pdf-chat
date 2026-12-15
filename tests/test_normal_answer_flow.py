"""Answers are complete, displayed once, and model-produced tables remain tables."""
import json
import os
import time
from types import SimpleNamespace
import pytest
import customtkinter as ctk
import requests
import pdf_chat_app_v44 as app


@pytest.fixture(autouse=True)
def isolate_ui_startup(monkeypatch):
    # Bu dosya yanıt akışını sınar; gecikmeli açılış/ön yükleme işçileri
    # başka testlerin Tk pencerelerini ve bağımsız zamanlamayı etkilemesin.
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setattr(app.App, '_autosave_async', lambda self: None)


@pytest.mark.parametrize('question,expected', [
    ('Bu belge ne hakkında?', False), ('Belgedeki tabloları açıkla', False),
    ('Tablo istemiyorum, kısa özetle', False), ('Tablo şeklinde göster', True),
    ('Tablo yap', True), ('Karşılaştırma tablosu oluştur', True),
    ('As a table please', True), ('without a table', False),
])
def test_explicit_table_preference(question, expected):
    assert app._user_requested_table(question) == expected


def test_unrequested_table_is_plain_text_without_data_loss():
    text = ('Başlangıç.\n\n| Ad | Değer |\n| --- | --- |\n'
            '| Ahmet \\| Ayşe | 42 |\n| İkinci | 77 |\n\nBitiş.')
    formatted = app._display_tables_as_text(text)
    for content in ('Başlangıç.', 'Ad: Ahmet | Ayşe', 'Değer: 42',
                    'Ad: İkinci', 'Değer: 77', 'Bitiş.'):
        assert content in formatted
    assert not any(isinstance(b, app.TableBlock) for b in app.parse_message_blocks(formatted))
    assert '| Ad | Değer |' in text  # original untouched


class FakeResponse:
    status_code = 200
    def __init__(self, lines, fail=False):
        self.lines, self.fail, self.closed = lines, fail, False
    def iter_lines(self, **kw):
        yield from self.lines
        if self.fail:
            raise requests.exceptions.ChunkedEncodingError('bağlantı kesildi')
    def close(self):
        self.closed = True


def sse_token(c):
    return ('data: ' + json.dumps({'choices': [{'delta': {'content': c}}]}, ensure_ascii=False)).encode()


def native_token(c):
    # aday-90m: Ollama ana-uç native /api/chat NDJSON (mock-format-güncelleme;
    # pinler — tek-istek, no-replay, tam-metin — değişmedi)
    return json.dumps({'message': {'content': c}, 'done': False}, ensure_ascii=False).encode()


def native_done():
    return json.dumps({'done': True, 'done_reason': 'stop'}).encode()


def text_chars():
    return 'Bu belge yazılım, veri analizi ve bilgi sistemlerinin kullanımı hakkında açıklama yapmaktadır. Son cümle tamdır.'


def test_groq_character_stream_does_not_lose_normal_content():
    text = text_chars()
    response = FakeResponse([sse_token(c) for c in text] + [b'data: [DONE]'])
    seen = []
    tokens, cancelled = app._consume_groq_stream(response, seen.append, None)
    assert not cancelled and ''.join(tokens) == text and ''.join(seen) == text
    assert response.closed


def test_ollama_character_stream_does_not_lose_normal_content(monkeypatch):
    text = text_chars()
    response = FakeResponse([native_token(c) for c in text] + [native_done()])
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    monkeypatch.setattr(app, '_get_ollama_session', lambda: SimpleNamespace(post=lambda *a, **k: response))
    seen, completed = [], []
    app.call_ollama_streaming('test', 'mock', [], 'system', seen.append, completed.append)
    assert ''.join(seen) == text and completed == [text] and response.closed


def test_ollama_never_replays_partial_answer_after_disconnect(monkeypatch):
    text = 'Yanıtın ilk bölümü'
    response = FakeResponse([native_token(c) for c in text], fail=True)
    calls = []
    def post(*args, **kwargs):
        calls.append(args)
        return response
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    monkeypatch.setattr(app, '_get_ollama_session', lambda: SimpleNamespace(post=post))
    seen, completed = [], []
    app.call_ollama_streaming('test', 'mock', [], 'system', seen.append, completed.append)
    assert ''.join(seen) == text and completed == [text]
    assert len(calls) == 1 and app._pop_last_finish_reason() == 'interrupted'
    assert not app.StreamingHealthCheck.check_stream_complete(text + '.', 'interrupted')


def test_cohere_character_stream_does_not_lose_normal_content(monkeypatch):
    text = text_chars()
    events = [SimpleNamespace(type='other', text=c) for c in text]
    monkeypatch.setattr(app, 'COHERE_AVAILABLE', True)
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    monkeypatch.setattr(app, '_get_cohere_client', lambda key: SimpleNamespace(chat_stream=lambda **kw: events))
    seen, completed = [], []
    app.call_cohere_streaming('test', 'mock', [], 'system', seen.append, completed.append)
    assert ''.join(seen) == text and completed == [text]


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def textboxes(widget):
    return [w for w in descendants(widget) if isinstance(w, ctk.CTkTextbox)]


def labels(widget):
    return [w.cget('text') for w in descendants(widget) if isinstance(w, ctk.CTkLabel)]


GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


@GUI
def test_generated_table_renders_in_normal_answer_and_legacy_history():
    w = app.App()
    try:
        question = 'Bu belge ne hakkında?'
        reply = 'Giriş.\n\n| Ad | Değer |\n| --- | --- |\n| ANA_HT | 42 |\n\nSON_CÜMLE.'
        w._add_msg('user', question, _scroll=False)
        w._add_msg('assistant', reply, _scroll=False)
        w.update()
        outer = w.msg_area._msg_widgets[-1]
        shown = '\n'.join(box._textbox.get('1.0', 'end-1c') for box in textboxes(outer))
        assert 'Giriş.' in shown and 'SON_CÜMLE.' in shown
        assert 'ANA_HT' in labels(outer) and '42' in labels(outer)
        assert w._all_visible_messages[-1]['content'] == reply
        # Existing sessions saved this obsolete flag; display must not flatten them.
        w._rebuild_chat_ui([{'role': 'user', 'content': question},
                            {'role': 'assistant', 'content': reply, 'show_tables': False}])
        w.update()
        outer = w.msg_area._msg_widgets[-1]
        shown = '\n'.join(box._textbox.get('1.0', 'end-1c') for box in textboxes(outer))
        assert 'Giriş.' in shown and 'SON_CÜMLE.' in shown
        assert 'ANA_HT' in labels(outer) and '42' in labels(outer)
    finally:
        w.destroy()


@GUI
def test_explicitly_requested_table_still_renders_grid():
    w = app.App()
    try:
        w._add_msg('user', 'Tablo şeklinde göster', _scroll=False)
        w._add_msg('assistant', 'Önce\n| Ad | Sayı |\n| --- | --- |\n| GRID_OK | 42 |\nSon', _scroll=False)
        w.update()
        assert 'GRID_OK' in labels(w.msg_area._msg_widgets[-1])
    finally:
        w.destroy()


@GUI
def test_live_stream_box_expands_and_preserves_all_lines():
    w = app.App()
    try:
        w.update()
        outer, tb = w._add_streaming_bubble()
        w.update()
        text = ('Bu satırın tamamı eksiksiz gösterilmelidir.\n' * 7) + 'SON_CÜMLE'
        w._update_streaming_ui(tb, text)
        w.after(300, w.quit)
        w.mainloop()
        assert int(tb.cget('height')) >= 100
        assert tb._textbox.get('1.0', 'end-1c') == text
        assert tb._textbox.dlineinfo('end-1c') is not None, (tb.cget('height'), tb._textbox.winfo_height(), tb._textbox.winfo_width(), tb._textbox.count('1.0','end','update','ypixels'), tb.yview(), tb._textbox.winfo_ismapped())
        w._streaming_finalize_scroll(tb)
    finally:
        w.destroy()


@GUI
def test_stream_worker_end_to_end_adds_one_normal_response(monkeypatch):
    w = app.App()
    try:
        w.update()
        question = 'Bu belge ne hakkında?'
        reply = ('Bu belge veri kullanımını anlatır.\n\n| Alan | Bilgi |\n'
                 '| --- | --- |\n| YÖNTEM | örnek |\n\nSonuç cümlesi.')
        path = '/tmp/fake-pdf-chat-test.pdf'
        w.active_pdf_path = path
        w.pdfs[path] = {}
        w.pdf_histories[path] = [{'role': 'user', 'content': question}]
        w.history = list(w.pdf_histories[path])
        w._local_preprocessor = None
        w._add_msg('user', question, _scroll=False)
        calls = []
        def fake_api(*args, on_token, on_complete, **kwargs):
            calls.append(1)
            for n in range(0, len(reply), 3):
                on_token(reply[n:n+3])
            on_complete(reply)
            on_complete(reply)  # a buggy provider must not create a second answer
        monkeypatch.setattr(app, 'call_ollama_streaming', fake_api)
        w._start_streaming_worker('mock-key', question, [{'role': 'user', 'content': question}],
                                  'Veri içeriği', 'örnek.pdf', 1, 'mock', 'ollama', path,
                                  None, None, None, None)
        deadline = time.monotonic() + 10
        def wait():
            if not getattr(w.msg_area, '_streaming_active', True):
                w.quit()
            elif time.monotonic() >= deadline:
                w.quit()
            else:
                w.after(50, wait)
        w.after(50, wait)
        w.mainloop()
        w.update()
        assert not w.msg_area._streaming_active
        assert len(calls) == 1
        assistants = [m for m in w._all_visible_messages if isinstance(m, dict) and m.get('role') == 'assistant']
        assert len(assistants) == 1 and assistants[0]['content'].startswith(reply)
        assert 'kimliği bilinmiyor' in assistants[0]['content']
        assert len([m for m in w.pdf_histories[path] if m.get('role') == 'assistant']) == 1
        outer = w.msg_area._msg_widgets[-1]
        shown = '\n'.join(tb._textbox.get('1.0', 'end-1c') for tb in textboxes(outer))
        assert shown.count('Bu belge veri kullanımını anlatır.') == 1
        assert 'YÖNTEM' in labels(outer) and 'örnek' in labels(outer)
        assert 'Sonuç cümlesi.' in shown and 'kimliği bilinmiyor' in shown
    finally:
        w.destroy()


@GUI
def test_long_streamed_answer_stays_accessible_in_bounded_widget():
    w = app.App()
    try:
        w.update()
        outer, tb = w._add_streaming_bubble()
        w.update()
        text = ('Tam ve okunabilir bir satır.\n' * 100) + 'UZUN_YANIT_SONU'
        for n in range(0, len(text), 8):
            w._update_streaming_ui(tb, text[n:n+8])
        w.after(400, w.quit)
        w.mainloop()
        assert tb._textbox.get('1.0', 'end-1c') == text
        assert int(tb.cget('height')) == 360
        tb._textbox.yview_moveto(1.0)
        w.update()
        assert tb._textbox.dlineinfo('end-1c') is not None
        assert tb._scrollbars_activated
        w._streaming_finalize_scroll(tb)
    finally:
        w.destroy()


def test_system_prompt_defaults_to_normal_text_and_single_answer():
    engine = app.ChatEngine('ollama', 'test', 'mock')
    system = engine.build_system_prompt('belge.pdf', 1, 'Örnek içerik')
    assert 'Kullanıcı açıkça istemedikçe tablo oluşturma' in system
    assert 'Yanıtı bir kez ver' in system

@GUI
def test_streaming_partial_result_displays_and_stores_coverage_warning(monkeypatch):
    w=app.App()
    try:
        w.update()
        path='/tmp/partial-qa.pdf'; question='Belge ne hakkında?'
        w.active_pdf_path=path; w.pdfs[path]={};w.pdf_histories[path]=[]
        w._local_preprocessor=None
        calls=[]
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(400,200,[]))
        def fake_api(*args,on_token,on_complete,**kwargs):
            calls.append(1);on_token('Kısa yanıt.');on_complete('Kısa yanıt.')
        monkeypatch.setattr(app,'call_ollama_streaming',fake_api)
        text='--- Sayfa 1 ---\n'+('Uzun metin. '*180)+'\f--- Sayfa 2 ---\n'
        w._start_streaming_worker('dummy',question,[{'role':'user','content':question}],
                                  text,'partial.pdf',2,'mock','ollama',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if not w.msg_area._streaming_active or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        replies=[m['content'] for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(calls)==1 and len(replies)==1
        assert 'Kapsam notu' in replies[0] and 'Metin uyarısı' in replies[0]
        assert len([m for m in w._all_visible_messages if isinstance(m,dict) and m.get('role')=='assistant'])==1
    finally:w.destroy()

@GUI
def test_streamed_source_footer_rejects_page_not_in_context(monkeypatch):
    w=app.App()
    try:
        w.update(); path='/tmp/pagecheck.pdf';question='İlgili bilgi nedir?'
        w.active_pdf_path=path;w.pdfs[path]={};w.pdf_histories[path]=[];w._local_preprocessor=None
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(400,100,[]))
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 2 ---\nmetin metin')
        def fake_api(*args,on_token,on_complete,**kwargs):
            reply='Yanıt.\nKAYNAKLAR: Sayfa 2, 8\nBELGE_KAPAĞI: ORTA'
            on_token(reply);on_complete(reply)
        monkeypatch.setattr(app,'call_ollama_streaming',fake_api)
        text='\f'.join(f'--- Sayfa {i} ---\n'+('metin '*100) for i in range(1,9))
        w.pdfs[path]={'text':text,'pages':8}
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=3)
        w._start_streaming_worker('dummy',question,[{'role':'user','content':question}],text,
                                  'test.pdf',8,'mock','ollama',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (not w.msg_area._streaming_active and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        replies=[m for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(replies)==1 and replies[0]['sources']==[2]
        assert 'Kaynak uyarısı' in replies[0]['content']
    finally:w.destroy()


@GUI
def test_streaming_large_document_uses_economical_selection_and_warns(monkeypatch):
    w=app.App()
    try:
        w.update(); path='/tmp/large-qa.pdf'; question='Bu belge ne hakkında?'
        w.active_pdf_path=path;w.pdfs[path]={};w.pdf_histories[path]=[];w._local_preprocessor=None
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(500000,200,[]))
        seen=[]; calls=[]
        def select(self,q,budget,text,**kw):
            seen.append(budget);return '[Sayfa 1] Seçilen metin'
        monkeypatch.setattr(app.ChatEngine,'smart_context',select)
        def fake_api(*args,on_token,on_complete,**kwargs):
            calls.append(args);on_token('Yanıt');on_complete('Yanıt')
        monkeypatch.setattr(app,'call_ollama_streaming',fake_api)
        text='--- Sayfa 1 ---\n'+('x'*150000)+'\f--- Sayfa 2 ---\n'+('y'*150000)
        w._start_streaming_worker('dummy',question,[{'role':'user','content':question}],
                                  text,'large.pdf',2,'mock','ollama',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if not w.msg_area._streaming_active or time.monotonic()>deadline: w.quit()
            else: w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        replies=[m['content'] for m in w.pdf_histories[path] if m['role']=='assistant']
        assert seen==[20000] and len(calls)==1 and len(replies)==1
        assert 'Kapsam notu' in replies[0]
    finally:w.destroy()


@GUI
def test_groq_streaming_sources_follow_the_prepared_shorter_payload(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(100000,100,[]))
    monkeypatch.setattr(app,'_groq_tpm_limit',lambda _:2000)
    monkeypatch.setattr(app,'estimate_tokens',lambda s,lang='tr':(len(s)+3)//4)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    monkeypatch.setattr(app.UINotifier,'notify',lambda *a,**kw:None)
    sent=[]
    class Response:
        status_code=200
        def iter_lines(self):
            payload={'choices':[{'delta':{'content':'Yanıt.\nKAYNAKLAR: 1, 2'}}]}
            return iter([('data: '+json.dumps(payload)).encode(),b'data: [DONE]'])
        def close(self):pass
    def post(key,model,messages,system,completion):sent.append(system);return Response()
    monkeypatch.setattr(app,'_post_groq_chat_streaming',post)
    w=app.App()
    try:
        w.update();path='/tmp/scope-audit.pdf';q='Soru?'
        text='--- Sayfa 1 ---\n'+('one '*1300)+'\f--- Sayfa 2 ---\n'+('two '*1300)
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':2};w.pdf_histories[path]=[];w._local_preprocessor=None
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=3)
        w._start_streaming_worker('fake',q,[{'role':'user','content':q}],text,'x.pdf',2,
                                  'openai/gpt-oss-20b','groq',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (not w.msg_area._streaming_active and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        replies=[m for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(sent)==1 and '--- Sayfa 1 ---' in sent[0] and '--- Sayfa 2 ---' not in sent[0]
        assert len(replies)==1 and replies[0]['sources']==[1]
        assert 'Kaynak uyarısı' in replies[0]['content'] and 'Kapsam notu' in replies[0]['content']
    finally:w.destroy()


@GUI
def test_groq_streaming_never_sends_after_target_page_falls_out(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(4000,100,[]))
    def prepare(model,messages,system,completion,**kwargs):
        begin='<<<PDF_CONTENT_BEGIN>>>';end='<<<PDF_CONTENT_END>>>'
        a=system.index(begin)+len(begin);b=system.index(end,a)
        return system[:a]+'\n'+app._GROQ_CONTEXT_SHORTENED_NOTE+system[b:],messages,completion
    monkeypatch.setattr(app,'_prepare_groq_request',prepare)
    monkeypatch.setattr(app,'_post_groq_chat_streaming',lambda *a:pytest.fail('Must not send'))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    errors=[];monkeypatch.setattr(app.messagebox,'showerror',lambda *a:errors.append(a))
    w=app.App()
    try:
        w.update();path='/tmp/target-fallout.pdf';q='2. sayfa hakkında ne yazıyor?'
        text='--- Sayfa 1 ---\nİlk sayfa\f--- Sayfa 2 ---\nİstenen içerik.'
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':2};w.pdf_histories[path]=[];w._local_preprocessor=None
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=3)
        w._start_streaming_worker('fake',q,[{'role':'user','content':q}],text,'x.pdf',2,
                                  'openai/gpt-oss-20b','groq',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (errors and not lock.locked() and not w.msg_area._streaming_active) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert len(errors)==1 and 'istek yapılmadı' in errors[0][1]
        assert not lock.locked() and not w.msg_area._streaming_active
    finally:w.destroy()


@GUI
def test_groq_stream_drops_citation_when_only_page_heading_survives(monkeypatch):
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(4000,100,[]))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    def prepare(model,messages,system,completion,**kwargs):
        begin='<<<PDF_CONTENT_BEGIN>>>';end='<<<PDF_CONTENT_END>>>'
        a=system.index(begin)+len(begin);b=system.index(end,a)
        return system[:a]+'\n--- Sayfa 1 ---\nBirinci metin.\n--- Sayfa 2 ---\n'+app._GROQ_CONTEXT_SHORTENED_NOTE+system[b:],messages,completion
    monkeypatch.setattr(app,'_prepare_groq_request',prepare)
    sent=[]
    class Response:
        status_code=200
        def iter_lines(self):
            payload={'choices':[{'delta':{'content':'Yanıt.\nKAYNAKLAR: 1, 2'}}]}
            return iter([('data: '+json.dumps(payload)).encode(),b'data: [DONE]'])
        def close(self):pass
    def post(*args):sent.append(args);return Response()
    monkeypatch.setattr(app,'_post_groq_chat_streaming',post)
    w=app.App()
    try:
        w.update();path='/tmp/heading-only-source.pdf';q='Genel bilgi?'
        text='--- Sayfa 1 ---\nBirinci metin.\f--- Sayfa 2 ---\nİkinci metin.'
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':2};w.pdf_histories[path]=[];w._local_preprocessor=None
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=3)
        w._start_streaming_worker('fake',q,[{'role':'user','content':q}],text,'x.pdf',2,
                                  'openai/gpt-oss-20b','groq',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (not w.msg_area._streaming_active and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        replies=[m for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(sent)==1 and len(replies)==1 and replies[0]['sources']==[1]
        assert 'Kaynak uyarısı' in replies[0]['content'] and 'Kapsam notu' in replies[0]['content']
    finally:w.destroy()


@GUI
def test_stream_drops_mislabeled_foreign_page_text(monkeypatch):
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(100,100,[]))
    one='Mavi gökyüzü altında kediler uzun bir uykuya yattı.'
    two='Deniz seviyesindeki değişimleri ölçen cihazlar kuruldu.'
    full=f'--- Sayfa 1 ---\n{one}\f--- Sayfa 2 ---\n{two}'
    monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**kw:f'[Sayfa 2] {one}')
    calls=[]
    def fake(*args,on_token,on_complete,**kw):
        calls.append(1);on_token('Yanıt.');on_complete('Yanıt.\nKAYNAKLAR: 2')
    monkeypatch.setattr(app,'call_ollama_streaming',fake)
    w=app.App()
    try:
        w.update();path='/tmp/mislabeled-source.pdf';q='Soru?'
        w.active_pdf_path=path;w.pdfs[path]={'text':full,'pages':2};w.pdf_histories[path]=[];w._local_preprocessor=None
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=3)
        w._start_streaming_worker('dummy',q,[{'role':'user','content':q}],full,'x.pdf',2,'mock','ollama',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (not w.msg_area._streaming_active and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        replies=[m for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(calls)==1 and len(replies)==1 and not replies[0]['sources']
        assert 'Kaynak uyarısı' in replies[0]['content']
    finally:w.destroy()


def test_qa_identity_checks_loaded_hash_without_stat_shortcuts(tmp_path):
    import hashlib
    path = tmp_path/'source.pdf'
    path.write_bytes(b'ORIGINAL')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert app._check_qa_pdf_identity(str(path), digest) == ''
    assert 'bilinmiyor' in app._check_qa_pdf_identity(str(path), None)
    path.write_bytes(b'MODIFIED')
    with pytest.raises(app._QAPDFIdentityError, match='yeniden açın'):
        app._check_qa_pdf_identity(str(path), digest)
    with pytest.raises(app._QAPDFIdentityError, match='kimliği'):
        app._check_qa_pdf_identity(str(path), '')
    path.unlink()
    with pytest.raises(app._QAPDFIdentityError, match='yeniden açın'):
        app._check_qa_pdf_identity(str(path), digest)
    with pytest.raises(InterruptedError):
        app._check_qa_pdf_identity(str(path), digest, lambda: True)


@GUI
@pytest.mark.parametrize('streaming', [False, True, 'forced'])
@pytest.mark.parametrize('state', ['same', 'changed', 'unknown'])
def test_gui_qa_identity_prevents_wrong_file_requests(monkeypatch, tmp_path, streaming, state):
    import fitz, hashlib
    for name in ('_async_preload_system_data','_startup_load','_preload_lemmatizer','_autosave_async','_start_document_indexes'):
        monkeypatch.setattr(app.App, name, lambda self, *args, **kwargs: None)
    path=tmp_path/'document.pdf'
    with fitz.open() as doc:
        page=doc.new_page();page.insert_text((40,60), 'ACTUAL ORIGINAL CONTENT ABOUT PHILOSOPHY')
        doc.save(path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if state=='changed':
        with path.open('ab') as f:f.write(b' ')
    text='--- Sayfa 1 ---\nACTUAL ORIGINAL CONTENT ABOUT PHILOSOPHY'
    w=app.App(); calls=[]
    try:
        w.update();w.active_pdf_path=str(path)
        w.pdfs[str(path)]={'text':text, 'pages':1, 'name':path.name, 'loaded_pdf_sha256':None if state=='unknown' else digest}
        w.pdf_histories[str(path)]=[];w.history=[];w._cross_pdf_mode=False;w._map_reduce_mode=(streaming=='forced')
        w._local_preprocessor=None;w._librarian_mode=None;w._settings['streaming_enabled']=(streaming is True)
        w.provider='ollama';w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy')
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        def fake_stream(*args,on_token,on_complete,**kwargs):
            calls.append('stream');on_token('Örnek cevap.');on_complete('Örnek cevap.\nKAYNAKLAR: 1')
        monkeypatch.setattr(app,'call_ollama_streaming',fake_stream)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append('plain') or 'Örnek cevap.\nKAYNAKLAR: 1'))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Bu metnin temel düşüncesi nedir?');w._send()
        deadline=time.monotonic()+45
        def wait():
            visible=[m for m in w._all_visible_messages if isinstance(m,dict) and m.get('role')=='assistant']
            # İşçi, mesaj callback'ini kuyruğa koyduktan sonra send kilidini
            # finally'de bırakır; yarışı önlemek için kilit-serbest de bekle.
            if (visible and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        visible=[m for m in w._all_visible_messages if isinstance(m,dict) and m.get('role')=='assistant']
        assert visible, 'No response/guard message'
        result=visible[-1]['content']
        if state=='changed':
            assert calls==[] and 'yeniden açın' in result and 'istek yapılmadı' in result
            assert not visible[-1].get('sources')
        else:
            assert calls==['stream' if streaming is True else 'plain'] and 'Örnek cevap.' in result
            assert ('kimliği bilinmiyor' in result) == (state=='unknown')
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


def test_qa_snapshot_is_rechecked_after_hash(monkeypatch):
    text='metin'; original={'text':text, 'loaded_pdf_sha256':'a'*64}
    class Window: pdfs={'/tmp/x.pdf':original}
    window=Window()
    def replace_record(*args):
        window.pdfs['/tmp/x.pdf']={'text':text, 'loaded_pdf_sha256':'a'*64}
        return ''
    monkeypatch.setattr(app,'_check_qa_pdf_identity',replace_record)
    with pytest.raises(app._QAPDFIdentityError,match='istek yapılmadı'):
        app.App._qa_identity_for_snapshot(window,'/tmp/x.pdf',text)


@GUI
def test_stream_cancel_during_qa_identity_hash_is_local_and_unlocks(monkeypatch,tmp_path):
    import hashlib, threading
    for name in ('_async_preload_system_data','_startup_load','_preload_lemmatizer','_autosave_async','_start_document_indexes'):
        monkeypatch.setattr(app.App,name,lambda self,*a,**k:None)
    path=tmp_path/'source.pdf';path.write_bytes(b'pdf')
    digest=hashlib.sha256(path.read_bytes()).hexdigest();text='--- Sayfa 1 ---\nText document.'
    import pdfchat_extraction_audit as audit
    entered=threading.Event();calls=[];errors=[]
    def slow_hash(path,cancelled,*args):
        entered.set()
        while not cancelled(): time.sleep(.01)
        raise InterruptedError('cancelled')
    monkeypatch.setattr(audit,'_hash_pdf',slow_hash)
    monkeypatch.setattr(app.messagebox,'showerror',lambda *a:errors.append(a))
    monkeypatch.setattr(app,'call_ollama_streaming',lambda *a,**k:calls.append(1))
    w=app.App()
    try:
        w.update();p=str(path);w.active_pdf_path=p;w.pdfs[p]={'text':text,'pages':1,'name':'x.pdf','loaded_pdf_sha256':digest}
        w.pdf_histories[p]=[];w.history=[];w._cross_pdf_mode=False;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=True;w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Bu yazının amacı nedir?');w._send()
        deadline=time.monotonic()+45
        stopped=[]
        def watch():
            if entered.is_set() and not stopped:
                stopped.append(True);w.send_btn.invoke()
            if stopped and not app.lock_mgr._locks['send'][1].locked() and not w.msg_area._streaming_active:
                w.quit()
            elif time.monotonic()>deadline:w.quit()
            else:w.after(20,watch)
        w.after(20,watch);w.mainloop();w.update()
        assert stopped and not calls and not errors
        assert not app.lock_mgr._locks['send'][1].locked() and not w.msg_area._streaming_active
    finally:w.destroy()


@GUI
def test_nonstream_send_preserves_preprocessor_argument_order(monkeypatch):
    for name in ('_async_preload_system_data','_startup_load','_preload_lemmatizer','_autosave_async','_start_document_indexes'):
        monkeypatch.setattr(app.App,name,lambda self,*a,**k:None)
    w=app.App();captured=[]
    try:
        w.update();path='/tmp/argument-order.pdf';text='--- Sayfa 1 ---\nMetin.'
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':1,'name':'x.pdf'}
        w.pdf_histories[path]=[];w.history=[];w._cross_pdf_mode=False;w._map_reduce_mode=False
        w._settings['streaming_enabled']=False
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy')
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        def validate():
            w._librarian_fetched_text=None;w._librarian_plan=None;w._enhanced_prompt=None
            w._intent_toml='toml';w._intent_toml_source='regex-test'
            w._preproc_pdf_context='context-test';w._preproc_pdf_pages=19;w._preproc_pdf_size=4.5
            return 'Bu metinde ne anlatılıyor?'
        monkeypatch.setattr(w,'_validate_and_get_send_text',validate)
        def capture(*args):
            captured.append(args);app.lock_mgr.release('send')
        monkeypatch.setattr(w,'_start_normal_worker',capture)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Bu metinde ne anlatılıyor?')
        w._send()
        assert len(captured)==1
        assert captured[0][14:19] == ('toml','regex-test','context-test',19,4.5)
        assert captured[0][19] is w.pdfs[path]
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('state',['same','first-changed','second-changed','unknown','missing'])
def test_cross_pdf_gui_identity_guard_and_candidate_sources(monkeypatch,tmp_path,state):
    import hashlib,fitz
    docs=[]
    for i in range(2):
        path=tmp_path/f'document202{i}.pdf'
        with fitz.open() as doc:
            p=doc.new_page();p.insert_text((40,60),f'ORIGINAL TEXT NUMBER {i+1} ABOUT DESIGN');doc.save(path)
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        text=f'--- Sayfa 1 ---\nORIGINAL TEXT NUMBER {i+1} ABOUT DESIGN'
        docs.append((path,text,digest))
    if state in ('first-changed','second-changed'):
        pos=0 if state=='first-changed' else 1
        with docs[pos][0].open('ab') as f:f.write(b' ')
    if state=='missing':docs[1][0].unlink()
    w=app.App();calls=[]
    try:
        w.update();w._cross_pdf_mode=True;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        for i,(path,text,digest) in enumerate(docs):
            w.pdfs[str(path)]={'text':text,'pages':1,'name':path.name,'loaded_pdf_sha256':None if state=='unknown' and i==1 else digest}
            w.pdf_histories[str(path)]=[]
        w.active_pdf_path=str(docs[0][0]);w.history=[];w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(a) or 'Çapraz yanıt.\nKAYNAKLAR: document2020.pdf Sayfa 1\nBELGE_KAPAĞI: YÜKSEK'))
        # Kimlik/GUI testi Zeyrek başlatmasını veya indeksleri ölçmez.
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda self,query,budget,pdf_txts:'Seçilmiş bağlam')
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Bu iki belge düşüncelerini nasıl karşılaştırıyor?');w._send()
        end=time.monotonic()+45
        def answers():return [m for m in w._all_visible_messages if isinstance(m,dict) and m.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update();assert answers()
        result=answers()[-1]
        if state in ('first-changed','second-changed','missing'):
            assert not calls and 'istek yapılmadı' in result['content'] and 'yeniden açın' in result['content']
            assert not result.get('sources')
        else:
            assert len(calls)==1 and 'Çapraz yanıt.' in result['content']
            assert not result.get('sources') and not result.get('confidence')
            assert 'Çapraz PDF kaynak uyarısı' in result['content']
            assert ('yükleme kimliği bilinmiyor' in result['content']) == (state=='unknown')
            assert not any(t.startswith('▣ document2020.pdf') for t in labels(w.msg_area._msg_widgets[-1]))
            w._cross_pdf_mode=False
            old=w._render_msg_widget(w.pdf_histories[str(docs[0][0])][-1])
            assert not any(t.startswith('▣ document2020.pdf') for t in labels(old))
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


def test_cross_pdf_hashes_ignore_reused_size_and_mtime(tmp_path):
    import hashlib
    paths=[];records={};snap=[]
    for i in range(2):
        path=tmp_path/f'p{i}.pdf';path.write_bytes(b'ORIGINAL')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        record={'text':f'text{i}','pages':1,'name':path.name,'loaded_pdf_sha256':digest}
        records[str(path)]=record
        snap.append({'path':str(path),'text':record['text'],'pages':1,'name':path.name})
        paths.append(path)
    prior=paths[1].stat();paths[1].write_bytes(b'MODIFIED');os.utime(paths[1],ns=(prior.st_atime_ns,prior.st_mtime_ns))
    assert paths[1].stat().st_size==prior.st_size and paths[1].stat().st_mtime_ns==prior.st_mtime_ns
    window=SimpleNamespace(pdfs=records)
    with pytest.raises(app._QAPDFIdentityError,match='p1.pdf.*yeniden açın'):
        app.App._qa_identities_for_cross_snapshots(window,snap)


def test_cross_pdf_rechecks_first_record_after_last_hash(monkeypatch):
    records={'first':{'text':'one','pages':1,'name':'first','loaded_pdf_sha256':'a'*64},
             'second':{'text':'two','pages':1,'name':'second','loaded_pdf_sha256':'b'*64}}
    snap=[{'path':p,'text':r['text'],'pages':r['pages'],'name':r['name']} for p,r in records.items()]
    def change_first(path,*_):
        if path=='second':records['first']={**records['first']}
        return ''
    monkeypatch.setattr(app,'_check_qa_pdf_identity',change_first)
    with pytest.raises(app._QAPDFIdentityError,match='yükleme kayıtları değişti'):
        app.App._qa_identities_for_cross_snapshots(SimpleNamespace(pdfs=records),snap)


def test_cross_pdf_rejects_duplicate_snapshot_and_cancellation():
    record={'text':'one','pages':1,'name':'one','loaded_pdf_sha256':None}
    entry={'path':'one','text':'one','pages':1,'name':'one'}
    window=SimpleNamespace(pdfs={'one':record})
    with pytest.raises(app._QAPDFIdentityError):
        app.App._qa_identities_for_cross_snapshots(window,[entry,entry])
    with pytest.raises(InterruptedError):
        app.App._qa_identities_for_cross_snapshots(window,[entry],lambda:True)


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('state',['bound','unbound','copied-record','not-ready','ready-during-selection','index-change','binding-change','not-ready-after','record-change','record-before-worker'])
def test_qa_semantic_index_binding_and_pre_request_guard(monkeypatch,mode,state):
    """A copied or replaced record/index must not supply unbound semantic evidence."""
    w=app.App();calls=[];seen=[]
    try:
        w.update();w._cross_pdf_mode=(mode=='cross');w._map_reduce_mode=False
        w._local_preprocessor=None;w._librarian_mode=None;w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        text='--- Sayfa 1 ---\n'+'Fusaro ve kavramlar üzerine bir cümle. '*100
        path='/tmp/semantic-qa-a.pdf';sem=SimpleNamespace(is_ready=(state not in ('not-ready','ready-during-selection')))
        record={'text':text,'pages':1,'name':'a.pdf','semantic_index':sem}
        if state!='unbound':record.update(_semantic_bound_index=sem,_semantic_bound_text=text,_semantic_bound_record_id=id(record))
        if state=='copied-record':record={**record}
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if mode=='cross':
            other='/tmp/semantic-qa-b.pdf';w.pdfs[other]={'text':text,'pages':1,'name':'b.pdf'};w.pdf_histories[other]=[]
        if state=='record-before-worker':
            real=w._record_user_message_for_send
            def replace(*args,**kwargs):
                value=real(*args,**kwargs)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**record}
                return value
            monkeypatch.setattr(w,'_record_user_message_for_send',replace)
        def select(semantic):
            seen.append(semantic)
            if state=='index-change':record['semantic_index']=SimpleNamespace(is_ready=True)
            if state=='binding-change':record['_semantic_bound_index']=object()
            if state in ('not-ready-after','ready-during-selection'):sem.is_ready=(state=='ready-during-selection')
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**record}
            return '--- Sayfa 1 ---\nFusaro kavramı.'
        def single(self,query,budget,pdf_txt,**kw):return select(kw.get('semantic_index'))
        def multi(self,query,budget,pdf_txts):return select(pdf_txts[0][3])
        monkeypatch.setattr(app.ChatEngine,'smart_context',single)
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',multi)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'Tek yanıt.'))
        def streaming(*a,on_token,on_complete,**kw):calls.append(1);on_token('Tek yanıt.');on_complete('Tek yanıt.')
        monkeypatch.setattr(app,'call_ollama_streaming',streaming)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Fusaro ile ilişkili kavram nedir?');w._send()
        deadline=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update();assert answers()
        rejected=state in ('index-change','binding-change','not-ready-after','record-change','record-before-worker')
        if rejected:
            assert not calls and 'istek yapılmadı' in answers()[-1]['content']
        else:
            assert calls==[1] and 'Tek yanıt.' in answers()[-1]['content']
            assert seen==[sem if state=='bound' else None]
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


@pytest.mark.parametrize('provider,streaming',[('groq',False),('groq',True),('ollama',False),('ollama',True),('cohere',False),('cohere',True)])
def test_semantic_request_guard_is_rechecked_after_rate_limit(monkeypatch,provider,streaming):
    """An index replaced while waiting for rate limits must not reach the provider."""
    changed=[];sent=[]
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *_:changed.append(True))
    def guard():
        if changed:raise app._QAPDFIdentityError('İndeks değişti; istek yapılmadı')
    monkeypatch.setattr(app,'_post_groq_chat',lambda *a,**k:sent.append(1))
    monkeypatch.setattr(app,'_post_groq_chat_streaming',lambda *a,**k:sent.append(1))
    monkeypatch.setattr(app,'_prepare_groq_request',lambda model,msgs,system,completion:(system,msgs,completion or 100))
    monkeypatch.setattr(app,'COHERE_AVAILABLE',True)
    monkeypatch.setattr(app,'_check_cohere_token_budget',lambda model,total,count,limit:limit or 100)
    monkeypatch.setattr(app,'_get_cohere_client',lambda key:SimpleNamespace(chat=lambda **k:sent.append(1),chat_stream=lambda **k:sent.append(1)))
    monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:sent.append(1)))
    # Internal thread-local guard exists only for the duration of a QA request.
    app._QA_REQUEST_GUARD_LOCAL.active=guard
    try:
        with pytest.raises(app._QAPDFIdentityError,match='istek yapılmadı'):
            args=('key','model',[{'role':'user','content':'soru'}],'sistem')
            if provider=='groq':
                app._post_groq_with_budget(*args,100,streaming=streaming)
            elif provider=='ollama':
                if streaming:app.call_ollama_streaming(*args,on_token=lambda x:None,on_complete=lambda x:None)
                else:app.call_ollama(*args)
            else:
                if streaming:app.call_cohere_streaming(*args,on_token=lambda x:None,on_complete=lambda x:None)
                else:app.call_cohere(*args)
        assert changed and not sent
    finally:app._QA_REQUEST_GUARD_LOCAL.active=None


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
def test_semantic_guard_reaches_transport_after_rate_wait(monkeypatch,mode):
    """Exercise the real Ollama transport up to, but not including, HTTP."""
    w=app.App();sent=[];rate=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False
        w._local_preprocessor=None;w._librarian_mode=None;w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        text='--- Sayfa 1 ---\n'+'Fusaro üzerine bir cümle. '*100;path='/tmp/qa-rate-a.pdf'
        sem=SimpleNamespace(is_ready=True);record={'text':text,'pages':1,'name':'a.pdf','semantic_index':sem}
        record.update(_semantic_bound_index=sem,_semantic_bound_text=text,_semantic_bound_record_id=id(record))
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if mode=='cross':
            other='/tmp/qa-rate-b.pdf';w.pdfs[other]={'text':text,'pages':1,'name':'b.pdf'};w.pdf_histories[other]=[]
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda self,*a,**k:'--- Sayfa 1 ---\nFusaro')
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda self,*a,**k:'--- Sayfa 1 ---\nFusaro')
        def wait_rate(provider):rate.append(provider);record['semantic_index']=SimpleNamespace(is_ready=True)
        monkeypatch.setattr(app,'_enforce_rate_limit',wait_rate)
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:sent.append(1)))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Fusaro ile ilişkili kavram nedir?');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert rate==['ollama'] and not sent and answers() and 'istek yapılmadı' in answers()[-1]['content']
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


@GUI
def test_cross_semantic_guard_checks_second_document(monkeypatch):
    w=app.App();sent=[]
    try:
        w.update();w._cross_pdf_mode=True;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None;w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        text='--- Sayfa 1 ---\n'+'Karşılaştırma metni. '*100;records=[]
        for n in (1,2):
            p=f'/tmp/cross-sem-{n}.pdf';sem=SimpleNamespace(is_ready=True)
            r={'text':text,'pages':1,'name':f'{n}.pdf','semantic_index':sem}
            r.update(_semantic_bound_index=sem,_semantic_bound_text=text,_semantic_bound_record_id=id(r));records.append(r)
            w.pdfs[p]=r;w.pdf_histories[p]=[]
        w.active_pdf_path='/tmp/cross-sem-1.pdf';w.history=[]
        def select(self,query,budget,pdf_txts):
            assert pdf_txts[0][3] is records[0]['semantic_index'] and pdf_txts[1][3] is records[1]['semantic_index']
            records[1]['_semantic_bound_text']='başka';return 'bağlam'
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',select)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(sent.append(1) or 'YANIT'))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Belge kavramlarını karşılaştır');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert answers() and 'istek yapılmadı' in answers()[-1]['content'] and not sent
    finally:w.destroy()


@pytest.mark.parametrize('multi',[False,True])
def test_semantic_request_threadlocal_guard_restored_on_error(monkeypatch,multi):
    engine=app.ChatEngine('ollama','dummy','model');calls=[]
    monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
    monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nÖrnek')
    monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda *a,**k:'örnek')
    monkeypatch.setattr(app,'call_api',lambda *a,**k:app._run_qa_request_guard())
    def before(*args):
        calls.append(1)
        if len(calls)>1:raise app._QAPDFIdentityError('istek yapılmadı')
    previous=lambda:None;app._QA_REQUEST_GUARD_LOCAL.active=previous
    try:
        with pytest.raises(app._QAPDFIdentityError):
            if multi:
                engine.send_message_multi('Kavram nedir?',[{'name':'a','text':'metin','pages':1}],[],before_request=before)
            else:
                engine.send_message('Kavram nedir?','--- Sayfa 1 ---\n'+'A'*1000,'a',1,[],before_request=before)
        assert calls==[1,1] and app._QA_REQUEST_GUARD_LOCAL.active is previous
        if not multi:assert app._QA_SCOPE_LOCAL.active is None
    finally:app._QA_REQUEST_GUARD_LOCAL.active=None


def test_semantic_request_guard_is_thread_local():
    import threading
    set_up=threading.Event();release=threading.Event();seen=[]
    def first():
        app._QA_REQUEST_GUARD_LOCAL.active=lambda:seen.append('first guard')
        set_up.set();assert release.wait(5);app._run_qa_request_guard()
    def second():
        assert set_up.wait(5);app._run_qa_request_guard();seen.append('second independent');release.set()
    a=threading.Thread(target=first);b=threading.Thread(target=second);a.start();b.start();a.join(10);b.join(10)
    assert not a.is_alive() and not b.is_alive() and seen==['second independent','first guard']


@pytest.mark.parametrize('scope',['whole','target','summary'])
def test_qa_does_not_abort_for_unused_semantic_index_change(monkeypatch,scope):
    engine=app.ChatEngine('ollama','dummy','model');calls=[];flags=[]
    text='--- Sayfa 1 ---\n'+'Birinci sayfada uzun örnek metin. '*60+'\n--- Sayfa 2 ---\n'+'İkinci sayfada başka örnek metin. '*60
    index=SimpleNamespace(is_ready=True);record={'text':text,'semantic_index':index}
    record.update(_semantic_bound_index=index,_semantic_bound_text=text,_semantic_bound_record_id=id(record))
    window=SimpleNamespace(pdfs={'p.pdf':record})
    sem,guard=app.App._qa_semantic_snapshot(window,'p.pdf',text)
    assert sem is index
    monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(10000 if scope=='whole' else 700,100,hist))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'YANIT'))
    original_prompt=engine.build_system_prompt
    def prompt(*a,**kw):
        result=original_prompt(*a,**kw);record['semantic_index']=object();return result
    monkeypatch.setattr(engine,'build_system_prompt',prompt)
    query={'whole':'Fusaro hangi kavram?', 'target':'1. sayfayı açıkla', 'summary':'Bu belge ne hakkında?'}[scope]
    def before(may_use):flags.append(may_use);guard(may_use)
    answer,*_=engine.send_message(query,text,'p.pdf',2,[],semantic_index=sem,before_request=before)
    assert calls==[1] and flags==[False] and 'YANIT' in answer


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('state',['bound','unbound','copied-record','not-ready','ready-during-selection','index-change','binding-change','not-ready-after','record-change','record-before-worker'])
def test_qa_bm25_index_binding_and_pre_request_guard(monkeypatch,mode,state):
    """A copied or replaced record/index must not supply unbound BM25 evidence."""
    w=app.App();calls=[];seen=[]
    try:
        w.update();w._cross_pdf_mode=(mode=='cross');w._map_reduce_mode=False
        w._local_preprocessor=None;w._librarian_mode=None;w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        text='--- Sayfa 1 ---\n'+'Fusaro ve kavramlar üzerine bir cümle. '*100
        path='/tmp/semantic-qa-a.pdf';sem=SimpleNamespace(is_ready=(state not in ('not-ready','ready-during-selection')))
        record={'text':text,'pages':1,'name':'a.pdf','bm25_index':sem}
        if state!='unbound':record.update(_bm25_bound_index=sem,_bm25_bound_text=text,_bm25_bound_record_id=id(record))
        if state=='copied-record':record={**record}
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if mode=='cross':
            other='/tmp/semantic-qa-b.pdf';w.pdfs[other]={'text':text,'pages':1,'name':'b.pdf'};w.pdf_histories[other]=[]
        if state=='record-before-worker':
            real=w._record_user_message_for_send
            def replace(*args,**kwargs):
                value=real(*args,**kwargs)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**record}
                return value
            monkeypatch.setattr(w,'_record_user_message_for_send',replace)
        def select(semantic):
            seen.append(semantic)
            if state=='index-change':record['bm25_index']=SimpleNamespace(is_ready=True)
            if state=='binding-change':record['_bm25_bound_index']=object()
            if state in ('not-ready-after','ready-during-selection'):sem.is_ready=(state=='ready-during-selection')
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**record}
            return '--- Sayfa 1 ---\nFusaro kavramı.'
        def single(self,query,budget,pdf_txt,**kw):return select(kw.get('bm25_index'))
        def multi(self,query,budget,pdf_txts):return select(pdf_txts[0][2])
        monkeypatch.setattr(app.ChatEngine,'smart_context',single)
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',multi)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'Tek yanıt.'))
        def streaming(*a,on_token,on_complete,**kw):calls.append(1);on_token('Tek yanıt.');on_complete('Tek yanıt.')
        monkeypatch.setattr(app,'call_ollama_streaming',streaming)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Fusaro ile ilişkili kavram nedir?');w._send()
        deadline=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update();assert answers()
        rejected=state in ('index-change','binding-change','not-ready-after','record-change','record-before-worker')
        if rejected:
            assert not calls and 'istek yapılmadı' in answers()[-1]['content']
        else:
            assert calls==[1] and 'Tek yanıt.' in answers()[-1]['content']
            assert seen==[sem if state=='bound' else None]
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()



@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
def test_bm25_guard_reaches_transport_after_rate_wait(monkeypatch,mode):
    """Exercise the real Ollama transport up to, but not including, HTTP."""
    w=app.App();sent=[];rate=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False
        w._local_preprocessor=None;w._librarian_mode=None;w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        text='--- Sayfa 1 ---\n'+'Fusaro üzerine bir cümle. '*100;path='/tmp/qa-rate-a.pdf'
        sem=SimpleNamespace(is_ready=True);record={'text':text,'pages':1,'name':'a.pdf','bm25_index':sem}
        record.update(_bm25_bound_index=sem,_bm25_bound_text=text,_bm25_bound_record_id=id(record))
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if mode=='cross':
            other='/tmp/qa-rate-b.pdf';w.pdfs[other]={'text':text,'pages':1,'name':'b.pdf'};w.pdf_histories[other]=[]
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda self,*a,**k:'--- Sayfa 1 ---\nFusaro')
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda self,*a,**k:'--- Sayfa 1 ---\nFusaro')
        def wait_rate(provider):rate.append(provider);record['bm25_index']=SimpleNamespace(is_ready=True)
        monkeypatch.setattr(app,'_enforce_rate_limit',wait_rate)
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:sent.append(1)))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Fusaro ile ilişkili kavram nedir?');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert rate==['ollama'] and not sent and answers() and 'istek yapılmadı' in answers()[-1]['content']
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


@GUI
def test_cross_bm25_guard_checks_second_document(monkeypatch):
    w=app.App();sent=[]
    try:
        w.update();w._cross_pdf_mode=True;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None;w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        text='--- Sayfa 1 ---\n'+'Karşılaştırma metni. '*100;records=[]
        for n in (1,2):
            p=f'/tmp/cross-bm-{n}.pdf';sem=SimpleNamespace(is_ready=True)
            r={'text':text,'pages':1,'name':f'{n}.pdf','bm25_index':sem}
            r.update(_bm25_bound_index=sem,_bm25_bound_text=text,_bm25_bound_record_id=id(r));records.append(r)
            w.pdfs[p]=r;w.pdf_histories[p]=[]
        w.active_pdf_path='/tmp/cross-bm-1.pdf';w.history=[]
        def select(self,query,budget,pdf_txts):
            assert pdf_txts[0][2] is records[0]['bm25_index'] and pdf_txts[1][2] is records[1]['bm25_index']
            records[1]['_bm25_bound_text']='başka';return 'bağlam'
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',select)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(sent.append(1) or 'YANIT'))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Belge kavramlarını karşılaştır');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert answers() and 'istek yapılmadı' in answers()[-1]['content'] and not sent
    finally:w.destroy()



@pytest.mark.parametrize('scope',['whole','target','summary'])
def test_qa_bm25_guard_only_enforces_when_index_may_be_used(monkeypatch,scope):
    engine=app.ChatEngine('ollama','dummy','model');calls=[];flags=[]
    text='--- Sayfa 1 ---\n'+'Birinci sayfada uzun örnek metin. '*60+'\n--- Sayfa 2 ---\n'+'İkinci sayfada başka örnek metin. '*60
    index=SimpleNamespace(is_ready=True);record={'text':text,'bm25_index':index}
    record.update(_bm25_bound_index=index,_bm25_bound_text=text,_bm25_bound_record_id=id(record))
    window=SimpleNamespace(pdfs={'p.pdf':record})
    bm,sem,guard=app.App._qa_indexes_snapshot(window,'p.pdf',text);assert bm is index and sem is None
    monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(10000 if scope=='whole' else 700,100,hist))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'YANIT'))
    original_prompt=engine.build_system_prompt
    def prompt(*a,**kw):result=original_prompt(*a,**kw);record['bm25_index']=object();return result
    monkeypatch.setattr(engine,'build_system_prompt',prompt)
    monkeypatch.setattr(engine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nBirinci sayfanın içeriği burada bulunur.')
    query={'whole':'Fusaro hangi kavram?', 'target':'1. sayfayı açıkla', 'summary':'Bu belge ne hakkında?'}[scope]
    def before(bm_may,sem_may):flags.append((bm_may,sem_may));guard(bm_may,sem_may)
    if scope=='summary':
        with pytest.raises(app._QAPDFIdentityError,match='BM25.*istek yapılmadı'):
            engine.send_message(query,text,'p.pdf',2,[],bm25_index=bm,before_indexes_request=before)
        assert flags==[(True,False)] and not calls
    else:
        answer,*_=engine.send_message(query,text,'p.pdf',2,[],bm25_index=bm,before_indexes_request=before)
        assert flags==[(False,False)] and calls==[1] and 'YANIT' in answer


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('changed',['bm25','semantic'])
def test_hybrid_qa_guards_both_indexes_together(monkeypatch,mode,changed):
    w=app.App();calls=[];seen=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        text='--- Sayfa 1 ---\n'+'Karma arama için örnek metin. '*100;path='/tmp/hybrid-qa.pdf'
        bm=SimpleNamespace(is_ready=True);sem=SimpleNamespace(is_ready=True)
        record={'text':text,'pages':1,'name':'a.pdf','bm25_index':bm,'semantic_index':sem}
        for kind,idx in [('bm25',bm),('semantic',sem)]:
            record.update({f'_{kind}_bound_index':idx,f'_{kind}_bound_text':text,f'_{kind}_bound_record_id':id(record)})
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if mode=='cross':
            p='/tmp/hybrid-qa2.pdf';w.pdfs[p]={'text':text,'pages':1,'name':'b.pdf'};w.pdf_histories[p]=[]
        def select(bm_val,sem_val):
            seen.append((bm_val,sem_val));record[f'_{changed}_bound_index']=object()
            return '--- Sayfa 1 ---\nKarma sonuç.'
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda self,q,b,t,**kw:select(kw.get('bm25_index'),kw.get('semantic_index')))
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda self,q,b,items:select(items[0][2],items[0][3]))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'YANIT'))
        def stream(*a,on_token,on_complete,**kw):calls.append(1);on_complete('YANIT')
        monkeypatch.setattr(app,'call_ollama_streaming',stream)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Kavramları açıkla');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert seen==[(bm,sem)] and not calls and answers() and 'istek yapılmadı' in answers()[-1]['content']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('stage',['disk-selection','disk-rate','digest-before','pages-before','name-before','digest-selection','pages-selection','name-selection'])
def test_qa_rechecks_pdf_file_and_loaded_metadata_before_request(monkeypatch,tmp_path,mode,stage):
    import hashlib
    path=tmp_path/'a.pdf';path.write_bytes(b'ORIGINAL');stat=path.stat();digest=hashlib.sha256(path.read_bytes()).hexdigest()
    text='--- Sayfa 1 ---\n'+'Fusaro hakkında uzunca bir ifade. '*100
    w=app.App();calls=[];changed=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        rec={'text':text,'pages':1,'name':'a.pdf','loaded_pdf_sha256':digest}
        w.pdfs[str(path)]=rec;w.pdf_histories[str(path)]=[];w.active_pdf_path=str(path);w.history=[]
        if mode=='cross':
            second=tmp_path/'b.pdf';second.write_bytes(b'OTHERPDF');other_digest=hashlib.sha256(second.read_bytes()).hexdigest()
            w.pdfs[str(second)]={'text':text,'pages':1,'name':'b.pdf','loaded_pdf_sha256':other_digest};w.pdf_histories[str(second)]=[]
        def change():
            if changed:return
            changed.append(stage)
            if stage.startswith('disk'):
                path.write_bytes(b'MODIFIED');os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
                assert path.stat().st_size==stat.st_size and path.stat().st_mtime_ns==stat.st_mtime_ns
            elif stage.startswith('digest'):rec['loaded_pdf_sha256']=None
            elif stage.startswith('pages'):rec['pages']=2
            elif stage.startswith('name'):rec['name']='different.pdf'
        if stage.endswith('before'):
            real=w._record_user_message_for_send
            def change_before(*a,**k):value=real(*a,**k);change();return value
            monkeypatch.setattr(w,'_record_user_message_for_send',change_before)
        def select(*a,**k):
            if stage.endswith('selection'):change()
            return '--- Sayfa 1 ---\nFusaro örnek metin.'
        monkeypatch.setattr(app.ChatEngine,'smart_context',select)
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',select)
        class Response:
            # aday-90m: ana-uç native /api/chat — mock-format güncellendi
            status_code=200
            def json(self):return {'message':{'content':'YANIT'},'done':True}
            def iter_lines(self,**kw):return iter([native_token('YANIT'),native_done()])
            def close(self):pass
        def post(*a,**k):calls.append(1);return Response()
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=post))
        def rate(provider):
            if stage=='disk-rate':change()
        monkeypatch.setattr(app,'_enforce_rate_limit',rate)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','Fusaro kavramını açıkla');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert changed and not calls and answers() and 'istek yapılmadı' in answers()[-1]['content']
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


def test_cross_pdf_rechecks_first_file_stat_after_hashing_last(monkeypatch,tmp_path):
    import hashlib
    import pdfchat_extraction_audit as audit
    records={};snap=[];paths=[]
    for i in range(2):
        p=tmp_path/f'{i}.pdf';p.write_bytes(b'ORIGINAL');paths.append(p)
        r={'text':f'text{i}','pages':1,'name':p.name,'loaded_pdf_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
        records[str(p)]=r;snap.append({'path':str(p),'text':r['text'],'pages':1,'name':p.name})
    old=paths[0].stat();real_hash=audit._hash_pdf
    def hash_and_change(path,*args):
        if str(path)==str(paths[1]):
            replacement=tmp_path/'replacement.pdf';replacement.write_bytes(b'MODIFIED')
            os.utime(replacement,ns=(old.st_atime_ns,old.st_mtime_ns));os.replace(replacement,paths[0])
            assert paths[0].stat().st_size==old.st_size and paths[0].stat().st_mtime_ns==old.st_mtime_ns
        return real_hash(path,*args)
    monkeypatch.setattr(audit,'_hash_pdf',hash_and_change)
    with pytest.raises(app._QAPDFIdentityError,match='değiş'):
        app.App._qa_identities_for_cross_snapshots(SimpleNamespace(pdfs=records),snap)


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('unknown',[False,True])
def test_qa_rehashes_at_dispatch_once_per_pdf_and_reports_unknown(monkeypatch,tmp_path,mode,unknown):
    import hashlib
    import pdfchat_extraction_audit as audit
    path=tmp_path/'a.pdf';path.write_bytes(b'ORIGINAL');digest=hashlib.sha256(path.read_bytes()).hexdigest()
    text='--- Sayfa 1 ---\n'+'Fusaro hakkında bir ifade. '*100
    w=app.App();sent=[];hashes=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        w.pdfs[str(path)]={'text':text,'pages':1,'name':'a.pdf','loaded_pdf_sha256':None if unknown else digest}
        w.pdf_histories[str(path)]=[];w.active_pdf_path=str(path);w.history=[]
        if mode=='cross':
            other=tmp_path/'b.pdf';other.write_bytes(b'OTHERPDF');d=hashlib.sha256(other.read_bytes()).hexdigest()
            w.pdfs[str(other)]={'text':text,'pages':1,'name':'b.pdf','loaded_pdf_sha256':d};w.pdf_histories[str(other)]=[]
        real_hash=audit._hash_pdf
        def hashing(path,*args):hashes.append(path);return real_hash(path,*args)
        monkeypatch.setattr(audit,'_hash_pdf',hashing)
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nFusaro metni.')
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda *a,**k:'--- Sayfa 1 ---\nFusaro metni.')
        monkeypatch.setattr(app,'_enforce_rate_limit',lambda *_:None)
        class Response:
            # aday-90m: ana-uç native /api/chat — mock-format güncellendi
            status_code=200
            def json(self):return {'message':{'content':'YANIT'},'done':True}
            def iter_lines(self,**kw):return iter([native_token('YANIT'),native_done()])
            def close(self):pass
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:(sent.append(1) or Response())))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Fusaro kavramını açıkla');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert sent==[1] and answers() and 'YANIT' in answers()[-1]['content']
        assert ('kimliği bilinmiyor' in answers()[-1]['content'])==unknown
        expected_per_round=(0 if unknown else 1)+(1 if mode=='cross' else 0)
        assert len(hashes)==2*expected_per_round
    finally:w.destroy()


@GUI
def test_stream_cancel_during_second_pdf_hash_does_not_send(monkeypatch,tmp_path):
    import hashlib,threading
    import pdfchat_extraction_audit as audit
    path=tmp_path/'a.pdf';path.write_bytes(b'ORIGINAL');digest=hashlib.sha256(path.read_bytes()).hexdigest()
    text='--- Sayfa 1 ---\n'+'Fusaro uzun metin. '*100;w=app.App();entered=threading.Event();sent=[];hashes=[]
    try:
        w.update();w._cross_pdf_mode=False;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=True;w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        w.pdfs[str(path)]={'text':text,'pages':1,'name':'a.pdf','loaded_pdf_sha256':digest};w.pdf_histories[str(path)]=[];w.active_pdf_path=str(path);w.history=[]
        monkeypatch.setattr(app,'calc_context_budget',lambda model,provider,hist:(700,100,hist))
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nFusaro metni.')
        monkeypatch.setattr(app,'_enforce_rate_limit',lambda *_:None)
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:sent.append(1)))
        real=audit._hash_pdf
        def hashing(path,cancelled,*args):
            hashes.append(1)
            if len(hashes)==2:
                entered.set()
                while not cancelled():time.sleep(.01)
                raise InterruptedError('cancelled')
            return real(path,cancelled,*args)
        monkeypatch.setattr(audit,'_hash_pdf',hashing)
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Fusaro kavramını açıkla');w._send()
        end=time.monotonic()+45;stopped=[]
        def watch():
            if entered.is_set() and not stopped:stopped.append(1);w.send_btn.invoke()
            if (stopped and not app.lock_mgr._locks['send'][1].locked() and not w.msg_area._streaming_active) or time.monotonic()>end:w.quit()
            else:w.after(20,watch)
        w.after(20,watch);w.mainloop();w.update()
        assert stopped and len(hashes)==2 and not sent and not app.lock_mgr._locks['send'][1].locked()
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('provider',['groq','cohere'])
@pytest.mark.parametrize('mode',['stream','normal'])
def test_qa_file_changed_during_rate_wait_blocks_other_provider_transports(monkeypatch,tmp_path,provider,mode):
    import hashlib
    p=tmp_path/'file.pdf';p.write_bytes(b'ORIGINAL');stat=p.stat();digest=hashlib.sha256(p.read_bytes()).hexdigest()
    text='--- Sayfa 1 ---\n'+'Bir örnek kaynak ifadesi. '*100;w=app.App();sent=[];waits=[]
    try:
        w.update();w._cross_pdf_mode=False;w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=mode=='stream';w.provider=provider
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        w.pdfs[str(p)]={'text':text,'pages':1,'name':'a.pdf','loaded_pdf_sha256':digest};w.pdf_histories[str(p)]=[];w.active_pdf_path=str(p);w.history=[]
        monkeypatch.setattr(app,'calc_context_budget',lambda model,prov,hist:(700,100,hist))
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nÖrnek kaynak.')
        def rate(_):waits.append(1);p.write_bytes(b'MODIFIED');os.utime(p,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        monkeypatch.setattr(app,'_enforce_rate_limit',rate)
        monkeypatch.setattr(app,'_prepare_groq_request',lambda model,msgs,system,completion:(system,msgs,completion or 100))
        monkeypatch.setattr(app,'_post_groq_chat',lambda *a,**k:sent.append(1))
        monkeypatch.setattr(app,'_post_groq_chat_streaming',lambda *a,**k:sent.append(1))
        monkeypatch.setattr(app,'COHERE_AVAILABLE',True)
        monkeypatch.setattr(app,'_check_cohere_token_budget',lambda model,total,count,limit:limit or 100)
        monkeypatch.setattr(app,'_get_cohere_client',lambda key:SimpleNamespace(chat=lambda **k:sent.append(1),chat_stream=lambda **k:sent.append(1)))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Bu kavramı açıkla');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert waits and not sent and answers() and 'istek yapılmadı' in answers()[-1]['content']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('mode',['stream','normal','cross'])
@pytest.mark.parametrize('kind',['bm25','semantic'])
def test_qa_detects_index_change_during_file_hash(monkeypatch,tmp_path,mode,kind):
    import hashlib
    import pdfchat_extraction_audit as audit
    p=tmp_path/'file.pdf';p.write_bytes(b'ORIGINAL');digest=hashlib.sha256(p.read_bytes()).hexdigest()
    text='--- Sayfa 1 ---\n'+'Bir örnek kaynak ifadesi. '*100;w=app.App();sent=[];changed=[]
    try:
        w.update();w._cross_pdf_mode=mode=='cross';w._map_reduce_mode=False;w._local_preprocessor=None;w._librarian_mode=None
        w._settings['streaming_enabled']=mode=='stream';w.provider='ollama'
        w.api_entry.delete(0,'end');w.api_entry.insert(0,'dummy');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        idx=SimpleNamespace(is_ready=True);r={'text':text,'pages':1,'name':'a.pdf','loaded_pdf_sha256':digest,f'{kind}_index':idx}
        r.update({f'_{kind}_bound_index':idx,f'_{kind}_bound_text':text,f'_{kind}_bound_record_id':id(r)})
        w.pdfs[str(p)]=r;w.pdf_histories[str(p)]=[];w.active_pdf_path=str(p);w.history=[]
        if mode=='cross':
            q=tmp_path/'b.pdf';q.write_bytes(b'OTHERPDF');d=hashlib.sha256(q.read_bytes()).hexdigest()
            w.pdfs[str(q)]={'text':text,'pages':1,'name':'b.pdf','loaded_pdf_sha256':d};w.pdf_histories[str(q)]=[]
        monkeypatch.setattr(app,'calc_context_budget',lambda model,prov,hist:(700,100,hist))
        monkeypatch.setattr(app.ChatEngine,'smart_context',lambda *a,**k:'--- Sayfa 1 ---\nÖrnek kaynak.')
        monkeypatch.setattr(app.ChatEngine,'smart_context_multi',lambda *a,**k:'--- Sayfa 1 ---\nÖrnek kaynak.')
        monkeypatch.setattr(app,'_enforce_rate_limit',lambda *_:None)
        real=audit._hash_pdf
        def mutate(path,*args):
            value=real(path,*args)
            if not changed:r[f'_{kind}_bound_index']=object();changed.append(1)
            return value
        monkeypatch.setattr(audit,'_hash_pdf',mutate)
        monkeypatch.setattr(app,'_get_ollama_session',lambda:SimpleNamespace(post=lambda *a,**k:sent.append(1)))
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0','Bu kavramı açıkla');w._send()
        end=time.monotonic()+45
        def answers():return [x for x in w._all_visible_messages if isinstance(x,dict) and x.get('role')=='assistant']
        def wait():
            if (answers() and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>end:w.quit()
            else:w.after(30,wait)
        w.after(30,wait);w.mainloop();w.update()
        assert changed and not sent and answers() and 'istek yapılmadı' in answers()[-1]['content']
    finally:w.destroy()
