"""Credentials: replacing an old key must survive switching, failure and restart."""
import os
import sys
import types
import pytest
import pdf_chat_app_v44 as app


@pytest.fixture(autouse=True)
def _dis_aktarim_izinli(monkeypatch):
    # Bu dosya sağlayıcı çağrısını taklit eder; belge gönderimi onaylı sayılır.
    # Onay penceresi gerçek ekranda açılınca test sonsuza kadar bekliyordu.
    # App.__init__ köprüyü kendi yöntemine bağlar; bu yüzden yöntem de yamanır.
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")
    monkeypatch.setattr(app.App, "_kvkk_dis_aktarim_onayi",
                        lambda *a, **k: "allow_chat")


@pytest.fixture
def fake_keyring(monkeypatch):
    state = {'values': {}, 'write_fails': False, 'read_fails': False, 'delete_fails': False}
    def get(service, user):
        if state['read_fails']:
            raise RuntimeError('backend unavailable')
        return state['values'].get((service, user))
    def put(service, user, value):
        if state['write_fails']:
            raise RuntimeError('backend unavailable')
        state['values'][(service, user)] = value
    def delete(service, user):
        if state['delete_fails']:
            raise RuntimeError('backend unavailable')
        state['values'].pop((service, user), None)
    monkeypatch.setitem(sys.modules, 'keyring', types.SimpleNamespace(get_password=get, set_password=put, delete_password=delete))
    return state


def test_load_respects_last_explicit_settings_and_empty_over_old_values(monkeypatch, fake_keyring):
    fake_keyring['values'][('pdfchat', 'ollama_key')] = 'old-keyring'
    monkeypatch.setenv('OLLAMA_API_KEY', 'old-environment')
    assert app._load_api_key_secure('ollama', {'ollama_key_source': 'settings', 'ollama_key': 'new-settings'}) == 'new-settings'
    assert app._load_api_key_secure('ollama', {'ollama_key_source': 'settings', 'ollama_key': ''}) == ''
    # Legacy fallback settings did not necessarily have a source marker.
    assert app._load_api_key_secure('ollama', {'ollama_key': 'legacy-settings'}) == 'legacy-settings'
    assert app._load_api_key_secure('ollama', {}) == 'old-keyring'
    fake_keyring['read_fails'] = True
    assert app._load_api_key_secure('ollama', {'ollama_key_source': 'keyring'}) == ''
    assert app._load_api_key_secure('ollama', {}) == 'old-environment'


def test_secure_backend_errors_do_not_leak_or_abort(fake_keyring, caplog):
    fake_keyring['write_fails'] = True
    assert not app._save_api_key_secure('ollama', 'secret-never-log')
    assert 'secret-never-log' not in caplog.text


GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')

@pytest.fixture
def gui(monkeypatch, tmp_path, fake_keyring):
    monkeypatch.setattr(type(app.CONFIG), 'SETTINGS_FILE', property(lambda self: str(tmp_path / 'settings.toml')))
    for name in ('_startup_load', '_async_preload_system_data', '_preload_lemmatizer'):
        monkeypatch.setattr(app.App, name, lambda self: None)
    monkeypatch.setenv('OLLAMA_API_KEY', 'old-environment')
    monkeypatch.setattr(app, '_check_ollama_cloud_key', lambda key: ('ok', '✓ Ollama anahtarı doğrulandı') if key == 'correct' else ('err', '✗ Ollama anahtarı geçersiz (401)'))
    monkeypatch.setattr(app, '_check_groq_cloud_key', lambda key: ('warn', 'test kontrolü'))
    monkeypatch.setattr(app, '_check_cohere_cloud_key', lambda key: ('warn', 'test kontrolü'))
    w = app.App()
    yield w, fake_keyring
    try:
        w.destroy()
    except Exception:
        pass


def set_entry(w, value):
    w.api_entry.delete(0, 'end')
    if value:
        w.api_entry.insert(0, value)


