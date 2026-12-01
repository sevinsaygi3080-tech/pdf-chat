"""Bounded local OCR search with page provenance and explicit uncertainty."""
import os
from pathlib import Path
import subprocess
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_search as search
import pdfchat_ocr_compare as ocr
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_compare import create_pdf


def test_commands_and_malformed_inputs_never_route_online():
    assert parse_local_action('OCR ara: 22 | kadınların')==LocalAction('ocr_search','22-22|kadınların')
    assert parse_local_action('Yerel OCR ara: 22-24 | Türkiye')==LocalAction('ocr_search','22-24|Türkiye')
    assert parse_local_action('OCR ara: 1–3 | a|b')==LocalAction('ocr_search','1-3|a|b')
    for q in ('OCR ara: hayır','OCR ara: 2 |','OCR ara','OCR ara: 3-4 | '+('x'*101)):
        assert parse_local_action(q).kind=='ocr_search_help'
    assert parse_local_action('OCR araması neden gerekli?') is None


def test_turkish_casefold_and_expansions_do_not_invent_matches():
    s='IŞIK ışık İNCİ inci kâr kar ß ss'
    assert search._search_text(s,'ışık',1).count==2
    assert search._search_text(s,'inci',1).count==2
    assert search._search_text(s,'kar',1).count==1
    assert search._search_text('ß','s',1).count==0
    assert search._search_text('ß','ss',1).count==1
    assert search._search_text('aaaa','aa',1).count==2
    assert search._search_text('ara\nçizgi','ara çizgi',1).count==0


def test_page_hits_bounded_and_truncation_explicit(monkeypatch):
    monkeypatch.setattr(search,'MAX_SEARCH_CHARS',40)
    r=search._search_text(('kedi '*20),'kedi',1)
    assert r.count==8 and r.truncated and len(r.snippets)==5
    text,sources=search.format_search(search.SearchResult(1,1,'kedi',(r,),None,''),'')
    assert 'eksik tarama' in text and 'İlk 5' in text and sources==(1,)


def test_search_two_pages_and_scope_are_honest(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);orig=Path(path).read_bytes();pages=['page1','page2'];seen=[]
    def fake(path_arg,loaded,num):
        seen.append(num);return ocr.Comparison(num,loaded[num-1],['IŞIK ve ışık','başka ışık'][num-1],1,1,0),''
    monkeypatch.setattr(search,'compare_page',fake)
    r,e=search.search_pages(path,pages,1,2,'ışık')
    assert not e and seen==[1,2] and [x.count for x in r.pages]==[2,1]
    text,sources=search.format_search(r,e)
    assert sources==(1,2) and '0 API çağrısı' in text and 'OCR tahmindir' in text
    assert 'indeks ve API bağlamı değiştirilmedi' in text
    assert pages==['page1','page2'] and Path(path).read_bytes()==orig


def test_invalid_range_and_term_never_run_ocr(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4)
    monkeypatch.setattr(search,'compare_page',lambda *a:pytest.fail('OCR çalışmamalı'))
    for first,last,query in [(0,1,'foo'),(3,2,'foo'),(1,5,'foo'),(1,4,'foo'),(1,1,''),(1,1,'x\ny')]:
        result,error=search.search_pages(path,['a']*4,first,last,query)
        assert result is None and error
    result=execute_local_action(LocalAction('ocr_search','1-1|foo'),'sınırlar belirsiz',2,app._physical_pdf_pages,pdf_path=path)
    assert 'sınırları doğrulanamadı' in result.text and not result.pages


def test_ocr_failure_stops_and_reports_partial_not_false_negative(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);calls=[]
    def fake(p,pages,n):
        calls.append(n)
        if n==2:return None,'Tesseract süreyi aştı.'
        return ocr.Comparison(n,pages[n-1],'hedef',1,1,0),''
    monkeypatch.setattr(search,'compare_page',fake)
    r,e=search.search_pages(path,['a','b','c'],1,3,'hedef')
    assert calls==[1,2] and r.error_page==2 and len(r.pages)==1
    out,sources=search.format_search(r,e)
    assert '2–3. sayfalarda sonuç yok, kapsam eksiktir' in out and sources==(1,)


def test_changed_pdf_discards_all_previous_results(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2)
    def fake(p,pages,n):
        if n==2:
            with open(p,'ab') as f:f.write(b'\n')
        return ocr.Comparison(n,pages[n-1],'hedef',1,1,0),''
    monkeypatch.setattr(search,'compare_page',fake)
    r,e=search.search_pages(path,['a','b'],1,2,'hedef')
    assert r is None and 'bütün sonuçlar reddedildi' in e
    assert not search.format_search(r,e)[1]


