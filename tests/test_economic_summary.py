import pytest
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages, select_summary, scope_text
from pdfchat_local_actions import parse_local_action, execute_local_action


def test_page_validation_and_blank_page():
    text='--- Sayfa 1 ---\nBirinci metin.\f--- Sayfa 2 ---\n\f--- Sayfa 3 ---\nSon metin'
    assert physical_pages(text,3)==['Birinci metin.','','Son metin']
    with pytest.raises(ValueError): physical_pages(text.replace('Sayfa 2','Sayfa 4'),3)
    with pytest.raises(ValueError): physical_pages('öncesi '+text,3)
    with pytest.raises(ValueError): physical_pages('tek',2)


def test_local_selection_balances_sources_and_is_bounded():
    pages=[f'Sayfa {i} hakkında önemli ve özgün bir bilgi burada yer almaktadır. Bu bölümün başka bir farklı düşüncesi de bulunmaktadır.' for i in range(1,62)]
    pages[19]=''; pages[40]='[OCR hatası]'
    s=select_summary(pages,5000)
    assert s.entries and len(s.context)<=5000
    assert 1 in s.represented and 61 in s.represented
    assert s.empty==(20,41)
    assert len(s.represented)+len(s.omitted)+len(s.empty)==61
    assert 'tüm bilgi' in scope_text(s)


def test_real_bm25_index_can_be_used_and_no_index_fallback():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    pages=['Deniz canlılarının yaşam ortamı hakkında ayrıntılı bilgiler burada bulunmaktadır.',
           'Kira sözleşmesinin feshi ve süresi hakkında ayrıntılı bilgiler burada bulunmaktadır.']
    index=app.BM25PageIndex(app._lemmatizer)
    index.build('\f'.join(pages))
    selection=select_summary(pages,2000,'fesih kira sözleşmesi',index)
    assert selection.scoring.startswith('BM25')
    assert selection.represented==(1,2)
    assert select_summary(pages,2000).scoring=='yerel kelime sıklığı'


def test_local_summary_is_explicit_and_offline(monkeypatch):
    action=parse_local_action('yerel özet')
    assert action and action.kind=='extract_summary'
    monkeypatch.setattr(app.requests,'post', lambda *a,**k:pytest.fail('network'))
    text='--- Sayfa 1 ---\nBu bölümde belgenin ana konusuna ilişkin önemli açıklamalar yer almaktadır.'
    result=execute_local_action(action,text,1,app._physical_pdf_pages)
    assert '0 API çağrısı' in result.text and result.pages==(1,)


@pytest.mark.parametrize('provider,data,url',[
    ('ollama',{'message':{'content':'özet'},'done_reason':'stop'},'https://ollama.com/api/chat'),
    ('groq',{'choices':[{'message':{'content':'özet'},'finish_reason':'stop'}]},'https://api.groq.com/openai/v1/chat/completions'),
    ('cohere',{'message':{'content':[{'type':'text','text':'özet'}]},'finish_reason':'COMPLETE'},'https://api.cohere.com/v2/chat'),
])
def test_single_request_and_no_redirect(monkeypatch,provider,data,url):
    calls=[]
    class Response:
        status_code=200
        def json(self):return data
        def close(self):pass
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    monkeypatch.setattr(app.requests,'post',lambda u,**kw:(calls.append((u,kw)) or Response()))
    result=app._call_economic_summary_once(provider,'secret','test-model','seçilen metin','talimat',lambda:False)
    assert result[0]=='özet' and len(calls)==1 and calls[0][0]==url
    assert calls[0][1]['allow_redirects'] is False


def test_failure_and_cancel_never_retry(monkeypatch):
    calls=[]
    class Response:
        status_code=429
        def close(self):pass
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    monkeypatch.setattr(app.requests,'post',lambda *a,**kw:(calls.append(1) or Response()))
    with pytest.raises(RuntimeError):app._call_economic_summary_once('ollama','x','m','q','s',lambda:False)
    assert len(calls)==1
    with pytest.raises(RuntimeError):app._call_economic_summary_once('ollama','x','m','q','s',lambda:True)
    assert len(calls)==1


