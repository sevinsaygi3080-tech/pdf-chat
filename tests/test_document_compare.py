"""Offline page-pair comparison is literal, bounded and never semantic."""
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from pdfchat_document_compare import compare_loaded_documents, format_comparison


def text(*pages):
    return '\f'.join(f'--- Sayfa {i} ---\n{p}' for i,p in enumerate(pages, 1))


def test_explicit_command_and_invalid_forms_never_fall_back_to_api():
    assert parse_local_action('PDF metinlerini karşılaştır') == LocalAction('two_pdf_compare')
    assert parse_local_action('yerel PDF metinlerini karşılaştır!') == LocalAction('two_pdf_compare')
    assert parse_local_action('PDF metinlerini karşılaştır: 2') == LocalAction('two_pdf_compare_help')
    assert parse_local_action('Bu belgeleri karşılaştır ve yorumla') is None


def test_matching_blank_changed_and_extra_pages():
    left=text('Aynı içerik','iki   sözcük','eski','', '[OCR hatası]', 'fazla')
    right=text('Aynı içerik','iki sözcük','yeni','','[OCR hatası]')
    result=compare_loaded_documents(left,6,right,5)
    assert result.exact == (1,)
    assert result.whitespace_only == (2,)
    assert result.different == (3,)
    assert result.unavailable == (4,5)
    assert result.only_left == (6,) and result.only_right == ()
    report=format_comparison(result,'bir.pdf','iki.pdf')
    assert 'otomatik hizalama' in report and 'anlamsal' in report and 'çevrimiçi istek yapılmadı' in report
    assert 'eski' not in report and 'yeni' not in report


def test_empty_or_failed_pages_are_never_claimed_identical():
    for p in ('', ' ', '[OCR hatası]', '[boş sayfa]'):
        result=compare_loaded_documents(text(p),1,text(p),1)
        assert result.unavailable==(1,) and not result.exact


def test_unicode_and_case_are_not_falsely_normalized():
    left=text('Çağrı', 'é', 'fark.', 'abc')
    right=text('ÇAĞRI', 'e\u0301', 'fark', 'abc')
    out=compare_loaded_documents(left,4,right,4)
    assert out.different==(1,2,3) and out.exact==(4,)


def test_unknown_or_bad_page_boundaries_rejected():
    with pytest.raises(ValueError):compare_loaded_documents(text('a'),2,text('b'),1)
    with pytest.raises(ValueError):compare_loaded_documents('--- Sayfa 2 ---\na',1,text('b'),1)
    with pytest.raises(ValueError):compare_loaded_documents(text('a'),0,text('b'),1)


def test_long_page_skipped_and_bounded_listing():
    a=['x']*75; b=['y']*75
    a[4]='a'*500001
    out=compare_loaded_documents(text(*a),75,text(*b),75)
    assert 5 in out.unavailable and len(out.different)==74
    s=format_comparison(out,'a','b')
    assert '74' in s and 'ilk 50' in s and 'sınır' in s.lower()


def test_cancellation_and_snapshot_checks_have_no_partial_result():
    count=[0]
    def check():
        count[0]+=1
        if count[0] == 5:raise InterruptedError('stop')
    with pytest.raises(InterruptedError):compare_loaded_documents(text('a','b','c'),3,text('d','e','f'),3,check=check)
    assert count[0] == 5


def test_report_sanitizes_filename_and_no_raw_markup():
    out=compare_loaded_documents(text('same'),1,text('same'),1)
    s=format_comparison(out,'bad\n**injection**.pdf','two`x.pdf')
    assert 'bad\n' not in s and '**injection**' not in s and '`x' not in s

import hashlib
import socket
from pathlib import Path
import pdf_chat_app_v44 as app
from test_local_actions import GUI, setup_app, wait_for


