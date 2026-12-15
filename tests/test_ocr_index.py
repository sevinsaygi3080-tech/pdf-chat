"""Resumable, private, PDF/engine-bound offline OCR cache."""
import hashlib
import os
from pathlib import Path
import sqlite3
import threading
import time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_compare import create_pdf


def setup_fake(monkeypatch):
    monkeypatch.setattr(ix,'engine_signature',lambda:('a'*64,'tesseract test'))
    calls=[]
    def compare(path,pages,n):
        calls.append(n);return ocr.Comparison(n,pages[n-1],f'kadınların bilgi sayfa {n}',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',compare)
    return calls


def test_commands_and_malformed_never_route_online():
    assert parse_local_action('OCR dizini oluştur').kind=='ocr_index_build'
    assert parse_local_action('OCR dizin durumu').kind=='ocr_index_status'
    assert parse_local_action('OCR dizinini sil').kind=='ocr_index_delete'
    assert parse_local_action('OCR dizininde ara: kadınların')==LocalAction('ocr_index_search','kadınların')
    for query in ('OCR dizininde ara:','OCR dizininde ara','OCR dizininde ara: '+('x'*101)):
        assert parse_local_action(query).kind=='ocr_index_help'
    assert parse_local_action('OCR dizini nasıl çalışır?') is None


def test_cancel_resume_search_delete_are_offline_and_private(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);before=Path(path).read_bytes();pages=['a','b','c','d'];calls=setup_fake(monkeypatch);stop=[False]
    def progress(msg):
        if 'sayfa 3/' in msg:stop[0]=True
    result,error=ix.build_index(path,pages,str(tmp_path/'data'),cancelled=lambda:stop[0],progress=progress)
    assert not error and result.state=='cancelled' and (result.count,result.pending)==(2,2)
    assert calls==[1,2] # Cancellation at progress is checked before starting page 3.
    stop[0]=False
    result,error=ix.build_index(path,pages,str(tmp_path/'data'))
    assert not error and result.reused==2 and result.count==4 and result.pending==0 and calls==[1,2,3,4]
    folder=tmp_path/'data'/'cache'/'ocr_indexes';db=list(folder.glob('*.sqlite3'))
    assert len(db)==1 and (db[0].stat().st_mode&0o777)==0o600 and (folder.stat().st_mode&0o777)==0o700
    r,e=ix.search_index(path,pages,str(tmp_path/'data'),'KADINLARIN')
    assert not e and (r.count,r.hits,r.matching_pages)==(4,4,4)
    out,sources=ix.format_search(r,e)
    assert sources==(1,2,3,4) and '0 API çağrısı' in out and 'BM25/FastEmbed' in out
    assert Path(path).read_bytes()==before and not (tmp_path/'data'/'home').exists()
    count,error=ix.clear_index(path,pages,str(tmp_path/'data'))
    assert not error and count==1 and not list(folder.glob('*.sqlite3'))
    assert 'bulunamadı' in ix.search_index(path,pages,str(tmp_path/'data'),'kadınların')[1]


def test_partial_empty_skipped_and_truncated_are_disclosed(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);pages=['a']*4;setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',6)
    def fake(p,ps,n):
        if n==2:return None,'OCR bu sayfada metin üretmedi; içerik bulunmadığı anlamına gelmez.'
        if n==3:return None,'güvenli boyut sınırını aşıyor.'
        return ocr.Comparison(n,ps[n-1],'kayıtlar çok uzun',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',fake)
    r,e=ix.build_index(path,pages,str(tmp_path))
    assert not e and (r.count,r.empty,r.failed,r.pending,r.truncated)==(2,1,1,0,2)
    r,e=ix.search_index(path,pages,str(tmp_path),'kayıt')
    assert not e and r.hits==2 and (r.empty,r.failed,r.truncated)==(1,1,2)
    assert 'Kapsam uyarısı' in ix.format_search(r,e)[0]


def test_total_limit_and_reuse_skipped_pages(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch);monkeypatch.setattr(ix,'MAX_TOTAL_CHARS',30)
    r,e=ix.build_index(path,['a']*3,str(tmp_path))
    assert not e and r.state=='limit' and r.count>=1 and r.pending>=1
    assert 'sınırına' in r.detail


def test_pdf_or_engine_changed_during_build_preserves_verified_pages(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch)
    def changed(p,pages,n):
        if n==2:
            with open(p,'ab') as f:f.write(b'\n')
        return ocr.Comparison(n,pages[n-1],'sahte',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',changed)
    result,error=ix.build_index(path,['a']*3,str(tmp_path))
    assert result is None and 'değişti' in error and 'silinmedi' in error
    db=next((tmp_path/'cache'/'ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert c.execute('SELECT page FROM pages').fetchall()==[(1,)]
    sub=tmp_path/'second';sub.mkdir();path=create_pdf(sub,1);counter=[]
    def versions():
        counter.append(1);return (('a' if len(counter)==1 else 'b')*64,'version')
    monkeypatch.setattr(ix,'engine_signature',versions)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'sahte',1,1,0),''))
    result,error=ix.build_index(path,['a'],str(sub))
    assert result is None and 'değişti' in error and 'silinmedi' in error
    db=next((sub/'cache'/'ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:assert c.execute('SELECT page FROM pages').fetchall()==[]


def test_changed_pdf_or_engine_never_silently_reuses_index(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch);pages=['a']
    assert not ix.build_index(path,pages,str(tmp_path))[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'different'))
    assert 'değişmiş' in ix.search_index(path,pages,str(tmp_path),'bilgi')[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('no engine')))
    r,e=ix.search_index(path,pages,str(tmp_path),'bilgi')
    assert not e and 'doğrulanamadı' in r.signature_state
    with open(path,'ab') as f:f.write(b'\n')
    assert 'bulunamadı' in ix.search_index(path,pages,str(tmp_path),'bilgi')[1]


def test_failure_stops_but_next_build_can_continue(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch);calls=[]
    def fake(p,ps,n):
        calls.append(n)
        if n==2:return None,'Tesseract 60 saniyede tamamlanmadı; kısmi çıktı kullanılmadı.'
        return ocr.Comparison(n,ps[n-1],'hedef',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',fake)
    r,e=ix.build_index(path,['a']*3,str(tmp_path))
    assert not e and r.state=='error' and (r.count,r.failed,r.pending)==(1,1,1)
    r,e=ix.build_index(path,['a']*3,str(tmp_path))
    assert not e and calls==[1,2,3] and (r.count,r.failed,r.pending)==(2,1,0)


def test_bad_page_provenance_limits_and_concurrent_lock(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch)
    r=execute_local_action(LocalAction('ocr_index_build'),'belirsiz',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'sınırları doğrulanamadı' in r.text
    result,error=ix.search_index(path,['a'],str(tmp_path),'')
    assert result is None and 'ifade' in error
    identity=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),identity.pdf_hash)
    try:
        assert 'başka bir OCR' in ix.build_index(path,['a'],str(tmp_path))[1]
        assert 'başka bir OCR' in ix.clear_index(path,['a'],str(tmp_path))[1]
    finally:import fcntl;fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_gui_build_stop_resume_search_and_cross_pdf_no_network(tmp_path,monkeypatch):
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path,3);w=setup_app(monkeypatch)
    try:
        pages='\f'.join(f'--- Sayfa {n} ---\nmetin {n}' for n in range(1,4));w.pdfs[path]={'text':pages,'name':'x.pdf','pages':3,'loaded_pdf_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path/'data'));setup_fake(monkeypatch)
        ids=[];started=threading.Event()
        def slow(p,ps,n):
            started.set();ids.append(threading.get_ident());time.sleep(.25)
            return ocr.Comparison(n,ps[n-1],f'kadınların yerel {n}',1,1,0),''
        monkeypatch.setattr(ix,'compare_page',slow)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar istenmemeli'))
        ticks=[]
        def stop_after_start():
            if started.is_set():
                ticks.append(len(w.history));w.send_btn.invoke()
            else:
                w.after(20,stop_after_start)
        w.after(20,stop_after_start)
        w.chat_box.insert('1.0','OCR dizini oluştur');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=15)
        assert ids and ids[0]!=threading.get_ident() and ticks==[1]
        assert 'Durduruldu' in w.history[-1]['content']
        w.chat_box.insert('1.0','OCR dizini oluştur');w._send();wait_for(w,lambda:len(w.history)==4 and not app.lock_mgr._locks['send'][1].locked(),timeout=15)
        assert 'OCR metni kaydedilen: 3' in w.history[-1]['content']
        w.chat_box.insert('1.0','OCR dizininde ara: kadınların');w._send();wait_for(w,lambda:len(w.history)==6 and not app.lock_mgr._locks['send'][1].locked(),timeout=15)
        assert w.history[-1]['sources']==[1,2,3] and '3 eşleşme' in w.history[-1]['content'] and w.pdfs[path]['text']==pages
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizini oluştur');w._send();wait_for(w,lambda:len(w.history)==8 and not app.lock_mgr._locks['send'][1].locked())
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_corrupt_cache_page_numbers_and_nul_cannot_invent_sources(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch)
    assert not ix.build_index(path,['a'],str(tmp_path))[1]
    db=next((tmp_path/'cache'/'ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as con:con.execute("INSERT INTO pages VALUES (9,'ok','hedef',0,'')")
    r,e=ix.search_index(path,['a'],str(tmp_path),'hedef')
    assert r is None and 'geçersiz' in e and not ix.format_search(r,e)[1]
    with sqlite3.connect(db) as con:
        con.execute('DELETE FROM pages WHERE page=9')
        con.execute('UPDATE pages SET text=? WHERE page=1',('a\x00b',))
    assert 'geçersiz' in ix.search_index(path,['a'],str(tmp_path),'a')[1]


def test_symlink_cache_cannot_overwrite_external_file(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch)
    ident=ix.identify_pdf(path,1);folder=ix._folder(str(tmp_path),True)
    target=tmp_path/'valuable.txt';target.write_text('safe')
    (folder/(ident.pdf_hash+'-'+('a'*64)+'.sqlite3')).symlink_to(target)
    result,error=ix.build_index(path,['a'],str(tmp_path))
    assert result is None and error and target.read_text()=='safe'


def test_cache_reopens_in_new_process_without_pickles(tmp_path,monkeypatch):
    import sys,subprocess
    path=create_pdf(tmp_path);setup_fake(monkeypatch)
    assert not ix.build_index(path,['a'],str(tmp_path))[1]
    code=("import sys; import pdfchat_ocr_index as i; "
          "i.engine_signature=lambda:('a'*64,'tesseract test'); "
          "r,e=i.search_index(sys.argv[1],['a'],sys.argv[2],'kadınların'); "
          "assert not e and r.hits==1 and r.rows[0].page==1")
    env=os.environ.copy();env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
    run=subprocess.run([sys.executable,'-c',code,path,str(tmp_path)],env=env,capture_output=True,text=True,timeout=20)
    assert run.returncode==0,run.stderr


def test_multiple_engine_versions_are_not_mixed_and_can_all_be_deleted(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch);pages=['a']
    assert not ix.build_index(path,pages,str(tmp_path))[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'new version'))
    assert not ix.build_index(path,pages,str(tmp_path))[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('no engine')))
    result,error=ix.search_index(path,pages,str(tmp_path),'bilgi')
    assert result is None and 'birden çok eski dizin' in error
    count,error=ix.clear_index(path,pages,str(tmp_path))
    assert not error and count==2


def test_metadata_engine_filename_mismatch_rejected(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch)
    assert not ix.build_index(path,['a'],str(tmp_path))[1]
    db=next((tmp_path/'cache'/'ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as con:con.execute('UPDATE meta SET value=? WHERE key=?',('b'*64,'engine'))
    r,e=ix.search_index(path,['a'],str(tmp_path),'kadınların')
    assert r is None and 'üstverisi uyuşmuyor' in e


def test_reset_only_failed_and_empty_then_resume(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);setup_fake(monkeypatch);calls=[]
    def broken(p,ps,n):
        calls.append(n)
        if n==2:return None,'OCR bu sayfada metin üretmedi'
        if n==3:return None,'boyut sınırını aşıyor'
        return ocr.Comparison(n,ps[n-1],'başarılı',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',broken)
    r,e=ix.build_index(path,['a']*3,str(tmp_path))
    assert not e and (r.count,r.empty,r.failed)==(1,1,1)
    count,error=ix.reset_failed(path,['a']*3,str(tmp_path))
    assert not error and count==2
    r,e=ix.status_index(path,['a']*3,str(tmp_path))
    assert not e and (r.count,r.pending)==(1,2)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'yeni',1,1,0),''))
    r,e=ix.build_index(path,['a']*3,str(tmp_path))
    assert not e and r.reused==1 and r.count==3
    assert parse_local_action('OCR dizini hatalarını sıfırla').kind=='ocr_index_reset'


def test_search_and_status_cannot_race_active_build_or_delete(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);setup_fake(monkeypatch);pages=['a']
    assert not ix.build_index(path,pages,str(tmp_path))[1]
    identity=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),identity.pdf_hash)
    try:
        assert 'başka bir OCR' in ix.search_index(path,pages,str(tmp_path),'kadınların')[1]
        assert 'başka bir OCR' in ix.status_index(path,pages,str(tmp_path))[1]
    finally:import fcntl;fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    assert not ix.search_index(path,pages,str(tmp_path),'kadınların')[1]


