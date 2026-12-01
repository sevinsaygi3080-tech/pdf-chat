"""Quote checks are local, exact/space-only candidates with physical provenance."""
from pathlib import Path
import hashlib,socket,sqlite3,threading,time
import pytest
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_quote_audit as qa
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_compare import sample
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_and_bad_forms_stay_local():
    assert parse_local_action('OCR alıntısını denetle: 22 | alıntı')==LocalAction('ocr_index_quote','22-22|alıntı')
    assert parse_local_action('yerel OCR alıntısını denetle: 22–24 | alıntı | devam')==LocalAction('ocr_index_quote','22-24|alıntı | devam')
    for q in ('OCR alıntısını denetle','OCR alıntısını denetle:', 'OCR alıntısını denetle 1 | a',
              'OCR alıntısını denetle: x | alıntı','OCR alıntısını denetle: 1 |',
              'OCR alıntısını denetle: 1 | '+('a'*501),'OCR alıntısını denetle: 1 | a\nb',
              'OCR alıntısını denetle: 1 | a\u2028b','OCR alıntısını denetle: 1 | a\x85b',
              'OCR alıntısını denetle: 1 |\nalıntı'):
        assert parse_local_action(q).kind=='ocr_index_quote_help'
    out=execute_local_action(LocalAction('ocr_index_quote_help'),'x',1,app._physical_pdf_pages)
    assert 'yeni OCR' in out.text and 'çevrimiçi istek yapılmaz' in out.text and 'sohbet geçmişinde' in out.text


def test_literal_and_whitespace_only_counts_with_exact_offsets():
    text='A  B\nA\tB A B a b A-B ß ss  İ I'
    s=qa._search(text,'A B')
    assert s.exact_count==1 and s.flexible_count==3
    assert [(x.start,x.end) for x in s.flexible]==[(0,4),(5,8),(9,12)]
    assert all(' '.join(text[x.start:x.end].split())=='A B' for x in s.flexible)
    assert qa._search(text,'a b').exact_count==1
    assert qa._search('ß','ss').flexible_count==0
    assert qa._search('İ','I').flexible_count==0
    assert qa._search('A-B','A B').flexible_count==0
    assert qa._search('aaaa','aa').exact_count==3  # overlapping occurrences


def test_no_cross_page_match(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['alpha','beta'],['alpha','beta'])
    r,e=qa.audit(path,pages,str(tmp_path),1,2,'alpha beta')
    assert not e and all(not p.ocr.flexible_count and not p.native.flexible_count for p in r.pages)
    out,sources=qa.format_result(r,e);assert not sources and 'sayfalar birleştirilmez' in out


