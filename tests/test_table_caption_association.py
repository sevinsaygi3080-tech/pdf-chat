"""Conservative label/table geometry; no cross-page or semantic certainty."""
from types import SimpleNamespace
import fitz
import pytest
import pdfchat_table_evidence as te
from pdfchat_chunking import split_document_with_metadata, metadata_search_text


def box(x0,y0,x1,y1): return (x0,y0,x1,y1)
def table(rect): return SimpleNamespace(bbox=rect)
class FakePage:
    def __init__(self, items): self.items=items
    def get_text(self, kind, **kwargs):
        assert kind == 'dict'
        return {'blocks':[{'type':0,'lines':[{'bbox':b,'spans':[{'text':t}]} for t,b in self.items]}]}


def test_unique_numbered_label_above_and_below():
    t=table(box(30,100,330,180))
    assert te._label_associations(FakePage([('Tablo 1.2. Veriler',box(30,80,130,90))]),[t]) == {0:'Tablo 1.2. Veriler'}
    assert te._label_associations(FakePage([('Table 1.2: Results',box(30,190,140,200))]),[t]) == {0:'Table 1.2: Results'}


def test_inline_reference_and_unsupported_labels_do_not_count():
    t=table(box(30,100,330,180))
    for s in ['Yukarıdaki Tablo 1.2. değerlidir.', 'Referans: Table 1.2.', 'Tablo 1.2de gösteriliyor', 'Tablo 1.2 Sonuçlar', 'Table 1.2. x|y']:
        assert te._label_associations(FakePage([(s,box(30,80,130,90))]),[t]) == {}


def test_one_label_cannot_attach_to_two_tables():
    # A single label is within the distance threshold of both tables.
    items=[('Tablo 1.2. İki komşu',box(30,90,160,100))]
    tables=[table(box(30,10,330,80)),table(box(30,110,330,180))]
    assert not te._label_associations(FakePage(items),tables)


def test_one_table_with_two_possible_labels_is_left_unlabelled():
    items=[('Table 1.1. First',box(30,80,140,90)),('Table 1.2. Second',box(30,190,140,200))]
    assert not te._label_associations(FakePage(items),[table(box(30,100,330,180))])


def test_duplicate_label_numbers_and_intervening_lines_rejected():
    t=table(box(30,100,330,180))
    duplicate=[('Tablo 1.2. A',box(30,80,90,90)),('Tablo 1.2. B',box(30,230,90,240))]
    wrapped=[('Tablo 1.2. Uzun baslik',box(30,70,120,80)),('basligin ikinci satiri',box(30,84,150,95))]
    assert not te._label_associations(FakePage(duplicate),[t])
    assert not te._label_associations(FakePage(wrapped),[t])


def test_distance_alignment_and_invalid_geometry_fail_closed():
    t=table(box(30,100,330,180))
    assert not te._label_associations(FakePage([('Tablo 1.2. Title',box(30,40,130,50))]),[t])
    assert not te._label_associations(FakePage([('Tablo 1.2. Title',box(90,80,190,90))]),[t])
    assert not te._label_associations(FakePage([('Tablo 1.2. Title',box(30,80,float('nan'),90))]),[t])
    assert not te._label_associations(FakePage([('Tablo 1.2. Title',box(30,80,130,90))]),[table((1,2,3))])


def build_pdf(path):
    doc=fitz.open(); page=doc.new_page(width=400,height=320)
    page.insert_text((30,42),'Tablo 1.2. Ekonomik gostergeler',fontsize=9)
    xs=[30,130,230,330];ys=[60,90,120,150,180]
    for x in xs:page.draw_line((x,60),(x,180))
    for y in ys:page.draw_line((30,y),(330,y))
    rows=[['Yil','Gelir','Kar'],['2020','12','23'],['2021','13','24'],['2022','14','25']]
    for y,row in zip(ys,rows):
        for x,v in zip(xs,row):page.insert_text((x+5,y+20),v,fontsize=10)
    # Reference is on a different physical page, not assigned as a caption.
    pg=doc.new_page();pg.insert_text((40,60),'Tablo 1.2. yukarida incelenmistir.',fontsize=10)
    doc.save(str(path));doc.close()
    # Simulate the application's prepared text: rows grouped on one line.
    # The existing candidate-page gate intentionally skips sparse layouts.
    return ('--- Sayfa 1 ---\nTablo 1.2. Ekonomik gostergeler\n' +
            '\n'.join(' '.join(row) for row in rows) +
            '\f--- Sayfa 2 ---\nTablo 1.2. yukarida incelenmistir.')


