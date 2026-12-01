"""Opt-in one-page OCR: no network, source mutation, or invented mappings."""
import hashlib
import os
from pathlib import Path
import subprocess
import pytest
import fitz
import pdfchat_ocr_compare as ocr
import pdf_chat_app_v44 as app
from pdfchat_local_actions import LocalAction,execute_local_action,parse_local_action


def create_pdf(tmp_path,number=1,width=400,height=600):
    path=tmp_path/'example.pdf';doc=fitz.open()
    for n in range(number):
        page=doc.new_page(width=width,height=height)
        page.insert_text((30,80),f'Local OCR evidence {n+1}',fontsize=18)
    doc.save(path);doc.close();return str(path)


def test_parse_exact_command_and_reject_bad_values_without_network():
    assert parse_local_action('OCR karşılaştır: 22')==LocalAction('ocr_compare','22')
    assert parse_local_action('yerel OCR karşılaştır: 003')==LocalAction('ocr_compare','003')
    assert parse_local_action('OCR karşılaştır: yanlış').kind=='ocr_help'
    assert parse_local_action('OCR karşılaştır').kind=='ocr_help'
    assert parse_local_action('OCR karşılaştırması nedir?') is None


def test_single_page_runs_tesseract_without_shell_and_does_not_change_source(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,2);original=Path(path).read_bytes();loaded=['ilk','çal\uf0f5şma'];snapshot=loaded.copy();calls=[]
    class Run:
        returncode=0;stdout='çalışma özgürlük'.encode();stderr=b''
    def run(args,**kw):calls.append((args,kw));return Run()
    monkeypatch.setattr(ocr.subprocess,'run',run)
    result,error=ocr.compare_page(path,loaded,2)
    assert not error and result.page==2 and result.loaded==loaded[1] and result.ocr=='çalışma özgürlük'
    assert loaded==snapshot and Path(path).read_bytes()==original
    assert len(calls)==1
    _argv=calls[0][0]
    # Aday 22 (S607): ilk öğe artık shutil.which ile çözümlü tam yol; kabuk
    # yasağı ve argüman dizisi ayrı satırda pinlenmeye devam eder.
    assert Path(_argv[0]).name=='tesseract' and _argv[1:]==['stdin','stdout','-l','tur+eng','--oem','3','--psm','3']
    assert calls[0][1]['input'].startswith(b'\x89PNG') and calls[0][1]['env']['OMP_THREAD_LIMIT']=='1'
    assert calls[0][1]['timeout']==60 and 'shell' not in calls[0][1]
    report,sources=ocr.format_comparison(result,error)
    assert '[U+F0F5]' in report and 'çalışma özgürlük' in report and '0 API çağrısı' in report and sources==(2,)
    assert 'otomatik olarak eşleştirilmedi' in report and 'indeks ve API bağlamı değiştirilmedi' in report


def test_display_truncates_source_and_prevents_table_and_code_interpretation():
    loaded='| a | b |\n|---|---|\n```\n'+('a'*6000)+'\uf0f5'
    r=ocr.Comparison(1,loaded,'first\nsecond',100,200,0)
    s,_=ocr.format_comparison(r,'')
    assert '│ | a | b |' in s and '│ ```' in s and 'İlk 5000 kaynak karakter' in s
    assert '[U+F0F5]' not in s and loaded.endswith('\uf0f5')
    assert len(app.parse_message_blocks(s))==1


def test_invalid_unknown_page_count_and_enormous_raster_are_rejected(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,1);monkeypatch.setattr(ocr.subprocess,'run',lambda *a,**k:pytest.fail('OCR çağrılmamalı'))
    assert 'Geçersiz' in ocr.compare_page(path,['metin'],0)[1]
    assert 'Geçersiz' in ocr.compare_page(path,['metin'],2)[1]
    assert 'uyuşmuyor' in ocr.compare_page(path,['x','y'],1)[1]
    giant=create_pdf(tmp_path,1,width=2000,height=2000)
    assert 'boyut sınırını' in ocr.compare_page(giant,['x'],1)[1]
    result=execute_local_action(LocalAction('ocr_compare','1'),'belirsiz metin',2,app._physical_pdf_pages,pdf_path=path)
    assert 'sınırları doğrulanamadı' in result.text and result.pages==()


def test_missing_language_binary_timeout_and_empty_output_are_explicit(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);pages=['metin']
    def missing(*a,**k):raise FileNotFoundError()
    monkeypatch.setattr(ocr.subprocess,'run',missing)
    assert 'Tesseract' in ocr.compare_page(path,pages,1)[1]
    def timeout(*a,**k):raise subprocess.TimeoutExpired('tesseract',60,output=b'partial')
    monkeypatch.setattr(ocr.subprocess,'run',timeout)
    result,error=ocr.compare_page(path,pages,1);assert result is None and 'kısmi çıktı kullanılmadı' in error
    monkeypatch.setattr(ocr.subprocess,'run',lambda *a,**k:subprocess.CompletedProcess([],1,b'',b'could not open tur.traineddata'))
    assert 'Türkçe ve İngilizce' in ocr.compare_page(path,pages,1)[1]
    monkeypatch.setattr(ocr.subprocess,'run',lambda *a,**k:subprocess.CompletedProcess([],0,b'  ',b''))
    assert 'metin üretmedi' in ocr.compare_page(path,pages,1)[1]


