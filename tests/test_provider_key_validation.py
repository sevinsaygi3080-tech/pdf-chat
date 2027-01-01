"""Provider authentication is checked without model calls or document data."""
import os
import threading
import time
import tomllib
import pytest
import requests
import pdf_chat_app_v44 as app

ORIGINAL_STARTUP_LOAD = app.App._startup_load


@pytest.mark.parametrize('provider,url,payload',[
    ('groq','https://api.groq.com/openai/v1/models',{'object':'list','data':[{'id':'example'}]}),
    ('cohere','https://api.cohere.com/v1/models',{'models':[{'name':'example'}]}),
])
@pytest.mark.parametrize('status,expected',[(200,'ok'),(401,'err'),(403,'warn'),(429,'warn'),(500,'warn'),(302,'warn')])
def test_http_status_privacy_and_redirects(monkeypatch,provider,url,payload,status,expected):
    calls=[]
    class Response:
        status_code=status
        closed=False
        def json(self):return payload
        def close(self):self.closed=True
    response=Response()
    monkeypatch.setattr(app.requests,'get',lambda u,**kw:(calls.append((u,kw)) or response))
    kind,msg=app._check_models_cloud_key(provider,'dummy-key-never-log')
    assert kind==expected and response.closed
    assert 'dummy-key-never-log' not in msg
    assert len(calls)==1 and calls[0][0]==url
    kwargs=calls[0][1]
    assert kwargs['headers']['Authorization']=='Bearer dummy-key-never-log'
    assert kwargs['timeout']==(5,10) and kwargs['allow_redirects'] is False
    assert not any(k in kwargs for k in ('json','data','params'))


@pytest.mark.parametrize('provider,payload',[
    ('groq',{'data': []}), ('groq',{'object':'list','data': 'invalid'}),
    ('cohere',{'data':[]}), ('cohere',{'models':None}),
    ('cohere',{'models':[],'error':'failure'}),
])
def test_bad_success_payload_never_shows_valid(monkeypatch,provider,payload):
    class Response:
        status_code=200
        def json(self):return payload
        def close(self):pass
    monkeypatch.setattr(app.requests,'get',lambda *a,**k:Response())
    assert app._check_models_cloud_key(provider,'test')[0]=='warn'


@pytest.mark.parametrize('provider',['groq','cohere'])
def test_network_failure_and_invalid_json_are_uncertain(monkeypatch,provider):
    class Response:
        status_code=200
        def json(self):raise ValueError('invalid')
        def close(self):pass
    monkeypatch.setattr(app.requests,'get',lambda *a,**k:Response())
    assert app._check_models_cloud_key(provider,'test')[0]=='warn'
    def fail(*a,**k):raise requests.Timeout('secret should not leak')
    monkeypatch.setattr(app.requests,'get',fail)
    kind,msg=app._check_models_cloud_key(provider,'test')
    assert kind=='warn' and 'ağ' in msg and 'secret' not in msg


GUI=pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
@pytest.fixture
def gui(monkeypatch,tmp_path):
    monkeypatch.setattr(type(app.CONFIG),'SETTINGS_FILE',property(lambda self:str(tmp_path/'settings.toml')))
    monkeypatch.setattr(app,'_load_api_key_secure',lambda *a:'')
    monkeypatch.setattr(app,'_save_api_key_secure',lambda *a:False)
    for name in ('_startup_load','_async_preload_system_data','_preload_lemmatizer'):
        monkeypatch.setattr(app.App,name,lambda self:None)
    w=app.App(); yield w; w.destroy()


def wait(w,predicate,timeout=5):
    end=time.monotonic()+timeout
    while time.monotonic()<end and not predicate():w.update(); time.sleep(.01)
    assert predicate()


def setkey(w,key):
    w.api_entry.delete(0,'end'); w.api_entry.insert(0,key)


@GUI
@pytest.mark.parametrize('provider',['groq','cohere'])
def test_automatic_focusout_and_manual_control(gui,monkeypatch,provider):
    w=gui; calls=[]; gate=threading.Event()
    def check(key):
        calls.append(key); gate.wait(2); return 'ok','✓ test anahtarı doğrulandı'
    monkeypatch.setattr(app,f'_check_{provider}_cloud_key',check)
    w._switch(provider)
    assert w.key_check_btn.cget('state')=='normal'
    setkey(w,'new'); w._save_api_key(); w._check_selected_key()
    wait(w,lambda:len(calls)==1)
    gate.set(); wait(w,lambda:'doğrulandı' in w.key_status_lbl.cget('text'))
    assert calls==['new']


