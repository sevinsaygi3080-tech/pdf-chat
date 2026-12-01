"""Offline physical/logical/printed candidate inventory; no silent mapping."""
import hashlib
from dataclasses import replace
import fitz
import pytest
import pdfchat_page_numbering as pn
from pdfchat_local_actions import LocalAction,parse_local_action,parse_page_reference,execute_local_action


def make_pdf(path, printed, *, labels=None):
    doc=fitz.open()
    for value in printed:
        page=doc.new_page(width=400,height=400)
        page.insert_text((45,120),'body text on this page',fontsize=10)
        if value is not None:
            page.insert_text((185,380),str(value),fontsize=10)
    if labels is not None:
        doc.set_page_labels(labels)
    doc.save(path);doc.close()


def test_three_identifiers_separate_shifted_printed_and_duplicate_logical(tmp_path):
    path=tmp_path/'fixture.pdf'
    make_pdf(path,[None,None,10,11,12,13,14,15], labels=[
        {'startpage':0,'style':'r'},
        {'startpage':2,'style':'D','firstpagenum':10},
        {'startpage':6,'style':'D','firstpagenum':10},
    ])
    original=hashlib.sha256(path.read_bytes()).digest()
    r,err=pn.scan_pdf(str(path),8)
    assert not err and r.logical_state=='available'
    assert [x.label for x in r.pages]==['i','ii','10','11','12','13','10','11']
    assert [p.physical for p in r.pages if p.supported]==[3,4,5,6,7,8]
    report,src=pn.format_numbering(r,mode='printed',query='10')
    assert src==(3,) and 'Fiziksel sayfa 3' in report and 'ardışık destekli' in report
    report,src=pn.format_numbering(r,mode='label',query='10')
    assert src==(3,7) and 'birden fazla sayfada' in report
    assert 'tek sayfa seçilmedi' in report and 'PDF etiketi' in report
    assert hashlib.sha256(path.read_bytes()).digest()==original


def test_no_metadata_no_assumed_logical_label(tmp_path):
    path=tmp_path/'no-labels.pdf';make_pdf(path,[9,10,11])
    r,err=pn.scan_pdf(str(path),3);assert not err
    assert r.logical_state=='absent' and all(x.label is None for x in r.pages)
    report,src=pn.format_numbering(r,mode='label',query='1')
    assert not src and 'etiket olarak uydurulmadı' in report
    assert all(p.supported for p in r.pages)


def test_duplicate_printed_number_and_ambiguous_page_do_not_choose_one(tmp_path):
    path=tmp_path/'restarts.pdf';make_pdf(path,[1,2,3,1,2,3])
    r,err=pn.scan_pdf(str(path));assert not err
    report,src=pn.format_numbering(r,mode='printed',query='1')
    assert src==(1,4) and 'birden fazla sayfada' in report and 'tek sayfa seçilmedi' in report
    path2=tmp_path/'two-edge-numbers.pdf';d=fitz.open()
    for i in range(1,8):
        p=d.new_page(width=400,height=400);p.insert_text((180,380),str(i),fontsize=10)
        if i==4:p.insert_text((180,22),'77',fontsize=10)
    d.save(path2);d.close()
    r,err=pn.scan_pdf(str(path2));assert not err
    assert len(r.pages[3].printed)==2 and not r.pages[3].supported
    assert [p.physical for p in r.pages if p.supported]==[1,2,3,5,6,7]


def test_no_extrapolation_singleton_and_too_short(tmp_path):
    path=tmp_path/'single.pdf';make_pdf(path,[None,101,None])
    r,_=pn.scan_pdf(str(path));assert not r.pages[1].supported
    text,pages=pn.format_numbering(r,mode='printed',query='101')
    assert pages==(2,) and 'ardışık destek yok' in text
    text,pages=pn.format_numbering(r,mode='printed',query='102')
    assert pages==() and 'Aday bulunmadı' in text


def test_adjacent_numeric_table_cell_and_rotation_are_not_folios(tmp_path):
    path=tmp_path/'layout.pdf';d=fitz.open()
    p=d.new_page(width=400,height=400);p.insert_text((80,22),'2012',fontsize=10);p.insert_text((109,22),'Revenue',fontsize=10)
    p=d.new_page(width=400,height=400);p.insert_text((185,380),'1',fontsize=10);p.set_rotation(90)
    d.save(path);d.close()
    r,_=pn.scan_pdf(str(path))
    assert not r.pages[0].printed
    assert r.pages[1].printed_status=='rotation' and not r.pages[1].printed
    report,_=pn.format_numbering(r)
    assert 'Kenar incelemesi yapılamayan' in report and '2' in report


