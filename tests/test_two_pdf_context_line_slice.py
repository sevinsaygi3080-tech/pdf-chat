"""Bounded slices of long neighbors in a fingerprint-bound diff context."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_explicit_and_invalid_stays_local():
    fp='AB'*32
    assert parse_local_action(f'PDF fark çevresi satırı: 2 | 1 | 3 | 161-2160 | {fp}')==LocalAction('two_pdf_context_line_slice',f'2|1|3|161-2160|{fp.lower()}')
    for q in ('PDF fark çevresi satırı',f'PDF fark çevresi satırı: 2 | 0 | 3 | 1-2 | {fp}',f'PDF fark çevresi satırı: 2 | 1 | 0 | 1-2 | {fp}',f'PDF fark çevresi satırı: 2 | 1 | 3 | 1-2001 | {fp}',f'PDF fark çevresi satırı: 2 | 1 | 3 | 2-1 | {fp}',f'PDF fark çevresi satırı: 2 | 1 | 3 | 1-2 | bad'):
        assert parse_local_action(q)==LocalAction('two_pdf_context_line_slice_help')
    assert parse_local_action('komşu satır ne anlatıyor?') is None


def docs():
    before='BEFORE'+'şe\u0301🙂'*600+'SON';after='AFTER'+'z'*260
    return text('first','edge\n'+before+'\nold\n'+after+'\nend'),text('second','edge\n'+before+'\nnew\n'+after+'\nend'),before,after


def test_context_report_offers_separate_links_for_long_neighbors():
    from pdfchat_document_compare import compare_page_details,context_diff_line,format_diff_line_context
    a,b,before,after=docs();r=compare_page_details(a,2,b,2,2);context=context_diff_line(a,2,b,2,2,1,r.fingerprint)
    assert (context.source,context.line_number)==(1,3)
    out=format_diff_line_context(context,'a','b')
    assert f'PDF fark çevresi satırı: 2 | 1 | 2 | 161-2160 | {r.fingerprint}' in out
    assert f'PDF fark çevresi satırı: 2 | 1 | 4 | 161-{len(after)} | {r.fingerprint}' in out
    assert 'komşu' in out.lower() and 'önizleme' in out.lower()


def test_slices_reconstruct_unicode_neighbor_and_stay_in_source():
    from pdfchat_document_compare import compare_page_details,slice_diff_context_line,format_diff_context_line_slice
    a,b,before,after=docs();fp=compare_page_details(a,2,b,2,2).fingerprint
    r=slice_diff_context_line(a,2,b,2,2,1,2,161,2160,fp)
    assert (r.source,r.selected_line_number,r.line_number,r.fragment)==(1,3,2,before[160:2160])
    out=format_diff_context_line_slice(r,'bad\n**name**','b')
    assert f'PDF fark çevresi satırı: 2 | 1 | 2 | 2161-{len(before)} | {fp}' in out
    assert 'bad\n' not in out and 'geçmiş' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    last=slice_diff_context_line(a,2,b,2,2,1,2,2161,len(before)+10,fp)
    assert before[:160]+r.fragment+last.fragment==before and last.last==len(before)
    assert 'Devam komutu:' not in format_diff_context_line_slice(last,'a','b')
    # Candidate 2 is the other document, not a cross-document aligned neighbor.
    right=slice_diff_context_line(a,2,b,2,2,2,4,161,len(after),fp)
    assert right.source==2 and right.fragment==after[160:]


def test_bounds_fingerprint_binding_and_cancel():
    from pdfchat_document_compare import compare_page_details,slice_diff_context_line,PageDiffError
    a,b,before,after=docs();binding=('path1','path2');fp=compare_page_details(a,2,b,2,2,binding=binding).fingerprint
    invalid=[(0,2,1,3,fp),(True,2,1,3,fp),(1,0,1,3,fp),(1,3,1,3,fp),(1,6,1,3,fp),(1,True,1,3,fp),
             (1,2,0,3,fp),(1,2,2,1,fp),(1,2,1,2001,fp),(1,2,len(before)+1,len(before)+1,fp),(1,2,1,3,None),(1,2,1,3,'0'*64)]
    for candidate,line,first,last,digest in invalid:
        with pytest.raises(PageDiffError):slice_diff_context_line(a,2,b,2,2,candidate,line,first,last,digest,binding=binding)
    with pytest.raises(PageDiffError,match='parmak izi'):
        slice_diff_context_line(a,2,b,2,2,1,2,1,3,fp,binding=('other',))
    with pytest.raises(PageDiffError,match='parmak izi'):
        slice_diff_context_line(a,2,b.replace('new','different'),2,2,1,2,1,3,fp,binding=binding)
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):slice_diff_context_line(a,2,b,2,2,1,2,1,3,fp,binding=binding,check=stop)


def test_reject_non_neighbor_even_if_line_exists_and_page_edges():
    from pdfchat_document_compare import compare_page_details,slice_diff_context_line,PageDiffError
    a=text('old\na\nb\nc');b=text('new\na\nb\nc');fp=compare_page_details(a,1,b,1,1).fingerprint
    assert slice_diff_context_line(a,1,b,1,1,1,3,1,2,fp).fragment=='b'
    with pytest.raises(PageDiffError):slice_diff_context_line(a,1,b,1,1,1,4,1,1,fp)


def context_command(w,paths):
    report=send_gui(w,'PDF sayfa farkı: 2')
    cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
    w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
    return re.search(r'PDF fark çevresi satırı: 2 \| 1 \| 2 \| 161-2160 \| [0-9a-f]{64}',out).group()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_long_neighbor_slices_are_local(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        a,b,before,after=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'Belge 1' in out and 'satır 2' in out and repr(before[160:2160]) in out
        assert w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel' and not w.history[-1]['sources']
        cmd2=re.search(r'PDF fark çevresi satırı: 2 \| 1 \| 2 \| 2161-\d+ \| [0-9a-f]{64}',out).group()
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd2)
        assert repr(before[2160:]) in out and 'Devam komutu:' not in out
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['text','name','disk'])
def test_gui_stale_neighbor_slice_is_not_disclosed(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,before,after=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths)
        if change=='text':w.pdfs[paths[0]]['text']=a.replace('BEFORE','CHANGE')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert ('değişti' in out.lower() or 'eşleşmiyor' in out.lower()) and before[160:200] not in out
    finally:w.destroy()


@GUI
def test_gui_bad_syntax_stays_offline(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF fark çevresi satırı: 2 | 1 | 2 | 1-2 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['record','disk'])
def test_gui_change_during_worker_hides_neighbor_fragment(tmp_path,monkeypatch,change):
    from pathlib import Path
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,before,_=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths);orig=dc.slice_diff_context_line
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'slice_diff_context_line',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and before[160:200] not in out
    finally:w.destroy()


@GUI
def test_gui_cancel_neighbor_slice_hides_partial(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event()
    try:
        a,b,before,_=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths);orig=dc.slice_diff_context_line
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'slice_diff_context_line',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and before[160:200] not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_neighbor_slice_warns_for_unknown_identity(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        a,b,before,_=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths);Path(paths[0]).write_bytes(b'unknown changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and repr(before[160:2160]) in out
    finally:w.destroy()


@GUI
def test_gui_neighbor_slice_hashes_known_pdfs_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,before,_=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=context_command(w,paths);orig=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert repr(before[160:2160]) in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
