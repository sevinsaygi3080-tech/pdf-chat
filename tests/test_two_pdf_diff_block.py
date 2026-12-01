"""Bounded, fingerprint-bound views of one SequenceMatcher difference block."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_and_invalid_command_remain_local():
    token='AB'*32
    assert parse_local_action(f'PDF fark bloğu: 2 | 1 | {token}')==LocalAction('two_pdf_diff_block',f'2|1|{token.lower()}')
    for q in ('PDF fark bloğu','PDF fark bloğu: 2 | 1 | wrong', f'PDF fark bloğu: 2 | 0 | {token}',f'PDF fark bloğu: 2 | 1',f'PDF fark bloğu: 2 | 1 | {token} extra'):
        assert parse_local_action(q)==LocalAction('two_pdf_diff_block_help')
    assert parse_local_action('Bu fark bloğunun anlamı nedir?') is None


def test_block_replacement_separates_sources_and_includes_selected_candidate():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, format_diff_candidate_block, format_page_details
    a=text('eşit önce\neski 1\neski 2\neşit sonra');b=text('eşit önce\nyeni 1\nyeni 2\neşit sonra')
    r=compare_page_details(a,1,b,1,1)
    assert f'PDF fark bloğu: 1 | <aday no> | {r.fingerprint}' in format_page_details(r,'a','b')
    x=diff_candidate_block(a,1,b,1,1,1,r.fingerprint)
    assert x.source==1 and x.line_number==2 and x.tag=='replace'
    assert x.left_rows==((2,'eski 1'),(3,'eski 2')) and x.right_rows==((2,'yeni 1'),(3,'yeni 2'))
    out=format_diff_candidate_block(x,'bir','iki')
    assert all(t in out for t in ('eski 1','eski 2','yeni 1','yeni 2','seçili','algoritma'))
    assert 'eşit önce' not in out and 'eşit sonra' not in out and 'çevrimiçi istek yapılmadı' in out.lower()
    other=diff_candidate_block(a,1,b,1,1,4,r.fingerprint)
    assert (other.source,other.line_number)==(2,3) and other.tag=='replace'
    assert other.left_rows==x.left_rows and other.right_rows==x.right_rows


def test_insert_and_delete_are_not_implicitly_old_or_new():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, format_diff_candidate_block
    a=text('ortak\nson');b=text('ortak\ntek fark\nson')
    fp=compare_page_details(a,1,b,1,1).fingerprint
    r=diff_candidate_block(a,1,b,1,1,1,fp)
    assert r.tag=='insert' and not r.left_rows and r.right_rows==((2,'tek fark'),)
    out=format_diff_candidate_block(r,'a','b')
    assert 'bu blokta satır yok' in out.lower() and 'önceki/sonraki' in out
    fp2=compare_page_details(b,1,a,1,1).fingerprint
    r2=diff_candidate_block(b,1,a,1,1,1,fp2)
    assert r2.tag=='delete' and r2.left_rows==((2,'tek fark'),) and not r2.right_rows


def test_bounded_large_block_keeps_selected_and_indicates_omissions():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, format_diff_candidate_block
    a=text('\n'.join('A%02d'%i for i in range(30)))
    b=text('\n'.join('B%02d'%i for i in range(30)))
    fp=compare_page_details(a,1,b,1,1).fingerprint
    # candidates are ordered in balanced 20-row blocks; pick the last one.
    block=diff_candidate_block(a,1,b,1,1,60,fp)
    assert len(block.left_rows)==len(block.right_rows)==10
    assert (block.line_number, 'B29') in block.right_rows
    out=format_diff_candidate_block(block,'a','b')
    assert '30' in out and ('gösterilmedi' in out or 'ilk' in out.lower()) and 'B29' in out
    assert 'A20' not in out


def test_preview_length_escape_and_candidate_long_slice():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, format_diff_candidate_block
    a=text('a'*500+'\u200b');b=text('b'*500)
    fp=compare_page_details(a,1,b,1,1).fingerprint
    out=format_diff_candidate_block(diff_candidate_block(a,1,b,1,1,1,fp),'bad\n**x**','b')
    assert 'a'*161 not in out and 'b'*161 not in out and 'bad\n' not in out
    assert f'PDF fark satırı: 1 | 1 | 161-501 | {fp}' in out
    assert 'geçmiş' in out.lower()


def test_block_validates_token_binding_candidate_and_cancellation():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, PageDiffError
    a,b=text('a'),text('b');binding=('p1','p2')
    fp=compare_page_details(a,1,b,1,1,binding=binding).fingerprint
    for n,t in [(0,fp),(True,fp),(3,fp),(1,'bad'),(1,'0'*64),(1,None)]:
        with pytest.raises(PageDiffError):diff_candidate_block(a,1,b,1,1,n,t,binding=binding)
    with pytest.raises(PageDiffError,match='parmak izi'):diff_candidate_block(a,1,b,1,1,1,fp,binding=('x','p2'))
    with pytest.raises(PageDiffError,match='parmak izi'):diff_candidate_block(a,1,text('c'),1,1,1,fp,binding=binding)
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):diff_candidate_block(a,1,b,1,1,1,fp,binding=binding,check=stop)


def test_fingerprint_binds_opcode_grouping_not_only_order(monkeypatch):
    import pdfchat_document_compare as dc
    # Same candidate sequence, different valid opcodes for the same input.
    a,b=text('a\nb'),text('c\nd')
    original=dc.compare_page_details(a,1,b,1,1)
    class Alternative:
        def __init__(self,*args,**kw):pass
        def get_opcodes(self):return [('delete',0,2,0,0),('insert',2,2,0,2)]
    monkeypatch.setattr(dc,'SequenceMatcher',Alternative)
    changed=dc.compare_page_details(a,1,b,1,1)
    assert changed.rows==original.rows
    assert changed.fingerprint!=original.fingerprint
    with pytest.raises(dc.PageDiffError,match='parmak izi'):
        dc.diff_candidate_block(a,1,b,1,1,1,original.fingerprint)


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_block_local_output(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        w.pdfs[paths[0]]['text']=text('same','eşit\neski\nson')
        w.pdfs[paths[1]]['text']=text('same','eşit\nyeni\nson')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'eski' in out and 'yeni' in out and 'eşit' not in out
        assert w.history[-1]['sources']==[] and w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel'
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected_text','name','disk'])
def test_gui_block_rejects_stale_without_disclosure(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRETLEFT')
        w.pdfs[paths[1]]['text']=text('same','SECRETRIGHT')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        if change=='selected_text':w.pdfs[paths[0]]['text']=text('same','changed')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert ('eşleşmiyor' in out.lower() or 'değişti' in out.lower()) and 'SECRET' not in out
    finally:w.destroy()


@GUI
def test_gui_mutation_during_block_worker_hides_output(tmp_path,monkeypatch):
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRETLEFT');w.pdfs[paths[1]]['text']=text('same','SECRETRIGHT')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        orig=dc.diff_candidate_block
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
            return result
        monkeypatch.setattr(dc,'diff_candidate_block',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and 'SECRET' not in out
    finally:w.destroy()


@GUI
def test_gui_bad_syntax_stays_offline(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,cross=True)
    try:
        out=send_gui(w,'PDF fark bloğu: 2 | 1 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_old_v3_token_is_rejected_for_all_continuation_kinds():
    import hashlib
    from pdfchat_document_compare import compare_page_details, context_diff_line, slice_diff_line, diff_candidate_block, PageDiffError
    a,b=text('old'),text('new')
    digest=hashlib.sha256(b'pdfchat-two-page-line-diff-v3\0')
    for value in ('1','1','1','0','old','new'):
        encoded=value.encode();digest.update(len(encoded).to_bytes(8,'big'));digest.update(encoded)
    digest.update((2).to_bytes(4,'big'))
    for source in (1,2):digest.update(bytes((source,)));digest.update((1).to_bytes(4,'big'))
    v3=digest.hexdigest()
    assert v3!=compare_page_details(a,1,b,1,1).fingerprint
    for call in (lambda:compare_page_details(a,1,b,1,1,fingerprint=v3),
                 lambda:context_diff_line(a,1,b,1,1,1,v3),
                 lambda:slice_diff_line(a,1,b,1,1,1,1,3,v3),
                 lambda:diff_candidate_block(a,1,b,1,1,1,v3)):
        with pytest.raises(PageDiffError,match='parmak izi'):call()


@GUI
def test_gui_block_cancel_hides_partial_output(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    release=threading.Event();started=threading.Event()
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRETLEFT');w.pdfs[paths[1]]['text']=text('same','SECRETRIGHT')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        original=dc.diff_candidate_block
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return original(*args,**kwargs)
        monkeypatch.setattr(dc,'diff_candidate_block',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop)
        out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and 'SECRET' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_unknown_identity_warns_for_block(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        Path(paths[0]).write_bytes(b'changed unknown identity')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and 'eski' in out and 'yeni' in out
    finally:w.destroy()


@GUI
def test_gui_known_identities_hashed_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        original=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return original(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'eski' in out and 'yeni' in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
