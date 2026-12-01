"""Unicode extraction diagnostics preserve source and the one-call Q&A flow."""
import os
import pytest
import pdfchat_text_quality as tq
import pdf_chat_app_v44 as app
from pdfchat_local_actions import parse_local_action,execute_local_action,LocalAction


def test_commands_do_not_intercept_questions():
    assert parse_local_action('karakter denetimi')==LocalAction('text_quality')
    assert parse_local_action('yerel karakter denetimi yap')==LocalAction('text_quality')
    for text in ('karakter denetimini açıkla','karakter denetimi nedir?','belgedeki karakterleri düzelt'):
        assert parse_local_action(text) is None


def test_private_codes_and_replacement_are_never_repaired():
    pages=['çal\uf0f5şma x\ufffd y \uf0b7 madde \uf8eb\n', 'temiz içerik']
    original=pages.copy();r=tq.scan_pages(pages)
    assert pages==original and r.total==r.scanned==2
    p=r.pages[0];assert (p.page,p.word_private,p.isolated_private,p.replacement)==(1,1,2,1)
    assert dict(p.codes)=={'U+F0F5':1,'U+FFFD':1,'U+F0B7':1,'U+F8EB':1}
    out,sources=tq.format_quality(r)
    assert '[U+F0F5]' in out and sources==(1,)
    assert 'gerçek karşılığı veya hata olduğu otomatik varsayılmaz' in out
    assert 'Otomatik karakter düzeltmesi yapılmadı' in tq.warning(r)
    assert 'çalışma' not in out


def test_standalone_bullet_and_math_pua_do_not_warn_every_answer():
    r=tq.scan_pages(['Öge \uf0b7 buradadır.\n\uf8eb\n'],examples=False)
    assert r.pages[0].isolated_private==2 and not tq.warning(r)
    assert 'Özel kullanım veya U+FFFD adayı bulunan sayfa: 1' in tq.format_quality(tq.scan_pages(['\uf0b7']))[0]


def test_pua_next_to_numbers_and_supplementary_unicode():
    r=tq.scan_pages(['A\U000f0000B \U00100001z \ufffd'])
    assert (r.pages[0].word_private,r.pages[0].replacement)==(2,1)
    assert 'U+F0000' in dict(r.pages[0].codes) and 'U+100001' in dict(r.pages[0].codes)


def test_partial_limits_and_empty_pages_are_explicit(monkeypatch):
    monkeypatch.setattr(tq,'MAX_PAGE_CHARS',10)
    monkeypatch.setattr(tq,'MAX_TOTAL_CHARS',15)
    monkeypatch.setattr(tq,'MAX_PAGES',5)
    r=tq.scan_pages(['','a\uf0f5b','x'*11,'[OCR hatası]','temiz','last'])
    # [OCR hatası] is itself over this deliberately tiny page cap.
    assert r.empty==1 and r.skipped==3 and r.first_skipped==(3,4,6)
    assert 'taraması 3 sayfada' in tq.warning(r)
    out,_=tq.format_quality(r)
    assert 'sınır nedeniyle atlanan: 3' in out
    assert 'Boş veya OCR hatalı' in out


def test_standard_empty_ocr_and_unknown_pages():
    r=tq.scan_pages(['','[OCR hatası]','[boş sayfa]','Metin'])
    assert (r.empty,r.scanned,r.skipped)==(3,1,0)
    assert not tq.warning(r)
    text,_=tq.format_quality(r)
    assert '1, 2, 3' in text


def test_many_codepoints_are_bounded():
    text='a'+''.join(chr(0xe000+i) for i in range(30))+'b'
    r=tq.scan_pages([text]);p=r.pages[0]
    assert len(p.codes)==tq.MAX_CODES and p.other_codes==18
    assert p.word_private==2 and p.isolated_private==28


def test_local_action_uses_real_page_provenance_and_zero_api(monkeypatch):
    monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API kullanılmamalı'))
    text='--- Sayfa 1 ---\nsağlam\f--- Sayfa 2 ---\nçal\uf0f5şma'
    result=execute_local_action(LocalAction('text_quality'),text,2,app._physical_pdf_pages)
    assert '0 API çağrısı' in result.text and 'Fiziksel sayfa 2' in result.text and result.pages==(2,)
    missing=execute_local_action(LocalAction('text_quality'),'sayfasız metin',3,app._physical_pdf_pages)
    assert 'sınırları doğrulanamadı' in missing.text and not missing.pages


def test_normal_single_request_unchanged_prompt_and_warning(monkeypatch):
    e=app.ChatEngine('ollama','mock','model');calls=[]
    text='--- Sayfa 1 ---\nTürkçe çal\uf0f5şma verisi.'
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(99999,300,[]))
    expected=e.build_system_prompt('test.pdf',1,text,user_prefix='',custom_prompt='',response_lang='tr')
    def call(*args,**kwargs):calls.append((args,kwargs));return 'Yanıt.'
    monkeypatch.setattr(app,'call_api',call)
    reply,sources,conf=e.send_message('Ne anlatılıyor?',text,'test.pdf',1,[])
    assert len(calls)==1 and calls[0][0][4]==expected
    assert 'Karakter uyarısı' not in expected and '\uf0f5' in expected
    assert reply.count('Karakter uyarısı')==1 and '1 fiziksel sayfanın' in reply
    assert 'Otomatik karakter düzeltmesi yapılmadı' in reply