def test_roman_and_decimal_matching_is_literal_not_turkish_diacritic_folding():
    assert pn._candidate('iv','alt').value==4
    assert pn._candidate('IV','üst').style=='roman-upper'
    assert pn._candidate('iV','alt') is None and pn._candidate('IIII','alt') is None
    assert pn._candidate('İ','alt') is None and pn._candidate('ı','alt') is None
    assert pn._candidate('01','alt').text=='01'
    assert pn._candidate('١','alt') is None


def test_unicode_and_slash_prefixes_are_parsed_not_guessed(tmp_path):
    path=tmp_path/'label-bug.pdf';d=fitz.open()
    d.new_page();d.new_page()
    d.xref_set_key(d.pdf_catalog(),'PageLabels','<</Nums[0<</P<FEFF0664>>>1<</S/D/P(A/B-)>>]>>')
    d.save(path);d.close()
    r,err=pn.scan_pdf(str(path));assert not err
    assert [p.label for p in r.pages]==['٤','A/B-1']
    text,src=pn.format_numbering(r,mode='label',query='٤')
    assert src==(1,) and 'pypdf' in text and 'basılı numaralarla uyumu doğrulanmadı' in text
    assert 'otomatik hedef sayfa' in text


def test_alpha_page_labels_follow_pdf_style_not_excel_columns(tmp_path):
    path=tmp_path/'letters.pdf';d=fitz.open()
    for _ in range(28):d.new_page()
    d.set_page_labels([{'startpage':0,'style':'A'}]);d.save(path);d.close()
    r,err=pn.scan_pdf(str(path));assert not err
    assert r.pages[25].label=='Z' and r.pages[26].label=='AA' and r.pages[27].label=='BB'


def test_malformed_rules_never_fall_back_to_physical_page_numbers(tmp_path):
    path=tmp_path/'broken-label.pdf';d=fitz.open();d.new_page();d.new_page()
    d.xref_set_key(d.pdf_catalog(),'PageLabels','<</Nums[0<</S/Bogus>>]>>');d.save(path);d.close()
    r,err=pn.scan_pdf(str(path));assert not err
    assert r.logical_state=='error' and all(x.label is None for x in r.pages)
    text,src=pn.format_numbering(r,mode='label',query='1')
    assert not src and 'etiketler kullanılmadı' in text


def test_valid_nested_number_tree_and_duplicate_label(tmp_path):
    path=tmp_path/'nested.pdf';d=fitz.open()
    for _ in range(4):d.new_page()
    d.xref_set_key(d.pdf_catalog(),'PageLabels','<</Kids[<</Nums[0<</S/r>>]>> <</Nums[2<</S/D>>]>>]>>')
    d.save(path);d.close()
    r,err=pn.scan_pdf(str(path));assert not err and r.logical_state=='available'
    assert [p.label for p in r.pages]==['i','ii','1','2']


def test_limits_missing_pdf_and_page_mismatch(tmp_path,monkeypatch):
    path=tmp_path/'p.pdf';make_pdf(path,[1,2,3])
    assert 'erişilemiyor' in pn.scan_pdf(str(path)+'x')[1]
    assert 'sayfa sayısı uyuşmuyor' in pn.scan_pdf(str(path),4)[1]
    monkeypatch.setattr(pn,'_MAX_PAGES',2)
    assert '5.000 sayfa sınırı' in pn.scan_pdf(str(path))[1]


def test_explicit_commands_and_unsafe_interpretation_guard():
    assert parse_local_action('sayfa eşleştirmesi')==LocalAction('folio_inventory')
    assert parse_local_action('basılı sayfa: 207')==LocalAction('folio_printed','207')
    assert parse_local_action('basılı sayfa: IV')==LocalAction('folio_printed','IV')
    assert parse_local_action('pdf etiketi: " Long Label - 11"')==LocalAction('folio_label',' Long Label - 11')
    assert parse_local_action('pdf etiketi: i')!=parse_local_action('pdf etiketi: I')
    for text in ['basılı sayfa 207 hakkında konuş', 'basılı 207. sayfayı özetle', 'sayfa 207 basılı numarasını özetle', '207. sayfasını basılı kitapta özetle']:
        assert parse_local_action(text)==LocalAction('folio_help')
        assert parse_page_reference(text,1000).error and 'otomatik hedeflenmez' in parse_page_reference(text,1000).error
    assert parse_local_action('12. sayfayı göster')==LocalAction('page','12')
    assert parse_page_reference('sayfa 12 hakkında', 20).pages==(12,)


