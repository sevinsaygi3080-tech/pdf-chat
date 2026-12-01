"""Read-only OCR status map: complete, bounded and explicit provenance."""
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_map as mp
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index_pages_question import make,structured
from test_local_actions import GUI,setup_app,wait_for


def state(path,folder,sql):
    db=next((folder/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        for stmt in sql:c.execute(stmt)
    return db


def test_parser_valid_and_malformed_no_fallthrough():
    assert parse_local_action('OCR dizin haritası')==LocalAction('ocr_index_map')
    assert parse_local_action('Yerel OCR dizini haritası: 1–50')==LocalAction('ocr_index_map','1-50')
    assert parse_local_action('OCR dizin haritası: 7')==LocalAction('ocr_index_map','7-7')
    for s in ('OCR dizin haritası:', 'OCR dizin haritası: abc','OCR dizin haritası: 1-2-3',
              'OCR dizin haritası: 1111111','OCR dizin haritası: 1 | farklı şey'):
        assert parse_local_action(s).kind=='ocr_index_map_help'
    out=execute_local_action(LocalAction('ocr_index_map_help'),'x',1,app._physical_pdf_pages)
    assert '50 fiziksel' in out.text and 'çevrimiçi istek yapılmaz' in out.text


def test_all_statuses_and_truncated_overlap_no_ocr_or_network(tmp_path,monkeypatch):
    texts=['SECRET_A','SECRET_B','SECRET_C','SECRET_D','SECRET_E']
    path,pages=make(tmp_path,monkeypatch,texts)
    db=state(path,tmp_path,["DELETE FROM pages WHERE page=5", "UPDATE pages SET status='empty',text='' WHERE page=2",
                            "UPDATE pages SET status='failed',text='',error='SECRET_ERROR' WHERE page=3", "UPDATE pages SET truncated=1 WHERE page=4"])
    before=Path(path).read_bytes();db_before=db.read_bytes();loaded=pages.copy()
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=mp.coverage(path,pages,str(tmp_path));assert not e
    assert r.statuses==('ok','empty','failed','ok','pending') and r.truncated==(4,)
    out,src=mp.format_result(r,e)
    assert '**OCR metni kayıtlı: 2** — 1, 4' in out and '**OCR metin üretmemiş: 1** — 2' in out
    assert '**OCR hatalı/atlanan: 1** — 3' in out and '**Dizinde henüz işlenmemiş: 1** — 5' in out
    assert '**Önceden kısaltılmış OCR kaydı: 1** — 4' in out and 'alt kümesi' in out and not src
    assert all(x not in out for x in texts+['SECRET_ERROR']) and '0 API' in out and 'Yeni OCR' in out
    assert pages==loaded and Path(path).read_bytes()==before and db.read_bytes()==db_before


def test_scoped_counts_and_invalid_limits(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']*60)
    state(path,tmp_path,["DELETE FROM pages WHERE page BETWEEN 20 AND 25", "UPDATE pages SET status='empty',text='' WHERE page=15"])
    r,e=mp.coverage(path,pages,str(tmp_path),11,30);assert not e
    assert r.first==11 and r.last==30 and len(r.statuses)==20 and r.statuses.count('pending')==6 and r.statuses.count('empty')==1
    out,_=mp.format_result(r,e);assert 'kapsamda 20 / belgede 60 sayfa' in out and '20–25' in out and '15' in out
    for first,last,phrase in [(0,1,'Geçersiz'),(2,1,'Geçersiz'),(1,61,'Geçersiz'),(1,51,'en fazla 50'),(None,3,'Geçersiz')]:
        result,error=mp.coverage(path,pages,str(tmp_path),first,last);assert result is None and phrase in error


def test_global_many_ranges_reports_omissions_but_scope_view_is_complete(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']*100)
    state(path,tmp_path,["DELETE FROM pages WHERE page % 2 = 0"])
    r,e=mp.coverage(path,pages,str(tmp_path));assert not e
    out,_=mp.format_result(r,e)
    assert '50**' in out and '20 aralıkta 20 sayfa gösterilmedi' in out and '50 sayfalık aralık' in out
    r,e=mp.coverage(path,pages,str(tmp_path),51,100);assert not e
    out,_=mp.format_result(r,e);assert 'gösterilmedi' not in out and '100' in out


def test_empty_cache_wrong_engine_locked_or_corrupt_fail_safe(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);assert 'OCR dizini oluştur' in mp.coverage(path,pages,str(tmp_path/'missing'))[1]
    ident=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in mp.coverage(path,pages,str(tmp_path))[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'changed'))
    assert 'değişmiş' in mp.coverage(path,pages,str(tmp_path))[1]
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('unavailable')))
    r,e=mp.coverage(path,pages,str(tmp_path));assert not e and 'doğrulanamadı' in r.signature_state
    db=state(path,tmp_path,["UPDATE pages SET text='    '"])
    assert mp.coverage(path,pages,str(tmp_path))[0] is None


def test_cancel_and_pdf_mutation_discard_results_and_release_lock(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']*3);flag=[False]
    def progress(s):
        if 'kayıtları taranıyor' in s:flag[0]=True
    r,e=mp.coverage(path,pages,str(tmp_path),cancelled=lambda:flag[0],progress=progress)
    assert r is None and 'durduruldu' in e and not mp.coverage(path,pages,str(tmp_path))[1]
    def change(s):
        if 'yeniden doğrulanıyor' in s:
            with open(path,'ab') as f:f.write(b' ')
    r,e=mp.coverage(path,pages,str(tmp_path),progress=change)
    assert r is None and 'değişti' in e


def test_local_action_requires_valid_physical_pages_and_no_api(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    r=execute_local_action(parse_local_action('OCR dizin haritası'),structured(2),2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'OCR metni kayıtlı: 2' in r.text and not r.pages
    r=execute_local_action(parse_local_action('OCR dizin haritası'),'bad boundaries',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert 'sınırları doğrulanamadı' in r.text and not r.pages


@GUI
def test_gui_cancel_background_and_cross_pdf_rejection(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x','y']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        original=mp._hash_file;ids=[]
        def slow(*a,**k):ids.append(threading.get_ident());time.sleep(.3);return original(*a,**k)
        monkeypatch.setattr(mp,'_hash_file',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizin haritası');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizin haritası: 1-2');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


@GUI
def test_gui_switch_result_stays_in_original_pdf(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-map.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        gate=threading.Event();orig=mp.coverage
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(mp,'coverage',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(100,switch);w.chat_box.insert('1.0','OCR dizin haritası');w._send();wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=15)
        assert 'OCR metni kayıtlı: 1' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


def test_missing_empty_folder_does_not_create_cache_or_claim_pending(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);missing=tmp_path/'no-folder'
    r,e=mp.coverage(path,pages,str(missing));assert r is None and 'dizini bulunamadı' in e
    assert not missing.exists() and 'işlenmemiş' not in e


def test_engine_unavailable_multiple_different_caches_refuses_choice(tmp_path,monkeypatch):
    import shutil
    path,pages=make(tmp_path,monkeypatch,['x']);folder=tmp_path/'cache/ocr_indexes';db=next(folder.glob('*.sqlite3'))
    shutil.copyfile(db,folder/(ix.identify_pdf(path,1).pdf_hash+'-'+'b'*64+'.sqlite3'))
    monkeypatch.setattr(ix,'engine_signature',lambda:(_ for _ in ()).throw(ValueError('unavailable')))
    r,e=mp.coverage(path,pages,str(tmp_path));assert r is None and 'birden çok' in e and 'seçim yapılmadı' in e


def test_corrupt_metadata_and_invalid_status_fail_no_partial_result(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['SECRET_OCR']);db=state(path,tmp_path,["UPDATE meta SET value='invalid' WHERE key='schema'"])
    r,e=mp.coverage(path,pages,str(tmp_path));assert r is None and 'üstverisi' in e and 'SECRET_OCR' not in e
    with sqlite3.connect(db) as c:
        c.execute("UPDATE meta SET value=? WHERE key='schema'",(ix.SCHEMA,));c.execute("UPDATE pages SET status='bogus'")
    r,e=mp.coverage(path,pages,str(tmp_path));assert r is None and 'geçersiz' in e


def test_ranges_reconstructs_all_numbers_even_for_alternation():
    import random
    rng=random.Random(17)
    for _ in range(100):
        seq=[n for n in range(1,101) if rng.getrandbits(1)]
        spans=mp._ranges(seq)
        assert [n for a,b in spans for n in range(a,b+1)]==seq
        assert all(a<=b for a,b in spans)
        assert all(spans[i][1]+1<spans[i+1][0] for i in range(len(spans)-1))


@GUI
def test_gui_malformed_map_never_enters_normal_online_route(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['x']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizin haritası: yanlış');w._send();wait_for(w,lambda:len(w.history)==2)
        assert '50 fiziksel sayfa' in w.history[-1]['content'] and 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


@pytest.mark.parametrize('kind',['status','map','map-range'])
@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_status_and_map_loaded_identity_and_unknown_warning(tmp_path,monkeypatch,kind,identity):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x','y']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    args={'loaded_pdf_sha256':digest,'snapshot_current':lambda:True}
    if kind=='status':r,e=ix.status_index(path,pages,str(tmp_path),**args);out=ix.format_build(r,e)[0]
    else:r,e=mp.coverage(path,pages,str(tmp_path),*((1,1) if kind=='map-range' else ()),**args);out=mp.format_result(r,e)[0]
    if identity in ('match','unknown'):
        assert r and not e and ('kimliği bilinmiyor' in out.lower())==(identity=='unknown')
    else:assert r is None and 'yeniden açın' in e and 'OCR metni kayıtlı:' not in out


@pytest.mark.parametrize('kind',['status','map','map-range'])
def test_status_and_map_refuse_new_pdf_index_for_old_loaded_hash(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x','y']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path,'ab') as f:f.write(b' ')
    assert not ix.build_index(path,pages,str(tmp_path))[1]
    if kind=='status':r,e=ix.status_index(path,pages,str(tmp_path),loaded_pdf_sha256=old)
    else:r,e=mp.coverage(path,pages,str(tmp_path),*((1,1) if kind=='map-range' else ()),loaded_pdf_sha256=old)
    assert r is None and 'yeniden açın' in e and len(list((tmp_path/'cache/ocr_indexes').glob('*.sqlite3')))==2


@pytest.mark.parametrize('kind',['status','map','map-range'])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_status_and_map_refuse_change_on_final_progress(tmp_path,monkeypatch,kind,event):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x','y']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();flag=[False];stat=ix._stat(path)
    if event=='same-stat':
        monkeypatch.setattr(ix,'_stat',lambda p:stat);monkeypatch.setattr(mp,'_stat',lambda p:stat)
    def progress(msg):
        if 'yeniden doğrulanıyor' in msg:
            flag[0]=True
            if event=='same-stat':
                with open(path,'ab') as f:f.write(b' ')
    args=dict(loaded_pdf_sha256=sha,snapshot_current=lambda:not(flag[0] and event=='snapshot'),
              cancelled=lambda:flag[0] and event=='cancel',progress=progress)
    if kind=='status':r,e=ix.status_index(path,pages,str(tmp_path),**args)
    else:r,e=mp.coverage(path,pages,str(tmp_path),*((1,1) if kind=='map-range' else ()),**args)
    assert flag[0] and r is None and ('durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower())


@pytest.mark.parametrize('kind',['status','map'])
def test_status_and_map_snapshot_error_fails_before_hash(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['x']);broken=lambda:1/0
    module=ix if kind=='status' else mp;monkeypatch.setattr(module,'identify_pdf',lambda *a,**k:pytest.fail('hash'))
    if kind=='status':r,e=ix.status_index(path,pages,str(tmp_path),snapshot_current=broken)
    else:r,e=mp.coverage(path,pages,str(tmp_path),snapshot_current=broken)
    assert not r and 'yeniden açın' in e


@GUI
@pytest.mark.parametrize('action',['OCR dizin durumu','OCR dizin haritası','OCR dizin haritası: 1'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_status_and_map_identity_guard(tmp_path,monkeypatch,action,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        module=ix if action=='OCR dizin durumu' else mp;name='status_index' if module is ix else 'coverage';orig=getattr(module,name)
        if state=='snapshot':
            def change(*a,**k):
                result=orig(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            monkeypatch.setattr(module,name,change)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'OCR metni kayıtlı' in out or 'OCR metni kaydedilen' in out
        elif state=='unknown':assert 'kimliği bilinmiyor' in out.lower()
        else:assert 'yeniden açın' in out and 'OCR metni kayıtlı:' not in out and 'OCR metni kaydedilen:' not in out
        assert not w.history[-1]['sources'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('action',['OCR dizin durumu','OCR dizin haritası'])
def test_gui_status_map_reject_replaced_record_before_worker(tmp_path,monkeypatch,action):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['x']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));orig=w._record_user_message_for_send
        def change(*a,**k):
            out=orig(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return out
        monkeypatch.setattr(w,'_record_user_message_for_send',change)
        w.chat_box.insert('1.0',action);w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and 'OCR metni kaydedilen:' not in w.history[-1]['content'] and 'OCR metni kayıtlı:' not in w.history[-1]['content']
    finally:w.destroy()


@pytest.mark.parametrize('kind',['status','map'])
def test_status_map_missing_index_never_creates_directory_and_does_not_claim_pending(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['x']);data=tmp_path/'not-created'
    if kind=='status':r,e=ix.status_index(path,pages,str(data))
    else:r,e=mp.coverage(path,pages,str(data))
    assert not r and e and not data.exists() and 'işlenmemiş' not in e.lower()


@pytest.mark.parametrize('kind',['status','map'])
def test_status_map_cancel_after_final_hash_discards_report(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['x']);module=ix if kind=='status' else mp;original=module._hash_file;flag=[False]
    # status uses ix._hash_file for both the initial identify and final hash;
    # trigger cancellation only on the second call in that case.
    count=[0]
    def hashed_n(*a,**k):
        result=original(*a,**k);count[0]+=1
        if kind=='map' or count[0]>=2:flag[0]=True
        return result
    monkeypatch.setattr(module,'_hash_file',hashed_n)
    if kind=='status':r,e=ix.status_index(path,pages,str(tmp_path),cancelled=lambda:flag[0])
    else:r,e=mp.coverage(path,pages,str(tmp_path),cancelled=lambda:flag[0])
    assert r is None and 'durduruldu' in e.lower() and flag[0]
