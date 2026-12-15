"""Bounded targeted OCR builds: only requested missing pages are processed."""
import hashlib
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index_map as mp
import pdfchat_ocr_index_reset_range as reset
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_compare import create_pdf
from test_ocr_index import setup_fake
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def test_parser_and_malformed_are_offline():
    assert parse_local_action('OCR dizini oluştur')==LocalAction('ocr_index_build')
    assert parse_local_action('OCR dizini oluştur: 22')==LocalAction('ocr_index_build_range','22-22')
    assert parse_local_action('Yerel OCR dizini oluştur: 22–24')==LocalAction('ocr_index_build_range','22-24')
    for q in ('OCR dizini oluştur:', 'OCR dizini oluştur: x','OCR dizini oluştur: 1-2-3','OCR dizini oluştur: 1234567'):
        assert parse_local_action(q).kind=='ocr_index_build_help'
    out=execute_local_action(LocalAction('ocr_index_build_help'),'x',1,app._physical_pdf_pages)
    assert 'en fazla 3 fiziksel' in out.text and 'tüm belgeyi' in out.text and 'çevrimiçi istek yapılmaz' in out.text.lower()


def test_only_selected_pages_and_resumption_preserve_other_records(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,6);pages=['x']*6;calls=setup_fake(monkeypatch);before=Path(path).read_bytes()
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,4));assert not e and calls==[2,3,4]
    assert (r.count,r.pending,r.scope.first,r.scope.last,r.scope.attempts)==(3,3,2,4,3)
    assert all(p.status=='ok' and not p.preexisting for p in r.scope.pages)
    assert mp.coverage(path,pages,str(tmp_path))[0].statuses==('pending','ok','ok','ok','pending','pending')
    out,src=ix.format_build(r,e)
    assert 'İstenen fiziksel sayfalar: 2–4' in out and 'OCR denemesi: 3' in out and 'işlenmemiş 3' in out
    assert 'Yalnız seçilen' in out and '0 API çağrısı' in out and not src
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:previous=c.execute('SELECT page,status,text,truncated,error FROM pages ORDER BY page').fetchall()
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3));assert not e and calls==[2,3,4,1]
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT page,status,text,truncated,error FROM pages WHERE page IN (2,3,4) ORDER BY page').fetchall()==previous
    assert r.scope.attempts==1 and [p.preexisting for p in r.scope.pages]==[False,True,True]
    assert '2: OCR metni kayıtlı [önceki kayıt korundu]' in ix.format_build(r,e)[0]
    assert Path(path).read_bytes()==before and pages==['x']*6


def test_empty_failed_skipped_until_targeted_reset_then_retry(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,5);pages=['x']*5;setup_fake(monkeypatch);calls=[]
    def process(p,ps,n):
        calls.append(n)
        if n==2:return None,'OCR bu sayfada metin üretmedi.'
        if n==3:return None,'güvenli boyut sınırını aşıyor.'
        return ocr.Comparison(n,ps[n-1],f'OCR{n}',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',process)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3));assert not e and calls==[1,2,3]
    assert [p.status for p in r.scope.pages]==['ok','empty','failed']
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3));assert not e and r.scope.attempts==0 and calls==[1,2,3]
    out,_=ix.format_build(r,e);assert '2: OCR metin üretmemiş [önceki kayıt korundu]' in out and '3: OCR hatalı/atlanan' in out
    rr,e=reset.reset_range(path,pages,str(tmp_path),2,2);assert not e and rr.empty==(2,)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(calls.append(n) or (ocr.Comparison(n,ps[n-1],'YENİ OCR',1,1,0),'')))
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,3));assert not e and calls==[1,2,3,2]
    assert [p.status for p in r.scope.pages]==['ok','failed'] and r.scope.attempts==1
    assert mp.coverage(path,pages,str(tmp_path))[0].statuses==('ok','ok','failed','pending','pending')


def test_invalid_range_rejected_before_ocr_and_cache_creation(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,5);pages=['x']*5;calls=setup_fake(monkeypatch);data=tmp_path/'none'
    for selection in [(0,1),(2,1),(1,6),(1,4),(True,2),('1',2),(1,),42]:
        r,e=ix.build_index(path,pages,str(data),target_range=selection)
        assert r is None and 'çevrimiçi istek yapılmadı' in e.lower()
    assert not calls and not data.exists()


