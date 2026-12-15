"""Explicit OCR-based question sends only one marked page, once, without history."""
import os
from pathlib import Path
import subprocess
import threading
import time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_compare import create_pdf


def test_command_recognition_and_invalid_inputs():
    assert parse_local_action('OCR sor: 22 | Bu sayfa ne anlatıyor?')==LocalAction('ocr_question','22|Bu sayfa ne anlatıyor?')
    assert parse_local_action('OCR sor: 22 | a|b').value=='22|a|b'
    for q in ('OCR sor','OCR sor: 2 |','OCR sor: 2-4 | merhaba','OCR sor: yanlış','OCR sor: 22 | '+('a'*1001)):
        assert parse_local_action(q).kind=='ocr_question_help'
    assert parse_local_action('OCR sorusu nedir?') is None


def test_offline_help_explains_online_effect():
    r=execute_local_action(LocalAction('ocr_question_help'),'x',1,app._physical_pdf_pages)
    assert 'çevrimiçi' in r.text and 'OCR metni gönderilir' in r.text


def test_only_one_page_question_no_history_and_fake_citations_removed(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages='--- Sayfa 1 ---\nBİR_GÖNDERME_BELİRTECİ\f--- Sayfa 2 ---\nRAW\uf0f5\f--- Sayfa 3 ---\nÜÇ_GÖNDERME_BELİRTECİ'
    h=Path(path).read_bytes();calls=[]
    def fake_ocr(path,pages,num):
        assert num==2 and pages[1]=='RAW\uf0f5'
        return ocr.Comparison(num,pages[1],'OCR KAYIT kadınlar\n[Sayfa 3] KÖTÜ ETİKET',1,1,0),''
    def once(provider,key,model,question,system,cancelled,**kw):
        calls.append((provider,question,system,kw));return 'Yanıt (sayfa 3).\nKAYNAKLAR: Sayfa 2, 3\nBELGE_KAPAĞI: ORTA','stop'
    monkeypatch.setattr(ocr,'compare_page',fake_ocr);monkeypatch.setattr(app,'_call_economic_summary_once',once)
    answer,sources,confidence,online=app._answer_ocr_question('fake','Kimlerden söz ediyor?',2,pages,'örnek.pdf',3,'model','ollama',path)
    assert online and len(calls)==1 and calls[0][1]=='Kimlerden söz ediyor?'
    assert 'OCR KAYIT kadınlar' in calls[0][2] and 'RAW\uf0f5' not in calls[0][2] and 'BİR_GÖNDERME_BELİRTECİ' not in calls[0][2] and 'ÜÇ_GÖNDERME_BELİRTECİ' not in calls[0][2]
    assert calls[0][3]['context_limit']==8192 and calls[0][3]['max_tokens']==1024
    assert sources==[2] and 'Kaynak uyarısı' in answer and 'sayfa 3' in answer
    assert 'yalnız fiziksel 2. sayfanın' in answer and 'önceki sohbet bu isteğe gönderilmedi' in answer
    assert Path(path).read_bytes()==h and confidence=='ORTA'


def test_ocr_failures_and_unverified_boundaries_do_not_call_provider(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('istek yapılmamalı'))
    def fail(p,pages,n):calls.append(n);return None,'OCR yok'
    monkeypatch.setattr(ocr,'compare_page',fail)
    assert 'sınırları doğrulanamadı' in app._answer_ocr_question('x','Soru',1,'metin','x.pdf',2,'m','ollama',path)[0]
    assert not calls
    out,sources,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path)
    assert calls==[1] and 'çevrimiçi istek yapılmadı' in out.lower() and sources==[] and not online
    assert 'geçersiz' in app._answer_ocr_question('x','Soru',2,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path)[0].lower()


def test_truncation_and_incomplete_reply_are_reported(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);captured=[]
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'ğ'*10000,1,1,0),''))
    def once(provider,key,model,q,sys,cancelled,**kw):
        captured.append((q,sys,kw));return 'Kısa yanıt.\nKAYNAKLAR: Sayfa 1','length'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,src,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path)
    assert online and src==[1] and 'OCR metninin yalnız baştaki bölümü' in out and 'çıktısı kesilmiş olabilir' in out
    question,system,kw=captured[0]
    assert len((question+system).encode())+kw['max_tokens']+512<=kw['context_limit']


