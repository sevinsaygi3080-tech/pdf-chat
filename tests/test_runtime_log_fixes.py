"""Regressions for cache corruption, provider packaging, and model errors."""
import json
import os
import time
from pathlib import Path

import httpx
import numpy as np
import pytest
import cohere
import fitz
import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app


def document():
    weird = 'Türkçe "alıntı" \\dirname\\foo \n\r\t\b\f\x00\x1f\x7f 😀'
    return aux.Document(source_pdf='C:\\Belgeler\\"kitap".pdf', total_pages=2,
        pdf_hash='cachekey', created_at='2026-11-04T00:00:00', elements=[
            aux.DocumentElement(type='paragraph', page=1, text=weird, index=0),
            aux.DocumentElement(type='paragraph', page=1, text='null', index=1),
            aux.DocumentElement(type='table', page=2, headers=['null', 'a\\b', '"baş"'],
                rows=[['null', weird, 'çizgi\nsatır']], index=2),
            aux.DocumentElement(type='list', page=2, items=['null', 'x\\y', weird], index=3),
        ])


def test_all_fields_round_trip_and_null_is_literal(tmp_path):
    doc=document()
    path=aux.save_document_cache(doc, str(tmp_path))
    assert path and aux.load_document_cache(doc.pdf_hash, str(tmp_path)) == doc
    import tomllib
    assert tomllib.loads(Path(path).read_text('utf8'))['elements'][1]['text'] == 'null'


def test_empty_document_round_trip(tmp_path):
    doc=aux.Document(source_pdf='x', total_pages=0, pdf_hash='empty', elements=[])
    assert aux.save_document_cache(doc,str(tmp_path))
    assert aux.load_document_cache('empty',str(tmp_path)) == doc


def test_no_manual_invalid_fallback(tmp_path, monkeypatch):
    doc=document()
    monkeypatch.setattr(aux, 'TOML_AVAILABLE', False)
    monkeypatch.setattr(aux, 'RTOML_AVAILABLE', False)
    assert aux.save_document_cache(doc,str(tmp_path)) is None
    assert list(tmp_path.iterdir()) == []


def test_valid_but_lossy_serializer_never_replaces_existing_cache(tmp_path,monkeypatch):
    doc=document(); path=tmp_path/'cachekey.toml'; path.write_text('previous contents')
    monkeypatch.setattr(aux,'document_to_toml',lambda doc: 'source_pdf = "other"\n')
    assert aux.save_document_cache(doc,str(tmp_path)) is None
    assert path.read_text() == 'previous contents' and list(tmp_path.iterdir()) == [path]


def test_atomic_replace_failure_preserves_existing_and_cleans_temp(tmp_path, monkeypatch):
    doc=document(); path=tmp_path/'cachekey.toml'; path.write_text('previous contents')
    def fail(*args): raise OSError('mock replace failure')
    monkeypatch.setattr(aux.os,'replace',fail)
    assert aux.save_document_cache(doc,str(tmp_path)) is None
    assert path.read_text() == 'previous contents' and list(tmp_path.iterdir()) == [path]


def test_legacy_broken_cache_rebuilds_and_remains_readable(tmp_path):
    doc=document(); path=tmp_path/'cachekey.toml'
    path.write_text('source_pdf = "x"\npdf_hash = "cachekey"\n[[elements]]\ntype = "paragraph"\ntext = "bad\\dir"\n')
    assert aux.load_document_cache('cachekey',str(tmp_path)) is None
    assert aux.save_document_cache(doc,str(tmp_path)) == str(path)
    assert aux.load_document_cache('cachekey',str(tmp_path)) == doc


def test_legacy_null_sentinel_only_in_non_string_fields(tmp_path):
    (tmp_path/'key.toml').write_text('''source_pdf = "null"\npdf_hash = "key"\n[[elements]]\ntype = "paragraph"\ntext = "null"\nlevel = "null"\nheaders = "null"\nrows = "null"\nitems = "null"\n''')
    doc=aux.load_document_cache('key',str(tmp_path))
    assert doc.source_pdf == 'null' and doc.elements[0].text == 'null'
    assert doc.elements[0].headers is None and doc.elements[0].level is None


