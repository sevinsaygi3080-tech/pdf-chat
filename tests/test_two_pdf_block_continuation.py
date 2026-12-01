"""Fingerprint-bound bounded continuation of one side of a diff block."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_strict_and_invalid_forms_never_fall_back():
    token='AB'*32
    assert parse_local_action(f'PDF fark bloğu devamı: 2 | 5 | 1 | 11-20 | {token}')==LocalAction('two_pdf_block_continuation',f'2|5|1|11-20|{token.lower()}')
    for q in ('PDF fark bloğu devamı',f'PDF fark bloğu devamı: 2 | 5 | 3 | 1-10 | {token}',f'PDF fark bloğu devamı: 2 | 0 | 1 | 1-10 | {token}',f'PDF fark bloğu devamı: 2 | 1 | 1 | 1-11 | {token}',f'PDF fark bloğu devamı: 2 | 1 | 1 | 10-1 | {token}',f'PDF fark bloğu devamı: 2 | 1 | 1 | 1-10 | x'):
        assert parse_local_action(q)==LocalAction('two_pdf_block_continuation_help')
    assert parse_local_action('bu fark bloğunda devam edelim') is None


def docs(n=35):return text('\n'.join(f'L{i:02d}' for i in range(n))),text('\n'.join(f'R{i:02d}' for i in range(n)))


def test_block_report_produces_adjacent_previous_and_next_commands():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, format_diff_candidate_block
    a,b=docs();fp=compare_page_details(a,1,b,1,1).fingerprint
    selected=25
    block=diff_candidate_block(a,1,b,1,1,selected,fp)
    out=format_diff_candidate_block(block,'a','b')
    for source,rows,total,start in ((1,block.left_rows,block.left_total,block.left_start),(2,block.right_rows,block.right_total,block.right_start)):
        end=start+len(rows)-1
        if start>1:
            assert f'PDF fark bloğu devamı: 1 | {selected} | {source} | {max(1,start-10)}-{start-1} | {fp}' in out
        if end<total:
            assert f'PDF fark bloğu devamı: 1 | {selected} | {source} | {end+1}-{min(total,end+10)} | {fp}' in out


def test_block_windows_reconstruct_both_sides_no_gaps_or_overlap():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, diff_block_window, format_diff_block_window
    a,b=docs();fp=compare_page_details(a,1,b,1,1).fingerprint
    block=diff_candidate_block(a,1,b,1,1,25,fp)
    for source,initial,total,start in ((1,block.left_rows,block.left_total,block.left_start),(2,block.right_rows,block.right_total,block.right_start)):
        pieces={start+i:row for i,row in enumerate(initial)}
        # Walk backwards and forwards from the initial view.
        p=start
        while p>1:
            r=diff_block_window(a,1,b,1,1,25,source,max(1,p-10),p-1,fp)
            assert r.last==p-1
            for idx,row in enumerate(r.rows,r.first):assert idx not in pieces;pieces[idx]=row
            p=r.first
        p=start+len(initial)
        while p<=total:
            r=diff_block_window(a,1,b,1,1,25,source,p,p+9,fp)
            for idx,row in enumerate(r.rows,r.first):assert idx not in pieces;pieces[idx]=row
            out=format_diff_block_window(r,'a','b')
            assert 'çevrimiçi istek yapılmadı' in out.lower() and 'geçmiş' in out.lower()
            p=r.last+1
        assert [row[1] for _,row in sorted(pieces.items())]==[f'{"L" if source==1 else "R"}{i:02d}' for i in range(35)]


def test_block_window_validation_clamp_empty_and_wrong_identity():
    from pdfchat_document_compare import compare_page_details, diff_block_window, PageDiffError
    a,b=docs(12);fp=compare_page_details(a,1,b,1,1).fingerprint
    assert diff_block_window(a,1,b,1,1,1,1,11,20,fp).last==12
    for source,first,last,digest in ((0,1,2,fp),(3,1,2,fp),(True,1,2,fp),(1,0,2,fp),(1,5,4,fp),(1,1,11,fp),(1,13,13,fp),(1,1,2,'0'*64),(1,1,2,None)):
        with pytest.raises(PageDiffError):diff_block_window(a,1,b,1,1,1,source,first,last,digest)
    with pytest.raises(PageDiffError,match='parmak izi'):
        diff_block_window(a,1,b,1,1,1,1,1,2,fp,binding=('different',))
    x,y=text('same\nend'),text('same\nadded\nend')
    fp2=compare_page_details(x,1,y,1,1).fingerprint
    with pytest.raises(PageDiffError):diff_block_window(x,1,y,1,1,1,1,1,1,fp2)
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):diff_block_window(a,1,b,1,1,1,1,1,2,fp,check=stop)


def test_block_window_preview_no_leaks_and_safe_names():
    from pdfchat_document_compare import compare_page_details, diff_block_window, format_diff_block_window
    a=text('\n'.join('A'*180+str(i) for i in range(11)))
    b=text('\n'.join('B'*180+str(i) for i in range(11)))
    fp=compare_page_details(a,1,b,1,1).fingerprint
    out=format_diff_block_window(diff_block_window(a,1,b,1,1,1,1,11,11,fp),'bad\n**name**','b')
    assert 'A'*161 not in out and 'B'*5 not in out and 'bad\n' not in out
    assert '160' in out and 'hizala' in out.lower()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_block_continuation_uses_generated_command(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        first=send_gui(w,'PDF sayfa farkı: 2')
        block=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',first).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[]
        report=send_gui(w,block)
        cmd=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert all(f'R{i:02d}' in out for i in range(10,20)) and 'R09' not in out and 'R20' not in out and 'L10' not in out
        assert '21-25' in out and w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel' and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected_text','name','disk'])
def test_gui_block_continuation_rejects_stale_without_disclosure(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        first=send_gui(w,'PDF sayfa farkı: 2')
        block=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',first).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[]
        report=send_gui(w,block)
        cmd=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        if change=='selected_text':w.pdfs[paths[0]]['text']=text('same','changed')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert ('eşleşmiyor' in out.lower() or 'değişti' in out.lower()) and 'R10' not in out
    finally:w.destroy()


@GUI
def test_gui_bad_continuation_stays_local(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF fark bloğu devamı: 2 | 1 | 1 | 1-10 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_block_window_locates_correct_opcode_and_absolute_page_lines():
    from pdfchat_document_compare import compare_page_details, diff_candidate_block, diff_block_window
    a=text('eşit başlangıç\n'+'\n'.join('A%02d'%i for i in range(22))+'\nsabit ortak\nİLK FARK\nson')
    b=text('eşit başlangıç\n'+'\n'.join('B%02d'%i for i in range(22))+'\nsabit ortak\nİKİNCİ FARK\nson')
    token=compare_page_details(a,1,b,1,1).fingerprint
    block=diff_candidate_block(a,1,b,1,1,1,token)
    assert block.left_total==block.right_total==22
    r=diff_block_window(a,1,b,1,1,1,2,11,20,token)
    assert r.rows==tuple((i+2,f'B{i:02d}') for i in range(10,20))
    assert all('ortak' not in row and 'FARK' not in row for _,row in r.rows)


@GUI
@pytest.mark.parametrize('change',['record','disk'])
def test_gui_block_change_during_window_worker_hides_output(tmp_path,monkeypatch,change):
    from pathlib import Path
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        command=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        original=dc.diff_block_window
        def mutate(*args,**kwargs):
            result=original(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'diff_block_window',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,command)
        assert 'değişti' in out.lower() and 'R10' not in out
    finally:w.destroy()


@GUI
def test_gui_cancel_block_continuation_shows_no_partial(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    release=threading.Event();started=threading.Event()
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        command=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        original=dc.diff_block_window
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return original(*args,**kwargs)
        monkeypatch.setattr(dc,'diff_block_window',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,command)
        assert 'durduruldu' in out.lower() and 'R10' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_window_unknown_identity_warns(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        command=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        Path(paths[0]).write_bytes(b'changed unknown identity')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,command)
        assert 'kimliği bilinmiyor' in out and 'R10' in out
    finally:w.destroy()


@GUI
def test_gui_window_hashes_each_known_pdf_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b=docs(25);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        command=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        orig=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,command)
        assert 'R10' in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