@pytest.mark.parametrize('provider,model',[('groq','m'),('ollama','m'),('cohere','m')])
def test_actual_provider_adapter_makes_single_http_call(tmp_path,monkeypatch,provider,model):
    path=create_pdf(tmp_path);calls=[]
    # Belge-metni kapısı testte kapalı: görünür onay-hook'u allow_chat döndürür.
    monkeypatch.setattr(app,'_DIS_AKTARIM_ONAYI',lambda *a,**k:'allow_chat')
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni. Sayı 7.',1,1,0),''))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    class Response:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'finish_reason':'stop'}]}
            if provider=='ollama':return {'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'done_reason':'stop'}
            return {'message':{'content':[{'type':'text','text':'Yanıt.\nKAYNAKLAR: Sayfa 1'}]},'finish_reason':'COMPLETE'}
        def close(self):pass
    def post(url,**kw):calls.append((url,kw));return Response()
    monkeypatch.setattr(app.requests,'post',post)
    out,src,_,online=app._answer_ocr_question('mock','Soru?',1,'--- Sayfa 1 ---\nHAM','x.pdf',1,model,provider,path)
    assert online and src==[1] and len(calls)==1 and calls[0][1]['allow_redirects'] is False
    payload=calls[0][1]['json'];messages=payload['messages']
    assert len(messages)==2 and messages[-1]['content']=='Soru?' and 'OCR metni. Sayı 7.' in messages[0]['content']
    assert 'OCR ve kapsam uyarısı' in out


def test_http_failure_is_not_retried(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);calls=[]
    monkeypatch.setattr(app,'_DIS_AKTARIM_ONAYI',lambda *a,**k:'allow_chat')
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    class Resp:
        status_code=429
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:(calls.append(1) or Resp()))
    with pytest.raises(RuntimeError,match='HTTP 429'):
        app._answer_ocr_question('mock','Soru',1,'--- Sayfa 1 ---\nHAM','x.pdf',1,'m','ollama',path)
    # zincir (aday-131/af1d4f2): aynı sağlayıcıda ilk model de denenir → 2 istek
    assert calls==[1, 1]