def test_cache_wrong_identity_not_accepted(tmp_path):
    doc=document(); aux.save_document_cache(doc,str(tmp_path))
    (tmp_path/'wrong.toml').write_bytes((tmp_path/'cachekey.toml').read_bytes())
    assert aux.load_document_cache('wrong',str(tmp_path)) is None


def test_real_pdf_parse_cache_and_legacy_recovery(tmp_path,monkeypatch):
    pdf=tmp_path/'backslash.pdf'
    with fitz.open() as d:
        for i in range(3):
            page=d.new_page(); page.insert_text((72,72), f'Page {i+1}: C:\\directory\\file "+quoted" data.')
        d.save(pdf)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path/'data'))
    raw,pages=aux.read_pdf_cached(str(pdf)); assert pages==3
    import hashlib, os
    st=pdf.stat(); old_key=hashlib.md5(f'{pdf}:{st.st_mtime}:{st.st_size}'.encode()).hexdigest()
    from pdfchat_extraction_audit import _hash_pdf
    _,digest=_hash_pdf(str(pdf),lambda:False)
    key='sha256-'+hashlib.sha256(os.fsencode(str(pdf))+b'\0'+digest).hexdigest()
    cache=Path(app.DATA_DIR)/'cache/documents'/f'{key}.toml'
    cache.parent.mkdir(parents=True)
    cache.write_text('source_pdf = "x\\bad"\n')
    legacy=cache.parent/f'{old_key}.toml';legacy.write_text('eski önbellek korunur')
    calls=[]; original=aux.parse_pdf_with_font_info
    def parse(*a, **k): calls.append(1); return original(*a, **k)
    monkeypatch.setattr(aux,'parse_pdf_with_font_info',parse)
    first=app.App._prepare_structured_pdf_text(str(pdf),raw,pages)
    second=app.App._prepare_structured_pdf_text(str(pdf),raw,pages)
    assert len(calls)==1 and first==second
    doc=aux.load_document_cache(key,str(cache.parent))
    assert doc and doc.total_pages == 3 and 'C:\\directory\\file' in doc.to_markdown()
    assert legacy.read_text()=='eski önbellek korunur' 
    assert len(app._summary_physical_pages(second, pages)) == 3


@pytest.mark.parametrize('status,message,code,expected',[
    (404, "The model `x` does not exist or you do not have access to it.", 'model_not_found', 'MODEL_NOT_FOUND'),
    (400, 'The model has been decommissioned', 'model_decommissioned', 'MODEL_NOT_FOUND'),
    (404, 'Not Found', '', 'HTTP_NOT_FOUND'),
    (401, 'Unauthorized', '', 'AUTH_FAILED'),
    (403, 'Forbidden', '', 'AUTH_FAILED'),
])
def test_groq_error_classification(status,message,code,expected):
    class R:
        status_code=status
        headers={}
        def json(self): return {'error':{'message':message,'code':code}}
    with pytest.raises(app.APIError) as e: app._raise_groq_http_error(R())
    assert e.value.code == expected
    user=app.ChatEngine('groq','test','model').format_user_error(e.value)
    if status==403: assert 'izin' in user and 'geçersiz' not in user
    if status==404 and not code: assert 'uç noktası' in user