@GUI
@pytest.mark.parametrize('provider',['groq','cohere'])
def test_stale_result_never_overwrites_new_key_or_provider(gui,monkeypatch,provider):
    w=gui; gate=threading.Event()
    def check(key):
        if key=='old':gate.wait(2); return 'err','✗ eski anahtar'
        return 'ok','✓ yeni anahtar doğrulandı'
    monkeypatch.setattr(app,f'_check_{provider}_cloud_key',check)
    w._switch(provider); setkey(w,'old'); w._save_api_key()
    setkey(w,'new'); w._save_api_key()
    wait(w,lambda:'yeni anahtar doğrulandı' in w.key_status_lbl.cget('text'))
    gate.set(); end=time.monotonic()+.2
    while time.monotonic()<end:w.update(); time.sleep(.01)
    assert 'yeni anahtar doğrulandı' in w.key_status_lbl.cget('text')
    w._switch('ollama')
    assert 'Ollama' in w.key_status_lbl.cget('text')

@GUI
@pytest.mark.parametrize('provider',['groq','cohere'])
def test_saved_key_checked_on_selection_and_default_startup(gui,monkeypatch,provider):
    w=gui; calls=[]
    monkeypatch.setattr(app,'_load_api_key_secure',lambda p,settings:'saved' if p==provider else '')
    monkeypatch.setattr(app,f'_check_{provider}_cloud_key',lambda key:(calls.append(key) or ('ok','✓ kayıtlı anahtar doğrulandı')))
    if provider=='groq':
        # Default provider is already Groq at startup; it must not skip validation.
        w._settings['provider']='groq'; w._settings['pdf_list']=[]
        monkeypatch.setattr(w,'_check_last_session',lambda:None)
        ORIGINAL_STARTUP_LOAD(w)
    else:
        w._switch(provider)
    wait(w,lambda:'kayıtlı anahtar doğrulandı' in w.key_status_lbl.cget('text'))
    assert calls==['saved']


@GUI
def test_pending_result_discarded_after_provider_switch(gui,monkeypatch):
    w=gui; gate=threading.Event(); entered=threading.Event()
    def slow(key):
        entered.set(); gate.wait(3); return 'err','✗ eski Groq sonucu'
    monkeypatch.setattr(app,'_check_groq_cloud_key',slow)
    w._switch('groq'); setkey(w,'old'); w._save_api_key()
    wait(w,entered.is_set)
    w._switch('cohere'); gate.set()
    end=time.monotonic()+.3
    while time.monotonic()<end:w.update();time.sleep(.01)
    assert 'Cohere anahtarı girin' in w.key_status_lbl.cget('text')


@GUI
def test_provider_privacy_status_shows_local_and_cloud(gui,monkeypatch):
    cfg=app.sys_cfg
    monkeypatch.setattr(cfg,'_data',dict(cfg._data))
    monkeypatch.setattr(cfg,'_dirty',False)
    monkeypatch.delenv('PDFCHAT_YEREL_SENARYO',raising=False)
    monkeypatch.delenv('PDFCHAT_GIZLILIK_YALNIZ_YEREL',raising=False)
    w=gui
    # yerel kapali + bulut saglayici: rozet ☁ {label}
    cfg.set('gizlilik.yalniz_yerel',False)
    w.yalniz_yerel_var.set(False)
    w._switch('groq')
    assert w.tb_yalniz_rozet.cget('text')=='☁ Groq'
    assert w.btn_yalniz_yerel.cget('state')=='normal'

    # yerel acik: rozet her saglayicida ● yalnız-yerel
    cfg.set('gizlilik.yalniz_yerel',True)
    w.yalniz_yerel_var.set(True)
    w._switch('groq')
    assert w.tb_yalniz_rozet.cget('text')=='● yalnız-yerel'
    w._switch('ollama')
    assert w.tb_yalniz_rozet.cget('text')=='● yalnız-yerel'

    # yerel kapali + yerel ollama: rozet yine ☁ Ollama Cloud (rozet yalniz ayari gosterir)
    cfg.set('gizlilik.yalniz_yerel',False)
    w.yalniz_yerel_var.set(False)
    monkeypatch.setattr(app, '_ollama_base_url', lambda: 'http://localhost:11434')
    w._switch('ollama')
    assert w.tb_yalniz_rozet.cget('text')=='☁ Ollama Cloud'


@GUI
def test_local_only_toggle_persists_config_and_reports_success(gui,monkeypatch,tmp_path):
    cfg=app.sys_cfg
    monkeypatch.setattr(cfg,'_data',dict(cfg._data))
    monkeypatch.setattr(cfg,'_file_path',str(tmp_path/'config.toml'))
    monkeypatch.setattr(cfg,'_dirty',False)
    monkeypatch.delenv('PDFCHAT_YEREL_SENARYO',raising=False)
    monkeypatch.delenv('PDFCHAT_GIZLILIK_YALNIZ_YEREL',raising=False)
    cfg.set('gizlilik.yalniz_yerel',True)
    cfg.save()
    gui.yalniz_yerel_var.set(False)

    gui._on_yalniz_yerel_toggle()

    with open(cfg._file_path,'rb') as stream:
        saved=tomllib.load(stream)
    assert saved['gizlilik']['yalniz_yerel'] is False
    assert gui.yalniz_yerel_var.get() is False
    assert gui.status_lbl.cget('text')=='☁ Yalnız-yerel kapalı — belge-içerik sağlayıcıya gidebilir'


