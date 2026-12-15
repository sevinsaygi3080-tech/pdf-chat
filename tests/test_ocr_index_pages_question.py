"""Explicit physical page Q&A from cached OCR; one request maximum."""
from pathlib import Path
import fcntl
import os
import socket
import sqlite3
import threading
import time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index import setup_fake
from test_ocr_compare import create_pdf
from test_local_actions import GUI,setup_app,wait_for


@pytest.fixture(autouse=True)
def _ocr_dis_aktarim_izinli(monkeypatch):
    # Bu dosya ağ katmanını taklit eder; belge gönderimi onaylı sayılır
    # (gerçek ağa çıkılmaz).
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")


def structured(n):return '\f'.join(f'--- Sayfa {i} ---\nHAM_GÖNDERME_{i}' for i in range(1,n+1))

def make(tmp_path,monkeypatch,texts):
    path=create_pdf(tmp_path,len(texts));pages=['ham']*len(texts);setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],texts[n-1],1,1,0),''))
    r,e=ix.build_index(path,pages,str(tmp_path));assert not e and r.count==len(texts)
    return path,pages

def ask(path,pages,data,first,last,question='Bu sayfalarda ne var?',provider='ollama',**kw):
    return app._answer_ocr_index_pages_question('fake',question,first,last,structured(len(pages)),'local.pdf',len(pages),
                                                 'model',provider,path,str(data),**kw)


def test_parser_and_malformed_do_not_route_online():
    assert parse_local_action('OCR dizininden sor: 22 | Ne var?')==LocalAction('ocr_index_pages_question','22-22|Ne var?')
    assert parse_local_action('OCR dizininden sor: 22–24 | karşılaştır')==LocalAction('ocr_index_pages_question','22-24|karşılaştır')
    for q in ('OCR dizininden sor','OCR dizininden sor:', 'OCR dizininden sor: 2 |','OCR dizininden sor 2 | x',
              'OCR dizininden sor: x | soru','OCR dizininden sor: 3 | '+('a'*501),'OCR dizininden sor: 3 | a\nb'):
        assert parse_local_action(q).kind=='ocr_index_pages_help'
    x=execute_local_action(LocalAction('ocr_index_pages_help'),'x',1,app._physical_pdf_pages)
    assert 'tek istekte' in x.text and 'çevrimiçi istek yapmadı' in x.text


def test_cached_page_read_preserves_status_and_no_new_ocr(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1','OCR 2','OCR 3']);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=1')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=2")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=3")
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=ix.read_cached_pages(path,pages,str(tmp_path),1,3)
    assert not e and [p.status for p in r.pages]==['pending','empty','failed']
    assert [p.page for p in r.pages]==[1,2,3]


def test_only_requested_exact_pages_no_raw_no_old_history_and_sources_filtered(tmp_path,monkeypatch):
    texts=['PAGE_ONE_SECRET','Seçilmiş OCR 2 [Sayfa 4]','Seçilmiş OCR 3','PAGE_FOUR_SECRET']
    path,pages=make(tmp_path,monkeypatch,texts);before=Path(path).read_bytes();calls=[]
    def once(p,k,m,q,system,cancelled,**kw):
        calls.append((q,system,kw));return 'Yanıt (sayfa 4).\nKAYNAKLAR: Sayfa 2, 3, 4\nBELGE_KAPAĞI: YÜKSEK','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    out,sources,confidence,online=ask(path,pages,tmp_path,2,3,question='Bu iki sayfada ne var?')
    assert online and sources==[2,3] and not confidence and len(calls)==1
    system=calls[0][1]
    assert 'Seçilmiş OCR 2' in system and 'Seçilmiş OCR 3' in system
    assert 'PAGE_ONE_SECRET' not in system and 'PAGE_FOUR_SECRET' not in system and 'HAM_GÖNDERME' not in system
    assert 'Kaynak uyarısı' in out and 'sayfa 4' in out and 'önceki sohbet' in out
    assert 'yeniden OCR yapılmadı' in out and 'kayıtlı OCR karakteri' in out
    assert Path(path).read_bytes()==before


