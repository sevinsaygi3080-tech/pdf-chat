"""OCR triage is advice, not OCR execution or an OCR-need classifier."""
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import fitz,pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_text_ocr_coverage as coverage
import pdfchat_ocr_triage as triage
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_compare import sample
from test_pdf_quote_search import native_pdf
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for

def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()

def test_parse_valid_and_malformed_remain_local():
    assert parse_local_action('PDF OCR adayları')==LocalAction('ocr_triage')
    assert parse_local_action('yerel PDF OCR adayları: 3')==LocalAction('ocr_triage','3-3')
    assert parse_local_action('PDF OCR adayları: 1–50')==LocalAction('ocr_triage','1-50')
    for q in ('PDF OCR adayları:', 'PDF OCR adayları: a', 'PDF OCR adayları: 1-2-3', 'PDF OCR adayları: ١',
              'PDF OCR adayları: 1-\n2','PDF OCR adayları: 1\u20282','PDF OCR adayları: 1\u200b2', 'PDF OCR adayları: 1111111'):
        assert parse_local_action(q).kind=='ocr_triage_help'
    out=execute_local_action(LocalAction('ocr_triage_help'),'x',1,app._physical_pdf_pages)
    assert 'en fazla üç' in out.text and 'OCR veya çevrimiçi istek yapmaz' in out.text
    assert parse_local_action('PDF OCR kapsamı').kind=='text_ocr_coverage'


def test_only_pending_complete_empty_then_short_up_to_three(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*9,['SECRET']*9)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page IN (1,2,4,5,6,7,9)')
        c.execute("UPDATE pages SET status='failed',text='',error='SECRET_ERROR' WHERE page=3")
    texts=['x'*50,' ','', 'x'*51,'', 'x','x'*101,'','xx']
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:texts[page.number])
    monkeypatch.setattr(coverage,'MAX_PAGE_CHARS',100)
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    pdf_before=Path(path).read_bytes();db_before=db.read_bytes();p_before=pages.copy()
    r,e=triage.triage(path,pages,str(tmp_path));assert not e
    assert r.total_candidates==5 and r.candidates==((2,'boş'),(5,'boş'),(1,'kısa'))
    out,src=triage.format_result(r,e);assert not src
    assert 'aday: 5; gösterilen: 3' in out and 'Fiziksel sayfa 2' in out and 'OCR dizini oluştur: 2' in out
    assert 'Fiziksel sayfa 3:' not in out and 'Fiziksel sayfa 7:' not in out and 'Fiziksel sayfa 8:' not in out
    assert 'önem veya doğruluk sıralaması değildir' in out and 'kanıtı değildir' in out and 'SECRET' not in out
    assert 'bu rapor onları çalıştırmaz' in out and 'sonradan değişebilir' in out
    assert Path(path).read_bytes()==pdf_before and db.read_bytes()==db_before and pages==p_before


def test_scoped_order_and_no_match(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*6,['OCR']*6)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page IN (2,5)')
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:'' if page.number in (1,4) else 'long '*20)
    r,e=triage.triage(path,pages,str(tmp_path),3,6);assert not e and r.total_candidates==1 and r.candidates==((5,'boş'),)
    assert 'kapsamda 4 / belgede 6' in triage.format_result(r,e)[0]
    r,e=triage.triage(path,pages,str(tmp_path),1,1);assert not e and r.total_candidates==0
    assert 'OCR gerektirmediğini' in triage.format_result(r,e)[0]
    for a,b in [(0,1),(1,7),(2,1),(None,1)]:assert triage.triage(path,pages,str(tmp_path),a,b)[0] is None
    path2,pages2=native_pdf(tmp_path,['x']*60)
    assert '50' in triage.triage(path2,pages2,str(tmp_path),1,51)[1]


def test_no_index_is_unknown_no_suggestion_and_no_files_created(tmp_path):
    path,pages=native_pdf(tmp_path,[None,'x']);data=tmp_path/'unknown'
    r,e=triage.triage(path,pages,str(data));assert not e and r.total_candidates is None and not r.candidates
    out,src=triage.format_result(r,e)
    assert not src and 'OCR durumu bilinmiyor' in out and 'aday sayısı varsayılmadı' in out
    assert 'OCR dizini oluştur:' not in out and 'aday: 0' not in out and not data.exists()


def test_locked_corrupt_or_changed_engine_never_assume_pending(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);lockpath=next((tmp_path/'cache/ocr_indexes').glob('*.lock'))
    fd=os.open(lockpath,os.O_RDWR)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.total_candidates is None
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'different'))
    r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.total_candidates is None
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('missing')))
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='  '")
    r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.total_candidates is None
    out,_=triage.format_result(r,e);assert 'bilinmiyor' in out and 'OCR dizini oluştur:' not in out