def test_local_lookup_and_unsupported_request_never_require_ai(tmp_path):
    path=tmp_path/'doc.pdf';make_pdf(path,[100,101,102])
    result=execute_local_action(parse_local_action('basılı sayfa: 101'),'dummy',3,lambda s:[s],pdf_path=str(path))
    assert result.pages==(2,) and 'Fiziksel sayfa 2' in result.text and '0 API' in result.text
    invalid=execute_local_action(parse_local_action('basılı sayfa: IIII'),'x',3,lambda s:[s],pdf_path=str(path))
    assert not invalid.pages and 'tanınmadı' in invalid.text
    warning=execute_local_action(parse_local_action('basılı sayfa 101 özetle'),'x',3,lambda s:[s],pdf_path=str(path))
    assert 'Çevrimiçi istek yapılmadı' in warning.text


def test_file_changed_during_scan_rejected(tmp_path,monkeypatch):
    path=tmp_path/'changed.pdf';make_pdf(path,[1,2,3])
    original=pn._stat_key;calls=[]
    def stat(p):
        calls.append(1)
        return (len(calls),)+original(p)
    monkeypatch.setattr(pn,'_stat_key',stat)
    result,err=pn.scan_pdf(str(path))
    assert result is None and 'tarama sırasında değişti' in err


def test_unavailable_pypdf_does_not_invent_pdf_labels(tmp_path,monkeypatch):
    import sys
    path=tmp_path/'missing-reader.pdf';make_pdf(path,[1,2,3],labels=[{'startpage':0,'style':'D'}])
    monkeypatch.setitem(sys.modules,'pypdf',None)
    result,err=pn.scan_pdf(str(path))
    assert not err and result.logical_state=='unavailable'
    assert all(p.label is None for p in result.pages)
    text,src=pn.format_numbering(result,mode='label',query='1')
    assert not src and 'pypdf kurulu değil' in text
    # Printed-number candidates remain usable as explicitly tentative data.
    assert result.pages[0].supported


@pytest.mark.parametrize('tree',[
    '<</Nums[1<</S/D>>]>>',               # no page zero rule
    '<</Nums[0<</S/D>> 0<</S/D>>]>>',    # duplicate keys
    '<</Nums[0<</S/D/St 0>>]>>',         # impossible start
    '<</Nums[0<</S/Fake>>]>>',           # unsupported style
])
def test_invalid_label_tree_has_no_guessed_labels(tmp_path,tree):
    path=tmp_path/'bad.pdf';d=fitz.open();d.new_page();d.new_page()
    d.xref_set_key(d.pdf_catalog(),'PageLabels',tree);d.save(path);d.close()
    r,err=pn.scan_pdf(str(path));assert not err and r.logical_state=='error'
    assert [p.label for p in r.pages]==[None,None]


def test_pypdf_is_preloaded_before_gui_workers_when_installed():
    # First import can collect old Tk font objects; it must occur before App/Tk
    # widgets are created, not for the first time in the local-action worker.
    import pdf_chat_app_v44 as app
    assert app._page_label_dependency is not None
    assert app._page_label_dependency.PdfReader is not None


@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
@pytest.mark.parametrize('mode',['inventory','printed','label'])
def test_page_numbering_loaded_identity_before_scan(tmp_path,monkeypatch,state,mode):
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3],labels=[{'startpage':0,'style':'D'}]);sha=hashlib.sha256(path.read_bytes()).hexdigest();calls=[]
    old=pn._lines
    def monitor(page):calls.append(page.number);return old(page)
    monkeypatch.setattr(pn,'_lines',monitor)
    digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state]
    r,e=pn.scan_pdf(str(path),3,loaded_pdf_sha256=digest)
    out,sources=pn.format_numbering(r,e,mode,'2')
    if state in ('match','unknown'):
        assert not e and calls==[0,1,2] and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
        assert sources
    else:assert r is None and 'yeniden açın' in e and not calls and not sources and 'Fiziksel sayfa 2:' not in out


