"""Cautious physical page-set comparison of native and cached OCR candidates."""
from pathlib import Path
import fcntl,os,socket,sqlite3,threading,time
import fitz,pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_quote_search as osrch
import pdfchat_pdf_quote_search as psrch
import pdfchat_quote_sources_compare as cmp
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_compare import sample
from test_pdf_quote_search import native_pdf
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_malformed_help_and_other_searches():
    assert parse_local_action('Alıntı kaynaklarını karşılaştır: soru | devam')==LocalAction('quote_sources_compare','soru | devam')
    assert parse_local_action('yerel Alıntı kaynaklarını karşılaştır: alıntı')==LocalAction('quote_sources_compare','alıntı')
    for q in ('Alıntı kaynaklarını karşılaştır','Alıntı kaynaklarını karşılaştır:', 'Alıntı kaynaklarını karşılaştır alıntı',
              'Alıntı kaynaklarını karşılaştır: '+('a'*501),'Alıntı kaynaklarını karşılaştır: a\nb',
              'Alıntı kaynaklarını karşılaştır: a\u2028b','Alıntı kaynaklarını karşılaştır:\nalıntı'):
        assert parse_local_action(q).kind=='quote_sources_compare_help'
    r=execute_local_action(LocalAction('quote_sources_compare_help'),'x',1,app._physical_pdf_pages)
    assert 'yeni OCR veya çevrimiçi istek yapılmaz' in r.text and 'sohbet geçmişinde' in r.text
    assert parse_local_action('PDF metninde alıntı ara: metin').kind=='pdf_quote_search'
    assert parse_local_action('OCR dizininde alıntı ara: metin').kind=='ocr_index_quote_search'


def test_independent_sets_counts_and_scope_without_network(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['target','target','no','no'],['target','other','target','other'])
    before=Path(path).read_bytes();db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'));dbbefore=db.read_bytes();old=pages.copy()
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e
    assert r.pdf.pdf_hash==r.ocr.pdf_hash and r.pdf.pdf_stat==r.ocr.pdf_stat
    assert r.pdf.matching_pages==(1,2) and r.ocr.matched_pages==(1,3)
    assert r.both==(1,) and r.pdf_not_ocr==(2,) and r.ocr_not_pdf==(3,)
    assert (r.pdf.exact_hits,r.ocr.exact_hits)==(2,2)
    out,src=cmp.format_result(r,e)
    assert src==(1,2,3) and '0 API' in out and 'Her iki kaynakta aday bulunan sayfalar' in out
    assert 'PDF aday listesinde olup OCR aday listesinde olmayan sayfalar' in out
    assert 'OCR aday listesinde olup PDF aday listesinde olmayan sayfalar' in out
    assert 'aynı alıntı veya bağlam olduğu doğrulanmaz' in out and 'yokluk kanıtı değildir' in out
    assert 'kaynak metin alıntısı göstermez' in out and 'target' not in out
    assert before==Path(path).read_bytes() and dbbefore==db.read_bytes() and old==pages


def test_no_ocr_index_shows_native_only_without_false_difference(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['hello','other'])
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    r,e=cmp.compare(path,pages,str(tmp_path),'hello');assert not e and r.ocr is None
    assert r.pdf.matching_pages==(1,) and not r.pdf_not_ocr and not r.ocr_not_pdf and not r.both
    out,src=cmp.format_result(r,e)
    assert src==(1,) and 'Kayıtlı OCR kullanılamadı' in out and 'Geçerli OCR arama sonucu elde edilmedi' in out
    assert 'OCR’da yok demek değildir' in out and 'PDF aday listesinde olup' not in out
    assert not (tmp_path/'cache').exists()


