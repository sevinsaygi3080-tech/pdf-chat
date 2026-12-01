"""Conservative literal cross-reference candidates; no reconstruction or API."""
import fitz
import pytest
import pdf_chat_app_v44 as app
import pdfchat_crossrefs as cr
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action


def test_commands_and_ordinary_questions():
    assert parse_local_action('şekil ve tablo göndermeleri')==LocalAction('crossrefs')
    assert parse_local_action('yerel gönderme ara: Şekil 1-3a')==LocalAction('crossrefs','Şekil 1-3a')
    assert parse_local_action('gönderme ara: Fig. 1.1')==LocalAction('crossrefs','Fig. 1.1')
    for bad in ('gönderme ara:', 'gönderme ara: Şekil 1-3a özetle', 'gönderme ara: 22', 'gönderme ara: xxx'):
        assert parse_local_action(bad)==LocalAction('crossrefs_help')
    for q in ('şekil 1-1 ne gösteriyor?', 'şekil ve tablo göndermeleri nedir?', 'bu şekli yorumla'):
        assert parse_local_action(q) is None


def test_exact_numbers_and_aliases():
    assert cr.parse_query('Fig. 1.2')==cr.parse_query('Figure 1.2')==('figure','1.2')
    assert cr.parse_query('ŞEKİL 1-3A')==('şekil','1-3a')
    assert cr.parse_query('Şekil 1-3a')!=cr.parse_query('Şekil 1-3b')
    assert cr.parse_query('Table 1.2')!=cr.parse_query('Table 1-2')
    assert cr.parse_query('Table 1.20')!=cr.parse_query('Table 1.2')
    assert cr.parse_query('Table 1.2a')!=cr.parse_query('Table 1.2')
    assert cr.parse_query('Tablo 1E1.2') is None
    assert cr.parse_query('Table 1.2.3.4.5.6') is None
    assert cr.parse_query('Table 1.2\nextra') is None


def test_line_scanner_skips_leaders_and_preserves_different_numbers():
    raw=('Figure 1.2. A clean test caption.\n'
         'See Fig. 1.2 and Fig. 1.20 and Fig. 1.2a and Fig. 1-2.\n'
         'Figure 1.2. Chart list ................. 3\n'
         'The reference Table 1.2de is not a match.\n')
    caps,refs,leaders=cr._scan_page(raw,1,None)
    assert len(caps)==1 and caps[0].key==('figure','1.2')
    assert [h.key for h in refs]==[('figure','1.2'),('figure','1.20'),('figure','1.2a'),('figure','1-2')]
    assert leaders==1


def test_separate_ambiguous_caption_candidates_never_link():
    pages=['See Fig. 1.2 in discussion.','Figure 1.2. One possible title.','Figure 1.2. Another possible title.']
    all_caps=[];all_refs=[]
    for i,page in enumerate(pages,1):
        a,b,_=cr._scan_page(page,i,None);all_caps+=a;all_refs+=b
    r=cr.CrossReferences(3,tuple(all_caps),tuple(all_refs),(),0,0,0,0)
    out,sources=cr.format_crossrefs(r)
    assert out.count('birden fazla etiket adayı var; geçişler bağlanmadı')==2
    assert 'Eşleştirilmemiş metin geçişi adayı: 1' in out
    assert 'Aynı tür ve numarada metin geçiş adayları:' not in out and sources==(1,2,3)


def test_caption_overflow_and_skips_suppress_uniqueness():
    caps,_,_=cr._scan_page('Figure 1.2. One possible title.',2,None)
    _,refs,_=cr._scan_page('See Fig. 1.2 in discussion.',1,None)
    for skipped,overflow in [((3,),0),((),1)]:
        r=cr.CrossReferences(3,tuple(caps),tuple(refs),skipped,overflow,0,0,0)
        out,_=cr.format_crossrefs(r)
        assert 'tekillik varsayılmadı' in out and 'geçişler bağlanmadı' in out
        assert 'Eşleştirilmemiş metin geçişi adayı: 1' in out


def make_pdf(tmp_path,duplicate=False):
    p=tmp_path/'crossref.pdf';d=fitz.open();a=d.new_page(width=450,height=400)
    a.insert_text((35,50),'See Fig. 1.2 and Fig. 1.20 for the comparison.',fontsize=10)
    b=d.new_page(width=450,height=400);b.insert_text((35,60),'Figure 1.2. The sample diagram.',fontsize=10)
    if duplicate:
        c=d.new_page(width=450,height=400);c.insert_text((35,50),'Figure 1.2. Duplicate caption.',fontsize=10)
    d.save(p);d.close();return str(p)


