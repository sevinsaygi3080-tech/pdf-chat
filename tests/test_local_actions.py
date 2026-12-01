"""Local-only commands never need an API key or a language model."""
import os
import time
from pathlib import Path
import pytest
import pdf_chat_app_v44 as app
from pdfchat_local_actions import parse_local_action, execute_local_action, LocalAction


def execute(q, text, pages):
    return execute_local_action(parse_local_action(q), text, pages, app._physical_pdf_pages)

@pytest.mark.parametrize('query', ['12. sayfayı göster', 'sayfa 12', 'sayfa 12 göster'])
def test_only_explicit_page_requests_are_local(query):
    action = parse_local_action(query)
    assert action == LocalAction('page', '12')

@pytest.mark.parametrize('query', ['12. sayfayı özetle', '12. sayfada ne anlatılıyor?',
                                    'Bu belge ne hakkında?', '12 sayfa göster ve özetle',
                                    'sözleşme süresini açıkla', 'ara:', ''])
def test_interpretation_and_summary_are_never_misclassified(query):
    assert parse_local_action(query) is None


def test_physical_pages_and_invalid_ranges():
    text = '--- Sayfa 1 ---\nİlk\f--- Sayfa 2 ---\n\f--- Sayfa 3 ---\nSon'
    assert 'metin yok' in execute('2. sayfayı göster', text, 3).text.lower()
    r = execute('3. sayfayı göster', text, 3)
    assert r.pages == (3,) and 'Son' in r.text and 'İlk' not in r.text
    r = execute('4. sayfayı göster', text, 3)
    assert not r.pages and 'bulunmuyor' in r.text
    r = execute('2. sayfayı göster', 'Belge; sınırları bilinmiyor', 3)
    assert not r.pages and 'belirlenemedi' in r.text


def test_literal_search_is_turkish_case_aware_and_keeps_real_sources():
    text = '--- Sayfa 1 ---\nIŞIK örneği\f--- Sayfa 2 ---\nİŞ sözleşmesi'
    result = execute('ara: iş', text, 2)
    assert result.pages == (2,)
    assert 'İŞ sözleşmesi' in result.text and 'IŞIK' not in result.text
    result = execute('"ışık" ara', text, 2)
    assert result.pages == (1,) and 'IŞIK' in result.text
    assert 'bulunamadı' in execute('ara: olmayan', text, 2).text


def test_search_without_page_boundaries_does_not_invent_a_page():
    result = execute('ara: elma', 'belgede elma ve armut var', 3)
    assert not result.pages and 'Sayfa konumu bilinmiyor' in result.text


def test_many_matches_are_bounded_and_disclosed():
    result = execute('ara: elma', 'elma ' * 12, 1)
    assert 'İlk 10 eşleşme' in result.text
    assert result.text.count('Sayfa 1:') == 10


def test_long_page_explicitly_discloses_truncation():
    result = execute('sayfa 1', 'A' * 25000, 1)
    assert 'ilk 24.000 karakter' in result.text and len(result.text) < 25090


GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')

def setup_app(monkeypatch):
    # UI yönlendirmesi testinde ağ/model ön yükleyicileri ve gerçek oturum
    # geri yüklemesi zamanlayıcılarla yarışmasın; onlar ayrı test ediliyor.
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    path = '/tmp/yerel-test.pdf'
    w.pdfs[path] = {'text': '--- Sayfa 1 ---\nİlk metin\f--- Sayfa 2 ---\nSÖZLEŞME süresi 2 yıl.',
                    'name': 'yerel-test.pdf', 'pages': 2}
    w.pdf_histories[path] = []
    w.active_pdf_path = path
    w.history = []
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    w.api_entry.delete(0, 'end')
    return w


def wait_for(w, predicate, timeout=12):
    end = time.monotonic() + timeout
    def check():
        if predicate() or time.monotonic() >= end:
            w.quit()
        else:
            w.after(20, check)
    w.after(20, check)
    w.mainloop()
    if not predicate():
        # Zaman aşımı ara sıra yalnız çok sayıda Tk testi aynı süreçte
        # çalıştığında oluşabilir. Çalışan iş parçacıklarını kaydetmek,
        # çevrimiçi veri veya istek metni yazmadan tanıyı mümkün kılar.
        import faulthandler
        import sys
        import threading
        print('Zaman aşımında iş parçacıkları:',
              [(t.name, t.ident, t.is_alive()) for t in threading.enumerate()], file=sys.stderr)
        print('Gönderim kilidi:', app.lock_mgr._locks['send'][1].locked(), file=sys.stderr)
        faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
        pytest.fail('İşlem zamanında tamamlanmadı')

@GUI
def test_local_page_no_api_key_no_confirmation_and_history(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('yerel işlem onay istememeli'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **k: pytest.fail('anahtar istememeli'))
        monkeypatch.setattr(app, 'call_api', lambda *a, **k: pytest.fail('ağ çağrısı olmamalı'))
        w.chat_box.insert('1.0', '2. sayfayı göster')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert [m['role'] for m in w.history] == ['user', 'assistant']
        assert 'SÖZLEŞME süresi' in w.history[-1]['content']
        assert w.history[-1]['sources'] == [2] and w.history[-1]['model'] == 'yerel'
    finally:
        w.destroy()

@GUI
@pytest.mark.parametrize('streaming', [True, False])
def test_unhandled_query_routes_online_automatically_without_confirmation(monkeypatch, streaming):
    w = setup_app(monkeypatch)
    try:
        w.api_entry.insert(0, 'test')
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('onay penceresi açılmamalı'))
        w.chat_box.insert('1.0', 'Bu belge ne hakkında?')
        w._settings['streaming_enabled'] = streaming
        called = []
        def starter(*args):
            called.append(args)
            app.lock_mgr.release('send')
        monkeypatch.setattr(w, '_start_streaming_worker' if streaming else '_start_normal_worker', starter)
        monkeypatch.setattr(w, '_start_document_summary', starter)
        w._send()
        assert len(called) == 1 and w.history[-1]['role'] == 'user'
        assert w.history[-1]['content'] == 'Bu belge ne hakkında?'
    finally:
        w.destroy()


@GUI
def test_unhandled_query_with_no_key_falls_back_offline_and_keeps_input(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        warnings = []
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **k: warnings.append(a))
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('onay sorulmamalı'))
        monkeypatch.setattr(w, '_start_streaming_worker', lambda *a, **k: pytest.fail('anahtarsız gönderim'))
        delivered = []
        monkeypatch.setattr(w, '_deliver_offline_answer',
                            lambda *a, **k: delivered.append((a, k)))
        w.chat_box.insert('1.0', 'Bu belge ne hakkında?')
        w._send()
        # Anahtar yoksa uyarı yerine çevrimdışı ekstraktif yedeğe düşülür.
        assert not warnings
        assert len(delivered) == 1
        assert delivered[0][0][0] == 'Bu belge ne hakkında?'
        assert 'API anahtarı girilmedi' in delivered[0][1]['reason']
        assert not w.history
        assert 'Bu belge ne hakkında?' in w.chat_box.get('1.0', 'end')
    finally:
        w.destroy()


@GUI
def test_cross_document_query_routes_to_online_worker_without_confirmation(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        other = '/tmp/other.pdf'
        w.pdfs[other] = {'text': '--- Sayfa 1 ---\nİkinci belge', 'name': 'other.pdf', 'pages': 1}
        w.pdf_histories[other] = []
        w._cross_pdf_mode = True
        w.api_entry.insert(0, 'test')
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('onay sorulmamalı'))
        called = []
        def starter(*args):
            called.append(args)
            app.lock_mgr.release('send')
        monkeypatch.setattr(w, '_start_normal_worker', starter)
        w.chat_box.insert('1.0', 'Belgeleri karşılaştır')
        w._send()
        assert len(called) == 1 and len(called[0][9]) == 2
    finally:
        w.destroy()


def test_gguf_threads_are_clamped_to_available_cpu(tmp_path, monkeypatch):
    import merged_auxiliary_modules as aux
    fake = tmp_path / 'qwen-instruct.gguf'; fake.write_bytes(b'test')
    captured = {}
    class FakeLlama:
        def __init__(self, **kwargs): captured.update(kwargs)
    monkeypatch.setattr(aux, 'LLAMA_CPP_AVAILABLE', True)
    monkeypatch.setattr(aux, 'Llama', FakeLlama)
    monkeypatch.setattr(aux.LocalPreprocessor, '_cached_model', None)
    monkeypatch.setattr(aux.LocalPreprocessor, '_cached_model_path', None)
    monkeypatch.setattr(aux.LocalPreprocessor, '_load_gguf_config', staticmethod(lambda: {'preprocess_n_threads': 99, 'n_threads_batch': 512}))
    monkeypatch.setattr(os, 'sched_getaffinity', lambda pid: {0, 1, 2, 3})
    obj = aux.LocalPreprocessor(str(fake), max_ctx=512)
    assert obj._ensure_model_loaded()
    assert captured['n_threads'] == 4 and captured['n_threads_batch'] == 4
    assert captured['n_batch'] == 512  # batch size is not thread count


def test_gguf_timeout_requests_cooperative_stop(monkeypatch):
    import threading
    import merged_auxiliary_modules as aux
    stopped = threading.Event()
    class StopCriteria(list):
        def __call__(self, ids, scores): return any(f(ids, scores) for f in self)
    class SlowModel:
        def __call__(self, prompt, **kwargs):
            criteria = kwargs['stopping_criteria']
            while not criteria(None, None):
                time.sleep(.002)
            stopped.set()
            return {'choices': [{'text': ''}]}
    monkeypatch.setattr(aux, 'StoppingCriteriaList', StopCriteria)
    monkeypatch.setattr(aux.LocalPreprocessor, '_llm_inference_lock', threading.Lock())
    monkeypatch.setattr(aux.LocalPreprocessor, '_llm_timeout_count', 0)
    monkeypatch.setattr(aux.LocalPreprocessor, '_llm_disabled', False)
    obj = aux.LocalPreprocessor(None)
    obj._model = SlowModel()
    assert obj._llm_analyze_query('sayfa 1', timeout=.02) == {}
    assert stopped.wait(1), 'worker durdurma işaretini almadı'
    assert aux.LocalPreprocessor._llm_inference_lock.acquire(timeout=1)
    aux.LocalPreprocessor._llm_inference_lock.release()