@GUI
def test_local_only_toggle_save_failure_restores_value(gui,monkeypatch):
    cfg=app.sys_cfg
    monkeypatch.setattr(cfg,'_data',dict(cfg._data))
    monkeypatch.setattr(cfg,'_dirty',False)
    monkeypatch.delenv('PDFCHAT_YEREL_SENARYO',raising=False)
    monkeypatch.delenv('PDFCHAT_GIZLILIK_YALNIZ_YEREL',raising=False)
    cfg.set('gizlilik.yalniz_yerel',True)
    gui.yalniz_yerel_var.set(False)
    monkeypatch.setattr(cfg,'save',lambda:False)
    errors=[]
    monkeypatch.setattr(app.messagebox,'showerror',lambda *args,**kwargs:errors.append(args))

    gui._on_yalniz_yerel_toggle()

    assert cfg._data['gizlilik.yalniz_yerel'] is True
    assert gui.yalniz_yerel_var.get() is True
    assert 'kaydedilemedi' in gui.status_lbl.cget('text')
    assert len(errors)==1


@GUI
@pytest.mark.parametrize(('legacy_value','effective'), [('1',True),('0',False)])
def test_legacy_environment_override_is_visible_and_locks_toggle(
    gui,monkeypatch,legacy_value,effective
):
    cfg=app.sys_cfg
    monkeypatch.setattr(cfg,'_data',dict(cfg._data))
    cfg._data['gizlilik.yalniz_yerel']=not effective
    gui.yalniz_yerel_var.set(not effective)
    monkeypatch.delenv('PDFCHAT_GIZLILIK_YALNIZ_YEREL',raising=False)
    monkeypatch.setenv('PDFCHAT_YEREL_SENARYO',legacy_value)

    gui._update_provider_privacy_status()
    text=gui.status_lbl.cget('text')

    assert app._yalniz_yerel_etkin() is effective
    assert gui.btn_yalniz_yerel.cget('state')=='disabled'
    assert gui.yalniz_yerel_var.get() is effective
    assert 'PDFCHAT_YEREL_SENARYO' in text
    assert 'config.toml' in text
    assert 'geçersiz' in text


@GUI
@pytest.mark.parametrize(('label','expected'), [
    ('Bu sohbet için izin ver', 'allow_chat'),
    ('Bu belgeyi hatırla', 'remember_document'),
    ('İptal', 'cancel'),
])
def test_document_consent_dialog_exposes_all_choices(gui,label,expected):
    w=gui

    def click_choice():
        window=w._privacy_consent_dialog
        pending=list(window.winfo_children())
        while pending:
            item=pending.pop()
            if isinstance(item,app.ctk.CTkButton) and item.cget('text')==label:
                item.invoke()
                return
            pending.extend(item.winfo_children())
        raise AssertionError(f'Consent choice not found: {label}')

    w.after(100,click_choice)
    result=w._kvkk_dis_aktarim_onayi(
        'groq',(('sha256-document','report.pdf'),),'chat-a'
    )
    assert result==expected


@GUI
def test_groq_model_menu_keeps_old_choice_and_labels_model_status(gui):
    """aday-79-sonrası sözleşme (eski-ad: ..._labels_account_restrictions):
    kayıtlı eski model menüde korunur; info etiketi model-DURUMUNU doğru
    anlatır — kaldırılan llama-çifti artık 'Enterprise' değil, web-kanıtlı
    '16.08.2026'da kaldırıldı + öneri' uyarısı alır (aday-79 m6)."""
    w=gui
    old='qwen/qwen3-32b'
    w._settings['groq_model']=old
    w._switch('ollama'); w._switch('groq')
    assert w.model_var.get()==old and old in w.model_menu.cget('values')
    assert 'kapatıldı' in w.model_info_lbl.cget('text')
    w.model_var.set('qwen/qwen3.8-27b')
    assert 'Önizleme' in w.model_info_lbl.cget('text')
    w.model_var.set('llama-3.3-70b-versatile')
    etiket = w.model_info_lbl.cget('text')
    assert 'kaldırıldı' in etiket and '16.08.2026' in etiket
    assert 'openai/gpt-oss-20b' in etiket  # öneri-listesi aday-79-m6
    w._restore_model_choice('groq','groq/compound')
    assert w.model_var.get()=='groq/compound' and 'kapatıldı' in w.model_info_lbl.cget('text')
    assert 'groq/compound' in w.model_menu.cget('values')