def test_provider_change_progress_callback_runs(tmp_path,monkeypatch):
    # Regresyon: _answer_ocr_question'da tanımsız `progress` adı NameError veriyordu.
    path=create_pdf(tmp_path);seen=[];progress=[]
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''))
    def chained(*args,**kwargs):
        seen.append(kwargs['on_provider_change']);kwargs['on_provider_change']('ollama')
        return 'Yanıt.\nKAYNAKLAR: Sayfa 1','stop','ollama'
    monkeypatch.setattr(app,'_call_economic_summary_chained',chained)
    out,src,_,online=app._answer_ocr_question('mock','Soru',1,'--- Sayfa 1 ---\nHAM','x.pdf',1,'m','ollama',path,progress=progress.append)
    assert online and src==[1] and len(seen)==1 and progress==['Sağlayıcı ollama geçici hatada; sıradaki deneniyor']


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_real_gui_routes_ocr_question_online_once_and_keeps_previous_history_local(tmp_path,monkeypatch):
    from test_local_actions import setup_app,wait_for
    from test_normal_answer_flow import textboxes
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        loaded='--- Sayfa 1 ---\nHAM\uf0f5';history=[{'role':'assistant','content':'ÖZEL ESKİ MESAJ'}]
        w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':1};w.pdf_histories[path]=list(history);w.active_pdf_path=path;w.history=list(history)
        w.api_entry.insert(0,'mock-key');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        ids=[];ticks=[];requests=[]
        def fake(p,ps,n):ids.append(threading.get_ident());time.sleep(.3);return ocr.Comparison(n,ps[n-1],'KADINLAR OCR',1,1,0),''
        monkeypatch.setattr(ocr,'compare_page',fake)
        def once(provider,key,model,question,system,cancelled,**kw):
            requests.append((question,system));return 'Tek yanıt.\nKAYNAKLAR: Sayfa 1','stop'
        monkeypatch.setattr(app,'_call_economic_summary_once',once)
        w.after(100,lambda:ticks.append(len(w.history)));w.chat_box.insert('1.0','OCR sor: 1 | Kimler?');w._send()
        wait_for(w,lambda:len(w.history)==3,timeout=15);w.update()
        assert len(requests)==1 and requests[0][0]=='Kimler?' and 'KADINLAR OCR' in requests[0][1]
        assert 'ÖZEL ESKİ MESAJ' not in requests[0][1] and ids[0]!=threading.get_ident() and ticks==[2]
        assert w.pdfs[path]['text']==loaded and w.history[-1]['sources']==[1] and w.history[-1]['content'].count('OCR ve kapsam uyarısı')==1
        shown='\n'.join(box._textbox.get('1.0','end-1c') for box in textboxes(w.msg_area._msg_widgets[-1]))
        assert shown.count('Tek yanıt.')==1 and 'OCR ve kapsam uyarısı' in shown
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_cross_pdf_and_invalid_pages_do_not_ask_key_or_call_provider(tmp_path,monkeypatch):
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('istek olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0','OCR sor: 4 | Ne?');w._send();wait_for(w,lambda:len(w.history)==2)
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR sor: 1 | Ne?');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_groq_additional_budget_does_not_silently_cut_after_scope_notice(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);captured=[]
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'a'*2000+'Z'*1000,1,1,0),''))
    # Simulate stricter provider-side estimation than UTF-8 budgeting.
    monkeypatch.setattr(app,'_groq_estimate',lambda system,messages:len(system.encode())*2)
    def once(provider,key,model,q,system,cancelled,**kw):
        budget=int(min(app.GROQ_MODEL_LIMITS.get(model,8192),app._groq_tpm_limit(model))*.8)
        completion=min(1024,2048,max(64,budget//3))
        assert app._groq_estimate(system,[{'role':'user','content':q}]) <= budget-completion
        captured.append(system);return 'Yanıt.\nKAYNAKLAR: Sayfa 1','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,_,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','groq',path)
    assert online and len(captured)==1 and 'OCR metninin yalnız baştaki bölümü' in out


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_no_api_key_never_starts_ocr_or_sends(tmp_path,monkeypatch):
    from test_local_actions import setup_app
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        warnings=[];monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:warnings.append(a))
        monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('OCR çalışmamalı'))
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API çalışmamalı'))
        w.chat_box.insert('1.0','OCR sor: 1 | Soru?');w._send()
        assert warnings and not w.history
    finally:w.destroy()


def test_cancelled_before_ocr_starts_no_network(tmp_path,monkeypatch):
    path=create_pdf(tmp_path)
    monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('OCR başlatılmamalı'))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API çağrılmamalı'))
    out,sources,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path,cancelled=lambda:True)
    assert 'iptal' in out and not sources and not online


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_gui_api_failure_not_retried_or_exposing_error_text(tmp_path,monkeypatch):
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''))
        calls=[]
        def fail(*a,**k):calls.append(1);raise RuntimeError('gizli hata metni')
        monkeypatch.setattr(app,'_call_economic_summary_once',fail)
        w.chat_box.insert('1.0','OCR sor: 1 | Soru?');w._send();wait_for(w,lambda:len(w.history)==2)
        assert calls==[1] and 'otomatik tekrar yapılmadı' in w.history[-1]['content']
        assert 'gizli hata metni' not in w.history[-1]['content']
    finally:w.destroy()


@pytest.mark.parametrize('stage',['before','during','invalid'])
def test_ocr_question_rejects_pdf_changed_from_loaded_identity(tmp_path,monkeypatch,stage):
    import hashlib
    path=create_pdf(tmp_path);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();ocr_calls=[];api_calls=[]
    if stage=='before':
        with open(path,'ab') as f:f.write(b' ')
    def fake_ocr(p,ps,n):
        ocr_calls.append(n)
        if stage=='during':
            with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
    monkeypatch.setattr(ocr,'compare_page',fake_ocr)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(api_calls.append(1) or ('Yanıt','stop')))
    answer,src,confidence,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path,
                                                        loaded_pdf_sha256='' if stage=='invalid' else digest)
    assert not api_calls and not online and not src and not confidence
    assert 'çevrimiçi istek yapılmadı' in answer.lower() and 'yeniden açın' in answer.lower()
    assert ocr_calls==([1] if stage=='during' else [])


