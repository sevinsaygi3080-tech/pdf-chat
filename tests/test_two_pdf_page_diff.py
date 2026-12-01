"""Explicit bounded two-document line-diff candidates; never semantic proof."""
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from pdfchat_document_compare import compare_page_details, format_page_details, PageDiffError
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_explicit_page_diff_command_and_bad_syntax_stay_local():
    assert parse_local_action('PDF sayfa farkı: 20') == LocalAction('two_pdf_page_diff','20')
    assert parse_local_action('yerel PDF sayfa farkı: 3') == LocalAction('two_pdf_page_diff','3')
    for q in ['PDF sayfa farkı','PDF sayfa farkı:','PDF sayfa farkı: -2', 'PDF sayfa farkı: 2-3','PDF sayfa farkı: 1000000']:
        assert parse_local_action(q)==LocalAction('two_pdf_page_diff_help')
    assert parse_local_action('iki belgedeki sayfa 2 ne anlatıyor?') is None


def test_bounded_page_line_comparison_displays_both_sources_without_claiming_versions():
    a=text('hiç dokunma','Ortak\nBirinci eski\nSon')
    b=text('özel diğer sayfa','Ortak\nİkinci yeni\nSon')
    out=compare_page_details(a,2,b,2,2)
    report=format_page_details(out,'bir.pdf','iki.pdf')
    assert 'Birinci eski' in report and 'İkinci yeni' in report
    assert 'Belge 1' in report and 'Belge 2' in report and 'satır 2' in report
    assert 'hiç dokunma' not in report and 'özel diğer sayfa' not in report
    assert 'aday' in report.lower() and 'geçmiş' in report.lower() and 'çevrimiçi istek yapılmadı' in report.lower()


def test_equal_page_and_empty_ocr_are_distinct():
    out=compare_page_details(text('eşit'),1,text('eşit'),1,1)
    assert not out.rows and 'aynı' in format_page_details(out,'a','b').lower()
    for bad in ('','[OCR hatası]','[boş sayfa]'):
        with pytest.raises(PageDiffError):compare_page_details(text(bad),1,text(bad),1,1)


def test_page_bounds_missing_and_untrusted_count():
    for p in (0,3,-1,True):
        with pytest.raises(PageDiffError):compare_page_details(text('a','b'),2,text('c','d'),2,p)
    with pytest.raises(PageDiffError):compare_page_details(text('a'),1,text('c','d'),2,2)
    with pytest.raises(ValueError):compare_page_details('--- Sayfa 2 ---\nx',1,text('y'),1,1)


def test_no_comparison_of_very_large_page_or_many_lines():
    with pytest.raises(PageDiffError):compare_page_details(text('a'*30001),1,text('b'),1,1)
    with pytest.raises(PageDiffError):compare_page_details(text('\n'.join(['a']*301)),1,text('b'),1,1)


def test_preview_limit_and_control_characters_safely_shown():
    a='\n'.join('A%03d'%i for i in range(25))+'\n'+ 'x'*200+'\u200b'
    b='\n'.join('B%03d'%i for i in range(25))
    out=compare_page_details(text(a),1,text(b),1,1)
    report=format_page_details(out,'a\nspoof','b')
    assert len(out.rows)==20 and out.total_rows==51 and 'yalnız 20' in report.lower()
    assert 'a\nspoof' not in report
    short=compare_page_details(text('secret\u200bend'),1,text('visible'),1,1)
    assert '\\u200b' in format_page_details(short,'a','b')


