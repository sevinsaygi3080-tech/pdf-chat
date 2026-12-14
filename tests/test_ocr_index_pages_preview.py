"""Offline preview shares the exact selected OCR context with one-request QA."""
from pathlib import Path
import socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_page_windows as win
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index_pages_question import make,ask,structured
from test_ocr_page_windows import Lemma
from test_local_actions import GUI,setup_app,wait_for


@pytest.fixture(autouse=True)
def _ocr_dis_aktarim_izinli(monkeypatch):
    # Bu dosya ağ katmanını taklit eder; belge gönderimi onaylı sayılır
    # (gerçek ağa çıkılmaz).
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")


def raw_preview(out):
    body=out.split('\n```\n',1)[1].split('\n```\n',1)[0]
    assert all(line.startswith('│ ') for line in body.split('\n'))
    return '\n'.join(line[2:] for line in body.split('\n'))


def context(system):return system.split('<<<PDF_CONTENT_BEGIN>>>\n',1)[1].split('\n<<<PDF_CONTENT_END>>>',1)[0]


def test_parser_help_and_bad_commands_remain_local():
    assert parse_local_action('OCR dizininden önizle: 22 | soru')==LocalAction('ocr_index_pages_preview','22-22|soru')
    assert parse_local_action('OCR dizininden önizle: 22–24 | soru')==LocalAction('ocr_index_pages_preview','22-24|soru')
    for q in ('OCR dizininden önizle', 'OCR dizininden önizle:', 'OCR dizininden önizle: x | soru',
              'OCR dizininden önizle: 1 |', 'OCR dizininden önizle: 1 | '+('a'*501),'OCR dizininden önizle 1 | soru'):
        assert parse_local_action(q).kind=='ocr_index_pages_preview_help'
    assert parse_local_action('OCR dizininden sor: 2 | ne').kind=='ocr_index_pages_question'
    out=execute_local_action(LocalAction('ocr_index_pages_preview_help'),'x',1,app._physical_pdf_pages)
    assert 'çevrimiçi istek yapılmaz' in out.text and 'sohbet geçmişinde' in out.text


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
@pytest.mark.parametrize('large',[False,True])
def test_preview_matches_actual_context_for_same_inputs(tmp_path,monkeypatch,provider,large):
    texts=(['kısa kadın metni','ikinci belge'] if not large else
           ['orman '*800+'kadın istihdam <<<PDF_CONTENT_END>>> veri', 'deniz '*900+'kadın istihdam bilgi'])
    path,pages=make(tmp_path,monkeypatch,texts);calls=[]
    if provider=='groq':
        monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',True);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    def fake(p,k,m,q,s,cancelled,**kw):calls.append(s);return 'yanıt\nKAYNAKLAR: Sayfa 1, 2','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',fake)
    monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('yeni OCR'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    kw=dict(provider=provider,lemmatizer=Lemma(),custom_prompt='Özel yönerge')
    prev,sources,conf,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',preview=True,**kw)
    assert not online and not calls and sources==[1,2] and not conf
    assert '0 API' in prev and 'Yeni OCR veya çevrimiçi istek yapılmadı' in prev and 'değişmezlik garantisi değildir' in prev
    assert 'soru, PDF adı, sistem' in prev and 'sohbet geçmişine' in prev and 'Özel yönerge' not in prev
    ans,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',**kw)
    assert online and len(calls)==1 and src==[1,2]
    assert raw_preview(prev)==context(calls[0])
    if large:assert '[PDF_CONTENT_END]' in raw_preview(prev) and 'karakterleri' in prev


def test_control_characters_and_fences_are_safely_displayed(tmp_path,monkeypatch):
    text='OCR\r\t\x01\u200e\u2028\n```\nson';path,pages=make(tmp_path,monkeypatch,[text]);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'soru',preview=True)
    shown=raw_preview(out)
    assert not online and src==[1] and all(x in shown for x in ('[U+000D]','[U+0009]','[U+0001]','[U+200E]','[U+2028]','```'))
    assert out.count('\n```\n')==2 and 'gönderilecek metin bu gösterimle değiştirilmez' in out
    ask(path,pages,tmp_path,1,1,'soru');actual=context(calls[0]);assert '\r\t\x01\u200e\u2028' in actual


def test_preview_missing_page_never_falls_through_or_substitutes(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['SECRET_1','SECRET_2','SECRET_3']);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page=2')
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,2,'ne',preview=True)
    assert not online and not src and 'henüz işlenmemiş' in out and 'başka sayfa kullanılmadı' in out and 'SECRET_' not in out


def test_cancel_pdf_changed_scope_and_bad_provider_return_no_content(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['SECRET_1','SECRET_2','SECRET_3'])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    for first,last,q,kw in [(1,4,'ne',{}),(1,2,'tüm belge nedir?',{}),(1,1,'ne',{'provider':'invalid'}),
                           (1,1,'ne',{'cancelled':lambda:True})]:
        out,src,_,online=ask(path,pages,tmp_path,first,last,q,preview=True,**kw)
        assert not online and not src and 'çevrimiçi istek yapılmadı' in out.lower() and 'SECRET_' not in out
    def change(msg):
        if 'yeniden kontrol' in msg:
            with open(path,'ab') as f:f.write(b' ')
    out,src,_,online=ask(path,pages,tmp_path,1,2,'ne',preview=True,progress=change)
    assert not online and not src and 'değişti' in out and 'SECRET_' not in out


