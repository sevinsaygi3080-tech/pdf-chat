"""Document-wide, offline OCR quote search with bounded examples and coverage."""
import fcntl,os,socket,sqlite3,threading,time
from pathlib import Path
import pytest
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_quote_search as qs
import pdfchat_ocr_quote_audit as qa
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_compare import sample
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_strict_and_local_help():
    assert parse_local_action('OCR dizininde alıntı ara: bir alıntı | devam')==LocalAction('ocr_index_quote_search','bir alıntı | devam')
    assert parse_local_action('yerel OCR dizininde alıntı ara: parça')==LocalAction('ocr_index_quote_search','parça')
    for q in ('OCR dizininde alıntı ara','OCR dizininde alıntı ara:', 'OCR dizininde alıntı ara metin',
              'OCR dizininde alıntı ara: '+('a'*501),'OCR dizininde alıntı ara: a\nb',
              'OCR dizininde alıntı ara: a\u2028b','OCR dizininde alıntı ara:\nalıntı'):
        assert parse_local_action(q).kind=='ocr_index_quote_search_help'
    r=execute_local_action(LocalAction('ocr_index_quote_search_help'),'x',1,app._physical_pdf_pages)
    assert '1–500' in r.text and 'yeni OCR' in r.text and 'sohbet geçmişinde' in r.text
    assert parse_local_action('OCR dizininde ara: alıntı').kind=='ocr_index_search'
    assert parse_local_action('OCR alıntısını denetle: 1 | alıntı').kind=='ocr_index_quote'


def test_all_cached_pages_scanned_exact_whitespace_and_provenance(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Native']*4,['test A B test A B','test A\n  B','A-B','a b'])
    before=Path(path).read_bytes();db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'));dbbefore=db.read_bytes();old=pages.copy()
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:pytest.fail('PDF metin katmanı'))
    r,e=qs.search(path,pages,str(tmp_path),'A B');assert not e
    assert (r.total,r.indexed,r.empty,r.failed,r.pending,r.truncated)==(4,4,0,0,0,0)
    assert r.exact_hits==2 and r.flexible_hits==3 and r.exact_pages==1 and r.matching_pages==2
    assert r.matched_pages==(1,2) and [p.page for p in r.pages]==[1,2]
    assert r.pages[0].match_kind=='birebir' and r.pages[1].match_kind=='yalnız boşluk esnek'
    assert (r.pages[1].match.start,r.pages[1].match.end)==(5,10)
    out,src=qs.format_result(r,e)
    assert src==(1,2) and '0 API çağrısı' in out and 'PDF metin katmanı bu aramada incelenmez' in out
    assert 'eşleşme ocr, alıntı, atıf veya bağlam doğruluğu kanıtı değildir' in out.lower()
    assert 'sonraki normal isteğe' in out and '1–2' in out and 'karakterleri 5–10' in out
    assert before==Path(path).read_bytes() and dbbefore==db.read_bytes() and old==pages