def test_cancel_before_and_after_difflib(monkeypatch):
    import pdfchat_document_compare as dc
    real=dc.SequenceMatcher
    stop=[False]
    class Fake:
        def __init__(self,*a,**k):self.wrapped=real(*a,**k)
        def get_opcodes(self):stop[0]=True;return self.wrapped.get_opcodes()
    monkeypatch.setattr(dc,'SequenceMatcher',Fake)
    def check():
        if stop[0]:raise InterruptedError('stop')
    with pytest.raises(InterruptedError):compare_page_details(text('a'),1,text('b'),1,1,check=check)


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_page_diff_local_verbatim_no_provider(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert 'eski' in out and 'yeni' in out and w.history[-1]['sources']==[]
        assert w.history[-1]['verbatim'] is True and w.history[-1]['model']=='yerel'
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('bad',['PDF sayfa farkı: 3','PDF sayfa farkı: nope','PDF sayfa farkı: 0'])
def test_gui_invalid_page_and_syntax_do_not_call_provider(tmp_path,monkeypatch,bad):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        out=send_gui(w,bad)
        assert 'çevrimiçi' in out.lower() and ('sınır' in out.lower() or 'kullanım' in out.lower() or 'geçersiz' in out.lower())
    finally:w.destroy()


@GUI
def test_gui_changed_snapshot_hides_diff_excerpts(tmp_path,monkeypatch):
    import pdf_chat_app_v44 as app
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    original=dc.compare_page_details
    def mutate(*a,**k):
        result=original(*a,**k)
        with app.lock_mgr.acquire('pdf'):w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
        return result
    monkeypatch.setattr(dc,'compare_page_details',mutate)
    try:
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert 'değişti' in out.lower() and "'eski'" not in out and "'yeni'" not in out
    finally:w.destroy()


def test_both_documents_represented_when_diff_rows_truncated():
    left='\n'.join('left-'+str(i) for i in range(25))
    right='\n'.join('right-'+str(i) for i in range(25))
    result=compare_page_details(text(left),1,text(right),1,1)
    assert len(result.rows)==20 and {r[0] for r in result.rows}=={1,2}
    assert sum(r[0]==1 for r in result.rows)==10
    assert sum(r[0]==2 for r in result.rows)==10
    assert result.total_rows==50


def test_unused_preview_quota_shifts_to_other_document():
    left='\n'.join('a'+str(i) for i in range(15))
    right='one line'
    result=compare_page_details(text(left),1,text(right),1,1)
    assert len(result.rows)==16 and {r[0] for r in result.rows}=={1,2}


@GUI
@pytest.mark.parametrize('change',['file','name','text'])
def test_gui_page_diff_changed_after_comparison_hides_excerpts(tmp_path,monkeypatch,change):
    from pathlib import Path
    import pdf_chat_app_v44 as app
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    original=dc.compare_page_details
    def mutate(*a,**k):
        value=original(*a,**k)
        with app.lock_mgr.acquire('pdf'):
            if change=='file':Path(paths[1]).write_bytes(b'changed')
            elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
            else:w.pdfs[paths[1]]['text']=text('farklı','başka')
        return value
    monkeypatch.setattr(dc,'compare_page_details',mutate)
    try:
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert 'değişti' in out.lower() and "'eski'" not in out and "'yeni'" not in out
        assert w.history[-1]['sources']==[]
    finally:w.destroy()


@GUI
def test_gui_page_diff_unknown_sha_warns_and_known_sha_checked_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    seen=[];original=audit._hash_pdf
    def count(p,*a,**k):seen.append(str(p));return original(p,*a,**k)
    monkeypatch.setattr(audit,'_hash_pdf',count)
    try:
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert 'kimliği bilinmiyor' in out and "'eski'" in out and "'yeni'" in out
        assert seen.count(paths[0])==0 and seen.count(paths[1])==2
    finally:w.destroy()


@GUI
def test_gui_page_diff_can_be_stopped_without_partial_excerpts(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch)
    started=threading.Event();release=threading.Event();original=dc.compare_page_details
    def blocked(*a,**k):
        started.set();assert release.wait(10);return original(*a,**k)
    monkeypatch.setattr(dc,'compare_page_details',blocked)
    try:
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop)
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert 'durduruldu' in out.lower() and "'eski'" not in out and "'yeni'" not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_page_diff_history_keeps_literal_content(tmp_path,monkeypatch):
    from test_normal_answer_flow import textboxes
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','| Sütun |\n| --- |\n| eski |')
        w.pdfs[paths[1]]['text']=text('a','<script>yeni</script>')
        out=send_gui(w,'PDF sayfa farkı: 2')
        assert '| Sütun |' in out and '<script>yeni</script>' in out
        saved=list(w.history);w._rebuild_chat_ui(saved);w.update()
        box='\n'.join(b._textbox.get('1.0','end-1c') for b in textboxes(w.msg_area._msg_widgets[-1]))
        assert '| Sütun |' in box and '<script>yeni</script>' in box
    finally:w.destroy()


