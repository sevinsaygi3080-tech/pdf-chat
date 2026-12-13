"""Real PDF opening, page identity and independent index worker regressions."""
import threading
import types

import fitz
import json
import pytest

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app
from pdfchat_chunking import split_document_chunks


def make_pages(path):
    with fitz.open() as doc:
        doc.new_page()  # blank first page is deliberately significant
        p = doc.new_page()
        p.insert_text((72, 72), 'PAGE TWO HAS A DISTINCT CONTENT AND RELEVANT INFORMATION. ' * 2)
        doc.new_page()  # blank middle page
        p = doc.new_page()
        p.insert_text((72, 72), 'PAGE FOUR HAS ANOTHER DISTINCT ENDING AND RELEVANT INFORMATION. ' * 2)
        doc.save(str(path))


def test_pdf_cache_does_not_reuse_legacy_flat_universal_cache(tmp_path, monkeypatch):
    path = tmp_path / 'four.pdf'
    make_pages(path)
    cache = {}
    monkeypatch.setattr(aux, '_pdf_cache', cache)
    monkeypatch.setattr(aux, 'DISKCACHE_PATCH_AVAILABLE', False)
    cache[aux._get_cache_key(str(path))] = ('legacy flattened', 4)
    legacy_key='pdf-pages-v2:'+aux._get_cache_key(str(path))
    cache[legacy_key]=('legacy v2 pages',4)
    result, pages = aux.read_pdf_cached(str(path))
    assert pages == 4 and 'legacy flattened' not in result
    assert [f'--- Sayfa {n} ---' in result for n in range(1, 5)] == [True] * 4
    assert result.split('\f')[0].strip() == '--- Sayfa 1 ---'
    assert 'PAGE TWO' in result.split('\f')[1]
    assert result.split('\f')[2].strip() == '--- Sayfa 3 ---'
    assert 'PAGE FOUR' in result.split('\f')[3]
    _,_,new_key=aux._pdf_text_cache_identity(str(path))
    assert new_key in cache
    aux.invalidate_pdf_cache(str(path))
    assert new_key not in cache
    assert aux._get_cache_key(str(path)) in cache and legacy_key in cache  # eski önbelleğe dokunulmaz


@pytest.mark.parametrize('splitter', [split_document_chunks])
def test_chunk_splitters_keep_empty_leading_and_middle_pages(splitter):
    text = ('--- Sayfa 1 ---\n\f--- Sayfa 2 ---\nSecond page content.\f'
            '--- Sayfa 3 ---\n\f--- Sayfa 4 ---\nFourth page content.')
    chunks, mapping = splitter(text)
    assert any(p == 1 and 'Second page' in c for c, p in zip(chunks, mapping))
    assert any(p == 3 and 'Fourth page' in c for c, p in zip(chunks, mapping))
    assert not any('--- Sayfa' in c for c in chunks)
    marked = text.replace('\f', '\n\n')
    chunks, mapping = splitter(marked)
    assert any(p == 1 and 'Second page' in c for c, p in zip(chunks, mapping))
    assert any(p == 3 and 'Fourth page' in c for c, p in zip(chunks, mapping))


def test_summary_keeps_original_page_numbers_when_pages_are_blank():
    text = ('--- Sayfa 1 ---\n\n--- Sayfa 2 ---\nSecond page text.\n\n'
            '--- Sayfa 3 ---\n\n--- Sayfa 4 ---\nFourth page text.')
    result = app.ChatEngine('ollama', '', 'test')._balanced_sampling_context('özetle', 1000, text)
    assert '--- Sayfa 2 ---\nSecond page text.' in result
    assert '--- Sayfa 4 ---\nFourth page text.' in result


def test_pdf_chosen_via_multiformat_loader_keeps_actual_page_numbers(tmp_path, monkeypatch):
    path = tmp_path / 'four.pdf'
    make_pages(path)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'data'))
    monkeypatch.setattr(app, 'read_pdf_cached', aux.read_pdf_cached)
    monkeypatch.setattr(aux, '_pdf_cache', {})
    monkeypatch.setattr(aux, 'DISKCACHE_PATCH_AVAILABLE', False)
    monkeypatch.setattr(app, '_is_scanned_pdf', lambda *args: False)
    monkeypatch.setattr(app, '_needs_page_ocr', lambda *args: False)
    class Window:
        _prepare_structured_pdf_text = staticmethod(app.App._prepare_structured_pdf_text)
        _refine_pdf_text_background = app.App._refine_pdf_text_background
        _loading_cancelled = False
        _show_prog_indeterminate = None
        _hide_prog = None
        def __init__(self): self.ready = None
        def after(self, delay, fn, *args):
            if fn == self._pdf_ready: self.ready = args
        def _check_document_size_or_warn(self, p): return True
        def _check_pdf_size_or_warn(self, p): return True
        def _check_pdf_pages_or_warn(self, p, n): return True
        def _copy_pdf_to_user_dir(self, p): return p
        def _pdf_ready(self, *args): pass
        def _process_single_pdf(self, p): app.App._process_single_pdf(self, p)
    w = Window()
    app.App._process_single_document(w, str(path))
    assert w.ready is not None
    text, pages = w.ready[1], w.ready[2]
    assert pages == 4
    page_text = text.split('\f')
    assert len(page_text) == 4
    assert 'PAGE TWO' in page_text[1] and 'PAGE FOUR' in page_text[3]
    assert all(f'--- Sayfa {n} ---' in page_text[n-1] for n in range(1, 5))


