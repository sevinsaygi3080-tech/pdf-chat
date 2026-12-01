"""Scoped reset preserves good/out-of-range OCR; transaction rolls back safely."""
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_reset_range as reset
import pdfchat_ocr_index_map as mp
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index_pages_question import make,structured
from test_local_actions import GUI,setup_app,wait_for


def db_for(folder):return next((folder/'cache/ocr_indexes').glob('*.sqlite3'))
def modify(db,statements):
    with sqlite3.connect(db) as c:
        for stmt in statements:c.execute(stmt)
def rows(db):
    with sqlite3.connect(db) as c:return c.execute('SELECT page,status,text,truncated,error FROM pages ORDER BY page').fetchall()


def test_parser_and_malformed_never_fall_online():
    assert parse_local_action('OCR dizini hatalarını sıfırla')==LocalAction('ocr_index_reset')
    assert parse_local_action('OCR dizini hatalarını sıfırla: 2')==LocalAction('ocr_index_reset_range','2-2')
    assert parse_local_action('Yerel OCR dizini hatalarını sıfırla: 2–13')==LocalAction('ocr_index_reset_range','2-13')
    for q in ('OCR dizini hatalarını sıfırla:', 'OCR dizini hatalarını sıfırla: 1-2-3',
              'OCR dizini hatalarını sıfırla: abc','OCR dizini hatalarını sıfırla: 1234567'):
        assert parse_local_action(q).kind=='ocr_index_reset_help'
    result=execute_local_action(LocalAction('ocr_index_reset_help'),'x',1,app._physical_pdf_pages)
    assert 'bütün belgedeki' in result.text and 'çevrimiçi istek yapılmaz' in result.text


def test_reset_only_selected_empty_failed_and_preserves_everything_else(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['GOOD_1','GOOD_2','GOOD_3','GOOD_4','GOOD_5','GOOD_6','GOOD_7']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='empty',text='',error='EMPTY_SECRET' WHERE page IN (2,6)",
               "UPDATE pages SET status='failed',text='',error='FAIL_SECRET' WHERE page IN (3,7)",
               "DELETE FROM pages WHERE page=4", "UPDATE pages SET truncated=1 WHERE page=5"])
    before=rows(db);pdf=Path(path).read_bytes();loaded=pages.copy()
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=reset.reset_range(path,pages,str(tmp_path),1,5);assert not e
    assert r.empty==(2,) and r.failed==(3,) and r.retained_ok==(1,5) and r.already_pending==(4,)
    assert rows(db)==[row for row in before if row[0] not in (2,3)] and Path(path).read_bytes()==pdf and loaded==pages
    report,src=reset.format_result(r,e);assert not src and 'boş: 1 (2)' in report and 'hatalı/atlanan: 1 (3)' in report
    assert 'EMPTY_SECRET' not in report and 'GOOD_1' not in report and 'tüm belgeyi sırayla sürdürür' in report
    r,e=mp.coverage(path,pages,str(tmp_path));assert not e and r.statuses==('ok','pending','pending','pending','ok','empty','failed')


def test_only_empty_range_no_side_effect_and_scoped_validation(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']*60);db=db_for(tmp_path);before=rows(db)
    r,e=reset.reset_range(path,pages,str(tmp_path),1,50);assert not e and len(r.retained_ok)==50 and not r.failed and rows(db)==before
    for first,last,phrase in [(0,1,'Geçersiz'),(2,1,'Geçersiz'),(1,61,'Geçersiz'),(1,51,'en fazla 50')]:
        r,e=reset.reset_range(path,pages,str(tmp_path),first,last);assert r is None and phrase in e and rows(db)==before


def test_no_cache_locked_wrong_engine_and_invalid_db_no_deletion(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);original=rows(db);missing=tmp_path/'missing'
    assert 'dizini bulunamadı' in reset.reset_range(path,pages,str(missing),1,1)[1] and not missing.exists()
    ident=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in reset.reset_range(path,pages,str(tmp_path),1,1)[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'other'))
    assert 'değişmiş' in reset.reset_range(path,pages,str(tmp_path),1,1)[1] and rows(db)==original
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('unavailable')))
    r,e=reset.reset_range(path,pages,str(tmp_path),1,1);assert not e and 'doğrulanamadı' in r.signature_state
    modify(db,["UPDATE meta SET value='bad' WHERE key='schema'"])
    assert reset.reset_range(path,pages,str(tmp_path),1,1)[0] is None and rows(db)==original


