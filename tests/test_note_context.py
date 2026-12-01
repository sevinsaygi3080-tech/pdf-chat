"""Offline note-list context, page-boundary evidence and cautious geometry."""
from pathlib import Path
import fitz
import pytest

import pdf_chat_app_v44 as app
import pdfchat_note_context as notes
from pdfchat_local_actions import LocalAction, parse_local_action, execute_local_action
from pdfchat_citation_inventory import scan_pages


def entries(pages):
    inv=scan_pages(pages)
    return [notes.NumberedEntry(n,e) for e in inv.entries if (n:=notes._entry_number(e)) is not None],inv.skipped


def groups(pages):
    es,sk=entries(pages)
    return notes._group_entries(pages,es,sk)


def test_exact_commands_do_not_intercept_questions():
    assert parse_local_action('dipnot adayları')==LocalAction('note_context')
    assert parse_local_action('yerel dipnot adayları listele')==LocalAction('note_context')
    assert parse_local_action('dipnot ara: 18')==LocalAction('note_context','18')
    assert parse_local_action('dipnot ara: 01')==LocalAction('note_context','01')
    for invalid in ('dipnot ara:', 'dipnot ara: foo','dipnot ara: 0','dipnot ara: 12345'):
        assert parse_local_action(invalid)==LocalAction('note_help')
    for question in ('dipnotları açıkla', '18. dipnotu özetle', 'dipnot adayları nedir?'):
        assert parse_local_action(question) is None


def test_two_chapter_list_candidates_do_not_link_same_number():
    pages=['Gövde bölümü Alfa¹. Başka bir bölüm Beta¹.',
           '### 1. Alfa\n\n1. A. Smith, Birinci, 2010.\n\n2. B. Brown, İkinci, 2011.\n\n'
           '### 2. Beta\n\n1. C. Green, Diğer, 2012.\n\n2. D. White, Son, 2013.']
    gs=groups(pages)
    assert len(gs)==2
    assert [g.heading for g in gs]==['1. Alfa','2. Beta']
    assert [tuple(e.number for e in g.entries) for g in gs]==[('1','2'),('1','2')]
    inv=scan_pages(pages)
    r=notes.NoteContext(2,gs,tuple(entries(pages)[0]),inv.marks,(),(),(),(),0.1)
    report,sources=notes.format_note_context(r,pages,number='1')
    assert 'Numaralı not/künye satırı adayları: 2' in report
    assert 'üst simgeler belge sonundaki notlara otomatik bağlanmaz' in report
    assert 'Başlıkla başlayan ardışık not-listesi adayları: 2' in report
    assert sources==(1,2)


def test_continuation_is_separately_evidenced_not_joined():
    pages=['### 1. Bölüm\n\n1. A. Smith, 2010.\n\n2. B. Brown, [Dünya ve\n\n1',
           'yaşam], 2012.\n\n3. C. Green, 2013.']
    gs=groups(pages)
    assert len(gs)==1 and len(gs[0].entries)==3
    c=gs[0].continuations[0]
    assert (c.number,c.page,c.next_page)==('2',1,2)
    assert c.ignored_footer and 'yaşam]' in c.beginning
    assert 'yaşam' not in gs[0].entries[1].item.text


@pytest.mark.parametrize('change',[
    lambda x:x.replace('[Dünya ve','Dünya ve'), # no unclosed bracket
    lambda x:x[:-1]+'4', # footer not physical page
])
def test_ambiguous_boundary_not_attached(change):
    pages=[change('### 1. Bölüm\n\n1. A. Smith, 2010.\n\n2. B. Brown, [Dünya ve\n\n1'),
           'yaşam], 2012.\n\n3. C. Green, 2013.']
    g=groups(pages)[0]
    assert len(g.entries)==2 and not g.continuations


def test_note_sequences_without_headings_are_not_fabricated():
    assert not groups(['1. A. Smith, 2010.\n2. B. Brown, 2011.'])
    assert not groups(['### 1. Bölüm\nBody paragraph.\n1. A. Smith, 2010.\n2. B. Brown, 2011.'])
    assert not groups(['### 1. Bölüm\n1. A. Smith, 2010.\n1. B. Brown, 2011.'])
    assert not groups(['### 1. Bölüm\n1. A. Smith, 2010.\n3. B. Brown, 2011.'])
    assert not groups(['### 1. Bölüm\n1. A. Smith, 2010.\n### Alt bölüm\n2. B. Brown, 2011.'])
    assert not groups(['### 1. Bölüm\n1. Bu sıradan bir paragraftır.\n2. Başka bir sıradan paragraf.'])


