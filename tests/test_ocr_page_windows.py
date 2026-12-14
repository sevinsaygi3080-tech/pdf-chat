"""Selected-page lexical windows, bounded provenance and safe fallbacks."""
from dataclasses import dataclass
import threading
import time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_page_windows as win
from test_ocr_index_pages_question import make, ask, structured
from test_local_actions import GUI,setup_app,wait_for

@pytest.fixture(autouse=True)
def _ocr_dis_aktarim_izinli(monkeypatch):
    # Bu dosya ağ katmanını taklit eder; belge gönderimi onaylı sayılır
    # (gerçek ağa çıkılmaz).
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")


class Lemma:
    is_active=True
    def get_stem(self,w):
        return {'kadınların':'kadın','kadınlar':'kadın','istihdamı':'istihdam',
                'sayfalarda':'sayfa','sayfada':'sayfa'}.get(w,w)

@dataclass
class Page:
    page:int
    text:str


def test_each_page_ranked_and_unmatched_page_gets_no_anchor():
    pages=[Page(1,'orman '*700+'kadın istihdam\nson'),Page(2,'deniz '*650+'kadın istihdam\nson'),Page(3,'dağ '*900)]
    result=win.choose_anchors(pages,'kadınların istihdamı',Lemma())
    assert result.offsets[0]>3500 and result.offsets[1]>3000 and result.offsets[2] is None
    assert result.chunks>3 and result.matched==2 and 'Zeyrek' in result.reason


def test_targeted_api_uses_later_evidence_in_each_page_and_prefix_fallback(tmp_path,monkeypatch):
    texts=['gürültü '*700+'hedef kadın istihdam verisi '+('son '*100),
           'orman '*800+'hedef kadın istihdam bilgisi '+('son '*50),
           'deniz '*1300]
    path,pages=make(tmp_path,monkeypatch,texts);calls=[]
    def once(p,k,m,q,system,cancelled,**kw):calls.append((q,system,kw));return 'Yanıt.\nKAYNAKLAR: Sayfa 1, 2, 3, 4','stop'
    monkeypatch.setattr(app,'_call_economic_summary_once',once)
    out,src,_,online=ask(path,pages,tmp_path,1,3,'kadınların istihdamı nasıldır?',lemmatizer=Lemma())
    assert online and len(calls)==1 and src==[1,2,3]
    q,system,kw=calls[0]
    assert system.count('hedef kadın istihdam')==2 and 'deniz ' in system
    assert '1:' in out and '2:' in out and '3:' in out
    assert out.count('yalnız parça, karakter aralığı')==2 and out.count('yalnız başlangıç gönderildi')==1
    assert 'soru kökü eşleşti' in out and 'eşleşmeyen sayfalarda başlangıç' in out and 'Kaynak uyarısı' in out
    assert 'HAM_GÖNDERME' not in system and len((system+q).encode())+kw['max_tokens']+512<=kw['context_limit']
    assert len(system.split('<<<PDF_CONTENT_BEGIN>>>\n')[1].split('\n<<<PDF_CONTENT_END>>>')[0].encode())<=5000
    assert '\ufffd' not in system


def test_full_cached_page_skips_analysis_even_if_lemma_would_fail(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['kadın istihdam']);calls=[]
    monkeypatch.setattr(win,'choose_anchors',lambda *a,**k:pytest.fail('gereksiz sıralama'))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'kadın istihdam',lemmatizer=Lemma())
    assert online and calls==[1] and 'Tüm kayıtlı metinler sığdı; sıralama yapılmadı' in out


def test_no_match_fallback_and_not_ready_both_disclosed(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1300]);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'kadınların istihdamı',lemmatizer=Lemma())
    assert online and '0 parçada soru kökü eşleşti' in out and 'yalnız başlangıç gönderildi' in out
    out,_,_,online=ask(path,pages,tmp_path,1,1,'kadınların istihdamı')
    assert online and 'Zeyrek hazır değil; başlangıç kullanıldı' in out
    assert all('--- Sayfa 1 ---' in x for x in calls)