@GUI
def test_replace_bad_key_switch_provider_restart_with_stale_keyring_and_env(gui):
    w, keyring = gui
    w._switch('ollama')
    set_entry(w, 'bad')
    assert w._save_api_key()
    assert keyring['values'][('pdfchat', 'ollama_key')] == 'bad'
    # Backend becomes unavailable for writes while stale key remains readable.
    keyring['write_fails'] = True
    set_entry(w, 'correct')
    w._switch('groq')  # No synthetic FocusOut: _switch must persist old entry first.
    assert w.provider == 'groq'
    assert app.load_settings()['ollama_key'] == 'correct'
    assert app.load_settings()['ollama_key_source'] == 'settings'
    assert keyring['values'][('pdfchat', 'ollama_key')] == 'bad'
    w._switch('ollama')
    assert w.api_entry.get() == 'correct'
    w.destroy()
    w2 = app.App()
    try:
        w2._switch('ollama')
        assert w2.api_entry.get() == 'correct'
        assert not (os.stat(app.CONFIG.SETTINGS_FILE).st_mode & 0o077)
    finally:
        w2.destroy()


@GUI
def test_provider_keys_stay_separate_when_switching_without_focusout(gui):
    w, state = gui
    set_entry(w, 'groq-one')
    w._switch('ollama')
    set_entry(w, 'ollama-two')
    w._switch('cohere')
    set_entry(w, 'cohere-three')
    w._switch('groq')
    assert w.api_entry.get() == 'groq-one'
    w._switch('ollama')
    assert w.api_entry.get() == 'ollama-two'
    w._switch('cohere')
    assert w.api_entry.get() == 'cohere-three'


@GUI
def test_clear_key_does_not_resurrect_stale_keyring_or_environment(gui):
    w, state = gui
    w._switch('ollama')
    set_entry(w, 'bad')
    w._save_api_key()
    state['delete_fails'] = True
    set_entry(w, '')
    w._switch('groq')
    w._switch('ollama')
    assert w.api_entry.get() == ''
    assert app.load_settings()['ollama_key_source'] == 'settings'
    assert app.load_settings()['ollama_key'] == ''


@GUI
def test_write_failure_does_not_switch_and_retry_succeeds(gui, monkeypatch):
    w, _ = gui
    w._switch('ollama')
    set_entry(w, 'correct')
    original = app.save_settings
    monkeypatch.setattr(app, 'save_settings', lambda _: False)
    w._switch('groq')
    assert w.provider == 'ollama' and w.api_entry.get() == 'correct'
    assert w._api_loaded_value != 'correct'
    monkeypatch.setattr(app, 'save_settings', original)
    w._switch('groq')
    w._switch('ollama')
    assert w.api_entry.get() == 'correct'


@GUI
@pytest.mark.parametrize('streaming', [True, False])
def test_sending_after_wrong_key_uses_current_correct_key(gui, monkeypatch, streaming):
    w, _ = gui
    w._switch('ollama')
    path = '/tmp/mock-pdf.pdf'
    w.pdfs[path] = {'text': '--- Sayfa 1 ---\nMetin', 'name': 'mock-pdf.pdf', 'pages': 1}
    w.pdf_histories[path] = []
    w.active_pdf_path = path
    w._enable_input()
    w._ph_active = False
    w._settings['streaming_enabled'] = streaming
    sent = []
    def worker(*args):
        sent.append((args[0], args[7]))
        app.lock_mgr.release('send')
    monkeypatch.setattr(w, '_start_streaming_worker', worker)
    monkeypatch.setattr(w, '_start_normal_worker', worker)
    def full_worker(*args):
        sent.append((args[0], args[5])); app.lock_mgr.release('send')
    monkeypatch.setattr(w, '_start_document_summary', full_worker)
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    set_entry(w, 'wrong')
    w.chat_box.delete('1.0', 'end'); w.chat_box.insert('1.0', 'Bu belge ne hakkında?')
    w._send()
    set_entry(w, 'correct')
    w.chat_box.delete('1.0', 'end'); w.chat_box.insert('1.0', 'Bu belge ne hakkında?')
    w._send()
    assert sent == [('wrong', 'ollama'), ('correct', 'ollama')]
    assert app._load_api_key_secure('ollama', app.load_settings()) == 'correct'