def test_local_reset_requires_no_key_and_preserves_success(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);setup_fake(monkeypatch)
    def some(p,ps,n):
        return (ocr.Comparison(n,ps[n-1],'başarılı',1,1,0),'') if n==1 else (None,'OCR metin üretmedi')
    monkeypatch.setattr(ix,'compare_page',some)
    assert not ix.build_index(path,['a','b'],str(tmp_path))[1]
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı'))
    text='--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb'
    out=execute_local_action(parse_local_action('OCR dizini hatalarını sıfırla'),text,2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert '1 boş/hatalı sayfa' in out.text and 'başarılı sayfalar korundu' in out.text
    r,e=ix.status_index(path,['a','b'],str(tmp_path))
    assert not e and r.count==1 and r.pending==1


def _valid_db_files(folder):return sorted((folder/'cache/ocr_indexes').glob('*.sqlite3'))


@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
def test_delete_requires_known_loaded_pdf_before_removal(tmp_path,monkeypatch,state):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    files=_valid_db_files(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    loaded={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state]
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=loaded,require_loaded_identity=True)
    if state=='match':assert count==1 and not e and not _valid_db_files(tmp_path)
    else:assert count==0 and e and 'yeniden açın' in e and _valid_db_files(tmp_path)==files


def test_delete_refuses_new_pdf_with_new_valid_cache(tmp_path,monkeypatch):
    import hashlib,fitz
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    old=hashlib.sha256(Path(path).read_bytes()).hexdigest();other=tmp_path/'new.pdf'
    with fitz.open() as d:p=d.new_page();p.insert_text((30,50),'new document');d.save(other)
    os.replace(other,path);new=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert new!=old
    assert not ix.build_index(path,pages,str(tmp_path))[1];before=_valid_db_files(tmp_path)
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=old,require_loaded_identity=True)
    assert not count and 'yeniden açın' in e and _valid_db_files(tmp_path)==before
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=new,require_loaded_identity=True)
    assert count==1 and not e and [p for p in before if p.name.startswith(old)]==_valid_db_files(tmp_path)