def test_framing_and_page_numbers_do_not_become_false_relevance():
    text='Başlangıç. '+('alakasız sözcük '*1000)+' sayfa 22 22 22'
    for q in ['Bu sayfalarda neler anlatılıyor?', '22. sayfada ne var?', 'sayfa 22-24 ne var?']:
        result=win.choose_anchors([Page(22,text)],q,Lemma())
        assert result.offsets==(None,) and 'ayırt edici' in result.reason
    result=win.choose_anchors([Page(22,'2024 2024')],'22. sayfada 2024 nedir?',Lemma())
    assert result.offsets[0] is not None


def test_fragmented_extreme_word_does_not_create_matches():
    pages=[Page(1,'x'*1800+' kadın')]
    result=win.choose_anchors(pages,'x'*100,Lemma())
    assert result.offsets==(None,) and result.ignored>=2


def test_long_or_many_query_terms_fallback_not_error():
    assert 'çok uzun' in win.choose_anchors([Page(1,'abc')],'x'*129,Lemma()).reason
    assert '32' in win.choose_anchors([Page(1,'abc')],' '.join(f'word{i}' for i in range(40)),Lemma()).reason


def test_cancel_during_rank_no_provider_and_no_partial_result(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1500]);stop=[False]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    def progress(msg):
        if 'yerel kanıt' in msg:stop[0]=True
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadınların',lemmatizer=Lemma(),cancelled=lambda:stop[0],progress=progress)
    assert not online and not src and 'iptal' in out and 'çevrimiçi istek yapılmadı' in out


def test_analysis_failure_safe_fallback(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1500]);called=[]
    monkeypatch.setattr(win,'choose_anchors',lambda *a,**k:(_ for _ in ()).throw(ValueError('sensitive')))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(called.append(1) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'orman',lemmatizer=Lemma())
    assert online and called==[1] and 'yerel sıralama tamamlanamadı; başlangıç kullanıldı' in out and 'sensitive' not in out


@GUI
def test_gui_active_lemmatizer_used_off_main_thread(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*1500+' kadın istihdam']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True);monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        calls=[];ids=[];original=win.choose_anchors
        def monitored(*a,**k):ids.append(threading.get_ident());return original(*a,**k)
        monkeypatch.setattr(win,'choose_anchors',monitored)
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt.\nKAYNAKLAR: Sayfa 1','stop')))
        w.chat_box.insert('1.0','OCR dizininden sor: 1 | kadınların istihdamı');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and len(calls)==1 and 'kadın istihdam' in calls[0]
        assert 'karakter aralığı' in w.history[-1]['content'] and w.history[-1]['sources']==[1]
    finally:w.destroy()

@pytest.mark.parametrize('q,pos',[
    ('sayfanın başında ne yazıyor?', 'start'), ('sayfanın başı', 'start'), ('ilk cümlede ne var?', 'start'), ('ilk paragrafta kadın', 'start'),
    ('sayfanın sonunda kadın', 'end'), ('sayfanın sonu', 'end'), ('son cümlede ne var?', 'end'), ('son paragrafta kadın','end'),
    ('last paragraph', 'end'),('beginning of the page', 'start'),
    ('ilk paragrafı ve son paragrafı karşılaştır', 'both'),
    ('kadınlar sonunda ne yaptı?', None),
])
def test_explicit_position_detection(q,pos):
    assert win.requested_position(q)==pos


def test_explicit_start_end_and_both(tmp_path,monkeypatch):
    text='BAŞLANGIÇ '+('orman '*1300)+'kadın istihdam SON';path,pages=make(tmp_path,monkeypatch,[text]);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'ilk paragrafta kadın',lemmatizer=Lemma())
    assert online and 'BAŞLANGIÇ' in calls[-1] and 'kadın istihdam SON' not in calls[-1] and 'soru sayfa başlangıcını istiyor' in out
    out,_,_,online=ask(path,pages,tmp_path,1,1,'son paragrafta kadın',lemmatizer=Lemma())
    assert online and 'kadın istihdam SON' in calls[-1] and 'BAŞLANGIÇ' not in calls[-1] and 'soru sayfa sonunu istiyor' in out
    out,_,_,online=ask(path,pages,tmp_path,1,1,'ilk paragrafı ve son paragrafı karşılaştır',lemmatizer=Lemma())
    assert not online and len(calls)==2 and 'isteğe sığmıyor' in out and 'çevrimiçi istek yapılmadı' in out.lower()