def test_continuation_covers_all_rows_without_duplicates_and_fair_first_batch():
    left='\n'.join('left-%03d'%i for i in range(33))
    right='\n'.join('right-%03d'%i for i in range(27))
    a,b=text(left),text(right)
    first=compare_page_details(a,1,b,1,1)
    assert first.first==1 and first.last==20 and len(first.fingerprint)==64
    assert len(first.rows)==20 and {r[0] for r in first.rows}=={1,2}
    report=format_page_details(first,'a.pdf','b.pdf')
    command=f'PDF sayfa farkı: 1 | 21-40 | {first.fingerprint}'
    assert command in report and parse_local_action(command)==LocalAction('two_pdf_page_diff',f'1|21-40|{first.fingerprint}')
    second=compare_page_details(a,1,b,1,1,first=21,last=40,fingerprint=first.fingerprint)
    third=compare_page_details(a,1,b,1,1,first=41,last=60,fingerprint=first.fingerprint)
    assert second.fingerprint==first.fingerprint==third.fingerprint and third.last==60
    assert len(set(first.rows+second.rows+third.rows))==60
    assert {r[1] for r in first.rows+second.rows+third.rows if r[0]==1}==set(range(1,34))
    assert {r[1] for r in first.rows+second.rows+third.rows if r[0]==2}==set(range(1,28))
    assert 'Devam komutu:' not in format_page_details(third,'a','b')


def test_continuation_fingerprint_rejects_swapped_or_changed_selected_page():
    a,b=text('a\nmore'),text('b\nother')
    token=compare_page_details(a,1,b,1,1).fingerprint
    for x,y in [(b,a),(text('changed\nmore'),b),(a,text('changed\nother'))]:
        with pytest.raises(PageDiffError,match='parmak izi'):
            compare_page_details(x,1,y,1,1,first=1,last=2,fingerprint=token)
    with pytest.raises(PageDiffError,match='parmak izi'):
        compare_page_details(a,1,b,1,1,first=2,last=2)
    with pytest.raises(PageDiffError,match='parmak izi'):
        compare_page_details(a,1,b,1,1,first=1,last=2,fingerprint='0'*64)


def test_continuation_rejects_bad_range_and_no_more_rows():
    a,b=text('a'),text('b')
    token=compare_page_details(a,1,b,1,1).fingerprint
    for first,last in [(0,1),(2,1),(1,21),(3,4),(-1,2),(True,2)]:
        with pytest.raises(PageDiffError):compare_page_details(a,1,b,1,1,first=first,last=last,fingerprint=token)
    for q in ('PDF sayfa farkı: 1 | 1-20', 'PDF sayfa farkı: 1 | 1-20 | bad',
              'PDF sayfa farkı: 1 | 20-1 | '+('a'*64),
              'PDF sayfa farkı: 1 | 1-21 | '+('a'*64)):
        assert parse_local_action(q)==LocalAction('two_pdf_page_diff_help')


def test_continuation_last_short_window_keeps_previous_rows_disjoint():
    a=text('\n'.join('A'+str(i) for i in range(11)))
    b=text('\n'.join('B'+str(i) for i in range(11)))
    first=compare_page_details(a,1,b,1,1)
    second=compare_page_details(a,1,b,1,1,first=21,last=40,fingerprint=first.fingerprint)
    assert second.first==21 and second.last==22 and len(second.rows)==2
    assert not set(first.rows)&set(second.rows)
    assert 'Devam komutu:' not in format_page_details(second,'a','b')