def test_real_cohere_client_v2_sse_with_mock_transport(monkeypatch):
    requests=[]
    def handler(request):
        requests.append(request)
        assert request.method=='POST' and request.url.path=='/v2/chat'
        payload=json.loads(request.content)
        assert payload['model']=='test-model' and payload['stream'] is True
        assert payload['messages'][-1]['content']=='soru'
        sse=('event: content-delta\ndata: {"type":"content-delta","index":0,"delta":{"message":{"content":{"text":"Yanıt"}}}}\n\n'
             'event: message-end\ndata: {"type":"message-end","delta":{"finish_reason":"COMPLETE"}}\n\n')
        return httpx.Response(200,headers={'content-type':'text/event-stream'},text=sse)
    http_client=httpx.Client(transport=httpx.MockTransport(handler))
    client=cohere.ClientV2(api_key='mock-key',httpx_client=http_client)
    monkeypatch.setattr(app,'_get_cohere_client',lambda key:client)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda provider:None)
    monkeypatch.setattr(app,'_check_cohere_token_budget',lambda *args:64)
    tokens=[]; completed=[]
    app.call_cohere_streaming('mock-key','test-model',[{'role':'user','content':'soru'}],
                              'system',tokens.append,completed.append)
    assert tokens==['Yanıt'] and completed==['Yanıt'] and len(requests)==1
    assert app._pop_last_finish_reason() == 'COMPLETE'
    http_client.close()


def test_semantic_page_intent_requires_page_cue(monkeypatch):
    resolver=aux.SemanticIntentResolver()
    monkeypatch.setattr(resolver,'_ensure_loaded',lambda: True)
    resolver._model=type('Embed',(),{'embed':lambda self,qs:iter([[1.,0.]])})()
    resolver._template_embeddings=np.array([[1.,0.], [.8,.6]])
    resolver._template_labels=[('page_write',1.0),('general_search',1.0)]
    assert resolver.resolve('merhaba')[0][0]=='general_search'
    assert resolver.resolve('20. sayfayı yaz')[0][0]=='page_write'
    assert resolver.resolve('s. 20 göster')[0][0]=='page_write'


