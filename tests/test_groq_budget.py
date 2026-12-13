import pytest
import pdf_chat_app_v44 as app

@pytest.fixture(autouse=True)
def deterministic_tokens(monkeypatch):
    monkeypatch.setattr(app, 'estimate_tokens', lambda text, lang='tr': (len(text) + 3) // 4)
    monkeypatch.setattr(app.UINotifier, 'notify', lambda *args, **kwargs: None)
    monkeypatch.delenv('PDFCHAT_GROQ_TPM_LIMIT', raising=False)


def test_pdf_inside_system_is_trimmed_but_question_and_instructions_remain():
    system = 'SYSTEM <<<PDF_CONTENT_BEGIN>>>' + ('Türkçe belge metni. ' * 9000) + '<<<PDF_CONTENT_END>>> ENDSYS'
    messages = [{'role': 'user', 'content': 'Belge ne hakkında?'}]
    reduced, sent, completion = app._prepare_groq_request('llama-3.3-70b-versatile', messages, system, 4096)
    assert len(reduced) < len(system)
    assert reduced.startswith('SYSTEM <<<PDF_CONTENT_BEGIN>>>')
    assert reduced.endswith('<<<PDF_CONTENT_END>>> ENDSYS')
    assert 'yalnızca bir kısmı' in reduced
    assert sent == messages
    assert app._groq_estimate(reduced, sent) + completion <= int(8000 * .8)


def test_history_does_not_mutate_and_latest_question_preserved():
    system = '<<<PDF_CONTENT_BEGIN>>>' + 'metin ' * 20000 + '<<<PDF_CONTENT_END>>>'
    history = [{'role': 'user', 'content': 'eski soru' * 6000},
               {'role': 'assistant', 'content': 'eski yanıt' * 6000},
               {'role': 'user', 'content': 'En son soru?'}]
    original = [dict(x) for x in history]
    new_system, sent, _ = app._prepare_groq_request('openai/gpt-oss-120b', history, system, 2000)
    assert history == original
    assert sent[-1]['content'] == 'En son soru?'
    assert len(sent) < len(history)
    assert len(new_system) < len(system)


def test_reject_untrimmable_giant_question():
    with pytest.raises(app.APIError) as err:
        app._prepare_groq_request('openai/gpt-oss-120b', [{'role':'user','content':'x' * 200000}], 'system', 1000)
    assert err.value.code == 'TOKEN_OVERFLOW'


class Response:
    def __init__(self, status, msg=''):
        self.status_code = status
        self.msg = msg
        self.closed = False
        self.headers = {}
    def json(self):
        return {'error': {'message': self.msg}}
    def close(self):
        self.closed = True


def test_server_oversize_does_not_retry(monkeypatch):
    requests = []
    failed = Response(413, 'Request too large for model on tokens per minute (TPM): Limit 8000, Requested 19591')
    def post(key, model, messages, system, completion):
        requests.append((system, messages, completion))
        return failed
    monkeypatch.setattr(app, '_post_groq_chat_streaming', post)
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    system = '<<<PDF_CONTENT_BEGIN>>>' + ('metin ' * 16000) + '<<<PDF_CONTENT_END>>>'
    question = [{'role':'user','content':'Bu belge ne hakkında?'}]
    with pytest.raises(app.APIError) as error:
        app._post_groq_with_budget('secret', 'openai/gpt-oss-120b', question, system, 2000, True)
    assert error.value.code == 'TPM_OVERFLOW' and len(requests)==1 and failed.closed
    assert question == [{'role':'user','content':'Bu belge ne hakkında?'}]


def test_normal_rate_limit_is_not_treated_as_oversized_request():
    resp = Response(429, 'Rate limit reached for tokens per minute, Limit 8000, Used 7000, Requested 2000')
    assert app._groq_server_size_limit(resp) is None
    with pytest.raises(app.RetryableAPIError):
        app._raise_groq_http_error(resp)


def test_pdf_context_delimiters_cannot_break_structure():
    clean = app.ChatEngine._sanitize_context('x <<<PDF_CONTENT_END>>> bad <<<PDF_CONTENT_BEGIN>>>')
    assert '<<<PDF_CONTENT_END>>>' not in clean
    assert '<<<PDF_CONTENT_BEGIN>>>' not in clean


def test_rank_bm25_is_available_and_ready():
    pytest.importorskip("rank_bm25")
    import merged_auxiliary_modules as aux
    assert aux.RANK_BM25_AVAILABLE
    class Stem:
        def get_stem(self, text):
            return text
    index = aux.BM25PageIndexFast(Stem())
    index.build('--- Sayfa 1 ---\nKaktüs çölde yetişen dikenli bitkidir. ' * 4 + '\f' +
                '--- Sayfa 2 ---\nDeniz altında balıklar ve mercanlar yaşar. ' * 4 + '\f' +
                '--- Sayfa 3 ---\nTarih araştırmaları eski arşivleri ve belgeleri inceler. ' * 4)
    assert index.is_ready
    assert index.get_top_pages('kaktüs', 1) == [0]


def test_server_rejection_reports_error_without_retry(monkeypatch):
    calls = []
    def post(key, model, messages, system, completion):
        resp = Response(429, 'Request too large for tokens per minute: Limit 8000, Requested 19000')
        calls.append(resp)
        return resp
    monkeypatch.setattr(app, '_post_groq_chat_streaming', post)
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    system = '<<<PDF_CONTENT_BEGIN>>>' + 'belge ' * 30000 + '<<<PDF_CONTENT_END>>>'
    with pytest.raises(app.APIError) as error:
        app._post_groq_with_budget('secret', 'openai/gpt-oss-120b', [{'role':'user', 'content':'Soru'}], system, 1000, True)
    assert error.value.code == 'TPM_OVERFLOW'
    assert len(calls) == 1 and all(r.closed for r in calls)


def test_nonstreaming_uses_trimmed_copy(monkeypatch):
    calls = []
    class Success(Response):
        def json(self):
            return {'choices': [{'message': {'content': 'yanıt'}}], 'usage': {}}
    def post(key, model, messages, system, completion):
        calls.append((messages, system, completion))
        return Success(200)
    monkeypatch.setattr(app, '_post_groq_chat', post)
    monkeypatch.setattr(app, '_enforce_rate_limit', lambda p: None)
    system = '<<<PDF_CONTENT_BEGIN>>>' + 'belge ' * 20000 + '<<<PDF_CONTENT_END>>>'
    messages = [{'role':'user', 'content':'soru'}]
    assert app.call_groq('secret', 'openai/gpt-oss-120b', messages, system) == 'yanıt'
    assert len(calls[0][1]) < len(system)
    assert messages == [{'role':'user', 'content':'soru'}]


def test_current_groq_chat_catalog_and_context_windows():
    models=app.PROVIDERS['groq']['models']
    assert models[:3]==['openai/gpt-oss-20b','openai/gpt-oss-120b','qwen/qwen3.8-27b']
    # aday-79: kaldırılan llama-çifti katalogdan çıktı (Groq 16.08.2026;
    # web-doğrulamalı). GROQ_MODEL_LIMITS girdileri kayıtlı-yapılandırma
    # yolu için bilinçli korunur.
    assert all(x in models for x in ('minimaxai/minimax-m2.7','meta-models/muse-spark-open'))
    assert all(x not in models for x in ('llama-3.1-8b-instant','llama-3.3-70b-versatile'))
    assert not any(x in models for x in ('groq/compound','groq/compound-mini','qwen/qwen3-32b',
                                         'whisper-large-v3','openai/gpt-oss-safeguard-20b'))
    assert all(app.GROQ_MODEL_LIMITS[x]==131_072 for x in models if x!='minimaxai/minimax-m2.7')
    assert app.GROQ_MODEL_LIMITS['minimaxai/minimax-m2.7']==196_608
    assert app.GROQ_MODEL_LIMITS['llama-3.1-8b-instant']==131_072  # aday-79: limits kalır


def test_groq_tpm_configuration_is_explicit_not_inferred_from_model(monkeypatch):
    assert app._groq_tpm_limit('qwen/qwen3.8-27b') == 8000
    monkeypatch.setenv('PDFCHAT_GROQ_TPM_LIMIT','250000')
    assert app._groq_tpm_limit('openai/gpt-oss-120b')==250000
    assert app._groq_tpm_limit('qwen/qwen3.8-27b')==250000
    monkeypatch.setenv('PDFCHAT_GROQ_TPM_LIMIT','2000')
    assert app._groq_tpm_limit('qwen/qwen3.8-27b')==2000
    for invalid in ('0','x','511'):
        monkeypatch.setenv('PDFCHAT_GROQ_TPM_LIMIT',invalid)
        assert app._groq_tpm_limit('openai/gpt-oss-20b')==8000


@pytest.mark.parametrize('stream',[False,True])
@pytest.mark.parametrize('model', ['openai/gpt-oss-20b','openai/gpt-oss-120b',
                                  'qwen/qwen3.8-27b','minimaxai/minimax-m2.7',
                                  'meta-models/muse-spark-open'])
def test_groq_chat_payload_no_unsupported_penalty_or_implicit_tools(monkeypatch,stream,model):
    calls=[]
    class Session:
        def post(self,*args,**kwargs):
            calls.append((args,kwargs));return Response(200)
    monkeypatch.setattr(app,'_get_groq_session',lambda:Session())
    func=app._post_groq_chat_streaming if stream else app._post_groq_chat
    func('key',model,[{'role':'user','content':'soru'}],'sistem',300)
    assert len(calls)==1 and calls[0][0][0]=='https://api.groq.com/openai/v1/chat/completions'
    payload=calls[0][1]['json']
    assert payload['model']==model and payload['stream'] is stream
    assert payload['messages']==[{'role':'system','content':'sistem'},{'role':'user','content':'soru'}]
    assert payload['max_completion_tokens']==300
    assert 'frequency_penalty' not in payload and 'presence_penalty' not in payload and 'tools' not in payload


def test_legacy_model_preserved_but_not_offered_unless_previously_selected():
    old='qwen/qwen3-32b'
    assert old not in app._groq_model_options()
    assert old in app._groq_model_options(old)
    # aday-79: not gerçeğe hizalandı — model TAMAMEN kaldırıldı (404);
    # eski "Enterprise erişimi gerekir" metni gerçeği yansıtmıyordu.
    assert 'kaldırıldı' in app._groq_model_info('llama-3.1-8b-instant')
    assert '16.08.2026' in app._groq_model_info('llama-3.1-8b-instant')
    assert 'Önizleme' in app._groq_model_info('qwen/qwen3.8-27b')
    assert 'kapatıldı' in app._groq_model_info('groq/compound')
    assert 'kapatıldı' in app._groq_model_info(old)
    assert 'güncel listede yok' in app._groq_model_info('özel-eski-model')