def test_spacy_sentence_boundaries_and_number_sensitive_deduplication():
    import spacy
    nlp=spacy.blank('xx'); nlp.add_pipe('sentencizer')
    pages=['Sözleşme süresi 12 aydır ve bu süre sözleşmede açıkça belirtilmiştir.',
           'Sözleşme süresi 24 aydır ve bu süre sözleşmede açıkça belirtilmiştir.']
    s=select_summary(pages,2000,spacy_nlp=nlp)
    assert s.represented==(1,2)
    assert 'spaCy' in s.scoring


def test_failed_spacy_sentence_pipeline_falls_back():
    class Bad:
        def __call__(self,_): raise RuntimeError('missing')
    s=select_summary(['Burada uzun bir cümle bulunmaktadır. Belgenin başlıca bilgileri de burada açıklanmaktadır.'],1500,spacy_nlp=Bad())
    assert s.entries and 'spaCy' not in s.scoring


def test_cancel_during_rate_limit_prevents_post(monkeypatch):
    cancelled=[False]; calls=[]
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p:cancelled.__setitem__(0,True))
    monkeypatch.setattr(app.requests, 'post', lambda *a,**k:calls.append(1))
    with pytest.raises(RuntimeError):
        app._call_economic_summary_once('ollama','secret','m','q','s',lambda:cancelled[0])
    assert not calls


def test_utf8_preflight_refuses_oversize_without_http(monkeypatch):
    calls=[]
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:calls.append(1))
    with pytest.raises(ValueError):
        app._call_economic_summary_once('ollama','x','m','ş'*2000,'s',lambda:False,max_tokens=500,context_limit=2048)
    assert calls==[]


def test_summary_request_rate_slots_at_least_six_seconds(monkeypatch):
    clock=[100.0]; sent=[]
    monkeypatch.setattr(app.time,'time',lambda:clock[0])
    monkeypatch.setattr(app.time,'sleep',lambda sec:clock.__setitem__(0,clock[0]+sec))
    monkeypatch.setitem(app._last_api_call_times,'ollama',0.0)
    class Response:
        status_code=200
        def json(self):return {'message':{'content':'özet'},'done_reason':'stop'}
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:(sent.append(clock[0]) or Response()))
    for _ in range(3):
        app._call_economic_summary_once('ollama','x','m','metin','system',lambda:False,max_tokens=500,context_limit=8192)
    assert len(sent)==3 and all(b-a>=6 for a,b in zip(sent,sent[1:]))


def test_token_usage_collected_only_when_provider_reports_it(monkeypatch):
    class Response:
        status_code=200
        def json(self):return {'message':{'content':'cevap'},'done_reason':'stop','prompt_eval_count':120,'eval_count':30}
        def close(self):pass
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:Response())
    usage=[]
    app._call_economic_summary_once('ollama','x','m','q','s',lambda:False,usage_collector=usage)
    assert usage==[(120,30)]


def test_empty_content_with_length_reason_is_not_hidden(monkeypatch):
    class Response:
        status_code=200
        def json(self):return {'message':{'content':'','thinking':'...'},'done_reason':'length'}
        def close(self):pass
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda p:None)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:Response())
    assert app._call_economic_summary_once('ollama','x','m','q','s',lambda:False)==('', 'length')


def test_long_realistic_sentences_do_not_exhaust_summary_on_early_pages():
    # Budget cannot fit all slots: earlier implementation spent it before the midpoint.
    pages=[f'Sayfa {i} konusu hakkında önemli ve bilimsel ayrıntılar bulunmaktadır. '
           + ('Anlamlı düşünceler ve gözlemler belirli bir düzen içinde açıklanıyor, '*5)
           + f'özgün bilgi {i} burada yer alır.' for i in range(1,62)]
    s=select_summary(pages,2000)
    assert min(s.represented)<=5 and max(s.represented)>=57
    assert any(25<=p<=37 for p in s.represented)
    assert len(s.context)<=2000


def local_summary_sample():
    return ('--- Sayfa 1 ---\nBu birinci belgede çalışmanın amacı ve dayandığı bilgiler ayrıntılı olarak anlatılmaktadır.\f'
            '--- Sayfa 2 ---\nİkinci sayfada çalışmanın sonuçlarına ve pratik uygulamalarına yer verilmektedir.')