def test_semantic_worker_starts_before_slow_bm25_finishes(monkeypatch):
    entered_bm = threading.Event()
    release_bm = threading.Event()
    entered_sem = threading.Event()
    sem_saved = threading.Event()
    bm_saved = threading.Event()
    bm_finished = threading.Event()
    class BM:
        def __init__(self, lemmatizer): self.is_ready = False
        def build(self, text):
            entered_bm.set()
            if not release_bm.wait(5): raise RuntimeError('test timeout')
            self.is_ready = True
            bm_finished.set()
    class Semantic:
        is_ready = True
        def build(self, text): entered_sem.set()
    monkeypatch.setattr(app, 'SEMANTIC_SEARCH_AVAILABLE', True)
    monkeypatch.setattr(app, 'BM25PageIndex', BM)
    monkeypatch.setattr(app, 'SemanticIndex', Semantic)
    monkeypatch.setattr(app, '_lemmatizer', types.SimpleNamespace(_ensure_loaded=lambda: True, _loading=False))
    monkeypatch.setattr(app, 'load_index_from_disk', lambda *args: None)
    def fake_save(*args, **kwargs):
        if args[2] == 'semantic': sem_saved.set()
        if args[2] == 'bm25': bm_saved.set()
        return True
    monkeypatch.setattr(app, 'save_index_to_disk', fake_save)
    class Window:
        _start_document_indexes = app.App._start_document_indexes
        _build_bm25_index = app.App._build_bm25_index
        _build_semantic_index = app.App._build_semantic_index
        def __init__(self): self.pdfs = {'doc.pdf': {'text': 'document text'}}
    w = Window()
    try:
        w._start_document_indexes('doc.pdf', 'document text')
        assert entered_bm.wait(5)
        assert entered_sem.wait(5), 'semantic index was blocked on BM25'
        assert not bm_finished.is_set()
    finally:
        release_bm.set()
        assert bm_finished.wait(5)
        assert bm_saved.wait(5)
        assert sem_saved.wait(5)
    assert 'semantic_index' in w.pdfs['doc.pdf']


def test_semantic_empty_index_is_not_marked_ready(monkeypatch):
    class Empty:
        is_ready = False
        def build(self, text): pass
    monkeypatch.setattr(app, 'SEMANTIC_SEARCH_AVAILABLE', True)
    monkeypatch.setattr(app, 'SemanticIndex', Empty)
    monkeypatch.setattr(app, 'load_index_from_disk', lambda *a: None)
    monkeypatch.setattr(app, 'save_index_to_disk', lambda *a, **kwargs: pytest.fail('empty index was saved'))
    w = types.SimpleNamespace(pdfs={'p': {'text': 'text'}})
    app.App._build_semantic_index(w, 'p', 'text')
    assert 'semantic_index' not in w.pdfs['p']


def test_bm25_build_memoizes_each_repeated_word_without_changing_tokens():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    class Lemmatizer:
        def __init__(self): self.calls = []
        def get_stem(self, word): self.calls.append(word); return word
    lemmatizer = Lemmatizer()
    index = aux.BM25PageIndexFast(lemmatizer)
    index.build(('kitap mercan ' * 15) + '\f' + ('kitap deniz mercan ' * 15))
    assert index.is_ready
    assert lemmatizer.calls.count('kitap') == 1
    assert lemmatizer.calls.count('mercan') == 1
    assert lemmatizer.calls.count('deniz') == 1
    assert index.get_top_chunks('kitap', 10)


def test_keyword_and_map_reduce_and_page_fetch_keep_blank_page_numbers(monkeypatch):
    text = ('--- Sayfa 1 ---\n\n--- Sayfa 2 ---\nSecond UNIQUEANSWER information.\n\n'
            '--- Sayfa 3 ---\n\n--- Sayfa 4 ---\nFourth LASTANSWER information.')
    e = app.ChatEngine('ollama', '', 'test')
    monkeypatch.setattr(e, '_extract_keywords', lambda q: (['lastanswer'], {'lastanswer'}))
    context = e._keyword_smart_context('lastanswer', 1000, text)
    assert '--- Sayfa 4 ---\nFourth LASTANSWER information.' in context
    assert e.extract_specific_page(text, 1) == ''
    assert 'Second' in e.extract_specific_page(text, 2)
    assert e.extract_specific_page(text, 3) == ''
    assert 'Fourth' in e.extract_specific_page(text, 4)
    page_list, _ = e._split_pages(text)
    assert len(page_list) == 4 and page_list[0] == '' and page_list[2] == ''
    chunks = e._split_into_chunks(text, model_limit=8192)
    assert '--- Sayfa 4 ---\nFourth LASTANSWER' in chunks[0]['text']


def test_scanned_detection_accounts_for_blank_pages():
    text = ('--- Sayfa 1 ---\n\n--- Sayfa 2 ---\n' + 't' * 100 +
            '\n\n--- Sayfa 3 ---\n\n--- Sayfa 4 ---\n')
    assert app._is_scanned_pdf(text, 4)


def test_semantic_build_preserves_page_ids_and_limits_batch(monkeypatch):
    if not app.SEMANTIC_SEARCH_AVAILABLE:
        pytest.skip('FastEmbed unavailable')
    import numpy as np
    seen = {}
    class Embedding:
        def embed(self, docs, batch_size):
            seen['batch_size'] = batch_size
            return iter([np.array([1., 0.]) for _ in docs])
    index = app.SemanticIndex.__new__(app.SemanticIndex)
    index.model = Embedding()
    index._faiss_index = None
    index._faiss_norm = False
    monkeypatch.setattr(app, '_FAISS_AVAILABLE', False)
    text = '--- Sayfa 1 ---\n\f--- Sayfa 2 ---\nSecond valid page text.'
    index.build(text)
    assert index.is_ready and seen['batch_size'] == 16
    assert any(p == 1 and 'Second valid' in chunk for chunk, p in zip(index._chunks, index._page_map))


def test_summary_retriever_log_is_visible_at_info_level(monkeypatch):
    seen = []
    monkeypatch.setattr(app.log, 'info', lambda message, *args: seen.append(message % args))
    e = app.ChatEngine('ollama', '', 'test')
    result = e.smart_context('Bu belge ne hakkında?', 120, '--- Sayfa 1 ---\nİçerik')
    assert result
    assert any('Bağlam seçimi: balanced_sampling' in line for line in seen)