@GUI
def test_gui_continuation_with_matching_fingerprint_and_change_rejection(tmp_path,monkeypatch):
    import re
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','\n'.join('LEFT_'+str(i) for i in range(25)))
        w.pdfs[paths[1]]['text']=text('b','\n'.join('RIGHT_'+str(i) for i in range(25)))
        out=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF sayfa farkı: 2 \| 21-40 \| [0-9a-f]{64}',out).group()
        w.history=[];w.pdf_histories[paths[0]]=[]
        out2=send_gui(w,cmd)
        assert '21–40' in out2 and 'LEFT_10' in out2 and 'RIGHT_10' in out2
        w.history=[];w.pdf_histories[paths[0]]=[]
        w.pdfs[paths[1]]['text']=text('b','farklı')
        out3=send_gui(w,cmd)
        assert 'parmak izi' in out3.lower() and 'eşleşmiyor' in out3.lower()
        assert 'LEFT_' not in out3 and 'RIGHT_' not in out3
    finally:w.destroy()


def test_continuation_rejects_changed_candidate_order_for_same_page_text(monkeypatch):
    import pdfchat_document_compare as dc
    a,b=text('a\nunchanged'),text('b\nunchanged')
    token=compare_page_details(a,1,b,1,1).fingerprint
    class DifferentMatcher:
        def __init__(self,*a,**kw):pass
        def get_opcodes(self):return [('equal',0,1,0,1),('replace',1,2,1,2)]
    monkeypatch.setattr(dc,'SequenceMatcher',DifferentMatcher)
    with pytest.raises(PageDiffError,match='parmak izi'):
        compare_page_details(a,1,b,1,1,first=1,last=2,fingerprint=token)


def test_continuation_nonexistent_window_rejected_even_if_pages_equal():
    value=compare_page_details(text('same'),1,text('same'),1,1)
    with pytest.raises(PageDiffError,match='aralığı'):
        compare_page_details(text('same'),1,text('same'),1,1,first=21,last=40,fingerprint=value.fingerprint)


@GUI
@pytest.mark.parametrize('changed',['path','name','loaded_digest'])
def test_gui_continuation_binds_document_record_metadata(tmp_path,monkeypatch,changed):
    import re
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('a','\n'.join('L'+str(i) for i in range(25)))
        w.pdfs[paths[1]]['text']=text('b','\n'.join('R'+str(i) for i in range(25)))
        out=send_gui(w,'PDF sayfa farkı: 2')
        command=re.search(r'PDF sayfa farkı: 2 \| 21-40 \| [0-9a-f]{64}',out).group()
        rec=w.pdfs[paths[1]]
        if changed=='path':
            new=tmp_path/'third.pdf';new.write_bytes(Path(paths[1]).read_bytes())
            del w.pdfs[paths[1]];w.pdfs[str(new)]=rec
        elif changed=='name':rec['name']='başka.pdf'
        else:rec['loaded_pdf_sha256']=None
        w.history=[];w.pdf_histories[paths[0]]=[]
        result=send_gui(w,command)
        assert 'parmak izi' in result.lower() and 'eşleşmiyor' in result.lower()
        assert "'L10'" not in result and "'R10'" not in result
    finally:w.destroy()


def test_continuation_long_lines_stay_truncated_and_fingerprint_is_not_plaintext():
    secret_a='FIRST_SECRET_'+('a'*190)
    secret_b='SECOND_SECRET_'+('b'*190)
    a=text('\n'.join('left_'+str(i) for i in range(11))+ '\n'+secret_a)
    b=text('\n'.join('right_'+str(i) for i in range(11))+ '\n'+secret_b)
    first=compare_page_details(a,1,b,1,1)
    assert 'SECRET' not in first.fingerprint and len(first.fingerprint)==64
    last=compare_page_details(a,1,b,1,1,first=21,last=40,fingerprint=first.fingerprint)
    report=format_page_details(last,'a','b')
    assert 'satır kısaltıldı' in report and secret_a not in report and secret_b not in report


def test_continuation_explicit_binding_changes_fingerprint():
    a,b=text('a'),text('b')
    original=compare_page_details(a,1,b,1,1,binding=('one','two'))
    with pytest.raises(PageDiffError,match='parmak izi'):
        compare_page_details(a,1,b,1,1,first=1,last=2,fingerprint=original.fingerprint,binding=('one','other'))