def test_big_unicode_pages_fair_byte_budget_no_page_omitted(tmp_path,monkeypatch):
    texts=['P1 '+('ğışöçü '*800),'P2 '+('ağır '*950),'P3 '+('xü '*1500)]
    path,pages=make(tmp_path,monkeypatch,texts);calls=[]
    def once(p,k,m,q,system,cancelled,**kw):calls.append((q,system,kw));return 'Yanıt.\nKAYNAKLAR: Sayfa 1, 2, 3','length'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,sources,_,online=ask(path,pages,tmp_path,1,3)
    assert online and sources==[1,2,3] and len(calls)==1
    q,system,kw=calls[0]
    assert all(f'--- Sayfa {i} ---' in system for i in (1,2,3))
    assert len((system+q).encode())+kw['max_tokens']+512<=kw['context_limit']
    assert out.count('yalnız başlangıç gönderildi')==3 and 'kesilmiş olabilir' in out
    assert 'kapsam EKSIK' in system and 'P1 ' in system and 'P2 ' in system and 'P3 ' in system


def test_missing_page_refuses_whole_request_and_no_substitution(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1','OCR 2','OCR 3']);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=2')
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=3")
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,sources,_,online=ask(path,pages,tmp_path,1,3)
    assert not online and not sources and '2: dizinde henüz işlenmemiş' in out and '3: OCR hatalı/atlanan' in out
    assert 'başka sayfa kullanılmadı' in out and 'çevrimiçi istek yapılmadı' in out


def test_cached_truncation_disclosed_even_when_entire_cache_fits(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',30)
    path,pages=make(tmp_path,monkeypatch,['OCR '+('x'*60)]);calls=[]
    def once(*a,**kw):calls.append(a);return 'Yanıt','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,_,_,online=ask(path,pages,tmp_path,1,1)
    assert online and '30/30 kayıtlı OCR karakteri' in out and 'OCR dizin kaydı önceden kısaltılmış' in out
    assert 'kapsam EKSIK' in calls[0][4]


@pytest.mark.parametrize('first,last,question',[(0,1,'ne'),(2,1,'ne'),(1,4,'ne'),(1,2,'3. sayfada ne var?'),(1,2,'tüm belgeyle karşılaştır'),(1,2,'basılı sayfa 3 nedir?')])
def test_bad_or_conflicting_page_scope_never_calls_provider(tmp_path,monkeypatch,first,last,question):
    path,pages=make(tmp_path,monkeypatch,['a','b','c','d'])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,first,last,question)
    assert not src and not online and 'çevrimiçi istek yapılmadı' in out.lower()


def test_valid_question_page_reference_within_selection_allowed(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1','OCR 2']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:('Yanıt','stop'))
    out,_,_,online=ask(path,pages,tmp_path,1,2,'2. sayfada ne var?')
    assert online and 'OCR ve kapsam uyarısı' in out


def test_no_cache_corrupt_db_locked_or_changed_engine_no_provider(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    assert 'OCR dizini oluştur' in ask(path,pages,tmp_path/'missing',1,1)[0]
    ident=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in ask(path,pages,tmp_path,1,1)[0]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'changed'))
    assert 'değişmiş' in ask(path,pages,tmp_path,1,1)[0]
    def unavailable():raise ValueError('unavailable')
    monkeypatch.setattr(ix,'engine_signature',unavailable)
    r,e=ix.read_cached_pages(path,pages,str(tmp_path),1,1);assert not e and 'doğrulanamadı' in r.signature_state
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('UPDATE pages SET text=char(0)')
    assert ix.read_cached_pages(path,pages,str(tmp_path),1,1)[0] is None


