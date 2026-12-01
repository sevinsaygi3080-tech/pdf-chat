"""PDF text and OCR coverage stay independent and unknown is not pending."""
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import fitz,pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_map as imap
import pdfchat_text_ocr_coverage as cov
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_compare import sample
from test_pdf_quote_search import native_pdf
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_global_range_and_malformed_stays_local():
    assert parse_local_action('PDF OCR kapsamı')==LocalAction('text_ocr_coverage')
    assert parse_local_action('yerel PDF OCR kapsamı: 3')==LocalAction('text_ocr_coverage','3-3')
    assert parse_local_action('PDF OCR kapsamı: 1–50')==LocalAction('text_ocr_coverage','1-50')
    for q in ('PDF OCR kapsamı:', 'PDF OCR kapsamı: abc','PDF OCR kapsamı: 1-2-3',
              'PDF OCR kapsamı: 1111111','PDF OCR kapsamı: 1 | soru',
              'PDF OCR kapsamı: ١', 'PDF OCR kapsamı: 1\n2', 'PDF OCR kapsamı: 1-\n2',
              'PDF OCR kapsamı: 1\u20282', 'PDF OCR kapsamı: 1\u200b2'):
        assert parse_local_action(q).kind=='text_ocr_coverage_help'
    r=execute_local_action(LocalAction('text_ocr_coverage_help'),'x',1,app._physical_pdf_pages)
    assert '50 fiziksel' in r.text and 'yeni OCR' in r.text and 'sohbet geçmişinde' in r.text
    assert parse_local_action('OCR dizin haritası').kind=='ocr_index_map'


def test_combined_coverage_groups_exact_and_preserve_sources(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*7,['SECRET']*7)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=1')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=2")
        c.execute("UPDATE pages SET status='failed',text='',error='SECRET_ERROR' WHERE page=3")
        c.execute('UPDATE pages SET truncated=1 WHERE page=6')
    before=Path(path).read_bytes();dbbefore=db.read_bytes();old=pages.copy()
    def fake(page,*a,**k):
        if page.number==6:raise ValueError('failed extraction')
        return ['', '  ', 'a'*50, 'a'*51, 'b', 'x'*200][page.number]
    monkeypatch.setattr(fitz.Page,'get_text',fake);monkeypatch.setattr(cov,'MAX_PAGE_CHARS',100)
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e and r.ocr
    assert r.native.pdf_hash==r.ocr.pdf_hash and r.native.pdf_stat==r.ocr.pdf_stat
    assert [p.state for p in r.native.pages]==['complete']*5+['partial','error']
    assert [p.nonspace for p in r.native.pages[:5]]==[0,0,50,51,1]
    assert r.ocr.statuses==('pending','empty','failed','ok','ok','ok','ok') and r.ocr.truncated==(6,)
    out,src=cov.format_result(r,e)
    assert not src and '0 API' in out and 'Tam okunan ve boş PDF metni: 2** — 1–2' in out
    assert 'Kısa PDF metni + OCR hatalı/atlanan: 1** — 3' in out
    assert 'Kısa PDF metni + OCR metni kayıtlı: 1** — 5' in out
    assert 'Boş PDF metni + OCR işlenmemiş: 1** — 1' in out and 'Boş PDF metni + OCR metin üretmemiş: 1** — 2' in out
    assert 'PDF metni kısaltılmış: 1** — 6' in out and 'PDF metni okunamayan: 1** — 7' in out
    assert 'OCR doğru veya eksiksiz olmak zorunda değildir' in out and 'kanıtlamaz' in out
    assert 'SECRET' not in out and pages==old and before==Path(path).read_bytes() and dbbefore==db.read_bytes()


def test_no_ocr_index_is_unknown_not_pending(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,[None,'short'])
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e and r.ocr is None
    out,src=cov.format_result(r,e)
    assert not src and 'OCR dizin durumu bilinmiyor' in out and 'işlenmemiş, boş veya hatalı varsaymayın' in out
    assert 'Boş PDF metni + OCR işlenmemiş' not in out and 'Tam okunan ve boş PDF metni: 1' in out
    assert not (tmp_path/'cache').exists()


def test_selected_range_is_at_most_fifty_and_physical(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*60,['OCR']*60)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page BETWEEN 20 AND 25')
    r,e=cov.coverage(path,pages,str(tmp_path),11,30);assert not e
    assert r.native.first==11 and r.native.last==30 and len(r.native.pages)==20
    assert r.ocr.first==11 and r.ocr.last==30 and r.ocr.statuses.count('pending')==6
    out,_=cov.format_result(r,e);assert 'kapsamda 20 / belgede 60 sayfa' in out
    for first,last,fragment in [(0,1,'Geçersiz'),(2,1,'Geçersiz'),(1,61,'Geçersiz'),(1,51,'en fazla 50'),(None,3,'Geçersiz')]:
        r,e=cov.coverage(path,pages,str(tmp_path),first,last);assert not r and fragment in e