def test_separate_ocr_and_native_and_no_network_or_modification(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 10.5 here','Page 2 text'],['Value 10,5 here','Page 2 text'])
    before=Path(path).read_bytes();db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'));dbbefore=db.read_bytes();loaded=pages.copy()
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=qa.audit(path,pages,str(tmp_path),1,2,'10,5');assert not e
    assert r.pages[0].ocr.exact_count==1 and r.pages[0].native.exact_count==0 and not r.pages[1].ocr.exact_count
    out,sources=qa.format_result(r,e)
    assert sources==(1,) and 'Kayıtlı OCR' in out and 'PDF metin katmanı' in out and '0 API' in out
    assert 'doğruluk' in out and 'tablo ilişkisi doğrulaması değildir' in out and 'PDF görselini kontrol edin' in out
    assert 'kaydedilebilir' in out and 'sonraki normal isteğe' in out
    assert Path(path).read_bytes()==before and db.read_bytes()==dbbefore and pages==loaded


def test_missing_failed_empty_are_unknown_not_negative(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['value','value','value'],['OCR','OCR','OCR'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=1')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=2")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=3")
    r,e=qa.audit(path,pages,str(tmp_path),1,3,'value');assert not e
    assert all(p.ocr is None and p.native.exact_count==1 for p in r.pages)
    out,src=qa.format_result(r,e);assert src==(1,2,3)
    assert all(s in out for s in ('henüz işlenmemiş','OCR metin üretmemiş','OCR hatalı/atlanan'))
    assert out.count('arama yapılmadı, yokluk çıkarılamaz')==3


def test_pdf_text_read_failure_and_blank_do_not_claim_absence(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['value','value'],['OCR','OCR']);original=fitz.Page.get_text
    def fail_or_blank(page,*a,**kw):
        if page.number==0:raise RuntimeError('fail')
        return ''
    monkeypatch.setattr(fitz.Page,'get_text',fail_or_blank)
    r,e=qa.audit(path,pages,str(tmp_path),1,2,'value');assert not e
    out,_=qa.format_result(r,e)
    assert 'PDF metin katmanı okunamadı' in out and 'PDF metin katmanı boş' in out and out.count('yokluk çıkarılamaz')==2


def test_truncated_ocr_and_native_must_be_disclosed(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',20);monkeypatch.setattr(qa,'MAX_NATIVE_CHARS',8)
    path,pages=sample(tmp_path,monkeypatch,['Value not inside scanned initial text'],['OCR not inside scanned initial text'])
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'inside');assert not e
    assert r.pages[0].ocr.truncated and r.pages[0].native.truncated
    out,_=qa.format_result(r,e);assert out.count('kapsam eksik')==2 and 'yokluk sonucuna varılmaz' in out


def test_display_untrusted_content_no_markdown_escape():
    text='```\n| A | B |\n|---|---|\n|1|2|\nX\t\u200e\u2028\x01'
    search=qa._search(text,'A | B')
    p=qa.PageAudit(7,'ok',search,None,True)
    out,src=qa.format_result(qa.Audit(7,7,8,'test',(p,)),'')
    assert src==(7,) and out.count('\n```\n')==2 and '│ ```' in out and '│ | A | B |' in out
    assert all(x in out for x in ('[U+0009]','[U+200E]','[U+2028]','[U+0001]'))
    assert text=='```\n| A | B |\n|---|---|\n|1|2|\nX\t\u200e\u2028\x01'


def test_at_most_three_examples_but_all_overlapping_hits_counted():
    s=qa._search('a'*10000,'aa');assert s.exact_count==9999 and s.flexible_count==9999 and len(s.exact)==3
    p=qa.PageAudit(1,'ok',s,None,True);out,_=qa.format_result(qa.Audit(1,1,1,'test',(p,)),'')
    assert 'birebir 9999, boşluk esnek 9999' in out and 'Yalnız ilk 3 aday gösterildi' in out


def test_errors_cancellation_pdf_change_and_invalid_scope(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['value'],['SECRET'])
    for first,last,quote in [(0,1,'a'),(1,2,'a'),(1,1,''),(1,1,'a'*501),(1,1,'x\ny')]:
        assert qa.audit(path,pages,str(tmp_path),first,last,quote)[0] is None
    assert qa.audit(path,['x']*4,str(tmp_path),1,4,'a')[0] is None
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'a',cancelled=lambda:True);assert not r and 'durduruldu' in e
    def mutate(msg):
        if 'yeniden kontrol' in msg:
            with open(path,'ab') as f:f.write(b' ')
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'a',progress=mutate)
    assert not r and ('değişti' in e or 'doğrulanamadı' in e)
    out,src=qa.format_result(r,e);assert 'SECRET' not in out and not src and 'çevrimiçi istek yapılmadı' in out


def test_cancel_during_pdf_text_analysis_discards_partial(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['value'],['OCR']);original=qa._search
    def cancel_native(text,quote,truncated=False,cancelled=lambda:False):
        if text.startswith('value'):raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        return original(text,quote,truncated,cancelled)
    monkeypatch.setattr(qa,'_search',cancel_native)
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'value');assert not r and 'durduruldu' in e