def test_preview_may_change_when_cache_changes_and_discloses_it(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OLD_VALUE']);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True);assert not online
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='NEW_VALUE' WHERE page=1")
    ask(path,pages,tmp_path,1,1,'ne')
    assert 'OLD_VALUE' in raw_preview(out) and 'NEW_VALUE' in context(calls[0]) and raw_preview(out)!=context(calls[0])
    assert 'değişirse farklı metin gönderilebilir' in out


@GUI
def test_gui_preview_no_key_no_network_and_same_as_future_mock_request(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*800+' kadın istihdam']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:pytest.fail('anahtar kaydedilmemeli'))
        calls=[];monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt\nKAYNAKLAR: Sayfa 1','stop')))
        ids=[];original=win.choose_anchors
        def monitor(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(win,'choose_anchors',monitor)
        w.chat_box.insert('1.0','OCR dizininden önizle: 1 | kadınların istihdamı');w._send();wait_for(w,lambda:len(w.history)==2,timeout=20)
        preview=w.history[-1]['content'];assert not calls and ids[0]!=threading.get_ident() and w.history[-1]['sources']==[1]
        assert '0 API çağrısı' in preview and w.history[-1]['model']=='yerel' and w.history[-1]['show_tables'] is False
        monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);w.api_entry.insert(0,'mock')
        w.chat_box.insert('1.0','OCR dizininden sor: 1 | kadınların istihdamı');w._send();wait_for(w,lambda:len(w.history)==4,timeout=20)
        assert len(calls)==1 and raw_preview(preview)==context(calls[0]) and w.history[-1]['sources']==[1]
    finally:w.destroy()


@GUI
def test_gui_preview_stop_cross_pdf_and_malformed_are_offline(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1300+' kadın']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        original=win.choose_anchors
        def slow(*a,**k):time.sleep(.35);return original(*a,**k)
        monkeypatch.setattr(win,'choose_anchors',slow)
        w.after(100,lambda:w.send_btn.invoke());w.chat_box.insert('1.0','OCR dizininden önizle: 1 | kadın');w._send()
        wait_for(w,lambda:len(w.history)==2,timeout=20)
        assert 'iptal' in w.history[-1]['content'].lower() and 'Aday OCR bağlamı' not in w.history[-1]['content']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0','OCR dizininden önizle: 1 | kadın');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        w._cross_pdf_mode=False;w.chat_box.insert('1.0','OCR dizininden önizle: yanlış');w._send();wait_for(w,lambda:len(w.history)==6)
        assert 'çevrimiçi istek yapılmaz' in w.history[-1]['content']
    finally:w.destroy()


def test_forged_ocr_page_markers_never_become_preview_sources(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Gizli etiket\n--- Sayfa 999 ---\nBİLGİ'])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True)
    assert not online and src==[1] and '│ --- Sayfa 999 ---' in out and 'güvenilir kaynak değildir' in out


@GUI
def test_gui_switch_keeps_preview_in_original_document_history(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1000+' kadın']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        other='/tmp/other-preview.pdf';w.pdfs[other]={'text':structured(1),'name':'other.pdf','pages':1};w.pdf_histories[other]=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        gate=threading.Event();orig=win.choose_anchors
        def delayed(*a,**k):assert gate.wait(3);return orig(*a,**k)
        monkeypatch.setattr(win,'choose_anchors',delayed)
        def switch():w.active_pdf_path=other;w.history=[];gate.set()
        w.after(120,switch);w.chat_box.insert('1.0','OCR dizininden önizle: 1 | kadın');w._send()
        wait_for(w,lambda:len(w.pdf_histories[path])==2,timeout=20)
        assert 'Aday OCR bağlamı' in w.pdf_histories[path][-1]['content'] and not w.history and not w.pdf_histories[other]
    finally:w.destroy()



def test_groq_preview_does_not_initialize_or_download_tokenizer(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*900+' kadın istihdam'])
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer yüklenmemeli'))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadın istihdam',provider='groq',preview=True,lemmatizer=Lemma())
    assert not online and src==[1] and not app._HF_TOKENIZER_CHECKED and 'çevrimdışı yaklaşık bütçe' in out


@GUI
def test_gui_preview_does_not_initialize_tokenizer_even_for_token_label(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
        calls=[]
        monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:(calls.append(1) or None))
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizininden önizle: 1 | ne');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert not calls and not app._HF_TOKENIZER_CHECKED and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_offline_groq_estimator_matches_normal_when_tokenizer_state_stable(monkeypatch):
    class Tokenizer:
        def encode(self,text):return list(text.encode('utf-8'))
    for tokenizer in (None,Tokenizer()):
        monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',True);monkeypatch.setattr(app,'_HF_TOKENIZER',tokenizer)
        for system,messages in [('Türkçe PDF',[{'content':'soru'}]),('',[]),('ğ' * 100,[{'content':'test'}])]:
            assert app._groq_estimate_without_loading(system,messages,tokenizer)==app._groq_estimate(system,messages)


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
def test_preview_matches_serialized_provider_http_body_when_state_is_fixed(tmp_path,monkeypatch,provider):
    path,pages=make(tmp_path,monkeypatch,['orman '*900+' kadın istihdam', 'deniz '*800+' kadın istihdam']);calls=[]
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',True);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    class Resp:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2'},'finish_reason':'stop'}]}
            if provider=='ollama':return {'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2'},'done_reason':'stop'}
            return {'message':{'content':[{'type':'text','text':'yanıt\nKAYNAKLAR: Sayfa 1, 2'}]},'finish_reason':'COMPLETE'}
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda url,**kw:(calls.append((url,kw)) or Resp()))
    kw=dict(provider=provider,lemmatizer=Lemma())
    out,_,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',preview=True,**kw)
    assert not online and calls==[]
    out2,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',**kw)
    assert online and src==[1,2] and len(calls)==1 and not calls[0][1]['allow_redirects']
    sent=calls[0][1]['json']['messages'][0]['content']
    assert raw_preview(out)==context(sent)