def test_session_restore_starts_indexing_for_active_pdf(monkeypatch):
    monkeypatch.setattr(app, 'read_pdf_cached', lambda path: ('--- Sayfa 1 ---\nGerçek metin', 1))
    class Window:
        def __init__(self): self.pdfs = {}; self.started = []
        def _start_restored_indexes(self, path, text, pages): self.started.append((path, text, pages))
    w = Window()
    app.App._cache_active_pdf(w, '/tmp/restored.pdf')
    assert w.pdfs['/tmp/restored.pdf']['text'].endswith('Gerçek metin')
    assert w.pdfs['/tmp/restored.pdf'].get('loaded_pdf_sha256') is None
    assert w.started == [('/tmp/restored.pdf', '--- Sayfa 1 ---\nGerçek metin', 1)]


def test_restored_pdf_text_is_prepared_before_indexing(monkeypatch):
    monkeypatch.setattr(app, '_is_scanned_pdf', lambda *a: False)
    class Window:
        def __init__(self):
            self.pdfs = {'/tmp/doc.pdf': {'text': 'raw'}}
            self.started = []
        def _prepare_structured_pdf_text(self, path, text, pages, ocr_used):
            assert (text, pages, ocr_used) == ('raw', 1, False)
            return 'structured'
        def _start_document_indexes(self, path, text): self.started.append((path, text))
    w = Window()
    app.App._restore_pdf_text_and_indexes(w, '/tmp/doc.pdf', 'raw', 1)
    assert w.pdfs['/tmp/doc.pdf']['text'] == 'structured'
    assert w.started == [('/tmp/doc.pdf', 'structured')]


def test_restore_retries_ocr_for_scanned_pdf(monkeypatch):
    monkeypatch.setattr(app, '_is_scanned_pdf', lambda *a: True)
    class Window:
        def __init__(self): self.pdfs = {'scan.pdf': {'text': 'raw'}}; self.started = []
        def _try_ocr_fallback(self, *args): return 'OCR METNİ'
        def _prepare_structured_pdf_text(self, path, text, pages, ocr_used):
            assert ocr_used and text == 'OCR METNİ'; return text
        def _start_document_indexes(self, path, text): self.started.append((path, text))
    w = Window()
    app.App._restore_pdf_text_and_indexes(w, 'scan.pdf', 'raw', 1)
    assert w.pdfs['scan.pdf']['text'] == 'OCR METNİ'
    assert w.started == [('scan.pdf', 'OCR METNİ')]


def test_original_and_copied_pdf_generate_same_index_text(tmp_path, monkeypatch):
    import shutil
    original = tmp_path / 'original.pdf'; copy = tmp_path / 'copy.pdf'
    make_pages(original)
    shutil.copy2(original, copy)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'data'))
    monkeypatch.setattr(aux, '_pdf_cache', {})
    monkeypatch.setattr(aux, 'DISKCACHE_PATCH_AVAILABLE', False)
    first, pages = aux.read_pdf_cached(str(original))
    copied, _ = aux.read_pdf_cached(str(copy))
    built = app.App._prepare_structured_pdf_text(str(original), first, pages)
    restored = app.App._prepare_structured_pdf_text(str(copy), copied, pages)
    assert built == restored


def test_embedding_gguf_not_auto_selected_for_generative_preprocessor(monkeypatch):
    monkeypatch.setattr(app, 'ConfigManager', lambda: types.SimpleNamespace(get=lambda key, default='': default))
    embed = '/tmp/granite-embedding-311m-multilingual-r2-f16.gguf'
    monkeypatch.setattr(app, '_discover_gguf_models', lambda: [(embed, 2000000)])
    assert app._resolve_gguf_model_path('gguf.preprocess_model') == (False, '')
    monkeypatch.setattr(app, '_discover_gguf_models', lambda: [(embed, 2000000), ('/tmp/chat-instruct.gguf', 100000000)])
    assert app._resolve_gguf_model_path('gguf.preprocess_model') == (True, '/tmp/chat-instruct.gguf')


def test_explicit_embedding_gguf_is_not_generative_preprocessor(tmp_path, monkeypatch):
    embed = tmp_path / 'granite-embedding-model.gguf'
    embed.write_bytes(b'not a real model')
    class Config:
        def get(self, key, default=''):
            return str(embed) if key == 'gguf.preprocess_model' else default
    monkeypatch.setattr(app, 'ConfigManager', Config)
    assert app._resolve_gguf_model_path('gguf.preprocess_model') == (False, '')


def test_bm25_timeout_never_installs_or_saves_index(monkeypatch):
    class FakeLemma:
        _loading=False
        def __init__(self): self.count=0
        def _ensure_loaded(self): return True
        def _timeout_count(self): return self.count
    lemma=FakeLemma()
    class FakeIndex:
        is_ready=True
        def __init__(self, lm): self.lm=lm
        def build(self, text): self.lm.count+=1
    monkeypatch.setattr(app, '_lemmatizer',lemma)
    monkeypatch.setattr(app, 'BM25PageIndex',FakeIndex)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:pytest.fail('timeout index saved'))
    w=types.SimpleNamespace(pdfs={'p':{'text':'text'}})
    app.App._build_bm25_index(w, 'p', 'text')
    assert 'bm25_index' not in w.pdfs['p']


def test_thread_tracker_reports_categories_without_document_names():
    tracker=app.ThreadTracker(); gate=threading.Event()
    try:
        threads=[tracker.start(gate.wait,name=name) for name in ('bm25_secret.pdf','semantic_secret.pdf','other_secret')]
        assert tracker.active_kinds()=={'bm25':1,'semantic':1,'diğer':1}
    finally:
        gate.set()
        for thread in threads: thread.join(2)
    assert tracker.active_kinds()=={'bm25':0,'semantic':0,'diğer':0}


def test_normal_worker_releases_lock_if_tk_closes_before_callback():
    lock=app.lock_mgr._locks['send'][1]
    assert lock.acquire(timeout=2)
    class ClosedWindow:
        def after(self,*args):raise RuntimeError('main loop is not running')
    app.App._release_normal_worker(ClosedWindow())
    assert not lock.locked()