def test_real_pdf_table_index_remains_unlabelled_and_does_not_change_pdf(tmp_path):
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);original=path.read_bytes()
    augmented=te.add_table_candidates(str(path),raw)
    chunks,pages,metas=split_document_with_metadata(augmented)
    generated=[(c,p,m) for c,p,m in zip(chunks,pages,metas) if m.get('table_candidate')]
    assert generated and all(p==0 for _,p,_ in generated)
    assert all(te.CAPTION_MARKER not in m['table_header'] for _,_,m in generated)
    assert any('| 2021 | 13 | 24 |' in c for c,_,_ in generated)
    assert raw.split('\f')[0].split('\n',1)[1] in augmented
    assert path.read_bytes()==original


def test_offline_report_finds_reference_on_different_page(tmp_path):
    path=tmp_path/'fixture.pdf'; raw=build_pdf(path); original=path.read_bytes()
    pages=raw.split('\f')
    text,sources=te.audit_table_links(str(path),pages)
    assert 'etiketli tablo adayı: 1' in text
    assert 'Fiziksel sayfa 1:** Tablo 1.2.' in text
    assert '- Fiziksel sayfa 2: Tablo 1.2.' in text
    assert '0 API çağrısı' in text and 'yalnızca adaydır' in text
    assert sources==(1,2)
    assert path.read_bytes()==original


def test_duplicate_number_across_detected_tables_is_not_linked(tmp_path):
    one=tmp_path/'one.pdf'; raw=build_pdf(one)
    path=tmp_path/'duplicates.pdf'
    doc=fitz.open(); src=fitz.open(one)
    doc.insert_pdf(src,from_page=0,to_page=0); doc.insert_pdf(src,from_page=0,to_page=0)
    doc.insert_pdf(src,from_page=1,to_page=1);doc.save(path);src.close();doc.close()
    p0,p1=raw.split('\f')
    report,sources=te.audit_table_links(str(path),[p0,p0,p1])
    assert 'etiketli tablo adayı: 2' in report
    assert report.count('metin geçişleri bağlanmadı')==2
    assert '- Fiziksel sayfa 3:' not in report and sources==(1,2)


def test_local_command_and_page_validation(tmp_path):
    from pdfchat_local_actions import parse_local_action,execute_local_action
    from pdfchat_extract_summary import physical_pages
    path=tmp_path/'fixture.pdf';raw=build_pdf(path)
    action=parse_local_action('tablo bağlantılarını göster')
    assert action and action.kind=='table_links'
    result=execute_local_action(action,raw,2,lambda s:s.split('\f'),pdf_path=str(path))
    assert 'Fiziksel sayfa 2: Tablo 1.2.' in result.text
    assert result.pages==(1,2)
    missing=execute_local_action(action,'single page',2,lambda s:s.split('\f'),pdf_path=str(path))
    assert 'sınırları doğrulanamadı' in missing.text
    report,_=te.audit_table_links(str(path),['x'])
    assert 'sayfa sayısı uyuşmuyor' in report


def test_reference_number_must_match_exact_components():
    refs,cut=te._reference_lines('Tablo 1.20 ile Tablo 1.2.3 ve Table 1.2.\nTablo 1.2. Başlık',2,{'Tablo 1.2. Başlık'})
    assert [r[0] for r in refs]==[('tablo','1.20'),('tablo','1.2.3'),('table','1.2')]
    assert not cut


@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_table_links_loaded_identity_before_table_or_text(tmp_path,monkeypatch,identity):
    import hashlib
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);pages=raw.split('\f');sha=hashlib.sha256(path.read_bytes()).hexdigest();calls=[];orig=fitz.Page.get_text
    def text(*a,**k):calls.append(1);return orig(*a,**k)
    monkeypatch.setattr(fitz.Page,'get_text',text);digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    out,sources=te.audit_table_links(str(path),pages,loaded_pdf_sha256=digest)
    if identity in ('match','unknown'):
        assert calls and sources==(1,2) and 'etiketli tablo adayı: 1' in out and ('kimliği bilinmiyor' in out.lower())==(identity=='unknown')
    else:assert 'yeniden açın' in out and not calls and not sources and 'Ekonomik gostergeler' not in out


@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
@pytest.mark.parametrize('phase',['page','final'])
def test_table_links_change_or_cancel_discards_all(tmp_path,monkeypatch,event,phase):
    import hashlib,pdfchat_ocr_index as ix,pdfchat_page_numbering as pn
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);pages=raw.split('\f');sha=hashlib.sha256(path.read_bytes()).hexdigest();st=ix._stat(str(path));changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if (phase=='page' and 'fiziksel sayfa 2/' in msg) or (phase=='final' and 'sonrasında yeniden doğrulanıyor' in msg):
            changed[0]=True
            if event=='same-stat':
                with path.open('ab') as f:f.write(b' ')
    out,sources=te.audit_table_links(str(path),pages,loaded_pdf_sha256=sha,progress=progress,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not sources and 'Ekonomik gostergeler' not in out
    assert ('durduruldu' in out.lower() if event=='cancel' else 'değişti' in out.lower())


def test_table_links_old_sha_rejects_replacement_before_text(tmp_path,monkeypatch):
    import hashlib
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);sha=hashlib.sha256(path.read_bytes()).hexdigest()
    with path.open('ab') as f:f.write(b' ')
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:pytest.fail('metin okunmamalı'))
    out,src=te.audit_table_links(str(path),raw.split('\f'),loaded_pdf_sha256=sha)
    assert 'yeniden açın' in out and not src


