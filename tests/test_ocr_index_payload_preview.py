"""Offline full JSON preview is equivalent to a fingerprint-bound HTTP body."""
import json,socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_page_windows as win
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index_pages_question import make,ask,structured
from test_ocr_index_pages_preview import raw_preview
from test_ocr_index_verified_plan import fingerprint
from test_ocr_page_windows import Lemma
from test_local_actions import GUI,setup_app,wait_for


@pytest.fixture(autouse=True)
def _ocr_dis_aktarim_izinli(monkeypatch):
    # Bu dosya ağ katmanını taklit eder; belge gönderimi onaylı sayılır
    # (gerçek ağa çıkılmaz).
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")


def payload(out):return json.loads(raw_preview(out))
def idle_history(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_malformed_never_falls_through_and_help_is_local():
    assert parse_local_action('OCR dizininden istemi önizle: 22 | ne')==LocalAction('ocr_index_pages_payload_preview','22-22|ne')
    assert parse_local_action('OCR dizininden istemi önizle: 22–24 | soru | ek')==LocalAction('ocr_index_pages_payload_preview','22-24|soru | ek')
    for q in ('OCR dizininden istemi önizle','OCR dizininden istemi önizle:', 'OCR dizininden istemi önizle: x | soru',
              'OCR dizininden istemi önizle: 1 |', 'OCR dizininden istemi önizle 1 | soru',
              'OCR dizininden istemi önizle: 1 | '+('a'*501),'OCR dizininden istemi önizle: 1 | a\nb'):
        assert parse_local_action(q).kind=='ocr_index_pages_payload_preview_help'
    out=execute_local_action(LocalAction('ocr_index_pages_payload_preview_help'),'x',1,app._physical_pdf_pages)
    assert 'çevrimiçi istek yapılmaz' in out.text and 'özel talimat' in out.text and 'sohbet geçmişinde' in out.text
    assert parse_local_action('OCR dizininden önizle: 1 | ne').kind=='ocr_index_pages_preview'
    assert parse_local_action('OCR dizininden sor: 1 | ne').kind=='ocr_index_pages_question'


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
@pytest.mark.parametrize('long',[False,True])
def test_full_preview_equals_actual_entire_verified_json(tmp_path,monkeypatch,provider,long):
    texts=['OCR kadın istihdam', 'OCR bilgi'] if not long else ['orman '*800+'kadın istihdam', 'deniz '*800+'kadın istihdam']
    path,pages=make(tmp_path,monkeypatch,texts);calls=[]
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'));monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    class Resp:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2'},'finish_reason':'stop'}]}
            if provider=='ollama':return {'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2'},'done_reason':'stop'}
            return {'message':{'content':[{'type':'text','text':'yanıt\nKAYNAKLAR: Sayfa 1, 2'}]},'finish_reason':'COMPLETE'}
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda url,**kw:(calls.append((url,kw)) or Resp()))
    kw=dict(provider=provider,lemmatizer=Lemma(),custom_prompt='Özel talimat')
    prev,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',preview=True,full_request_preview=True,**kw)
    candidate=payload(prev);h=fingerprint(prev)
    assert not online and src==[1,2] and not calls and '0 API' in prev
    assert 'Özel talimat' in candidate['messages'][0]['content'] and candidate['messages'][1]['content']=='kadınların istihdamı'
    assert 'fake' not in prev and 'API anahtarı ve HTTP başlıkları gösterilmez' in prev
    ordinary,_,_,_=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',preview=True,**kw)
    assert fingerprint(ordinary)==h and not calls
    out,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',expected_fingerprint=h,**kw)
    assert online and src==[1,2] and len(calls)==1 and h in out
    assert candidate==calls[0][1]['json'] and not calls[0][1]['allow_redirects']
    assert 'Authorization' not in candidate and h not in repr(candidate)


def test_full_json_displays_invisible_controls_and_fences_reversibly(tmp_path,monkeypatch):
    text='İçerik\t\r\x01\u200e\u2028\U000e0001\n```\nson'
    path,pages=make(tmp_path,monkeypatch,[text]);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'soru | devam',preview=True,full_request_preview=True,custom_prompt='Özel talimat')
    shown=raw_preview(out);v=json.loads(shown)
    assert not online and src==[1] and out.count('\n```\n')==2
    for piece in ('\\t','\\r','\\u0001','\\u200e','\\u2028','\\udb40\\udc01','```'):assert piece in shown
    assert text in v['messages'][0]['content'] and v['messages'][1]['content']=='soru | devam'
    assert '│ ' not in v['messages'][0]['content'] and 'Özel talimat' in v['messages'][0]['content']