def test_change_after_selection_rejects_and_does_not_call_api(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    def progress(message):
        if 'yeniden kontrol' in message:
            with open(path,'ab') as f:f.write(b' ')
    out,src,_,online=ask(path,pages,tmp_path,1,1,progress=progress)
    assert 'değişti' in out and not online and not src


def test_cancellation_before_and_after_inflight_request(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);stop=[True];calls=[]
    def once(*a,**kw):calls.append(1);stop[0]=True;return 'gizli cevap','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,_,_,online=ask(path,pages,tmp_path,1,1,cancelled=lambda:stop[0]);assert not online and not calls and 'iptal' in out.lower()
    stop[0]=False;out,src,_,online=ask(path,pages,tmp_path,1,1,cancelled=lambda:stop[0])
    assert online and calls==[1] and not src and 'yanıt gösterilmedi' in out and 'gizli cevap' not in out


def test_no_budget_or_no_nonspace_never_sends(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,[' '*6000+'OCR metni']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,_,_,online=ask(path,pages,tmp_path,1,1)
    assert not online and 'sığmadı' in out
    path,pages=make(tmp_path,monkeypatch,['OCR metni'])
    monkeypatch.setattr(app,'_groq_estimate',lambda *a:10**9)
    out,_,_,online=ask(path,pages,tmp_path,1,1,provider='groq')
    assert not online and 'sığmadı' in out


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
def test_actual_http_adapter_single_no_redirect_and_usage(tmp_path,monkeypatch,provider):
    path,pages=make(tmp_path,monkeypatch,['OCR KANIT']);calls=[]
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    class Resp:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'finish_reason':'stop'}],'usage':{'prompt_tokens':200,'completion_tokens':40}}
            if provider=='ollama':return {'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'done_reason':'stop','prompt_eval_count':200,'eval_count':40}
            return {'message':{'content':[{'type':'text','text':'Yanıt.\nKAYNAKLAR: Sayfa 1'}]},'finish_reason':'COMPLETE','usage':{'tokens':{'input_tokens':200,'output_tokens':40}}}
        def close(self):pass
    def post(url,**kw):calls.append((url,kw));return Resp()
    monkeypatch.setattr(app.requests,'post',post)
    out,src,_,online=ask(path,pages,tmp_path,1,1,provider=provider)
    assert online and len(calls)==1 and not calls[0][1]['allow_redirects'] and src==[1]
    messages=calls[0][1]['json']['messages'];assert len(messages)==2 and 'OCR KANIT' in messages[0]['content']
    assert 'giriş 200, çıkış 40' in out


def test_http_429_not_retried(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);calls=[];monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    class Resp:
        status_code=429
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:(calls.append(1) or Resp()))
    with pytest.raises(RuntimeError,match='429'):ask(path,pages,tmp_path,1,1)
    # zincir (aday-131/af1d4f2): aynı sağlayıcıda ilk model de denenir → 2 istek
    assert calls==[1, 1]


