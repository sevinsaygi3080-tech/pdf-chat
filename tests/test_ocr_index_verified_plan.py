"""Fingerprint-bound cached OCR QA: mismatch blocks provider requests."""
from pathlib import Path
import re,socket,sqlite3,threading,time
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_page_windows as win
from pdfchat_local_actions import LocalAction,parse_local_action,execute_local_action
from test_ocr_index_pages_question import make,ask,structured
from test_ocr_index_pages_preview import raw_preview,context
from test_ocr_page_windows import Lemma
from test_local_actions import GUI,setup_app,wait_for


@pytest.fixture(autouse=True)
def _ocr_dis_aktarim_izinli(monkeypatch):
    # Bu dosya ağ katmanını taklit eder; belge gönderimi onaylı sayılır
    # (gerçek ağa çıkılmaz).
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", lambda *a, **k: "allow_chat")


def fingerprint(out):
    m=re.search(r'\*\*Plan parmak izi \(SHA-256\):\*\* ([0-9a-f]{64})',out)
    assert m;return m.group(1)


def test_parser_rejects_missing_or_malformed_hash_as_local_help():
    h='ab'*32
    assert parse_local_action(f'OCR dizininden doğrula: 22-24 | {h.upper()} | soru | devam')==LocalAction('ocr_index_pages_verified','22-24|'+h+'|soru | devam')
    assert parse_local_action(f'OCR dizininden doğrula: 22 | {h} | soru')==LocalAction('ocr_index_pages_verified','22-22|'+h+'|soru')
    for q in ('OCR dizininden doğrula','OCR dizininden doğrula:', f'OCR dizininden doğrula: 1 | {h[:-1]} | soru',
              f'OCR dizininden doğrula: 1 | {h} |',f'OCR dizininden doğrula: 1 | {h} | '+('a'*501),
              'OCR dizininden doğrula: x | '+h+' | soru','OCR dizininden doğrula 1 | '+h+' | soru'):
        assert parse_local_action(q).kind=='ocr_index_pages_verified_help'
    text=execute_local_action(LocalAction('ocr_index_pages_verified_help'),'x',1,app._physical_pdf_pages).text
    assert 'önizle' in text and 'uyuşmazlıkta' in text.lower() and 'çevrimiçi istek' in text


@pytest.mark.parametrize('provider',['groq','ollama','cohere'])
def test_same_plan_posts_exactly_once_without_context_change(tmp_path,monkeypatch,provider):
    path,pages=make(tmp_path,monkeypatch,['orman '*800+' kadın istihdam','deniz '*750+' kadın istihdam']);calls=[]
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer yüklenmemeli'))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    class Resp:
        status_code=200
        def json(self):
            if provider=='groq':return {'choices':[{'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2, 9'},'finish_reason':'stop'}]}
            if provider=='ollama':return {'message':{'content':'yanıt\nKAYNAKLAR: Sayfa 1, 2, 9'},'done_reason':'stop'}
            return {'message':{'content':[{'type':'text','text':'yanıt\nKAYNAKLAR: Sayfa 1, 2, 9'}]},'finish_reason':'COMPLETE'}
        def close(self):pass
    monkeypatch.setattr(app.requests,'post',lambda url,**kw:(calls.append((url,kw)) or Resp()))
    kw=dict(provider=provider,lemmatizer=Lemma(),custom_prompt='Özel talimat')
    prev,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',preview=True,**kw)
    h=fingerprint(prev);assert not online and not calls and src==[1,2]
    out,src,_,online=ask(path,pages,tmp_path,1,2,'kadınların istihdamı',expected_fingerprint=h.upper(),**kw)
    assert online and src==[1,2] and len(calls)==1 and not calls[0][1]['allow_redirects']
    payload=calls[0][1]['json'];assert raw_preview(prev)==context(payload['messages'][0]['content'])
    assert h in out and 'Doğrulanmış yerel plan parmak izi' in out and h not in repr(payload)
    assert 'Özel talimat' in payload['messages'][0]['content']