def test_cached_pdf_text_changes_even_when_size_and_mtime_are_restored(tmp_path,monkeypatch):
    import os
    def make(path,label):
        with fitz.open() as doc:
            page=doc.new_page();page.insert_text((72,72),label);doc.save(str(path))
    first=tmp_path/'first.pdf';second=tmp_path/'second.pdf';make(first,'AAAA ORIGINAL CONTENT');make(second,'BBBB REPLACED CONTENT')
    # Padding after %%EOF is legal PDF whitespace and makes sizes deterministic.
    a,b=first.read_bytes(),second.read_bytes();size=max(len(a),len(b))
    first.write_bytes(a+b' '*(size-len(a)));second.write_bytes(b+b' '*(size-len(b)))
    assert first.stat().st_size==second.stat().st_size
    cache={};monkeypatch.setattr(aux,'_pdf_cache',cache);monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',False)
    old_time=first.stat().st_mtime_ns
    original,n=aux.read_pdf_cached(str(first));assert n==1 and 'AAAA ORIGINAL' in original
    first.write_bytes(second.read_bytes());os.utime(first,ns=(first.stat().st_atime_ns,old_time))
    assert first.stat().st_mtime_ns==old_time
    current,n=aux.read_pdf_cached(str(first))
    assert n==1 and 'BBBB REPLACED' in current and 'AAAA ORIGINAL' not in current


def test_structured_cache_uses_pdf_content_not_only_size_and_mtime(tmp_path,monkeypatch):
    import os
    def make(path,label):
        with fitz.open() as doc:
            p=doc.new_page()
            for i in range(10):p.insert_text((40,40+i*20),label+' text example '*4)
            doc.save(str(path))
    first=tmp_path/'structured.pdf';second=tmp_path/'other.pdf'
    make(first,'AAAA');make(second,'BBBB')
    a,b=first.read_bytes(),second.read_bytes();size=max(len(a),len(b))
    first.write_bytes(a+b' '*(size-len(a)));second.write_bytes(b+b' '*(size-len(b)))
    assert first.stat().st_size==second.stat().st_size
    monkeypatch.setattr(app,'DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setattr(aux,'_pdf_cache',{});monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',False)
    calls=[];original_parser=aux.parse_pdf_with_font_info
    def tracked(*args,**kwargs):calls.append(1);return original_parser(*args,**kwargs)
    monkeypatch.setattr(aux,'parse_pdf_with_font_info',tracked)
    old_time=first.stat().st_mtime_ns
    raw,pages=aux.read_pdf_cached(str(first))
    first_result=app.App._prepare_structured_pdf_text(str(first),raw,pages)
    assert 'AAAA' in first_result and len(calls)==1
    first.write_bytes(second.read_bytes());os.utime(first,ns=(first.stat().st_atime_ns,old_time))
    assert first.stat().st_mtime_ns==old_time
    raw,pages=aux.read_pdf_cached(str(first))
    second_result=app.App._prepare_structured_pdf_text(str(first),raw,pages)
    assert 'BBBB' in second_result and len(calls)==2


