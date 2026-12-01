"""Document-wide native PDF quote search is bounded, offline and candid."""
import socket,threading,time
from pathlib import Path
import pytest
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_pdf_quote_search as ps
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_ocr_index_pages_question import structured
from test_local_actions import GUI,setup_app,wait_for


def native_pdf(tmp_path,texts):
    p=tmp_path/'native.pdf';doc=fitz.open()
    for text in texts:
        page=doc.new_page(width=600,height=800)
        if text is not None:page.insert_text((30,80),text,fontsize=11)
    doc.save(p);doc.close();return str(p),['loaded']*len(texts)


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def test_parser_and_malformed_stay_local():
    assert parse_local_action('PDF metninde alıntı ara: örnek | metin')==LocalAction('pdf_quote_search','örnek | metin')
    assert parse_local_action('yerel PDF metninde alıntı ara: kelime')==LocalAction('pdf_quote_search','kelime')
    for q in ('PDF metninde alıntı ara','PDF metninde alıntı ara:', 'PDF metninde alıntı ara metin',
              'PDF metninde alıntı ara: '+('a'*501),'PDF metninde alıntı ara: a\nb',
              'PDF metninde alıntı ara: a\u2028b','PDF metninde alıntı ara:\nalıntı'):
        assert parse_local_action(q).kind=='pdf_quote_search_help'
    out=execute_local_action(LocalAction('pdf_quote_search_help'),'x',1,app._physical_pdf_pages)
    assert '1–500' in out.text and 'OCR veya çevrimiçi istek yapılmaz' in out.text and 'sohbet geçmişinde' in out.text
    assert parse_local_action('OCR dizininde alıntı ara: metin').kind=='ocr_index_quote_search'
    assert parse_local_action('ara: metin').kind=='search'


def test_all_native_pages_scanned_and_no_ocr_cache_or_network(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['A B test A B','A\n  B','A-B',None,'a b'])
    before=Path(path).read_bytes();loaded=pages.copy()
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'));monkeypatch.setattr(ocr,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(ix,'read_cached_pages',lambda *a,**k:pytest.fail('OCR dizini'))
    r,e=ps.search(path,pages,'A B');assert not e
    assert r.total==5 and r.scanned_pages==5 and r.empty_pages==(4,) and not r.error_pages and not r.truncated_pages and not r.skipped_pages
    assert r.exact_hits==2 and r.flexible_hits==3 and r.exact_pages==1 and r.matching_pages==(1,2)
    assert [p.page for p in r.pages]==[1,2] and r.pages[0].match_kind=='birebir' and r.pages[1].match_kind=='yalnız boşluk esnek'
    out,src=ps.format_result(r,e)
    assert src==(1,2) and '0 API çağrısı' in out and 'OCR, OCR dizini ve çevrimiçi istek kullanılmadı' in out
    assert 'PDF metin katmanı' in out and 'atıf veya bağlam doğruluğu kanıtı değildir' in out
    assert 'Taranan bölümü boş fiziksel sayfalar' in out and 'sonraki normal isteğe' in out
    assert not (tmp_path/'cache').exists() and before==Path(path).read_bytes() and loaded==pages


def test_case_hyphen_no_cross_page_overlap_and_missing(tmp_path):
    path,pages=native_pdf(tmp_path,['first','second','aaaa','A-B','a b'])
    for query in ('first second','A B'):
        r,e=ps.search(path,pages,query);assert not e and not r.matching_pages
    r,e=ps.search(path,pages,'aa');assert not e and r.exact_hits==3 and r.flexible_hits==3 and r.matching_pages==(3,)
    out,src=ps.format_result(*ps.search(path,pages,'not found'))
    assert not src and 'belgede yokluk kanıtı değildir' in out