def test_missing_note_and_heading_interrupt_group():
    pages=['### 1. İlk\n1. A. Smith, 2010.\n2. B. Brown, 2011.\n'
           '3. Aday filtre dışında kalan sıradan metin.\n4. D. White, 2014.']
    g=groups(pages)[0]
    assert [e.number for e in g.entries]==['1','2']
    pages=['### 1. İlk\n1. A. Smith, 2010.\n2. B. Brown, 2011.\n'
           '### Başka başlık\n3. D. White, 2014.']
    g=groups(pages)[0]
    assert [e.number for e in g.entries]==['1','2']


def marker(page,text,num,x=40,y=120):
    page.insert_text((x,y),text,fontsize=12)
    end=x+fitz.get_text_length(text,fontsize=12)
    page.insert_text((end,y-4),str(num),fontsize=7)


def note(page,text,num,x=40,y=350):
    page.insert_text((x,y),str(num),fontsize=7)
    page.insert_text((x+fitz.get_text_length(str(num),fontsize=7)+.3,y),text,fontsize=10)


def pdf(tmp_path,populate):
    path=tmp_path/'notes.pdf'
    doc=fitz.open();page=doc.new_page(width=400,height=400)
    populate(page);doc.save(path);doc.close()
    return str(path)


def test_geometry_same_page_candidate_and_full_scan(tmp_path,monkeypatch):
    path=pdf(tmp_path,lambda p:(marker(p,'Useful source',1),note(p,'A sufficiently long source note.',1)))
    r,error=notes.scan_note_context(path,['Useful source¹'])
    assert not error and len(r.pairs)==1
    assert r.pairs[0].page==1 and r.pairs[0].number=='1'
    assert 'long source note' in r.pairs[0].note_text
    output,source=notes.format_note_context(r,['Useful source¹'],number='1')
    assert 'geometrik işaret–alt not çifti adayı: 1' in output and source==(1,)
    assert 'eşleşme doğrulama değildir' in output
    monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API kullanılamaz'))
    result=execute_local_action(LocalAction('note_context','1'),'Useful source¹',1,app._physical_pdf_pages,pdf_path=path)
    assert '0 API çağrısı' in result.text and result.pages==(1,)


def test_same_number_on_different_pages_stays_separate(tmp_path):
    path=tmp_path/'two.pdf';doc=fitz.open()
    for text in ('Alfa subject','Beta subject'):
        p=doc.new_page(width=400,height=400);marker(p,text,1);note(p,text+' note description.',1)
    doc.save(path);doc.close()
    r,error=notes.scan_note_context(str(path),['Alfa subject¹','Beta subject¹'])
    assert not error and [(x.page,x.number) for x in r.pairs]==[(1,'1'),(2,'1')]
    assert 'Alfa subject note' in r.pairs[0].note_text
    assert 'Beta subject note' in r.pairs[1].note_text


@pytest.mark.parametrize('populate',[
    lambda p:(marker(p,'First source',1),marker(p,'Second source',1,y=180),note(p,'A sufficiently long note here.',1)),
    lambda p:(marker(p,'First source',1),note(p,'First sufficiently long note.',1,y=340),note(p,'Second sufficiently long note.',1,y=360)),
    lambda p:(marker(p,'Right column word',1,x=220),note(p,'Left column note not the same.',1,x=40)),
    lambda p:(marker(p,'Numeric value 42',1),note(p,'Source note description.',1)),
])
def test_ambiguous_or_different_column_never_pairs(tmp_path,populate):
    path=pdf(tmp_path,populate)
    with fitz.open(path) as d:
        pairs,status=notes._geometry_page(d[0])
    assert status=='ok' and not pairs


def test_page_line_cap_suppresses_all_pairs_and_discloses(tmp_path,monkeypatch):
    path=pdf(tmp_path,lambda p:(marker(p,'First source',1),note(p,'A sufficiently long note here.',1)))
    monkeypatch.setattr(notes,'_MAX_LINES',1)
    r,error=notes.scan_note_context(path,['First source¹'])
    assert not error and not r.pairs and r.geometry_skipped==(1,)
    out,_=notes.format_note_context(r,['First source¹'])
    assert 'geometri taraması yapılamayan' in out