def test_unverified_ocr_engine_is_explained_not_hidden(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages')
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('missing')))
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'')
    r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.candidates==((1,'boş'),)
    out,_=triage.format_result(r,e);assert 'motoru şu an doğrulanamadı' in out and 'OCR başlatılamayabilir' in out


def test_pdf_mutation_and_cancellation_discard_all(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['OCR']*2)
    stop=[False]
    def progress(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    r,e=triage.triage(path,pages,str(tmp_path),cancelled=lambda:stop[0],progress=progress)
    assert not r and 'durduruldu' in e and 'çevrimiçi istek yapılmadı' in triage.format_result(r,e)[0]
    old=coverage.index_map.coverage
    def changed(*a,**k):
        result=old(*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return result
    monkeypatch.setattr(coverage.index_map,'coverage',changed)
    r,e=triage.triage(path,pages,str(tmp_path));assert not r and 'değişti' in e


def test_explicit_suggested_command_only_runs_chosen_page(tmp_path,monkeypatch):
    from test_ocr_index_build_range import create_pdf,setup_fake
    path=create_pdf(tmp_path,4);calls=setup_fake(monkeypatch)
    r,e=ix.build_index(path,['x']*4,str(tmp_path),target_range=(4,4));assert not e and calls==[4]
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:'')
    candidate,e=triage.triage(path,['x']*4,str(tmp_path));assert not e and candidate.candidates==((1,'boş'),(2,'boş'),(3,'boş')) and calls==[4]
    action=parse_local_action('OCR dizini oluştur: 2')
    result=execute_local_action(action,structured(4),4,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'OCR denemesi: 1' in result.text and calls==[4,2]


@GUI
def test_gui_offline_worker_and_cross_pdf(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*2,['OCR']*2);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page=1')
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'');w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'));monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
        monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];old=triage.triage
        def monitored(*a,**k):ids.append(threading.get_ident());return old(*a,**k)
        monkeypatch.setattr(triage,'triage',monitored)
        w.chat_box.insert('1.0','PDF OCR adayları');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert ids and ids[0]!=threading.get_ident() and 'Fiziksel sayfa 1' in w.history[-1]['content']
        assert not w.history[-1]['sources'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','PDF OCR adayları');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@GUI
def test_gui_cancel_help_and_switch_document(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=fitz.Page.get_text
        def slow(*a,**k):time.sleep(.4);return old(*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','PDF OCR adayları');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','PDF OCR adayları: yanlış');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'OCR veya çevrimiçi istek yapmaz' in w.history[-1]['content']
        other='/tmp/other-ocr-triage.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        gate=threading.Event()
        def delay(*a,**k):assert gate.wait(3);return old(*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',delay)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(100,switch);w.chat_box.insert('1.0','PDF OCR adayları');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==6 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'inceleme adayları' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


@pytest.mark.parametrize('cache',['present','missing'])
@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_triage_guard_after_image_inspection_discards_result(tmp_path,monkeypatch,cache,event):
    import hashlib,pdfchat_page_image_cues as cues
    if cache=='present':
        path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);data=tmp_path
        db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
        with sqlite3.connect(db) as c:c.execute('DELETE FROM pages')
    else:path,pages=native_pdf(tmp_path,[None]);data=tmp_path/'missing'
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'')
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];orig=cues.inspect_images
    def inspected(*a,**k):
        result=orig(*a,**k);changed[0]=True;return result
    monkeypatch.setattr(cues,'inspect_images',inspected)
    r,e=triage.triage(path,pages,str(data),loaded_pdf_sha256=sha,snapshot_current=lambda:not(changed[0] and event=='snapshot'),cancelled=lambda:changed[0] and event=='cancel')
    assert changed[0] and not r and ('yeniden açın' in e if event=='snapshot' else 'durduruldu' in e)


@pytest.mark.parametrize('cache',['present','missing'])
def test_triage_snapshot_change_during_image_progress_is_terminal(tmp_path,monkeypatch,cache):
    import hashlib
    if cache=='present':
        path,pages=sample(tmp_path,monkeypatch,['N'],['OCR']);data=tmp_path
        db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
        with sqlite3.connect(db) as c:c.execute('DELETE FROM pages')
    else:path,pages=native_pdf(tmp_path,[None]);data=tmp_path/'missing'
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'')
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    def progress(msg):
        if 'görüntü yerleşimleri inceleniyor' in msg:changed[0]=True
    r,e=triage.triage(path,pages,str(data),loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and not r and 'yeniden açın' in e
