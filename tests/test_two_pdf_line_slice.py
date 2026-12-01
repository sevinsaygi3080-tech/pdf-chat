"""Long two-PDF diff lines can be read in fingerprint-bound, local slices."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from pdfchat_document_compare import (compare_page_details, format_page_details,
    slice_diff_line, format_diff_line_slice, PageDiffError)
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_line_slice_parser_requires_fingerprint_and_valid_bounds():
    token='ab'*32
    assert parse_local_action(f'PDF fark satırı: 20 | 4 | 161-2160 | {token}') == LocalAction('two_pdf_line_slice',f'20|4|161-2160|{token}')
    for q in ('PDF fark satırı', 'PDF fark satırı: 20 | 4 | 161-2160',
              'PDF fark satırı: 20 | 4 | 1-2001 | '+token,
              'PDF fark satırı: 20 | 4 | 20-10 | '+token,
              'PDF fark satırı: 20 | 0 | 1-3 | '+token,
              'PDF fark satırı: 20 | 1 | 1-3 | no'):
        assert parse_local_action(q)==LocalAction('two_pdf_line_slice_help')
    assert parse_local_action('20. sayfanın farkını açıkla') is None


def test_diff_report_links_long_rows_to_matching_candidate_and_remainder():
    left='A'*3000;right='B'*200
    report=format_page_details(compare_page_details(text(left),1,text(right),1,1),'a','b')
    cmds=re.findall(r'PDF fark satırı: 1 \| (\d+) \| (\d+)-(\d+) \| ([0-9a-f]{64})',report)
    assert [(n,a,b) for n,a,b,_ in cmds]==[('1','161','2160'),('2','161','200')]
    assert cmds[0][3]==cmds[1][3]


def test_slice_reconstructs_exact_unicode_line_without_skipping():
    # Python string indices are Unicode code points, not grapheme clusters.
    line='x'*150+'şİe\u0301🙂\u200b'+('z'*2100)+'SON'
    a,b=text(line),text('başka')
    result=compare_page_details(a,1,b,1,1);token=result.fingerprint
    parts=[];offset=1
    while offset<=len(line):
        r=slice_diff_line(a,1,b,1,1,1,offset,offset+1999,token)
        parts.append(r.fragment);offset=r.last+1
    assert ''.join(parts)==line
    assert r.last==len(line) and 'Devam komutu:' not in format_diff_line_slice(r,'a','b')
    assert '\\u200b' in format_diff_line_slice(slice_diff_line(a,1,b,1,1,1,151,200,token),'a','b')


def test_slice_needs_correct_fingerprint_and_valid_range():
    a,b=text('a'*300),text('b'*300);digest=compare_page_details(a,1,b,1,1).fingerprint
    for n,start,end,fp in [(0,1,5,digest),(3,1,5,digest),(1,0,5,digest),(1,5,4,digest),
                           (1,1,2001,digest),(1,301,310,digest),(1,1,5,'0'*64),
                           (1,1,5,None),(True,1,5,digest)]:
        with pytest.raises(PageDiffError):slice_diff_line(a,1,b,1,1,n,start,end,fp)
    with pytest.raises(PageDiffError,match='parmak izi'):
        slice_diff_line(a,1,text('x'*300),1,1,1,1,5,digest)


def test_slice_continuation_command_and_names_are_safe():
    a,b=text('a'*2500),text('b'*2500);token=compare_page_details(a,1,b,1,1).fingerprint
    r=slice_diff_line(a,1,b,1,1,1,161,2160,token)
    out=format_diff_line_slice(r,'bad\n**name**','second')
    assert f'PDF fark satırı: 1 | 1 | 2161-2500 | {token}' in out
    assert 'bad\n' not in out and '**name**' not in out
    assert 'geçmiş' in out and 'çevrimiçi istek yapılmadı' in out.lower()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_line_slice_and_continuation_local_only(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        w.pdfs[paths[0]]['text']=text('a','A'*2500)
        w.pdfs[paths[1]]['text']=text('b','B'*2500)
        first=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark satırı: 2 \| 1 \| 161-2160 \| [0-9a-f]{64}',first).group()
        w.history=[];w.pdf_histories[paths[0]]=[]
        report=send_gui(w,cmd)
        assert '161–2160' in report and "'"+('A'*2000)+"'" in report
        assert w.history[-1]['sources']==[] and w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel'
        cmd2=re.search(r'PDF fark satırı: 2 \| 1 \| 2161-2500 \| [0-9a-f]{64}',report).group()
        w.history=[];w.pdf_histories[paths[0]]=[]
        last=send_gui(w,cmd2)
        assert '2161–2500' in last and 'Devam komutu:' not in last
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected_text','name','disk'])
def test_gui_line_slice_rejects_changed_context_without_disclosing_fragment(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','S'*300)
        w.pdfs[paths[1]]['text']=text('b','T'*300)
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark satırı: 2 \| 1 \| 161-300 \| [0-9a-f]{64}',report).group()
        if change=='selected_text':w.pdfs[paths[0]]['text']=text('a','X'*300)
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'different')
        w.history=[];w.pdf_histories[paths[0]]=[]
        result=send_gui(w,cmd)
        assert ('eşleşmiyor' in result.lower() or 'değişti' in result.lower()) and 'S'*100 not in result
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['record','file'])
def test_gui_line_slice_change_during_worker_hides_fragment(tmp_path,monkeypatch,change):
    import pdf_chat_app_v44 as app
    import pdfchat_document_compare as dc
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','S'*300)
        w.pdfs[paths[1]]['text']=text('b','T'*300)
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark satırı: 2 \| 1 \| 161-300 \| [0-9a-f]{64}',report).group()
        old=dc.slice_diff_line
        def mutate(*a,**k):
            result=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'slice_diff_line',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and 'S'*100 not in out and w.history[-1]['sources']==[]
    finally:w.destroy()


@GUI
def test_gui_line_slice_can_be_cancelled_without_partial_fragment(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    release=threading.Event();started=threading.Event()
    try:
        w.pdfs[paths[0]]['text']=text('a','S'*300)
        w.pdfs[paths[1]]['text']=text('b','T'*300)
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark satırı: 2 \| 1 \| 161-300 \| [0-9a-f]{64}',report).group()
        original=dc.slice_diff_line
        def blocked(*a,**k):started.set();assert release.wait(10);return original(*a,**k)
        monkeypatch.setattr(dc,'slice_diff_line',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop)
        out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and 'S'*100 not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_malformed_line_slice_never_routes_online(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,cross=True)
    try:
        out=send_gui(w,'PDF fark satırı: 2 | 1 | 1-3 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_line_preview_from_later_diff_batch_uses_global_candidate_index():
    left='\n'.join('L'+str(i) for i in range(11))+'\n'+('SECRET_A'*30)
    right='\n'.join('R'+str(i) for i in range(11))+'\n'+('SECRET_B'*30)
    a,b=text(left),text(right)
    first=compare_page_details(a,1,b,1,1)
    later=compare_page_details(a,1,b,1,1,first=21,last=40,fingerprint=first.fingerprint)
    report=format_page_details(later,'a','b')
    for candidate in (22,24):
        assert f'PDF fark satırı: 1 | {candidate} | 161-240 | {first.fingerprint}' in report


@GUI
def test_gui_unknown_loaded_identity_reports_warning_for_line_slice(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        w.pdfs[paths[0]]['text']=text('a','S'*300);w.pdfs[paths[1]]['text']=text('b','T'*300)
        report=send_gui(w,'PDF sayfa farkı: 2')
        command=re.search(r'PDF fark satırı: 2 \| 1 \| 161-300 \| [0-9a-f]{64}',report).group()
        Path(paths[0]).write_bytes(b'unknown-identity-disk-changed')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,command)
        assert 'kimliği bilinmiyor' in out and 'S'*140 in out
    finally:w.destroy()


@GUI
def test_gui_known_identities_hash_each_document_twice_for_line_slice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','S'*300);w.pdfs[paths[1]]['text']=text('b','T'*300)
        report=send_gui(w,'PDF sayfa farkı: 2')
        command=re.search(r'PDF fark satırı: 2 \| 1 \| 161-300 \| [0-9a-f]{64}',report).group()
        seen=[];original=audit._hash_pdf
        def count(path,*a,**k):seen.append(str(path));return original(path,*a,**k)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,command)
        assert 'S'*140 in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
