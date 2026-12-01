"""Context for an authenticated candidate in a large page window."""
import re
from pathlib import Path
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def docs():
    left=[f'EQUAL-{i:03d}' for i in range(400)]
    right=left.copy()
    right[199]='NEW-CANDIDATE-'+'x'*190
    right[198]='LONG-NEIGHBOR-'+'y'*200
    return text('\n'.join(left)),text('\n'.join(right)),left,right


def test_parser_and_invalid_commands_stay_local():
    fp='AB'*32
    assert parse_local_action(f'PDF pencere fark bağlamı: 1 | 200-200 | 200-200 | 2 | {fp}') == LocalAction('two_pdf_window_context',f'1|200-200|200-200|2|{fp.lower()}')
    for query in ('PDF pencere fark bağlamı: 1 | 1-2 | 1-2 | 0 | '+fp,
                  'PDF pencere fark bağlamı: 1 | 1-301 | 1-2 | 1 | '+fp,
                  'PDF pencere fark bağlamı: 1 | 1-2 | 1-2 | 1 | not-a-sha'):
        assert parse_local_action(query).kind=='two_pdf_window_context_help'


def test_context_crosses_window_boundary_but_only_within_same_page():
    from pdfchat_document_compare import compare_page_windows,context_window_diff_line,format_window_diff_context,format_page_windows
    a,b,left,right=docs();w=compare_page_windows(a,1,b,1,1,200,200,200,200,binding=('a','b'))
    cmd=f'PDF pencere fark bağlamı: 1 | 200-200 | 200-200 | 2 | {w.fingerprint}'
    assert cmd in format_page_windows(w,'a','b')
    ctx=context_window_diff_line(a,1,b,1,1,200,200,200,200,2,w.fingerprint,binding=('a','b'))
    assert (ctx.source,ctx.line_number)==(2,200)
    assert ctx.rows==tuple((i,right[i-1]) for i in range(198,203))
    out=format_window_diff_context(ctx,'a','b')
    assert 'Satır 200 [seçili fark adayı]' in out and 'pencere dışına' in out
    assert 'otomatik hizalama' in out and 'çevrimiçi istek yapılmadı' in out.lower()
    assert f'PDF pencere fark satırı: 1 | 200-200 | 200-200 | 2 | 161-204 | {w.fingerprint}' in out
    assert repr(right[198]) not in out and 'komşu' in out.lower()


def test_page_edges_unequal_candidates_and_stale():
    from pdfchat_document_compare import compare_page_windows,context_window_diff_line,PageDiffError
    a=text('a\nsame\nlast');b=text('b\nsame\nLAST');fp=compare_page_windows(a,1,b,1,1,1,1,1,1,binding=('p','q')).fingerprint
    c=context_window_diff_line(a,1,b,1,1,1,1,1,1,1,fp,binding=('p','q'))
    assert c.rows==((1,'a'),(2,'same'),(3,'last'))
    fp2=compare_page_windows(a,1,b,1,1,3,3,3,3).fingerprint
    assert [i for i,_ in context_window_diff_line(a,1,b,1,1,3,3,3,3,2,fp2).rows]==[1,2,3]
    for args in ((0,fp),(3,fp),(True,fp),(1,'bad'),(1,'0'*64)):
        with pytest.raises(PageDiffError):context_window_diff_line(a,1,b,1,1,1,1,1,1,*args,binding=('p','q'))
    with pytest.raises(PageDiffError,match='parmak izi'):
        context_window_diff_line(a.replace('last','changed'),1,b,1,1,1,1,1,1,1,fp,binding=('p','q'))
    with pytest.raises(PageDiffError,match='parmak izi'):
        context_window_diff_line(a,1,b,1,1,1,1,1,1,1,fp,binding=('q','p'))
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):context_window_diff_line(a,1,b,1,1,1,1,1,1,1,fp,binding=('p','q'),check=stop)