def test_pending_empty_failed_truncated_and_native_missing_are_not_absence(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',20);monkeypatch.setattr(psrch,'MAX_PAGE_CHARS',10);monkeypatch.setattr(psrch,'MAX_TOTAL_CHARS',12)
    path,pages=sample(tmp_path,monkeypatch,['target text long one','target text long two','target text','target'],['target text too long '+('x'*40),'target','target','target'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=2')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=3")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=4")
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e
    assert (r.ocr.indexed,r.ocr.empty,r.ocr.failed,r.ocr.pending,r.ocr.truncated)==(1,1,1,1,1)
    assert r.pdf.truncated_pages==(1,2) and r.pdf.skipped_pages==(3,4)
    out,_=cmp.format_result(r,e)
    assert 'henüz işlenmemiş 1' in out and 'boş 1' in out and 'hatalı 1' in out and 'kısaltılmış 1' in out
    assert 'PDF toplam sınır nedeniyle atlanan fiziksel sayfalar' in out
    assert out.count('yokluk kanıtı değildir')>=2 and 'kaydı eksik' in out


def test_native_extraction_errors_and_empty_pages_remain_unknown(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*3,['target']*3)
    def extraction(page,*a,**k):
        if page.number==0:raise ValueError('unreadable')
        return '' if page.number==1 else 'target'
    monkeypatch.setattr(fitz.Page,'get_text',extraction)
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e
    assert r.pdf.error_pages==(1,) and r.pdf.empty_pages==(2,) and r.ocr_not_pdf==(1,2) and r.both==(3,)
    out,_=cmp.format_result(r,e);assert 'PDF okunamayan fiziksel sayfalar' in out and 'PDF taranan bölümü boş' in out
    assert 'PDF’de yokluk kanıtı değildir' in out


def test_whitespace_and_case_use_identical_match_rules_in_both_sources(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['A B','a b'],['A\n B','a b'])
    r,e=cmp.compare(path,pages,str(tmp_path),'A B');assert not e
    assert r.pdf.exact_hits==1 and r.pdf.flexible_hits==1 and r.ocr.exact_hits==0 and r.ocr.flexible_hits==1
    assert r.both==(1,) and not r.pdf_not_ocr and not r.ocr_not_pdf


def test_all_pages_summary_and_first_20_source_buttons(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['target']*35,['target']*35)
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e
    assert r.both==tuple(range(1,36))
    out,src=cmp.format_result(r,e);assert src==tuple(range(1,21)) and '1–35' in out
    assert 'Kaynak düğmeleri ilk 20' in out and 'target' not in out


def test_ocr_locked_or_corrupt_is_independent_unknown_not_fake_zero(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['target'],['target'])
    lockpath=next((tmp_path/'cache/ocr_indexes').glob('*.lock'));fd=os.open(lockpath,os.O_RDWR)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e and not r.ocr
        out,_=cmp.format_result(r,e);assert 'başka bir OCR' in out and 'Geçerli OCR arama sonucu elde edilmedi' in out
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET status='invalid' WHERE page=1")
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not e and not r.ocr
    out,_=cmp.format_result(r,e);assert 'Kayıtlı OCR kullanılamadı' in out and 'OCR’da yok demek değildir' in out


def test_pdf_changed_between_two_searches_discards_all(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);original=osrch.search
    def mutate(*a,**k):
        with open(path,'ab') as f:f.write(b' ')
        return original(*a,**k)
    monkeypatch.setattr(osrch,'search',mutate)
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not r and ('değişti' in e or 'doğrulanamadı' in e)
    out,src=cmp.format_result(r,e);assert not src and 'target' not in out


def test_pdf_changed_after_ocr_snapshot_discards_all(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);original=osrch.search
    def mutate(*a,**k):
        r=original(*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return r
    monkeypatch.setattr(osrch,'search',mutate)
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not r and 'değişti' in e


def test_ocr_unavailable_but_pdf_changed_still_discards_all(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['target']);original=osrch.search
    def mutate(*a,**k):
        r=original(*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return r
    monkeypatch.setattr(osrch,'search',mutate)
    r,e=cmp.compare(path,pages,str(tmp_path),'target');assert not r and ('değişti' in e or 'doğrulanamadı' in e)


def test_cancel_after_native_or_during_ocr_returns_no_partial_report(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['secret'],['secret']);stop=[False]
    def progress(msg):
        if msg=='Kayıtlı OCR dizininde yerel alıntı araması başlıyor':stop[0]=True
    r,e=cmp.compare(path,pages,str(tmp_path),'secret',cancelled=lambda:stop[0],progress=progress)
    assert not r and 'durduruldu' in e
    monkeypatch.setattr(osrch,'search',lambda *a,**k:(None,'Arama durduruldu; kısmi sonuç gösterilmedi.'))
    r,e=cmp.compare(path,pages,str(tmp_path),'secret');assert not r and 'durduruldu' in e
    out,src=cmp.format_result(r,e);assert not src and 'secret' not in out and 'çevrimiçi istek yapılmadı' in out


def test_bad_query_missing_pdf_and_unknown_page_structure(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['text'])
    for q in ('',' ','a'*501,'x\ny','x\x85y'):
        r,e=cmp.compare(path,pages,str(tmp_path),q);assert not r and 'alıntı' in e.lower()
    assert cmp.compare('/missing',pages,str(tmp_path),'x')[0] is None
    out=execute_local_action(LocalAction('quote_sources_compare','a'),'broken',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sayfa sınırları doğrulanamadı' in out.text


@GUI
def test_gui_offline_worker_no_key_or_tokenizer_and_cross_pdf(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['hello','hello'],['hello','other']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];original=cmp.compare
        def checked(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(cmp,'compare',checked)
        w.chat_box.insert('1.0','Alıntı kaynaklarını karşılaştır: hello');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert ids and ids[0]!=threading.get_ident() and w.history[-1]['sources']==[1,2]
        assert '0 API' in w.history[-1]['content'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','Alıntı kaynaklarını karşılaştır: hello');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@GUI
def test_gui_stop_malformed_and_switch_history(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['hello'],['hello']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=psrch._search
        def slow(*a,**k):time.sleep(.4);return original(*a,**k)
        monkeypatch.setattr(psrch,'_search',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','Alıntı kaynaklarını karşılaştır: hello');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','Alıntı kaynaklarını karşılaştır:');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
        other='/tmp/other-quote-compare.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        gate=threading.Event()
        def delay(*a,**k):assert gate.wait(3);return original(*a,**k)
        monkeypatch.setattr(psrch,'_search',delay)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(100,switch);w.chat_box.insert('1.0','Alıntı kaynaklarını karşılaştır: hello');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==6 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'PDF metni ve kayıtlı OCR alıntı adayları' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


def _two_source_op(kind,path,pages,data,**kw):
    import pdfchat_ocr_quote_audit as qa
    return (qa.audit(path,pages,str(data),1,len(pages),'target',**kw) if kind=='pages' else cmp.compare(path,pages,str(data),'target',**kw))


def _two_source_format(kind,result,error):
    import pdfchat_ocr_quote_audit as qa
    return qa.format_result(result,error) if kind=='pages' else cmp.format_result(result,error)


@pytest.mark.parametrize('kind',['pages','document'])
@pytest.mark.parametrize('state',['match','mismatch','invalid','unknown'])
def test_two_source_quotes_loading_identity(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target SECRET'],['target OCR_SECRET']);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    sha={'match':digest,'mismatch':'0'*64,'invalid':'ABC','unknown':None}[state]
    result,error=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=sha)
    text,src=_two_source_format(kind,result,error)
    if state in ('mismatch','invalid'):
        assert result is None and not src and 'yeniden açın' in text and 'SECRET' not in text
    else:
        assert result is not None and not error and src==(1,)
        assert ('yükleme kimliği bilinmiyor' in text.lower())==(state=='unknown')


@pytest.mark.parametrize('kind',['pages','document'])
def test_two_source_quotes_same_pages_different_pdf_with_new_index(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['old target'],['old target OCR']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    other=tmp_path/'other.pdf'
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((30,80),'NEW_SECRET target');doc.save(other)
    os.replace(other,path);new=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert new!=old
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'NEW_SECRET target',1,1,0),''))
    result,error=ix.build_index(path,pages,str(tmp_path));assert not error and result.count==1
    result,error=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=old)
    text,src=_two_source_format(kind,result,error)
    assert result is None and not src and 'NEW_SECRET' not in text and 'yeniden açın' in text
    result,error=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=new)
    assert result is not None and not error


def test_native_only_fallback_checks_loaded_identity(tmp_path,monkeypatch):
    import hashlib
    path,pages=native_pdf(tmp_path,['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    r,e=cmp.compare(path,pages,str(tmp_path),'target',loaded_pdf_sha256='0'*64)
    assert r is None and 'yeniden açın' in e
    r,e=cmp.compare(path,pages,str(tmp_path),'target',loaded_pdf_sha256=sha)
    assert not e and r.ocr is None and 'Kayıtlı OCR kullanılamadı' in cmp.format_result(r,e)[0]


@pytest.mark.parametrize('kind',['pages','document'])
def test_two_source_quotes_snapshot_failure_or_change(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    r,e=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:1/0)
    assert r is None and 'yeniden açın' in e
    changed=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg:changed[0]=True
    r,e=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pages','document'])
def test_two_source_quotes_invalid_loaded_hash_rejected_before_any_search(tmp_path,monkeypatch,kind):
    import pdfchat_ocr_quote_audit as qa
    path,pages=sample(tmp_path,monkeypatch,['target'],['target'])
    monkeypatch.setattr(qa,'read_cached_pages',lambda *a,**k:pytest.fail('indeks okunmamalı'))
    monkeypatch.setattr(psrch,'search',lambda *a,**k:pytest.fail('PDF taranmamalı'))
    r,e=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256='F'*64)
    assert r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pages','document'])
def test_two_source_quotes_local_action_change_during_format_no_leak(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_quote_audit as qa
    path,pages=sample(tmp_path,monkeypatch,['target PRIVATE'],['target PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    module=qa if kind=='pages' else cmp;original=module.format_result
    def formatter(*a,**k):changed[0]=True;return original(*a,**k)
    monkeypatch.setattr(module,'format_result',formatter)
    action=parse_local_action('OCR alıntısını denetle: 1 | target' if kind=='pages' else 'Alıntı kaynaklarını karşılaştır: target')
    r=execute_local_action(action,structured(1),1,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path),loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not r.pages and 'PRIVATE' not in r.text and 'yeniden açın' in r.text


@GUI
@pytest.mark.parametrize('kind',['pages','document'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','record-change'])
def test_gui_two_source_quotes_identity_snapshot(tmp_path,monkeypatch,kind,state):
    import hashlib,pdfchat_ocr_quote_audit as qa
    path,pages=sample(tmp_path,monkeypatch,['target PRIVATE'],['target PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'test.pdf','pages':1,'loaded_pdf_sha256': '0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        module,attr=(qa,'audit') if kind=='pages' else (cmp,'compare');original=getattr(module,attr)
        def mutate(*a,**kw):
            result=original(*a,**kw)
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        monkeypatch.setattr(module,attr,mutate)
        w.chat_box.insert('1.0','OCR alıntısını denetle: 1 | target' if kind=='pages' else 'Alıntı kaynaklarını karşılaştır: target')
        w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]
        if state in ('mismatch','record-change'):
            assert not out['sources'] and 'yeniden açın' in out['content'] and 'PRIVATE' not in out['content']
        else:
            assert out['sources']==[1] and ('yükleme kimliği bilinmiyor' in out['content'].lower())==(state=='unknown')
    finally:w.destroy()


def test_two_source_document_record_changes_during_ocr_discarded(tmp_path,monkeypatch):
    import hashlib
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    def progress(msg):
        if msg.startswith('OCR alıntı araması:'):changed[0]=True
    r,e=cmp.compare(path,pages,str(tmp_path),'target',loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['pages','document'])
def test_two_source_identity_reuses_existing_hashes(tmp_path,monkeypatch,kind):
    import hashlib,pdfchat_ocr_quote_audit as qa
    path,pages=sample(tmp_path,monkeypatch,['target'],['target']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();original=ix.identify_pdf;calls=[]
    def tracked(*a,**k):calls.append(1);return original(*a,**k)
    for module in (ix,qa,psrch,osrch,cmp):monkeypatch.setattr(module,'identify_pdf',tracked)
    result,error=_two_source_op(kind,path,pages,tmp_path,loaded_pdf_sha256=sha)
    assert result is not None and not error and len(calls)==(2 if kind=='pages' else 4)
