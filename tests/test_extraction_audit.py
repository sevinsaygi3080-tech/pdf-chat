"""Local physical-page comparison: candidate evidence, no semantic guarantees."""
from collections import Counter
import hashlib
import fitz
import pytest
import pdf_chat_app_v44 as app
from pdfchat_extraction_audit import PageAudit, compare_page, audit_pdf, format_audit
from pdfchat_local_actions import LocalAction, parse_local_action, execute_local_action


def make_pdf(path, texts):
    doc = fitz.open()
    for text in texts:
        page = doc.new_page()
        if text:
            page.insert_text((45, 60), text)
    doc.save(str(path))
    doc.close()
    with fitz.open(str(path)) as doc:
        return [p.get_text('text') for p in doc]


def test_explicit_commands_and_normal_questions():
    for q in ['metin karşılaştırması', 'yerel metin denetle', 'çıkarım denetimi']:
        assert parse_local_action(q) == LocalAction('extraction_audit')
    for q in ['metni özetle', 'belgede ne anlatılıyor?', 'metin karşılaştırmasını açıkla', 'tabloyu denetle']:
        assert parse_local_action(q) is None


def test_partial_deletion_is_detected_even_with_shared_five_words():
    words = 'bir iki üç dört beş altı yedi sekiz dokuz on onbir oniki onüç ondört onbeş onaltı onyedi'.split()
    result = compare_page(1, ' '.join(words), ' '.join(words[:5]))
    assert result.status == 'difference' and result.missing == 12


def test_distinct_pages_and_multiplicity():
    assert compare_page(5, 'elma elma armut', 'elma armut').missing == 1
    # The same token on a different page cannot satisfy the first page.
    assert compare_page(1, 'elma', 'armut').status == 'difference'
    assert compare_page(2, 'armut', 'armut elma').status == 'no_difference'


def test_punctuation_and_numeric_and_formula_tokens_not_erased():
    assert compare_page(1, 'x = 1 + 2', 'x = 1 - 2').status == 'difference'
    assert compare_page(1, 'x_1', 'x_2').status == 'difference'
    assert compare_page(1, 'IŞIK 19,9', 'İŞİK 19,0').status == 'difference'
    assert compare_page(1, 'café', 'cafe\u0301').status == 'no_difference'
    # Multiplicity alone misses this; the separate adjacency check flags it.
    changed = compare_page(1, 'a 1 b 2', 'a 2 b 1')
    assert changed.status == 'no_difference' and changed.order_status == 'difference'
    assert ('a 1 b', 'a 2 b') in changed.numeric_examples


def test_no_text_ocr_and_limits_are_not_clean():
    assert compare_page(2, '', 'OCR result').status == 'no_reference'
    assert compare_page(2, '', '').status == 'no_reference'
    assert compare_page(3, 'Text', '[OCR hatası]').status == 'no_loaded'
    assert compare_page(3, 'Text', '[boş sayfa]').status == 'no_loaded'
    assert compare_page(1, 'a'*500001, 'a').status == 'too_large'
    assert compare_page(1, 'a', 'x'*500001).status == 'too_large'


def test_audit_real_pdf_local_command_and_source_pages(tmp_path, monkeypatch):
    path = tmp_path/'input.pdf'
    raw = make_pdf(path, ['ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT', '', 'ONE THREE'])
    original_hash = hashlib.sha256(path.read_bytes()).digest()
    pages = [raw[0], '', raw[2].replace('THREE', '')]
    body = '\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages))
    monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('No API call'))
    result = execute_local_action(parse_local_action('metin karşılaştırması'), body, 3,
                                  app._physical_pdf_pages, pdf_path=str(path))
    assert result.pages == (2,3)
    assert 'fark adayı bulunan: 1' in result.text and 'karşılaştırılamayan: 1' in result.text
    assert 'THREE' in result.text and 'OCR doğruluğunu' in result.text and '0 API' in result.text
    assert hashlib.sha256(path.read_bytes()).digest() == original_hash


def test_count_mismatch_unknown_boundaries_and_missing_file(tmp_path):
    path = tmp_path/'input.pdf'
    make_pdf(path, ['one', 'two'])
    rows, err = audit_pdf(str(path), ['one'])
    assert not rows and '2 sayfa' in err and 'yeniden açın' in err
    rows, err = audit_pdf(str(path)+'-missing', ['one'])
    assert not rows and 'erişilemiyor' in err
    result = execute_local_action(LocalAction('extraction_audit'), 'no page boundaries', 2,
                                  app._physical_pdf_pages, pdf_path=str(path))
    assert not result.pages and 'sınırları doğrulanamadı' in result.text