def test_real_synthetic_pdf_no_file_change_and_filter(tmp_path,monkeypatch):
    path=make_pdf(tmp_path);before=open(path,'rb').read()
    query=cr.parse_query('Figure 1.2');r,e=cr.scan_pdf(path,2,query)
    assert not e and len(r.captions)==len(r.references)==1
    assert r.captions[0].page==2 and r.references[0].page==1 and not r.skipped
    out,source=cr.format_crossrefs(r,query_text='Figure 1.2')
    assert 'aynı belge bölümü ve içerik doğrulanmadı' in out and source==(1,2)
    assert open(path,'rb').read()==before
    monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API kullanılmamalı'))
    result=execute_local_action(LocalAction('crossrefs','Figure 1.2'),'dummy',2,app._physical_pdf_pages,pdf_path=path)
    assert '0 API çağrısı' in result.text and result.pages==(1,2)
    assert 'Etiket biçimi tanınmadı' in execute_local_action(LocalAction('crossrefs','bad'),'dummy',2,app._physical_pdf_pages,pdf_path=path).text


def test_actual_pdf_duplicate_and_missing_caption(tmp_path):
    path=make_pdf(tmp_path,True);r,e=cr.scan_pdf(path,3,cr.parse_query('Figure 1.2'))
    assert not e and len(r.captions)==2 and len(r.references)==1
    assert 'geçişler bağlanmadı' in cr.format_crossrefs(r)[0]
    r,e=cr.scan_pdf(path,3,cr.parse_query('Figure 1.20'))
    assert not e and not r.captions and len(r.references)==1


def test_per_page_hit_cap_and_blank_page_disclose(tmp_path,monkeypatch):
    path=make_pdf(tmp_path);monkeypatch.setattr(cr,'_MAX_PAGE_HITS',1)
    r,e=cr.scan_pdf(path,2)
    assert not e and r.skipped==(1,)
    assert not r.references and r.captions
    out,_=cr.format_crossrefs(r)
    assert 'tekillik varsayılmadı' in out


def test_file_error_count_mismatch_and_stat_changes(tmp_path,monkeypatch):
    path=make_pdf(tmp_path)
    assert 'erişilemiyor' in cr.scan_pdf(path+'-no')[1]
    assert 'uyuşmuyor' in cr.scan_pdf(path,3)[1]
    import pdfchat_page_numbering as n
    keys=iter([(1,2),(1,3)]);monkeypatch.setattr(n,'_stat_key',lambda _:next(keys))
    r,error=cr.scan_pdf(path,2)
    assert r is None and 'değişti' in error


def test_actual_caption_cap_disables_false_uniqueness(tmp_path,monkeypatch):
    path=make_pdf(tmp_path,True);monkeypatch.setattr(cr,'_MAX_ITEMS',1)
    r,e=cr.scan_pdf(path,3,cr.parse_query('Figure 1.2'))
    assert not e and len(r.captions)==1 and r.overflow_caption==1
    out,_=cr.format_crossrefs(r)
    assert 'tekillik varsayılmadı' in out and 'geçişler bağlanmadı' in out


def test_query_leader_count_respects_exact_filter():
    page='Figure 1.2. A title ............. 2\nFigure 1.20. A title .......... 3\n'
    a,b,count=cr._scan_page(page,1,cr.parse_query('Fig. 1.2'))
    assert not a and not b and count==1


def test_all_kinds_and_turkish_spelling_remain_separate():
    assert cr.parse_query('Şekil 1.2') != cr.parse_query('Sekil 1.2')
    assert cr.parse_query('Tablo 1.2') != cr.parse_query('Table 1.2')
    assert cr.parse_query('Chart 1.2') != cr.parse_query('Figure 1.2')
    assert cr.parse_query('Şekil 1-3') != cr.parse_query('Şekil 1-3a')


@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
@pytest.mark.parametrize('selection',['all','filtered'])
def test_crossrefs_loaded_identity_before_scan(tmp_path,monkeypatch,state,selection):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[];old=fitz.Page.get_text
    def scanned(*a,**k):calls.append(1);return old(*a,**k)
    monkeypatch.setattr(fitz.Page,'get_text',scanned)
    digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state];query=cr.parse_query('Figure 1.2') if selection=='filtered' else None
    r,e=cr.scan_pdf(path,2,query,loaded_pdf_sha256=digest)
    out,sources=cr.format_crossrefs(r,e)
    if state in ('match','unknown'):
        assert not e and calls and sources==(1,2) and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
    else:assert not r and 'yeniden açın' in e and not calls and not sources and 'sample diagram' not in out