def test_scope_warning_uses_full_loaded_document_not_just_selected(monkeypatch):
    text='--- Sayfa 1 ---\ntemiz\f--- Sayfa 2 ---\nka\uf0f5t\f--- Sayfa 3 ---\nsağlam'
    out=app._scope_notice(text,3,True)
    assert 'Karakter uyarısı' in out and 'ilk sayfalar: 2' in out and 'Kapsam notu' in out
    assert app._scope_notice('--- Sayfa 1 ---\n• örnek',1,False)==''
    assert 'Sayfa sınırları doğrulanamadı' in app._scope_notice('bozuk sayfalar',3,False)


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_streamed_warning_is_once_in_ui_and_history_with_one_request(monkeypatch):
    from test_local_actions import setup_app,wait_for
    from test_normal_answer_flow import textboxes
    w=setup_app(monkeypatch)
    try:
        path='/tmp/kalite.pdf';text='--- Sayfa 1 ---\nmetin ka\uf0f5t';q='Belge ne anlatıyor?'
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'name':'test.pdf','pages':1}
        w.pdf_histories[path]=[{'role':'user','content':q}];w.history=list(w.pdf_histories[path]);w._local_preprocessor=None
        w._add_msg('user',q,_scroll=False);calls=[]
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(5000,300,[]))
        def fake(*args,on_token,on_complete,**kw):
            calls.append(args);on_token('Yanıt.');on_complete('Yanıt.');on_complete('fazla')
        monkeypatch.setattr(app,'call_ollama_streaming',fake)
        w._start_streaming_worker('mock',q,[{'role':'user','content':q}],text,'test.pdf',1,'mock','ollama',path,None,None,None,None)
        wait_for(w,lambda:not getattr(w.msg_area,'_streaming_active',True),timeout=15);w.update()
        assert len(calls)==1 and text in calls[0][3] and 'Karakter uyarısı' not in calls[0][3]
        entries=[x for x in w.pdf_histories[path] if x['role']=='assistant']
        assert len(entries)==1 and entries[0]['content'].count('Karakter uyarısı')==1
        shown='\n'.join(box._textbox.get('1.0','end-1c') for box in textboxes(w.msg_area._msg_widgets[-1]))
        assert shown.count('Yanıt.')==1 and 'Karakter uyarısı' in shown
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_stream_quality_scan_runs_off_tk_thread(monkeypatch):
    import threading,time
    from test_local_actions import setup_app,wait_for
    w=setup_app(monkeypatch)
    try:
        path='/tmp/kalite-thread.pdf';text='--- Sayfa 1 ---\nka\uf0f5t';q='Ne anlatılıyor?'
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'name':'x.pdf','pages':1}
        w.pdf_histories[path]=[{'role':'user','content':q}];w.history=list(w.pdf_histories[path]);w._local_preprocessor=None
        w._add_msg('user',q,_scroll=False)
        original=app._scope_notice;threads=[];ticks=[]
        def slow(*args):
            threads.append(threading.get_ident());time.sleep(.3);return original(*args)
        monkeypatch.setattr(app,'_scope_notice',slow)
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(5000,300,[]))
        monkeypatch.setattr(app,'call_ollama_streaming',lambda *a,on_token,on_complete,**k:(on_token('Yanıt.'),on_complete('Yanıt.')))
        main_id=threading.get_ident();w.after(100,lambda:ticks.append(len(w.history)))
        w._start_streaming_worker('mock',q,[{'role':'user','content':q}],text,'x.pdf',1,'mock','ollama',path,None,None,None,None)
        wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert threads and threads[0]!=main_id and ticks==[1]
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_cross_pdf_quality_command_never_uses_network(monkeypatch):
    from test_local_actions import setup_app,wait_for
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('çevrimiçi çağrı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0','karakter denetimi');w._send()
        wait_for(w,lambda:len(w.history)==2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
    finally:w.destroy()


def test_failed_quality_audit_does_not_repeat_provider_call(monkeypatch):
    e=app.ChatEngine('ollama','mock','model');calls=[]
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(99999,300,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(1) or 'Yanıt.'))
    def fail(*args,**kwargs):raise RuntimeError('denetim hatası')
    monkeypatch.setattr(app,'_scan_text_quality',fail)
    reply,_,_=e.send_message('Soru?','--- Sayfa 1 ---\nmetin','test.pdf',1,[])
    assert calls==[1] and 'denetimi tamamlanamadı' in reply