def test_partial_page_read_failure_is_disclosed(monkeypatch, tmp_path):
    path = tmp_path/'fixture.pdf'; path.write_bytes(b'fake')
    class Page:
        def __init__(self, i): self.i = i
        def get_text(self, _):
            if self.i == 1: raise RuntimeError('failure')
            return 'ok'
    class Document:
        needs_pass = False
        is_encrypted = False
        page_count = 2
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def load_page(self, i): return Page(i)
    monkeypatch.setattr(fitz, 'open', lambda _: Document())
    rows, err = audit_pdf(str(path), ['ok','ok'])
    assert not err and [x.status for x in rows] == ['no_difference','read_error']
    output, pages = format_audit(rows)
    assert pages == (1,2) and 'okunamadı' in output and 'karşılaştırılamayan: 1' in output
    assert 'Sıra incelemesi yetersiz belirteç' in output


def test_file_change_during_pass_is_not_reported(monkeypatch, tmp_path):
    import pdfchat_extraction_audit as mod
    path = tmp_path/'fixture.pdf'
    make_pdf(path, ['one'])
    original = mod._stat_key
    calls = []
    def changed(st):
        calls.append(None)
        return (len(calls), *original(st))
    monkeypatch.setattr(mod, '_stat_key', changed)
    rows, error = audit_pdf(str(path), ['one'])
    assert not rows and 'karşılaştırma sırasında değişti' in error


def test_reporting_limit_and_none_clean_is_not_a_guarantee():
    rows = [PageAudit(i, 'no_reference') for i in range(1, 35)]
    output, pages = format_audit(rows)
    assert 'İlk 30' in output and '4 sayfa daha' in output and len(pages) == 30
    assert 'karşılaştırılamayan: 34' in output
    output, pages = format_audit([PageAudit(1, 'no_difference')])
    assert not pages and 'eksiksiz olduğunu kanıtlamaz' in output


def test_comparison_reports_surface_split_even_if_raw_characters_remain():
    # Previously used reconciliation checks a whitespace-free character
    # subsequence and may therefore miss a broken exact searchable token.
    from pdfchat_full_summary import reconcile_extracted_pages
    raw, structured = ['EU-SILC European Union'], ['EU-SILC E uropean U nion']
    _, replaced, uncertain = reconcile_extracted_pages(structured, raw)
    assert not replaced and not uncertain
    result = compare_page(1, raw[0], structured[0])
    assert result.status == 'difference' and ('European', 1) in result.examples


def test_numeric_swap_is_reported_as_candidate_not_proven_cell_error():
    row = compare_page(7, 'gelir 12 kâr 23 son', 'gelir 23 kâr 12 son')
    assert row.status == 'no_difference' and row.order_status == 'difference'
    output, pages = format_audit([row])
    assert pages == (7,) and 'Sayı komşuluğu adayı' in output
    assert 'gelir 12 kâr' in output and 'gelir 23 kâr' in output
    assert 'anlamı veya hücre atamasını kanıtlamaz' in output
    assert 'fark adayı bulunan: 0' in output


def test_sequence_only_movement_and_markdown_heading_noise():
    orig = 'bir iki üç dört beş altı yedi sekiz dokuz'
    swapped = 'bir iki beş dört üç altı yedi sekiz dokuz'
    row = compare_page(1, orig, swapped)
    assert row.status == 'no_difference' and row.order_status == 'difference'
    assert row.order_missing > 0 and row.order_examples
    heading = compare_page(1, 'Başlık\nbir iki üç dört beş', '## Başlık\nbir iki üç dört beş')
    assert heading.order_status == 'no_difference'
    # Underlying exact token count remains separate from order normalization.
    reverse = compare_page(1, '# Başlık\nbir iki üç dört beş', 'Başlık\nbir iki üç dört beş')
    assert reverse.status == 'difference' and reverse.order_status == 'no_difference'