def test_payload_display_json_cannot_break_out_from_markdown():
    obj={'model':'```\nörnek\u2066','content':'\x00\u2029\U000e0001', 'n':4,'f':False}
    display=app._ocr_payload_display(obj)
    assert all(line.startswith('│ ') for line in display.splitlines())
    assert json.loads('\n'.join(line[2:] for line in display.split('\n')))==obj
    assert '\u2066' not in display and '\u2029' not in display and '\U000e0001' not in display


def test_fingerprint_detects_any_planned_json_option_change(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);calls=[]
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',preview=True,full_request_preview=True);h=fingerprint(prev)
    orig=app._ocr_pages_expected_payload
    def changed(*a,**k):
        value=orig(*a,**k);value['stream']=True;return value
    monkeypatch.setattr(app,'_ocr_pages_expected_payload',changed)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('yanıt','stop')))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h)
    assert not online and not src and not calls and 'parmak izi uyuşmuyor' in out


def test_changed_payload_adapter_is_blocked_even_when_fingerprint_matches(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);orig=app._ocr_pages_expected_payload
    # Simulate a changed plan builder while the independent adapter still uses
    # its actual options. Preview + hash match, but actual HTTP payload differs.
    def changed(*a,**k):
        value=orig(*a,**k);value['stream']=True;return value
    monkeypatch.setattr(app,'_ocr_pages_expected_payload',changed)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',preview=True,full_request_preview=True);h=fingerprint(prev)
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h)
    assert not online and not src and 'istek doğrulanmış planla uyuşmuyor' in out and 'çevrimiçi istek yapılmadı' in out


def test_no_content_on_invalid_cancel_or_missing_pages(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['SECRET','OCR2']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    for first,last,q,kw in [(1,4,'ne',{}),(1,2,'tüm belge nedir?',{}),(1,1,'ne',{'provider':'invalid'}),
                           (1,1,'ne',{'cancelled':lambda:True})]:
        out,src,_,online=ask(path,pages,tmp_path,first,last,q,preview=True,full_request_preview=True,**kw)
        assert not online and not src and 'çevrimiçi istek yapılmadı' in out.lower() and 'SECRET' not in out
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page=2')
    out,src,_,online=ask(path,pages,tmp_path,1,2,'ne',preview=True,full_request_preview=True)
    assert not online and not src and 'henüz işlenmemiş' in out and 'SECRET' not in out
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',full_request_preview=True)
    assert not online and not src and 'yalnız önizlemede' in out


def test_groq_offline_previews_and_no_tokenizer_initialization(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*900+' kadın'])
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadın',provider='groq',preview=True,full_request_preview=True,lemmatizer=Lemma())
    assert not online and src==[1] and not app._HF_TOKENIZER_CHECKED and 'çevrimdışı yaklaşık bütçe' in out
    assert payload(out)['messages'][1]['content']=='kadın'


@GUI
def test_gui_full_preview_no_key_or_network_then_verified(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*800+' kadın']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar kaydedilmemeli'))
        calls=[];monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append((a,k)) or ('yanıt\nKAYNAKLAR: Sayfa 1','stop')))
        w._settings.setdefault('pdf_system_prompts',{})[path]='Özel talimat'
        w.chat_box.insert('1.0','OCR dizininden istemi önizle: 1 | kadın');w._send();wait_for(w,lambda:idle_history(w,2),timeout=20)
        prev=w.history[-1]['content'];h=fingerprint(prev);candidate=payload(prev)
        assert not calls and w.history[-1]['model']=='yerel' and not w.history[-1]['show_tables'] and 'Özel talimat' in candidate['messages'][0]['content']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);w.api_entry.insert(0,'mock')
        w.chat_box.insert('1.0',f'OCR dizininden doğrula: 1 | {h} | kadın');w._send();wait_for(w,lambda:idle_history(w,4),timeout=20)
        assert len(calls)==1 and calls[0][1]['strict_payload']==candidate and h in w.history[-1]['content']
    finally:w.destroy()