@GUI
def test_gguf_preprocessing_is_not_started_without_explicit_opt_in(monkeypatch):
    monkeypatch.setattr(app, '_resolve_gguf_model_path', lambda *a: (True, '/tmp/qwen-instruct.gguf'))
    original = app.sys_cfg.get_section
    monkeypatch.setattr(app.sys_cfg, 'get_section', lambda section: {} if section == 'gguf' else original(section))
    w = app.App()
    try:
        assert w._preprocess_model_path is None and not w._local_model_loaded
    finally:
        w.destroy()


def test_failed_gguf_analysis_reports_fallback_not_loaded_model(monkeypatch):
    import merged_auxiliary_modules as aux
    monkeypatch.setattr(aux.LocalPreprocessor, '_llm_disabled', False)
    obj = aux.LocalPreprocessor(None)
    obj._model_loaded = True
    obj._model = object()
    monkeypatch.setattr(obj, '_ensure_model_loaded', lambda: True)
    monkeypatch.setattr(obj, '_llm_analyze_query', lambda *a, **k: {})
    monkeypatch.setattr(obj, '_fallback_analysis', lambda q: {'intent': 'page_fetch', 'pages': [2], 'task': 'find', 'confidence': .8})
    result = obj.process_query('sayfa 2 açıkla', 'metin', 2, .1)
    assert result.metadata['model_used'] == 'fallback'


@GUI
def test_failed_local_operation_is_recorded_without_online_fallback(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        errors = []
        def failure(*args, **kwargs): raise RuntimeError('örnek hata')
        monkeypatch.setattr(app, 'execute_local_action', failure)
        monkeypatch.setattr(app.messagebox, 'showerror', lambda *a, **k: errors.append(a))
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('izin istenmemeli'))
        w.chat_box.insert('1.0', 'ara: sözleşme')
        w._send()
        wait_for(w, lambda: len(w.history) == 2 and bool(errors))
        assert 'başarısız' in w.history[-1]['content']
        assert 'çevrimiçine gönderilmedi' in w.history[-1]['content']
    finally:
        w.destroy()


def test_local_search_on_real_pdf_extracted_pages(tmp_path):
    import fitz
    path = tmp_path / 'document.pdf'
    doc = fitz.open()
    doc.new_page().insert_text((50, 80), 'first page')
    doc.new_page().insert_text((50, 80), 'contract duration two years')
    doc.save(str(path)); doc.close()
    text, count = app.read_pdf_cached(str(path))
    result = execute('ara: contract', text, count)
    assert result.pages == (2,) and 'contract duration' in result.text


@GUI
def test_local_result_keeps_original_pdf_when_user_switches(monkeypatch):
    import threading
    w = setup_app(monkeypatch)
    try:
        original = w.active_pdf_path
        other = '/tmp/diger.pdf'
        w.pdfs[other] = {'text': '--- Sayfa 1 ---\nBaşka', 'name': 'diger.pdf', 'pages': 1}
        w.pdf_histories[other] = []
        real_execute = app.execute_local_action
        gate = threading.Event()
        def delayed(*args, **kwargs):
            assert gate.wait(2)
            return real_execute(*args, **kwargs)
        monkeypatch.setattr(app, 'execute_local_action', delayed)
        w.chat_box.insert('1.0', '2. sayfayı göster')
        w._send()
        def switch():
            w.active_pdf_path = other
            w.history = []
            gate.set()
        w.after(50, switch)
        wait_for(w, lambda: len(w.pdf_histories[original]) == 2)
        assert w.pdf_histories[original][-1]['sources'] == [2]
        assert not w.pdf_histories[other] and not w.history
    finally:
        w.destroy()

@GUI
def test_extraction_audit_gui_is_local_and_uses_active_pdf(monkeypatch, tmp_path):
    import fitz
    path = tmp_path / 'audit.pdf'
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 60), 'alpha beta gamma delta epsilon zeta')
    doc.save(str(path)); doc.close()
    with fitz.open(str(path)) as doc:
        raw = doc[0].get_text()
    w = setup_app(monkeypatch)
    try:
        target = str(path)
        w.pdfs[target] = {'text': '--- Sayfa 1 ---\n' + raw.replace('gamma ', ''),
                          'name': 'audit.pdf', 'pages': 1}
        w.pdf_histories[target] = []
        w.active_pdf_path = target
        w.history = []
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **k: pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0', 'metin karşılaştırması')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert 'gamma' in w.history[-1]['content']
        assert w.history[-1]['sources'] == [1] and w.history[-1]['model'] == 'yerel'
    finally:
        w.destroy()