@pytest.mark.parametrize('event',['snapshot','cancel'])
@pytest.mark.parametrize('phase',['before','frequency','scoring'])
def test_local_summary_snapshot_cancel_discards_all(event,phase):
    changed=[phase=='before'];calls=[]
    def progress(message):
        if phase=='frequency' and 'sözcük sıklığı' in message and 'sayfa 2/' in message:changed[0]=True
        if phase=='scoring' and 'cümle seçimi' in message and 'sayfa 2/' in message:changed[0]=True
    r=execute_local_action(parse_local_action('yerel özet'),local_summary_sample(),2,app._physical_pdf_pages,
        nlp_factory=lambda:(calls.append(1) or None),progress=progress,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not r.pages and 'birinci belgede' not in r.text and 'İkinci sayfada' not in r.text
    assert ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)
    if phase=='before':assert not calls


def test_summary_snapshot_exception_before_model_initialization():
    r=execute_local_action(parse_local_action('yerel özet'),local_summary_sample(),2,app._physical_pdf_pages,
        snapshot_current=lambda:1/0,nlp_factory=lambda:pytest.fail('spaCy açılmamalı'))
    assert 'yeniden açın' in r.text and not r.pages


def test_summary_many_tokens_cooperative_inside_single_page():
    import pdfchat_extract_summary as es
    checks=[]
    def check():
        checks.append(1)
        if len(checks)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):es._tokens('kelime '*2000,check=check)
    assert len(checks)==2