def test_pdf_cache_rejects_file_change_during_extraction_even_if_stat_hidden(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'changing.pdf';path.write_bytes(b'initial bytes')
    cache={};monkeypatch.setattr(aux,'_pdf_cache',cache);monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',False)
    monkeypatch.setattr(audit,'_stat_key',lambda _:('same',))
    class Page:
        def get_text(self):path.write_bytes(b'changed bytes');return 'possibly stale'
    class Document:
        is_encrypted=False
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def __iter__(self):return iter([Page()])
        def __len__(self):return 1
    monkeypatch.setattr(aux.fitz,'open',lambda _:Document())
    with pytest.raises(RuntimeError,match='PDF okuma sırasında değişti'):
        aux.read_pdf_cached(str(path))
    assert not cache


def test_pdf_cache_hit_rejects_change_after_identity_even_if_stat_hidden(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'changing.pdf';path.write_bytes(b'initial bytes')
    monkeypatch.setattr(audit,'_stat_key',lambda _:('same',))
    _,_,key=aux._pdf_text_cache_identity(str(path))
    class ChangingCache(dict):
        def get(self,key,default=None):
            value=super().get(key,default);path.write_bytes(b'changed bytes');return value
    # aday-64: JSON-kayıt arayüzü (hit-yolu + after-hash-değişim-tespiti korunur)
    cache=ChangingCache({key:json.dumps({'text':'cached text','pages':1})})
    monkeypatch.setattr(aux,'_pdf_cache',cache);monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',True)
    with pytest.raises(RuntimeError,match='PDF okuma sırasında değişti'):
        aux.read_pdf_cached(str(path))


def test_structured_cache_rejects_changes_even_if_parser_fails(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'changing.pdf';path.write_bytes(b'initial bytes')
    monkeypatch.setattr(app,'DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setattr(audit,'_stat_key',lambda _:('same',))
    monkeypatch.setattr(aux,'PYDANTIC_AVAILABLE',True)
    monkeypatch.setattr(aux,'load_document_cache',lambda *a:None)
    saved=[];monkeypatch.setattr(aux,'save_document_cache',lambda *a:saved.append(1))
    def parser(**kwargs):
        path.write_bytes(b'changed bytes')
        raise ValueError('parser failed after file change')
    monkeypatch.setattr(aux,'parse_pdf_with_font_info',parser)
    with pytest.raises(app._PDFChangedDuringPreparation,match='değişti'):
        app.App._prepare_structured_pdf_text(str(path),'--- Sayfa 1 ---\nraw',1)
    assert not saved


def test_fallback_lru_pdf_cache_uses_content_identity(tmp_path):
    import ast,hashlib,os
    from pathlib import Path
    source=Path(app.__file__).read_text()
    tree=ast.parse(source)
    node=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='read_pdf_cached')
    module=ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[]))
    class LRU:
        def __init__(self):self.data={}
        def get(self,key):return self.data.get(key)
        def put(self,key,val):self.data[key]=val
    cache=LRU();mapping={};calls=[]
    def parse(path):calls.append(1);return (Path(path).read_bytes().decode(),1)
    env={'Path':Path,'os':os,'hashlib':hashlib,'_pdf_cache':cache,'_path_cache_lock':threading.Lock(),
         '_path_to_cache_key':mapping,'read_pdf':parse}
    exec(compile(module,'fallback-cache-test','exec'),env)
    read=env['read_pdf_cached'];path=tmp_path/'example.pdf';path.write_bytes(b'old1');mtime=path.stat().st_mtime_ns
    assert read(str(path))==('old1',1) and read(str(path))==('old1',1) and len(calls)==1
    path.write_bytes(b'new2');os.utime(path,ns=(path.stat().st_atime_ns,mtime))
    assert read(str(path))==('new2',1) and len(calls)==2
    path.write_bytes(b'old1');os.utime(path,ns=(path.stat().st_atime_ns,mtime))
    assert read(str(path))==('old1',1) and len(calls)==2
    assert mapping[str(path)] in cache.data and cache.data[mapping[str(path)]]==('old1',1)


def test_diskcache_content_identity_and_corrupt_entry_recovery(tmp_path,monkeypatch):
    import os
    path=tmp_path/'disk.pdf';other=tmp_path/'other.pdf'
    def make(pdf,label):
        with fitz.open() as doc:
            page=doc.new_page();page.insert_text((72,72),label);doc.save(str(pdf))
    make(path,'FIRST VERSION');make(other,'OTHER VERSION')
    a,b=path.read_bytes(),other.read_bytes();size=max(len(a),len(b))
    path.write_bytes(a+b' '*(size-len(a)));other.write_bytes(b+b' '*(size-len(b)))
    class DiskCache(dict):
        def set(self,key,value,expire=None):self[key]=value;self.expire=expire
        def delete(self,key):self.pop(key,None)
    cache=DiskCache();monkeypatch.setattr(aux,'_pdf_cache',cache);monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',True)
    old_time=path.stat().st_mtime_ns
    first,_=aux.read_pdf_cached(str(path));assert 'FIRST VERSION' in first
    _,_,first_key=aux._pdf_text_cache_identity(str(path))
    cache[first_key]='{"text": "invalid missing pages"}'  # aday-64: JSON-kayıt
    repaired,_=aux.read_pdf_cached(str(path));assert repaired==first and json.loads(cache[first_key])['pages']==1
    path.write_bytes(other.read_bytes());os.utime(path,ns=(path.stat().st_atime_ns,old_time))
    second,_=aux.read_pdf_cached(str(path));assert 'OTHER VERSION' in second and 'FIRST VERSION' not in second
    _,_,second_key=aux._pdf_text_cache_identity(str(path));assert second_key!=first_key
    aux.invalidate_pdf_cache(str(path));assert second_key not in cache and first_key in cache
    assert cache.expire==86400*7


def test_pdf_cache_read_error_falls_back_to_real_pdf(tmp_path,monkeypatch):
    path=tmp_path/'page.pdf';make_pages(path)
    class BrokenCache(dict):
        def get(self,key):raise OSError('cache unavailable')
    monkeypatch.setattr(aux,'_pdf_cache',BrokenCache());monkeypatch.setattr(aux,'DISKCACHE_PATCH_AVAILABLE',False)
    text,pages=aux.read_pdf_cached(str(path))
    assert pages==4 and 'PAGE TWO' in text


def test_pdf_load_detects_source_change_between_read_and_ready(tmp_path,monkeypatch):
    import pdfchat_extraction_audit as audit
    path=tmp_path/'load.pdf';path.write_bytes(b'initial bytes')
    monkeypatch.setattr(audit,'_stat_key',lambda _:('same',))  # prove hash is used even if stat cannot reveal it
    monkeypatch.setattr(app,'_needs_page_ocr',lambda *a:False)
    def read(p):path.write_bytes(b'changed bytes');return ('--- Sayfa 1 ---\ntext',1)
    monkeypatch.setattr(app,'read_pdf_cached',read)
    class Window:
        _loading_cancelled=False;_shutting_down=False
        _show_prog_indeterminate=object();_hide_prog=object();_pdf_ready=object()
        def __init__(self):self.ready=[];self.errors=[]
        def after(self,delay,fn,*args):
            if fn is self._pdf_ready:self.ready.append(args)
            elif callable(fn):self.errors.append(fn)
        def _check_pdf_size_or_warn(self,path):return True
        def _check_pdf_pages_or_warn(self,path,pages):return True
        def _prepare_structured_pdf_text(self,path,text,pages,ocr):return text
        def _copy_pdf_to_user_dir(self,path):return path
    window=Window();app.App._process_single_pdf(window,str(path))
    assert not window.ready and window.errors


def test_pdf_load_rejects_copy_that_does_not_match_source(tmp_path,monkeypatch):
    source=tmp_path/'source.pdf';source.write_bytes(b'original PDF bytes')
    copied=tmp_path/'copy.pdf';copied.write_bytes(b'different PDF bytes')
    monkeypatch.setattr(app,'read_pdf_cached',lambda p:('--- Sayfa 1 ---\ntext',1))
    monkeypatch.setattr(app,'_needs_page_ocr',lambda *a:False)
    class Window:
        _loading_cancelled=False;_shutting_down=False
        _show_prog_indeterminate=object();_hide_prog=object();_pdf_ready=object()
        def __init__(self):self.ready=[];self.errors=[]
        def after(self,delay,fn,*args):
            if fn is self._pdf_ready:self.ready.append(args)
            elif callable(fn):self.errors.append(fn)
        def _check_pdf_size_or_warn(self,path):return True
        def _check_pdf_pages_or_warn(self,path,pages):return True
        def _prepare_structured_pdf_text(self,path,text,pages,ocr):return text
        def _copy_pdf_to_user_dir(self,path):return str(copied)
    window=Window();app.App._process_single_pdf(window,str(source))
    assert not window.ready and window.errors
    assert copied.read_bytes()==b'different PDF bytes'  # user data is never deleted


def test_pdf_load_records_only_in_memory_verified_identity(tmp_path,monkeypatch):
    import hashlib
    source=tmp_path/'source.pdf';source.write_bytes(b'consistent bytes')
    copied=tmp_path/'copy.pdf';copied.write_bytes(source.read_bytes())
    monkeypatch.setattr(app,'read_pdf_cached',lambda p:('--- Sayfa 1 ---\ntext',1))
    monkeypatch.setattr(app,'_needs_page_ocr',lambda *a:False)
    class Window:
        _loading_cancelled=False;_shutting_down=False
        _show_prog_indeterminate=object();_hide_prog=object();_pdf_ready=object()
        def __init__(self):self.ready=[]
        def after(self,delay,fn,*args):
            if fn is self._pdf_ready:self.ready.append(args)
        def _check_pdf_size_or_warn(self,path):return True
        def _check_pdf_pages_or_warn(self,path,pages):return True
        def _prepare_structured_pdf_text(self,path,text,pages,ocr):return text
        _refine_pdf_text_background = app.App._refine_pdf_text_background
        def _copy_pdf_to_user_dir(self,path):return str(copied)
    window=Window();app.App._process_single_pdf(window,str(source))
    assert len(window.ready)==1 and window.ready[0][0]==str(copied)
    assert window.ready[0][-1]==hashlib.sha256(source.read_bytes()).hexdigest()


def test_converted_pdf_is_processed_in_existing_background_worker(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path/'example.pdf').write_bytes(b'already converted')
    entered=[];main_thread=threading.get_ident()
    class Window:
        def _process_single_pdf(self,path):entered.append((threading.get_ident(),path))
        def after(self,*args):pytest.fail('PDF processing should not be scheduled on the GUI thread')
    w=Window();worker=threading.Thread(target=app.App._convert_file_to_pdf_background,args=(w,'example.txt'))
    worker.start();worker.join(timeout=5)
    assert not worker.is_alive() and len(entered)==1
    assert entered[0][0]!=main_thread and entered[0][1]=='example.pdf'


def test_pdf_load_reports_stat_change_as_loading_error(tmp_path, monkeypatch):
    path = tmp_path / 'load.pdf'
    path.write_bytes(b'initial bytes')
    monkeypatch.setattr(app, '_needs_page_ocr', lambda *a: False)
    def read(_):
        path.write_bytes(b'modified and longer bytes')
        return ('--- Sayfa 1 ---\ntext', 1)
    monkeypatch.setattr(app, 'read_pdf_cached', read)
    errors = []
    monkeypatch.setattr(app.messagebox, 'showerror', lambda title, detail: errors.append((title, detail)))
    class Window:
        _loading_cancelled = False
        _shutting_down = False
        _show_prog_indeterminate = object()
        _hide_prog = object()
        _pdf_ready = object()
        def after(self, delay, fn, *args):
            if fn is self._pdf_ready:
                pytest.fail('Changed PDF must not be accepted')
            if callable(fn):
                fn(*args)
        def _check_pdf_size_or_warn(self, path): return True
        def _check_pdf_pages_or_warn(self, path, pages): return True
        def _prepare_structured_pdf_text(self, path, text, pages, ocr): return text
        def _copy_pdf_to_user_dir(self, path): return path
    app.App._process_single_pdf(Window(), str(path))
    assert len(errors) == 1
    assert 'yükleme sırasında değişti' in errors[0][1]
    assert 'yeniden açın' in errors[0][1]


def test_bm25_index_binding_installed_with_same_loaded_text(monkeypatch):
    from types import SimpleNamespace
    class Fake:
        is_ready=True
        def __init__(self,*args):pass
        def build(self,text):pass
    monkeypatch.setattr(app,'BM25PageIndex',Fake)
    monkeypatch.setattr(app,'_lemmatizer',SimpleNamespace(_ensure_loaded=lambda:None,_loading=False))
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:True)
    import pdfchat_table_evidence as table
    monkeypatch.setattr(table,'index_text',lambda path,text:text+'\nindeks tablo eki')
    record={'text':'YÜKLÜ'};w=SimpleNamespace(pdfs={'p.pdf':record})
    app.App._build_bm25_index(w,'p.pdf','YÜKLÜ')
    assert record['_bm25_bound_index'] is record['bm25_index']
    assert record['_bm25_bound_text']=='YÜKLÜ' and record['_bm25_bound_record_id']==id(record)