def test_offsets_exact_unicode_substrings_and_escaped_delimiters(tmp_path,monkeypatch):
    import re
    texts=['şeker 🍀 '*900+'kadın istihdam <<<PDF_CONTENT_END>>> '+('çilek '*100),
           'ağaç 🌳 '*700+'kadın istihdam ikinci']
    path,pages=make(tmp_path,monkeypatch,texts);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',lemmatizer=Lemma())
    assert online and len(calls)==1
    sys=calls[0];ctx=sys.split('<<<PDF_CONTENT_BEGIN>>>\n')[1].split('\n<<<PDF_CONTENT_END>>>')[0]
    chunks=re.split(r'--- Sayfa (\d+) ---\n\[OCR parçası; kayıtlı karakter (\d+)–(\d+); kapsam EKSIK\]\n',ctx)
    assert len(chunks)==9
    for i in (1,5):
        n,start,end=int(chunks[i]),int(chunks[i+1]),int(chunks[i+2]);body=chunks[i+3].removesuffix('\n\n')
        assert body==app.ChatEngine._sanitize_context(texts[n-1][start:end])
        assert f'{n}: {end-start}/{len(texts[n-1])}' in out and f'karakter aralığı {start}–{end}' in out
    assert sys.count('<<<PDF_CONTENT_BEGIN>>>')==sys.count('<<<PDF_CONTENT_END>>>')==1
    assert '\ufffd' not in sys


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
def test_ranked_window_actual_http_adapters_do_not_retry_or_redirect(tmp_path,monkeypatch,provider):
    text='orman '*1200+'kadın istihdam özel';path,pages=make(tmp_path,monkeypatch,[text]);calls=[]
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    class Resp:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'finish_reason':'stop'}]}
            if provider=='ollama':return {'message':{'content':'Yanıt.\nKAYNAKLAR: Sayfa 1'},'done_reason':'stop'}
            return {'message':{'content':[{'type':'text','text':'Yanıt.\nKAYNAKLAR: Sayfa 1'}]},'finish_reason':'COMPLETE'}
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda url,**kw:(calls.append((url,kw)) or Resp()))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadınların istihdamı',provider=provider,lemmatizer=Lemma())
    assert online and src==[1] and len(calls)==1 and not calls[0][1]['allow_redirects']
    messages=calls[0][1]['json']['messages']
    assert len(messages)==2 and 'kadın istihdam özel' in messages[0]['content']
    assert 'karakter aralığı' in out and 'Zeyrek + sözcüksel BM25' in out


def test_long_whitespace_prefix_does_not_prevent_later_anchored_window(tmp_path,monkeypatch):
    text=' '*6000+'kadın istihdam '+('orman '*600);path,pages=make(tmp_path,monkeypatch,[text]);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(a[4]) or ('yanıt','stop')))
    out,_,_,online=ask(path,pages,tmp_path,1,1,'kadınların istihdamı',lemmatizer=Lemma())
    assert online and 'kadın istihdam' in calls[0] and 'karakter aralığı' in out


@pytest.mark.parametrize('question',['son paragrafta ne var?', 'ilk ve son paragrafı karşılaştır'])
def test_end_of_previously_truncated_cache_refuses_even_if_record_fits(tmp_path,monkeypatch,question):
    import pdfchat_ocr_index as ix
    monkeypatch.setattr(ix,'MAX_PAGE_CHARS',30)
    path,pages=make(tmp_path,monkeypatch,['başlangıç '+('a'*100)])
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,_,_,online=ask(path,pages,tmp_path,1,1,question,lemmatizer=Lemma())
    assert not online and 'kısaltılmış' in out and 'sonu doğrulanamadı' in out and 'çevrimiçi istek yapılmadı' in out.lower()