@pytest.mark.parametrize('phase',['before','page'])
@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_quality_local_action_discards_on_change_or_cancel(phase,event):
    changed=[phase=='before'];messages=[]
    text='--- Sayfa 1 ---\na\uf0f5b\f--- Sayfa 2 ---\nx\ufffdy'
    def progress(message):
        messages.append(message)
        if phase=='page' and 'sayfa 2/' in message:changed[0]=True
    result=execute_local_action(LocalAction('text_quality'),text,2,app._physical_pdf_pages,
        progress=progress,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not result.pages and 'U+F0F5' not in result.text and 'U+FFFD' not in result.text
    assert ('durduruldu' in result.text if event=='cancel' else 'yeniden açın' in result.text)


def test_quality_snapshot_exception_stops_before_scan(monkeypatch):
    monkeypatch.setattr(tq,'scan_pages',lambda *a,**k:pytest.fail('tarama yapılmamalı'))
    result=execute_local_action(LocalAction('text_quality'),'--- Sayfa 1 ---\na\uf0f5b',1,app._physical_pdf_pages,snapshot_current=lambda:1/0)
    assert 'yeniden açın' in result.text and not result.pages


def test_quality_many_codes_checks_within_single_page():
    checks=[]
    def check():
        checks.append(1)
        if len(checks)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):tq.scan_pages(['a'+'\uf0f5'*300],check=check)
    assert len(checks)==3


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_quality_local_action_change_during_format_discards(monkeypatch,event):
    flag=[False];old=tq.format_quality
    def formatted(*a,**k):
        result=old(*a,**k);flag[0]=True;return result
    monkeypatch.setattr(tq,'format_quality',formatted)
    result=execute_local_action(LocalAction('text_quality'),'--- Sayfa 1 ---\na\uf0f5b',1,app._physical_pdf_pages,
        cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert flag[0] and not result.pages and 'U+F0F5' not in result.text and ('durduruldu' in result.text if event=='cancel' else 'yeniden açın' in result.text)


def test_quality_local_action_does_not_read_disk_or_start_ocr(monkeypatch):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    monkeypatch.setattr(fitz,'open',lambda *a,**k:pytest.fail('disk PDF okunmamalı'))
    monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('PDF hash'))
    monkeypatch.setattr(oc,'compare_loaded_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    result=execute_local_action(LocalAction('text_quality'),'--- Sayfa 1 ---\na\uf0f5b',1,app._physical_pdf_pages,pdf_path='/missing.pdf',loaded_pdf_sha256='not-checked')
    assert result.pages==(1,) and 'U+F0F5' in result.text and 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in result.text


@pytest.mark.parametrize('state',['normal','record_changed','hash_changed'])
def test_gui_quality_snapshot_and_no_tokenizer(monkeypatch,state):
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/quality-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\uf0f5b\f--- Sayfa 2 ---\nx\ufffdy','name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));old=tq.format_quality
        if state!='normal':
            def changed(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):
                    if state=='record_changed':w.pdfs[path]={**w.pdfs[path]}
                    else:w.pdfs[path]['loaded_pdf_sha256']='1'*64
                return value
            monkeypatch.setattr(tq,'format_quality',changed)
        w.chat_box.insert('1.0','karakter denetimi');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert 'U+F0F5' in out and w.history[-1]['sources']==[1,2] and 'disk PDF' in out
        else:assert 'yeniden açın' in out and 'U+F0F5' not in out and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_quality_record_changed_at_boundaries(monkeypatch,phase):
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/quality-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\uf0f5b','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=w._record_user_message_for_send if phase=='before_worker' else app.execute_local_action
        def changed(*a,**k):
            value=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        if phase=='before_worker':
            monkeypatch.setattr(w,'_record_user_message_for_send',changed);monkeypatch.setattr(tq,'scan_pages',lambda *a,**k:pytest.fail('tarama'))
        else:monkeypatch.setattr(app,'execute_local_action',changed)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0','karakter denetimi');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'U+F0F5' not in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_quality_stop_during_scan(monkeypatch):
    import time
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/quality-no-disk.pdf';started=[];stopped=[];old=tq.scan_pages
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\uf0f5b','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def slow(*a,**k):started.append(1);time.sleep(.4);return old(*a,**k)
        monkeypatch.setattr(tq,'scan_pages',slow);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop():
            if started:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','karakter denetimi');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert started and stopped and 'durduruldu' in w.history[-1]['content'] and 'U+F0F5' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_quality_report_aggregation_checks_periodically():
    page=tq.PageQuality(1,1,0,0,(('U+F0F5',1),),0,'a[U+F0F5]b')
    result=tq.Quality(150,150,0,(),0,(),tuple([page]*150),450);checks=[]
    def check():
        checks.append(1)
        if len(checks)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):tq.format_quality(result,check=check)
    assert len(checks)==3


def test_quality_progress_recheck_before_page_content(monkeypatch):
    changed=[False]
    def progress(_):changed[0]=True
    monkeypatch.setattr(tq,'_context',lambda *a,**k:pytest.fail('içerik işlenmemeli'))
    out=execute_local_action(LocalAction('text_quality'),'--- Sayfa 1 ---\na\uf0f5b',1,app._physical_pdf_pages,
                             progress=progress,snapshot_current=lambda:not changed[0])
    assert changed[0] and not out.pages and 'yeniden açın' in out.text and 'U+F0F5' not in out.text