def test_table_links_snapshot_exception_before_hash(tmp_path,monkeypatch):
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);monkeypatch.setattr(te,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    out,src=te.audit_table_links(str(path),raw.split('\f'),snapshot_current=lambda:1/0)
    assert 'yeniden açın' in out and not src


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_table_links_guard_during_detector_not_marked_as_page_error(tmp_path,monkeypatch,event):
    import hashlib
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();changed=[False];orig=te.find_line_tables
    def detector(page):
        value=orig(page);changed[0]=True;return value
    monkeypatch.setattr(te,'find_line_tables',detector)
    out,src=te.audit_table_links(str(path),raw.split('\f'),loaded_pdf_sha256=sha,
         cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not src and 'Ekonomik gostergeler' not in out and ('durduruldu' in out if event=='cancel' else 'yeniden açın' in out)


@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_table_links_identity_and_snapshot(tmp_path,monkeypatch,state):
    import os,hashlib,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    # Collect old, destroyed Tk font cycles on the UI thread before a PyMuPDF
    # worker can trigger their finalizers from a different thread.
    import gc
    gc.collect()
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':raw,'name':'test.pdf','pages':2,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));orig=te.audit_table_links
        if state=='snapshot':
            def changed(*a,**k):
                value=orig(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
                return value
            monkeypatch.setattr(te,'audit_table_links',changed)
        w.chat_box.insert('1.0','tablo bağlantıları');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'Ekonomik gostergeler' in out and w.history[-1]['sources']==[1,2] and 'kimliği bilinmiyor' not in out.lower()
        elif state=='unknown':assert 'kimliği bilinmiyor' in out.lower() and w.history[-1]['sources']==[1,2]
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'Ekonomik gostergeler' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_table_links_change_after_final_hash_discards(tmp_path,monkeypatch,event):
    import hashlib
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();flag=[False];calls=[];old=te._hash_file
    def hashed(*a,**k):
        value=old(*a,**k);calls.append(1)
        if len(calls)==2:flag[0]=True
        return value
    monkeypatch.setattr(te,'_hash_file',hashed)
    out,src=te.audit_table_links(str(path),raw.split('\f'),loaded_pdf_sha256=sha,cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert len(calls)==2 and not src and 'Ekonomik gostergeler' not in out and ('durduruldu' in out if event=='cancel' else 'yeniden açın' in out)


def test_table_links_reference_scan_checks_periodically():
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):te._reference_lines('See Table 1.\n'*130,1,set(),check=check)
    assert len(calls)==2


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_table_links_lock_wait_is_interruptible(tmp_path,monkeypatch,event):
    import threading,hashlib
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();waiting=threading.Event();flag=threading.Event();result=[]
    def work():result.append(te.audit_table_links(str(path),raw.split('\f'),loaded_pdf_sha256=sha,
        progress=lambda m:waiting.set() if 'algılayıcısı bekleniyor' in m else None,
        cancelled=lambda:flag.is_set() and event=='cancel',snapshot_current=lambda:not(flag.is_set() and event=='snapshot')))
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:pytest.fail('kilit beklerken okunmamalı'))
    with te.TABLE_LOCK:
        t=threading.Thread(target=work);t.start()
        try:
            assert waiting.wait(5);flag.set();t.join(3);assert not t.is_alive()
        finally:flag.set()
    out,src=result[0];assert not src and ('durduruldu' in out if event=='cancel' else 'yeniden açın' in out)


def test_gui_table_links_record_replaced_before_worker(tmp_path,monkeypatch):
    import os,hashlib,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':raw,'name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[];orig=w._record_user_message_for_send
        def replaced(*a,**k):
            value=orig(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
            return value
        monkeypatch.setattr(w,'_record_user_message_for_send',replaced);monkeypatch.setattr(te,'_hash_file',lambda *a,**k:pytest.fail('hash'))
        w.chat_box.insert('1.0','tablo bağlantıları');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_table_links_stop_during_text_discards_partial(tmp_path,monkeypatch):
    import os,hashlib,time,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'fixture.pdf';raw=build_pdf(path);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        w.pdfs[target]={'text':raw,'name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[];orig=fitz.Page.get_text
        def slow(page,*a,**k):calls.append(page.number);time.sleep(.4);return orig(page,*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        def stop():
            if calls:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','tablo bağlantıları');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources'] and 'Ekonomik gostergeler' not in w.history[-1]['content']
    finally:w.destroy()