@GUI
def test_extraction_audit_cross_pdf_never_falls_through_to_network(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        w._cross_pdf_mode = True
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **kw: pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0', 'metin karşılaştırması')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
        assert w.history[-1]['model'] == 'yerel'
    finally:
        w.destroy()

@GUI
def test_citation_inventory_gui_is_offline_with_page_provenance(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        path = w.active_pdf_path
        w.pdfs[path]['text'] = ('--- Sayfa 1 ---\nSmith (2020) açıklıyor.\f'
                                '--- Sayfa 2 ---\n## Kaynakça\nSmith, J. (2020). Test.')
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **kw: pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0', 'atıf ara: Smith')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert 'Atıf sayfa 1' in w.history[-1]['content']
        assert 'Künye adayı sayfa 2' in w.history[-1]['content']
        assert set(w.history[-1]['sources']) == {1,2} and w.history[-1]['model'] == 'yerel'
    finally:
        w.destroy()

@GUI
def test_citation_inventory_cross_pdf_never_routes_online(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        w._cross_pdf_mode = True
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **kw: pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0', 'atıf denetimi')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
    finally:
        w.destroy()

@GUI
def test_table_links_cross_pdf_never_routes_online(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        w._cross_pdf_mode = True
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **kw: pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0', 'tablo bağlantıları')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
        assert w.history[-1]['model'] == 'yerel'
    finally:
        w.destroy()

@GUI
def test_extraction_order_candidate_gui_is_local(monkeypatch, tmp_path):
    import fitz
    path = tmp_path / 'order.pdf'
    doc = fitz.open(); page = doc.new_page()
    page.insert_text((40, 60), 'gelir 12 kar 23 son')
    doc.save(str(path)); doc.close()
    w = setup_app(monkeypatch)
    try:
        target = str(path)
        w.pdfs[target] = {'text': '--- Sayfa 1 ---\ngelir 23 kar 12 son', 'name': 'order.pdf', 'pages': 1}
        w.pdf_histories[target] = []; w.active_pdf_path = target; w.history = []
        monkeypatch.setattr(app, 'call_api', lambda *a, **kw: pytest.fail('ağ çağrısı olmamalı'))
        w.chat_box.insert('1.0', 'metin karşılaştırması'); w._send()
        wait_for(w, lambda: len(w.history) == 2)
        out = w.history[-1]
        assert out['sources'] == [1] and out['model'] == 'yerel'
        assert 'fark adayı bulunan: 0' in out['content']
        assert 'Sayı komşuluğu adayı' in out['content']
        assert 'gelir 12 kar' in out['content'] and 'gelir 23 kar' in out['content']
    finally:
        w.destroy()

@GUI
def test_page_number_candidates_gui_remain_local(monkeypatch, tmp_path):
    import fitz
    path=tmp_path/'pagination.pdf';doc=fitz.open()
    for n in (199,200,201):
        page=doc.new_page(width=400,height=400)
        page.insert_text((180,380),str(n),fontsize=10)
    doc.save(str(path));doc.close()
    w=setup_app(monkeypatch)
    try:
        target=str(path)
        w.pdfs[target]={'text':'--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb\f--- Sayfa 3 ---\nc','name':'pagination.pdf','pages':3}
        w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('ağ çağrısı olmamalı'))
        w.chat_box.insert('1.0','basılı sayfa: 200');w._send()
        wait_for(w,lambda:len(w.history)==2)
        out=w.history[-1]
        assert out['sources']==[2] and out['model']=='yerel'
        assert 'Fiziksel sayfa 2' in out['content'] and 'ardışık destekli' in out['content']
        assert 'otomatik hedef sayfa' in out['content']
    finally:w.destroy()

@GUI
@pytest.mark.parametrize('command',['sayfa eşleştirmesi','basılı sayfa: 200','pdf etiketi: iv','basılı sayfa 200 özetle'])
def test_folio_actions_cross_pdf_never_route_online(monkeypatch,command):
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**kw:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
        assert w.history[-1]['model']=='yerel'
    finally:w.destroy()

@GUI
def test_note_candidates_gui_is_offline_and_keeps_physical_source(monkeypatch,tmp_path):
    import fitz
    path=tmp_path/'notes.pdf'
    doc=fitz.open();p=doc.new_page(width=400,height=400)
    before='A useful source';p.insert_text((40,120),before,fontsize=12)
    x=40+fitz.get_text_length(before,fontsize=12)
    p.insert_text((x,116),'1',fontsize=7)
    p.insert_text((40,350),'1',fontsize=7)
    p.insert_text((44,350),'A sufficiently long note.',fontsize=10)
    doc.save(path);doc.close()
    w=setup_app(monkeypatch)
    try:
        target=str(path)
        w.pdfs[target]={'text':'--- Sayfa 1 ---\nA useful source¹','name':'notes.pdf','pages':1}
        w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**kw:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0','dipnot ara: 1');w._send()
        wait_for(w,lambda:len(w.history)==2)
        out=w.history[-1]
        assert out['sources']==[1] and out['model']=='yerel'
        assert 'A sufficiently long note' in out['content']
        assert 'eşleşme doğrulama değildir' in out['content']
    finally:w.destroy()

@GUI
@pytest.mark.parametrize('command',['dipnot adayları','dipnot ara: 1','dipnot ara: foo'])
def test_notes_cross_pdf_never_route_online(monkeypatch,command):
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**kw:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
        assert w.history[-1]['model']=='yerel'
    finally:w.destroy()

@GUI
def test_contents_gui_is_offline_with_pdf_target(monkeypatch,tmp_path):
    import fitz
    path=tmp_path/'navigation.pdf';d=fitz.open();p=d.new_page()
    p.insert_text((40,50),'Contents');p.insert_text((40,70),'Introduction .... 9')
    d.new_page();d[0].insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(40,55,180,75),'page':1,'to':fitz.Point(40,80)})
    d.save(path);d.close();target=str(path)
    w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':'--- Sayfa 1 ---\nContents\f--- Sayfa 2 ---\nBody','name':'navigation.pdf','pages':2}
        w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        w.chat_box.insert('1.0','içindekiler adayları');w._send()
        wait_for(w,lambda:len(w.history)==2)
        out=w.history[-1]
        assert out['sources']==[1,2] and out['model']=='yerel'
        assert 'Introduction .... 9' in out['content'] and 'PDF hedefi fiziksel sayfa 2' in out['content']
    finally:w.destroy()

@GUI
@pytest.mark.parametrize('command',['içindekiler adayları','pdf iç bağlantıları'])
def test_navigation_cross_pdf_never_routes_online(monkeypatch,command):
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**kw:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
    finally:w.destroy()

@GUI
def test_crossrefs_gui_is_offline_and_preserves_both_sources(monkeypatch,tmp_path):
    import fitz
    path=tmp_path/'crossref.pdf';d=fitz.open();p=d.new_page()
    p.insert_text((40,50),'See Fig. 1.2 for details.')
    p=d.new_page();p.insert_text((40,50),'Figure 1.2. A sample diagram.')
    d.save(path);d.close();target=str(path)
    w=setup_app(monkeypatch)
    try:
        w.pdfs[target]={'text':'--- Sayfa 1 ---\nRef\f--- Sayfa 2 ---\nCaption','name':'crossref.pdf','pages':2}
        w.pdf_histories[target]=[];w.active_pdf_path=target;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        w.chat_box.insert('1.0','gönderme ara: Fig. 1.2');w._send()
        wait_for(w,lambda:len(w.history)==2)
        out=w.history[-1]
        assert out['sources']==[1,2] and out['model']=='yerel'
        assert 'A sample diagram' in out['content'] and 'See Fig. 1.2' in out['content']
        assert 'içerik doğrulanmadı' in out['content']
    finally:w.destroy()

@GUI
@pytest.mark.parametrize('command',['şekil ve tablo göndermeleri','gönderme ara: Şekil 1-1','gönderme ara: yanlış'])
def test_crossrefs_cross_pdf_never_routes_online(monkeypatch,command):
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('ağ çağrısı olmamalı'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**kw:pytest.fail('anahtar istenmemeli'))
        w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
        assert 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
    finally:w.destroy()

@pytest.mark.parametrize('query', [
    'Sayfa 380 – 382 arasında yer alan metnin tamamını metin olarak buraya aktar',
    'sayfa 380-382 arasında metnin tamamını aktar.',
    '380-382. sayfaların tamamını yaz',
    '380—382. sayfalar arasında yer alan metnin tamamını göster',
])
def test_full_range_natural_request_is_local(query):
    assert parse_local_action(query) == LocalAction('range_full', '380-382')

@pytest.mark.parametrize('query', [
    'Sayfa 380-382 arasında yer alan metnin tamamını aktar ve özetle',
    'Sayfa 380-382 arasında yer alan metnin tamamını özetleyerek aktar',
    '380-382. sayfaların tamamını yorumla',
])
def test_full_range_mixed_or_printed_requests_not_local(query):
    assert parse_local_action(query) is None


def test_printed_full_range_is_not_misinterpreted_as_physical():
    action = parse_local_action('basılı sayfa 380-382 arasında yer alan metnin tamamını aktar')
    assert action is None or action.kind != 'range_full'


def test_full_range_shows_each_page_in_order_beyond_ordinary_6000_limit():
    pages = ['DİĞER'] * 383
    pages[379] = 'BAŞ_380 ' + 'A' * 7000 + ' SON_380'
    pages[380] = '# S381 **işaretler** `korunmalı`'
    pages[381] = 'B' * 25000 + 'SINIR_SONU'
    text = '\f'.join(f'--- Sayfa {i} ---\n{p}' for i, p in enumerate(pages, 1))
    r = execute('Sayfa 380 – 382 arasında yer alan metnin tamamını metin olarak buraya aktar', text, 383)
    assert r.pages == (380, 381, 382)
    assert r.text.index('Sayfa 380 metni') < r.text.index('Sayfa 381 metni') < r.text.index('Sayfa 382 metni')
    assert 'SON_380' in r.text and '# S381 **işaretler** `korunmalı`' in r.text
    assert 'ilk 24.000 karakter gösterildi' in r.text and 'SINIR_SONU' not in r.text
    assert 'DİĞER' not in r.text and 'çevrimiçi istek yapılmadı' in r.text


def test_full_range_empty_ocr_and_untrusted_physical_boundaries():
    text = '--- Sayfa 1 ---\nMetin\f--- Sayfa 2 ---\n[OCR hatası]\f--- Sayfa 3 ---\n'
    r = execute('sayfa 1-3 arasında metnin tamamını aktar', text, 3)
    assert r.pages == (1, 2, 3) and r.text.count('Çıkarılabilir metin yok veya OCR başarısız') == 2
    r = execute('sayfa 1-3 arasında metnin tamamını aktar', 'ayrışmayan metin', 3)
    assert not r.pages and 'belirlenemedi' in r.text

@pytest.mark.parametrize('query', [
    'sayfa 0-2 arasında metnin tamamını aktar',
    'sayfa 3-2 arasında metnin tamamını aktar',
    'sayfa 1-12 arasında metnin tamamını aktar',
])
def test_full_range_invalid_or_outside_bounds(query):
    r = execute(query, '\f'.join(f'--- Sayfa {i} ---\n{i}' for i in range(1, 12)), 11)
    assert not r.pages and 'Geçersiz sayfa aralığı' in r.text


def test_full_range_max_ten():
    text='\f'.join(f'--- Sayfa {i} ---\n{i}' for i in range(1, 12))
    r=execute('sayfa 1-11 arasında metnin tamamını aktar', text, 11)
    assert not r.pages and 'en fazla 10 sayfa' in r.text


@GUI
def test_gui_full_range_is_local_and_verbatim_with_history(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        path=w.active_pdf_path
        raw='# başlık **yıldız** `işaret`\n|a|b|\n|---|---|\n|1|2|'
        pages=['DİĞER']*383;pages[379]=raw;pages[380]='ORTA';pages[381]='SON'
        w.pdfs[path]['text']='\f'.join(f'--- Sayfa {i} ---\n{page}' for i,page in enumerate(pages, 1))
        w.pdfs[path]['pages']=383
        monkeypatch.setattr(app, 'call_api', lambda *a, **k: pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w, '_validate_and_get_send_text', lambda: pytest.fail('API doğrulaması olmamalı'))
        w.chat_box.insert('1.0', 'Sayfa 380 – 382 arasında yer alan metnin tamamını metin olarak buraya aktar')
        w._send()
        wait_for(w, lambda: len(w.history) == 2 and len(w._all_visible_messages) == 2)
        result=w.history[-1]
        assert result['verbatim'] is True and result['sources']==[380,381,382] and raw in result['content']
        assert w._all_visible_messages[-1]['verbatim'] is True
        # Geçmiş widget'ı da biçimlendirme yerine aynı metni göstermeli ve kopyalamalı.
        widget=w._render_msg_widget(result); w.update()
        def descend(node):
            yield node
            for child in node.winfo_children(): yield from descend(child)
        live_boxes=[v for v in descend(w.msg_area) if isinstance(v,app.ctk.CTkTextbox)]
        assert any(box.get('1.0','end-1c') == result['content'] for box in live_boxes)
        boxes=[v for v in descend(widget) if isinstance(v,app.ctk.CTkTextbox)]
        assert len(boxes)==1 and boxes[0].get('1.0','end-1c')==result['content']
        copied=[];monkeypatch.setattr(w,'_copy_to_clipboard',lambda t: copied.append(t))
        # callback binds dynamically to w._copy_to_clipboard
        buttons=[v for v in descend(widget) if isinstance(v,app.ctk.CTkButton) and v.cget('text')=='▣ Kopyala']
        assert len(buttons)==1;buttons[0].invoke();assert copied==[result['content']]
        widget.destroy()
    finally:
        w.destroy()


@GUI
def test_gui_full_range_cross_pdf_mode_never_sends_to_api(monkeypatch):
    w = setup_app(monkeypatch)
    try:
        other='/tmp/second-yerel.pdf'
        w.pdfs[other]={'text':'--- Sayfa 1 ---\nbaşka','name':'second-yerel.pdf','pages':1}
        w.pdf_histories[other]=[];w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('çapraz API isteği olmamalı'))
        w.chat_box.insert('1.0','sayfa 1-2 arasında metnin tamamını aktar')
        w._send();wait_for(w,lambda:len(w.history)==2 and len(w._all_visible_messages)==2)
        assert 'Çapraz PDF' in w.history[-1]['content'] and 'çevrimiçi' in w.history[-1]['content'].lower()
        assert w.history[-1]['sources']==[]
    finally:
        w.destroy()

@pytest.mark.parametrize('query,action', [
    ('sayfa 380 metni: 24001-48000', LocalAction('page_text_slice','380|24001|48000')),
    ('SAYFA 1 METNİ: 1–24', LocalAction('page_text_slice','1|1|24')),
    ('sayfa 9 metni: 1-abc', LocalAction('page_text_slice_help')),
    ('sayfa 9 metni: 1-24 ve özetle', LocalAction('page_text_slice_help')),
])
def test_page_text_slice_parse_and_fail_closed(query, action):
    assert parse_local_action(query)==action


def test_page_text_slices_reconstruct_normalized_text_without_gap_or_overlap():
    # Includes non-BMP code points and combining marks, not UTF-8 byte counts.
    body=('A😀e\u0301\n# * |' * 6300)+'SON'
    pdf='--- Sayfa 1 ---\n'+body
    first=execute('sayfa 1 metni: 1-24000',pdf,1)
    second=execute('sayfa 1 metni: 24001-48000',pdf,1)
    third=execute('sayfa 1 metni: 48001-72000',pdf,1)
    fourth=execute('sayfa 1 metni: 72001-96000',pdf,1) if len(body)>72000 else None
    pieces=[r.text.partition('\n\n')[2] for r in (first,second,third)]+([fourth.text.partition('\n\n')[2]] if fourth else [])
    assert ''.join(pieces)==body
    assert 'sayfa 1 metni: 24001-48000' in first.text
    assert all(r.pages==(1,) for r in (first,second,third))
    assert 'Yüklü sayfa metninin sonuna ulaşıldı' in (fourth or third).text
    normal=execute('sayfa 1',pdf,1)
    assert 'sayfa 1 metni: 24001-48000' in normal.text
    ranged=execute('sayfa 1-1 arasında metnin tamamını aktar',pdf,1)
    assert 'sayfa 1 metni: 24001-48000' in ranged.text


@pytest.mark.parametrize('query,expected', [
    ('sayfa 0 metni: 1-2','Geçersiz fiziksel sayfa'),
    ('sayfa 2 metni: 1-2','Geçersiz fiziksel sayfa'),
    ('sayfa 1 metni: 0-5','Geçersiz karakter aralığı'),
    ('sayfa 1 metni: 5-4','Geçersiz karakter aralığı'),
    ('sayfa 1 metni: 1-24001','Geçersiz karakter aralığı'),
    ('sayfa 1 metni: 5-8','başlangıç metnin sonunda'),
])
def test_page_text_slice_invalid_and_outside(query, expected):
    r=execute(query,'--- Sayfa 1 ---\nABC',1)
    assert expected in r.text and 'çevrimiçi istek yapılmadı' in r.text.lower()
    assert r.pages == ((1,) if 'başlangıç' in expected else ())


def test_page_text_slice_boundary_unknown_and_ocr_empty():
    r=execute('sayfa 1 metni: 1-4','ayrılamıyor',2)
    assert not r.pages and 'sınırları belirlenemedi' in r.text
    for content in ('[OCR hatası]','[boş sayfa]',''):
        r=execute('sayfa 1 metni: 1-4',content,1)
        assert r.pages==(1,) and 'Çıkarılabilir metin yok veya OCR başarısız' in r.text


def test_page_text_slice_near_end_is_not_silently_faked():
    r=execute('sayfa 1 metni: 3-20','abcdef',1)
    assert r.pages==(1,) and '3–6.' in r.text and r.text.endswith('\n\ncdef')
    assert 'sonuna ulaşıldı' in r.text


@GUI
def test_gui_page_text_slice_local_verbatim_and_history(monkeypatch):
    w=setup_app(monkeypatch)
    try:
        path=w.active_pdf_path;body='A'*24000+'# **B😀**\nC'
        w.pdfs[path]['text']='--- Sayfa 1 ---\n'+body+'\f--- Sayfa 2 ---\nson'
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('API yoluna girmemeli'))
        w.chat_box.insert('1.0','sayfa 1 metni: 24001-48000');w._send()
        wait_for(w,lambda:len(w.history)==2 and len(w._all_visible_messages)==2)
        result=w.history[-1]
        assert result['verbatim'] is True and result['sources']==[1]
        assert result['content'].endswith('\n\n# **B😀**\nC')
        widget=w._render_msg_widget(result);w.update()
        def descendants(node):
            yield node
            for child in node.winfo_children():yield from descendants(child)
        boxes=[x for x in descendants(widget) if isinstance(x,app.ctk.CTkTextbox)]
        assert len(boxes)==1 and boxes[0].get('1.0','end-1c')==result['content']
        widget.destroy()
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('query',['sayfa 1 metni: 1-8','sayfa 1 metni: hatalı'])
def test_gui_page_text_slice_cross_mode_does_not_fall_through(monkeypatch,query):
    w=setup_app(monkeypatch)
    try:
        path='/tmp/second-page-slice.pdf'
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nBaşka','pages':1,'name':'second.pdf'}
        w.pdf_histories[path]=[];w._cross_pdf_mode=True
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('API yoluna girmemeli'))
        w.chat_box.insert('1.0',query);w._send()
        wait_for(w,lambda:len(w.history)==2 and len(w._all_visible_messages)==2)
        assert 'Çapraz PDF' in w.history[-1]['content'] and 'çevrimiçi istek yapılmadı' in w.history[-1]['content']
    finally:w.destroy()