@pytest.mark.parametrize('streaming', [True, False])
def test_ollama_http_header_changes_after_401(monkeypatch, streaming):
    headers = []
    class Response:
        # aday-90m: mock'lar ana-uç native /api/chat formatına güncellendi
        # (eski-sürümde tek-uç OpenAI-format'tı); pin=header-sırası değişmedi
        def __init__(self, status): self.status_code = status; self.text = ''; self.headers = {}
        def json(self): return {'message': {'content': 'ok'}, 'done': True}
        def iter_lines(self, decode_unicode=False):
            return iter([b'{"message":{"content":"ok"},"done":false}',
                         b'{"done":true,"done_reason":"stop"}'])
        def close(self): pass
    class Session:
        def post(self, url, **kwargs):
            headers.append(kwargs['headers']['Authorization'])
            return Response(401 if len(headers) == 1 else 200)
    monkeypatch.setattr(app, '_get_ollama_session', lambda: Session())
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda *_: None)
    monkeypatch.setattr(app, '_log_ollama_api_response', lambda *a: None)
    def send(key):
        if streaming:
            received = []
            app.call_ollama_streaming(key, 'model', [], '', lambda _: None, received.append)
            return received[0]
        return app.call_ollama(key, 'model', [], '')
    with pytest.raises(app.APIError):
        send('wrong')
    assert send('correct') == 'ok'
    assert headers == ['Bearer wrong', 'Bearer correct']


@GUI
def test_close_with_entry_focused_persists_key(gui, monkeypatch):
    w, _ = gui
    w._switch('ollama')
    set_entry(w, 'closed-correct')
    monkeypatch.setattr(w, '_sync_active_history', lambda: None)
    monkeypatch.setattr(w, '_autosave', lambda: None)
    monkeypatch.setattr(app, '_close_all_sessions', lambda: None)
    w._on_close()
    w2 = app.App()
    try:
        w2._switch('ollama')
        assert w2.api_entry.get() == 'closed-correct'
    finally:
        w2.destroy()


@GUI
def test_close_failed_write_keeps_window_open(gui, monkeypatch):
    w, _ = gui
    w._switch('ollama')
    set_entry(w, 'correct')
    monkeypatch.setattr(app, 'save_settings', lambda _: False)
    alerts = []
    monkeypatch.setattr(app.messagebox, 'showerror', lambda *args: alerts.append(args))
    w._on_close()
    assert w.winfo_exists() and w.api_entry.get() == 'correct' and alerts
    assert app.lock_mgr.try_acquire('send')
    app.lock_mgr.release('send')

@GUI
@pytest.mark.parametrize('query,expected', [
    ('Bu belge ne hakkında?', 'regular'),
    ('2. sayfayı özetle', 'regular'),
    ('ilk bölümün özetini çıkar', 'regular'),
])
def test_long_summary_routes_general_only(gui, monkeypatch, tmp_path, query, expected):
    w, _ = gui
    w._switch('ollama'); set_entry(w, 'correct')
    path=str(tmp_path / 'mock-long.pdf'); (tmp_path / 'mock-long.pdf').write_bytes(b'not a pdf')
    w.pdfs[path]={'text':'--- Sayfa 1 ---\n'+'a'*8000+'\f--- Sayfa 2 ---\nİkinci sayfa', 'name':'mock-long.pdf', 'pages':2}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    monkeypatch.setattr(app, 'calc_context_budget', lambda *args:(2000,1000,[]))
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    routed=[]
    def worker(kind):
        def start(*args):
            routed.append(kind); app.lock_mgr.release('send')
        return start
    monkeypatch.setattr(w, '_start_document_summary', worker('full'))
    monkeypatch.setattr(w, '_start_streaming_worker', worker('regular'))
    monkeypatch.setattr(w, '_start_normal_worker', worker('regular'))
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0',query)
    w._send()
    assert routed==[expected]


