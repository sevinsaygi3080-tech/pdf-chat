"""Read-only document-wide OCR cache triage with honest coverage."""
import fcntl
import os
import socket
import sqlite3
import threading
import time
from pathlib import Path
import fitz
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index_audit as aud
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index import setup_fake
from test_local_actions import GUI,setup_app,wait_for


def make(tmp_path,monkeypatch,native,scanned):
    path=tmp_path/'audit.pdf';doc=fitz.open()
    for s in native:
        p=doc.new_page(width=600,height=800)
        if s:p.insert_text((30,80),s,fontsize=11)
    doc.save(path);doc.close();pages=['OLD-LOADED-CONTENT']*len(native);setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'compare_page',lambda path,ps,n:(ocr.Comparison(n,ps[n-1],scanned[n-1],1,1,0),''))
    r,e=ix.build_index(str(path),pages,str(tmp_path));assert not e and r.count==len(native)
    return str(path),pages


def test_command_and_malformed_never_fall_online():
    for q in ('OCR dizin denetimi','OCR dizini denetimi','yerel OCR dizin denetle','OCR dizin denetimi.'):
        assert parse_local_action(q).kind=='ocr_index_audit'
    for q in ('OCR dizin denetimi:','OCR dizin denetle lütfen'):
        assert parse_local_action(q).kind=='ocr_index_audit_help'
    assert parse_local_action('OCR dizin denetiminin anlamı nedir?') is None
    out=execute_local_action(LocalAction('ocr_index_audit_help'),'x',1,app._physical_pdf_pages)
    assert 'yeni ocr' in out.text.lower() and 'çevrimiçi istek yapılmaz' in out.text


def test_full_audit_is_offline_readonly_and_counts_not_document_values(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['SecretValue 10.5 200','Next 55 66','Unrelated 78'],
                    ['SecretValue 10,5 201 \uf0f5','Next 66 55','Unrelated 78'])
    file_hash=Path(path).read_bytes();loaded=pages.copy();db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'));before=db.read_bytes()
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR olmamalı'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ olmamalı'))
    r,e=aud.audit(path,pages,str(tmp_path));assert not e
    assert (r.total,r.indexed,r.compared,r.pending)==(3,3,3,0)
    assert len(r.differences)==1 and r.differences[0].page==1
    assert (r.differences[0].native_extra,r.differences[0].ocr_extra)==(2,2)
    assert len(r.unusual)==1 and r.unusual[0].ocr_pua==1
    text,sources=aud.format_result(r,e)
    assert sources==(1,) and '0 API çağrısı' in text and 'yeni ocr' in text.lower()
    assert 'SecretValue' not in text and '10.5' not in text and '201' not in text
    assert 'fark yokluğu doğruluk' in text and 'sıra veya tablo hücre ilişkileri doğrulanmaz' in text
    assert Path(path).read_bytes()==file_hash and pages==loaded and db.read_bytes()==before


