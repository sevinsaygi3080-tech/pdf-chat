"""Explicit bounded windows compare large page texts without implicit alignment."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_strict_explicit_and_malformed_stays_local():
    assert parse_local_action('PDF sayfa pencere farkı: 20 | 120-170 | 125-175')==LocalAction('two_pdf_page_window_diff','20|120-170|125-175')
    assert parse_local_action('yerel PDF sayfa pencere farkı: 2 | 1-300 | 4-303')==LocalAction('two_pdf_page_window_diff','2|1-300|4-303')
    for q in ('PDF sayfa pencere farkı','PDF sayfa pencere farkı: 2 | 0-1 | 1-2','PDF sayfa pencere farkı: 2 | 2-1 | 1-2','PDF sayfa pencere farkı: 2 | 1-301 | 1-2','PDF sayfa pencere farkı: 2 | 1-2','PDF sayfa pencere farkı: -1 | 1-2 | 1-2','PDF sayfa pencere farkı: 2 | 1-2 | 1-2 extra'):
        assert parse_local_action(q)==LocalAction('two_pdf_page_window_diff_help')
    assert parse_local_action('20. sayfanın bir bölümünü karşılaştırabilir misin?') is None


def test_large_page_windows_can_compare_and_keep_absolute_line_numbers():
    from pdfchat_document_compare import compare_page_details,compare_page_windows,format_page_windows,PageDiffError
    left=['ORTAK%03d'%i for i in range(1,351)];right=left.copy();left[154]='LEFTSECRET';right[154]='RIGHTSECRET'
    a,b=text('first','\n'.join(left)),text('second','\n'.join(right))
    with pytest.raises(PageDiffError):compare_page_details(a,2,b,2,2)
    r=compare_page_windows(a,2,b,2,2,120,170,120,170)
    assert r.rows==((1,155,'LEFTSECRET'),(2,155,'RIGHTSECRET')) and r.total_rows==2
    out=format_page_windows(r,'bad\n**name**','iki')
    assert '120–170' in out and 'satır 155' in out and 'LEFTSECRET' in out and 'RIGHTSECRET' in out
    assert 'ORTAK119' not in out and 'ORTAK171' not in out and 'bad\n' not in out
    assert 'pencere' in out.lower() and 'hizala' in out.lower() and 'geçmiş' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()


def test_windows_on_very_long_page_are_bounded_and_original_spaces_retained():
    from pdfchat_document_compare import compare_page_windows,format_page_windows
    left=['first']+['  x%04d  '%i for i in range(500)]+['last'];right=left.copy()
    right[305]='  y\té  '
    a,b=text('\n'.join(left)),text('\n'.join(right))
    r=compare_page_windows(a,1,b,1,1,301,310,301,310)
    assert (1,306,'  x0304  ') in r.rows and (2,306,'  y\té  ') in r.rows
    assert "\\t" in format_page_windows(r,'a','b')


def test_windows_different_origins_empty_lines_and_equal_scope():
    from pdfchat_document_compare import compare_page_windows,format_page_windows
    a=text('outside a\nA\n\nB\noutside a2')
    b=text('outside b\nextra\nA\n\nB\noutside b2')
    r=compare_page_windows(a,1,b,1,1,2,4,3,5)
    assert not r.rows and r.total_rows==0
    out=format_page_windows(r,'a','b').lower()
    assert 'seçili pencere' in out and 'tüm sayfa' in out and 'dışındaki' in out
    r2=compare_page_windows(a,1,text('outside b\nextra\nA\nZ\nB\noutside'),1,1,2,4,3,5)
    assert r2.rows==((1,3,''),(2,4,'Z'))


def test_lots_of_changes_fair_bounded_and_explicit_truncation():
    from pdfchat_document_compare import compare_page_windows,format_page_windows
    a=text('\n'.join('L%03d'%i for i in range(40)));b=text('\n'.join('R%03d'%i for i in range(40)))
    r=compare_page_windows(a,1,b,1,1,1,40,1,40)
    assert len(r.rows)==20 and r.total_rows==80
    assert sum(s==1 for s,_,_ in r.rows)==sum(s==2 for s,_,_ in r.rows)==10
    out=format_page_windows(r,'a','b').lower()
    assert 'gösterilmedi' in out and 'daha küçük' in out and 'değişebilir' in out
    assert 'pdf sayfa pencere devamı:' in out and 'devam komutu' in out


def test_validation_page_window_size_and_unsafe_pages():
    from pdfchat_document_compare import compare_page_windows,PageDiffError
    a,b=text('a\nb\nc'),text('a\nx\nc')
    for p,af,al,bf,bl in ((0,1,2,1,2),(True,1,2,1,2),(2,1,2,1,2),(1,0,2,1,2),(1,2,1,1,2),(1,1,301,1,2),(1,1,2,1,301),(1,1,4,1,2),(1,1,2,1,4),(1,True,2,1,2)):
        with pytest.raises(PageDiffError):compare_page_windows(a,1,b,1,p,af,al,bf,bl)
    for bad in ('','[OCR hatası]','[boş sayfa]'):
        with pytest.raises(PageDiffError):compare_page_windows(text(bad),1,b,1,1,1,1,1,1)
    with pytest.raises(PageDiffError):compare_page_windows(text('x'*500001),1,b,1,1,1,1,1,1)
    with pytest.raises(PageDiffError):compare_page_windows(text('\n'.join(['x']*30001)),1,b,1,1,1,1,1,1)
    with pytest.raises(PageDiffError):compare_page_windows(text('x'*30001),1,b,1,1,1,1,1,1)


def test_cancellation_checks_before_and_after_match(monkeypatch):
    import pdfchat_document_compare as dc
    original=dc.SequenceMatcher;stopped=[False]
    class Match:
        def __init__(self,*args,**kwargs):self.inner=original(*args,**kwargs)
        def get_opcodes(self):stopped[0]=True;return self.inner.get_opcodes()
    monkeypatch.setattr(dc,'SequenceMatcher',Match)
    def check():
        if stopped[0]:raise InterruptedError()
    with pytest.raises(InterruptedError):dc.compare_page_windows(text('a'),1,text('b'),1,1,1,1,1,1,check=check)


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_page_window_is_local_and_exactly_scoped(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        left=['P%03d'%i for i in range(350)];right=left.copy();left[154]='LEFTSECRET';right[154]='RIGHTSECRET'
        w.pdfs[paths[0]]['text']=text('a','\n'.join(left));w.pdfs[paths[1]]['text']=text('b','\n'.join(right))
        out=send_gui(w,'PDF sayfa pencere farkı: 2 | 120-170 | 120-170')
        assert 'LEFTSECRET' in out and 'RIGHTSECRET' in out and 'satır 155' in out
        assert w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel' and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['record','metadata','file'])
def test_gui_changed_record_during_window_worker_hides_report(tmp_path,monkeypatch,change):
    from pathlib import Path
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRETLEFT');w.pdfs[paths[1]]['text']=text('same','SECRETRIGHT')
        orig=dc.compare_page_windows
        def mutate(*a,**k):
            r=orig(*a,**k)
            with app.lock_mgr.acquire('pdf'):
                if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
                elif change=='metadata':w.pdfs[paths[1]]['name']='changed.pdf'
                else:Path(paths[1]).write_bytes(b'changed')
            return r
        monkeypatch.setattr(dc,'compare_page_windows',mutate)
        out=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-1 | 1-1')
        assert 'değişti' in out.lower() and 'SECRET' not in out
    finally:w.destroy()


@GUI
def test_gui_bad_window_syntax_stays_local(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-301 | 1-2')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_page_over_30000_characters_with_small_window_is_supported():
    from pdfchat_document_compare import compare_page_details,compare_page_windows,PageDiffError
    left=['same%03d'%i+'x'*72 for i in range(500)]
    right=left.copy();right[398]='REPLACED'
    a,b=text('\n'.join(left)),text('\n'.join(right))
    assert len(a)>30000
    with pytest.raises(PageDiffError):compare_page_details(a,1,b,1,1)
    r=compare_page_windows(a,1,b,1,1,391,400,391,400)
    assert (2,399,'REPLACED') in r.rows


def test_exact_bounds_and_page_edge_newline_behavior():
    from pdfchat_document_compare import compare_page_windows,PageDiffError
    # 300 selected lines accepted; 30,000 selected code points accepted exactly.
    left=['x'*99]*300;right=left.copy();right[-1]='y'*99
    assert sum(map(len,left))+len(left)-1==29999
    left[0]+='z';right[0]+='z'
    a,b=text('\n'.join(left)),text('\n'.join(right))
    assert compare_page_windows(a,1,b,1,1,1,300,1,300).total_rows==2
    left[0]+='q';right[0]+='q'
    with pytest.raises(PageDiffError):compare_page_windows(text('\n'.join(left)),1,text('\n'.join(right)),1,1,1,300,1,300)


@GUI
def test_gui_window_can_be_stopped_without_partial_report(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event()
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRETLEFT');w.pdfs[paths[1]]['text']=text('same','SECRETRIGHT')
        orig=dc.compare_page_windows
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'compare_page_windows',blocked)
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop);out=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-1 | 1-1')
        assert 'durduruldu' in out.lower() and 'SECRET' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_window_warns_when_loaded_disk_identity_unknown(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        Path(paths[0]).write_bytes(b'unknown identity changed')
        out=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-1 | 1-1')
        assert 'kimliği bilinmiyor' in out and 'eski' in out and 'yeni' in out
    finally:w.destroy()


@GUI
def test_gui_window_hashes_each_known_pdf_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        orig=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return orig(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        out=send_gui(w,'PDF sayfa pencere farkı: 2 | 1-1 | 1-1')
        assert 'eski' in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()


def test_out_of_range_reports_actual_counts_not_document_contents():
    from pdfchat_document_compare import compare_page_windows,PageDiffError
    with pytest.raises(PageDiffError) as exc:
        compare_page_windows(text('SECRET\na\nb'),1,text('PRIVATE\na'),1,1,1,4,1,2)
    assert 'belge 1: 3' in str(exc.value) and 'belge 2: 2' in str(exc.value)
    assert 'SECRET' not in str(exc.value) and 'PRIVATE' not in str(exc.value)