@pytest.mark.parametrize('change',['question','provider','model','prompt','name','range','content','truncated'])
def test_any_material_plan_change_blocks_api(tmp_path,monkeypatch,change):
    path,pages=make(tmp_path,monkeypatch,['OCR KADIN İSTİHDAM','OCR DİĞER SAYFA']);calls=[]
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append(1) or ('yanıt','stop')))
    base=dict(api_key='secret',question='kadın istihdam',first=1,last=2,pdf_text=structured(2),pdf_name='x.pdf',
              pages=2,model='model',provider='ollama',path=path,data_dir=str(tmp_path),lemmatizer=Lemma(),custom_prompt='A')
    prev=app._answer_ocr_index_pages_question(**base,preview=True);h=fingerprint(prev[0]);assert not calls
    args=base.copy()
    if change=='question':args['question']='kadın istihdam nedir'
    if change=='provider':args['provider']='cohere'
    if change=='model':args['model']='other'
    if change=='prompt':args['custom_prompt']='B'
    if change=='name':args['pdf_name']='other.pdf'
    if change=='range':args['last']=1
    if change=='content':
        db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
        with sqlite3.connect(db) as c:c.execute("UPDATE pages SET text='OCR KADIN İSTİHDAN' WHERE page=1")
    if change=='truncated':
        db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
        with sqlite3.connect(db) as c:c.execute('UPDATE pages SET truncated=1 WHERE page=1')
    out,src,_,online=app._answer_ocr_index_pages_question(**args,expected_fingerprint=h)
    assert not online and not src and not calls and 'parmak izi uyuşmuyor' in out and 'çevrimiçi istek yapılmadı' in out.lower()


def test_invalid_missing_or_malformed_hash_and_preview_conflict_are_local(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    for h in ('x'*64,'a'*63,123,''):
        out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h)
        assert not online and not src and 'parmak izi' in out and 'çevrimiçi istek yapılmadı' in out
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',preview=True,expected_fingerprint='a'*64)
    assert not online and not src and 'aynı anda' in out


def test_pdf_changed_before_verification_is_not_used(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',preview=True);h=fingerprint(prev)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    with open(path,'ab') as f:f.write(b' ')
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h)
    assert not online and not src and 'çevrimiçi istek yapılmadı' in out.lower()


def test_missing_index_or_page_refuses_even_with_fingerprint(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR1','OCR2']);prev,_,_,_=ask(path,pages,tmp_path,1,2,'ne',preview=True);h=fingerprint(prev)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page=2')
    out,src,_,online=ask(path,pages,tmp_path,1,2,'ne',expected_fingerprint=h)
    assert not online and not src and 'henüz işlenmemiş' in out and 'çevrimiçi istek yapılmadı' in out


def test_groq_budget_changed_after_hash_is_rejected_before_http(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR metni']);monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:None)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',provider='groq',preview=True);h=fingerprint(prev)
    old=app._groq_tpm_limit;switched=[False]
    def progress(msg):
        if 'tek istekte gönderiliyor' in msg:switched[0]=True
    monkeypatch.setattr(app,'_groq_tpm_limit',lambda model:512 if switched[0] else old(model))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',provider='groq',expected_fingerprint=h,progress=progress)
    assert not online and not src and 'bütçe değişti' in out and 'çevrimiçi istek yapılmadı' in out


def test_groq_mismatch_does_not_initialize_tokenizer_or_make_request(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*800+' kadın']);monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'))
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadın',provider='groq',lemmatizer=Lemma(),expected_fingerprint='a'*64)
    assert not online and not src and not app._HF_TOKENIZER_CHECKED and 'parmak izi uyuşmuyor' in out


@GUI
def test_gui_preview_then_verified_request_and_mismatch(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['orman '*800+' kadın']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        calls=[];monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:(calls.append((a,k)) or ('yanıt\nKAYNAKLAR: Sayfa 1','stop')))
        w.chat_box.insert('1.0','OCR dizininden önizle: 1 | kadın');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks["send"][1].locked(),timeout=20)
        h=fingerprint(w.history[-1]['content']);assert not calls
        w.api_entry.insert(0,'mock');monkeypatch.setattr(w,'_save_api_key',lambda *a,**k:True)
        w.chat_box.insert('1.0',f'OCR dizininden doğrula: 1 | {h} | başka soru');w._send();wait_for(w,lambda:len(w.history)==4 and not app.lock_mgr._locks["send"][1].locked(),timeout=20)
        assert not calls and 'parmak izi uyuşmuyor' in w.history[-1]['content'] and 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
        w.chat_box.insert('1.0',f'OCR dizininden doğrula: 1 | {h} | kadın');w._send();wait_for(w,lambda:len(w.history)==6 and not app.lock_mgr._locks["send"][1].locked(),timeout=20)
        assert len(calls)==1 and calls[0][1]['strict_exact'] and h in w.history[-1]['content']
    finally:w.destroy()


