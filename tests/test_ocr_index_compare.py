"""Source-labelled offline comparison of persisted OCR and PDF text layer."""
import fcntl
import os
import socket
import sqlite3
import threading
import time
from pathlib import Path
import pytest
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_compare as compare
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action
from test_local_actions import GUI,setup_app,wait_for
from test_ocr_index import setup_fake


def sample(tmp_path,monkeypatch,native,scanned):
    path=tmp_path/'sample.pdf';doc=fitz.open()
    for text in native:
        p=doc.new_page(width=600,height=800);p.insert_text((30,80),text,fontsize=11)
    doc.save(path);doc.close();pages=['old loaded text']*len(native)
    setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],scanned[n-1],1,1,0),''))
    r,e=ix.build_index(str(path),pages,str(tmp_path));assert not e and r.count==len(native)
    return str(path),pages


def test_parse_strict_and_invalid_never_online():
    assert parse_local_action('OCR dizin karşılaştır: 22')==LocalAction('ocr_index_compare','22-22')
    assert parse_local_action('yerel OCR dizini karşılaştır: 22–24')==LocalAction('ocr_index_compare','22-24')
    for q in ('OCR dizin karşılaştır','OCR dizin karşılaştır:', 'OCR dizin karşılaştır 22', 'OCR dizini karşılaştır: yanlış','OCR dizin karşılaştır: 2\n3'):
        assert parse_local_action(q).kind=='ocr_index_compare_help'
    out=execute_local_action(LocalAction('ocr_index_compare_help'),'x',1,app._physical_pdf_pages)
    assert 'yeni OCR' in out.text and 'çevrimiçi istek yapılmaz' in out.text


def test_exact_page_multiset_diffs_do_not_claim_numeric_semantics(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 10.5 item 200 item 200','Page 2 text 36'],['Value 10,5 item 201 item 200 \uf0f5','Page 2 text 36'])
    before=Path(path).read_bytes();orig=pages.copy()
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeniden OCR olmamalı'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ olmamalı'))
    r,e=compare.compare(path,pages,str(tmp_path),1,2)
    assert not e and len(r.pages)==2
    p=r.pages[0]
    assert dict(p.native_only)=={'10.5':1,'200':1} and dict(p.ocr_only)=={'10,5':1,'201':1}
    assert p.native_extra_total==2 and p.ocr_extra_total==2 and p.ocr_pua==1
    assert not r.pages[1].native_only and not r.pages[1].ocr_only
    out,src=compare.format_result(r,e)
    assert src==(1,2) and '0 API' in out and 'yeni OCR yapılmaz' in out
    assert '[U+F0F5]' in out and 'hücre' in out and 'doğruluk kanıtı değildir' in out
    assert Path(path).read_bytes()==before and pages==orig


def test_reordered_equal_numbers_are_not_claimed_equivalent():
    left,_=compare._numbers('20 30');right,_=compare._numbers('30 20')
    assert not (left-right) and not (right-left)
    p=compare.PageComparison(1,'ok','20 30','30 20',False,False,(),(),0,0,0,0,0,0,0,0)
    out,_=compare.format_result(compare.ComparisonResult(1,1,1,'test',(p,)),'')
    assert 'sıra veya anlam eşleşmesi değildir' in out and 'eşitlik de doğruluk kanıtı değildir' in out


def test_pending_empty_and_failed_never_report_numeric_diffs(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1','Value 2','Value 3'],['OCR 4','OCR 5','OCR 6'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=1')
        c.execute("UPDATE pages SET status='empty',text='' WHERE page=2")
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=3")
    r,e=compare.compare(path,pages,str(tmp_path),1,3);assert not e
    out,src=compare.format_result(r,e)
    assert src==(1,2,3) and 'henüz işlenmemiş' in out and 'OCR metin üretmedi' in out and 'OCR hatalı/atlandı' in out
    assert out.count('sayısal karşılaştırma yapılmadı')==3 and 'PDF tarafında fazla' not in out


def test_limits_and_partial_ocr_warnings(tmp_path,monkeypatch):
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',30);monkeypatch.setattr(compare,'MAX_NATIVE_CHARS',12)
    path,pages=sample(tmp_path,monkeypatch,['Text and 12 then 34'],['OCR digits 123 and something very long in OCR cache'])
    r,e=compare.compare(path,pages,str(tmp_path),1,1)
    assert not e and r.pages[0].native_truncated and r.pages[0].ocr_truncated
    out,_=compare.format_result(r,e)
    assert '[ilk 100.000 karakter; eksik]' in out and '[OCR metni kısaltılmış; eksik]' in out
    assert compare.compare(path,pages,str(tmp_path),0,1)[0] is None
    assert compare.compare(path,['a']*4,str(tmp_path),1,4)[0] is None