def test_partial_index_missing_blank_and_failed_have_distinct_coverage(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['native 1','native 2','','native 4','native 5'],['ocr 2','ocr 2','ocr 3','ocr 4','ocr 5'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=2')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=4")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=5")
    r,e=aud.audit(path,pages,str(tmp_path));assert not e
    assert (r.total,r.indexed,r.compared,r.pending,r.empty,r.failed)==(5,2,1,1,1,1)
    assert r.native_empty==(3,) and len(r.differences)==1 and r.differences[0].page==1
    text,sources=aud.format_result(r,e)
    assert 'dizinde henüz işlenmemiş 1' in text and 'OCR metni üretmeyen 1' in text and 'OCR hatalı/atlanan 1' in text
    assert 'PDF metninin taranan kısmı boş 1' in text and 3 in sources


def test_total_and_per_page_limits_are_reported_and_never_miscounted(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',20);monkeypatch.setattr(aud,'MAX_NATIVE_CHARS',15)
    path,pages=make(tmp_path,monkeypatch,['First abcdefghijklmnop 1','Second abcdefghijklmnop 2','Third abcdefghijklmnop 3'],
                    ['OCR 111 abcdefghijklmnop','OCR 222 abcdefghijklmnop','OCR 333 abcdefghijklmnop'])
    monkeypatch.setattr(aud,'MAX_TOTAL_NATIVE_CHARS',30)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e
    assert r.compared==2 and r.native_cut==2 and r.ocr_cut==2 and r.indexed_truncated==3
    assert r.limit_skipped==(3,) and r.chars==30
    text,src=aud.format_result(r,e)
    assert 'karakter sınırı nedeniyle atlanan 1' in text and 'karşılaştırma eksik' in text and 3 in src
    assert r.indexed==r.compared+len(r.native_empty)+len(r.extraction_errors)+len(r.limit_skipped)


def test_prefix_all_whitespace_is_not_reported_as_definitely_empty(tmp_path,monkeypatch):
    # Isolate a leading-blank PDF text extraction without changing the PDF.
    path,pages=make(tmp_path,monkeypatch,['Hi'],'OCR 3'.split('|'))
    original=fitz.Page.get_text
    monkeypatch.setattr(fitz.Page,'get_text',lambda self,*a,**k:' '*100+'visible')
    monkeypatch.setattr(aud,'MAX_NATIVE_CHARS',10)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and r.native_empty==(1,)
    assert 'metninin taranan kısmı boş' in aud.format_result(r,e)[0]
    monkeypatch.setattr(fitz.Page,'get_text',original)


def test_pdf_extract_error_only_skips_that_page(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['one 1','two 2','three 3'],['ocr 1','ocr 2','ocr 3'])
    original=fitz.Page.get_text
    def broken(self,*a,**kw):
        if self.number==1:raise RuntimeError('sensitive error, must not leak')
        return original(self,*a,**kw)
    monkeypatch.setattr(fitz.Page,'get_text',broken)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and r.extraction_errors==(2,) and r.compared==2
    out,src=aud.format_result(r,e)
    assert 'PDF metni okunamayan fiziksel sayfalar:** 2' in out and 'sensitive error' not in out and 2 in src


def test_more_than_30_pages_report_total_and_source_cap(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Text 1']*40,['OCR 2 \uf0f5']*40)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and r.compared==40
    out,src=aud.format_result(r,e)
    assert len(r.differences)==40 and len(r.unusual)==40 and len(src)==30
    assert 'sıklığı farkı olan sayfalar:** 40' in out and 'Fiziksel sayfa 31:' not in out


def test_all_identical_counts_not_evidence_of_correct_order(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Text 30 20'],['Text 20 30'])
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and not r.differences
    out,_=aud.format_result(r,e);assert 'bu doğruluk kanıtı değildir' in out


def test_missing_locked_changed_engine_and_corrupt_db_are_rejected(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Text 1'],['OCR 2'])
    assert 'OCR dizini oluştur' in aud.audit(path,pages,str(tmp_path/'missing'))[1]
    ident=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in aud.audit(path,pages,str(tmp_path))[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'other'))
    assert 'değişmiş' in aud.audit(path,pages,str(tmp_path))[1]
    def unavailable():raise ValueError('unavailable')
    monkeypatch.setattr(ix,'engine_signature',unavailable)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and 'doğrulanamadı' in r.signature_state
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text=char(0)")
    assert aud.audit(path,pages,str(tmp_path))[0] is None


def test_cancel_discards_partial_report_and_unlocks(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['1','2','3'],['a','b','c']);stop=[False]
    r,e=aud.audit(path,pages,str(tmp_path),cancelled=lambda:stop[0],progress=lambda m:stop.__setitem__(0,'sayfa 2/' in m))
    assert r is None and 'durduruldu' in e
    assert not aud.audit(path,pages,str(tmp_path))[1]


def test_pdf_change_discards_all_results(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['1','2'],['a','b'])
    def mutate(m):
        if 'sayfa 2/' in m:
            with open(path,'ab') as f:f.write(b' ')
    result,error=aud.audit(path,pages,str(tmp_path),progress=mutate)
    assert result is None and 'değişti' in error


def test_local_action_physical_boundaries_and_no_model(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['number 1','number 2'],['ocr 3','ocr 2'])
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    text='--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb'
    r=execute_local_action(parse_local_action('OCR dizin denetimi'),text,2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert '0 API' in r.text and r.pages==(1,)
    r=execute_local_action(parse_local_action('OCR dizin denetimi'),'unknown',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not r.pages and 'sınırları doğrulanamadı' in r.text


@GUI
def test_gui_stop_and_cross_pdf_do_not_make_request(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['number 1','number 2'],['ocr 3','ocr 2']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb','name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        original=aud._numbers;ids=[]
        def slow(*a,**k):ids.append(threading.get_ident());time.sleep(.2);return original(*a,**k)
        monkeypatch.setattr(aud,'_numbers',slow)
        w.chat_box.insert('1.0','OCR dizin denetimi');w._send();wait_for(w,lambda:bool(ids),timeout=15);w.send_btn.invoke();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizin denetimi');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_unusually_long_numbers_counted_as_ignored_not_document_values(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Normal 1'],['Long '+'9'*70])
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and r.ignored_numbers==1
    text,_=aud.format_result(r,e)
    assert 'uzun sayı dizgisi atlanan geçiş 1' in text and '9'*70 not in text


def test_exhausted_budget_skips_extraction_of_remaining_pages(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['First','Second','Third'],['one','two','three'])
    monkeypatch.setattr(aud,'MAX_TOTAL_NATIVE_CHARS',6)
    orig=fitz.Page.get_text;calls=[]
    def counting(self,*a,**kw):calls.append(self.number+1);return orig(self,*a,**kw)
    monkeypatch.setattr(fitz.Page,'get_text',counting)
    r,e=aud.audit(path,pages,str(tmp_path));assert not e and r.compared==1 and r.chars==6
    assert r.limit_skipped==(2,3) and calls==[1]


@GUI
def test_gui_keeps_result_in_original_pdf_conversation(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['number 1','number 2'],['ocr 3','ocr 2']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb','name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-ocr-audit.pdf';w.pdfs[other]={'text':'--- Sayfa 1 ---\nother','name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        gate=threading.Event();original=aud.audit
        def delayed(*a,**kw):
            assert gate.wait(4)
            return original(*a,**kw)
        monkeypatch.setattr(aud,'audit',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizin denetimi');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=15)
        assert w.pdf_histories[path][-1]['sources']==[1] and not w.pdf_histories[other] and not w.history
    finally:w.destroy()


def _compare_or_audit(kind,path,pages,data,**kw):
    import pdfchat_ocr_index_compare as comp
    return (aud.audit(path,pages,str(data),**kw) if kind=='audit' else comp.compare(path,pages,str(data),1,len(pages),**kw))


@pytest.mark.parametrize('kind',['audit','compare'])
@pytest.mark.parametrize('state',['match','mismatch','unknown','invalid'])
def test_local_comparisons_loaded_pdf_identity(tmp_path,monkeypatch,kind,state):
    import hashlib,pdfchat_ocr_index_compare as comp
    path,pages=make(tmp_path,monkeypatch,['Secret native 123'],['SECRET OCR 456'])
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();loaded={'match':sha,'mismatch':'0'*64,'unknown':None,'invalid':'INVALID'}[state]
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=loaded)
    out,sources=(aud.format_result(result,error) if kind=='audit' else comp.format_result(result,error))
    if state in ('mismatch','invalid'):
        assert result is None and not sources and 'yeniden açın' in out and 'SECRET' not in out
    else:
        assert result is not None and not error and ('yükleme kimliği bilinmiyor' in out.lower())==(state=='unknown')


@pytest.mark.parametrize('kind',['audit','compare'])
def test_local_comparisons_reject_real_new_pdf_and_its_own_ocr_index(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_index_compare as comp
    path,pages=make(tmp_path,monkeypatch,['Old 123'],['OLD OCR 456']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    new=tmp_path/'new.pdf'
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((30,80),'NEW NATIVE 777');doc.save(new)
    os.replace(new,path);new_sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert new_sha!=old
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'NEW OCR 888',1,1,0),''))
    built,error=ix.build_index(path,pages,str(tmp_path));assert not error and built.count==1
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=old)
    out,src=(aud.format_result(result,error) if kind=='audit' else comp.format_result(result,error))
    assert result is None and not src and 'yeniden açın' in out and 'NEW OCR' not in out and 'NEW NATIVE' not in out
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=new_sha)
    assert result is not None and not error


@pytest.mark.parametrize('kind',['audit','compare'])
def test_local_comparisons_detect_same_stat_simulated_mutation(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_index_compare as comp
    path,pages=make(tmp_path,monkeypatch,['Native 12'],['OCR 34']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    frozen=ocr._stat(path)
    monkeypatch.setattr(ix,'_stat',lambda _:frozen);monkeypatch.setattr(comp,'_stat',lambda _:frozen);monkeypatch.setattr(aud,'_stat',lambda _:frozen)
    mutated=[False]
    def progress(message):
        if 'fiziksel sayfa' in message and not mutated[0]:
            data=Path(path).read_bytes();assert data.startswith(b'%PDF-1.')
            data=data[:7]+(b'6' if data[7:8]!=b'6' else b'7')+data[8:];Path(path).write_bytes(data);mutated[0]=True
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,progress=progress)
    assert mutated[0] and result is None and 'değişti' in error


@pytest.mark.parametrize('kind',['audit','compare'])
def test_local_comparisons_snapshot_exception_and_change_fail_closed(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Native 12'],['OCR 34']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:1/0)
    assert result is None and 'yeniden açın' in error
    changed=[False]
    def progress(message):
        if 'fiziksel sayfa' in message:changed[0]=True
    result,error=_compare_or_audit(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert result is None and 'yeniden açın' in error


@GUI
@pytest.mark.parametrize('kind',['audit','compare'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','record-change'])
def test_gui_local_comparisons_identity_and_snapshot(tmp_path,monkeypatch,kind,state):
    import hashlib,pdfchat_ocr_index_compare as comp
    path,pages=make(tmp_path,monkeypatch,['Native 12'],['OCR 34']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nloaded','name':'test.pdf','pages':1,'loaded_pdf_sha256': '0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        module,attr=(aud,'audit') if kind=='audit' else (comp,'compare');original=getattr(module,attr)
        def mutate(*a,**kw):
            value=original(*a,**kw)
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        monkeypatch.setattr(module,attr,mutate)
        w.chat_box.insert('1.0','OCR dizin denetimi' if kind=='audit' else 'OCR dizin karşılaştır: 1');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]
        if state in ('mismatch','record-change'):
            assert not out['sources'] and 'yeniden açın' in out['content'] and 'Native 12' not in out['content'] and 'OCR 34' not in out['content']
        else:
            assert out['sources']==[1] and ('yükleme kimliği bilinmiyor' in out['content'].lower())==(state=='unknown')
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('kind',['audit','compare'])
def test_gui_local_comparison_does_not_initialize_tokenizer(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['Native 12'],['OCR 34']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nloaded','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));calls=[]
        monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:(calls.append(1) or None))
        w.chat_box.insert('1.0','OCR dizin denetimi' if kind=='audit' else 'OCR dizin karşılaştır: 1');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update()
        assert not calls and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('kind',['audit','compare'])
def test_local_action_record_change_during_format_never_leaks_result(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_index_compare as comp
    path,pages=make(tmp_path,monkeypatch,['PRIVATE NATIVE 12'],['PRIVATE OCR 34']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    module=aud if kind=='audit' else comp;original=module.format_result
    def format_result(*a,**kw):changed[0]=True;return original(*a,**kw)
    monkeypatch.setattr(module,'format_result',format_result)
    action=parse_local_action('OCR dizin denetimi' if kind=='audit' else 'OCR dizin karşılaştır: 1')
    r=execute_local_action(action,'--- Sayfa 1 ---\nloaded',1,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path),loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not r.pages and 'PRIVATE' not in r.text and 'yeniden açın' in r.text