def start_legacy_summary_for_regression(w, path):
    """Exercise the retained summary implementation explicitly, not normal routing."""
    assert app.lock_mgr.try_acquire('send')
    info=w.pdfs[path]
    w._record_user_message_for_send('Bu belge ne hakkında?', w.model_var.get(), path)
    w._start_document_summary('correct', 'Bu belge ne hakkında?', info['text'],
                              info['pages'], w.model_var.get(), 'ollama', path, None)


@GUI
def test_full_summary_gui_records_coverage_and_no_double_answer(gui, monkeypatch):
    import time
    w, _ = gui
    w._switch('ollama'); set_entry(w, 'correct')
    path='/tmp/mock-long.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\n'+('Birinci sayfada önemli bir bilgi bulunmaktadır. '*100)+'\n--- Sayfa 2 ---\n'+('İkinci sayfada farklı bir açıklama bulunmaktadır. '*100),
                  'name':'mock-long.pdf','pages':2}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    monkeypatch.setattr(app, 'calc_context_budget', lambda *args:(2500,1000,[]))
    monkeypatch.setattr(app, '_call_economic_summary_once', lambda *args,**kwargs:('Kısa özet.', 'stop'))
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','Bu belge ne hakkında?')
    start_legacy_summary_for_regression(w, path)
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers: break
    assert len(answers)==1
    assert 'Kapsam:' in answers[0]['content'] and '1-2' in answers[0]['content']
    assert 'Sağlayıcı istek denemeleri:' in answers[0]['content']

@GUI
def test_invalid_page_markers_do_not_send_or_claim_coverage(gui, monkeypatch):
    import time
    w, _ = gui
    w._switch('ollama'); set_entry(w, 'correct')
    path='/tmp/bad-markers.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\n'+'A'*5000+'\n--- Sayfa 3 ---\nB',
                  'name':'bad-markers.pdf','pages':2}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    monkeypatch.setattr(app, 'calc_context_budget', lambda *args:(2500,1000,[]))
    calls=[]
    monkeypatch.setattr(app, '_call_economic_summary_once', lambda *args,**kwargs:calls.append(1))
    monkeypatch.setattr(w, '_autosave_async', lambda:None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','Bu belge ne hakkında?')
    start_legacy_summary_for_regression(w, path)
    end=time.monotonic()+30
    while time.monotonic()<end:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers: break
    assert len(answers)==1 and not calls
    assert 'doğrulanamadı' in answers[0]['content']

@GUI
def test_local_summary_gui_does_not_need_api_key_or_network(gui, monkeypatch):
    import time
    w, _=gui
    w._switch('ollama'); set_entry(w, '')
    path='/tmp/offline-summary.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\nBu sayfada belgenin konusu ayrıntılı bir biçimde açıklanmıştır.',
                  'name':'offline-summary.pdf','pages':1}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('unexpected network'))
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','yerel özet')
    w._send(); deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers: break
    assert len(answers)==1 and '0 API çağrısı' in answers[0]['content']

@GUI
def test_summary_length_cut_is_reported_as_incomplete(gui, monkeypatch):
    import time
    w,_=gui
    w._switch('ollama'); set_entry(w,'correct')
    path='/tmp/trunc.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\n'+('Cümlelerin tamamı işlem sırasında korunmalıdır. '*200),
                  'name':'trunc.pdf','pages':1}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:('yarım sonuç','length'))
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','Bu belge ne hakkında?')
    start_legacy_summary_for_regression(w, path); end=time.monotonic()+30
    answers=[]
    while time.monotonic()<end:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers: break
    assert len(answers)==1 and 'tamamlanmadı' in answers[0]['content']
    assert 'Eksik veya işlenmeyen sayfalar' in answers[0]['content']
    assert 'yarım sonuç' not in answers[0]['content']