def test_semantic_intent_resolver_reload_always_minilm(monkeypatch):
    """release_model() sonrası resolve, MODEL_NAME (env) yerine MiniLM'i yüklemeli.

    Şablonlar MiniLM (384-boyut) ile embed edildiği için, e5-large seçiliyse
    1024-boyutlu sorgu 384-boyutlu şablonla çarpıp niyet çözümlemeyi bozar.
    """
    pytest.importorskip("fastembed")
    import pdfchat_models as m
    monkeypatch.setattr(m, "MODEL_NAME", "intfloat/multilingual-e5-large")

    monkeypatch.setattr(aux, "TextEmbedding", lambda **kw: type("Embed", (), {
        "model_name": kw.get("model_name"),
        "embed": lambda self, qs: iter([[1.0, 0.0]]),
    })())
    resolver = aux.SemanticIntentResolver()
    assert resolver._ensure_loaded() is True
    assert resolver._model.model_name == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # release_model() ile modeli boşalt
    resolver.release_model()
    assert resolver._model is None

    # reload sırasında hangi model isteniyor kaydet
    loaded = []
    orig_te = aux.TextEmbedding

    def recording_te(**kwargs):
        loaded.append(kwargs.get("model_name"))
        return type("Embed", (), {
            "model_name": kwargs.get("model_name"),
            "embed": lambda self, qs: iter([[1.0, 0.0]]),
        })()

    monkeypatch.setattr(aux, "TextEmbedding", recording_te)

    # _loaded=True ile _ensure_loaded'ı atla; resolve reload yolda gitmeli
    resolver._loaded = True
    resolver._template_embeddings = np.array([[1.0, 0.0], [0.8, 0.6]])
    resolver._template_labels = [("page_write", 1.0), ("general_search", 1.0)]

    resolver.resolve("merhaba")
    assert loaded == ["sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"], loaded


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_groq_model_error_does_not_switch_models_and_ui_can_retry(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    errors=[]; calls=[]
    monkeypatch.setattr(app.messagebox,'showerror',lambda *a:errors.append(a))
    def fake(*args, **kwargs):
        calls.append(args[1])
        if args[1]=='unavailable':
            raise app.APIError('Groq model unavailable',code='MODEL_NOT_FOUND')
        kwargs['on_token']('Yanıt tamamlandı.')
        kwargs['on_complete']('Yanıt tamamlandı.')
    monkeypatch.setattr(app,'call_groq_streaming',fake)
    # zincir düşüşü gerçek ağ çağırmasın (aday-137/af1d4f2)
    def api_yok(*a,**k): raise app.APIError('model yok',code='MODEL_NOT_FOUND')
    monkeypatch.setattr(app,'call_api',api_yok)
    w=app.App()
    try:
        w.update(); w._local_preprocessor=None; path='/tmp/example.pdf'
        w.active_pdf_path=path; w.pdfs[path]={}; w.pdf_histories[path]=[]
        # Gerçek _send, worker başlamadan önce send kilidini alır.
        send_lock=app.lock_mgr._locks['send'][1]
        assert send_lock.acquire(timeout=5)
        w._start_streaming_worker('fake','Soru',[{'role':'user','content':'Soru'}],
                                  'Örnek metin','örnek.pdf',1,'unavailable','groq',path)
        deadline=time.monotonic()+10
        def wait_error():
            if (errors and not send_lock.locked()) or time.monotonic()>=deadline: w.quit()
            else: w.after(25,wait_error)
        w.after(25,wait_error); w.mainloop(); w.update()
        assert len(errors)==1 and 'model erişilemiyor' in errors[0][1]
        assert calls==['unavailable']
        assert not w.msg_area._streaming_active and w.send_btn.cget('state')=='normal'
        assert not [x for x in w._all_visible_messages if not isinstance(x,dict)]
        assert send_lock.acquire(timeout=5)
        w._start_streaming_worker('fake','Soru',[{'role':'user','content':'Soru'}],
                                  'Örnek metin','örnek.pdf',1,'working','groq',path)
        deadline=time.monotonic()+10
        def wait_ok():
            if (not w.msg_area._streaming_active and not send_lock.locked()) or time.monotonic()>=deadline: w.quit()
            else: w.after(25,wait_ok)
        w.after(25,wait_ok); w.mainloop(); w.update()
        assert calls==['unavailable','working'] and not w.msg_area._streaming_active
        assert any(isinstance(x,dict) and x.get('content','').startswith('Yanıt tamamlandı.') for x in w._all_visible_messages)
    finally:
        w.destroy()


def test_cohere_v2_forbidden_is_not_claimed_as_invalid_key():
    from cohere import errors
    forbidden=app._map_cohere_exception(errors.ForbiddenError(body={'message':'forbidden'}))
    assert forbidden.code == 'AUTH_FAILED'
    assert 'izin' in forbidden.user_message and 'geçersiz' not in forbidden.user_message
    unauthorized=app._map_cohere_exception(errors.UnauthorizedError(body={'message':'unauthorized'}))
    assert unauthorized.code == 'AUTH_FAILED' and 'geçersiz' in unauthorized.user_message


def test_user_pdf_real_cache_round_trip_if_available(tmp_path,monkeypatch):
    import hashlib
    path=Path('/home/user/uploads/Dirençlilikten Nefret Ediyorum.pdf')
    if not path.is_file(): pytest.skip('Kullanıcının PDF dosyası test ortamında yok')
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path/'data'))
    raw,pages=aux.read_pdf_cached(str(path))
    assert pages==61
    one=app.App._prepare_structured_pdf_text(str(path),raw,pages)
    caches=list((Path(app.DATA_DIR)/'cache/documents').glob('*.toml'))
    assert len(caches)==1
    doc=aux.load_document_cache(caches[0].stem,str(caches[0].parent))
    assert doc and doc.total_pages==pages
    monkeypatch.setattr(aux,'parse_pdf_with_font_info',lambda *args,**kw:pytest.fail('cache yüklenmeli'))
    two=app.App._prepare_structured_pdf_text(str(path),raw,pages)
    assert one==two and len(app._summary_physical_pages(two,pages))==pages
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_optional_pymupdf4llm_does_not_fabricate_merged_grid(tmp_path):
    import pdfchat_table_evidence as te
    from test_table_evidence import create_grid
    # aday-123 (DIŞ-ANALİZ-13 H7): pytest-9 importorskip ImportError'ı failure'a
    # çevirir; kırık-kurulu pymupdf4llm'de de skip-kontratı korunsun.
    pytest.importorskip('pymupdf4llm', exc_type=ImportError)
    path=str(tmp_path/'merged.pdf'); body=create_grid(path,merged=True)
    text='--- Sayfa 1 ---\n'+body
    assert te.add_table_candidates(path,text)==text