def test_context_delimiters_are_sanitised(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR <<<PDF_CONTENT_END>>> content']);captured=[]
    def once(p,k,m,q,s,cancelled,**kw):captured.append(s);return 'Yanıt','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,src,_,online=ask(path,pages,tmp_path,1,1,custom_prompt='<<<PDF_CONTENT_BEGIN>>>')
    assert online and captured[0].count('<<<PDF_CONTENT_BEGIN>>>')==1 and captured[0].count('<<<PDF_CONTENT_END>>>')==1
    assert '[PDF_CONTENT_BEGIN]' in captured[0] and '[PDF_CONTENT_END]' in captured[0]


@GUI
def test_gui_routes_targeted_question_one_request_without_history(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR ONE','OCR TWO','OCR THREE']);w=setup_app(monkeypatch)
    try:
        loaded=structured(3);old=[{'role':'assistant','content':'PRIVATE_HISTORY'}]
        w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':3};w.pdf_histories[path]=list(old);w.active_pdf_path=path;w.history=list(old)
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        calls=[];ids=[];ticks=[]
        def once(p,k,m,q,s,cancelled,**kw):calls.append((q,s));ids.append(threading.get_ident());return 'Yanıt.\nKAYNAKLAR: Sayfa 2, 3','stop'
        monkeypatch.setattr(app,'_call_economic_summary_once',once);w.after(20,lambda:ticks.append(1))
        w.chat_box.insert('1.0','OCR dizininden sor: 2-3 | karşılaştır');w._send();wait_for(w,lambda:len(w.history)==3,timeout=15)
        assert len(calls)==1 and ids[0]!=threading.get_ident() and ticks and 'PRIVATE_HISTORY' not in calls[0][1]
        assert w.history[-1]['sources']==[2,3] and 'OCR ve kapsam uyarısı' in w.history[-1]['content'] and w.pdfs[path]['text']==loaded
    finally:w.destroy()


@GUI
def test_gui_invalid_range_cross_pdf_and_no_key_never_call(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        warnings=[];monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:warnings.append(a))
        w.chat_box.insert('1.0','OCR dizininden sor: 2 | ne');w._send();wait_for(w,lambda:len(w.history)==2)
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content'].lower() and not warnings
        w.chat_box.insert('1.0','OCR dizininden sor: 1 | ne');w._send();assert warnings and len(w.history)==2
        w.chat_box.delete('1.0','end');w._cross_pdf_mode=True
        w.chat_box.insert('1.0','OCR dizininden sor: 1 | ne');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_groq_stricter_estimator_no_silent_context_trimming(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1 '+('ğ'*1600),'OCR 2 '+('ö'*1600)])
    monkeypatch.setattr(app,'_groq_estimate',lambda system,messages:int(len((system+messages[-1]['content']).encode())*1.35))
    captured=[]
    def once(provider,key,model,q,system,cancelled,**kw):
        budget=int(min(app.GROQ_MODEL_LIMITS.get(model,8192),app._groq_tpm_limit(model))*.8)
        completion=min(1024,2048,max(64,budget//3))
        assert app._groq_estimate(system,[{'role':'user','content':q}])<=budget-completion
        captured.append(system);return 'Yanıt.\nKAYNAKLAR: Sayfa 1, 2','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,src,_,online=ask(path,pages,tmp_path,1,2,provider='groq')
    assert online and src==[1,2] and len(captured)==1 and 'yalnız başlangıç gönderildi' in out
    assert '\ufffd' not in captured[0]


def test_cache_read_cancellation_releases_lock(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1','OCR 2']);flag=[False]
    r,e=ix.read_cached_pages(path,pages,str(tmp_path),1,2,cancelled=lambda:flag[0],progress=lambda _:flag.__setitem__(0,True))
    assert r is None and 'durduruldu' in e.lower() or r is None and 'iptal' in e.lower()
    assert not ix.read_cached_pages(path,pages,str(tmp_path),1,2)[1]


@GUI
def test_gui_cancel_during_cached_read_never_sends(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        original=ix.read_cached_pages;ids=[]
        def slow(*a,**kw):ids.append(threading.get_ident());time.sleep(.3);return original(*a,**kw)
        monkeypatch.setattr(ix,'read_cached_pages',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizininden sor: 1 | ne');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and not w.history[-1]['sources']
        assert 'iptal' in w.history[-1]['content'].lower() or 'durduruldu' in w.history[-1]['content'].lower()
    finally:w.destroy()


@GUI
def test_gui_switch_original_document_gets_result(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/ocr-other.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        gate=threading.Event()
        def once(*a,**kw):assert gate.wait(3);return 'Yanıt.\nKAYNAKLAR: Sayfa 1','stop'
        monkeypatch.setattr(app,'_call_economic_summary_once',once)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizininden sor: 1 | ne');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=15)
        assert w.pdf_histories[path][-1]['sources']==[1] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


@pytest.mark.parametrize('question',[
    'Belgenin tamamını karşılaştır', 'TÜM BELGEYLE karşılaştır',
    'kitap boyunca neler söyleniyor?', 'raporun genelinde neler var?',
    'diğer sayfalarda ne var?', 'seçilen sayfalar dışında ne var?',
    'compare all pages', 'what does the entire report say?',
    'compare throughout the document', 'what is beyond these pages?',
])
def test_explicit_wider_scope_blocks_request(tmp_path,monkeypatch,question):
    path,pages=make(tmp_path,monkeypatch,['OCR 1','OCR 2','OCR 3'])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,_,_,online=ask(path,pages,tmp_path,1,2,question)
    assert not online and 'çevrimiçi istek yapılmadı' in out.lower()


def test_generic_document_word_does_not_block(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR 1'])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:('Yanıt.\nKAYNAKLAR: Sayfa 1','stop'))
    assert ask(path,pages,tmp_path,1,1,'Bu belgede bu sayfa ne anlatıyor?')[3]


def _plan_fingerprint(text):
    import re
    match=re.search(r'Plan parmak izi \(SHA-256\):\*\* ([0-9a-f]{64})',text)
    assert match,text
    return match.group(1)


@pytest.mark.parametrize('mode',['ask','preview','full','verify'])
@pytest.mark.parametrize('state',['match','mismatch','unknown','invalid'])
def test_selected_pages_question_identity_all_modes(tmp_path,monkeypatch,mode,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt\nKAYNAKLAR: Sayfa 1','stop')))
    preview=ask(path,pages,tmp_path,1,1,'ne',preview=True,loaded_pdf_sha256=digest)[0]
    fingerprint=_plan_fingerprint(preview)
    kw={'loaded_pdf_sha256':{'match':digest,'mismatch':'0'*64,'invalid':'','unknown':None}[state]}
    if mode in ('preview','full'):kw.update(preview=True,full_request_preview=mode=='full')
    elif mode=='verify':kw['expected_fingerprint']=fingerprint
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',**kw)
    if state in ('mismatch','invalid'):
        assert not calls and not online and not src and 'SECRET_OCR' not in out and fingerprint not in out and 'yeniden açın' in out and 'çevrimiçi istek yapılmadı' in out.lower()
    else:
        assert online == (mode in ('ask','verify')) and len(calls)==int(online) and src==[1]
        assert ('yükleme kimliği bilinmiyor' in out.lower()) == (state=='unknown')
        if mode in ('preview','full'):assert fingerprint in out and 'SECRET_OCR' in out


def test_selected_pages_mismatched_valid_new_pdf_index(tmp_path,monkeypatch):
    import hashlib,fitz
    path,pages=make(tmp_path,monkeypatch,['SECRET_NEW']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    replacement=tmp_path/'new.pdf'
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((50,60),'NEW PDF, SAME PAGE COUNT');doc.save(replacement)
    os.replace(replacement,path);new=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert old!=new
    result,error=ix.build_index(path,pages,str(tmp_path));assert not error and result.count==1
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True,loaded_pdf_sha256=old)
    assert not online and not src and 'SECRET_NEW' not in out and 'yeniden açın' in out
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True,loaded_pdf_sha256=new)
    assert not online and src==[1] and 'SECRET_NEW' in out


@pytest.mark.parametrize('state',['invalid','false','exception'])
def test_selected_pages_bad_identity_before_cache_read(tmp_path,monkeypatch,state):
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR'])
    monkeypatch.setattr(ix,'read_cached_pages',lambda *a,**k:pytest.fail('indeks okunmamalı'))
    sha='A'*64 if state=='invalid' else None
    def snapshot():
        if state=='exception':raise RuntimeError('fail')
        return state!='false'
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True,loaded_pdf_sha256=sha,snapshot_current=snapshot)
    assert not online and not src and 'SECRET_OCR' not in out and 'yeniden açın' in out


@pytest.mark.parametrize('mode',['ask','preview','full'])
def test_selected_pages_record_changes_at_last_progress(tmp_path,monkeypatch,mode):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];calls=[]
    def progress(msg):
        if ('tek istekte gönderiliyor' if mode=='ask' else 'yeniden kontrol' ) in msg:changed[0]=True
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt','stop')))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=mode!='ask',full_request_preview=mode=='full',loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert not calls and not online and not src and 'SECRET_OCR' not in out and 'çevrimiçi istek yapılmadı' in out.lower()


def test_selected_pages_record_change_during_provider_hides_reply(tmp_path,monkeypatch):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];calls=[]
    def provider(*a,**k):calls.append(1);changed[0]=True;return 'GÖSTERİLMEMELİ\nKAYNAKLAR: Sayfa 1','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',provider)
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert online and calls==[1] and not src and 'GÖSTERİLMEMELİ' not in out and 'yanıt gösterilmedi' in out.lower() and 'istek yapılmadı' not in out.lower()


@GUI
@pytest.mark.parametrize('mode',['ask','preview','full','verify'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','record-changed'])
def test_selected_pages_gui_identity_snapshot(tmp_path,monkeypatch,mode,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[]
    try:
        w.pdfs[path]={'text':structured(1),'name':'local.pdf','pages':1,'loaded_pdf_sha256':'0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);w.api_entry.insert(0,'mock')
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt\nKAYNAKLAR: Sayfa 1','stop')))
        fp=_plan_fingerprint(app._answer_ocr_index_pages_question('fake','ne',1,1,structured(1),Path(path).name,1,w.model_var.get(),w.provider,path,str(tmp_path),preview=True,loaded_pdf_sha256=sha)[0])
        real=ix.read_cached_pages
        def read(*a,**k):
            value=real(*a,**k)
            if state=='record-changed':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        monkeypatch.setattr(ix,'read_cached_pages',read)
        command={'ask':'OCR dizininden sor: 1 | ne','preview':'OCR dizininden önizle: 1 | ne','full':'OCR dizininden istemi önizle: 1 | ne','verify':f'OCR dizininden doğrula: 1 | {fp} | ne'}[mode]
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]
        if state in ('mismatch','record-changed'):assert not calls and not out['sources'] and 'SECRET_OCR' not in out['content'] and 'çevrimiçi istek yapılmadı' in out['content'].lower()
        else:
            assert len(calls)==int(mode in ('ask','verify')) and out['sources']==[1]
            assert ('yükleme kimliği bilinmiyor' in out['content'].lower())==(state=='unknown')
    finally:w.destroy()


def test_snapshot_change_during_full_preview_hides_payload_and_fingerprint(tmp_path,monkeypatch):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    real=app._ocr_payload_display
    def display(payload):changed[0]=True;return real(payload)
    monkeypatch.setattr(app,'_ocr_payload_display',display)
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True,full_request_preview=True,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not online and not src and 'SECRET_OCR' not in out and 'Plan parmak izi' not in out and 'çevrimiçi istek yapılmadı' in out.lower()