def test_page_mismatch_invalid_path_and_missing_boundaries(tmp_path):
    path=pdf(tmp_path,lambda p:None)
    r,error=notes.scan_note_context(path,['first','second'])
    assert r is None and 'uyuşmuyor' in error
    r,error=notes.scan_note_context(path+'-missing',['first'])
    assert r is None and 'erişilemiyor' in error
    result=execute_local_action(LocalAction('note_context'),'no page boundaries',2,app._physical_pdf_pages,pdf_path=path)
    assert 'doğrulanamadı' in result.text and not result.pages


def test_source_file_changed_during_scan_refuses_results(tmp_path,monkeypatch):
    import pdfchat_page_numbering as numbering
    path=pdf(tmp_path,lambda p:None)
    it=iter([(1,2,3,4),(1,2,3,5)])
    monkeypatch.setattr(numbering,'_stat_key',lambda _:next(it))
    result,error=notes.scan_note_context(path,['page'])
    assert result is None and 'değişti' in error


def test_inventory_overflow_is_disclosed_and_no_false_group(tmp_path,monkeypatch):
    import pdfchat_citation_inventory as citations
    path=pdf(tmp_path,lambda p:None)
    monkeypatch.setattr(citations,'MAX_STORED',1)
    pages=['### 1. Bölüm\n1. A. Smith, 2010.\n2. B. Brown, 2011.']
    r,error=notes.scan_note_context(path,pages)
    assert not error and not r.groups and r.overflow
    text,_=notes.format_note_context(r,pages)
    assert 'sonuçlar eksik olabilir' in text


def test_unclosed_note_without_prefix_and_multiple_paragraphs_do_not_cross():
    first='### 1. Bölüm\n1. A. Smith, 2010.\n2. B. Brown, [unfinished\n\n1'
    for prefix in ('', 'a false closing]\n\nUnrelated paragraph.\n\n'):
        g=groups([first,prefix+'3. C. Green, 2013.'])[0]
        assert [e.number for e in g.entries]==['1','2'] and not g.continuations


def note_identity_fixture(tmp_path):
    path=tmp_path/'identity-note.pdf';doc=fitz.open()
    p=doc.new_page(width=400,height=400);marker(p,'Useful source',1);note(p,'A sufficiently long source note.',1)
    doc.new_page(width=400,height=400);doc.save(path);doc.close()
    pages=['Useful source¹','### 1. Bolum\n1. A. Smith, 2010.\n2. B. Brown, 2011.']
    return str(path),pages


@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
def test_notes_loaded_identity_before_text_or_geometry(tmp_path,monkeypatch,state):
    import hashlib
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state];calls=[];old=notes.scan_pages
    def scanned(*a,**k):calls.append(1);return old(*a,**k)
    monkeypatch.setattr(notes,'scan_pages',scanned)
    r,e=notes.scan_note_context(path,pages,loaded_pdf_sha256=digest);out,sources=notes.format_note_context(r,pages,e,number='1')
    if state in ('match','unknown'):
        assert not e and calls and 'Useful source' in out and sources==(1,2) and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
    else:assert not r and not sources and not calls and 'yeniden açın' in e and 'Useful source' not in out