def test_changed_pdf_rejects_results(tmp_path,monkeypatch):
    path=create_pdf(tmp_path)
    def changed(*a,**k):
        with open(path,'ab') as f:f.write(b'\n')
        return subprocess.CompletedProcess([],0,b'not accepted',b'')
    monkeypatch.setattr(ocr.subprocess,'run',changed)
    result,error=ocr.compare_page(path,['source'],1)
    assert result is None and 'işlem sırasında değişti' in error
    out,sources=ocr.format_comparison(result,error)
    assert 'not accepted' not in out and sources==()


def test_local_action_no_api_and_invalid_page_is_safe(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);loaded='--- Sayfa 1 ---\nçal\uf0f5şma'
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('ağ çağrısı'))
    monkeypatch.setattr(ocr.subprocess,'run',lambda *a,**k:subprocess.CompletedProcess([],0,'çalışma'.encode(),b''))
    result=execute_local_action(parse_local_action('OCR karşılaştır: 1'),loaded,1,app._physical_pdf_pages,pdf_path=path)
    assert '[U+F0F5]' in result.text and 'çalışma' in result.text and result.pages==(1,)
    invalid=execute_local_action(parse_local_action('OCR karşılaştır: 0'),loaded,1,app._physical_pdf_pages,pdf_path=path)
    assert 'Geçersiz' in invalid.text and not invalid.pages


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_ocr_command_runs_off_ui_and_cross_pdf_never_goes_online(tmp_path,monkeypatch):
    import threading,time
    from test_local_actions import setup_app,wait_for
    path=create_pdf(tmp_path);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nmetin \uf0f5','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        before=Path(path).read_bytes();t=[];ticks=[]
        def slow(*args,**kwargs):
            t.append(threading.get_ident());time.sleep(.3)
            return subprocess.CompletedProcess([],0,'OCR örnek'.encode(),b'')
        monkeypatch.setattr(ocr.subprocess,'run',slow)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('ağ çağrısı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar sorulamaz'))
        w.after(100,lambda:ticks.append(len(w.history)));w.chat_box.insert('1.0','OCR karşılaştır: 1');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert t and t[0]!=threading.get_ident() and ticks==[1]
        assert 'OCR örnek' in w.history[-1]['content'] and w.history[-1]['sources']==[1]
        assert w.pdfs[path]['text']=='--- Sayfa 1 ---\nmetin \uf0f5' and Path(path).read_bytes()==before
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR karşılaştır: 1');w._send()
        wait_for(w,lambda:len(w.history)==4,timeout=15)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content'] and len(t)==1
    finally:w.destroy()


@pytest.mark.parametrize('identity',['match','unknown','invalid','mismatch'])
def test_checked_compare_guards_loaded_identity_before_ocr(tmp_path,monkeypatch,identity):
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[]
    monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(calls.append(n) or (ocr.Comparison(n,ps[n-1],'secret',1,1,0),'')))
    loaded={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[identity]
    r,e=ocr.compare_loaded_page(path,['loaded'],1,loaded_pdf_sha256=loaded)
    out,source=ocr.format_comparison(r,e)
    if identity in ('match','unknown'):
        assert not e and calls==[1] and source==(1,) and ('kimliği bilinmiyor' in out.lower())==(identity=='unknown')
    else:assert not r and 'yeniden açın' in e and not calls and not source and 'secret' not in out


@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
def test_checked_compare_discards_after_ocr(tmp_path,monkeypatch,event):
    import pdfchat_ocr_index as ix
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stat=ix._stat(path);changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:stat)
    def fake(p,ps,n):
        changed[0]=True
        if event=='same-stat':
            with open(p,'ab') as f:f.write(b' ')
        return ocr.Comparison(n,ps[n-1],'secret',1,1,0),''
    monkeypatch.setattr(ocr,'compare_page',fake)
    r,e=ocr.compare_loaded_page(path,['loaded'],1,loaded_pdf_sha256=sha,
         cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    out,src=ocr.format_comparison(r,e)
    assert changed[0] and not r and not src and 'secret' not in out
    assert 'durduruldu' in e.lower() if event=='cancel' else 'değişti' in e.lower()


def test_checked_compare_changed_before_start_rejected(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path,'ab') as f:f.write(b' ')
    monkeypatch.setattr(ocr,'compare_page',lambda *a:pytest.fail('OCR çalışmamalı'))
    r,e=ocr.compare_loaded_page(path,['a'],1,loaded_pdf_sha256=sha)
    assert not r and 'yeniden açın' in e


def test_checked_compare_snapshot_exception_prevents_ocr(tmp_path,monkeypatch):
    path=create_pdf(tmp_path);monkeypatch.setattr(ocr,'compare_page',lambda *a:pytest.fail('OCR'))
    r,e=ocr.compare_loaded_page(path,['a'],1,snapshot_current=lambda:1/0)
    assert not r and 'yeniden açın' in e


def test_checked_compare_cancel_after_final_hash_discards_output(tmp_path,monkeypatch):
    import pdfchat_ocr_index as ix
    path=create_pdf(tmp_path);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();stop=[False];original=ix.identify_pdf;calls=[]
    def identify(*a,**k):
        out=original(*a,**k);calls.append(1)
        if len(calls)==2:stop[0]=True
        return out
    monkeypatch.setattr(ix,'identify_pdf',identify);monkeypatch.setattr(ocr,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'secret',1,1,0),''))
    r,e=ocr.compare_loaded_page(path,['a'],1,loaded_pdf_sha256=sha,cancelled=lambda:stop[0])
    assert not r and 'durduruldu' in e and 'secret' not in ocr.format_comparison(r,e)[0]