@pytest.mark.parametrize('event',['snapshot','cancel'])
@pytest.mark.parametrize('component',['nlp_factory','bm25','spacy'])
def test_local_summary_checks_after_slow_components(event,component):
    changed=[False];text=local_summary_sample()
    class Index:
        def get_top_chunks(self,*a,**k):
            if component=='bm25':changed[0]=True
            return []
    class NLP:
        def __call__(self,p):
            if component=='spacy':changed[0]=True
            class Doc:sents=[]
            return Doc()
    def factory():
        if component=='nlp_factory':changed[0]=True
        return NLP() if component=='spacy' else None
    r=execute_local_action(parse_local_action('yerel özet'),text,2,app._physical_pdf_pages,bm25_index=Index(),nlp_factory=factory,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not r.pages and 'birinci belgede' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_local_summary_drops_change_during_format(monkeypatch,event):
    import pdfchat_extract_summary as es
    flag=[False];old=es.scope_text
    def formatted(*a,**k):result=old(*a,**k);flag[0]=True;return result
    monkeypatch.setattr(es,'scope_text',formatted)
    r=execute_local_action(parse_local_action('yerel özet'),local_summary_sample(),2,app._physical_pdf_pages,
        cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert flag[0] and not r.pages and 'birinci belgede' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


def test_local_summary_does_not_read_disk_or_start_ocr(monkeypatch):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    monkeypatch.setattr(fitz,'open',lambda *a,**k:pytest.fail('disk PDF okunmamalı'))
    monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('disk hash'))
    monkeypatch.setattr(oc,'compare_loaded_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    r=execute_local_action(parse_local_action('yerel özet'),local_summary_sample(),2,app._physical_pdf_pages,pdf_path='/not-present.pdf',loaded_pdf_sha256='not-checked')
    assert r.pages==(1,2) and 'birinci belgede' in r.text and 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text


@pytest.mark.parametrize('state',['normal','record_changed','hash_changed'])
def test_gui_local_summary_snapshot(monkeypatch,state):
    import os,pdfchat_extract_summary as es
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-no-disk.pdf'
    try:
        w.pdfs[path]={'text':local_summary_sample(),'name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));monkeypatch.setattr(app,'_get_spacy_nlp',lambda:None);old=es.scope_text
        if state!='normal':
            def changed(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):
                    if state=='record_changed':w.pdfs[path]={**w.pdfs[path]}
                    else:w.pdfs[path]['loaded_pdf_sha256']='1'*64
                return value
            monkeypatch.setattr(es,'scope_text',changed)
        w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert 'birinci belgede' in out and w.history[-1]['sources']==[1,2] and 'disk PDF' in out
        else:assert 'yeniden açın' in out and 'birinci belgede' not in out and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_local_summary_record_changed_at_boundaries(monkeypatch,phase):
    import os,pdfchat_extract_summary as es
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-no-disk.pdf'
    try:
        w.pdfs[path]={'text':local_summary_sample(),'name':'test.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=w._record_user_message_for_send if phase=='before_worker' else app.execute_local_action
        def changed(*a,**k):
            value=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return value
        if phase=='before_worker':
            monkeypatch.setattr(w,'_record_user_message_for_send',changed);monkeypatch.setattr(es,'select_summary',lambda *a,**k:pytest.fail('tarama'))
        else:monkeypatch.setattr(app,'execute_local_action',changed)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));monkeypatch.setattr(app,'_get_spacy_nlp',lambda:None)
        w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'birinci belgede' not in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_local_summary_stop_during_spacy(monkeypatch):
    import os,time
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-no-disk.pdf';started=[];stopped=[]
    class NLP:
        def __call__(self,p):
            started.append(1);time.sleep(.4)
            class Doc:sents=[]
            return Doc()
    try:
        w.pdfs[path]={'text':local_summary_sample(),'name':'test.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_get_spacy_nlp',lambda:NLP());monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop():
            if started:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert started and stopped and 'durduruldu' in w.history[-1]['content'] and 'birinci belgede' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_summary_checked_and_unchecked_token_and_selection_equivalence():
    import pdfchat_extract_summary as es
    pages=['İSTANBUL IŞIK 2026, kedi! Cümlenin devamında çeşitli sözcükler yazılarak bilgi verilmektedir.',
           'İkinci sayfadaki metin ayrı bir konuda yeterli ölçüde farklı bilgiler barındırıyor.']
    assert es._tokens(pages[0])==es._tokens(pages[0],check=lambda:None)
    assert es.select_summary(pages,1200)==es.select_summary(pages,1200,check=lambda:None)


@pytest.mark.parametrize('component',['bm25','spacy'])
def test_summary_exception_from_component_does_not_swallow_cancellation(component):
    changed=[False]
    class Index:
        def get_top_chunks(self,*a,**k):
            if component=='bm25':changed[0]=True;raise RuntimeError('index')
            return []
    class NLP:
        def __call__(self,*a):
            if component=='spacy':changed[0]=True;raise RuntimeError('pipeline')
    r=execute_local_action(parse_local_action('yerel özet'),local_summary_sample(),2,app._physical_pdf_pages,
        bm25_index=Index(),nlp_factory=lambda:NLP() if component=='spacy' else None,cancelled=lambda:changed[0])
    assert changed[0] and not r.pages and 'durduruldu' in r.text and 'birinci belgede' not in r.text


@pytest.mark.parametrize('state',['bound','unbound','wrong_text','wrong_record_id','wrong_bound_index','unready','no_index','copied_record',
                                  'index_replaced_during_bm25','binding_changed_during_bm25','readiness_lost_during_bm25',
                                  'index_replaced_before_worker','index_replaced_before_delivery','index_replaced_after_executor','no_index_becomes_ready'])
def test_gui_summary_bm25_binding_and_snapshot(monkeypatch,state):
    import os,pdfchat_extract_summary as es
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-bm25-no-disk.pdf';calls=[];text=local_summary_sample()
    class Index:
        is_ready=True
        def get_top_chunks(self,*a,**kw):
            calls.append(1)
            with app.lock_mgr.acquire('pdf'):
                if state=='index_replaced_during_bm25':w.pdfs[path]['bm25_index']=Index()
                elif state=='binding_changed_during_bm25':w.pdfs[path]['_bm25_bound_text']='BAŞKA'
                elif state=='readiness_lost_during_bm25':self.is_ready=False
            return [(0,0,1.,'Bu birinci belgede çalışmanın amacı ve dayandığı bilgiler ayrıntılı olarak anlatılmaktadır.')]
    index=Index()
    try:
        record={'text':text,'name':'x.pdf','pages':2,'loaded_pdf_sha256':'0'*64,'bm25_index':index,
                '_bm25_bound_index':index,'_bm25_bound_text':text}
        record['_bm25_bound_record_id']=id(record)
        if state=='unbound':record.pop('_bm25_bound_index')
        if state=='wrong_text':record['_bm25_bound_text']='eski'
        if state=='wrong_record_id':record['_bm25_bound_record_id']=-1
        if state=='wrong_bound_index':record['_bm25_bound_index']=Index()
        if state=='unready':index.is_ready=False
        if state in ('no_index','no_index_becomes_ready'):record['bm25_index']=None
        if state=='copied_record':record={**record}
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_get_spacy_nlp',lambda:None);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        if state=='index_replaced_before_worker':
            old=w._record_user_message_for_send
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]['bm25_index']=Index()
                return result
            monkeypatch.setattr(w,'_record_user_message_for_send',changed)
        if state=='index_replaced_before_delivery':
            old=es.scope_text
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]['bm25_index']=Index()
                return result
            monkeypatch.setattr(es,'scope_text',changed)
        if state=='index_replaced_after_executor':
            old=app.execute_local_action
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]['bm25_index']=Index()
                return result
            monkeypatch.setattr(app,'execute_local_action',changed)
        if state=='no_index_becomes_ready':
            old=es.select_summary
            def changed(*a,**kw):
                with app.lock_mgr.acquire('pdf'):
                    r=w.pdfs[path];new=Index();r['bm25_index']=new;r['_bm25_bound_index']=new;r['_bm25_bound_text']=text;r['_bm25_bound_record_id']=id(r)
                return old(*a,**kw)
            monkeypatch.setattr(es,'select_summary',changed)
        w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        r=w.history[-1];out=r['content']
        if state=='bound':assert calls and r['sources']==[1,2] and 'yöntem: BM25' in out and 'tablo aday' in out
        elif state in ('unbound','wrong_text','wrong_record_id','wrong_bound_index','unready','no_index','copied_record','no_index_becomes_ready'):
            assert not calls and r['sources']==[1,2] and 'birinci belgede' in out and 'BM25 kullanılmadı' in out and 'yöntem: yerel kelime sıklığı' in out
        else:
            assert (not calls if state=='index_replaced_before_worker' else bool(calls))
            assert not r['sources'] and 'birinci belgede' not in out and 'BM25 indeksi değişti' in out and 'çevrimiçi istek yapılmadı' in out.lower()
    finally:w.destroy()