def test_order_cannot_prove_long_range_sequence_and_short_is_disclosed():
    # Same multiset of 5-grams, although the full sequences differ.
    a = 'a b a b a b'; b = 'b a b a b a'
    row = compare_page(1, a, b)
    assert row.status == 'no_difference' and row.order_status == 'no_difference'
    out, _ = format_audit([row])
    assert 'sıranın doğruluğunu kanıtlamaz' in out
    short = compare_page(2, 'tek iki', 'tek iki')
    assert short.order_status == 'too_short'
    out, pages = format_audit([short])
    assert pages == (2,) and 'değerlendirilemedi' in out


def test_order_token_limit_is_separate_from_multiset(monkeypatch):
    import pdfchat_extraction_audit as audit
    monkeypatch.setattr(audit, '_MAX_ORDER_TOKENS', 5)
    row = compare_page(3, 'bir iki üç dört beş altı', 'bir iki üç dört beş altı')
    assert row.status == 'no_difference' and row.order_status == 'too_many_tokens'
    out, pages = format_audit([row])
    assert pages == (3,) and '30.000 belirteç sınırı' in out


def test_repeated_anchors_and_number_frequency_are_not_claimed_as_numeric_pair():
    from pdfchat_extraction_audit import _numeric_context_candidates
    # Repeated words are not uniquely identifiable anchors.
    assert not _numeric_context_candidates('a 1 b 2 a 2 b 1'.split(), 'a 2 b 1 a 1 b 2'.split())
    # A deleted/replaced value is already handled by the token-count check;
    # mismatched page-level multiplicity is not called a numeric swap candidate.
    assert not _numeric_context_candidates('gelir 12 kar 23 son'.split(), 'gelir 55 kar 23 son'.split())


def test_audit_cancel_before_and_between_pages_discards_partial_results(tmp_path):
    path=tmp_path/'cancel.pdf';pages=make_pdf(path,['alpha beta gamma','delta epsilon zeta'])
    rows,error=audit_pdf(str(path),pages,cancelled=lambda:True)
    assert rows==[] and 'durduruldu' in error and 'kısmi sonuç gösterilmedi' in error
    stop=[False];progress=[]
    def on_progress(message):
        progress.append(message)
        if 'sayfa 2/' in message:stop[0]=True
    rows,error=audit_pdf(str(path),pages,cancelled=lambda:stop[0],progress=on_progress)
    assert rows==[] and 'durduruldu' in error
    assert any('sayfa 1/' in x for x in progress) and any('sayfa 2/' in x for x in progress)


def test_audit_cancel_before_final_hash_discards_results(tmp_path):
    path=tmp_path/'cancel-final.pdf';pages=make_pdf(path,['alpha beta gamma delta'])
    stop=[False]
    def on_progress(message):
        if 'yeniden kontrol' in message:stop[0]=True
    rows,error=audit_pdf(str(path),pages,cancelled=lambda:stop[0],progress=on_progress)
    assert not rows and 'durduruldu' in error


def test_hash_detects_changed_file_even_if_stat_is_made_identical(monkeypatch,tmp_path):
    import pdfchat_extraction_audit as mod
    path=tmp_path/'fixture.pdf';path.write_bytes(b'initial bytes')
    # This deliberately hides metadata changes so the test measures the two
    # different content digests rather than relying on stat alone.
    monkeypatch.setattr(mod,'_stat_key',lambda stat:('same',))
    class Page:
        def get_text(self,_):path.write_bytes(b'changed bytes');return 'alpha beta gamma'
    class Document:
        needs_pass=False;is_encrypted=False;page_count=1
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def load_page(self,index):return Page()
    monkeypatch.setattr(fitz,'open',lambda _:Document())
    rows,error=mod.audit_pdf(str(path),['alpha beta gamma'])
    assert not rows and 'karşılaştırma sırasında değişti' in error


def test_execute_local_action_propagates_cancellation_and_progress(monkeypatch,tmp_path):
    path=tmp_path/'progress.pdf';pages=make_pdf(path,['ONE TWO THREE FOUR','FIVE SIX SEVEN EIGHT'])
    loaded='\f'.join(f'--- Sayfa {i+1} ---\n{p}' for i,p in enumerate(pages))
    stop=[False];messages=[]
    def progress(message):
        messages.append(message)
        if 'sayfa 2/' in message:stop[0]=True
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('No network'))
    result=execute_local_action(LocalAction('extraction_audit'),loaded,2,app._physical_pdf_pages,
                                pdf_path=str(path),cancelled=lambda:stop[0],progress=progress)
    assert not result.pages and 'durduruldu' in result.text and 'kısmi sonuç gösterilmedi' in result.text
    assert any('sayfa 1/' in msg for msg in messages)