def setup_two_pdf_gui(tmp_path, monkeypatch, cross=False, unknown=False):
    w=setup_app(monkeypatch)
    paths=[str(tmp_path/'first.pdf'),str(tmp_path/'second.pdf')]
    for path, content in zip(paths,(b'pdf-one',b'pdf-two')):
        Path(path).write_bytes(content)
    w.pdfs={paths[0]:{'text':text('aynı','eski'), 'pages':2, 'name':'first.pdf',
                      'loaded_pdf_sha256':None if unknown else hashlib.sha256(b'pdf-one').hexdigest()},
            paths[1]:{'text':text('aynı','yeni'), 'pages':2, 'name':'second.pdf',
                      'loaded_pdf_sha256':hashlib.sha256(b'pdf-two').hexdigest()}}
    w.pdf_histories={p:[] for p in paths};w.active_pdf_path=paths[0];w.history=[];w._cross_pdf_mode=cross
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda *a,**k:pytest.fail('tokenizer'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    return w,paths


def send_gui(w, query='PDF metinlerini karşılaştır'):
    w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0',query);w._send()
    wait_for(w,lambda: len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
    return w.history[-1]['content']


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_two_loaded_pdfs_local_only(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        out=send_gui(w)
        assert 'Birebir aynı sayfa metni: 1' in out and 'Metinleri farklı: 1' in out
        assert 'first.pdf' in out and 'second.pdf' in out and w.history[-1]['sources']==[]
        assert w.history[-1]['model']=='yerel' and w.token_lbl.cget('text').startswith('≡ Yerel')
    finally:w.destroy()


@GUI
def test_gui_incorrect_pdf_count_and_bad_syntax_never_call_provider(tmp_path,monkeypatch):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,True)
    try:
        del w.pdfs[paths[1]]
        out=send_gui(w)
        assert 'tam olarak iki' in out.lower() and 'çevrimiçi' in out.lower()
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,'PDF metinlerini karşılaştır: 3')
        assert 'kullanım' in out.lower() and 'çevrimiçi' in out.lower()
    finally:w.destroy()


@GUI
def test_gui_unknown_digest_explicit_warning(tmp_path,monkeypatch):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        out=send_gui(w)
        assert 'kimliği bilinmiyor' in out and 'Metinleri farklı: 1' in out
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['record','metadata','file'])
def test_gui_changed_document_rejected_before_result(tmp_path,monkeypatch,change):
    import pdfchat_document_compare as module
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    original=module.compare_loaded_documents
    def mutate(*args,**kwargs):
        result=original(*args,**kwargs)
        with app.lock_mgr.acquire('pdf'):
            if change=='record':w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
            elif change=='metadata':w.pdfs[paths[1]]['name']='changed.pdf'
            else:Path(paths[1]).write_bytes(b'changed')
        return result
    monkeypatch.setattr(module,'compare_loaded_documents',mutate)
    try:
        out=send_gui(w)
        assert 'Metinleri farklı: 1' not in out and 'değişti' in out.lower() and 'çevrimiçi' in out.lower()
        assert w.history[-1]['sources']==[]
    finally:w.destroy()


