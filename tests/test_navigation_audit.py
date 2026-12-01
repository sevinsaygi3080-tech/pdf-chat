"""Contents evidence must never infer physical targets from printed numbers."""
import os
import fitz
import pytest
import pdf_chat_app_v44 as app
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
import pdfchat_navigation_audit as nav


def make_pdf(tmp_path):
    path=tmp_path/'navigation.pdf';d=fitz.open();p=d.new_page(width=400,height=400)
    p.insert_text((40,40),'Contents',fontsize=12)
    p.insert_text((40,70),'Introduction ....... 9',fontsize=12)
    d.new_page(width=400,height=400).insert_text((40,80),'Introduction body',fontsize=12)
    d.set_toc([[1,'Introduction',2]])
    p=d[0]
    p.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(40,55,200,75),'page':1,'to':fitz.Point(40,80)})
    p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(40,100,100,120),'uri':'https://example.com/private'})
    d.save(path);d.close();return str(path)


def test_exact_commands_and_non_commands():
    assert parse_local_action('içindekiler adayları')==LocalAction('navigation_contents')
    assert parse_local_action('yerel pdf iç bağlantıları listele')==LocalAction('navigation_links')
    for text in ('içindekileri yorumla','içindekiler adayları nedir?', 'pdf iç bağlantılarını açıkla'):
        assert parse_local_action(text) is None


def test_printed_numbers_stay_literal_and_pdf_link_separate(tmp_path):
    path=make_pdf(tmp_path);r,error=nav.scan_navigation(path,2)
    assert not error and r.total==2 and len(r.contents)==1
    assert 'Introduction ....... 9' in r.contents[0].lines
    assert len(r.links)==1 and (r.links[0].page,r.links[0].target)==(1,2)
    assert len(r.outlines)==1 and r.outlines[0].target==2
    out,sources=nav.format_navigation(r)
    assert 'Introduction ....... 9' in out and 'PDF hedefi fiziksel sayfa 2' in out
    assert 'fiziksel PDF sırası veya PDF etiketi olarak yorumlanmaz' in out
    assert 'https://example.com' not in out and sources==(1,2)


def test_sources_ambiguous_unresolved_not_invented():
    r=nav.Navigation(3,(nav.ContentsPage(1,'Contents',('Question ...... 2',)),),
        (nav.Link(1,None,'Question','adlandırılmış'),),
        (nav.Outline(1,'Question',None),),(),(),False,0,0)
    out,sources=nav.format_navigation(r)
    assert 'hedef fiziksel sayfa çözülemedi' in out and sources==(1,)
    assert 'fiziksel sayfa 2' not in out


def test_no_header_no_outline_does_not_invent_toc(tmp_path):
    path=tmp_path/'none.pdf';d=fitz.open();d.new_page().insert_text((50,50),'Ordinary text 4 and 5.');d.save(path);d.close()
    r,e=nav.scan_navigation(str(path),1)
    assert not e and not r.contents and not r.outlines and not r.links
    out,sources=nav.format_navigation(r)
    assert 'Aday yokluğu' in out and not sources


def test_no_pdf_mismatch_and_changed_file(tmp_path,monkeypatch):
    path=make_pdf(tmp_path)
    assert 'uyuşmuyor' in nav.scan_navigation(path,3)[1]
    assert 'erişilemiyor' in nav.scan_navigation(path+'missing')[1]
    import pdfchat_page_numbering as numbering
    keys=iter([(1,2,3),(1,2,4)])
    monkeypatch.setattr(numbering,'_stat_key',lambda _:next(keys))
    result,error=nav.scan_navigation(path,2)
    assert result is None and 'değişti' in error


def test_caps_disclosed_not_false_total(tmp_path,monkeypatch):
    path=make_pdf(tmp_path);monkeypatch.setattr(nav,'_MAX_STORED',0)
    r,e=nav.scan_navigation(path,2)
    assert not e and r.overflow>=3
    out,_=nav.format_navigation(r)
    assert 'saklanamadı' in out


def test_execute_local_without_network(tmp_path,monkeypatch):
    path=make_pdf(tmp_path)
    monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API kullanılmamalı'))
    result=execute_local_action(LocalAction('navigation_contents'),'dummy',2,app._physical_pdf_pages,pdf_path=path)
    assert '0 API çağrısı' in result.text and result.pages==(1,2)
    assert 'sayfa sayısı bilinmiyor' in execute_local_action(LocalAction('navigation_links'),'dummy',0,app._physical_pdf_pages,pdf_path=path).text


@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
@pytest.mark.parametrize('mode',['contents','links'])
def test_navigation_loaded_identity_before_contents_or_links(tmp_path,monkeypatch,state,mode):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[];old=fitz.Page.get_text
    def scanned(*a,**k):calls.append(1);return old(*a,**k)
    monkeypatch.setattr(fitz.Page,'get_text',scanned)
    digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state]
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=digest)
    out,sources=nav.format_navigation(r,e,mode)
    if state in ('match','unknown'):
        assert not e and calls and sources==(1,2) and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
    else:assert not r and 'yeniden açın' in e and not calls and not sources and 'Introduction' not in out