@GUI
def test_summary_retries_length_once_then_returns_summary(gui, monkeypatch):
    import time
    w,_=gui
    w._switch('ollama'); set_entry(w,'correct')
    path='/tmp/retry-summary.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\nBelge halkın dayanışmasını ve ortak sorunlara çözümlerini anlatır.',
                  'name':'retry-summary.pdf','pages':1}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    limits=[]
    def request(*args,**kwargs):
        limits.append(kwargs['max_tokens'])
        return ('KESILMIS_DUMMY_123','length') if len(limits)==1 else ('Belge dayanışmayı anlatıyor.','stop')
    monkeypatch.setattr(app,'_call_economic_summary_once',request)
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','Bu belge ne hakkında?')
    start_legacy_summary_for_regression(w, path); end=time.monotonic()+30; answers=[]
    while time.monotonic()<end:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers: break
    assert limits==[1200,2000] and len(answers)==1
    result=answers[0]['content']
    assert result.startswith('Belge dayanışmayı anlatıyor.')
    assert '1 fiziksel sayfadan' in result and 'KESILMIS_DUMMY_123' not in result
    assert 'Sağlayıcı istek denemeleri:** 2' in result

@GUI
def test_summary_retry_uses_same_text_and_tracks_both_provider_usages(gui, monkeypatch):
    import time
    w,_=gui; w._switch('ollama'); set_entry(w,'correct')
    path='/tmp/summary-retry-http.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\nBu kitap dayanışma ve toplumsal değişim kavramlarını inceler.',
                  'name':'summary-retry-http.pdf','pages':1}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input(); w._ph_active=False
    posts=[]; limits=[]
    class Response:
        status_code=200
        def __init__(self,number):self.number=number
        def json(self):
            if self.number==1:
                return {'message':{'content':'ilk yarım'},'done_reason':'length','prompt_eval_count':90,'eval_count':1200}
            return {'message':{'content':'Bu kitap dayanışmayı inceler.'},'done_reason':'stop','prompt_eval_count':90,'eval_count':80}
        def close(self):pass
    def post(url, **kwargs):
        posts.append(kwargs['json']); return Response(len(posts))
    monkeypatch.setattr(app.requests,'post',post)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda provider:limits.append(provider))
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    w.chat_box.delete('1.0','end'); w.chat_box.insert('1.0','Bu belge ne hakkında?')
    start_legacy_summary_for_regression(w, path); end=time.monotonic()+30; answers=[]
    while time.monotonic()<end:
        w.update(); time.sleep(.01)
        answers=[h for h in w.pdf_histories[path] if h['role']=='assistant']
        if answers:break
    assert len(answers)==1 and len(posts)==2 and limits==['ollama','ollama']
    assert posts[0]['messages']==posts[1]['messages']
    assert [p['options']['num_predict'] for p in posts]==[1200,2000]
    assert answers[0]['content'].startswith('Bu kitap dayanışmayı inceler.')
    assert 'toplam giriş 180, çıkış 1280 token' in answers[0]['content']

@GUI
def test_question_rejects_bad_page_boundaries_before_any_api_call(gui,monkeypatch):
    w,_=gui; w._switch('ollama');set_entry(w,'correct')
    path='/tmp/wrong-pages.pdf'
    w.pdfs[path]={'text':'--- Sayfa 1 ---\nBir\n--- Sayfa 3 ---\nİki', 'name':'wrong.pdf','pages':2}
    w.pdf_histories[path]=[]; w.active_pdf_path=path
    w._enable_input();w._ph_active=False
    warnings=[];monkeypatch.setattr(app.messagebox,'showwarning',lambda *a:warnings.append(a))
    monkeypatch.setattr(w,'_start_streaming_worker',lambda *a:pytest.fail('API should not start'))
    monkeypatch.setattr(w,'_start_normal_worker',lambda *a:pytest.fail('API should not start'))
    w.chat_box.delete('1.0','end');w.chat_box.insert('1.0','Metinde ne var?')
    w._send()
    assert warnings and 'doğrulanamadı' in warnings[0][1]
    assert app.lock_mgr.try_acquire('send'); app.lock_mgr.release('send')