@GUI
def test_gui_stopping_comparison_hides_partial_results(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as module
    started=threading.Event(); release=threading.Event()
    original=module.compare_loaded_documents
    def blocked(*args,**kwargs):
        started.set()
        assert release.wait(10)
        return original(*args,**kwargs)
    monkeypatch.setattr(module,'compare_loaded_documents',blocked)
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        def stop_when_running():
            if started.is_set():
                w.send_btn.invoke(); release.set()
            else:w.after(20,stop_when_running)
        w.after(20,stop_when_running)
        out=send_gui(w)
        assert 'durduruldu' in out.lower() and 'Metinleri farklı' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_switched_active_document_keeps_result_in_origin_history(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as module
    started=threading.Event(); release=threading.Event()
    original=module.compare_loaded_documents
    def blocked(*args,**kwargs):
        started.set();assert release.wait(10)
        return original(*args,**kwargs)
    monkeypatch.setattr(module,'compare_loaded_documents',blocked)
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        def switch():
            if not started.is_set():w.after(20,switch);return
            w.active_pdf_path=paths[1];w.history=list(w.pdf_histories[paths[1]]);release.set()
        w.after(20,switch)
        w.chat_box.insert('1.0','PDF metinlerini karşılaştır');w._send()
        wait_for(w,lambda:len(w.pdf_histories[paths[0]])==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'Metinleri farklı: 1' in w.pdf_histories[paths[0]][-1]['content']
        assert not w.pdf_histories[paths[1]] and not w.history
    finally:release.set();w.destroy()


@GUI
def test_gui_too_many_documents_refuses_without_online(tmp_path,monkeypatch):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs['third']={'text':'x','name':'third.pdf','pages':1}
        assert 'tam olarak iki' in send_gui(w).lower()
    finally:w.destroy()


@GUI
def test_gui_change_during_initial_hash_rejects(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    original=audit._hash_pdf
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    def mutate(*args,**kwargs):
        digest=original(*args,**kwargs)
        with app.lock_mgr.acquire('pdf'):w.pdfs[paths[1]]['pages']=3
        return digest
    monkeypatch.setattr(audit,'_hash_pdf',mutate)
    try:
        out=send_gui(w)
        assert 'değişti' in out.lower() and 'Metinleri farklı' not in out
    finally:w.destroy()


def test_compare_limits_and_boundary_exceptions():
    with pytest.raises(ValueError):compare_loaded_documents('x',10001,'x',1)
    with pytest.raises(ValueError):compare_loaded_documents('x',True,'x',1)
    out=compare_loaded_documents(text('x'),1,text('x','y'),2)
    assert out.exact==(1,) and out.only_right==(2,)


def test_heading_marker_candidates_are_explicit_subset_not_silenced():
    left=text('## Başlık\nMetin', '# kod 1', '# gerçek veri', '# a   b', 'x # y', 'é')
    right=text('### Başlık\nMetin', 'kod 1', '## gerçek VERİ', 'a b', 'x y', 'e\u0301')
    result=compare_loaded_documents(left,6,right,6)
    # Still reported as different. Marker-insensitive matches are advisory.
    assert result.different == (1,2,3,4,5,6)
    assert result.heading_marker_candidates == (1,2,4)
    report=format_comparison(result,'a','b')
    assert 'Metinleri farklı: 6' in report
    assert 'başlık işareti' in report.lower() and '1, 2, 4' in report
    assert 'gerçek içerik' in report.lower() and 'aday' in report.lower()


def test_heading_marker_candidates_do_not_hide_unsupported_pages_or_case():
    left=text('[OCR hatası]', '# a', 'same', '# '+('z'*500001), '#x')
    right=text('[OCR hatası]', '# A', 'same', 'z', 'x')
    result=compare_loaded_documents(left,5,right,5)
    assert result.unavailable == (1,4) and result.exact == (3,)
    assert result.different == (2,5) and not result.heading_marker_candidates


@GUI
def test_gui_heading_marker_candidate_is_displayed_but_stays_different(tmp_path,monkeypatch):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('## Başlık','eski')
        w.pdfs[paths[1]]['text']=text('### Başlık','yeni')
        out=send_gui(w)
        assert 'Metinleri farklı: 2' in out
        assert 'başlık işareti' in out.lower() and '1' in out and 'gerçek içerik' in out.lower()
    finally:w.destroy()


def test_heading_candidates_bounded_output_but_full_count():
    n=65
    out=compare_loaded_documents(text(*['# Başlık']*n),n,text(*['### Başlık']*n),n)
    assert len(out.different)==len(out.heading_marker_candidates)==n
    s=format_comparison(out,'a','b')
    candidate=next(row for row in s.splitlines() if 'eşleşen aday:' in row)
    assert '65 —' in candidate and 'ilk 50 gösterildi' in candidate and '51,' not in candidate


def test_heading_candidate_cancellation_between_regex_passes(monkeypatch):
    import pdfchat_document_compare as module
    actual=module._HEADING_MARKER
    stop=[False]
    class Trigger:
        def subn(self, repl, value):
            out=actual.subn(repl,value);stop[0]=True;return out
    monkeypatch.setattr(module,'_HEADING_MARKER',Trigger())
    def check():
        if stop[0]:raise InterruptedError('iptal')
    with pytest.raises(InterruptedError):
        compare_loaded_documents(text('# a'),1,text('a'),1,check=check)