def _continuation_command(text):
    import re
    matches=re.findall(r'^sayfa [0-9]+ metni: [0-9]+-[0-9]+ \| [0-9a-f]{64}$',text,re.M)
    assert len(matches)==1
    return matches[0]


def test_verified_continuations_reconstruct_all_text_and_stop_if_changed():
    text=('ABC😀 İ\n' * 11000)+'son'
    pdf='--- Sayfa 1 ---\n'+text
    start=execute('sayfa 1-1 arasında metnin tamamını aktar',pdf,1)
    command=_continuation_command(start.text)
    digest=command.rsplit('|',1)[1].strip()
    import hashlib
    assert digest==hashlib.sha256(text.encode('utf-8')).hexdigest()
    parts=[text[:24000]]
    while True:
        r=execute(command,pdf,1)
        assert r.pages==(1,) and 'parmak izi eşleşti' in r.text
        parts.append(r.text.partition('\n\n')[2])
        if 'sonuna ulaşıldı' in r.text:break
        command=_continuation_command(r.text)
        assert command.endswith(digest)
    assert ''.join(parts)==text
    # A changed source with identical length must not be mistaken for continuation.
    changed='--- Sayfa 1 ---\n'+'Z'+text[1:]
    r=execute(command,changed,1)
    assert not r.pages and 'parmak izi uyuşmuyor' in r.text and 'Parça gösterilmedi' in r.text
    assert 'çevrimiçi istek yapılmadı' in r.text and text[24000:24100] not in r.text


def test_digest_unverified_and_explicit_uppercase_behavior():
    body='abcde' * 6000
    first=execute('sayfa 1 metni: 1-24000',body,1)
    assert 'Önceki parça için doğrulama kodu verilmedi' in first.text
    cmd=_continuation_command(first.text)
    a,b=cmd.rsplit('|',1)
    uppercase=a+'| '+b.strip().upper()
    result=execute(uppercase,body,1)
    assert result.pages==(1,) and 'parmak izi eşleşti' in result.text
    assert result.text.partition('\n\n')[2]==body[24000:]


@pytest.mark.parametrize('q', [
    'sayfa 1 metni: 1-4 | x',
    'sayfa 1 metni: 1-4 | '+'a'*63,
    'sayfa 1 metni: 1-4 | '+'a'*64+'b',
    'sayfa 1 metni: 1-4 | '+'a'*64+' ve özetle',
])
def test_invalid_digest_never_falls_through_to_api(q):
    assert parse_local_action(q)==LocalAction('page_text_slice_help')


def test_digest_cannot_force_unknown_or_ocr_failure_page():
    q='sayfa 1 metni: 1-4 | '+'a'*64
    r=execute(q,'yalnız metin',2)
    assert not r.pages and 'sınırları belirlenemedi' in r.text
    r=execute(q,'[OCR hatası]',1)
    assert r.pages==(1,) and 'OCR başarısız' in r.text


@GUI
def test_gui_verified_continuation_detects_changed_loaded_text_offline(monkeypatch):
    w=setup_app(monkeypatch)
    try:
        path=w.active_pdf_path
        first='--- Sayfa 1 ---\n'+('A'*26000)+'\f--- Sayfa 2 ---\nDİĞER'
        r=execute('sayfa 1',first,2)
        cmd=_continuation_command(r.text)
        w.pdfs[path]['text']=first.replace('A'*26000, 'B'+('A'*25999))
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('API yoluna girmemeli'))
        w.chat_box.insert('1.0',cmd);w._send()
        wait_for(w,lambda:len(w.history)==2 and len(w._all_visible_messages)==2)
        assert 'parmak izi uyuşmuyor' in w.history[-1]['content']
        assert w.history[-1]['sources']==[]
    finally:w.destroy()


@GUI
def test_gui_verified_continuation_uses_exact_loaded_text_without_api(monkeypatch):
    w=setup_app(monkeypatch)
    try:
        path=w.active_pdf_path;body=('α😀 '*8200)+'# son **metin**'
        text='--- Sayfa 1 ---\n'+body+'\f--- Sayfa 2 ---\nDİĞER'
        w.pdfs[path]['text']=text
        command=_continuation_command(execute('sayfa 1',text,2).text)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı olmamalı'))
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('API yoluna girmemeli'))
        w.chat_box.insert('1.0',command);w._send()
        wait_for(w,lambda:len(w.history)==2 and len(w._all_visible_messages)==2)
        reply=w.history[-1]
        assert reply['sources']==[1] and reply['verbatim'] is True
        assert 'parmak izi eşleşti' in reply['content']
        assert reply['content'].partition('\n\n')[2]==body[24000:]
    finally:w.destroy()