@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_page_numbering_change_or_cancel_during_scan_discards_all(tmp_path,monkeypatch,event):
    import pdfchat_ocr_index as ix
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3]);sha=hashlib.sha256(path.read_bytes()).hexdigest();st=ix._stat(str(path));changed=[False];seen=[];original=pn._lines
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if 'fiziksel sayfa 2/' in msg:
            changed[0]=True
            if event=='same-stat':
                with open(path,'ab') as f:f.write(b' ')
    def lines(page):seen.append(page.number);return original(page)
    monkeypatch.setattr(pn,'_lines',lines)
    r,e=pn.scan_pdf(str(path),3,loaded_pdf_sha256=sha,progress=progress,
                    cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,src=pn.format_numbering(r,e)
    assert changed[0] and not r and not src and 'Fiziksel sayfa 1:' not in out
    assert ('durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower())
    if event in ('cancel','snapshot'):assert seen==[0]


def test_page_numbering_changed_file_never_finds_new_labels_for_old_session(tmp_path):
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3]);sha=hashlib.sha256(path.read_bytes()).hexdigest()
    make_pdf(tmp_path/'replacement.pdf',[9,10,11],labels=[{'startpage':0,'style':'D'}]);path.write_bytes((tmp_path/'replacement.pdf').read_bytes())
    r,e=pn.scan_pdf(str(path),3,loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e


def test_page_numbering_snapshot_exception_before_hash(tmp_path,monkeypatch):
    path=tmp_path/'fixture.pdf';make_pdf(path,[1]);monkeypatch.setattr(pn,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    r,e=pn.scan_pdf(str(path),1,snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


@pytest.mark.parametrize('command',['sayfa eşleştirmesi','basılı sayfa: 2','pdf etiketi: 2'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_page_numbering_identity_and_snapshot(tmp_path,monkeypatch,command,state):
    import os,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3],labels=[{'startpage':0,'style':'D'}]);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[]
    try:
        loaded='\f'.join(f'--- Sayfa {n} ---\nmetin' for n in range(1,4))
        w.pdfs[target]={'text':loaded,'name':'test.pdf','pages':3,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)}
        w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=pn.scan_pdf
        def scanned(*a,**k):
            calls.append(1);r=original(*a,**k)
            if state=='snapshot':
                with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
            return r
        monkeypatch.setattr(pn,'scan_pdf',scanned)
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'Fiziksel sayfa' in out and 'kimliği bilinmiyor' not in out.lower() and w.history[-1]['sources']
        elif state=='unknown':assert 'kimliği bilinmiyor' in out.lower() and w.history[-1]['sources']
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'Fiziksel sayfa 2:' not in out
        assert calls and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_page_numbering_after_final_hash_cancellation_discards_results(tmp_path,monkeypatch):
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3]);sha=hashlib.sha256(path.read_bytes()).hexdigest();original=pn._hash_file;stop=[False];calls=[]
    def hashed(*a,**k):
        out=original(*a,**k);calls.append(1)
        if len(calls)==2:stop[0]=True
        return out
    monkeypatch.setattr(pn,'_hash_file',hashed)
    r,e=pn.scan_pdf(str(path),3,loaded_pdf_sha256=sha,cancelled=lambda:stop[0])
    assert not r and 'durduruldu' in e and not pn.format_numbering(r,e)[1]


def test_page_numbering_snapshot_changes_in_labels_no_partial(tmp_path,monkeypatch):
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3],labels=[{'startpage':0,'style':'D'}]);sha=hashlib.sha256(path.read_bytes()).hexdigest();original=pn._logical_labels;changed=[False]
    def labels(*a,**k):
        result=original(*a,**k);changed[0]=True;return result
    monkeypatch.setattr(pn,'_logical_labels',labels);monkeypatch.setattr(pn,'_lines',lambda *a:pytest.fail('sayfa taranmamalı'))
    r,e=pn.scan_pdf(str(path),3,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not r and 'yeniden açın' in e and not pn.format_numbering(r,e)[1]


@pytest.mark.parametrize('command',['sayfa eşleştirmesi','basılı sayfa: 2','pdf etiketi: 2'])
def test_gui_page_numbering_record_replaced_before_worker(tmp_path,monkeypatch,command):
    import os,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3],labels=[{'startpage':0,'style':'D'}]);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        loaded='\f'.join(f'--- Sayfa {n} ---\nmetin' for n in range(1,4));w.pdfs[target]={'text':loaded,'name':'test.pdf','pages':3,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        old=w._record_user_message_for_send
        def replace_record(*a,**k):
            result=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
            return result
        monkeypatch.setattr(w,'_record_user_message_for_send',replace_record);monkeypatch.setattr(pn,'_lines',lambda *a:pytest.fail('tarama'))
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_page_numbering_stop_during_scan_discards_partial(tmp_path,monkeypatch):
    import os,time,pdf_chat_app_v44 as app
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'fixture.pdf';make_pdf(path,[1,2,3]);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        loaded='\f'.join(f'--- Sayfa {n} ---\nmetin' for n in range(1,4));w.pdfs[target]={'text':loaded,'name':'test.pdf','pages':3,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        original=pn._lines
        def slow(page):calls.append(page.number);time.sleep(.5);return original(page)
        monkeypatch.setattr(pn,'_lines',slow);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop_when_started():
            if calls:stopped.append(True);w.send_btn.invoke()
            else:w.after(20,stop_when_started)
        w.after(20,stop_when_started);w.chat_box.insert('1.0','sayfa eşleştirmesi');w._send()
        wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls==[0] and stopped and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources']
    finally:w.destroy()
