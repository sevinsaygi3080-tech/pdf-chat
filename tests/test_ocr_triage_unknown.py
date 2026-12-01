"""Without accessible OCR, show only PDF-based visual review candidates."""
from pathlib import Path
import fcntl,hashlib,os,socket,sqlite3,threading,time
import fitz,pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_ocr_triage as triage
import pdfchat_text_ocr_coverage as cov
from test_ocr_index_compare import sample
from test_pdf_quote_search import native_pdf
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for

def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_unknown_ocr_uses_only_complete_pdf_shortlist_no_file_writes(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['x']*8);data=tmp_path/'none';before=Path(path).read_bytes();loaded=pages.copy()
    monkeypatch.setattr(cov,'MAX_PAGE_CHARS',100)
    texts=['a'*50,'','x'*51,'x'*200,'',None,'x','  ']
    def fake(p,*a,**k):
        if texts[p.number] is None:raise ValueError('extract')
        return texts[p.number]
    monkeypatch.setattr(fitz.Page,'get_text',fake)
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    r,e=triage.triage(path,pages,str(data));assert not e and r.coverage.ocr is None
    assert r.total_candidates is None and not r.candidates
    assert r.total_visual==5 and r.visual_candidates==((2,'boş'),(5,'boş'),(8,'boş'))
    out,src=triage.format_result(r,e)
    assert not src and 'OCR durumu bilinmiyor' in out and 'OCR sayfa veya aday sayısı varsayılmadı' in out
    assert 'Yalnız PDF metnine göre görsel inceleme:** 5 sayfa' in out and 'gösterilen 3' in out
    assert 'Fiziksel sayfa 2' in out and 'OCR durumu bilinmiyor' in out
    assert 'Fiziksel sayfa 4' not in out and 'Fiziksel sayfa 6' not in out and 'OCR dizini oluştur' not in out
    assert 'OCR için seçim veya komut önerisi yapılmadı' in out and 'kanıtı değildir' in out
    assert Path(path).read_bytes()==before and pages==loaded and not data.exists()
    r,e=triage.triage(path,pages,str(data),3,7);assert not e
    assert r.total_visual==2 and r.visual_candidates==((5,'boş'),(7,'kısa'))


def test_unknown_ocr_no_visual_pages_not_ocr_negative(tmp_path):
    path,pages=native_pdf(tmp_path,['a'*70]);r,e=triage.triage(path,pages,str(tmp_path/'none'))
    assert not e and r.total_visual==0 and r.total_candidates is None and not r.visual_candidates
    out,_=triage.format_result(r,e)
    assert '0 sayfa; gösterilen 0' in out and 'OCR gerektirmediği' in out and 'durumu bilinmiyor' in out


@pytest.mark.parametrize('problem',['locked','bad','changed_engine'])
def test_unavailable_cache_does_not_infer_status_or_mutate(tmp_path,monkeypatch,problem):
    path,pages=sample(tmp_path,monkeypatch,['N']*3,['OCR']*3);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    if problem=='bad':
        with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='  ' WHERE page=1")
    if problem=='changed_engine':monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'other'))
    lock=None
    if problem=='locked':
        lock=os.open(next((tmp_path/'cache/ocr_indexes').glob('*.lock')),os.O_RDWR);fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    before=db.read_bytes();monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:'' if page.number==0 else 'x'*60)
    try:
        r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.total_candidates is None
        assert r.visual_candidates==((1,'boş'),) and r.total_visual==1
        out,_=triage.format_result(r,e);assert 'OCR durumu bilinmiyor' in out and 'OCR dizininde işlenmemiş' not in out
        assert 'OCR dizini oluştur' not in out and db.read_bytes()==before
    finally:
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def test_valid_ocr_index_retains_old_pending_selection_only(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*3,['OCR']*3);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page=2')
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'')
    r,e=triage.triage(path,pages,str(tmp_path));assert not e
    assert r.total_candidates==1 and r.candidates==((2,'boş'),) and r.total_visual is None and not r.visual_candidates
    out,_=triage.format_result(r,e);assert 'OCR dizini oluştur: 2' in out and 'Yalnız PDF metnine göre görsel inceleme' not in out


def test_cancel_during_fallback_selection_discards_result(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,[None,None]);orig=cov.coverage;stop=[False]
    def perform(*a,**k):
        r,e=orig(*a,**k);stop[0]=True;return r,e
    monkeypatch.setattr(cov,'coverage',perform)
    r,e=triage.triage(path,pages,str(tmp_path/'none'),cancelled=lambda:stop[0])
    assert not r and 'durduruldu' in e and 'görsel inceleme' not in triage.format_result(r,e)[0]


@GUI
def test_gui_unknown_offline_selects_visual_only_and_preserves_data(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,[None,None,'text']);data=tmp_path/'unknown';w=setup_app(monkeypatch)
    try:
        loaded=structured(3);before=Path(path).read_bytes();text_hash=hashlib.sha256(loaded.encode()).digest()
        w.pdfs[path]={'text':loaded,'name':'x.pdf','pages':3};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(data));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('ağ'))
        monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('key'))
        ids=[];old=triage.triage
        def wrapped(*a,**k):ids.append(threading.get_ident());return old(*a,**k)
        monkeypatch.setattr(triage,'triage',wrapped)
        w.chat_box.insert('1.0','PDF OCR adayları: 1-2');w._send();wait_for(w,lambda:idle(w,2),timeout=30)
        out=w.history[-1]['content']
        assert 'OCR durumu bilinmiyor' in out and 'Yalnız PDF metnine göre görsel inceleme:** 2 sayfa' in out
        assert 'Fiziksel sayfa 1' in out and 'Fiziksel sayfa 2' in out and 'OCR dizini oluştur' not in out
        assert ids and ids[0]!=threading.get_ident() and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text') and not data.exists()
        assert Path(path).read_bytes()==before and hashlib.sha256(w.pdfs[path]['text'].encode()).digest()==text_hash
    finally:w.destroy()