def test_no_cache_or_unknown_page_structure_is_safe(tmp_path,monkeypatch):
    from test_ocr_compare import create_pdf
    path=create_pdf(tmp_path);r,e=qa.audit(path,['x'],str(tmp_path),1,1,'value')
    assert not r and ('dizin' in e or 'OCR' in e)
    out=execute_local_action(LocalAction('ocr_index_quote','1-1|a'),'broken',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sayfa sınırları doğrulanamadı' in out.text


@GUI
def test_gui_local_no_key_off_main_thread_and_cross_pdf(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Native text 123'],['OCR text 123']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        calls=[];orig=qa.audit
        def audit(*a,**k):calls.append(threading.get_ident());return orig(*a,**k)
        monkeypatch.setattr(qa,'audit',audit)
        w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | text 123');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert calls and calls[0]!=threading.get_ident() and w.history[-1]['sources']==[1]
        assert 'Kayıtlı OCR' in w.history[-1]['content'] and '0 API' in w.history[-1]['content']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | text');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(calls)==1
    finally:w.destroy()


@GUI
def test_gui_stop_and_malformed_are_local(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Native'],['OCR text']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=qa._search
        def slow(*a,**k):time.sleep(.35);return original(*a,**k)
        monkeypatch.setattr(qa,'_search',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | text');w._send()
        wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','OCR alıntısını denetle: x | text');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


def test_unicode_whitespace_and_character_offsets_without_fuzzy_equivalence():
    text='baş\u00a0\u00a0son\r\nA\u2003B I İ ı i é e\u0301'
    for query in ('baş son','A B','I','İ','ı','i','é','e\u0301'):
        result=qa._search(text,query)
        normalized_query=qa._normalize(query)[0]
        assert result.flexible_count>=1
        for hit in result.flexible:
            assert qa._normalize(text[hit.start:hit.end])[0]==normalized_query
    assert qa._search('é','e\u0301').flexible_count==0
    assert qa._search('baş-son','baş son').flexible_count==0


def test_native_failure_does_not_suppress_ocr_match(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['native'],['OCR quoted text'])
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:(_ for _ in ()).throw(ValueError('unreadable')))
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'quoted');assert not e
    out,src=qa.format_result(r,e);assert src==(1,) and 'birebir 1' in out and 'okunamadı' in out


def test_locked_index_or_corruption_results_no_partial_output(tmp_path,monkeypatch):
    import fcntl,os
    path,pages=sample(tmp_path,monkeypatch,['native'],['SECRET OCR'])
    lock_path=next((tmp_path/'cache/ocr_indexes').glob('*.lock'));lock=os.open(lock_path,os.O_RDWR)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r,e=qa.audit(path,pages,str(tmp_path),1,1,'SECRET');assert not r and 'başka bir OCR' in e
    finally:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET status='invalid' WHERE page=1")
    r,e=qa.audit(path,pages,str(tmp_path),1,1,'SECRET');assert not r and e
    out,src=qa.format_result(r,e);assert not src and 'SECRET OCR' not in out


@GUI
def test_gui_only_original_pdf_history_receives_delayed_result(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['text'],['OCR text']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-quote.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));gate=threading.Event();orig=qa._search
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(qa,'_search',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | text');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yerel alıntı denetimi' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


@GUI
def test_gui_renders_evidence_without_code_or_table_injection(tmp_path,monkeypatch):
    import customtkinter as ctk
    from test_render_geometry import assert_content_fits_without_large_blank
    path,pages=sample(tmp_path,monkeypatch,['native'],['```\n| A | B |\n|---|---|\n| 1 | 2 |\nson\u200e']);w=setup_app(monkeypatch)
    try:
        w.geometry('900x700');w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | A | B');w._send();wait_for(w,lambda:idle(w,2),timeout=20);w.update()
        def descendants(widget):
            for child in widget.winfo_children():yield child;yield from descendants(child)
        boxes=[x for x in descendants(w.msg_area._msg_widgets[-1]) if isinstance(x,ctk.CTkTextbox)];assert len(boxes)==1
        rendered=boxes[0]._textbox.get('1.0','end-1c')
        assert '│ ```' in rendered and '│ | A | B |' in rendered and '[U+200E]' in rendered
        assert_content_fits_without_large_blank(boxes[0])
    finally:w.destroy()
