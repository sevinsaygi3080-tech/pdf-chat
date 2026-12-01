"""Cryptographically bound continuation for explicit two-PDF page windows."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_strict_and_invalid_never_routes_online():
    fp='AB'*32
    assert parse_local_action(f'PDF sayfa pencere devamı: 2 | 3-50 | 5-52 | 21-40 | {fp}')==LocalAction('two_pdf_window_continuation',f'2|3-50|5-52|21-40|{fp.lower()}')
    for q in ('PDF sayfa pencere devamı',f'PDF sayfa pencere devamı: 2 | 0-1 | 1-2 | 21-40 | {fp}',f'PDF sayfa pencere devamı: 2 | 1-301 | 1-2 | 21-40 | {fp}',f'PDF sayfa pencere devamı: 2 | 1-2 | 1-2 | 21-41 | {fp}',f'PDF sayfa pencere devamı: 2 | 1-2 | 1-2 | 1-2 | missing'):
        assert parse_local_action(q)==LocalAction('two_pdf_window_continuation_help')
    assert parse_local_action('büyük sayfanın farklarını anlat') is None


def docs():
    a=text('first','\n'.join(['OUTSIDE']+['LEFT%03d'%i for i in range(40)]+['TAIL']))
    b=text('second','\n'.join(['OUTSIDE']+['RIGHT%03d'%i for i in range(40)]+['TAIL']))
    return a,b


def test_bound_candidate_batches_cover_all_without_duplicate():
    from pdfchat_document_compare import compare_page_windows,format_page_windows
    a,b=docs();first=compare_page_windows(a,2,b,2,2,2,41,2,41)
    assert first.total_rows==80 and (first.first,first.last)==(1,20) and len(first.fingerprint)==64
    allrows=[];ranges=[];report=format_page_windows(first,'a','b')
    assert f'PDF sayfa pencere devamı: 2 | 2-41 | 2-41 | 21-40 | {first.fingerprint}' in report
    for start in (1,21,41,61):
        r=compare_page_windows(a,2,b,2,2,2,41,2,41,candidate_first=start,candidate_last=start+19,fingerprint=first.fingerprint)
        ranges.append((r.first,r.last));allrows.extend(r.rows)
        assert sum(s==1 for s,_,_ in r.rows)==sum(s==2 for s,_,_ in r.rows)==10
    assert ranges==[(1,20),(21,40),(41,60),(61,80)] and len(allrows)==len(set(allrows))==80
    assert set((s,n) for s,n,_ in allrows)=={(s,n) for s in (1,2) for n in range(2,42)}
    assert 'devam komutu' not in format_page_windows(r,'a','b').lower()


def test_token_bound_to_both_entire_selected_page_texts_window_bounds_and_binding():
    from pdfchat_document_compare import compare_page_windows,PageDiffError
    a,b=docs();kw=dict(binding=('p1','name1','known1','p2','name2','known2'))
    first=compare_page_windows(a,2,b,2,2,2,41,2,41,**kw);fp=first.fingerprint
    variants=[(a.replace('OUTSIDE','CHANGED'),b,2,41,2,41,kw),
              (a,b.replace('TAIL','CHANGE'),2,41,2,41,kw),
              (a,b,3,41,2,41,kw),(a,b,2,41,3,41,kw),
              (a,b,2,41,2,41,dict(binding=('other',))),
              (b,a,2,41,2,41,kw)]
    for x,y,af,al,bf,bl,opts in variants:
        with pytest.raises(PageDiffError,match='parmak izi'):
            compare_page_windows(x,2,y,2,2,af,al,bf,bl,candidate_first=21,candidate_last=40,fingerprint=fp,**opts)


def test_window_continuation_validates_tokens_ranges_and_zero_candidates():
    from pdfchat_document_compare import compare_page_windows,PageDiffError,format_page_windows
    a,b=docs();fp=compare_page_windows(a,2,b,2,2,2,41,2,41).fingerprint
    for f,l,t in ((0,2,fp),(2,1,fp),(1,21,fp),(True,2,fp),(21,40,None),(21,40,'bad'),(21,40,'0'*64),(81,100,fp)):
        with pytest.raises(PageDiffError):compare_page_windows(a,2,b,2,2,2,41,2,41,candidate_first=f,candidate_last=l,fingerprint=t)
    equal=compare_page_windows(text('same'),1,text('same'),1,1,1,1,1,1)
    assert equal.total_rows==0 and 'PDF sayfa pencere devamı:' not in format_page_windows(equal,'a','b')
    with pytest.raises(PageDiffError):compare_page_windows(text('same'),1,text('same'),1,1,1,1,1,1,candidate_first=21,candidate_last=40,fingerprint=equal.fingerprint)


def test_fingerprint_covers_opcode_grouping_when_candidate_order_equal(monkeypatch):
    import pdfchat_document_compare as dc
    a,b=text('a\nb'),text('c\nd')
    original=dc.compare_page_windows(a,1,b,1,1,1,2,1,2)
    class Alternative:
        def __init__(self,*a,**k):pass
        def get_opcodes(self):return [('delete',0,2,0,0),('insert',2,2,0,2)]
    monkeypatch.setattr(dc,'SequenceMatcher',Alternative)
    changed=dc.compare_page_windows(a,1,b,1,1,1,2,1,2)
    assert changed.rows==original.rows and changed.fingerprint!=original.fingerprint
    with pytest.raises(dc.PageDiffError,match='parmak izi'):
        dc.compare_page_windows(a,1,b,1,1,1,2,1,2,fingerprint=original.fingerprint)


def setup_gui_records(w,paths):
    a,b=docs();w.pdfs[paths[0]]['text']=a;w.pdfs[paths[1]]['text']=b


def initial(w,paths):
    report=send_gui(w,'PDF sayfa pencere farkı: 2 | 2-41 | 2-41')
    return report,re.search(r'PDF sayfa pencere devamı: 2 \| 2-41 \| 2-41 \| 21-40 \| [0-9a-f]{64}',report).group()


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_continues_locally_no_repeated_candidates(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        setup_gui_records(w,paths);first,cmd=initial(w,paths)
        seen1=set(re.findall(r'Belge ([12]), satır (\d+):',first))
        w.history=[];w.pdf_histories[paths[0]]=[];second=send_gui(w,cmd)
        seen2=set(re.findall(r'Belge ([12]), satır (\d+):',second))
        assert len(seen1)==len(seen2)==20 and not seen1&seen2 and '41-60' in second
        assert w.history[-1]['model']=='yerel' and w.history[-1]['verbatim'] and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected_text','outside_text','name','disk'])
def test_gui_old_continuation_rejected_without_candidate_leak(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        setup_gui_records(w,paths);_,cmd=initial(w,paths)
        if change=='selected_text':w.pdfs[paths[0]]['text']=w.pdfs[paths[0]]['text'].replace('LEFT005','CHANGED')
        elif change=='outside_text':w.pdfs[paths[0]]['text']=w.pdfs[paths[0]]['text'].replace('OUTSIDE','CHANGED')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert ('değişti' in out.lower() or 'eşleşmiyor' in out.lower()) and 'LEFT010' not in out and 'RIGHT010' not in out
    finally:w.destroy()


@GUI
def test_gui_bad_syntax_stays_local(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF sayfa pencere devamı: 2 | 1-2 | 1-2 | 21-40 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_window_token_is_not_interchangeable_with_other_diff_tokens():
    from pdfchat_document_compare import compare_page_windows,compare_page_details,PageDiffError
    a,b=text('a\nb'),text('c\nd')
    w=compare_page_windows(a,1,b,1,1,1,2,1,2)
    full=compare_page_details(a,1,b,1,1)
    assert w.fingerprint!=full.fingerprint
    with pytest.raises(PageDiffError):compare_page_windows(a,1,b,1,1,1,2,1,2,fingerprint=full.fingerprint)
    with pytest.raises(PageDiffError):compare_page_details(a,1,b,1,1,fingerprint=w.fingerprint)


def test_short_last_group_clamps_and_terminates():
    from pdfchat_document_compare import compare_page_windows,format_page_windows
    a=text('\n'.join('L%02d'%i for i in range(11)));b=text('\n'.join('R%02d'%i for i in range(11)))
    r=compare_page_windows(a,1,b,1,1,1,11,1,11)
    end=compare_page_windows(a,1,b,1,1,1,11,1,11,candidate_first=21,candidate_last=40,fingerprint=r.fingerprint)
    assert (end.first,end.last,len(end.rows))==(21,22,2)
    assert 'Devam komutu:' not in format_page_windows(end,'a','b')


@GUI
@pytest.mark.parametrize('change',['record','disk'])
def test_gui_change_during_continuation_worker_hides_partial(tmp_path,monkeypatch,change):
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        setup_gui_records(w,paths);_,cmd=initial(w,paths)
        orig=dc.compare_page_windows
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                else:Path(paths[1]).write_bytes(b'changed')
            return result
        monkeypatch.setattr(dc,'compare_page_windows',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and 'LEFT010' not in out and 'RIGHT010' not in out
    finally:w.destroy()


@GUI
def test_gui_continuation_cancelled_without_partial(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event()
    try:
        setup_gui_records(w,paths);_,cmd=initial(w,paths);orig=dc.compare_page_windows
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'compare_page_windows',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and 'LEFT010' not in out and 'RIGHT010' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_continuation_unknown_identity_warns(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        setup_gui_records(w,paths);_,cmd=initial(w,paths)
        Path(paths[0]).write_bytes(b'unknown identity changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and 'LEFT010' in out and 'RIGHT010' in out
    finally:w.destroy()


@GUI
def test_gui_known_identities_hash_each_twice_for_continuation(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        setup_gui_records(w,paths);_,cmd=initial(w,paths);seen=[];orig=audit._hash_pdf
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,cmd)
        assert 'LEFT010' in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