@GUI
def test_extraction_audit_stop_discards_result_even_if_worker_returns_it(monkeypatch):
    import threading
    import pdfchat_extraction_audit as audit
    started=threading.Event();release=threading.Event()
    def worker(path,pages,*,cancelled,progress,loaded_pdf_sha256=None,snapshot_current=lambda:True):
        started.set();assert release.wait(8)
        # Simulate completion racing with the stop button.
        return [audit.PageAudit(1,'difference',missing=1,examples=(('GIZLI_PARCA',1),))],''
    monkeypatch.setattr(audit,'audit_pdf',worker)
    errors=[];monkeypatch.setattr(app.messagebox,'showerror',lambda *a,**kw:errors.append(a))
    monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('No API'))
    w=setup_app(monkeypatch)
    try:
        path='/tmp/fake-stop-audit.pdf'
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nGerçek metin','pages':1,'name':'audit.pdf'}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        w.chat_box.insert('1.0','metin karşılaştırması');w._send()
        deadline=time.monotonic()+10
        def stop_when_started():
            if started.is_set():
                w.send_btn.invoke();release.set()
            elif time.monotonic()>deadline:
                w.quit()
            else:w.after(20,stop_when_started)
        def wait():
            if (len(w.pdf_histories[path])==2 and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(20,wait)
        w.after(20,stop_when_started);w.after(20,wait);w.mainloop();w.update()
        reply=w.pdf_histories[path][-1]
        assert started.is_set() and not errors and 'durduruldu' in reply['content']
        assert 'GIZLI_PARCA' not in reply['content'] and not reply['sources']
        assert not app.lock_mgr._locks['send'][1].locked()
    finally:
        release.set();w.destroy()


@GUI
def test_load_identity_is_not_saved_in_session_or_chat(monkeypatch):
    import json
    w=setup_app(monkeypatch)
    try:
        path=w.active_pdf_path;digest='a'*64
        w.pdfs[path]['loaded_pdf_sha256']=digest
        w.history=[{'role':'user','content':'örnek'}];w.pdf_histories[path]=list(w.history)
        data=w._prepare_save_data()
        assert data is not None and digest not in json.dumps(data,ensure_ascii=False)
        assert 'loaded_pdf_sha256' not in json.dumps(data,ensure_ascii=False)
    finally:w.destroy()


@pytest.mark.parametrize('query',['ara: sözleşme','"sözleşme" ara','sayfalar: sözleşme','say: sözleşme'])
@pytest.mark.parametrize('phase',['before','page'])
@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_literal_search_snapshot_cancel_discards_all(query,phase,event):
    changed=[phase=='before'];text='--- Sayfa 1 ---\nSözleşme GIZLI_BIR.\f--- Sayfa 2 ---\nSözleşme GIZLI_IKI.'
    def progress(msg):
        if phase=='page' and 'sayfa 2/' in msg:changed[0]=True
    result=execute_local_action(parse_local_action(query),text,2,app._physical_pdf_pages,progress=progress,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not result.pages and 'GIZLI_' not in result.text and 'toplam 2 kez' not in result.text
    assert ('durduruldu' in result.text if event=='cancel' else 'yeniden açın' in result.text)


@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
def test_literal_search_snapshot_exception_before_scan(monkeypatch,query):
    import pdfchat_local_actions as local
    monkeypatch.setattr(local,'_fold_map',lambda *a,**k:pytest.fail('metin taranmamalı'))
    monkeypatch.setattr(local,'_fold_text',lambda *a,**k:pytest.fail('metin taranmamalı'))
    r=execute_local_action(parse_local_action(query),'--- Sayfa 1 ---\nSözleşme',1,app._physical_pdf_pages,snapshot_current=lambda:1/0)
    assert 'yeniden açın' in r.text and not r.pages


def test_literal_search_fold_map_cooperative_in_single_long_page():
    import pdfchat_local_actions as local
    checks=[]
    def check():
        checks.append(1)
        if len(checks)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):local._fold_map('a'*20000,check=check)
    assert len(checks)==2


def test_chunked_fold_count_matches_python_for_unicode_and_overlaps():
    import random,pdfchat_local_actions as local
    rng=random.Random(2026);alphabet='AaIiİıßSsΣς\n'
    fixtures=[('aaa','aa'),('ßs','ss'),('abßaba','ssab'),('Iİıi','ıi'),('xxx','x')]
    fixtures += [(''.join(rng.choice(alphabet) for _ in range(rng.randrange(50))),''.join(rng.choice(alphabet) for _ in range(rng.randrange(1,5)))) for _ in range(250)]
    for page,term in fixtures:
        needle=local._fold_text(term);expected=local._fold_text(page).count(needle)
        for size in (1,2,3,7,16):assert local._count_folded(page,needle,chunk_size=size)==expected,(page,term,size)


def test_count_fold_chunks_check_while_processing():
    import pdfchat_local_actions as local
    checks=[]
    def check():
        checks.append(1)
        if len(checks)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):local._count_folded('a'*200000,'b',check=check,chunk_size=1000)
    assert len(checks)==3


