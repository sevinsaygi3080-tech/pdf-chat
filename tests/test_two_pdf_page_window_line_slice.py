"""Fingerprint-bound long difference-line slices within large page windows."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def docs():
    left=['LEFT%02d'%i for i in range(25)]
    right=['RIGHT%02d'%i for i in range(25)]
    right[10]='UNIQUE_RIGHT_'+('şe\u0301🙂'*600)+'SON'
    return text('same','\n'.join(left)),text('same','\n'.join(right)),right[10]


def test_parser_strict_malformed_stays_local():
    fp='AB'*32
    assert parse_local_action(f'PDF pencere fark satırı: 2 | 1-25 | 2-26 | 31 | 161-2160 | {fp}') == LocalAction('two_pdf_window_line_slice',f'2|1-25|2-26|31|161-2160|{fp.lower()}')
    for q in ('PDF pencere fark satırı', f'PDF pencere fark satırı: 2 | 1-301 | 1-2 | 1 | 1-2 | {fp}', f'PDF pencere fark satırı: 2 | 1-2 | 1-2 | 0 | 1-2 | {fp}', f'PDF pencere fark satırı: 2 | 1-2 | 1-2 | 1 | 1-2001 | {fp}', f'PDF pencere fark satırı: 2 | 1-2 | 1-2 | 1 | 3-2 | {fp}', f'PDF pencere fark satırı: 2 | 1-2 | 1-2 | 1 | 1-2 | bad'):
        assert parse_local_action(q)==LocalAction('two_pdf_window_line_slice_help')
    assert parse_local_action('penceredeki uzun satırı açıkla') is None


def test_long_line_in_later_candidate_batch_uses_global_index():
    from pdfchat_document_compare import compare_page_windows,format_page_windows,slice_window_diff_line
    a,b,target=docs();first=compare_page_windows(a,2,b,2,2,1,25,1,25)
    later=compare_page_windows(a,2,b,2,2,1,25,1,25,candidate_first=21,candidate_last=40,fingerprint=first.fingerprint)
    out=format_page_windows(later,'a','b')
    assert f'PDF pencere fark satırı: 2 | 1-25 | 1-25 | 31 | 161-2160 | {first.fingerprint}' in out
    r=slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,161,2160,first.fingerprint)
    assert (r.source,r.line_number,r.fragment)==(2,11,target[160:2160])


def test_reconstructs_unicode_exactly_and_emits_next_command():
    from pdfchat_document_compare import compare_page_windows,slice_window_diff_line,format_window_diff_line_slice
    a,b,target=docs();fp=compare_page_windows(a,2,b,2,2,1,25,1,25).fingerprint
    first=slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,161,2160,fp)
    out=format_window_diff_line_slice(first,'bad\n**name**','b')
    assert f'PDF pencere fark satırı: 2 | 1-25 | 1-25 | 31 | 2161-{len(target)} | {fp}' in out
    assert 'bad\n' not in out and 'geçmiş' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    last=slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,2161,len(target)+10,fp)
    assert target[:160]+first.fragment+last.fragment==target and last.last==len(target)
    assert 'Devam komutu:' not in format_window_diff_line_slice(last,'a','b')


def test_validation_binding_and_outside_window_mutation():
    from pdfchat_document_compare import compare_page_windows,slice_window_diff_line,PageDiffError
    a,b,target=docs();binding=('path1','path2');fp=compare_page_windows(a,2,b,2,2,1,25,1,25,binding=binding).fingerprint
    bad=[(0,1,3,fp),(True,1,3,fp),(51,1,3,fp),(31,0,3,fp),(31,3,2,fp),(31,1,2001,fp),(31,len(target)+1,len(target)+1,fp),(31,1,3,None),(31,1,3,'bad'),(31,1,3,'0'*64)]
    for candidate,first,last,digest in bad:
        with pytest.raises(PageDiffError):slice_window_diff_line(a,2,b,2,2,1,25,1,25,candidate,first,last,digest,binding=binding)
    with pytest.raises(PageDiffError,match='parmak izi'):
        slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,1,3,fp,binding=('other',))
    # Change a selected page outside a narrower selected window.
    af=2;al=20
    narrowed=compare_page_windows(a,2,b,2,2,af,al,af,al,binding=binding).fingerprint
    with pytest.raises(PageDiffError,match='parmak izi'):
        slice_window_diff_line(a.replace('LEFT00','DIFFER'),2,b,2,2,af,al,af,al,1,1,2,narrowed,binding=binding)
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,1,3,fp,binding=binding,check=stop)


def get_gui_link(w,paths):
    report=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-25 | 1-25')
    cmd=re.search(r'PDF sayfa pencere devamı: 2 \| 1-25 \| 1-25 \| 21-40 \| [0-9a-f]{64}',report).group()
    w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
    return re.search(r'PDF pencere fark satırı: 2 \| 1-25 \| 1-25 \| 31 \| 161-2160 \| [0-9a-f]{64}',report).group()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_window_line_continuation_local_only(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths);w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'Belge 2' in out and 'satırı 11' in out and repr(target[160:2160]) in out
        assert w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel' and not w.history[-1]['sources']
        cmd2=re.search(r'PDF pencere fark satırı: 2 \| 1-25 \| 1-25 \| 31 \| 2161-\d+ \| [0-9a-f]{64}',out).group()
        w.history=[];w.pdf_histories[paths[0]]=[];last=send_gui(w,cmd2)
        assert repr(target[2160:]) in last and 'Devam komutu:' not in last
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected','outside','name','disk'])
def test_gui_window_line_stale_rejected_without_leaking(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths)
        if change=='selected':w.pdfs[paths[0]]['text']=a.replace('LEFT01','MUTATE')
        elif change=='outside':w.pdfs[paths[0]]['text']=a.replace('--- Sayfa 2 ---','--- Sayfa 2 ---\nOUTSIDE')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert ('değişti' in out.lower() or 'eşleşmiyor' in out.lower()) and target[160:200] not in out
    finally:w.destroy()


@GUI
def test_gui_bad_syntax_stays_local(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF pencere fark satırı: 2 | 1-2 | 1-2 | 1 | 1-2 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_large_page_and_nonzero_window_preserves_absolute_line_number():
    from pdfchat_document_compare import compare_page_windows,slice_window_diff_line,format_page_windows
    base=['same%03d'%i for i in range(400)];left=base.copy();right=base.copy()
    left[204]='old';right[204]='NEW'+'z'*240
    a,b=text('\n'.join(left)),text('\n'.join(right))
    r=compare_page_windows(a,1,b,1,1,200,210,200,210)
    assert (2,205,right[204]) in r.rows
    assert f'PDF pencere fark satırı: 1 | 200-210 | 200-210 | 2 | 161-243 | {r.fingerprint}' in format_page_windows(r,'a','b')
    line=slice_window_diff_line(a,1,b,1,1,200,210,200,210,2,161,243,r.fingerprint)
    assert (line.source,line.line_number,line.fragment)==(2,205,right[204][160:])


def test_window_line_uses_existing_fingerprint_protocol():
    # Candidate batch and line slices must use the same existing window token.
    from pdfchat_document_compare import compare_page_windows,slice_window_diff_line,PageDiffError
    a,b,target=docs()
    r=compare_page_windows(a,2,b,2,2,1,25,1,25,binding=('a','b'))
    r2=compare_page_windows(a,2,b,2,2,1,25,1,25,candidate_first=31,candidate_last=31,
                            fingerprint=r.fingerprint,binding=('a','b'))
    sl=slice_window_diff_line(a,2,b,2,2,1,25,1,25,31,161,200,r.fingerprint,binding=('a','b'))
    assert sl.fingerprint==r2.fingerprint==r.fingerprint
    with pytest.raises(PageDiffError):slice_window_diff_line(a,2,b,2,2,2,25,1,25,31,161,200,r.fingerprint,binding=('a','b'))


@GUI
@pytest.mark.parametrize('change',['record','disk'])
def test_gui_change_during_window_line_worker_hides_partial(tmp_path,monkeypatch,change):
    from pathlib import Path
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths);orig=dc.slice_window_diff_line
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'slice_window_diff_line',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and target[160:200] not in out
    finally:w.destroy()


@GUI
def test_gui_window_line_cancel_hides_partial(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event()
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths);orig=dc.slice_window_diff_line
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'slice_window_diff_line',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and target[160:200] not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_window_line_unknown_identity_warns(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths);Path(paths[0]).write_bytes(b'unknown identity changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and repr(target[160:2160]) in out
    finally:w.destroy()


@GUI
def test_gui_window_line_known_files_hashed_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,target=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        cmd=get_gui_link(w,paths);orig=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert repr(target[160:2160]) in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()


def test_fingerprint_from_previous_release_remains_compatible():
    # Captured independently using pdf-chat-debian13-pencere-aday-devami.zip.
    from pdfchat_document_compare import compare_page_windows, slice_window_diff_line
    a='alpha\nleft\nend'; b='alpha\nright'+'z'*230+'\nend'
    old='d12a5e9c6a3e53f2725acd50bcecdf2721fb426e80e752d4c831bddb07930d77'
    r=compare_page_windows(a,1,b,1,1,1,3,1,3,binding=('a','b'))
    assert r.fingerprint==old
    s=slice_window_diff_line(a,1,b,1,1,1,3,1,3,2,161,235,old,binding=('a','b'))
    assert s.fragment==('right'+'z'*230)[160:]