def test_replaced_same_text_record_does_not_receive_old_background_bm25(monkeypatch):
    import threading
    from types import SimpleNamespace
    entered=threading.Event();release=threading.Event()
    class Fake:
        is_ready=True
        def __init__(self,*args):pass
        def build(self,text):entered.set();assert release.wait(5)
    monkeypatch.setattr(app,'BM25PageIndex',Fake)
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',False)
    monkeypatch.setattr(app,'_lemmatizer',SimpleNamespace(_ensure_loaded=lambda:None,_loading=False))
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:True)
    import pdfchat_table_evidence as table
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    class Window:
        _start_document_indexes=app.App._start_document_indexes
        _build_bm25_index=app.App._build_bm25_index
        def __init__(self):self.pdfs={'p.pdf':{'text':'AYNI'}}
    w=Window();old=w.pdfs['p.pdf'];threads=[];real_start=app.thread_tracker.start
    def launch(**kw):
        t=real_start(**kw);threads.append(t);return t
    monkeypatch.setattr(app.thread_tracker,'start',launch)
    try:
        w._start_document_indexes('p.pdf','AYNI');assert entered.wait(5)
        with app.lock_mgr.acquire('pdf'):w.pdfs['p.pdf']={'text':'AYNI'}
    finally:
        release.set()
        for t in threads:t.join(10)
    assert not any(t.is_alive() for t in threads)
    assert 'bm25_index' not in old and 'bm25_index' not in w.pdfs['p.pdf']