def test_total_and_page_limits_are_partial_or_skipped_never_empty(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*4,['OCR']*4)
    monkeypatch.setattr(cov,'MAX_PAGE_CHARS',8);monkeypatch.setattr(cov,'MAX_TOTAL_CHARS',12)
    texts=[' '*10+'secret','abcZZlongmore','unused','unused']
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:texts[page.number])
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e
    assert [p.state for p in r.native.pages]==['partial','partial','skipped','skipped']
    assert r.native.pages[0].nonspace==0 and r.native.chars==12
    out,_=cov.format_result(r,e)
    assert 'Tam okunan ve boş PDF metni: 0' in out and 'Tam okunan ve kısa PDF metni' in out and 'kısa PDF metni (1–50 boşluk dışı karakter): 0' in out
    assert 'PDF metni kısaltılmış: 2** — 1–2' in out and 'Toplam sınır nedeniyle atlanan: 2** — 3–4' in out


def test_exact_total_cap_marks_remaining_unread(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['one','two']);monkeypatch.setattr(cov,'MAX_TOTAL_CHARS',8);monkeypatch.setattr(cov,'MAX_PAGE_CHARS',8)
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'abcd1234')
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e
    assert [p.state for p in r.native.pages]==['complete','skipped']


def test_many_ranges_truncate_summary_but_scoped_range_complete(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*100,['OCR']*100)
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:'' if page.number%2 else 'x'*60)
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e
    out,_=cov.format_result(r,e);assert '20 aralıkta 20 sayfa gösterilmedi' in out and '50 sayfa' in out
    r,e=cov.coverage(path,pages,str(tmp_path),51,100);assert not e
    out,_=cov.format_result(r,e);assert 'sayfa gösterilmedi' not in out


def test_locked_corrupt_and_changed_engine_report_unknown_not_pending(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);lockpath=next((tmp_path/'cache/ocr_indexes').glob('*.lock'))
    fd=os.open(lockpath,os.O_RDWR)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r,e=cov.coverage(path,pages,str(tmp_path));assert not e and r.ocr is None
        out,_=cov.format_result(r,e);assert 'başka bir OCR' in out and 'OCR dizin durumu bilinmiyor' in out
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'changed'))
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e and r.ocr is None
    assert 'değişmiş' in r.ocr_error
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('unavailable')))
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e and 'doğrulanamadı' in r.ocr.signature_state
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='    '")
    r,e=cov.coverage(path,pages,str(tmp_path));assert not e and r.ocr is None
    out,_=cov.format_result(r,e);assert 'OCR dizin durumu bilinmiyor' in out and 'varsaymayın' in out


