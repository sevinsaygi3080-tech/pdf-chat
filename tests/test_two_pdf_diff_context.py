"""Fingerprint-bound, bounded context around one two-PDF difference candidate."""
import re
import pytest
from pdfchat_local_actions import LocalAction, parse_local_action
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def test_parser_explicit_and_malformed_stays_local():
    fp='AB'*32
    assert parse_local_action(f'PDF fark bağlamı: 2 | 1 | {fp}') == LocalAction('two_pdf_diff_context',f'2|1|{fp.lower()}')
    for q in ('PDF fark bağlamı','PDF fark bağlamı: 2 | 1 | wrong',f'PDF fark bağlamı: 2 | 0 | {fp}',f'PDF fark bağlamı: 2 | 1',f'PDF fark bağlamı: 2 | 1 | {fp} extra'):
        assert parse_local_action(q)==LocalAction('two_pdf_diff_context_help')
    assert parse_local_action('sayfa 2 farkının bağlamını açıkla') is None


def test_candidate_context_and_page_edges_and_source():
    from pdfchat_document_compare import compare_page_details, context_diff_line, format_diff_line_context
    a=text('önce 1\nönce 2\neski\nsonra 1\nsonra 2\ngizli başka')
    b=text('önce 1\nönce 2\nyeni\nsonra 1\nsonra 2\ngizli başka')
    r=compare_page_details(a,1,b,1,1)
    c=context_diff_line(a,1,b,1,1,1,r.fingerprint)
    assert c.source==1 and c.line_number==3 and c.rows==((1,'önce 1'),(2,'önce 2'),(3,'eski'),(4,'sonra 1'),(5,'sonra 2'))
    out=format_diff_line_context(c,'bir.pdf','iki.pdf')
    assert 'eski' in out and 'gizli başka' not in out and 'yeni' not in out
    assert 'Belge 1' in out and 'hizalama' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    other=context_diff_line(a,1,b,1,1,2,r.fingerprint)
    assert other.source==2 and 'yeni' in format_diff_line_context(other,'a','b')
    left=text('değişik\nson');right=text('başka\nson');fp=compare_page_details(left,1,right,1,1).fingerprint
    assert context_diff_line(left,1,right,1,1,1,fp).rows==((1,'değişik'),(2,'son'))


def test_context_preview_bounded_sanitized_and_template_in_report():
    from pdfchat_document_compare import compare_page_details, context_diff_line, format_page_details, format_diff_line_context
    a=text('önce\t\u200b\n'+'s'*500+'\n'+'x'*500);b=text('önce\t\u200b\n'+'t'*500+'\n'+'x'*500)
    r=compare_page_details(a,1,b,1,1);report=format_page_details(r,'a','b')
    assert 'fark adayı 1' in report.lower()
    assert f'PDF fark bağlamı: 1 | <aday no> | {r.fingerprint}' in report
    c=context_diff_line(a,1,b,1,1,1,r.fingerprint)
    out=format_diff_line_context(c,'bad\n**name**','b')
    assert '\\t\\u200b' in out and 's'*161 not in out and 'x'*161 not in out
    assert 'bad\n' not in out and '**name**' not in out
    assert f'PDF fark satırı: 1 | 1 | 161-500 | {r.fingerprint}' in out
    assert 'geçmiş' in out.lower()