@GUI
def test_gui_cross_pdf_malformed_and_cancel_are_local(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1000+' kadın']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        orig=win.choose_anchors
        def slow(*a,**k):time.sleep(.35);return orig(*a,**k)
        monkeypatch.setattr(win,'choose_anchors',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizininden istemi önizle: 1 | kadın');w._send()
        wait_for(w,lambda:idle_history(w,2),timeout=20)
        assert 'iptal' in w.history[-1]['content'].lower() and 'tam JSON' not in w.history[-1]['content']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizininden istemi önizle: 1 | kadın');w._send();wait_for(w,lambda:idle_history(w,4))
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        w._cross_pdf_mode=False;w.chat_box.insert('1.0','OCR dizininden istemi önizle: x');w._send();wait_for(w,lambda:idle_history(w,6))
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


@GUI
def test_gui_really_renders_complete_json_with_untrusted_markdown(tmp_path,monkeypatch):
    import customtkinter as ctk
    from test_render_geometry import assert_content_fits_without_large_blank
    path,pages=make(tmp_path,monkeypatch,['YAZI\n```\n| a | b |\n| --- | --- |\n| 1 | 2 |\nSON_NOKTA\u200e']);w=setup_app(monkeypatch)
    try:
        w.geometry('900x700');w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizininden istemi önizle: 1 | ne');w._send();wait_for(w,lambda:idle_history(w,2),timeout=20)
        prev=w.history[-1]['content'];expected=raw_preview(prev);w.update()
        def descendants(widget):
            for child in widget.winfo_children():
                yield child;yield from descendants(child)
        boxes=[x for x in descendants(w.msg_area._msg_widgets[-1]) if isinstance(x,ctk.CTkTextbox)]
        assert len(boxes)==1
        rendered=boxes[0]._textbox.get('1.0','end-1c')
        visible='\n'.join('│ '+line for line in expected.split('\n'))
        assert visible in rendered and 'SON_NOKTA\\u200e' in rendered and '```' in rendered
        assert json.loads(expected) == payload(prev)
        assert_content_fits_without_large_blank(boxes[0])
    finally:w.destroy()


def test_previous_version_fingerprint_is_rejected(tmp_path,monkeypatch):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['OCR metni'])
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',preview=True,full_request_preview=True)
    candidate=payload(prev);p,e=ix.read_cached_pages(path,pages,str(tmp_path),1,1);assert not e
    old={'version':'pdfchat-ocr-pages-plan-v1','provider':'ollama','model':'model','question':'ne',
         'system':candidate['messages'][0]['content'],'pdf_sha256':p.pdf_hash,'context_limit':8192,'completion':1024,
         'pages':[{'page':1,'start':0,'end':len(p.pages[0].text),'stored_chars':len(p.pages[0].text),'index_truncated':False}]}
    h=hashlib.sha256(json.dumps(old,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    assert h!=fingerprint(prev)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h)
    assert not online and not src and 'parmak izi uyuşmuyor' in out


@GUI
def test_gui_long_single_json_line_fits_and_has_no_missing_tail(tmp_path,monkeypatch):
    import customtkinter as ctk
    from test_render_geometry import assert_content_fits_without_large_blank
    path,pages=make(tmp_path,monkeypatch,['OCR '+('x'*3900)+' SON_KELIME']);w=setup_app(monkeypatch)
    try:
        w.geometry('900x700');w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));w.chat_box.insert('1.0','OCR dizininden istemi önizle: 1 | ne');w._send()
        wait_for(w,lambda:idle_history(w,2),timeout=20);w.update()
        def descendants(widget):
            for child in widget.winfo_children():
                yield child;yield from descendants(child)
        boxes=[x for x in descendants(w.msg_area._msg_widgets[-1]) if isinstance(x,ctk.CTkTextbox)];assert len(boxes)==1
        visible='\n'.join('│ '+line for line in raw_preview(w.history[-1]['content']).split('\n'))
        assert visible in boxes[0]._textbox.get('1.0','end-1c') and 'SON_KELIME' in visible
        assert_content_fits_without_large_blank(boxes[0])
    finally:w.destroy()