def test_line_table_legacy_api_fallback_and_error_not_swallowed():
    from pdfchat_table_evidence import find_line_tables
    class OldPage:
        def find_tables(self): return 'old result'
    assert find_line_tables(OldPage()) == 'old result'
    class Broken:
        def find_tables(self, **kwargs): raise TypeError('unrelated error')
    with pytest.raises(TypeError,match='unrelated'):find_line_tables(Broken())

@pytest.mark.parametrize('status,code', [(400,''),(403,''),(422,''),(403,'terms_not_accepted')])
def test_groq_model_terms_error_is_actionable_and_safe(status,code):
    class R:
        status_code=status;headers={}
        def json(self):return {'error':{'message':'The model `meta-models/muse-spark-open` requires terms acceptance. Please have the org admin accept the terms at https://evil.example/?key=SECRET', 'code':code}}
    with pytest.raises(app.APIError) as caught:
        app._raise_groq_http_error(R(), model='meta-models/muse-spark-open')
    error=caught.value
    assert error.code=='MODEL_TERMS_REQUIRED' and 'SECRET' not in str(error)
    message=app.ChatEngine('groq','x','y').format_user_error(error)
    assert 'kuruluş yöneticisi' in message.lower() and 'koşul' in message
    assert 'https://console.groq.com/playground?model=meta-models%2Fmuse-spark-open' in message
    assert 'evil.example' not in message and 'SECRET' not in message
    assert 'garantisi değildir' in message


def test_401_is_not_misreported_as_terms_or_model():
    class R:
        status_code=401;headers={}
        def json(self):return {'error':{'message':'Model requires terms acceptance. Please accept.', 'code':'terms_not_accepted'}}
    with pytest.raises(app.APIError) as caught:app._raise_groq_http_error(R(),model='x')
    assert caught.value.code=='AUTH_FAILED'


def test_model_name_not_pulled_from_untrusted_error_and_invalid_id_not_linked():
    class R:
        status_code=400;headers={}
        def json(self):return {'error':{'message':'Model requires terms acceptance. Please accept at https://evil.example/secret'}}
    with pytest.raises(app.APIError) as caught:app._raise_groq_http_error(R(),model='bad?url=https://evil.example')
    m=caught.value.user_message
    assert 'https://console.groq.com/playground' in m and 'evil.example' not in m
    assert '?model=' not in m


def test_model_not_found_includes_selected_model_without_inventing_cause():
    class R:
        status_code=404;headers={}
        def json(self):return {'error':{'message':'model x not found', 'code':'model_not_found'}}
    with pytest.raises(app.APIError) as caught:app._raise_groq_http_error(R(),model='openai/gpt-oss-120b')
    message=app.ChatEngine('groq','key','openai/gpt-oss-120b').format_user_error(caught.value)
    assert 'openai/gpt-oss-120b' in message and 'olmayabilir' in message
    assert caught.value.code=='MODEL_NOT_FOUND'