def test_cancel_before_page_and_inflight_no_result_saved(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,5);pages=['x']*5;calls=setup_fake(monkeypatch);stop=[False]
    def progress(msg):
        if 'sayfa 3/' in msg:stop[0]=True
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,4),cancelled=lambda:stop[0],progress=progress)
    assert not e and r.state=='cancelled' and calls==[2] and r.scope.attempts==1
    assert [p.status for p in r.scope.pages]==['ok','pending','pending']
    stop[0]=False
    def inflight(p,ps,n):calls.append(n);stop[0]=True;return ocr.Comparison(n,ps[n-1],'discard',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',inflight)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(3,4),cancelled=lambda:stop[0]);assert not e
    assert r.state=='cancelled' and r.scope.attempts==1 and calls==[2,3] and [p.status for p in r.scope.pages]==['pending','pending']
    assert 'son OCR sonucu kaydedilmedi' in ix.format_build(r,e)[0]


def test_error_stops_with_explicit_pending_and_no_substitution(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,5);pages=['x']*5;setup_fake(monkeypatch);calls=[]
    def fail(p,ps,n):calls.append(n);return None,'Sayfada beklenmeyen OCR hatası.'
    monkeypatch.setattr(ix,'compare_page',fail)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,4));assert not e and r.state=='error' and calls==[2]
    assert [p.status for p in r.scope.pages]==['failed','pending','pending'] and r.scope.attempts==1
    assert 'İşlem durdu' in ix.format_build(r,e)[0]


def test_limits_truncation_are_scoped_but_global_budget(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,5);pages=['x']*5;setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',5);monkeypatch.setattr(ix,'MAX_TOTAL_CHARS',10)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'123456789',1,1,0),''))
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,4));assert not e and r.state=='limit'
    assert [p.status for p in r.scope.pages]==['ok','ok','pending'] and r.scope.pages[0].truncated and r.scope.attempts==3
    assert '20 milyon OCR karakteri sınırına' in r.detail and 'kayıt kısaltıldı' in ix.format_build(r,e)[0]


def test_existing_corrupt_selected_record_rejected_before_ocr(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;calls=setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='    ' WHERE page=1")
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3))
    assert r is None and 'geçersiz' in e and calls==[1]