def test_bm25_cached_index_is_bound_to_loaded_record(monkeypatch):
    from types import SimpleNamespace
    idx=SimpleNamespace(is_ready=True)
    monkeypatch.setattr(app,'_lemmatizer',SimpleNamespace(_ensure_loaded=lambda:None,_loading=False))
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:idx)
    import pdfchat_table_evidence as table
    monkeypatch.setattr(table,'index_text',lambda path,text:text+' tablo adayı')
    record={'text':'SAYFA'};w=SimpleNamespace(pdfs={'p.pdf':record})
    app.App._build_bm25_index(w,'p.pdf','SAYFA')
    assert record['bm25_index'] is idx and record['_bm25_bound_index'] is idx and record['_bm25_bound_text']=='SAYFA' and record['_bm25_bound_record_id']==id(record)


@pytest.mark.parametrize('initial_record',[True,False])
def test_bm25_job_delayed_before_start_does_not_adopt_new_record(monkeypatch,initial_record):
    import pdfchat_table_evidence as table
    from types import SimpleNamespace
    launches=[];preload=[]
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',False)
    monkeypatch.setattr(app.thread_tracker,'start',lambda **kwargs:launches.append(kwargs))
    monkeypatch.setattr(app,'_lemmatizer',SimpleNamespace(_ensure_loaded=lambda:preload.append(1),_loading=False))
    monkeypatch.setattr(table,'index_text',lambda *args:pytest.fail('old job must not prepare'))
    class Window:
        _start_document_indexes=app.App._start_document_indexes
        _build_bm25_index=app.App._build_bm25_index
        def __init__(self):self.pdfs={'p.pdf':{'text':'AYNI'}} if initial_record else {}
    w=Window();w._start_document_indexes('p.pdf','AYNI')
    with app.lock_mgr.acquire('pdf'):w.pdfs['p.pdf']={'text':'AYNI'}
    job=launches[0];job['target'](*job['args'])
    assert not preload and 'bm25_index' not in w.pdfs['p.pdf']


@pytest.mark.parametrize('cached',[False,True])
def test_semantic_index_install_is_bound_to_original_loaded_record(monkeypatch,cached):
    import pdfchat_table_evidence as table
    record={'text':'YÜKLÜ METİN'};w=types.SimpleNamespace(pdfs={'p.pdf':record});saved=[];built=[]
    class Fake:
        is_ready=True
        def __init__(self):pass
        def build(self,text):built.append(text)
    cached_index=Fake()
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app,'SemanticIndex',Fake)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:cached_index if cached else None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:(saved.append(a) or True))
    monkeypatch.setattr(table,'index_text',lambda path,text:text+'\nTABLO_EKİ')
    app.App._build_semantic_index(w,'p.pdf','YÜKLÜ METİN')
    idx=record['semantic_index'];assert idx is cached_index if cached else isinstance(idx,Fake)
    assert record['_semantic_bound_index'] is idx and record['_semantic_bound_text']=='YÜKLÜ METİN'
    assert record['_semantic_bound_record_id']==id(record)
    if cached:assert not saved and not built
    else:assert built==['YÜKLÜ METİN\nTABLO_EKİ'] and len(saved)==1 and saved[0][-1]=='YÜKLÜ METİN\nTABLO_EKİ'


@pytest.mark.parametrize('stage',['prepare','cached_load','build'])
def test_semantic_old_worker_never_installs_or_saves_after_record_replacement(monkeypatch,stage):
    import pdfchat_table_evidence as table
    old={'text':'AYNI METİN'};w=types.SimpleNamespace(pdfs={'p.pdf':old});saved=[]
    def replace():
        with app.lock_mgr.acquire('pdf'):w.pdfs['p.pdf']={'text':'AYNI METİN'}
    class Fake:
        is_ready=True
        def __init__(self):pass
        def build(self,text):
            if stage=='build':replace()
    def prepare(path,text):
        if stage=='prepare':replace()
        return text
    def load(*args):
        if stage=='cached_load':replace();return Fake()
        return None
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Fake)
    monkeypatch.setattr(table,'index_text',prepare);monkeypatch.setattr(app,'load_index_from_disk',load)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a))
    app.App._build_semantic_index(w,'p.pdf','AYNI METİN')
    assert w.pdfs['p.pdf'] is not old and 'semantic_index' not in old and 'semantic_index' not in w.pdfs['p.pdf'] and not saved


@pytest.mark.parametrize('initial_record',[True,False])
def test_semantic_job_delayed_before_start_does_not_adopt_new_record(monkeypatch,initial_record):
    import pdfchat_table_evidence as table
    launches=[];prepared=[]
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True)
    monkeypatch.setattr(app.thread_tracker,'start',lambda **kw:launches.append(kw))
    monkeypatch.setattr(table,'index_text',lambda *args:(prepared.append(1) or args[1]))
    class Window:
        _start_document_indexes=app.App._start_document_indexes
        _build_semantic_index=app.App._build_semantic_index
        _build_bm25_index=object()
        def __init__(self):self.pdfs={'p.pdf':{'text':'AYNI'}} if initial_record else {}
    w=Window();w._start_document_indexes('p.pdf','AYNI')
    with app.lock_mgr.acquire('pdf'):w.pdfs['p.pdf']={'text':'AYNI'}
    job=next(x for x in launches if x['name'].startswith('semantic_'));job['target'](*job['args'])
    assert not prepared and 'semantic_index' not in w.pdfs['p.pdf']


def test_semantic_index_worker_rejects_in_place_text_change_before_commit(monkeypatch):
    import pdfchat_table_evidence as table
    record={'text':'ESKİ'};w=types.SimpleNamespace(pdfs={'p.pdf':record});saved=[]
    class Fake:
        is_ready=True
        def build(self,text):record['text']='YENİ'
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Fake)
    monkeypatch.setattr(table,'index_text',lambda path,text:text);monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a))
    app.App._build_semantic_index(w,'p.pdf','ESKİ')
    assert record['text']=='YENİ' and 'semantic_index' not in record and not saved


