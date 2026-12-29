import os
import threading
import time
import pytest
import requests
import pdf_chat_app_v44 as app


@pytest.mark.parametrize('status,kind,text', [
    (200, 'ok', 'anahtarı geçerli'), (401, 'err', 'geçersiz'),
    (403, 'warn', 'erişimi reddedildi'), (429, 'warn', 'sınırı'),
    (500, 'warn', 'HTTP 500'), (302, 'warn', 'HTTP 302'),
])
def test_cloud_verification_statuses_and_privacy(monkeypatch, status, kind, text):
    requests_seen = []
    class Response:
        status_code = status
        closed = False
        def json(self): return {'range':'24h', 'totals':{}, 'buckets':[]}
        def close(self): self.closed = True
    response = Response()
    def get(url, **kw):
        requests_seen.append((url, kw)); return response
    monkeypatch.setattr(app.requests, 'get', get)
    k, msg = app._check_ollama_cloud_key('dummy-secret')
    assert k == kind and text in msg and response.closed
    url, kw = requests_seen[0]
    assert url == 'https://ollama.com/api/usage?range=24h'
    assert kw['headers']['Authorization'] == 'Bearer dummy-secret'
    assert kw['timeout'] == (5, 10) and kw['allow_redirects'] is False
    assert 'json' not in kw and 'data' not in kw and 'params' not in kw
    assert 'dummy-secret' not in msg


def test_invalid_json_and_network_not_misreported_as_bad_key(monkeypatch):
    class Response:
        status_code = 200
        def json(self): raise ValueError('bad json')
        def close(self): pass
    monkeypatch.setattr(app.requests, 'get', lambda *a, **kw: Response())
    assert app._check_ollama_cloud_key('test')[0] == 'warn'
    monkeypatch.setattr(app.requests, 'get', lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout()))
    result = app._check_ollama_cloud_key('test')
    assert result[0] == 'warn' and 'ağ' in result[1]


def test_unexpected_success_object_cannot_be_reported_as_valid(monkeypatch):
    class Response:
        status_code = 200
        def json(self): return {'models': []}
        def close(self): pass
    monkeypatch.setattr(app.requests, 'get', lambda *a, **kw: Response())
    assert app._check_ollama_cloud_key('wrong')[0] == 'warn'


GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
@pytest.fixture
def window(monkeypatch, tmp_path):
    monkeypatch.setattr(type(app.CONFIG), 'SETTINGS_FILE', property(lambda self: str(tmp_path/'settings.toml')))
    monkeypatch.setattr(app, '_load_api_key_secure', lambda *a: '')
    monkeypatch.setattr(app, '_save_api_key_secure', lambda *a: False)
    for name in ('_startup_load', '_async_preload_system_data', '_preload_lemmatizer'):
        monkeypatch.setattr(app.App, name, lambda self: None)
    w = app.App(); w._switch('ollama')
    yield w
    w.destroy()


def setkey(w, key):
    w.api_entry.delete(0, 'end'); w.api_entry.insert(0, key)


def wait(w, pred, timeout=10):
    end = time.monotonic()+timeout
    while not pred() and time.monotonic()<end:
        w.update(); time.sleep(.01)
    assert pred()


@GUI
def test_change_bad_to_good_updates_dedicated_status(window, monkeypatch):
    w = window
    def check(key):
        return ('err', '✗ Ollama anahtarı geçersiz (401)') if key == 'bad' else ('ok', '✓ Ollama anahtarı doğrulandı')
    monkeypatch.setattr(app, '_check_ollama_cloud_key', check)
    setkey(w, 'bad'); w._save_api_key()
    wait(w, lambda: 'geçersiz' in w.key_status_lbl.cget('text'))
    setkey(w, 'good')
    wait(w, lambda: 'değişti' in w.key_status_lbl.cget('text'))
    w._save_api_key()
    wait(w, lambda: 'doğrulandı' in w.key_status_lbl.cget('text'))
    w._set_status('ok', 'Bir belge yüklendi')
    assert 'doğrulandı' in w.key_status_lbl.cget('text')


@GUI
def test_delayed_result_for_old_key_never_overwrites_new_key(window, monkeypatch):
    w = window; gate = threading.Event()
    def check(key):
        if key == 'bad':
            gate.wait(2); return 'err', '✗ eski anahtar geçersiz'
        return 'ok', '✓ Ollama anahtarı doğrulandı'
    monkeypatch.setattr(app, '_check_ollama_cloud_key', check)
    setkey(w, 'bad'); w._save_api_key()
    setkey(w, 'good'); w._save_api_key()
    wait(w, lambda: 'doğrulandı' in w.key_status_lbl.cget('text'))
    gate.set()
    end=time.monotonic()+.25
    while time.monotonic()<end: w.update(); time.sleep(.01)
    assert 'doğrulandı' in w.key_status_lbl.cget('text')


@GUI
def test_click_check_during_focusout_check_does_not_double_request(window, monkeypatch):
    w=window; gate=threading.Event(); calls=[]
    def check(key):
        calls.append(key); gate.wait(2); return 'ok', '✓ Ollama anahtarı doğrulandı'
    monkeypatch.setattr(app, '_check_ollama_cloud_key', check)
    setkey(w,'good'); w._save_api_key(); w._check_selected_key()
    wait(w, lambda: len(calls) == 1)
    gate.set(); wait(w, lambda: 'doğrulandı' in w.key_status_lbl.cget('text'))
    assert calls == ['good']


@GUI
def test_switch_provider_drops_pending_ollama_result(window, monkeypatch):
    w=window; gate=threading.Event()
    def check(key): gate.wait(2); return 'ok','✓ Ollama anahtarı doğrulandı'
    monkeypatch.setattr(app, '_check_ollama_cloud_key', check)
    setkey(w, 'good'); w._save_api_key(); w._switch('groq'); gate.set()
    end=time.monotonic()+.2
    while time.monotonic()<end: w.update(); time.sleep(.01)
    assert 'Groq anahtarı girin' in w.key_status_lbl.cget('text')
    assert w.key_check_btn.cget('state') == 'normal'