def test_number_edge_cases_are_bounded_and_not_normalised():
    nums,ignored=compare._numbers('001 1 1,0 1.0 5 '*2+'9'*65+' 123abc 5')
    assert nums['001']==2 and nums['1']==2 and nums['1,0']==2 and nums['1.0']==2 and nums['5']==3
    assert '123' not in nums and ignored==1
    assert compare._characters('x\uf0f5 \ufffd')==(1,1)


def test_excerpt_is_bounded_and_renderer_safe():
    text='| a | b |\n```\n'+('x'*1400)+'TAIL_SECRET'
    excerpt=compare._excerpt(text)
    assert excerpt.startswith('│ | a | b |') and '\n│ ```' in excerpt
    assert 'TAIL_SECRET' not in excerpt and 'Yalnız ilk 1200' in excerpt


def test_missing_cache_wrong_engine_or_locked_rejects(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1'],['OCR 2'])
    r,e=compare.compare(path,pages,str(tmp_path/'none'),1,1)
    assert r is None and 'OCR dizini oluştur' in e
    ident=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),ident.pdf_hash)
    try:assert 'başka bir OCR' in compare.compare(path,pages,str(tmp_path),1,1)[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'new'))
    assert 'değişmiş' in compare.compare(path,pages,str(tmp_path),1,1)[1]
    def unavailable():raise ValueError('no tesseract')
    monkeypatch.setattr(ix,'engine_signature',unavailable)
    r,e=compare.compare(path,pages,str(tmp_path),1,1)
    assert not e and 'doğrulanamadı' in r.signature_state


def test_corrupt_cache_and_pdf_change_produce_no_result(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1'],['OCR 2'])
    def mutate(message):
        if 'fiziksel sayfa' in message:
            with open(path,'ab') as f:f.write(b' ')
    result,error=compare.compare(path,pages,str(tmp_path),1,1,progress=mutate)
    assert result is None and 'değişti' in error
    path,pages=sample(tmp_path,monkeypatch,['Value 1'],['OCR 2'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    # Pick the live file, not the stale database for the previous PDF.
    ident=ix.identify_pdf(path,1);db=next((tmp_path/'cache/ocr_indexes').glob(ident.pdf_hash+'-*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text=char(0)")
    assert compare.compare(path,pages,str(tmp_path),1,1)[0] is None


def test_cancel_discards_partial_report_and_releases_lock(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1','Value 2'],['OCR 1','OCR 2']);stop=[False]
    r,e=compare.compare(path,pages,str(tmp_path),1,2,cancelled=lambda:stop[0],progress=lambda s:stop.__setitem__(0,'sayfa 2/' in s))
    assert r is None and 'durduruldu' in e
    assert not compare.compare(path,pages,str(tmp_path),1,2)[1]


def test_local_action_boundaries_and_offline_sources(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1','Value 2'],['OCR 1','OCR 3'])
    txt='--- Sayfa 1 ---\nold one\f--- Sayfa 2 ---\nold two'
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    out=execute_local_action(parse_local_action('OCR dizin karşılaştır: 1-2'),txt,2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert out.pages==(1,2) and '0 API' in out.text
    out=execute_local_action(parse_local_action('OCR dizin karşılaştır: 1-2'),'bad',2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path))
    assert not out.pages and 'sınırları doğrulanamadı' in out.text


@GUI
def test_gui_cancellable_and_cross_pdf_no_api(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['Value 1','Value 2'],['OCR 1','OCR 3']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb','name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        original=compare._numbers;ids=[];started=threading.Event()
        def slow(*a,**kw):
            started.set();ids.append(threading.get_ident());time.sleep(.2);return original(*a,**kw)
        monkeypatch.setattr(compare,'_numbers',slow)
        def stop_after_start():
            if started.is_set():w.send_btn.invoke()
            else:w.after(20,stop_after_start)
        w.after(20,stop_after_start)
        w.chat_box.insert('1.0','OCR dizin karşılaştır: 1-2');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizin karşılaştır: 1');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_number_regex_does_not_create_fragments_from_letter_attached_decimals():
    counts,ignored=compare._numbers('word123.56 12.45foo 789x 3.14 -7 7')
    assert counts=={'3.14':1,'7':2} and ignored==0