@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_literal_search_discards_after_scan_before_return(monkeypatch,query,event):
    import pdfchat_local_actions as local
    flag=[False];name='_search' if query.startswith('ara:') else '_page_matches';old=getattr(local,name)
    def changed(*a,**k):
        r=old(*a,**k);flag[0]=True;return r
    monkeypatch.setattr(local,name,changed)
    r=execute_local_action(parse_local_action(query),'--- Sayfa 1 ---\nSözleşme GIZLI.',1,app._physical_pdf_pages,
        cancelled=lambda:flag[0] and event=='cancel',snapshot_current=lambda:not(flag[0] and event=='snapshot'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text and 'toplam 1 kez' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
def test_literal_search_no_disk_ocr_or_network(monkeypatch,query):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    monkeypatch.setattr(fitz,'open',lambda *a,**k:pytest.fail('disk PDF'))
    monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('PDF hash'))
    monkeypatch.setattr(oc,'compare_loaded_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    r=execute_local_action(parse_local_action(query),'--- Sayfa 1 ---\nSözleşme GIZLI.',1,app._physical_pdf_pages,pdf_path='/not-present.pdf',loaded_pdf_sha256='not-checked')
    assert r.pages==(1,) and 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text


@GUI
@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
@pytest.mark.parametrize('state',['normal','record_changed','hash_changed'])
def test_gui_literal_search_snapshot(monkeypatch,query,state):
    import pdfchat_local_actions as local
    w=setup_app(monkeypatch);path='/tmp/search-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSözleşme GIZLI_BIR.\f--- Sayfa 2 ---\nSözleşme GIZLI_IKI.','name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));name='_search' if query.startswith('ara:') else '_page_matches';old=getattr(local,name)
        if state!='normal':
            def changed(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):
                    if state=='record_changed':w.pdfs[path]={**w.pdfs[path]}
                    else:w.pdfs[path]['loaded_pdf_sha256']='1'*64
                return value
            monkeypatch.setattr(local,name,changed)
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert w.history[-1]['sources']==[1,2] and 'disk PDF' in out
        else:assert 'yeniden açın' in out and 'GIZLI_' not in out and 'toplam 2 kez' not in out and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_literal_search_record_changed_at_boundaries(monkeypatch,query,phase):
    import pdfchat_local_actions as local
    w=setup_app(monkeypatch);path='/tmp/search-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSözleşme GIZLI.','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        old=w._record_user_message_for_send if phase=='before_worker' else app.execute_local_action
        def changed(*a,**k):
            result=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        if phase=='before_worker':
            monkeypatch.setattr(w,'_record_user_message_for_send',changed);monkeypatch.setattr(local,'_fold_text',lambda *a,**k:pytest.fail('tarama'));monkeypatch.setattr(local,'_fold_map',lambda *a,**k:pytest.fail('tarama'))
        else:monkeypatch.setattr(app,'execute_local_action',changed)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'GIZLI' not in out and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme'])
def test_gui_literal_search_stop(monkeypatch,query):
    import pdfchat_local_actions as local
    w=setup_app(monkeypatch);path='/tmp/search-no-disk.pdf';started=[];stopped=[];name='_search' if query.startswith('ara:') else '_page_matches';old=getattr(local,name)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSözleşme GIZLI.','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def slow(*a,**k):started.append(1);time.sleep(.4);return old(*a,**k)
        monkeypatch.setattr(local,name,slow);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop():
            if started:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert started and stopped and 'durduruldu' in w.history[-1]['content'] and 'GIZLI' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
@pytest.mark.parametrize('query',['ara: sözleşme','sayfalar: sözleşme','say: sözleşme','yerel özet','hesapla: 1+2','PDF üstverisi','tabloları göster','sayfa 1','bm25: sözleşme','tarihleri listele'])
def test_cross_pdf_explicit_local_commands_never_go_online(monkeypatch,query):
    w=setup_app(monkeypatch)
    try:
        w._cross_pdf_mode=True;monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        monkeypatch.setattr(w,'_start_streaming_worker',lambda *a,**k:pytest.fail('çevrimiçi worker'))
        monkeypatch.setattr(w,'_start_normal_worker',lambda *a,**k:pytest.fail('çevrimiçi worker'))
        monkeypatch.setattr(w,'_start_document_summary',lambda *a,**k:pytest.fail('çevrimiçi özet'))
        monkeypatch.setattr(app.messagebox,'showwarning',lambda *a,**k:pytest.fail('anahtar sorulmamalı'))
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'Çapraz PDF modunu kapatıp' in out and 'çevrimiçi istek yapılmadı' in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_non_overlapping_count_and_unicode_across_real_chunk_boundary():
    import pdfchat_local_actions as local
    page='q'*65535+'İSTANBULßs'+'a'*65533+'aa'
    for term in ('istanbulss','ss','aa','qİs'):
        needle=local._fold_text(term)
        assert local._count_folded(page,needle)==local._fold_text(page).count(needle)


@pytest.mark.parametrize('query',['ara: ışık','sayfalar: ışık','say: ışık'])
def test_literal_search_unverified_page_boundaries_never_claim_progress_page(query):
    messages=[]
    result=execute_local_action(parse_local_action(query),'IŞIK içeren ve sınırları bulunmayan bir metin',3,app._physical_pdf_pages,progress=messages.append)
    assert not result.pages and any('sayfa sınırları bilinmiyor' in m for m in messages)
    assert all('fiziksel sayfa ' not in m for m in messages)


def test_literal_search_matching_unicode_expansion_keeps_original_snippet():
    text='--- Sayfa 1 ---\nStraße ve IŞIK yazısı.'
    r=execute_local_action(parse_local_action('ara: strasse'),text,1,app._physical_pdf_pages)
    assert r.pages==(1,) and 'Straße' in r.text and 'strasse' in r.text
    r=execute_local_action(parse_local_action('say: ss'),text,1,app._physical_pdf_pages)
    assert 'toplam 1 kez' in r.text and r.pages==(1,)


@pytest.mark.parametrize('query',['ara: gizli','sayfalar: gizli','say: gizli'])
@pytest.mark.parametrize('state',['changed','cancelled'])
def test_literal_search_rejects_invalid_snapshot_before_page_splitting(query,state):
    def unexpected_split(_):raise AssertionError('cancel or identity must be checked first')
    result=execute_local_action(parse_local_action(query),'GİZLİ',1,unexpected_split,
        snapshot_current=lambda:state!='changed',cancelled=lambda:state=='cancelled')
    assert not result.pages and ('yeniden açın' in result.text if state=='changed' else 'durduruldu' in result.text)


_LOCAL_INVENTORY_QUERIES=[
 ('başlıkları listele','headings'),('e-postaları listele','candidates'),
 ('tarihleri listele','candidates'),('telefonları listele','candidates'),
 ('bağlantıları listele','candidates'),('sayıları listele','candidates')]
_LOCAL_INVENTORY_TEXT=('--- Sayfa 1 ---\n# GIZLI_BASLIK\n'
                       'GIZLI_I email@example.org 12.05.2025 +90 212 555 12 34 https://example.org 123\f'
                       '--- Sayfa 2 ---\n# GIZLI_IKI\n'
                       'GIZLI_II another@example.org 13.05.2025 +90 212 555 12 35 https://test.org 456')


@pytest.mark.parametrize('query,kind',_LOCAL_INVENTORY_QUERIES)
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_inventory_rejects_invalid_snapshot_before_splitting(query,kind,event):
    assert parse_local_action(query).kind==kind
    def split(_):pytest.fail('invalid snapshot must stop before splitting')
    r=execute_local_action(parse_local_action(query),_LOCAL_INVENTORY_TEXT,2,split,
        cancelled=lambda:event=='cancelled',snapshot_current=lambda:event!='changed')
    assert not r.pages and ('durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('query,kind',_LOCAL_INVENTORY_QUERIES)
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_inventory_rejects_partial_results_when_second_page_starts(query,kind,event):
    flag=[False];messages=[]
    def progress(message):
        messages.append(message)
        if 'sayfa 2/' in message:flag[0]=True
    r=execute_local_action(parse_local_action(query),_LOCAL_INVENTORY_TEXT,2,app._physical_pdf_pages,
        progress=progress,cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text and 'example.org' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text


@pytest.mark.parametrize('query,kind',_LOCAL_INVENTORY_QUERIES)
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_inventory_discards_after_scan_before_return(monkeypatch,query,kind,event):
    import pdfchat_local_actions as local
    flag=[False];name='_headings' if kind=='headings' else '_candidates';old=getattr(local,name)
    def changed(*a,**kw):
        r=old(*a,**kw);flag[0]=True;return r
    monkeypatch.setattr(local,name,changed)
    r=execute_local_action(parse_local_action(query),_LOCAL_INVENTORY_TEXT,2,app._physical_pdf_pages,
        cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text and 'example.org' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text


@pytest.mark.parametrize('query,kind',_LOCAL_INVENTORY_QUERIES)
def test_inventory_offline_and_unknown_boundaries(monkeypatch,query,kind):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    for mod,name in [(fitz,'open'),(ix,'_hash_file'),(oc,'compare_loaded_page'),(app,'call_api'),(app,'_get_hf_tokenizer')]:
        monkeypatch.setattr(mod,name,lambda *a,**kw:pytest.fail('disk, OCR, API veya tokenizer'))
    text='''# Gizli başlık\nabc@example.org 12.05.2025 +90 212 555 12 34 https://test.org 456'''
    messages=[];r=execute_local_action(parse_local_action(query),text,3,app._physical_pdf_pages,progress=messages.append,pdf_path='/invalid.pdf')
    assert not r.pages and 'Sayfa konumu bilinmiyor' in r.text and 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text
    assert any('sayfa sınırları bilinmiyor' in m for m in messages)


@GUI
@pytest.mark.parametrize('query,kind',_LOCAL_INVENTORY_QUERIES)
@pytest.mark.parametrize('state',['normal','changed_before_worker','changed_before_delivery','stop'])
def test_gui_inventory_snapshot_and_stop(monkeypatch,query,kind,state):
    w=setup_app(monkeypatch);path='/tmp/inventory-no-disk.pdf';started=[]
    try:
        w.pdfs[path]={'text':_LOCAL_INVENTORY_TEXT,'name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=w._record_user_message_for_send if state=='changed_before_worker' else app.execute_local_action
        if state in ('changed_before_worker','changed_before_delivery'):
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            if state=='changed_before_worker':monkeypatch.setattr(w,'_record_user_message_for_send',changed)
            else:monkeypatch.setattr(app,'execute_local_action',changed)
        if state=='stop':
            def slow(*a,**kw):started.append(1);time.sleep(.35);return old(*a,**kw)
            monkeypatch.setattr(app,'execute_local_action',slow)
            def stop():
                if started:w.send_btn.invoke()
                else:w.after(20,stop)
            w.after(20,stop)
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert w.history[-1]['sources'] and 'disk PDF' in out
        else:assert not w.history[-1]['sources'] and 'GIZLI' not in out and ('durduruldu' in out if state=='stop' else 'yeniden açın' in out)
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_inventory_long_url_candidate_and_context_are_bounded():
    text='--- Sayfa 1 ---\nÖNCE https://example.org/'+('x'*200000)+' SONRA'
    r=execute_local_action(parse_local_action('bağlantıları listele'),text,1,app._physical_pdf_pages)
    assert r.pages==(1,) and 'ÖNCE' in r.text and 'SONRA' in r.text
    assert '[aday kısaltıldı]' in r.text and len(r.text)<1500


def test_heading_loop_checks_cancellation_within_page():
    checks=[]
    def check():
        checks.append(1)
        if len(checks)==3:raise InterruptedError()
    import pdfchat_local_actions as local
    with pytest.raises(InterruptedError):local._headings(['sıradan satır\n'*3000],True,check=check)


_LOCAL_TEXT_QUERIES=[
 ('sayfa 1','page'),('1-2. sayfaları göster','range'),
 ('sayfa 1-2 arasında metnin tamamını aktar','range_full'),('sayfa 1 metni: 1-20','page_text_slice'),
 ('belge kaç sayfa?','stats'),('kelime sayısı','stats'),('karakter sayısı','stats'),('belge istatistikleri','stats')]
_LOCAL_TEXT_PDF='--- Sayfa 1 ---\nGIZLI_BIR sözcükler\f--- Sayfa 2 ---\nGIZLI_IKI ve bilgiler'


@pytest.mark.parametrize('query,kind',_LOCAL_TEXT_QUERIES)
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_loaded_text_action_rejects_invalid_identity_before_split(query,kind,event):
    assert parse_local_action(query).kind==kind
    def split(_):pytest.fail('invalid identity must stop before page splitting')
    r=execute_local_action(parse_local_action(query),_LOCAL_TEXT_PDF,2,split,
        cancelled=lambda:event=='cancelled',snapshot_current=lambda:event!='changed')
    assert not r.pages and ('durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('query,kind',_LOCAL_TEXT_QUERIES)
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_loaded_text_action_discards_completed_result(monkeypatch,query,kind,event):
    import pdfchat_local_actions as local
    changed=[False];old=local._loaded_text_action
    def wrapped(*a,**kw):
        r=old(*a,**kw);changed[0]=True;return r
    monkeypatch.setattr(local,'_loaded_text_action',wrapped)
    r=execute_local_action(parse_local_action(query),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,
        cancelled=lambda:changed[0] and event=='cancelled',snapshot_current=lambda:not(changed[0] and event=='changed'))
    assert changed[0] and not r.pages and 'GIZLI' not in r.text and 'sayısı:' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text


@pytest.mark.parametrize('query',['1-2. sayfaları göster','sayfa 1-2 arasında metnin tamamını aktar','kelime sayısı','karakter sayısı','belge istatistikleri'])
@pytest.mark.parametrize('event',['changed','cancelled'])
def test_loaded_text_action_discards_partial_result_when_second_page_starts(query,event):
    flag=[False]
    def progress(msg):
        if 'sayfa 2/' in msg:flag[0]=True
    r=execute_local_action(parse_local_action(query),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,
        progress=progress,cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text and 'sayısı:' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text


@pytest.mark.parametrize('query,kind',_LOCAL_TEXT_QUERIES)
def test_loaded_text_action_no_disk_ocr_network_or_tokenizer(monkeypatch,query,kind):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    for module,name in [(fitz,'open'),(ix,'_hash_file'),(oc,'compare_loaded_page'),(app,'call_api'),(app,'_get_hf_tokenizer')]:
        monkeypatch.setattr(module,name,lambda *a,**kw:pytest.fail('disk, OCR, API veya tokenizer'))
    r=execute_local_action(parse_local_action(query),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,pdf_path='/invalid.pdf')
    assert 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text
    if kind=='page_text_slice':assert r.text.partition('\n\n')[2]=='GIZLI_BIR sözcükler'


def test_streaming_word_count_matches_legacy_unicode_and_chunk_boundaries():
    import random,re,pdfchat_local_actions as local
    rng=random.Random(87411);alphabet='abÇıİß_９³é\u0301😀 \n.\u200d'
    cases=['', 'a'*65535+'界'+'b'*65540,'a__b e\u0301 é','😀'*65535+'é']
    cases += [''.join(rng.choice(alphabet) for _ in range(rng.randrange(0,100))) for _ in range(250)]
    for text in cases:
        expected=len(re.findall(r'\b\w+\b',text,re.UNICODE))
        for size in (1,2,3,7,16,65536):assert local._stats_word_count(text,chunk_size=size)==expected,(text[:100],size)


def test_page_digest_checks_during_large_page():
    import pdfchat_local_actions as local
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):local._page_text_digest('GIZLI'*100000,check=check)
    assert len(calls)==3


@GUI
@pytest.mark.parametrize('query,kind',_LOCAL_TEXT_QUERIES)
@pytest.mark.parametrize('state',['normal','changed_before_worker','changed_before_delivery','stop'])
def test_gui_loaded_text_action_snapshot_and_stop(monkeypatch,query,kind,state):
    w=setup_app(monkeypatch);path='/tmp/loaded-text-no-disk.pdf';started=[]
    try:
        w.pdfs[path]={'text':_LOCAL_TEXT_PDF,'name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=w._record_user_message_for_send if state=='changed_before_worker' else app.execute_local_action
        if state in ('changed_before_worker','changed_before_delivery'):
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            if state=='changed_before_worker':monkeypatch.setattr(w,'_record_user_message_for_send',changed)
            else:monkeypatch.setattr(app,'execute_local_action',changed)
        if state=='stop':
            def slow(*a,**kw):started.append(1);time.sleep(.35);return old(*a,**kw)
            monkeypatch.setattr(app,'execute_local_action',slow)
            def stop():
                if started:w.send_btn.invoke()
                else:w.after(20,stop)
            w.after(20,stop)
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in out
        else:assert not w.history[-1]['sources'] and 'GIZLI' not in out and 'sayısı:' not in out and ('durduruldu' in out if state=='stop' else 'yeniden açın' in out)
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_stats_on_multiple_unicode_pages_equals_legacy_join_count():
    import re,random,pdfchat_local_actions as local
    rng=random.Random(92881);alpha='abcıİé_𝟠\u0301😀 \n.'
    for _ in range(100):
        pages=[''.join(rng.choice(alpha) for _ in range(rng.randrange(40))) for _ in range(rng.randrange(1,7))]
        old='\n'.join(pages)
        result=local._loaded_text_action(LocalAction('stats','all'),pages,True,len(pages))
        assert f'yaklaşık kelime sayısı: {len(re.findall(r"\b\w+\b",old))}' in result.text
        assert f'karakter sayısı (boşluklar dahil): {len(old)}' in result.text


@pytest.mark.parametrize('query',['sayfa 1','sayfa 1 metni: 1-5','sayfa 1-1 arasında metnin tamamını aktar'])
@pytest.mark.parametrize('event',['cancelled','changed'])
def test_page_digest_interrupt_discards_text_and_sources(monkeypatch,query,event):
    import pdfchat_local_actions as local
    flag=[False];old=local._page_text_digest
    def interrupted(body,*,check):
        def check2():
            flag[0]=True;check()
        return old(body,check=check2)
    monkeypatch.setattr(local,'_page_text_digest',interrupted)
    text='--- Sayfa 1 ---\nGIZLI'+('x'*100000)
    r=execute_local_action(parse_local_action(query),text,1,app._physical_pdf_pages,
        cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text and ('durduruldu' in r.text if event=='cancelled' else 'yeniden açın' in r.text)


class _LocalBm25Fake:
    is_ready=True
    def __init__(self, callback=lambda:None):self.calls=0;self.callback=callback
    def get_top_chunks(self,query,top_k=5):
        self.calls+=1;self.callback()
        return [(0,0,2.0,'GIZLI BM25 parçası'),(1,1,1.0,'GIZLI ikinci parça')]


@pytest.mark.parametrize('event',['changed','cancelled'])
def test_local_bm25_rejects_stale_identity_before_split_and_ranking(event):
    index=_LocalBm25Fake()
    def split(_):pytest.fail('invalid snapshot must stop before splitting')
    r=execute_local_action(parse_local_action('bm25: gizli'),_LOCAL_TEXT_PDF,2,split,bm25_index=index,
        cancelled=lambda:event=='cancelled',snapshot_current=lambda:event!='changed')
    assert not r.pages and index.calls==0 and ('durduruldu' in r.text if event=='cancelled' else 'yeniden' in r.text)


@pytest.mark.parametrize('event',['changed','cancelled'])
def test_local_bm25_discards_result_if_identity_changes_during_scoring(event):
    changed=[False];index=_LocalBm25Fake(lambda:changed.__setitem__(0,True));progress=[]
    r=execute_local_action(parse_local_action('bm25: gizli'),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,bm25_index=index,
        progress=progress.append,cancelled=lambda:changed[0] and event=='cancelled',snapshot_current=lambda:not(changed[0] and event=='changed'))
    assert index.calls==1 and progress and not r.pages and 'GIZLI' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden' in r.text


@pytest.mark.parametrize('event',['changed','cancelled'])
def test_local_bm25_discards_completed_result_before_delivery(monkeypatch,event):
    import pdfchat_local_actions as local
    flag=[False];old=local._bm25
    def wrapped(*a,**kw):
        result=old(*a,**kw);flag[0]=True;return result
    monkeypatch.setattr(local,'_bm25',wrapped)
    index=_LocalBm25Fake();r=execute_local_action(parse_local_action('bm25: gizli'),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,bm25_index=index,
        cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
    assert flag[0] and not r.pages and 'GIZLI' not in r.text
    assert 'durduruldu' in r.text if event=='cancelled' else 'yeniden' in r.text


def test_local_bm25_caps_misbehaving_index_results_and_discloses_scope(monkeypatch):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    for module,name in [(fitz,'open'),(ix,'_hash_file'),(oc,'compare_loaded_page'),(app,'call_api'),(app,'_get_hf_tokenizer')]:
        monkeypatch.setattr(module,name,lambda *a,**kw:pytest.fail('disk, yeni OCR, API veya HF tokenizer'))
    class Index:
        is_ready=True
        def get_top_chunks(self,q,top_k):return [(i,0,1.0,f'ADAY_{i}') for i in range(20)]
    r=execute_local_action(parse_local_action('bm25: aday'),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,bm25_index=Index())
    assert r.pages==(1,) and 'ADAY_4' in r.text and 'ADAY_5' not in r.text
    assert 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text and 'tablo' in r.text.lower()


@GUI
@pytest.mark.parametrize('state',['normal','unbound','wrong_bound_text','wrong_bound_index','no_index','record_changed_before_worker',
                                  'index_changed_during_scoring','bound_text_changed_during_scoring','record_changed_before_delivery','copied_record_before_send','stop'])
def test_gui_bm25_binding_snapshot_and_cancel(monkeypatch,state):
    w=setup_app(monkeypatch);path='/tmp/bm25-no-disk.pdf';started=[];index=_LocalBm25Fake()
    try:
        record={'text':_LOCAL_TEXT_PDF,'name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64,'bm25_index':index,
                '_bm25_bound_index':index,'_bm25_bound_text':_LOCAL_TEXT_PDF}
        record['_bm25_bound_record_id']=id(record)
        if state=='copied_record_before_send':record={**record}
        if state=='unbound':record.pop('_bm25_bound_index');record.pop('_bm25_bound_text')
        if state=='wrong_bound_text':record['_bm25_bound_text']='eski metin'
        if state=='wrong_bound_index':record['_bm25_bound_index']=_LocalBm25Fake()
        if state=='no_index':record['bm25_index']=None
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        if state=='record_changed_before_worker':
            old=w._record_user_message_for_send
            def changed(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            monkeypatch.setattr(w,'_record_user_message_for_send',changed)
        if state in ('index_changed_during_scoring','bound_text_changed_during_scoring'):
            def change_index():
                with app.lock_mgr.acquire('pdf'):
                    if state=='index_changed_during_scoring':w.pdfs[path]['bm25_index']=_LocalBm25Fake()
                    else:w.pdfs[path]['_bm25_bound_text']='değişti'
            index.callback=change_index
        if state=='record_changed_before_delivery':
            old=app.execute_local_action
            def after(*a,**kw):
                result=old(*a,**kw)
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
                return result
            monkeypatch.setattr(app,'execute_local_action',after)
        if state=='stop':
            def slow():started.append(1);time.sleep(.35)
            index.callback=slow
            def stop():
                if started:w.send_btn.invoke()
                else:w.after(20,stop)
            w.after(20,stop)
        w.chat_box.insert('1.0','bm25: gizli');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert w.history[-1]['sources']==[1,2] and 'GIZLI' in out and 'disk PDF' in out
        elif state=='no_index':assert not w.history[-1]['sources'] and 'hazır değil' in out and index.calls==0
        else:
            assert not w.history[-1]['sources'] and 'GIZLI' not in out
            assert 'durduruldu' in out if state=='stop' else ('değişti' in out or 'doğrulanamadı' in out)
            if state in ('unbound','wrong_bound_text','wrong_bound_index','record_changed_before_worker','copied_record_before_send'):assert index.calls==0
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


def test_local_bm25_scoring_error_does_not_swallow_cancel_or_changed_identity():
    for event in ('cancelled','changed'):
        flag=[False]
        class Index:
            is_ready=True
            def get_top_chunks(self,*a,**kw):flag[0]=True;raise RuntimeError('scoring failure')
        r=execute_local_action(parse_local_action('bm25: gizli'),_LOCAL_TEXT_PDF,2,app._physical_pdf_pages,bm25_index=Index(),
            cancelled=lambda:flag[0] and event=='cancelled',snapshot_current=lambda:not(flag[0] and event=='changed'))
        assert not r.pages and ('durduruldu' in r.text if event=='cancelled' else 'yeniden' in r.text)


@GUI
def test_gui_bm25_rejects_index_losing_readiness_during_scoring(monkeypatch):
    w=setup_app(monkeypatch);path='/tmp/bm25-readiness.pdf';index=_LocalBm25Fake()
    try:
        record={'text':_LOCAL_TEXT_PDF,'name':'x.pdf','pages':2,'bm25_index':index,'_bm25_bound_index':index,'_bm25_bound_text':_LOCAL_TEXT_PDF}
        record['_bm25_bound_record_id']=id(record)
        w.pdfs[path]=record;w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def lose_readiness():index.is_ready=False
        index.callback=lose_readiness
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0','bm25: gizli');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert not w.history[-1]['sources'] and 'GIZLI' not in w.history[-1]['content'] and 'indeksi değişti' in w.history[-1]['content']
    finally:w.destroy()

@GUI
def test_destroy_cancels_root_and_child_timers(monkeypatch):
    """Destroyed roots must not leave Tcl callbacks for deleted commands."""
    w = setup_app(monkeypatch)
    child = w.chat_box
    root_job = w.after(30000, lambda: None)
    child_job = child.after(30000, lambda: None)
    tk = w.tk
    assert root_job in tk.splitlist(tk.call('after', 'info'))
    assert child_job in tk.splitlist(tk.call('after', 'info'))
    w.destroy()
    pending = tk.splitlist(tk.call('after', 'info'))
    assert root_job not in pending and child_job not in pending
    assert app.UINotifier._app is None and app.UINotifier._status_method is None


@GUI
def test_destroy_does_not_cancel_other_root_timers(monkeypatch):
    """Timer cleanup must be limited to the destroyed Tcl interpreter."""
    first = setup_app(monkeypatch)
    second = setup_app(monkeypatch)
    try:
        fired = []
        job = second.after(10, lambda: fired.append(True))
        first.destroy()
        assert app.UINotifier._app is second
        assert job in second.tk.splitlist(second.tk.call('after', 'info'))
        wait_for(second, lambda: bool(fired), timeout=3)
    finally:
        second.destroy()


# ── Çeviri paketi onayı: data klasörü tek doğruluktur (2026-11-09) ──

def _sahte_paket_kur(sistem, cift='tr_en'):
    paket = Path(sistem) / 'translate' / cift
    (paket / 'model').mkdir(parents=True, exist_ok=True)
    (paket / 'model' / 'model.bin').write_bytes(b'm' * 64)
    (paket / 'sentencepiece.model').write_bytes(b's' * 32)


class _SahteCeviriMotoru:
    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        return 'PAGE TEXT IN ENGLISH', f'{kaynak}->{hedef}'

    def kapat(self):
        pass


@GUI
def test_sayfa_metni_ceviri_paket_data_klasorunde_ise_onay_sorulmaz(monkeypatch, tmp_path):
    """'sayfa N metnini ingilizce yaz': paket data klasöründeyse DOĞRUDAN çeviri.

    Kullanıcı kuralı (2026-11-09): paket önceden data/system/translate altına
    kurulmuşsa uygulama indirme onayı SORMAZ; diski denetleyip yerel motoru
    başlatır. Ağ ve indirme yolları hiç açılmamalı.
    """
    w = setup_app(monkeypatch)
    try:
        sistem = tmp_path / 'system'
        _sahte_paket_kur(sistem)
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(sistem))
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: pytest.fail('paket data klasöründeyken onay sorulmamalı'))
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda *a, **k: pytest.fail('paket varken indirme denenmemeli'))
        monkeypatch.setattr(app, '_YerelCeviri', _SahteCeviriMotoru)
        w.chat_box.insert('1.0', 'sayfa 1 metnini ingilizce yaz')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert w.history[-1]['model'] == 'yerel-ceviri'
        assert 'PAGE TEXT IN ENGLISH' in w.history[-1]['content']
        assert w.history[-1]['sources'] == [1]
    finally:
        w.destroy()


@GUI
def test_sayfa_metni_ceviri_paket_yoksa_bir_kez_sorar_onay_verilmeyince_indirmez(monkeypatch, tmp_path):
    """Paket data klasöründe yoksa tam olarak BİR KEZ sorulur; reddedilirse
    ne indirme ne çeviri başlar, sohbete neden bildirilir."""
    w = setup_app(monkeypatch)
    try:
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))  # boş: paket yok
        sorulan = []

        def sahte_onay(*a, **k):
            sorulan.append(a)
            return False

        monkeypatch.setattr(app.messagebox, 'askyesno', sahte_onay)
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda *a, **k: pytest.fail('onay yokken indirme başlamamalı'))

        class _OlmayanMotor:
            def cevir(self, *a, **k):
                pytest.fail('onay yokken çeviri başlamamalı')

            def kapat(self):
                pass

        monkeypatch.setattr(app, '_YerelCeviri', _OlmayanMotor)
        w.chat_box.insert('1.0', 'sayfa 1 metnini ingilizce yaz')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert len(sorulan) == 1
        assert 'onaylanmadı' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_sayfa_metni_ceviri_onay_verilirse_bir_kez_indirir_ve_cevirir(monkeypatch, tmp_path):
    """Paket yok ama kullanıcı onayladı: tek çift pinli zincirle indirilir,
    çeviri aynı istekte tamamlanır."""
    w = setup_app(monkeypatch)
    try:
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))  # boş: paket yok
        sorulan, indirilen = [], []

        def sahte_onay(*a, **k):
            sorulan.append(a)
            return True

        monkeypatch.setattr(app.messagebox, 'askyesno', sahte_onay)

        def sahte_indir(cift, progress=None):
            indirilen.append(cift)
            return 'indirildi'

        monkeypatch.setattr(app, '_ceviri_paket_indir', sahte_indir)
        monkeypatch.setattr(app, '_YerelCeviri', _SahteCeviriMotoru)
        w.chat_box.insert('1.0', 'sayfa 1 metnini ingilizce yaz')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert sorulan.count(sorulan[0]) == len(sorulan) and len(sorulan) == 1
        assert indirilen == ['tr_en']
        assert 'PAGE TEXT IN ENGLISH' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_serbest_cumle_cevirisi_bagimsiz_cevirir(monkeypatch, tmp_path):
    """'"The test passed." türkçeye çevir' → belge/bağlam YOK, yalnız verilen
    cümle çevrilir; paket data klasöründe olduğundan onay sorulmaz."""
    w = setup_app(monkeypatch)
    try:
        sistem = tmp_path / 'system'
        _sahte_paket_kur(sistem, 'en_tr')
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(sistem))
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: pytest.fail('paket data klasöründeyken onay sorulmamalı'))
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda *a, **k: pytest.fail('paket varken indirme denenmemeli'))
        monkeypatch.setattr(app, '_YerelCeviri', _SahteCeviriMotoru)
        w.chat_box.insert('1.0', '"The test passed." türkçeye çevir')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert w.history[-1]['model'] == 'yerel-ceviri'
        assert 'PAGE TEXT IN ENGLISH' in w.history[-1]['content']
        assert 'yerel motor' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_serbest_ceviri_cumle_verilmemisse_yol_gosterir(monkeypatch, tmp_path):
    """'verilen ingilizce cümleyi türkçeye çevir' → ekstraktif seçki/çeviri
    DENENMEZ; sohbete cümlenin nasıl verileceği yazılır."""
    w = setup_app(monkeypatch)
    try:
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
        monkeypatch.setattr(app, '_YerelCeviri', _SahteCeviriMotoru)
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda *a, **k: pytest.fail('cümle yokken çeviri başlamamalı'))
        w.chat_box.insert('1.0', 'verilen ingilizce cümleyi türkçeye çevir')
        w._send()
        wait_for(w, lambda: len(w.history) == 2)
        assert w.history[-1]['model'] == 'yerel'
        assert 'Çevrilecek cümle bulunamadı' in w.history[-1]['content']
        assert 'türkçeye çevir' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_sorgu_duzenle_dugmesi_girise_geri_cagirir(monkeypatch):
    """Kullanıcı balonundaki 'düzenle' düğmesi sorguyu giriş kutusuna alır;
    gönderilmiş mesaj sohbetten silinmez."""
    w = setup_app(monkeypatch)
    try:
        # _add_msg yolu Sil/Düzenle düğmelerini yalnız mesaj geçmişte
        # kayıtlıyken kurar; gerçek akışta kayıt önce yapılır.
        w.history.append({'role': 'user', 'content': 'eski sorgu metni'})
        w._add_msg('user', 'eski sorgu metni')
        bulunan = []

        def _topla(wdg):
            for c in wdg.winfo_children():
                try:
                    if isinstance(c, app.ctk.CTkButton) and c.cget('text') == '✎ Düzenle':
                        bulunan.append(c)
                except Exception:
                    pass
                _topla(c)

        _topla(w.msg_area)
        assert bulunan, 'kullanıcı balonunda ✎ Düzenle düğmesi yok'
        bulunan[-1].invoke()
        assert 'eski sorgu metni' in w.chat_box.get('1.0', 'end').strip()
    finally:
        w.destroy()