@pytest.mark.parametrize('streaming',[False,True])
def test_model_terms_fail_once_without_retry_or_model_swap(monkeypatch,streaming):
    calls=[]
    class R:
        status_code=400;headers={};closed=False
        def json(self):return {'error':{'message':'The model requires terms acceptance. Please accept the terms.'}}
        def close(self):self.closed=True
    response=R()
    def post(key,model,messages,system,completion):
        calls.append(model);return response
    monkeypatch.setattr(app,'_post_groq_chat_streaming' if streaming else '_post_groq_chat',post)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    monkeypatch.setattr(app,'estimate_tokens',lambda s,lang='tr':len(s)//4+1)
    monkeypatch.setattr(app.UINotifier,'notify',lambda *a,**k:None)
    with pytest.raises(app.APIError) as caught:
        app._post_groq_with_budget('fake','meta-models/muse-spark-open',[{'role':'user','content':'soru'}],'system',300,streaming)
    assert caught.value.code=='MODEL_TERMS_REQUIRED' and response.closed
    assert calls==['meta-models/muse-spark-open']


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_gui_model_terms_error_displays_guidance_and_releases_send_lock(monkeypatch):
    for n in ('_async_preload_system_data','_startup_load','_preload_lemmatizer'):
        monkeypatch.setattr(app.App,n,lambda self:None)
    errors=[];calls=[]
    monkeypatch.setattr(app.messagebox,'showerror',lambda *a:errors.append(a))
    class R:
        status_code=400;headers={}
        def json(self):return {'error':{'message':'The model requires terms acceptance. Please accept.'}}
        def close(self):pass
    def post(key,model,messages,system,completion):calls.append(model);return R()
    monkeypatch.setattr(app,'_post_groq_chat_streaming',post)
    try:
        app._raise_groq_http_error(R(), model='meta-models/muse-spark-open')
    except app.APIError as e:
        terms_error = e
    # MODEL_TERMS_REQUIRED geçici sayılır; zincir düşüşü gerçek ağ çağırmasın (aday-137/af1d4f2)
    def api_yok(*a,**k): raise terms_error
    monkeypatch.setattr(app,'call_api',api_yok)

    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    w=app.App()
    try:
        w.update();w._local_preprocessor=None;path='/tmp/terms-check.pdf'
        w.active_pdf_path=path;w.pdfs[path]={};w.pdf_histories[path]=[]
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(timeout=5)
        model='meta-models/muse-spark-open'
        w._start_streaming_worker('fake','Soru',[{'role':'user','content':'Soru'}],
                                  'Örnek metin','örnek.pdf',1,model,'groq',path)
        deadline=time.monotonic()+10
        def done():
            if (errors and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(25,done)
        w.after(25,done);w.mainloop();w.update()
        assert calls==[model] and len(errors)==1
        assert 'kuruluş yöneticisi' in errors[0][1].lower() and 'meta-models%2Fmuse-spark-open' in errors[0][1]
        assert not w.msg_area._streaming_active and w.send_btn.cget('state')=='normal' and not lock.locked()
    finally:w.destroy()


@pytest.mark.parametrize('streaming',[False,True])
@pytest.mark.parametrize('failure',['429','503','redirect','timeout'])
def test_cohere_actual_sdk_makes_one_http_request_on_failure(monkeypatch, streaming, failure):
    calls=[]
    def handler(request):
        calls.append(request)
        if failure=='timeout': raise httpx.ReadTimeout('no response',request=request)
        if failure=='redirect':
            return httpx.Response(307,headers={'Location':'https://another.example/v2/chat'},request=request)
        return httpx.Response(int(failure),json={'message':'unavailable'},request=request)
    transport=httpx.Client(transport=httpx.MockTransport(handler),follow_redirects=False)
    client=cohere.ClientV2(api_key='fake',httpx_client=transport)
    monkeypatch.setattr(app,'_get_cohere_client',lambda key:client)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    monkeypatch.setattr(app,'_check_cohere_token_budget',lambda *a:64)
    try:
        with pytest.raises(Exception):
            if streaming:
                app.call_cohere_streaming('fake','model',[{'role':'user','content':'soru'}],
                                          'system',lambda _:None,lambda _:None)
            else:
                app.call_cohere('fake','model',[{'role':'user','content':'soru'}],'system')
        assert len(calls)==1
        assert calls[0].url.host=='api.cohere.com'
    finally:transport.close()


def test_cohere_cached_client_disables_redirects_and_is_closed(monkeypatch):
    monkeypatch.setattr(app,'_cohere_client',None)
    monkeypatch.setattr(app,'_cohere_http_client',None)
    monkeypatch.setattr(app,'_cohere_client_key_hash','')
    app._get_cohere_client('fake')
    http=app._cohere_http_client
    assert http.follow_redirects is False and not http.is_closed
    app._close_all_sessions()
    assert http.is_closed and app._cohere_client is None


@pytest.mark.parametrize('streaming',[False,True])
@pytest.mark.parametrize('failure',['404','429','503','redirect','timeout','invalid'])
def test_ollama_failure_never_uses_second_endpoint_or_redirect(monkeypatch,streaming,failure):
    calls=[]; responses=[]
    class Response:
        def __init__(self):
            self.status_code = {'redirect':307,'invalid':200}.get(failure, int(failure) if failure.isdigit() else 200)
            self.headers={};self.text='error';self.closed=False
        def json(self): raise ValueError('bad response')
        def iter_lines(self,**kw): return iter([])
        def close(self): self.closed=True
    class Session:
        def post(self,url,**kw):
            calls.append((url,kw))
            if failure=='timeout': raise app.requests.exceptions.Timeout()
            response=Response();responses.append(response);return response
    monkeypatch.setattr(app,'_get_ollama_session',lambda:Session())
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    with pytest.raises(Exception):
        if streaming:
            app.call_ollama_streaming('fake','model',[],'system',lambda _:None,lambda _:None)
        else:app.call_ollama('fake','model',[],'system')
    # aday-90m: ana-uç artık native /api/chat (num_ctx gönderilir);
    # KARAR-PİNİ korundu: istek-başına TEK istek (ikinci-endpoint yok)
    assert len(calls)==1 and calls[0][0]=='https://ollama.com/api/chat'
    assert calls[0][1]['allow_redirects'] is False
    assert all(r.closed for r in responses)


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
def test_normal_api_does_not_retry_provider_failure(monkeypatch,provider):
    calls=[]
    def fail(*a,**kw):
        calls.append(1);raise app.RetryableAPIError('timeout',0)
    monkeypatch.setattr(app,'call_'+provider,fail)
    monkeypatch.setattr(app.time,'sleep',lambda _:pytest.fail('automatic retry wait'))
    with pytest.raises(app.RetryableAPIError):
        app.call_api(provider,'fake','model',[],'system')
    assert calls==[1]
    error=app.ChatEngine(provider,'fake','model').format_user_error(app.RetryableAPIError('timeout',0))
    assert 'Otomatik tekrar yapılmadı' in error and 'ücret' in error


def test_groq_cancelled_in_rate_wait_does_not_send(monkeypatch):
    cancel=[False]
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:cancel.__setitem__(0,True))
    monkeypatch.setattr(app,'_post_groq_chat_streaming',lambda *a:pytest.fail('network called'))
    with pytest.raises(app.APIError):
        app._post_groq_with_budget('fake','openai/gpt-oss-20b',[], 'system',100,True,cancel)


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_streaming_failure_no_retry_and_gui_releases_send_lock(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    errors=[];calls=[];fallback=[]
    monkeypatch.setattr(app.messagebox,'showerror',lambda *a:errors.append(a))
    def fail(*a,**kw):
        calls.append(1);raise app.RetryableAPIError('timeout',0)
    monkeypatch.setattr(app,'call_ollama_streaming',fail)
    # aday-137 zinciri: geçici akış hatası akışsız zincire düşer; zincir
    # gerçek ağa gitmesin. Zincir aynı geçici hatayı verince çevrimdışı yedeğe düşülür.
    def fail_chain(*a,**kw):
        raise app.RetryableAPIError('timeout',0)
    monkeypatch.setattr(app,'_call_api_chained',fail_chain)
    w=app.App()
    try:
        w.update();path='/tmp/test-single.pdf';w.active_pdf_path=path
        w.pdfs[path]={'text':'PDF metni','pages':1};w.pdf_histories[path]=[];w._local_preprocessor=None
        # Çevrimdışı yedeği senkron yakala: hata penceresi yerine yerelde yanıt.
        monkeypatch.setattr(w,'_deliver_offline_answer',
                            lambda *a,**k:fallback.append((a,k)))
        lock=app.lock_mgr._locks['send'][1];assert lock.acquire(blocking=False)
        w._start_streaming_worker('fake','Soru',[{'role':'user','content':'Soru'}],
                                  'PDF metni','test.pdf',1,'model','ollama',path,None,None,None,None)
        deadline=time.monotonic()+10
        def wait():
            if (not w.msg_area._streaming_active and not lock.locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        # Tek istek: yeniden deneme yok; hata penceresi çevrimdışı yedekle değişti.
        assert calls==[1] and not errors
        assert len(fallback)==1 and 'erişilemedi' in fallback[0][1]['reason']
        assert not lock.locked() and not w.msg_area._streaming_active
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X11 gerekli')
def test_map_reduce_toggle_cannot_override_single_request_choice(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    w=app.App()
    try:
        w.update();w.map_reduce_var.set(True);w._on_map_reduce_toggle()
        assert not w.map_reduce_var.get() and not w._map_reduce_mode
    finally:w.destroy()


@pytest.mark.parametrize('streaming',[False,True])
@pytest.mark.parametrize('failure',['redirect','timeout','oversize','server'])
def test_groq_http_one_post_no_redirect_or_retry(monkeypatch,streaming,failure):
    calls=[]; responses=[]
    class Response:
        def __init__(self):
            self.status_code={'redirect':307,'oversize':413,'server':503}.get(failure,200)
            self.headers={};self.closed=False
        def json(self):
            return {'error':{'message':'Request too large: Limit 8000, Requested 19000' if failure=='oversize' else 'server error'}}
        def close(self):self.closed=True
    class Session:
        def post(self,url,**kw):
            calls.append((url,kw))
            if failure=='timeout': raise app.requests.exceptions.Timeout()
            r=Response();responses.append(r);return r
    monkeypatch.setattr(app,'_get_groq_session',lambda:Session())
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    with pytest.raises(Exception):
        if streaming:
            app.call_groq_streaming('fake','openai/gpt-oss-20b',[],'system',lambda _:None,lambda _:None)
        else:app.call_groq('fake','openai/gpt-oss-20b',[],'system')
    assert len(calls)==1 and calls[0][1]['allow_redirects'] is False
    assert all(r.closed for r in responses)


@pytest.mark.parametrize('streaming',[False,True])
def test_cohere_factory_transport_rejects_redirect_without_retry(monkeypatch,streaming):
    calls=[]; real_client=httpx.Client
    def handler(request):
        calls.append(request)
        return httpx.Response(307,headers={'Location':'https://untrusted.example/new'},request=request)
    def client_factory(**kwargs):
        assert kwargs['follow_redirects'] is False
        return real_client(transport=httpx.MockTransport(handler),**kwargs)
    monkeypatch.setattr(httpx,'Client',client_factory)
    monkeypatch.setattr(app,'_cohere_client',None)
    monkeypatch.setattr(app,'_cohere_http_client',None)
    monkeypatch.setattr(app,'_cohere_client_key_hash','')
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda _:None)
    monkeypatch.setattr(app,'_check_cohere_token_budget',lambda *a:64)
    try:
        with pytest.raises(Exception):
            if streaming: app.call_cohere_streaming('fake','model',[],'system',lambda _:None,lambda _:None)
            else: app.call_cohere('fake','model',[],'system')
        assert len(calls)==1 and calls[0].url.host=='api.cohere.com'
    finally:app._close_all_sessions()