def test_later_semantic_job_supersedes_older_job_for_same_loaded_record(monkeypatch):
    import pdfchat_table_evidence as table
    entered=threading.Event();release=threading.Event();second_saved=threading.Event()
    instances=[];saved=[];launched=[]
    class Fake:
        is_ready=True
        def __init__(self):instances.append(self);self.order=len(instances)
        def build(self,text):
            if self.order==1:entered.set();assert release.wait(8)
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Fake)
    monkeypatch.setattr(table,'index_text',lambda path,text:text);monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    def save(*a, **kwargs):
        saved.append(a[1]);second_saved.set();return True
    monkeypatch.setattr(app,'save_index_to_disk',save)
    class Window:
        _start_document_indexes=app.App._start_document_indexes
        _build_semantic_index=app.App._build_semantic_index
        def _build_bm25_index(self,*a):pass
        def __init__(self):self.pdfs={'p.pdf':{'text':'AYNI'}}
    w=Window();real_start=app.thread_tracker.start
    def capture(**kw):
        t=real_start(**kw);launched.append(t);return t
    monkeypatch.setattr(app.thread_tracker,'start',capture)
    try:
        w._start_document_indexes('p.pdf','AYNI');assert entered.wait(5)
        w._start_document_indexes('p.pdf','AYNI');assert second_saved.wait(5)
    finally:
        release.set()
        for t in launched:t.join(10)
    assert not any(t.is_alive() for t in launched)
    assert len(instances)==2 and w.pdfs['p.pdf']['semantic_index'] is instances[1] and saved==[instances[1]]


@pytest.mark.parametrize('stage',['cached_load','model_init'])
def test_semantic_superseded_job_does_not_install_or_start_build(monkeypatch,stage):
    import pdfchat_table_evidence as table
    record={'text':'AYNI'};w=types.SimpleNamespace(pdfs={'p.pdf':record});saved=[];built=[]
    def supersede():record['_semantic_build_token']=object()
    class Fake:
        is_ready=True
        def __init__(self):
            if stage=='model_init':supersede()
        def build(self,text):built.append(text)
    def load(*a):
        if stage=='cached_load':supersede();return Fake()
        return None
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',True);monkeypatch.setattr(app,'SemanticIndex',Fake)
    monkeypatch.setattr(table,'index_text',lambda path,text:text);monkeypatch.setattr(app,'load_index_from_disk',load)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a))
    app.App._build_semantic_index(w,'p.pdf','AYNI')
    assert 'semantic_index' not in record and not built and not saved


def test_later_bm25_job_supersedes_older_job_for_same_loaded_record(monkeypatch):
    import pdfchat_table_evidence as table
    entered=threading.Event();release=threading.Event();second_saved=threading.Event()
    instances=[];saved=[];launched=[]
    class Fake:
        is_ready=True
        def __init__(self,*args):instances.append(self);self.order=len(instances)
        def build(self,text):
            if self.order==1:entered.set();assert release.wait(8)
    monkeypatch.setattr(app,'SEMANTIC_SEARCH_AVAILABLE',False);monkeypatch.setattr(app,'BM25PageIndex',Fake)
    monkeypatch.setattr(app,'_lemmatizer',types.SimpleNamespace(_ensure_loaded=lambda:None,_loading=False))
    monkeypatch.setattr(table,'index_text',lambda path,text:text);monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    def save(*a, **kwargs):saved.append(a[1]);second_saved.set();return True
    monkeypatch.setattr(app,'save_index_to_disk',save)
    class Window:
        _start_document_indexes=app.App._start_document_indexes
        _build_bm25_index=app.App._build_bm25_index
        def __init__(self):self.pdfs={'p.pdf':{'text':'AYNI'}}
    w=Window();real_start=app.thread_tracker.start
    def capture(**kw):t=real_start(**kw);launched.append(t);return t
    monkeypatch.setattr(app.thread_tracker,'start',capture)
    try:
        w._start_document_indexes('p.pdf','AYNI');assert entered.wait(5)
        w._start_document_indexes('p.pdf','AYNI');assert second_saved.wait(5)
    finally:
        release.set()
        for t in launched:t.join(10)
    assert not any(t.is_alive() for t in launched)
    assert len(instances)==2 and w.pdfs['p.pdf']['bm25_index'] is instances[1] and saved==[instances[1]]


@pytest.mark.parametrize('stage',['preload','prepare','cached_load','index_init'])
def test_superseded_bm25_job_does_not_install_or_start_build(monkeypatch,stage):
    import pdfchat_table_evidence as table
    record={'text':'AYNI'};w=types.SimpleNamespace(pdfs={'p.pdf':record});saved=[];built=[]
    def supersede():record['_bm25_build_token']=object()
    class Fake:
        is_ready=True
        def __init__(self,*args):
            if stage=='index_init':supersede()
        def build(self,text):built.append(text)
    cached=types.SimpleNamespace(is_ready=True)
    def preload():
        if stage=='preload':supersede()
    def prepare(path,text):
        if stage=='prepare':supersede()
        return text
    def load(*a):
        if stage=='cached_load':supersede();return cached
        return None
    monkeypatch.setattr(app,'BM25PageIndex',Fake)
    monkeypatch.setattr(app,'_lemmatizer',types.SimpleNamespace(_ensure_loaded=preload,_loading=False))
    monkeypatch.setattr(table,'index_text',prepare);monkeypatch.setattr(app,'load_index_from_disk',load)
    monkeypatch.setattr(app,'save_index_to_disk',lambda *a, **kwargs:saved.append(a))
    app.App._build_bm25_index(w,'p.pdf','AYNI')
    assert 'bm25_index' not in record and not built and not saved