@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_delete_preflight_rejects_change_without_removing_databases(tmp_path,monkeypatch,event):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    original=_valid_db_files(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    if event=='same-stat':
        frozen=ocr._stat(path);monkeypatch.setattr(ix,'_stat',lambda _:frozen)
    def progress(message):
        if 'silinmeden önce' in message:
            changed[0]=True
            if event=='same-stat':
                data=Path(path).read_bytes();assert data.startswith(b'%PDF-1.')
                Path(path).write_bytes(data[:7]+(b'6' if data[7:8]!=b'6' else b'7')+data[8:])
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,progress=progress,
        snapshot_current=(lambda:not changed[0]) if event=='snapshot' else lambda:True,
        cancelled=(lambda:changed[0]) if event=='cancel' else lambda:False)
    assert changed[0] and not count and e and _valid_db_files(tmp_path)==original
    if event=='snapshot':assert 'yeniden açın' in e
    if event=='cancel':assert 'durduruldu' in e.lower()
    if event=='same-stat':assert 'değişti' in e.lower()


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_delete_interrupted_after_first_file_reports_partial(tmp_path,monkeypatch,event):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'new engine'));assert not ix.build_index(path,pages,str(tmp_path))[1]
    before=_valid_db_files(tmp_path);assert len(before)==2;sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];real=Path.unlink
    def unlink(self,*a,**kw):
        value=real(self,*a,**kw)
        if self.suffix=='.sqlite3':changed[0]=True
        return value
    monkeypatch.setattr(Path,'unlink',unlink)
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,
        snapshot_current=(lambda:not changed[0]) if event=='snapshot' else lambda:True,
        cancelled=(lambda:changed[0]) if event=='cancel' else lambda:False)
    assert changed[0] and count==1 and len(_valid_db_files(tmp_path))==1 and '1' in e and 'silindi' in e.lower() and 'hiçbir' not in e.lower()