def test_per_page_and_total_limit_report_partial_and_skipped(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['one','two','three','four'])
    monkeypatch.setattr(ps,'MAX_PAGE_CHARS',8);monkeypatch.setattr(ps,'MAX_TOTAL_CHARS',12)
    values=['abcXX0123456789','ab12ZZlongmore','unused','unused']
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:values[page.number])
    r,e=ps.search(path,pages,'ab');assert not e
    assert r.scanned_pages==2 and r.scanned_chars==12 and r.truncated_pages==(1,2) and r.skipped_pages==(3,4)
    assert r.matching_pages==(1,2) and r.exact_hits==2
    out,src=ps.format_result(r,e);assert src==(1,2)
    assert 'kısaltılmış 2' in out and 'atlanan 2' in out and '3–4' in out and '1–2' in out
    assert out.count('[sayfa metni kısaltılmış]')==2 and 'yokluk çıkarılamaz' in out


def test_exactly_reached_total_budget_marks_remaining_pages_unsearched(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['one','two'])
    monkeypatch.setattr(ps,'MAX_PAGE_CHARS',8);monkeypatch.setattr(ps,'MAX_TOTAL_CHARS',8)
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k: 'abcde123')
    r,e=ps.search(path,pages,'abc');assert not e
    assert r.scanned_pages==1 and not r.truncated_pages and r.skipped_pages==(2,)


def test_unreadable_and_empty_pages_are_unknown_not_false_negative(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['one','two','three'])
    def fake(page,*a,**k):
        if page.number==0:raise ValueError('test failure')
        return '' if page.number==1 else 'target'
    monkeypatch.setattr(fitz.Page,'get_text',fake)
    r,e=ps.search(path,pages,'target');assert not e
    assert r.error_pages==(1,) and r.empty_pages==(2,) and r.scanned_pages==2 and r.matching_pages==(3,)
    out,src=ps.format_result(r,e)
    assert src==(3,) and 'metni okunamayan 1' in out and 'taranan bölümü boş 1' in out and 'yokluk çıkarılamaz' in out
    assert 'Metni okunamayan fiziksel sayfalar' in out and 'Taranan bölümü boş fiziksel sayfalar' in out


def test_display_cap_does_not_stop_scanning_or_hide_page_numbers(tmp_path):
    path,pages=native_pdf(tmp_path,['same']*35)
    r,e=ps.search(path,pages,'same');assert not e
    assert r.scanned_pages==35 and r.matching_pages==tuple(range(1,36)) and r.exact_hits==35 and len(r.pages)==20
    out,src=ps.format_result(r,e)
    assert src==tuple(range(1,21)) and '1–35' in out and 'Örnek gösterilmeyen eşleşen sayfa: 15' in out
    assert out.count('aday, PDF metin katmanı karakterleri')==20


def test_invisible_control_and_markdown_safe_display(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['native'])
    monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'```\n| a | b |\n|---|---|\nX\t\u200e\u2028\x01')
    r,e=ps.search(path,pages,'a | b');assert not e
    out,src=ps.format_result(r,e);assert src==(1,)
    assert out.count('\n```\n')==2 and '│ ```' in out and '│ | a | b |' in out
    assert all(s in out for s in ('[U+0009]','[U+200E]','[U+2028]','[U+0001]'))


