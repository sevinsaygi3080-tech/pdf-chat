"""Previously saved OCR pages survive detected mid-build PDF/engine changes."""
import hashlib
from pathlib import Path
import os,select,socket,sqlite3,subprocess,sys,threading
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_map as imap
import pdfchat_ocr_compare as ocr
from test_ocr_compare import create_pdf
from test_ocr_index import setup_fake
from test_local_actions import GUI,setup_app,wait_for
from test_ocr_index_pages_question import structured


def dbpath(folder):return next((folder/'cache/ocr_indexes').glob('*.sqlite3'))
def records(path):
    with sqlite3.connect(path) as c:return c.execute('SELECT page,status,text,truncated,error FROM pages ORDER BY page').fetchall()

def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_pdf_change_preserves_old_and_earlier_new_commit(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);original=Path(path).read_bytes();pages=['x']*4;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(4,4))[1];db=dbpath(tmp_path);old=records(db)
    def process(p,ps,n):
        if n==2:
            with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],f'kayıt {n}',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',process)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3));assert not r and 'değişti' in e and 'silinmedi' in e
    rows=records(db);assert [r[0] for r in rows]==[1,4] and rows[-1]==old[0]
    Path(path).write_bytes(original)
    m,e=imap.coverage(path,pages,str(tmp_path));assert not e and m.statuses==('ok','pending','pending','ok')
    assert (db.stat().st_mode&0o777)==0o600


def test_content_hash_check_catches_mutation_even_if_stat_unreliable(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=dbpath(tmp_path);old=records(db)
    stat=ix._stat(path);monkeypatch.setattr(ix,'_stat',lambda p:stat)
    def change(p,ps,n):
        with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'discard',1,1,0),''
    monkeypatch.setattr(ix,'compare_page',change)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2))
    assert not r and 'değişti' in e and records(db)==old


def test_engine_change_rejects_current_and_retains_verified_pages(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,4);pages=['x']*4;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(4,4))[1];db=dbpath(tmp_path);old=records(db)
    n=[]
    def signatures():
        n.append(1);return (('a' if len(n)<=2 else 'b')*64,'tesseract test')
    monkeypatch.setattr(ix,'engine_signature',signatures)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3))
    assert not r and 'motoru' in e and 'değişti' in e and 'silinmedi' in e
    rows=records(db);assert [r[0] for r in rows]==[1,4] and rows[-1]==old[0]
    monkeypatch.setattr(ix,'engine_signature',lambda:('a'*64,'tesseract test'))
    m,e=imap.coverage(path,pages,str(tmp_path));assert not e and m.statuses==('ok','pending','pending','ok')


def test_engine_unavailable_or_changed_at_end_never_deletes(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);pages=['x']*2;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=dbpath(tmp_path);old=records(db);i=[]
    def signatures():
        i.append(1)
        if len(i)==3:raise ValueError('engine disappeared')
        return 'a'*64,'tesseract test'
    monkeypatch.setattr(ix,'engine_signature',signatures)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2))
    assert not r and 'doğrulanamadı' in e and 'silinmedi' in e
    rows=records(db);assert rows[0]==old[0] and [row[0] for row in rows]==[1,2]


def test_cancel_during_verification_discards_current_preserves_old(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=dbpath(tmp_path);old=records(db)
    stop=[False];original=ix._verify_build_identity;calls=[]
    def verify(*a):
        result=original(*a);calls.append(1)
        if len(calls)==1:stop[0]=True
        return result
    monkeypatch.setattr(ix,'_verify_build_identity',verify)
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2),cancelled=lambda:stop[0])
    assert not e and r.state=='cancelled' and 'son OCR sonucu kaydedilmedi' in r.detail and records(db)==old


def test_cancel_during_final_check_reports_saved_page(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,1);setup_fake(monkeypatch);stop=[False];calls=[];verify=ix._verify_build_identity
    def checked(*args):
        verify(*args);calls.append(1)
        if len(calls)==2:stop[0]=True
    monkeypatch.setattr(ix,'_verify_build_identity',checked)
    r,e=ix.build_index(path,['x'],str(tmp_path),cancelled=lambda:stop[0])
    assert not e and r.state=='cancelled' and 'kaydedilmiş sayfalar korunur' in r.detail and r.count==1
    assert [row[0] for row in records(dbpath(tmp_path))]==[1]


@pytest.mark.parametrize('commit_before_raise',[False,True])
def test_commit_exception_outcome_is_unknown_never_claim_rollback(tmp_path,monkeypatch,commit_before_raise):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=dbpath(tmp_path);old=records(db)
    real_open=ix._open_write
    class Proxy:
        def __init__(self,con):self.con=con
        def __getattr__(self,n):return getattr(self.con,n)
        def commit(self):
            if commit_before_raise:self.con.commit()
            raise sqlite3.OperationalError('uncertain commit')
    monkeypatch.setattr(ix,'_open_write',lambda *a,**k:Proxy(real_open(*a,**k)))
    r,e=ix.build_index(path,pages,str(tmp_path),target_range=(2,2))
    assert not r and 'kayıt sonucu doğrulanamadı' in e and 'haritasını kontrol' in e
    rows=records(db);assert rows[0]==old[0] and [x[0] for x in rows]==([1,2] if commit_before_raise else [1])


def test_process_termination_preserves_committed_page_and_can_resume(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    code = r"""
import sys,time
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
ix.engine_signature=lambda:('a'*64,'tesseract test')
def compare(p,ps,n):
    if n==2:
        import os
        os.write(int(sys.argv[3]),b'READY')
        time.sleep(30)
    return ocr.Comparison(n,ps[n-1],f'ocr {n}',1,1,0),''
ix.compare_page=compare
ix.build_index(sys.argv[1],['x']*3,sys.argv[2],target_range=(1,3))
"""
    env=os.environ.copy();env['PYTHONPATH']=str(Path(ix.__file__).parent)
    read_fd,write_fd=os.pipe()
    proc=subprocess.Popen([sys.executable,'-c',code,path,str(tmp_path),str(write_fd)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,pass_fds=(write_fd,))
    os.close(write_fd)
    try:
        ready,_,_=select.select([read_fd],[],[],15);assert ready and os.read(read_fd,5)==b'READY'
        proc.terminate();proc.wait(timeout=10)
        db=dbpath(tmp_path);assert [r[0] for r in records(db)]==[1]
        monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],f'ocr {n}',1,1,0),''))
        r,e=ix.build_index(path,pages,str(tmp_path),target_range=(1,3));assert not e
        assert r.scope.attempts==2 and [r[0] for r in records(db)]==[1,2,3]
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        os.close(read_fd);proc.stderr.close()


@GUI
def test_gui_engine_change_is_offline_and_reports_preserved_cache(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,3);pages=['x']*3;setup_fake(monkeypatch)
    assert not ix.build_index(path,pages,str(tmp_path),target_range=(1,1))[1];db=dbpath(tmp_path);old=records(db);calls=[]
    def signatures():calls.append(1);return (('a' if len(calls)==1 else 'b')*64,'tesseract test')
    monkeypatch.setattr(ix,'engine_signature',signatures);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(3),'name':'x.pdf','pages':3,'loaded_pdf_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('ağ'))
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        w.chat_box.insert('1.0','OCR dizini oluştur: 2');w._send();wait_for(w,lambda:idle(w,2),timeout=30)
        out=w.history[-1]['content'];assert 'motoru' in out and 'değişti' in out and 'silinmedi' in out
        assert records(db)==old and not w.history[-1]['sources'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()