def test_delete_unlink_error_after_removal_reports_uncertainty(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();real=Path.unlink
    def unlink(self,*a,**kw):
        if self.suffix=='.sqlite3':real(self,*a,**kw);raise OSError('simulated unknown state')
        return real(self,*a,**kw)
    monkeypatch.setattr(Path,'unlink',unlink)
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True)
    assert not count and not _valid_db_files(tmp_path) and 'belirsiz' in e.lower() and 'silinmedi' not in e.lower()


def test_delete_rechecks_hash_exactly_once_before_mutation(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();real=ix._hash_file;calls=[]
    def tracked(*a,**kw):calls.append(1);return real(*a,**kw)
    monkeypatch.setattr(ix,'_hash_file',tracked)
    count,e=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True)
    assert count==1 and not e and len(calls)==2


from test_local_actions import GUI,setup_app,wait_for

@GUI
@pytest.mark.parametrize('state',['match','unknown','mismatch','changed-after-delete'])
def test_gui_delete_identity_and_truthful_status(tmp_path,monkeypatch,state):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    before=_valid_db_files(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na','name':'x.pdf','pages':1,'loaded_pdf_sha256':'0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));tokens=[]
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:(tokens.append(1) or None));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        orig=ix.clear_index
        def mutate(*a,**kw):
            value=orig(*a,**kw)
            if state=='changed-after-delete':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        monkeypatch.setattr(ix,'clear_index',mutate)
        w.chat_box.insert('1.0','OCR dizinini sil');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();text=w.history[-1]['content']
        if state in ('unknown','mismatch'):assert _valid_db_files(tmp_path)==before and 'yeniden açın' in text
        elif state=='changed-after-delete':assert not _valid_db_files(tmp_path) and 'silme gerçekleşmiş olabilir' in text.lower()
        else:assert not _valid_db_files(tmp_path) and '1 yerel OCR dizini silindi' in text
        assert not tokens
    finally:w.destroy()