def test_cancel_after_delete_rolls_back_and_releases_lock(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='failed',text='',error='failure' WHERE page=1"]);before=rows(db);stop=[False]
    def progress(s):
        if 'kaydedilmeden önce' in s:stop[0]=True
    r,e=reset.reset_range(path,pages,str(tmp_path),1,2,cancelled=lambda:stop[0],progress=progress)
    assert r is None and 'durduruldu' in e and 'hiçbir kayıt sıfırlanmadı' in e and rows(db)==before
    r,e=reset.reset_range(path,pages,str(tmp_path),1,2);assert not e and r.failed==(1,)


def test_changed_pdf_after_delete_rolls_back_everything(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='empty',text='' WHERE page=1"]);before=rows(db)
    def progress(s):
        if 'kaydedilmeden önce' in s:
            with open(path,'ab') as f:f.write(b' ')
    r,e=reset.reset_range(path,pages,str(tmp_path),1,2,progress=progress)
    assert r is None and 'değişti' in e and rows(db)==before


def test_commit_error_is_reported_as_uncertain_not_assumed_unchanged(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='empty',text='' WHERE page=1"]);before=rows(db)
    orig=reset._open_write
    class FailCommit:
        def __init__(self,conn):self.conn=conn
        def __getattr__(self,k):return getattr(self.conn,k)
        def commit(self):raise sqlite3.OperationalError('commit simulated')
    monkeypatch.setattr(reset,'_open_write',lambda *a,**kw:FailCommit(orig(*a,**kw)))
    r,e=reset.reset_range(path,pages,str(tmp_path),1,1)
    assert r is None and 'sonuç doğrulanamadı' in e and 'haritasını kontrol' in e and rows(db)==before
    assert 'sıfırlanmadı:' not in reset.format_result(r,e)[0]


def test_zero_missing_version_and_empty_ok_corruption_never_mutates(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path)
    modify(db,["DELETE FROM meta WHERE key='version'"]);original=rows(db)
    r,e=reset.reset_range(path,pages,str(tmp_path),1,1);assert r is None and 'üstverisi eksik' in e and rows(db)==original


def test_local_action_invalid_boundaries_no_api(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    r=execute_local_action(parse_local_action('OCR dizini hatalarını sıfırla: 1'),structured(1),1,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert '0 API' in r.text and not r.pages
    r=execute_local_action(parse_local_action('OCR dizini hatalarını sıfırla: 1'),'bad',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'sınırları doğrulanamadı' in r.text


@GUI
def test_gui_cancel_and_cross_pdf_rejection(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='empty',text='' WHERE page=1"]);before=rows(db)
    w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2,'loaded_pdf_sha256':__import__('hashlib').sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        orig=reset._hash_file;ids=[]
        def slow(*a,**k):ids.append(threading.get_ident());time.sleep(.3);return orig(*a,**k)
        monkeypatch.setattr(reset,'_hash_file',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: 1-2');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and 'durduruldu' in w.history[-1]['content'].lower() and rows(db)==before
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: 1');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and rows(db)==before
    finally:w.destroy()


@GUI
def test_gui_malformed_command_never_enters_normal_api(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: ?');w._send();wait_for(w,lambda:len(w.history)==2)
        assert '50 fiziksel' in w.history[-1]['content'] and 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


def test_invalid_record_with_ok_status_is_not_touched(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='ok',text='   ' WHERE page=1", "UPDATE pages SET status='failed',text='' WHERE page=2"]);before=rows(db)
    r,e=reset.reset_range(path,pages,str(tmp_path),1,2)
    assert r is None and 'geçersiz' in e and rows(db)==before


def test_retry_later_is_explicit_and_global_builder_can_process_other_pending(tmp_path,monkeypatch):
    import pdfchat_ocr_compare as ocr
    path,pages=make(tmp_path,monkeypatch,['x']*6);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='empty',text='' WHERE page IN (2,3)",
               "UPDATE pages SET status='failed',text='' WHERE page=4", "DELETE FROM pages WHERE page=6"])
    calls=[]
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(calls.append(n) or (ocr.Comparison(n,ps[n-1],f'OCR{n}',1,1,0),'')))
    r,e=reset.reset_range(path,pages,str(tmp_path),2,2);assert not e and r.empty==(2,) and calls==[]
    built,e=ix.build_index(path,pages,str(tmp_path));assert not e and calls==[2,6]
    assert [(a,b) for a,b,*_ in rows(db)]==[(1,'ok'),(2,'ok'),(3,'empty'),(4,'failed'),(5,'ok'),(6,'ok')]


def test_unavailable_engine_multiple_old_indexes_refuses_to_reset(tmp_path,monkeypatch):
    import shutil
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='empty',text='' WHERE page=1"]);before=rows(db)
    folder=db.parent;ident=ix.identify_pdf(path,1);shutil.copyfile(db,folder/(ident.pdf_hash+'-'+'b'*64+'.sqlite3'))
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('unavailable')))
    r,e=reset.reset_range(path,pages,str(tmp_path),1,1)
    assert r is None and 'birden çok' in e and 'seçim yapılmadı' in e and rows(db)==before


@GUI
def test_gui_switch_keeps_result_in_original_conversation(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':__import__('hashlib').sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-reset.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        gate=threading.Event();orig=reset.reset_range
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(reset,'reset_range',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: 1');w._send();wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=15)
        assert 'Sıfırlanan boş: 0' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


def _reset_op(kind,path,pages,data,**kw):
    return (reset.reset_range(path,pages,str(data),1,len(pages),**kw) if kind=='range'
            else ix.reset_failed(path,pages,str(data),**kw))


@pytest.mark.parametrize('kind',['range','global'])
@pytest.mark.parametrize('state',['match','mismatch','unknown','invalid'])
def test_reset_requires_loaded_identity_before_writing(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='failed',text='',error='failure' WHERE page=1"]);before=rows(db)
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();loaded={'match':sha,'mismatch':'0'*64,'unknown':None,'invalid':'A'*64}[state]
    r,e=_reset_op(kind,path,pages,tmp_path,loaded_pdf_sha256=loaded,require_loaded_identity=True)
    if state=='match':assert not e and rows(db)==[row for row in before if row[0]!=1]
    else:assert e and 'yeniden açın' in e and rows(db)==before and (r is None if kind=='range' else r==0)


@pytest.mark.parametrize('kind',['range','global'])
def test_reset_new_pdf_index_cannot_touch_old_session(tmp_path,monkeypatch,kind):
    import hashlib,fitz,pdfchat_ocr_compare as ocr
    path,pages=make(tmp_path,monkeypatch,['old','old2']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    replacement=tmp_path/'replacement.pdf'
    with fitz.open() as d:d.new_page();d.new_page();d.save(replacement)
    os.replace(replacement,path);new=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert old!=new
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],f'NEW {n}',1,1,0),''))
    r,e=ix.build_index(path,pages,str(tmp_path));assert not e
    db=next(p for p in (tmp_path/'cache/ocr_indexes').glob('*.sqlite3') if p.name.startswith(new))
    modify(db,["UPDATE pages SET status='failed',text='' WHERE page=1"]);before=rows(db)
    r,e=_reset_op(kind,path,pages,tmp_path,loaded_pdf_sha256=old,require_loaded_identity=True)
    assert e and 'yeniden açın' in e and rows(db)==before
    r,e=_reset_op(kind,path,pages,tmp_path,loaded_pdf_sha256=new,require_loaded_identity=True)
    assert not e and rows(db)==[row for row in before if row[0]!=1]


@pytest.mark.parametrize('kind',['range','global'])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat-file'])
def test_reset_rollback_before_commit_on_change(tmp_path,monkeypatch,kind,event):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x','y']);db=db_for(tmp_path)
    modify(db,["UPDATE pages SET status='failed',text='',error='failure' WHERE page=1"]);before=rows(db)
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();state=[False]
    if event=='same-stat-file':
        import pdfchat_ocr_compare as ocr
        fixed=ocr._stat(path);monkeypatch.setattr(ix,'_stat',lambda _:fixed);monkeypatch.setattr(reset,'_stat',lambda _:fixed)
    def progress(msg):
        if 'kaydedilmeden önce' in msg:
            state[0]=True
            if event=='same-stat-file':
                data=Path(path).read_bytes();assert data.startswith(b'%PDF-1.')
                Path(path).write_bytes(data[:7]+(b'6' if data[7:8]!=b'6' else b'7')+data[8:])
    kw=dict(loaded_pdf_sha256=sha,require_loaded_identity=True,progress=progress,
            snapshot_current=(lambda:not state[0]) if event=='snapshot' else lambda:True,
            cancelled=(lambda:state[0]) if event=='cancel' else lambda:False)
    r,e=_reset_op(kind,path,pages,tmp_path,**kw)
    assert state[0] and e and rows(db)==before
    if event=='snapshot':assert 'yeniden açın' in e
    if event=='cancel':assert 'durduruldu' in e.lower()
    if event=='same-stat-file':assert 'değişti' in e.lower()


def test_global_reset_uncertain_commit_reports_no_false_rollback(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='failed',text='' WHERE page=1"])
    original=ix._open_write
    class CommitThenFail:
        def __init__(self,conn):self.conn=conn
        def __getattr__(self,k):return getattr(self.conn,k)
        def commit(self):self.conn.commit();raise sqlite3.OperationalError('commit response lost')
    monkeypatch.setattr(ix,'_open_write',lambda *a,**kw:CommitThenFail(original(*a,**kw)))
    count,error=ix.reset_failed(path,pages,str(tmp_path))
    assert error and 'sonuç doğrulanamadı' in error and count==0 and not rows(db)


@GUI
@pytest.mark.parametrize('kind',['range','global'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','changed-after-commit'])
def test_gui_reset_identity_and_truthful_commit(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='failed',text='' WHERE page=1"]);before=rows(db)
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':'0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        module,attr=(reset,'reset_range') if kind=='range' else (ix,'reset_failed');orig=getattr(module,attr)
        def mutate(*a,**kw):
            value=orig(*a,**kw)
            if state=='changed-after-commit':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        monkeypatch.setattr(module,attr,mutate)
        w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: 1' if kind=='range' else 'OCR dizini hatalarını sıfırla');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]['content']
        if state in ('unknown','mismatch'):
            assert rows(db)==before and 'yeniden açın' in out
        elif state=='changed-after-commit':
            assert not rows(db) and 'gerçekleşmiş olabilir' in out and 'hiçbir kayıt sıfırlanmadı' not in out
        else:assert not rows(db) and ('Sıfırlanan' in out or 'sıfırlandı' in out)
    finally:w.destroy()


@pytest.mark.parametrize('kind',['range','global'])
def test_reset_guard_exception_before_file_hash_and_write(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='failed',text='' WHERE page=1"]);before=rows(db)
    module=reset if kind=='range' else ix
    monkeypatch.setattr(module,'identify_pdf',lambda *a,**kw:pytest.fail('PDF okunmamalı'))
    r,e=_reset_op(kind,path,pages,tmp_path,loaded_pdf_sha256='0'*64,require_loaded_identity=True,snapshot_current=lambda:1/0)
    assert e and 'yeniden açın' in e and rows(db)==before


@GUI
@pytest.mark.parametrize('kind',['range','global'])
def test_gui_stop_after_commit_does_not_claim_no_reset(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x']);db=db_for(tmp_path);modify(db,["UPDATE pages SET status='failed',text='' WHERE page=1"])
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);committed=threading.Event();release=threading.Event()
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));module,attr=(reset,'reset_range') if kind=='range' else (ix,'reset_failed');orig=getattr(module,attr)
        def gated(*a,**kw):
            value=orig(*a,**kw);committed.set();assert release.wait(5);return value
        monkeypatch.setattr(module,attr,gated)
        def stop_after_commit():
            if committed.is_set():w.send_btn.invoke();release.set()
            else:w.after(20,stop_after_commit)
        w.after(20,stop_after_commit);w.chat_box.insert('1.0','OCR dizini hatalarını sıfırla: 1' if kind=='range' else 'OCR dizini hatalarını sıfırla');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=15);out=w.history[-1]['content']
        assert not rows(db) and 'geri almaz' in out and 'hiçbir kayıt sıfırlanmadı' not in out
        assert ('Sıfırlanan' in out or 'sıfırlandı' in out)
    finally:release.set();w.destroy()