def test_hashing_of_large_file_can_be_cancelled_between_blocks(monkeypatch,tmp_path):
    path=tmp_path/'large.pdf';path.write_bytes(b'x'*(3*1024*1024))
    checks=[]
    def cancelled():checks.append(1);return len(checks)>=3
    monkeypatch.setattr(fitz,'open',lambda *a,**kw:pytest.fail('Cancelled before PDF parsing'))
    rows,error=audit_pdf(str(path),['placeholder'],cancelled=cancelled)
    assert not rows and 'durduruldu' in error and len(checks)>=3


def test_known_load_identity_accepts_same_file_and_rejects_changed_file(tmp_path):
    path=tmp_path/'identity.pdf';pages=make_pdf(path,['alpha beta gamma delta'])
    identity=hashlib.sha256(path.read_bytes()).hexdigest()
    rows,error=audit_pdf(str(path),pages,loaded_pdf_sha256=identity)
    assert not error and len(rows)==1
    report,_=format_audit(rows,error,load_identity_known=True)
    assert 'Yükleme kimliği' in report and 'özetiyle eşleşiyor' in report
    old=path.read_bytes();path.write_bytes(old+b' ')
    rows,error=audit_pdf(str(path),pages,loaded_pdf_sha256=identity)
    assert not rows and 'yükleme sırasında kaydedilen dosyadan farklı' in error and 'yeniden açın' in error


def test_unknown_or_invalid_load_identity_does_not_claim_match(tmp_path):
    path=tmp_path/'identity.pdf';pages=make_pdf(path,['alpha beta gamma delta'])
    rows,error=audit_pdf(str(path),pages)
    report,_=format_audit(rows,error)
    assert 'Yükleme kimliği bilinmiyor' in report and 'özetiyle eşleşiyor' not in report
    for wrong in ('bad','A'*64,'0'*63,123):
        rows,error=audit_pdf(str(path),pages,loaded_pdf_sha256=wrong)
        assert not rows and 'kimliği geçersiz' in error


def test_execute_audit_reports_unknown_or_mismatched_load_identity(tmp_path):
    path=tmp_path/'identity.pdf';pages=make_pdf(path,['alpha beta gamma delta'])
    text='--- Sayfa 1 ---\n'+pages[0]
    identity=hashlib.sha256(path.read_bytes()).hexdigest()
    ok=execute_local_action(LocalAction('extraction_audit'),text,1,app._physical_pdf_pages,
                            pdf_path=str(path),loaded_pdf_sha256=identity)
    assert 'özetiyle eşleşiyor' in ok.text
    unknown=execute_local_action(LocalAction('extraction_audit'),text,1,app._physical_pdf_pages,pdf_path=str(path))
    assert 'Yükleme kimliği bilinmiyor' in unknown.text
    path.write_bytes(path.read_bytes()+b' ')
    stale=execute_local_action(LocalAction('extraction_audit'),text,1,app._physical_pdf_pages,
                               pdf_path=str(path),loaded_pdf_sha256=identity)
    assert not stale.pages and 'yükleme sırasında kaydedilen dosyadan farklı' in stale.text