def test_local_action_does_not_modify_pdf_or_request_api(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);original=Path(path).read_bytes();loaded='--- Sayfa 1 ---\nka\uf0f5t'
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı'))
    monkeypatch.setattr(ocr.subprocess,'run',lambda *a,**k:subprocess.CompletedProcess([],0,'burada kayıt bulunur'.encode(),b''))
    r=execute_local_action(parse_local_action('OCR ara: 1 | kayıt'),loaded,1,app._physical_pdf_pages,pdf_path=path)
    assert r.pages==(1,) and '1 eşleşme' in r.text and 'OCR tahmindir' in r.text
    assert Path(path).read_bytes()==original and loaded.endswith('ka\uf0f5t')


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_gui_worker_and_cross_pdf_are_safe(tmp_path,monkeypatch):
    import threading,time
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        initial='--- Sayfa 1 ---\nka\uf0f5t';w.pdfs[path]={'text':initial,'name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        ids=[];ticks=[]
        def fake(p,pages,n):
            ids.append(threading.get_ident());time.sleep(.3)
            return ocr.Comparison(n,pages[n-1],'kayıt ve kadınlar',1,1,0),''
        monkeypatch.setattr(search,'compare_page',fake)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar sorulamaz'))
        w.after(100,lambda:ticks.append(len(w.history)));w.chat_box.insert('1.0','OCR ara: 1 | kayıt');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and ticks==[1]
        assert w.history[-1]['sources']==[1] and '1 eşleşme' in w.history[-1]['content']
        assert w.pdfs[path]['text']==initial
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR ara: 1 | kayıt');w._send()
        wait_for(w,lambda:len(w.history)==4,timeout=15)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_search_loaded_identity_before_ocr_and_unknown_warning(tmp_path,monkeypatch,identity):
    import hashlib
    path=create_pdf(tmp_path,2);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[]
    monkeypatch.setattr(search,'compare_page',lambda p,ps,n:(calls.append(n) or (ocr.Comparison(n,ps[n-1],'secret',1,1,0),'')))
    loaded={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    r,e=search.search_pages(path,['a','b'],1,2,'secret',loaded_pdf_sha256=loaded)
    out,src=search.format_search(r,e)
    if identity in ('match','unknown'):
        assert not e and calls==[1,2] and src==(1,2) and ('kimliği bilinmiyor' in out.lower())==(identity=='unknown')
    else:assert not r and 'yeniden açın' in e and not calls and not src and 'secret' not in out


@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_search_discards_all_results_when_changed_mid_ocr(tmp_path,monkeypatch,event):
    import hashlib,pdfchat_ocr_index as ix
    path=create_pdf(tmp_path,2);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stat=ix._stat(path);changed=[False];calls=[]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:stat);monkeypatch.setattr(search,'_stat',lambda p:stat)
    def fake(p,ps,n):
        calls.append(n)
        if n==2:
            changed[0]=True
            if event=='same-stat':
                with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'secret',1,1,0),''
    monkeypatch.setattr(search,'compare_page',fake)
    r,e=search.search_pages(path,['a','b'],1,2,'secret',loaded_pdf_sha256=sha,
         cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,src=search.format_search(r,e)
    assert calls==[1,2] and not r and not src and 'secret' not in out
    assert 'durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower()


@pytest.mark.parametrize('action',['OCR karşılaştır: 1','OCR ara: 1 | hedef'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_single_ocr_identity_and_final_snapshot(tmp_path,monkeypatch,action,state):
    import hashlib
    from test_local_actions import GUI,setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[]
    try:
        loaded='--- Sayfa 1 ---\nmetin';w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def fake(p,ps,n):calls.append(n);return ocr.Comparison(n,ps[n-1],'hedef',1,1,0),''
        monkeypatch.setattr(ocr,'compare_page',fake);monkeypatch.setattr(search,'compare_page',fake)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        module=ocr if 'karşılaştır' in action else search;name='compare_loaded_page' if module is ocr else 'search_pages';orig=getattr(module,name)
        if state=='snapshot':
            def change(*a,**kw):
                value=orig(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return value
            monkeypatch.setattr(module,name,change)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='unknown':assert 'kimliği bilinmiyor' in out.lower() and w.history[-1]['sources']==[1]
        elif state=='match':assert 'hedef' in out and w.history[-1]['sources']==[1]
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'hedef' not in out
        assert ('token tahmini güncellenmedi' in w.token_lbl.cget('text'))
    finally:w.destroy()


@pytest.mark.parametrize('action',['OCR karşılaştır: 1','OCR ara: 1 | hedef'])
def test_gui_ocr_replaced_record_before_worker_rejects_without_ocr(tmp_path,monkeypatch,action):
    import hashlib
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[]
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin','name':'test.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(ocr,'compare_page',lambda *a:(calls.append(1),''));monkeypatch.setattr(search,'compare_page',lambda *a:(calls.append(1),''))
        original=w._record_user_message_for_send
        def replaced(*a,**kw):
            result=original(*a,**kw)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        monkeypatch.setattr(w,'_record_user_message_for_send',replaced)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not calls and not w.history[-1]['sources']
    finally:w.destroy()


@pytest.mark.parametrize('action',['OCR karşılaştır: 1','OCR ara: 1 | hedef'])
def test_gui_stop_during_ocr_discards_result(tmp_path,monkeypatch,action):
    import hashlib,time
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin','name':'test.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def slow(p,ps,n):calls.append(n);time.sleep(.5);return ocr.Comparison(n,ps[n-1],'hedef secret',1,1,0),''
        monkeypatch.setattr(ocr,'compare_page',slow);monkeypatch.setattr(search,'compare_page',slow)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop_when_started():
            if calls:stopped.append(True);w.send_btn.invoke()
            else:w.after(20,stop_when_started)
        w.after(20,stop_when_started);w.chat_box.insert('1.0',action);w._send()
        wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert stopped and calls==[1] and 'durduruldu' in w.history[-1]['content'].lower()
        assert 'hedef secret' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_search_snapshot_error_prevents_ocr_and_partial(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);monkeypatch.setattr(search,'compare_page',lambda *a:pytest.fail('OCR'))
    r,e=search.search_pages(path,['a'],1,1,'x',snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


def test_search_cancel_after_successful_first_page_discards_it(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path,2);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stop=[False];calls=[]
    def fake(p,ps,n):calls.append(n);return ocr.Comparison(n,ps[n-1],'hedef',1,1,0),''
    def progress(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    monkeypatch.setattr(search,'compare_page',fake)
    r,e=search.search_pages(path,['a','b'],1,2,'hedef',loaded_pdf_sha256=sha,cancelled=lambda:stop[0],progress=progress)
    assert not r and calls==[1] and 'durduruldu' in e and not search.format_search(r,e)[1]