def test_context_checks_token_candidate_binding_and_cancel():
    from pdfchat_document_compare import compare_page_details, context_diff_line, PageDiffError
    a,b=text('AAA'),text('BBB');binding=('path1','path2')
    fp=compare_page_details(a,1,b,1,1,binding=binding).fingerprint
    for n,digest in ((0,fp),(True,fp),(3,fp),(1,'bad'),(1,'0'*64),(1,None)):
        with pytest.raises(PageDiffError):context_diff_line(a,1,b,1,1,n,digest,binding=binding)
    with pytest.raises(PageDiffError,match='parmak izi'):
        context_diff_line(a,1,b,1,1,1,fp,binding=('other','path2'))
    with pytest.raises(PageDiffError,match='parmak izi'):
        context_diff_line(a,1,text('changed'),1,1,1,fp,binding=binding)
    def stop():raise InterruptedError()
    with pytest.raises(InterruptedError):context_diff_line(a,1,b,1,1,1,fp,binding=binding,check=stop)


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_context_local_and_bound(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        w.pdfs[paths[0]]['text']=text('same','kontekst öncesi\neski\nkontekst sonrası')
        w.pdfs[paths[1]]['text']=text('same','kontekst öncesi\nyeni\nkontekst sonrası')
        report=send_gui(w,'PDF sayfa farkı: 2')
        template=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group()
        cmd=template.replace('<aday no>','1');w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'kontekst öncesi' in out and 'eski' in out and 'kontekst sonrası' in out and 'yeni' not in out
        assert w.history[-1]['sources']==[] and w.history[-1]['verbatim'] and w.history[-1]['model']=='yerel'
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('change',['selected_text','name','disk'])
def test_gui_stale_context_is_not_disclosed(tmp_path,monkeypatch,change):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('same','gizli öncesi\neski\ngizli sonrası')
        w.pdfs[paths[1]]['text']=text('same','gizli öncesi\nyeni\ngizli sonrası')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        if change=='selected_text':w.pdfs[paths[0]]['text']=text('same','başka')
        elif change=='name':w.pdfs[paths[1]]['name']='changed.pdf'
        else:Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert ('eşleşmiyor' in out.lower() or 'değişti' in out.lower()) and 'gizli' not in out
    finally:w.destroy()


@GUI
def test_gui_context_mutation_during_worker_rejected(tmp_path,monkeypatch):
    import pdfchat_document_compare as dc
    import pdf_chat_app_v44 as app
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        w.pdfs[paths[0]]['text']=text('same','gizli önce\neski\ngizli sonra')
        w.pdfs[paths[1]]['text']=text('same','gizli önce\nyeni\ngizli sonra')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        orig=dc.context_diff_line
        def mutate(*args,**kwargs):
            result=orig(*args,**kwargs)
            with app.lock_mgr.acquire('pdf'):w.pdfs[paths[1]]=dict(w.pdfs[paths[1]])
            return result
        monkeypatch.setattr(dc,'context_diff_line',mutate)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'değişti' in out.lower() and 'gizli' not in out
    finally:w.destroy()


@GUI
def test_gui_malformed_context_stays_local(tmp_path,monkeypatch):
    w,_=setup_two_pdf_gui(tmp_path,monkeypatch,cross=True)
    try:
        out=send_gui(w,'PDF fark bağlamı: 2 | 1 | yanlış')
        assert 'kullanım' in out.lower() and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_context_later_batch_uses_global_candidate_order():
    from pdfchat_document_compare import compare_page_details, context_diff_line, format_page_details
    a=text('\n'.join('L%02d'%i for i in range(15)))
    b=text('\n'.join('R%02d'%i for i in range(15)))
    first=compare_page_details(a,1,b,1,1)
    later=compare_page_details(a,1,b,1,1,first=21,last=40,fingerprint=first.fingerprint)
    assert 'fark adayı 21' in format_page_details(later,'a','b')
    ctx=context_diff_line(a,1,b,1,1,21,first.fingerprint)
    assert (ctx.source,ctx.line_number)==later.rows[0][:2]
    assert dict(ctx.rows)[ctx.line_number]==later.rows[0][2]


@GUI
def test_gui_context_cancel_hides_partial_output(tmp_path,monkeypatch):
    import threading
    import pdfchat_document_compare as dc
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    release=threading.Event();started=threading.Event()
    try:
        w.pdfs[paths[0]]['text']=text('same','SECRET1\neski\nSECRET2')
        w.pdfs[paths[1]]['text']=text('same','SECRET1\nyeni\nSECRET2')
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        orig=dc.context_diff_line
        def blocked(*args,**kwargs):started.set();assert release.wait(10);return orig(*args,**kwargs)
        monkeypatch.setattr(dc,'context_diff_line',blocked)
        w.history=[];w.pdf_histories[paths[0]]=[]
        def stop():
            if not started.is_set():w.after(20,stop);return
            w.send_btn.invoke();release.set()
        w.after(20,stop)
        out=send_gui(w,cmd)
        assert 'durduruldu' in out.lower() and 'SECRET' not in out
    finally:release.set();w.destroy()


@GUI
def test_gui_context_unknown_identity_warns(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,unknown=True)
    try:
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        Path(paths[0]).write_bytes(b'changed unknown identity')
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'kimliği bilinmiyor' in out and 'eski' in out
    finally:w.destroy()


@GUI
def test_gui_context_hashes_each_known_file_twice(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bağlamı: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        original=audit._hash_pdf;seen=[]
        def count(path,*args,**kwargs):seen.append(str(path));return original(path,*args,**kwargs)
        monkeypatch.setattr(audit,'_hash_pdf',count)
        w.history=[];w.pdf_histories[paths[0]]=[]
        out=send_gui(w,cmd)
        assert 'eski' in out and seen.count(paths[0])==seen.count(paths[1])==2
    finally:w.destroy()