@pytest.mark.parametrize('phase',['outline','page','final'])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_navigation_changed_or_cancelled_discards_all(tmp_path,monkeypatch,phase,event):
    import hashlib,pdfchat_ocr_index as ix,pdfchat_page_numbering as pn
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();st=ix._stat(path);changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if ((phase=='outline' and 'yer imleri okunuyor' in msg) or
            (phase=='page' and 'fiziksel sayfa 2/' in msg) or
            (phase=='final' and 'sonrasında yeniden doğrulanıyor' in msg)):
            changed[0]=True
            if event=='same-stat':
                with open(path,'ab') as f:f.write(b' ')
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=sha,progress=progress,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,sources=nav.format_navigation(r,e)
    assert changed[0] and not r and not sources and 'Introduction' not in out
    assert ('durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower())


def test_navigation_changed_file_refused_before_scan(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path,'ab') as f:f.write(b' ')
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:pytest.fail('PDF metni okunmamalı'))
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e


def test_navigation_snapshot_exception_before_hash(tmp_path,monkeypatch):
    path=make_pdf(tmp_path);monkeypatch.setattr(nav,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    r,e=nav.scan_navigation(path,2,snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


@pytest.mark.parametrize('command',['içindekiler adayları','pdf iç bağlantıları'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_navigation_loaded_identity_and_snapshot(tmp_path,monkeypatch,command,state):
    import hashlib
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        loaded='--- Sayfa 1 ---\nContents\f--- Sayfa 2 ---\nBody'
        w.pdfs[path]={'text':loaded,'name':'test.pdf','pages':2,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=nav.scan_navigation
        if state=='snapshot':
            def change(*a,**kw):
                value=original(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return value
            monkeypatch.setattr(nav,'scan_navigation',change)
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'Introduction' in out and w.history[-1]['sources']==[1,2] and 'kimliği bilinmiyor' not in out.lower()
        elif state=='unknown':assert 'kimliği bilinmiyor' in out.lower() and w.history[-1]['sources']==[1,2]
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'Introduction' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_navigation_snapshot_change_during_outline_not_swallowed(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];orig=fitz.Document.get_toc
    def toc(doc,*a,**k):
        result=orig(doc,*a,**k);changed[0]=True;return result
    monkeypatch.setattr(fitz.Document,'get_toc',toc)
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert changed[0] and not r and 'yeniden açın' in e and not nav.format_navigation(r,e)[1]


def test_navigation_snapshot_change_during_link_extraction_not_skipped(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];orig=fitz.Page.get_links
    def links(page,*a,**k):
        result=orig(page,*a,**k)
        if page.number==0:changed[0]=True
        return result
    monkeypatch.setattr(fitz.Page,'get_links',links)
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert changed[0] and not r and 'yeniden açın' in e and not nav.format_navigation(r,e)[1]


def test_navigation_cancel_after_final_hash_discards_result(tmp_path,monkeypatch):
    import hashlib
    from pathlib import Path
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();flag=[False];calls=[];orig=nav._hash_file
    def hashed(*a,**k):
        value=orig(*a,**k);calls.append(1)
        if len(calls)==2:flag[0]=True
        return value
    monkeypatch.setattr(nav,'_hash_file',hashed)
    r,e=nav.scan_navigation(path,2,loaded_pdf_sha256=sha,cancelled=lambda:flag[0])
    assert calls==[1,1] and not r and 'durduruldu' in e and not nav.format_navigation(r,e)[1]


@pytest.mark.parametrize('command',['içindekiler adayları','pdf iç bağlantıları'])
def test_gui_navigation_snapshot_replaced_before_worker(tmp_path,monkeypatch,command):
    import hashlib
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nContents\f--- Sayfa 2 ---\nBody','name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=w._record_user_message_for_send
        def replace_record(*a,**k):
            result=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        monkeypatch.setattr(w,'_record_user_message_for_send',replace_record);monkeypatch.setattr(nav,'_hash_file',lambda *a,**k:pytest.fail('hash'))
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


@pytest.mark.parametrize('command',['içindekiler adayları','pdf iç bağlantıları'])
def test_gui_navigation_stop_during_page_discards_partial(tmp_path,monkeypatch,command):
    import hashlib,time
    from pathlib import Path
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=make_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nContents\f--- Sayfa 2 ---\nBody','name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=fitz.Page.get_text
        def slow(page,*a,**k):calls.append(page.number);time.sleep(.4);return old(page,*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop_when_started():
            if calls:stopped.append(True);w.send_btn.invoke()
            else:w.after(20,stop_when_started)
        w.after(20,stop_when_started);w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'].lower() and 'Introduction' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_adlandirilmis_hedef_cozucu():
    # aday 10: LINK_NAMED 'page' anahtarı çoğu zaman yoktur; ad tablosundan çözülür.
    assert nav._adli_hedef_coz({'kind': 1, 'nameddest': 'b1'}, {'b1': {'page': 3}}) == 3
    assert nav._adli_hedef_coz({'kind': 1, 'nameddest': 'yok'}, {'b1': {'page': 3}}) is None
    assert nav._adli_hedef_coz({'kind': 1, 'page': 5}, {}) == 5


def test_outline_kayma_sayaci_bildirilir():
    r = nav.Navigation(3, (nav.ContentsPage(1, 'Contents', ('Question ...... 2',)),),
                       (nav.Link(1, None, 'Question', 'adlandırılmış'),),
                       (nav.Outline(1, 'Question', None),), (), (), False, 0, 0,
                       outline_kayma=2)
    out, _ = nav.format_navigation(r)
    assert 'tutuşmuyor' in out