@pytest.mark.parametrize('phase',['before','page','final'])
def test_audit_snapshot_change_discards_results(tmp_path,phase):
    path=tmp_path/'snapshot.pdf';pages=make_pdf(path,['alpha beta gamma delta','epsilon zeta eta theta']);changed=[phase=='before'];messages=[]
    def progress(msg):
        messages.append(msg)
        if (phase=='page' and 'sayfa 2/' in msg) or (phase=='final' and 'yeniden kontrol' in msg):changed[0]=True
    rows,error=audit_pdf(str(path),pages,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and not rows and 'yeniden açın' in error


def test_audit_snapshot_exception_fails_before_hash(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'snapshot.pdf';pages=make_pdf(path,['alpha beta gamma'])
    monkeypatch.setattr(audit,'_hash_pdf',lambda *a,**k:pytest.fail('hash yapılmamalı'))
    rows,error=audit.audit_pdf(str(path),pages,snapshot_current=lambda:1/0)
    assert not rows and 'yeniden açın' in error


@pytest.mark.parametrize('phase',['text','compare','final_hash'])
def test_audit_snapshot_change_inside_operations_is_terminal(tmp_path,monkeypatch,phase):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'snapshot.pdf';pages=make_pdf(path,['alpha beta gamma delta']);changed=[False];hashes=[]
    if phase=='text':
        old=fitz.Page.get_text
        def text(*a,**k):value=old(*a,**k);changed[0]=True;return value
        monkeypatch.setattr(fitz.Page,'get_text',text)
    elif phase=='compare':
        old=audit.compare_page
        def compare(*a,**k):value=old(*a,**k);changed[0]=True;return value
        monkeypatch.setattr(audit,'compare_page',compare)
    else:
        old=audit._hash_pdf
        def hashed(*a,**k):
            value=old(*a,**k);hashes.append(1)
            if len(hashes)==2:changed[0]=True
            return value
        monkeypatch.setattr(audit,'_hash_pdf',hashed)
    rows,error=audit.audit_pdf(str(path),pages,snapshot_current=lambda:not changed[0])
    assert changed[0] and not rows and 'yeniden açın' in error


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_execute_audit_discards_when_changed_during_format(tmp_path,monkeypatch,event):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'snapshot.pdf';pages=make_pdf(path,['alpha beta gamma delta']);text='--- Sayfa 1 ---\n'+pages[0].replace('beta','');changed=[False];old=audit.format_audit
    def formatted(*a,**k):value=old(*a,**k);changed[0]=True;return value
    monkeypatch.setattr(audit,'format_audit',formatted)
    r=execute_local_action(LocalAction('extraction_audit'),text,1,app._physical_pdf_pages,pdf_path=str(path),snapshot_current=lambda:not(changed[0] and event=='snapshot'),cancelled=lambda:changed[0] and event=='cancel')
    assert changed[0] and not r.pages and 'beta' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_audit_loaded_record_snapshot(tmp_path,monkeypatch,state):
    import os,pdfchat_extraction_audit as audit
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'audit.pdf';pages=make_pdf(path,['alpha beta gamma delta']);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':'--- Sayfa 1 ---\n'+pages[0].replace('beta',''),'name':'test.pdf','pages':1,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=audit.audit_pdf
        if state=='snapshot':
            def replace(*a,**k):
                out=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
                return out
            monkeypatch.setattr(audit,'audit_pdf',replace)
        w.chat_box.insert('1.0','metin karşılaştırması');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='match':assert 'beta' in out and w.history[-1]['sources']==[1] and 'özetiyle eşleşiyor' in out
        elif state=='unknown':assert 'beta' in out and w.history[-1]['sources']==[1] and 'kimliği bilinmiyor' in out.lower()
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'beta' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_gui_audit_record_replaced_before_worker(tmp_path,monkeypatch):
    import os,pdfchat_extraction_audit as audit
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'audit.pdf';pages=make_pdf(path,['alpha beta gamma delta']);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':'--- Sayfa 1 ---\n'+pages[0],'name':'test.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[];old=w._record_user_message_for_send
        def replace(*a,**k):
            out=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
            return out
        monkeypatch.setattr(w,'_record_user_message_for_send',replace);monkeypatch.setattr(audit,'_hash_pdf',lambda *a,**k:pytest.fail('hash'))
        w.chat_box.insert('1.0','metin karşılaştırması');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert 'yeniden açın' in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_audit_snapshot_change_after_worker_before_delivery(tmp_path,monkeypatch):
    import os
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    path=tmp_path/'audit.pdf';pages=make_pdf(path,['alpha beta gamma delta']);target=str(path);sha=hashlib.sha256(path.read_bytes()).hexdigest();w=setup_app(monkeypatch);orig=app.execute_local_action
    try:
        w.pdfs[target]={'text':'--- Sayfa 1 ---\n'+pages[0].replace('beta',''),'name':'test.pdf','pages':1,'loaded_pdf_sha256':sha};w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        def replace(*a,**k):
            value=orig(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[target]={**w.pdfs[target]}
            return value
        monkeypatch.setattr(app,'execute_local_action',replace);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0','metin karşılaştırması');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'beta' not in out and not w.history[-1]['sources']
    finally:w.destroy()