def test_index_incomplete_and_truncated_are_not_reported_as_absence(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',20)
    path,pages=sample(tmp_path,monkeypatch,['Native']*4,['A'*40,'second','third','fourth'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=2')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=3")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=4")
    r,e=qs.search(path,pages,str(tmp_path),'not present');assert not e
    assert (r.indexed,r.empty,r.failed,r.pending,r.truncated)==(1,1,1,1,1)
    assert r.scanned_chars==20 and not r.matching_pages and not r.pages
    out,src=qs.format_result(r,e)
    assert not src and all(t in out for t in ('boş 1','hatalı/atlanan 1','işlenmemiş 1','kısaltılmış kayıt 1'))
    assert 'belgede yokluk kanıtı değildir' in out and 'yokluk çıkarılamaz' in out


def test_result_cap_does_not_stop_scan_and_all_page_numbers_are_available(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Native']*35,['same']*35)
    r,e=qs.search(path,pages,str(tmp_path),'same');assert not e
    assert r.matching_pages==35 and r.exact_hits==35 and r.flexible_hits==35 and len(r.pages)==20
    assert r.matched_pages==tuple(range(1,36)) and [x.page for x in r.pages]==list(range(1,21))
    out,src=qs.format_result(r,e)
    assert src==tuple(range(1,21)) and '1–35' in out and 'Gösterilmeyen eşleşen sayfa: 15' in out
    assert out.count('aday, kayıtlı OCR karakterleri')==20


def test_page_ranges_never_hide_or_invent_page_numbers():
    assert qs._page_ranges(())=='yok'
    assert qs._page_ranges((1,2,3,5,7,8,20))=='1–3, 5, 7–8, 20'
    assert qs._page_ranges((7,))=='7'


def test_no_cross_page_matching_and_overlaps(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*3,['first','second','aaaa'])
    r,e=qs.search(path,pages,str(tmp_path),'first second');assert not e and not r.matching_pages
    r,e=qs.search(path,pages,str(tmp_path),'aa');assert not e
    assert r.exact_hits==3 and r.flexible_hits==3 and r.matched_pages==(3,)


def test_untrusted_excerpt_safe_render_and_truncation(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',50)
    path,pages=sample(tmp_path,monkeypatch,['N'],['```\n| a | b |\n|---|---|\nX\t\u200e\u2028\x01'+('x'*50)])
    r,e=qs.search(path,pages,str(tmp_path),'a | b');assert not e and r.pages[0].truncated
    out,src=qs.format_result(r,e);assert src==(1,)
    assert out.count('\n```\n')==2 and '│ ```' in out and '│ | a | b |' in out
    assert all(t in out for t in ('[U+0009]','[U+200E]','[U+2028]','[U+0001]','OCR kaydı kısaltılmış'))


def test_failed_cache_no_lock_and_corrupted_cache_stop(tmp_path,monkeypatch):
    from test_ocr_compare import create_pdf
    absent=create_pdf(tmp_path);r,e=qs.search(absent,['x'],str(tmp_path),'x');assert not r and 'dizin' in e
    path,pages=sample(tmp_path,monkeypatch,['N'],['secret'])
    lockpath=next((tmp_path/'cache/ocr_indexes').glob('*.lock'));fd=os.open(lockpath,os.O_RDWR)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r,e=qs.search(path,pages,str(tmp_path),'secret');assert not r and 'başka bir OCR' in e
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET status='invalid' WHERE page=1")
    r,e=qs.search(path,pages,str(tmp_path),'secret');assert not r and e
    out,src=qs.format_result(r,e);assert not src and 'secret' not in out


def test_cancel_or_pdf_changed_no_partial_results(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['SECRET','SECRET'])
    r,e=qs.search(path,pages,str(tmp_path),'SECRET',cancelled=lambda:True);assert not r and 'durduruldu' in e
    stop=[False]
    def cancel_after_first(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    r,e=qs.search(path,pages,str(tmp_path),'SECRET',cancelled=lambda:stop[0],progress=cancel_after_first)
    assert not r and 'durduruldu' in e
    def mutate(msg):
        if 'yeniden kontrol' in msg:
            with open(path,'ab') as f:f.write(b' ')
    r,e=qs.search(path,pages,str(tmp_path),'SECRET',progress=mutate)
    assert not r and ('değişti' in e or 'doğrulanamadı' in e)
    out,src=qs.format_result(r,e);assert not src and 'SECRET' not in out and 'çevrimiçi istek yapılmadı' in out


def test_bad_query_and_unknown_pdf_boundaries_are_local(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR'])
    for q in ('',' '*2,'a'*501,'a\nb','a\x85b'):
        r,e=qs.search(path,pages,str(tmp_path),q);assert not r and 'alıntı' in e.lower()
    out=execute_local_action(LocalAction('ocr_index_quote_search','a'),'broken',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sayfa sınırları doğrulanamadı' in out.text


@GUI
def test_gui_offline_worker_no_key_and_cross_pdf(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['metin','metin']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];original=qs.search
        def checked(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(qs,'search',checked)
        w.chat_box.insert('1.0','OCR dizininde alıntı ara: metin');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert ids and ids[0]!=threading.get_ident() and w.history[-1]['sources']==[1,2]
        assert '0 API' in w.history[-1]['content'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizininde alıntı ara: metin');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@GUI
def test_gui_cancel_and_malformed_help_never_call_provider(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['metin']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=qs._search
        def slow(*a,**k):time.sleep(.4);return original(*a,**k)
        monkeypatch.setattr(qs,'_search',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizininde alıntı ara: metin');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','OCR dizininde alıntı ara:');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


@GUI
def test_gui_renderer_does_not_interpret_ocr_table_and_fence(tmp_path,monkeypatch):
    import customtkinter as ctk
    from test_render_geometry import assert_content_fits_without_large_blank
    path,pages=sample(tmp_path,monkeypatch,['N'],['```\n| A | B |\n|---|---|\n| 1 | 2 |\nson\u200e']);w=setup_app(monkeypatch)
    try:
        w.geometry('900x700');w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));w.chat_box.insert('1.0','OCR dizininde alıntı ara: A | B');w._send();wait_for(w,lambda:idle(w,2),timeout=20);w.update()
        def descendants(widget):
            for child in widget.winfo_children():yield child;yield from descendants(child)
        boxes=[x for x in descendants(w.msg_area._msg_widgets[-1]) if isinstance(x,ctk.CTkTextbox)];assert len(boxes)==1
        rendered=boxes[0]._textbox.get('1.0','end-1c')
        assert '│ ```' in rendered and '│ | A | B |' in rendered and '[U+200E]' in rendered
        assert_content_fits_without_large_blank(boxes[0])
    finally:w.destroy()


def test_large_pages_are_all_scanned_without_storing_whole_page_results(tmp_path,monkeypatch):
    # 12 pages, > 600k OCR characters; every selected occurrence lies near the end.
    texts=['x'*50_000+' end\n  marker '+str(i) for i in range(12)]
    path,pages=sample(tmp_path,monkeypatch,['N']*12,texts)
    r,e=qs.search(path,pages,str(tmp_path),'end marker');assert not e
    assert r.scanned_chars==sum(map(len,texts)) and r.matching_pages==12 and r.exact_hits==0 and r.flexible_hits==12
    assert r.matched_pages==tuple(range(1,13)) and all(p.match.start==50_001 for p in r.pages)
    assert all(len(p.match.excerpt)<200 for p in r.pages)


def test_quote_search_handles_no_indexed_ok_pages_without_fabricated_results(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['one','two'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages')
    r,e=qs.search(path,pages,str(tmp_path),'word');assert not e
    assert r.indexed==0 and r.pending==2 and r.scanned_chars==0 and r.matching_pages==0
    out,src=qs.format_result(r,e);assert not src and 'henüz işlenmemiş 2' in out and 'belgede yokluk kanıtı değildir' in out


@GUI
def test_gui_document_switch_keeps_results_on_original_history(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['metin']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-quote-search.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));gate=threading.Event();orig=qs._search
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(qs,'_search',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizininde alıntı ara: metin');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'kayıtlı OCR alıntı araması' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


def _single_quote(kind,path,pages,data,quote='target',**kw):
    import pdfchat_pdf_quote_search as ps
    return ps.search(path,pages,quote,**kw) if kind=='pdf' else qs.search(path,pages,str(data),quote,**kw)


def _single_format(kind,result,error):
    import pdfchat_pdf_quote_search as ps
    return ps.format_result(result,error) if kind=='pdf' else qs.format_result(result,error)


@pytest.mark.parametrize('kind',['pdf','ocr'])
@pytest.mark.parametrize('state',['match','mismatch','invalid','unknown'])
def test_single_source_quote_loaded_identity(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target PRIVATE'],['target PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    loaded={'match':sha,'mismatch':'0'*64,'invalid':'A'*64,'unknown':None}[state]
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=loaded);out,src=_single_format(kind,r,e)
    if state in ('mismatch','invalid'):
        assert r is None and not src and 'PRIVATE' not in out and 'yeniden açın' in out
    else:
        assert r is not None and not e and src==(1,) and ('yükleme kimliği bilinmiyor' in out.lower())==(state=='unknown')


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_new_valid_pdf_same_pages_and_own_index(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target OLD'],['target OLD']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    replacement=tmp_path/'new.pdf'
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((30,80),'target PRIVATE_NEW');doc.save(replacement)
    os.replace(replacement,path);new=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert new!=old
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'target PRIVATE_NEW',1,1,0),''))
    r,e=ix.build_index(path,pages,str(tmp_path));assert not e and r.count==1
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=old);out,src=_single_format(kind,r,e)
    assert r is None and not src and 'PRIVATE_NEW' not in out and 'yeniden açın' in out
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=new);assert r is not None and not e


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_invalid_sha_fails_before_hash(tmp_path,monkeypatch,kind):
    import pdfchat_pdf_quote_search as ps
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);module=ps if kind=='pdf' else qs
    monkeypatch.setattr(module,'identify_pdf',lambda *a,**kw:pytest.fail('hash başlatılmamalı'))
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256='F'*64)
    assert r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_snapshot_exceptions_or_during_scan(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:1/0);assert r is None and 'yeniden açın' in e
    changed=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg:changed[0]=True
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_mismatch_even_if_no_matching_quote(tmp_path,monkeypatch,kind):
    path,pages=sample(tmp_path,monkeypatch,['target'],['target'])
    r,e=_single_quote(kind,path,pages,tmp_path,quote='absent',loaded_pdf_sha256='0'*64)
    assert r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_reuses_two_existing_hashes(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_pdf_quote_search as ps
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[];original=ix.identify_pdf
    def tracked(*a,**kw):calls.append(1);return original(*a,**kw)
    monkeypatch.setattr(ps if kind=='pdf' else qs,'identify_pdf',tracked)
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=sha)
    assert r is not None and not e and len(calls)==2


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_local_action_record_changed_during_format(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_pdf_quote_search as ps
    path,pages=sample(tmp_path,monkeypatch,['target PRIVATE'],['target PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    module=ps if kind=='pdf' else qs;real=module.format_result
    def formatter(*a,**kw):changed[0]=True;return real(*a,**kw)
    monkeypatch.setattr(module,'format_result',formatter)
    action=parse_local_action(('PDF metninde alıntı ara: ' if kind=='pdf' else 'OCR dizininde alıntı ara: ')+'target')
    r=execute_local_action(action,structured(1),1,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path),loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not r.pages and 'PRIVATE' not in r.text and 'yeniden açın' in r.text


@GUI
@pytest.mark.parametrize('kind',['pdf','ocr'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','record-change'])
def test_gui_single_quote_identity_snapshot(tmp_path,monkeypatch,kind,state):
    import hashlib,pdfchat_pdf_quote_search as ps
    path,pages=sample(tmp_path,monkeypatch,['target PRIVATE'],['target PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'test.pdf','pages':1,'loaded_pdf_sha256':'0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        module=ps if kind=='pdf' else qs;original=module.search
        def mutate(*a,**kw):
            result=original(*a,**kw)
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        monkeypatch.setattr(module,'search',mutate)
        w.chat_box.insert('1.0',('PDF metninde alıntı ara: ' if kind=='pdf' else 'OCR dizininde alıntı ara: ')+'target')
        w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]
        if state in ('mismatch','record-change'):
            assert not out['sources'] and 'yeniden açın' in out['content'] and 'PRIVATE' not in out['content']
        else:
            assert out['sources']==[1] and ('yükleme kimliği bilinmiyor' in out['content'].lower())==(state=='unknown')
    finally:w.destroy()


@pytest.mark.parametrize('kind',['pdf','ocr'])
def test_single_quote_rejects_simulated_identical_stat_content_change(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_pdf_quote_search as ps
    path,pages=sample(tmp_path,monkeypatch,['target 12'],['target 34']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    frozen=ocr._stat(path);monkeypatch.setattr(ix,'_stat',lambda _:frozen);monkeypatch.setattr(ps if kind=='pdf' else qs,'_stat',lambda _:frozen)
    changed=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg and not changed[0]:
            data=Path(path).read_bytes();assert data.startswith(b'%PDF-1.')
            data=data[:7]+(b'6' if data[7:8]!=b'6' else b'7')+data[8:];Path(path).write_bytes(data);changed[0]=True
    r,e=_single_quote(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,progress=progress)
    assert changed[0] and r is None and 'değişti' in e


def test_single_ocr_wrong_loaded_identity_precedes_index_missing(tmp_path,monkeypatch):
    from test_pdf_quote_search import native_pdf
    path,pages=native_pdf(tmp_path,['target'])
    r,e=qs.search(path,pages,str(tmp_path),'target',loaded_pdf_sha256='0'*64)
    assert r is None and 'yeniden açın' in e and 'dizini bulunamadı' not in e