@pytest.mark.parametrize('phase',['page','final'])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_crossrefs_change_or_cancel_discards_whole_report(tmp_path,monkeypatch,phase,event):
    import hashlib,pdfchat_ocr_index as ix,pdfchat_page_numbering as pn
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();st=ix._stat(path);changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if (phase=='page' and 'fiziksel sayfa 2/' in msg) or (phase=='final' and 'sonrasında yeniden doğrulanıyor' in msg):
            changed[0]=True
            if event=='same-stat':
                with open(path,'ab') as f:f.write(b' ')
    r,e=cr.scan_pdf(path,2,loaded_pdf_sha256=sha,progress=progress,
                    cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,sources=cr.format_crossrefs(r,e)
    assert changed[0] and not r and not sources and 'sample diagram' not in out
    assert ('durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower())


def test_crossrefs_changed_file_rejected_before_text_read(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path,'ab') as f:f.write(b' ')
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:pytest.fail('metin okunmamalı'))
    r,e=cr.scan_pdf(path,2,loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e


def test_crossrefs_snapshot_exception_before_hash(tmp_path,monkeypatch):
    path=make_pdf(tmp_path);monkeypatch.setattr(cr,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    r,e=cr.scan_pdf(path,2,snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


@pytest.mark.parametrize('command',['şekil ve tablo göndermeleri','gönderme ara: Figure 1.2'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_crossrefs_identity_and_snapshot(tmp_path,monkeypatch,command,state):
    import os,hashlib
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        loaded='--- Sayfa 1 ---\nReference\f--- Sayfa 2 ---\nCaption'
        w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':2,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        orig=cr.scan_pdf
        if state=='snapshot':
            def changed(*a,**k):
                value=orig(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return value
            monkeypatch.setattr(cr,'scan_pdf',changed)
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'sample diagram' in out and w.history[-1]['sources']==[1,2] and 'kimliği bilinmiyor' not in out.lower()
        elif state=='unknown':assert 'kimliği bilinmiyor' in out.lower() and w.history[-1]['sources']==[1,2]
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'sample diagram' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_crossrefs_line_scan_checks_periodically_and_aborts():
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):cr._scan_page(('See Figure 1.2.\n'*130),1,None,check=check)
    assert len(calls)==2


def test_crossrefs_snapshot_failure_inside_page_is_not_marked_skipped(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];original=cr._scan_page
    def scan(*a,**k):changed[0]=True;return original(*a,**k)
    monkeypatch.setattr(cr,'_scan_page',scan)
    r,e=cr.scan_pdf(path,2,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert changed[0] and not r and 'yeniden açın' in e and not cr.format_crossrefs(r,e)[1]


def test_crossrefs_snapshot_change_during_text_extraction_is_terminal(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];orig=fitz.Page.get_text
    def text(page,*a,**k):
        value=orig(page,*a,**k);changed[0]=True;return value
    monkeypatch.setattr(fitz.Page,'get_text',text)
    r,e=cr.scan_pdf(path,2,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert changed[0] and not r and 'yeniden açın' in e and not cr.format_crossrefs(r,e)[1]


def test_crossrefs_cancel_after_final_hash_discards(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();flag=[False];calls=[];orig=cr._hash_file
    def hashed(*a,**k):
        value=orig(*a,**k);calls.append(1)
        if len(calls)==2:flag[0]=True
        return value
    monkeypatch.setattr(cr,'_hash_file',hashed)
    r,e=cr.scan_pdf(path,2,loaded_pdf_sha256=sha,cancelled=lambda:flag[0])
    assert calls==[1,1] and not r and 'durduruldu' in e and not cr.format_crossrefs(r,e)[1]


@pytest.mark.parametrize('command',['şekil ve tablo göndermeleri','gönderme ara: Figure 1.2'])
def test_gui_crossrefs_record_replaced_before_worker(tmp_path,monkeypatch,command):
    import os,hashlib
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nreference\f--- Sayfa 2 ---\ncaption','name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        orig=w._record_user_message_for_send
        def replaced(*a,**kw):
            out=orig(*a,**kw)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return out
        monkeypatch.setattr(w,'_record_user_message_for_send',replaced);monkeypatch.setattr(cr,'_hash_file',lambda *a,**k:pytest.fail('hash'))
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


@pytest.mark.parametrize('command',['şekil ve tablo göndermeleri','gönderme ara: Figure 1.2'])
def test_gui_crossrefs_stop_during_page_discards_partial(tmp_path,monkeypatch,command):
    import os,hashlib,time
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nreference\f--- Sayfa 2 ---\ncaption','name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=fitz.Page.get_text
        def slow(page,*a,**k):calls.append(page.number);time.sleep(.4);return old(page,*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop_when_started():
            if calls:stopped.append(True);w.send_btn.invoke()
            else:w.after(20,stop_when_started)
        w.after(20,stop_when_started);w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'].lower() and 'sample diagram' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()