def test_errors_cancel_and_changed_pdf_do_not_show_partial(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['secret','secret'])
    for q in ('',' ','a'*501,'x\ny','x\x85y'):
        r,e=ps.search(path,pages,q);assert not r and 'alıntı' in e.lower()
    r,e=ps.search(path,pages,'secret',cancelled=lambda:True);assert not r and 'durduruldu' in e
    stop=[False]
    def cancel_after_first(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    r,e=ps.search(path,pages,'secret',cancelled=lambda:stop[0],progress=cancel_after_first)
    assert not r and 'durduruldu' in e
    def mutate(msg):
        if 'yeniden kontrol' in msg:
            with open(path,'ab') as f:f.write(b' ')
    r,e=ps.search(path,pages,'secret',progress=mutate);assert not r and ('değişti' in e or 'doğrulanamadı' in e)
    out,src=ps.format_result(r,e);assert not src and 'secret' not in out and 'çevrimiçi istek yapılmadı' in out


def test_cancellation_before_next_page_does_not_extract_it(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['first','second']);calls=[];stop=[False]
    def get_text(page,*a,**k):calls.append(page.number);return 'secret'
    def progress(msg):
        if 'fiziksel sayfa 2/' in msg:stop[0]=True
    monkeypatch.setattr(fitz.Page,'get_text',get_text)
    r,e=ps.search(path,pages,'secret',cancelled=lambda:stop[0],progress=progress)
    assert not r and 'durduruldu' in e and calls==[0]


def test_cancellation_while_page_extracting_discards_everything(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['secret'])
    def interrupt(*a,**k):raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
    monkeypatch.setattr(fitz.Page,'get_text',interrupt)
    r,e=ps.search(path,pages,'secret');assert not r and 'durduruldu' in e


def test_invalid_pdf_and_wrong_number_of_pages_are_safe(tmp_path):
    path,pages=native_pdf(tmp_path,['one'])
    assert ps.search(path,[],'a')[0] is None
    assert ps.search(path,['x']*2,'a')[0] is None
    assert ps.search('/does/not/exist',pages,'a')[0] is None
    out=execute_local_action(LocalAction('pdf_quote_search','a'),'broken',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sayfa sınırları doğrulanamadı' in out.text


def test_large_pages_scanned_without_retaining_unbounded_content(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['native']*12)
    monkeypatch.setattr(fitz.Page,'get_text',lambda page,*a,**k:'x'*50_000+' end\n marker')
    r,e=ps.search(path,pages,'end marker');assert not e
    assert r.scanned_chars==12*50_012 and r.exact_hits==0 and r.flexible_hits==12
    assert r.matching_pages==tuple(range(1,13)) and all(p.match.start==50_001 for p in r.pages)
    assert all(len(p.match.excerpt)<200 for p in r.pages)


@GUI
def test_gui_offline_worker_no_api_key_tokenizer_or_ocr(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['hello','hello']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(2),'name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar'))
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];original=ps.search
        def checked(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(ps,'search',checked)
        w.chat_box.insert('1.0','PDF metninde alıntı ara: hello');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert ids and ids[0]!=threading.get_ident() and w.history[-1]['sources']==[1,2]
        assert '0 API' in w.history[-1]['content'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','PDF metninde alıntı ara: hello');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(ids)==1
    finally:w.destroy()


@GUI
def test_gui_stop_malformed_local_and_document_switch(tmp_path,monkeypatch):
    path,pages=native_pdf(tmp_path,['hello']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        original=ps._search
        def slow(*a,**k):time.sleep(.4);return original(*a,**k)
        monkeypatch.setattr(ps,'_search',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','PDF metninde alıntı ara: hello');w._send();wait_for(w,lambda:idle(w,2),timeout=20)
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w.chat_box.insert('1.0','PDF metninde alıntı ara:');w._send();wait_for(w,lambda:idle(w,4),timeout=20)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
        other='/tmp/other-native-quote.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        gate=threading.Event()
        def delay(*a,**k):assert gate.wait(3);return original(*a,**k)
        monkeypatch.setattr(ps,'_search',delay)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(100,switch);w.chat_box.insert('1.0','PDF metninde alıntı ara: hello');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==6 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'PDF metin katmanında alıntı araması' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()


@GUI
def test_gui_render_displays_untrusted_excerpt_safely(tmp_path,monkeypatch):
    import customtkinter as ctk
    from test_render_geometry import assert_content_fits_without_large_blank
    path,pages=native_pdf(tmp_path,['native']);w=setup_app(monkeypatch)
    try:
        w.geometry('900x700');w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'```\n| A | B |\n|---|---|\n| 1 | 2 |\nson\u200e')
        w.chat_box.insert('1.0','PDF metninde alıntı ara: A | B');w._send();wait_for(w,lambda:idle(w,2),timeout=20);w.update()
        def descendants(widget):
            for child in widget.winfo_children():yield child;yield from descendants(child)
        boxes=[x for x in descendants(w.msg_area._msg_widgets[-1]) if isinstance(x,ctk.CTkTextbox)];assert len(boxes)==1
        rendered=boxes[0]._textbox.get('1.0','end-1c')
        assert '│ ```' in rendered and '│ | A | B |' in rendered and '[U+200E]' in rendered
        assert_content_fits_without_large_blank(boxes[0])
    finally:w.destroy()