@GUI
def test_gui_malformed_and_cross_pdf_do_not_fall_online(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR']);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(1),'name':'x.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**k:pytest.fail('API'))
        w.chat_box.insert('1.0','OCR dizininden doğrula: 1 | sahte | ne');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks["send"][1].locked())
        assert '64 karakterli' in w.history[-1]['content']
        w._cross_pdf_mode=True;w.chat_box.insert('1.0',f'OCR dizininden doğrula: 1 | {"a"*64} | ne');w._send();wait_for(w,lambda:len(w.history)==4 and not app.lock_mgr._locks["send"][1].locked())
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_prepared_groq_message_mutation_is_caught_before_post(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR metni']);monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',provider='groq',preview=True);h=fingerprint(prev)
    orig=app._groq_estimate_without_loading
    called=[0]
    def estimator(system,messages,tokenizer):
        called[0]+=1
        result=orig(system,messages,tokenizer)
        # Planning calls happen before the 'send' progress message.
        if sending[0]:messages[0]['content']='değiştirilmiş soru'
        return result
    sending=[False]
    def progress(msg):
        if 'tek istekte gönderiliyor' in msg:sending[0]=True
    monkeypatch.setattr(app,'_groq_estimate_without_loading',estimator)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',provider='groq',expected_fingerprint=h,progress=progress)
    assert not online and not src and sending[0] and 'istek doğrulanmış planla uyuşmuyor' in out and 'çevrimiçi istek yapılmadı' in out


def test_cancel_before_request_while_planning_or_waiting(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR metni']);prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',preview=True);h=fingerprint(prev)
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h,cancelled=lambda:True)
    assert not online and not src and 'iptal edildi' in out.lower()
    cancelled=[False]
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:cancelled.__setitem__(0,True))
    with pytest.raises(RuntimeError,match='İptal edildi'):
        ask(path,pages,tmp_path,1,1,'ne',expected_fingerprint=h,cancelled=lambda:cancelled[0])


def test_changed_groq_tokenizer_can_change_plan_but_never_sends_mismatch(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['kadın istihdam '+('a '*5000)]);monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',False);monkeypatch.setattr(app,'_HF_TOKENIZER',None)
    prev,_,_,_=ask(path,pages,tmp_path,1,1,'kadın',provider='groq',preview=True,lemmatizer=Lemma());h=fingerprint(prev)
    # An already-loaded tokenizer with radically different token count makes the
    # same question choose a smaller window, or reject it, but never silently send it.
    class Tokenizer:
        def encode(self,t):return range(len(t))
    monkeypatch.setattr(app,'_HF_TOKENIZER_CHECKED',True);monkeypatch.setattr(app,'_HF_TOKENIZER',Tokenizer())
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'kadın',provider='groq',expected_fingerprint=h,lemmatizer=Lemma())
    assert not online and not src and 'çevrimiçi istek yapılmadı' in out.lower()


def test_groq_limit_change_during_rate_wait_blocks_request(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR metni']);prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',provider='groq',preview=True);h=fingerprint(prev)
    old=app._groq_tpm_limit;switched=[False]
    monkeypatch.setattr(app,'_groq_tpm_limit',lambda model:512 if switched[0] else old(model))
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:switched.__setitem__(0,True))
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',provider='groq',expected_fingerprint=h)
    assert switched[0] and not online and not src and 'bütçe değişti' in out


def test_groq_payload_mutated_during_rate_wait_is_blocked(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['OCR metni']);prev,_,_,_=ask(path,pages,tmp_path,1,1,'ne',provider='groq',preview=True);h=fingerprint(prev)
    orig=app._groq_estimate_without_loading;remember=[]
    def estimate(system,messages,tokenizer):
        remember[:]=[messages]
        return orig(system,messages,tokenizer)
    monkeypatch.setattr(app,'_groq_estimate_without_loading',estimate)
    monkeypatch.setattr(app,'_enforce_rate_limit',lambda *a:remember[0][0].__setitem__('content','değişmiş'))
    monkeypatch.setattr(app.requests,'post',lambda *a,**k:pytest.fail('HTTP'))
    out,src,_,online=ask(path,pages,tmp_path,1,1,'ne',provider='groq',expected_fingerprint=h)
    assert not online and not src and 'istek doğrulanmış planla uyuşmuyor' in out