def test_lock_and_pdf_mutation_do_not_mix_cache(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);pages=['x']*4;calls=setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1]
    ident=ix.identify_pdf(path,4);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in ix.build_index(path,pages,str(tmp_path),target_range=(2,2))[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    def mutate(p,ps,n):
        with open(path,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'x',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',mutate)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2));assert r is None and 'değişti' in e
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert [r[0] for r in c.execute('SELECT page FROM pages')]==[1]


def test_local_action_and_bad_page_boundaries(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch)
    r=execute_local_action(parse_local_action('OCR dizini oluştur: 2'),structured(3),3,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert '2–2' in r.text and 'OCR denemesi: 1' in r.text and not r.pages
    r=execute_local_action(parse_local_action('OCR dizini oluştur: 2'),'bad',3,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'sınırları doğrulanamadı' in r.text


@GUI
def test_gui_build_selected_background_and_cross_pdf(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);calls=setup_fake(monkeypatch);ids=[];orig=ix.compare_page
    def monitored(*a,**k):ids.append(threading.get_ident());return orig(*a,**k)
    monkeypatch.setattr(ix,'compare_page',monitored);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(4),'name':'x.pdf','pages':4,'loaded_pdf_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizini oluştur: 2-3');w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        assert calls==[2,3] and ids[0]!=threading.get_ident() and 'OCR denemesi: 2' in w.history[-1]['content']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizini oluştur: 4');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and calls==[2,3]
    finally:w.destroy()


@GUI
def test_gui_cancel_inflight_discards_current_and_malformed_never_api(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch);calls=[];started=threading.Event()
    def slow(p,ps,n):started.set();calls.append(n);time.sleep(.35);return ocr.Comparison(n,ps[n-1],'OCR metni',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',slow);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(3),'name':'x.pdf','pages':3,'loaded_pdf_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        def stop_after_start():
            if started.is_set():w.send_btn.invoke()
            else:w.after(20,stop_after_start)
        w.after(20,stop_after_start);w.chat_box.insert('1.0','OCR dizini oluştur: 2-3');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert calls==[2] and 'son OCR sonucu kaydedilmedi' in w.history[-1]['content']
        assert mp.coverage(path,['x']*3,str(tmp_path))[0].statuses==('pending','pending','pending')
        w.chat_box.insert('1.0','OCR dizini oluştur: xx');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'en fazla 3 fiziksel' in w.history[-1]['content'] and calls==[2]
    finally:w.destroy()


def test_changed_engine_after_selected_ocr_preserves_previous_records(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1]
    n=[]
    def versions():n.append(1);return (('a' if len(n)==1 else 'b')*64,'tesseract test')
    monkeypatch.setattr(ix,'engine_signature',versions)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2))
    assert r is None and 'motoru' in e and 'değişti' in e
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert [r[0] for r in c.execute('SELECT page FROM pages')]==[1]


@GUI
def test_gui_switch_result_goes_to_original_document(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);setup_fake(monkeypatch);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2,'loaded_pdf_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-build.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        gate=threading.Event();orig=ix.compare_page
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(ix,'compare_page',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizini oluştur: 2');w._send();wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=15)
        assert 'OCR denemesi: 1' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


@pytest.mark.parametrize('kind',['all','range'])
@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_build_identity_required_before_index_or_ocr(tmp_path,monkeypatch,kind,identity):
    import hashlib
    path=create_pdf(tmp_path,2);pages=['x']*2;calls=setup_fake(monkeypatch);data=tmp_path/'isolated'
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    loaded={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    r,e=ix.build_index(path,pages,str(data),target_range=(1,1) if kind=='range' else None,
                       loaded_pdf_sha256=loaded,require_loaded_identity=True)
    if identity=='match':assert not e and calls
    else:assert r is None and 'yeniden açın' in e and not calls and not data.exists()


@pytest.mark.parametrize('phase',['progress','ocr','verify'])
def test_build_snapshot_change_discards_current_preserves_previous(tmp_path,monkeypatch,phase):
    import hashlib
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'));current=[True]
    orig_compare=ix.compare_page;orig_verify=ix._verify_build_identity;calls=[]
    def compare(*a):
        calls.append(a[2]);out=orig_compare(*a)
        if phase=='ocr':current[0]=False
        return out
    def verify(*a):
        out=orig_verify(*a)
        if phase=='verify':current[0]=False
        return out
    def progress(msg):
        if phase=='progress' and 'sayfa 2/' in msg:current[0]=False
    monkeypatch.setattr(ix,'compare_page',compare);monkeypatch.setattr(ix,'_verify_build_identity',verify)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,3),loaded_pdf_sha256=sha,
                       require_loaded_identity=True,snapshot_current=lambda:current[0],progress=progress)
    assert not r and 'değişti' in e and 'silinmedi' in e
    with sqlite3.connect(db) as c:assert [x[0] for x in c.execute('SELECT page FROM pages')]==[1]
    if phase=='progress':assert not calls


def test_build_snapshot_change_after_first_commit_preserves_first(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();current=[True]
    def progress(msg):
        if 'sayfa 2/' in msg:current[0]=False
    r,e=ix.build_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,
                       snapshot_current=lambda:current[0],progress=progress)
    assert not r and 'değişti' in e and 'silinmedi' in e
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert [x[0] for x in c.execute('SELECT page FROM pages')]==[1]


@pytest.mark.parametrize('action',['OCR dizini oluştur','OCR dizini oluştur: 1'])
def test_build_local_action_requires_identity_and_unknown_compatibility_warns(tmp_path,monkeypatch,action):
    path=create_pdf(tmp_path,1);calls=setup_fake(monkeypatch);data=tmp_path/'data';cmd=parse_local_action(action)
    out=execute_local_action(cmd,structured(1),1,app._physical_pdf_pages,pdf_path=path,data_dir=str(data),require_loaded_identity=True)
    assert 'yeniden açın' in out.text and not calls and not data.exists()
    out=execute_local_action(cmd,structured(1),1,app._physical_pdf_pages,pdf_path=path,data_dir=str(data))
    assert calls==[1] and 'kimliği bilinmiyor' in out.text


@GUI
@pytest.mark.parametrize('action',['OCR dizini oluştur','OCR dizini oluştur: 1'])
@pytest.mark.parametrize('state',['unknown','mismatch','match','snapshot_after_commit'])
def test_gui_build_identity_fail_closed_and_post_commit_report(tmp_path,monkeypatch,action,state):
    import hashlib
    path=create_pdf(tmp_path,1);calls=setup_fake(monkeypatch);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        if state=='snapshot_after_commit':
            commit=ix._commit_build_page
            def mutate(*a,**k):
                out=commit(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return out
            monkeypatch.setattr(ix,'_commit_build_page',mutate)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        out=w.history[-1]['content']
        if state in ('unknown','mismatch'):assert 'yeniden açın' in out and not calls and not list((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
        elif state=='match':assert calls==[1] and 'OCR metni' in out
        else:assert calls==[1] and 'değişti' in out and ('kaydedilmiş olabilir' in out or 'kaydedilmiş' in out) and 'kontrol' in out
    finally:w.destroy()


@pytest.mark.parametrize('event',['snapshot','cancel','rollback_error'])
def test_build_guard_after_insert_rolls_back_or_reports_unknown(tmp_path,monkeypatch,event):
    path=create_pdf(tmp_path,2);pages=['x']*2;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();flag=[False];real=ix._open_write
    class Proxy:
        def __init__(self,con):self.con=con
        def __getattr__(self,n):return getattr(self.con,n)
        def execute(self,sql,*args):
            out=self.con.execute(sql,*args)
            if sql.startswith('INSERT INTO pages'):flag[0]=True
            return out
        def rollback(self):
            if event=='rollback_error':raise sqlite3.OperationalError('rollback error')
            return self.con.rollback()
    monkeypatch.setattr(ix,'_open_write',lambda *a,**k:Proxy(real(*a,**k)))
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2),loaded_pdf_sha256=sha,require_loaded_identity=True,
        cancelled=lambda:event=='cancel' and flag[0],snapshot_current=lambda:not(flag[0] and event in ('snapshot','rollback_error')))
    assert not r and flag[0]
    if event=='rollback_error':assert 'kayıt sonucu doğrulanamadı' in e
    elif event=='snapshot':assert 'değişti' in e and 'silinmedi' in e
    else:assert 'iptal' in e and 'korunur' in e
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert [x[0] for x in c.execute('SELECT page FROM pages')]==[1]


def test_build_guard_during_engine_check_prevents_cache_creation(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,1);calls=setup_fake(monkeypatch);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();current=[True];data=tmp_path/'data'
    def engine():current[0]=False;return 'a'*64,'test'
    monkeypatch.setattr(ix,'engine_signature',engine)
    r,e=ix.build_index(path,['x'],str(data),loaded_pdf_sha256=sha,require_loaded_identity=True,snapshot_current=lambda:current[0])
    assert not r and 'değişti' in e and not data.exists() and not calls


def test_build_same_stat_changed_pdf_never_commits_current_page(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);pages=['x']*2;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stat=ix._stat(path);monkeypatch.setattr(ix,'_stat',lambda p:stat)
    def mutate(p,ps,n):
        with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'wrong',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',mutate)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2),loaded_pdf_sha256=sha,require_loaded_identity=True)
    assert not r and 'değişti' in e and 'silinmedi' in e
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert [x[0] for x in c.execute('SELECT page FROM pages')]==[1]


@GUI
def test_gui_build_record_replaced_before_worker_even_if_values_same(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,1);calls=setup_fake(monkeypatch);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));original=w._record_user_message_for_send
        def changed(*a,**k):
            out=original(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return out
        monkeypatch.setattr(w,'_record_user_message_for_send',changed)
        w.chat_box.insert('1.0','OCR dizini oluştur: 1');w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        assert 'değişti' in w.history[-1]['content'] and not calls and not list((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    finally:w.destroy()