def get_link(w,paths):
    report=send_gui(w,'PDF sayfa pencere farkı: 1 | 200-200 | 200-200')
    return re.search(r'PDF pencere fark bağlamı: 1 \| 200-200 \| 200-200 \| 2 \| [0-9a-f]{64}',report).group()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_context_and_selected_line_link(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths);w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert repr(right[197]) in out and repr(right[201]) in out and 'Satır 200 [seçili fark adayı]' in out
        assert w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel' and not w.history[-1]['sources']
        continuation=re.search(r'PDF pencere fark satırı: 1 \| 200-200 \| 200-200 \| 2 \| 161-204 \| [0-9a-f]{64}',out).group()
        w.history=[];w.pdf_histories[paths[0]]=[];assert repr(right[199][160:]) in send_gui(w,continuation)
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['outside','name','disk'])
def test_gui_old_context_rejected_no_leak(tmp_path,monkeypatch,change):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths)
        if change=='outside':w.pdfs[paths[0]]['text']=a.replace('EQUAL-197','MODIFIED!')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert ('değişti' in out.lower() or 'eşleşmiyor' in out.lower()) and right[199][:40] not in out
    finally:w.destroy()


@GUI
def test_bad_context_syntax_never_goes_online(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF pencere fark bağlamı: 1 | 1-2 | 1-2 | 1 | broken')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_context_in_later_candidate_batch():
    from pdfchat_document_compare import compare_page_windows,context_window_diff_line,format_page_windows
    from test_two_pdf_page_window_line_slice import docs as longdocs
    a,b,target=longdocs();base=compare_page_windows(a,2,b,2,2,1,25,1,25)
    later=compare_page_windows(a,2,b,2,2,1,25,1,25,candidate_first=21,candidate_last=40,fingerprint=base.fingerprint)
    assert f'PDF pencere fark bağlamı: 2 | 1-25 | 1-25 | 31 | {base.fingerprint}' in format_page_windows(later,'a','b')
    ctx=context_window_diff_line(a,2,b,2,2,1,25,1,25,31,base.fingerprint)
    assert ctx.source==2 and ctx.line_number==11 and ctx.rows[2]==(11,target)


def test_context_does_not_cross_page_boundaries():
    from pdfchat_document_compare import compare_page_windows,context_window_diff_line
    a=text('PREVIOUS PAGE','first\nend','NEXT PAGE');b=text('PREVIOUS PAGE','changed\nend','NEXT PAGE')
    fp=compare_page_windows(a,3,b,3,2,1,1,1,1).fingerprint
    ctx=context_window_diff_line(a,3,b,3,2,1,1,1,1,1,fp)
    assert ctx.rows==((1,'first'),(2,'end'))


def test_context_rejects_inconsistent_candidate_from_comparator(monkeypatch):
    import dataclasses
    import pdfchat_document_compare as dc
    a,b,_,_=docs();orig=dc.compare_page_windows
    fp=orig(a,1,b,1,1,200,200,200,200).fingerprint
    def corrupt(*args,**kwargs):
        r=orig(*args,**kwargs)
        return dataclasses.replace(r,rows=((2,200,'INCONSISTENT'),))
    monkeypatch.setattr(dc,'compare_page_windows',corrupt)
    with pytest.raises(dc.PageDiffError,match='doğrulanamadı'):
        dc.context_window_diff_line(a,1,b,1,1,200,200,200,200,2,fp)


@GUI
@pytest.mark.parametrize('change',['record','disk'])
def test_gui_context_mutated_during_worker_hides_report(tmp_path,monkeypatch,change):
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths);orig=dc.context_window_diff_line
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'context_window_diff_line',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and right[199][:40] not in out
    finally:w.destroy()


@GUI
def test_gui_context_cancel_hides_report(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event()
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths);orig=dc.context_window_diff_line
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'context_window_diff_line',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and right[199][:40] not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_context_unknown_identity_warning_and_double_hash(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths);orig=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert repr(right[197]) in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        a,b,left,right=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b
        for p in paths:w.pdfs[p]['pages']=1
        cmd=get_link(w,paths);Path(paths[0]).write_bytes(b'unknown identity changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and repr(right[197]) in out
    finally:w.destroy()