def test_gui_summary_unbound_index_fallback_preserves_spacy(monkeypatch):
    import os
    from types import SimpleNamespace
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-fallback.pdf';seen=[]
    class Index:
        is_ready=True
        def get_top_chunks(self,*a,**k):pytest.fail('unbound BM25')
    def nlp(page):
        seen.append(1);return SimpleNamespace(sents=[SimpleNamespace(text=page)])
    try:
        w.pdfs[path]={'text':local_summary_sample(),'name':'test.pdf','pages':2,'bm25_index':Index()}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_get_spacy_nlp',lambda:nlp);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert len(seen)==2 and w.history[-1]['sources']==[1,2] and 'BM25 kullanılmadı' in w.history[-1]['content'] and 'spaCy cümleleri' in w.history[-1]['content']
    finally:w.destroy()


def test_gui_summary_bound_index_scoring_exception_uses_explicit_fallback(monkeypatch):
    import os
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/summary-index-failure.pdf';text=local_summary_sample()
    class Index:
        is_ready=True
        def get_top_chunks(self,*a,**k):raise RuntimeError('scoring error')
    try:
        idx=Index();r={'text':text,'name':'test.pdf','pages':2,'bm25_index':idx,'_bm25_bound_index':idx,'_bm25_bound_text':text}
        r['_bm25_bound_record_id']=id(r);w.pdfs[path]=r;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_get_spacy_nlp',lambda:None);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0','yerel özet');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert w.history[-1]['sources']==[1,2] and 'yöntem: yerel kelime sıklığı' in out and 'BM25 indeksine başvuruldu' in out and 'sıralama başarısızsa' in out
    finally:w.destroy()