@GUI
def test_gui_stop_after_delete_reports_actual_outcome(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch);committed=threading.Event();release=threading.Event()
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na','name':'x.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));original=ix.clear_index
        def delayed(*a,**kw):result=original(*a,**kw);committed.set();assert release.wait(5);return result
        monkeypatch.setattr(ix,'clear_index',delayed)
        def stop_after_delete():
            if committed.is_set():w.send_btn.invoke();release.set()
            else:w.after(20,stop_after_delete)
        w.after(20,stop_after_delete);w.chat_box.insert('1.0','OCR dizinini sil');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        out=w.history[-1]['content'];assert not _valid_db_files(tmp_path) and '1 yerel OCR dizini silindi' in out and 'geri almaz' in out
    finally:release.set();w.destroy()


def test_delete_unknown_or_snapshot_exception_fails_before_hash(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1];before=_valid_db_files(tmp_path)
    monkeypatch.setattr(ix,'identify_pdf',lambda *a,**k:pytest.fail('PDF hashlenmemeli'))
    for sha,callback in ((None,lambda:True),('0'*64,lambda:1/0)):
        count,error=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,snapshot_current=callback)
        assert not count and 'yeniden açın' in error and _valid_db_files(tmp_path)==before


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_delete_checks_after_final_progress_before_first_file(tmp_path,monkeypatch,event):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    before=_valid_db_files(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    def progress(msg):
        if 'dosyaları siliniyor' in msg:changed[0]=True
    count,error=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,progress=progress,
        cancelled=(lambda:changed[0]) if event=='cancel' else lambda:False,
        snapshot_current=(lambda:not changed[0]) if event=='snapshot' else lambda:True)
    assert changed[0] and not count and error and _valid_db_files(tmp_path)==before and 'silinmedi' in error.lower()


def test_delete_refuses_lock_contention_without_mutation(tmp_path,monkeypatch):
    import hashlib,fcntl
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    before=_valid_db_files(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();fd=ix._locked(str(tmp_path),sha)
    try:
        count,error=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True)
        assert not count and 'başka bir OCR' in error and _valid_db_files(tmp_path)==before
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)


def test_delete_callback_exception_after_deletion_is_reported_as_partial(tmp_path,monkeypatch):
    import hashlib
    path=create_pdf(tmp_path);pages=['a'];setup_fake(monkeypatch);assert not ix.build_index(path,pages,str(tmp_path))[1]
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();first=_valid_db_files(tmp_path)[0]
    second=first.with_name(sha+'-zzzz.sqlite3');second.write_bytes(first.read_bytes())
    def cancelled():
        if not first.exists():raise KeyError('iptal denetimi')
        return False
    count,error=ix.clear_index(path,pages,str(tmp_path),loaded_pdf_sha256=sha,require_loaded_identity=True,cancelled=cancelled)
    assert count==1 and not first.exists() and second.exists() and '1' in error and 'belirsiz' in error