@GUI
def test_yukari_tusu_sorgu_gecmisini_geri_cagirir(monkeypatch):
    """Giriş kutusunda ↑ sorgu geçmişini geri çağırır; düzenleyip yeniden
    göndermek için zemin (mevcut özellik — sınanmıyordu)."""
    w = setup_app(monkeypatch)
    try:
        w._query_history = ['eski', 'yeni']
        assert w._on_history_navigate(-1) == 'break'
        assert w.chat_box.get('1.0', 'end').strip() == 'yeni'
        assert w._on_history_navigate(-1) == 'break'
        assert w.chat_box.get('1.0', 'end').strip() == 'eski'
        assert w._on_history_navigate(1) == 'break'
        assert w.chat_box.get('1.0', 'end').strip() == 'yeni'
    finally:
        w.destroy()


@GUI
def test_sorgu_duzenle_rebuild_yolunda_da_calisir(monkeypatch):
    """_rebuild_chat_ui → _render_msg_widget yolundaki 'düzenle' düğmesi de
    çalışmalı (2026-11-09 kullanıcı koşumu: NameError 'text' — düğme her iki
    render yolunda da kuruluşta değerlendirilir, tek değişken hatası ikisini
    de düşürür)."""
    w = setup_app(monkeypatch)
    try:
        w._rebuild_chat_ui([
            {'role': 'user', 'content': 'geçmişteki sorgu'},
            {'role': 'assistant', 'content': 'yanıt metni'},
        ])
        w.update()
        bulunan = []

        def _topla(wdg):
            for c in wdg.winfo_children():
                try:
                    if isinstance(c, app.ctk.CTkButton) and c.cget('text') == '✎ Düzenle':
                        bulunan.append(c)
                except Exception:
                    pass
                _topla(c)

        _topla(w.msg_area)
        assert bulunan, 'rebuild yolunda ✎ Düzenle düğmesi yok'
        bulunan[-1].invoke()
        assert 'geçmişteki sorgu' in w.chat_box.get('1.0', 'end').strip()
    finally:
        w.destroy()