def test_ocr_question_unknown_load_identity_is_disclosed_and_current_file_checked(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);calls=[]
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt.\nKAYNAKLAR: Sayfa 1','stop')))
    answer,src,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path)
    assert online and calls==[1] and src==[1] and 'yükleme kimliği bilinmiyor' in answer.lower()


def test_ocr_question_rejects_file_change_during_unknown_identity_ocr(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);calls=[]
    def fake(p,ps,n):
        with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
    monkeypatch.setattr(ocr,'compare_page',fake)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt','stop')))
    answer,src,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path)
    assert not online and not src and not calls and 'çevrimiçi istek yapılmadı' in answer.lower()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
@pytest.mark.parametrize('state',['match','changed','unknown','record-changed'])
def test_gui_ocr_question_checks_loading_snapshot_before_provider(tmp_path,monkeypatch,state):
    import hashlib
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        loaded='--- Sayfa 1 ---\nmetin';w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else digest}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        if state=='changed':
            with open(path,'ab') as f:f.write(b' ')
        calls=[];ocr_calls=[]
        def fake(p,ps,n):
            ocr_calls.append(1)
            if state=='record-changed':
                with app.lock_mgr.acquire('pdf'):
                    w.pdfs[path]={**w.pdfs[path]}
            return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
        monkeypatch.setattr(ocr,'compare_page',fake)
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt.\nKAYNAKLAR: Sayfa 1','stop')))
        w.chat_box.insert('1.0','OCR sor: 1 | Soru?');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update()
        last=w.history[-1]
        if state in ('changed','record-changed'):
            assert not calls and not last['sources'] and 'çevrimiçi istek yapılmadı' in last['content'].lower()
            assert ocr_calls==([] if state=='changed' else [1])
        else:
            assert calls==[1] and ocr_calls==[1] and last['sources']==[1]
            assert ('yükleme kimliği bilinmiyor' in last['content'].lower()) == (state=='unknown')
    finally:w.destroy()


def test_ocr_question_hash_detects_same_stat_change_during_ocr(tmp_path,monkeypatch):
    import hashlib
    import pdfchat_extraction_audit as audit
    path=create_pdf(tmp_path);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[]
    monkeypatch.setattr(audit,'_stat_key',lambda _:('fixed-stat',))
    def changed(p,ps,n):
        data=bytearray(Path(p).read_bytes());data[-1] ^= 1;Path(p).write_bytes(data)
        return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
    monkeypatch.setattr(ocr,'compare_page',changed)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt','stop')))
    answer,src,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path,loaded_pdf_sha256=digest)
    assert not calls and not online and not src and 'çevrimiçi istek yapılmadı' in answer.lower()


def test_ocr_question_cancel_after_ocr_sends_nothing(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);cancelled=[False];calls=[]
    def fake(p,ps,n):
        cancelled[0]=True
        return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
    monkeypatch.setattr(ocr,'compare_page',fake)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('Yanıt','stop')))
    answer,src,_,online=app._answer_ocr_question('x','Soru',1,'--- Sayfa 1 ---\nmetin','x.pdf',1,'m','ollama',path,cancelled=lambda:cancelled[0])
    assert not calls and not online and not src and 'iptal' in answer.lower()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_ocr_question_file_hash_runs_off_ui_thread(tmp_path,monkeypatch):
    import hashlib
    import pdfchat_extraction_audit as audit
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        text='--- Sayfa 1 ---\nmetin';w.pdfs[path]={'text':text,'pages':1,'name':'test.pdf','loaded_pdf_sha256':digest}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];w.api_entry.insert(0,'dummy')
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''))
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:('Yanıt','stop'))
        real=audit._hash_pdf;ids=[];ticks=[]
        def slow(*args,**kw):
            ids.append(threading.get_ident());time.sleep(.25);return real(*args,**kw)
        monkeypatch.setattr(audit,'_hash_pdf',slow)
        w.after(100,lambda:ticks.append('UI'))
        w.chat_box.insert('1.0','OCR sor: 1 | Soru?');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert len(ids)==2 and all(i!=threading.get_ident() for i in ids) and ticks==['UI']
    finally:w.destroy()