@pytest.mark.parametrize('phase',['text','geometry','final'])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_notes_change_cancel_drops_all_candidates(tmp_path,monkeypatch,phase,event):
    import hashlib,pdfchat_ocr_index as ix,pdfchat_page_numbering as pn
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();st=pn._stat_key(path);changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if (phase=='text' and 'metni' in msg and 'sayfa 2/' in msg) or (phase=='geometry' and 'geometrisi' in msg and 'sayfa 2/' in msg) or (phase=='final' and 'sonrasında yeniden doğrulanıyor' in msg):
            changed[0]=True
            if event=='same-stat':
                with open(path,'ab') as f:f.write(b' ')
    r,e=notes.scan_note_context(path,pages,loaded_pdf_sha256=sha,progress=progress,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,sources=notes.format_note_context(r,pages,e,number='1')
    assert changed[0] and not r and not sources and 'Useful source' not in out and 'Smith' not in out
    assert ('durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower())


def test_notes_snapshot_exception_before_hash(tmp_path,monkeypatch):
    import pdfchat_ocr_index as ix
    path,pages=note_identity_fixture(tmp_path);monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    r,e=notes.scan_note_context(path,pages,snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_notes_guard_during_geometry_not_downgraded_to_skip(tmp_path,monkeypatch,event):
    import hashlib
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False];old=fitz.Page.get_text
    def text(page,*a,**k):
        value=old(page,*a,**k);changed[0]=True;return value
    monkeypatch.setattr(fitz.Page,'get_text',text)
    r,e=notes.scan_note_context(path,pages,loaded_pdf_sha256=sha,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not r and ('durduruldu' in e if event=='cancel' else 'yeniden açın' in e)


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_notes_change_after_final_hash_discards(tmp_path,monkeypatch,event):
    import hashlib,pdfchat_ocr_index as ix
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();flag=[False];calls=[];old=ix._hash_file
    def hashed(*a,**k):
        value=old(*a,**k);calls.append(1)
        if len(calls)==2:flag[0]=True
        return value
    monkeypatch.setattr(ix,'_hash_file',hashed)
    r,e=notes.scan_note_context(path,pages,loaded_pdf_sha256=sha,cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert len(calls)==2 and not r and ('durduruldu' in e if event=='cancel' else 'yeniden açın' in e)


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_notes_discard_change_during_format(tmp_path,monkeypatch,event):
    import hashlib
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();text='\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages));flag=[False];old=notes.format_note_context
    def formatted(*a,**k):value=old(*a,**k);flag[0]=True;return value
    monkeypatch.setattr(notes,'format_note_context',formatted)
    result=execute_local_action(LocalAction('note_context','1'),text,2,app._physical_pdf_pages,pdf_path=path,loaded_pdf_sha256=sha,cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert flag[0] and not result.pages and 'Useful source' not in result.text and 'Smith' not in result.text and ('durduruldu' in result.text if event=='cancel' else 'yeniden açın' in result.text)


@pytest.mark.parametrize('command',['dipnot adayları','dipnot ara: 1'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_notes_identity_and_snapshot(tmp_path,monkeypatch,command,state):
    import os,hashlib
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();text='\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages));w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':text,'name':'test.pdf','pages':2,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));old=notes.scan_note_context
        if state=='snapshot':
            def change(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return value
            monkeypatch.setattr(notes,'scan_note_context',change)
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state in ('match','unknown'):
            assert 'Useful source' in out and w.history[-1]['sources']==[1,2] and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'Useful source' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('command',['dipnot adayları','dipnot ara: 1'])
@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_notes_record_replaced_at_boundaries(tmp_path,monkeypatch,command,phase):
    import os,hashlib,pdfchat_ocr_index as ix
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();text='\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages));w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':text,'name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if phase=='before_worker':old=w._record_user_message_for_send
        else:old=app.execute_local_action
        def change(*a,**k):
            value=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        if phase=='before_worker':monkeypatch.setattr(w,'_record_user_message_for_send',change);monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('hash'))
        else:monkeypatch.setattr(app,'execute_local_action',change)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'Useful source' not in out and 'Smith' not in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_notes_stop_during_geometry(tmp_path,monkeypatch):
    import os,hashlib,time
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path,pages=note_identity_fixture(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();text='\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages));w=setup_app(monkeypatch);calls=[];stopped=[];old=fitz.Page.get_text
    try:
        w.pdfs[path]={'text':text,'name':'test.pdf','pages':2,'loaded_pdf_sha256':sha};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def slow(page,*a,**k):calls.append(1);time.sleep(.4);return old(page,*a,**k)
        monkeypatch.setattr(fitz.Page,'get_text',slow);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop():
            if calls:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','dipnot adayları');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'] and 'Useful source' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_notes_long_bracket_and_group_loops_are_cooperative():
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):notes._open_bracket('a'*10000,check=check)
    calls.clear()
    item=notes.Item(1,0,1,'1. A. Smith, 2010.')
    with pytest.raises(InterruptedError):notes._group_entries(['x'],[notes.NumberedEntry('1',item)]*150,(),check=check)
    assert len(calls)==2


def test_notes_geometry_line_processing_checks_periodically():
    class Rect:x0=0;y0=0;width=400;height=400
    class Page:
        rotation=0;rect=Rect();number=0
        def get_text(self,*a,**k):return {'blocks':[{'lines':[{'spans':[],'bbox':(0,0,1,1)}]*150}]}
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==5:raise InterruptedError()
    with pytest.raises(InterruptedError):notes._geometry_page(Page(),check=check)
    assert len(calls)==5


def test_notes_output_filter_checks_periodically():
    item=notes.Item(1,0,1,'1. A. Smith, 2010.');entry=notes.NumberedEntry('1',item)
    result=notes.NoteContext(1,(),tuple([entry]*150),(),(),(),(),(),0.1)
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):notes.format_note_context(result,['x'],number='1',check=check)
    assert len(calls)==3