def test_identity_changed_between_checks_and_after_snapshot_no_partial(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);original=imap.coverage
    def mutate(*a,**k):
        result=original(*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return result
    monkeypatch.setattr(imap,'coverage',mutate)
    r,e=cov.coverage(path,pages,str(tmp_path));assert not r and 'değişti' in e
    out,src=cov.format_result(r,e);assert not src and '0 API çağrısı' not in out and 'çevrimiçi istek yapılmadı' in out


def test_ocr_missing_and_pdf_changed_is_rejected(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['N']);original=imap.coverage
    def mutate(*a,**k):
        result=original(*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return result
    monkeypatch.setattr(imap,'coverage',mutate)
    r,e=cov.coverage(path,pages,str(tmp_path));assert not r and ('değişti' in e or 'doğrulanamadı' in e)


def test_bad_ocr_snapshot_dimensions_fail_closed(tmp_path,monkeypatch):
    from dataclasses import replace
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['OCR']*2);original=imap.coverage
    def bad(*a,**k):
        result,error=original(*a,**k);return replace(result,statuses=('ok',)),error
    monkeypatch.setattr(imap,'coverage',bad)
    r,e=cov.coverage(path,pages,str(tmp_path));assert not r and 'OCR sayfa sınırları' in e


def test_cancel_before_next_page_and_between_sources_no_partial(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['OCR']*2);stop=[False];calls=[]
    def read(page,*a,**k):calls.append(page.number);return 'N'
    def progress(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    monkeypatch.setattr(fitz.Page,'get_text',read)
    r,e=cov.coverage(path,pages,str(tmp_path),cancelled=lambda:stop[0],progress=progress)
    assert not r and 'durduruldu' in e and calls==[0]
    stop[0]=False
    def progress2(msg):
        if msg=='Kayıtlı OCR dizin durumu yerelde kontrol ediliyor':stop[0]=True
    r,e=cov.coverage(path,pages,str(tmp_path),cancelled=lambda:stop[0],progress=progress2)
    assert not r and 'durduruldu' in e
    monkeypatch.setattr(imap,'coverage',lambda *a,**k:(None,'İşlem durduruldu; kısmi harita gösterilmedi.'))
    r,e=cov.coverage(path,pages,str(tmp_path));assert not r and 'durduruldu' in e


def test_unknown_page_structure_and_missing_pdf_fail_local(tmp_path):
    path,pages=native_pdf(tmp_path,['N'])
    assert cov.coverage('/missing',pages,str(tmp_path))[0] is None
    assert cov.coverage(path,['x','x'],str(tmp_path))[0] is None
    out=execute_local_action(LocalAction('text_ocr_coverage'),'broken',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sayfa sınırları doğrulanamadı' in out.text


@GUI
def test_gui_offline_no_key_tokenizer_or_ocr_and_cross_pdf(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N','N'],['OCR','OCR']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];original=cov.coverage
        def checked(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(cov,'coverage',checked)
        w.chat_box.insert('1.0','PDF OCR kapsamı: 1-2');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert ids and ids[0]!=threading.get_ident() and not w.history[-1]['sources']
        assert '0 API' in w.history[-1]['content'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','PDF OCR kapsamı');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@GUI
def test_gui_stop_malformed_and_switch_history(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=fitz.Page.get_text
        def slow(*a,**k):time.sleep(.4);return original(*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','PDF OCR kapsamı');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','PDF OCR kapsamı: yanlış');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
        other='/tmp/other-pdf-ocr-coverage.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        gate=threading.Event()
        def delay(*a,**k):assert gate.wait(3);return original(*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',delay)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(100,switch);w.chat_box.insert('1.0','PDF OCR kapsamı');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==6 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'kapsam haritası' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


def test_memoryerror_aborts_not_page_error(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['N'])
    def oom(*a,**k):raise MemoryError()
    monkeypatch.setattr(fitz.Page,'get_text',oom)
    result,error=cov.coverage(path,pages,str(tmp_path))
    assert result is None and 'bellek yetersiz' in error and 'kısmi harita' in error


@pytest.mark.parametrize('kind',['coverage','triage'])
@pytest.mark.parametrize('cache',['present','missing'])
@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_combined_loaded_identity_and_fallback_never_masks_mismatch(tmp_path,monkeypatch,kind,cache,identity):
    import hashlib,pdfchat_ocr_triage as triage
    if cache=='present':path,pages=sample(tmp_path,monkeypatch,['N','N'],['OCR','OCR']);data=tmp_path
    else:path,pages=native_pdf(tmp_path,['N','N']);data=tmp_path/'missing'
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    module=cov if kind=='coverage' else triage;method=module.coverage if kind=='coverage' else module.triage
    r,e=method(path,pages,str(data),loaded_pdf_sha256=digest)
    out=module.format_result(r,e)[0]
    if identity in ('match','unknown'):
        assert r and not e and ('kimliği bilinmiyor' in out.lower())==(identity=='unknown')
        c=r if kind=='coverage' else r.coverage
        assert (c.ocr is not None)==(cache=='present')
    else:assert not r and 'yeniden açın' in e and 'OCR durumu bilinmiyor' not in out and 'görsel inceleme' not in out


@pytest.mark.parametrize('kind',['coverage','triage'])
@pytest.mark.parametrize('cache',['present','missing'])
def test_combined_refuses_replaced_pdf_even_with_new_index_or_none(tmp_path,monkeypatch,kind,cache):
    import hashlib,pdfchat_ocr_triage as triage
    path,pages=sample(tmp_path,monkeypatch,['N','N'],['OCR','OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path,'ab') as f:f.write(b' ')
    data=tmp_path if cache=='present' else tmp_path/'missing'
    if cache=='present':assert not ix.build_index(path,pages,str(data))[1]
    method=cov.coverage if kind=='coverage' else triage.triage
    r,e=method(path,pages,str(data),loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e


@pytest.mark.parametrize('phase',['native-progress','between-sources','ocr-progress'])
def test_combined_snapshot_change_never_downgraded_to_missing_ocr(tmp_path,monkeypatch,phase):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['N','N'],['OCR','OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();current=[True]
    def progress(msg):
        if (phase=='native-progress' and 'PDF metin kapsamı: fiziksel sayfa' in msg or
            phase=='between-sources' and msg=='Kayıtlı OCR dizin durumu yerelde kontrol ediliyor' or
            phase=='ocr-progress' and 'OCR dizin kayıtları taranıyor' in msg):current[0]=False
    r,e=cov.coverage(path,pages,str(tmp_path),loaded_pdf_sha256=sha,snapshot_current=lambda:current[0],progress=progress)
    assert not r and not current[0] and 'yeniden açın' in e and 'OCR dizin durumu bilinmiyor' not in e


def test_combined_transient_snapshot_failure_during_ocr_does_not_become_fallback(tmp_path,monkeypatch):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();in_map=[False];fired=[False];orig=imap.coverage
    def wrapper(*a,**kw):
        in_map[0]=True
        try:return orig(*a,**kw)
        finally:in_map[0]=False
    def snapshot():
        if in_map[0] and not fired[0]:fired[0]=True;return False
        return True
    monkeypatch.setattr(imap,'coverage',wrapper)
    r,e=cov.coverage(path,pages,str(tmp_path),loaded_pdf_sha256=sha,snapshot_current=snapshot)
    assert fired[0] and not r and 'yeniden açın' in e


@GUI
@pytest.mark.parametrize('action',['PDF OCR kapsamı','PDF OCR kapsamı: 1','PDF OCR adayları','PDF OCR adayları: 1'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_combined_reports_loaded_identity_and_snapshot(tmp_path,monkeypatch,action,state):
    import hashlib,pdfchat_ocr_triage as triage
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        module=cov if 'kapsamı' in action else triage;name='coverage' if module is cov else 'triage';orig=getattr(module,name)
        if state=='snapshot':
            def changed(*a,**kw):
                result=orig(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            monkeypatch.setattr(module,name,changed)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        out=w.history[-1]['content']
        if state=='unknown':assert 'kimliği bilinmiyor' in out.lower()
        elif state=='match':assert '0 API' in out and 'kimliği bilinmiyor' not in out.lower()
        else:assert 'yeniden açın' in out and '0 API çağrısı**' not in out
        assert not w.history[-1]['sources'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_combined_identity_rejection_inside_ocr_map_is_not_missing_index(tmp_path,monkeypatch):
    import hashlib
    from dataclasses import replace
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();orig=imap.identify_pdf
    def mismatched(*args,**kwargs):return replace(orig(*args,**kwargs),pdf_hash='0'*64)
    monkeypatch.setattr(imap,'identify_pdf',mismatched)
    r,e=cov.coverage(path,pages,str(tmp_path),loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e and 'OCR dizin durumu bilinmiyor' not in e


@GUI
@pytest.mark.parametrize('action',['PDF OCR kapsamı','PDF OCR adayları'])
def test_gui_combined_record_replaced_before_worker_is_rejected(tmp_path,monkeypatch,action):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));original=w._record_user_message_for_send
        def replace_record(*a,**k):
            out=original(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return out
        monkeypatch.setattr(w,'_record_user_message_for_send',replace_record)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and '0 API çağrısı**' not in w.history[-1]['content']
    finally:w.destroy()


@pytest.mark.parametrize('kind',['coverage','triage'])
def test_combined_same_stat_pdf_mutation_during_native_scan_is_rejected(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_triage as triage
    path,pages=sample(tmp_path,monkeypatch,['N','N'],['OCR','OCR']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stat=ix._stat(path);changed=[False]
    monkeypatch.setattr(ix,'_stat',lambda p:stat);monkeypatch.setattr(cov,'_stat',lambda p:stat);monkeypatch.setattr(imap,'_stat',lambda p:stat)
    def progress(message):
        if not changed[0] and 'PDF kimliği yeniden kontrol ediliyor' in message:
            changed[0]=True
            with open(path,'ab') as f:f.write(b' ')
    method=cov.coverage if kind=='coverage' else triage.triage
    r,e=method(path,pages,str(tmp_path),loaded_pdf_sha256=sha,progress=progress)
    assert changed[0] and not r and 'değişti' in e


@pytest.mark.parametrize('kind',['coverage','triage'])
def test_combined_snapshot_callback_exception_fails_before_extract(tmp_path,monkeypatch,kind):
    import pdfchat_ocr_triage as triage
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);monkeypatch.setattr(cov,'identify_pdf',lambda *a,**k:pytest.fail('hash veya metin çıkarımı'))
    method=cov.coverage if kind=='coverage' else triage.triage
    r,e=method(path,pages,str(tmp_path),snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e
