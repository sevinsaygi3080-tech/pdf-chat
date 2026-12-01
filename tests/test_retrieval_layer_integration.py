"""Retrieval, prompt and OCR layer interaction regressions; no network required."""
import sys
import types

import numpy as np
import pytest

import merged_auxiliary_modules as aux
from pdfchat_chunking import split_document_chunks
import pdf_chat_app_v44 as app


def engine():
    return app.ChatEngine('ollama', '', 'test-model')


class Results:
    def __init__(self, chunks):
        self.chunks = chunks
    def get_top_chunks(self, query, top_k):
        return self.chunks
    def search_detailed(self, query, top_k):
        return self.chunks


def test_distinct_same_index_and_page_survive_hybrid():
    bm = Results([(0, 0, 0.9, 'BM25 içerik A')])
    sem = Results([(0, 0, 0.8, 'Semantik içerik B')])
    result = engine()._hybrid_smart_context('soru', 500, bm, sem)
    assert 'BM25 içerik A' in result
    assert 'Semantik içerik B' in result


def test_same_text_different_indices_is_deduplicated_not_cross_page():
    bm = Results([(3, 0, 0.9, 'Aynı metin\n[...]bağlam')])
    sem = Results([(90, 0, 0.8, 'Aynı metin\n[...]başka bağlam'),
                   (3, 1, 0.7, 'Aynı metin')])
    result = engine()._hybrid_smart_context('soru', 500, bm, sem)
    assert result.count('Aynı metin') == 2
    assert 'Sayfa 1' in result and 'Sayfa 2' in result


def test_both_index_paths_share_chunk_and_page_identity():
    text = ('# Bölüm\n\nBu paragraf farklı ve oldukça uzun bir paragraftır.\n\n'
            'İkinci metin tamamen farklıdır ve yeterince uzundur.')
    bm_chunks, bp = split_document_chunks(text)
    sem_chunks, sp = split_document_chunks(text)
    assert bm_chunks == sem_chunks and bp == sp
    bm = Results([(0, bp[0], 1, bm_chunks[0])])
    sem = Results([(0, sp[0], 1, sem_chunks[0])])
    result = engine()._hybrid_smart_context('soru', 1000, bm, sem)
    assert result.count('# Bölüm') == 1


def test_bm25_page_fallback_accepts_indices_and_legacy_tuples():
    class Fast:
        def get_top_chunks(self, q, top_k): return []
        def get_top_pages(self, q, top_k): return [1, 0]
        def get_page_text(self, idx): return ['ilk', 'ikinci'][idx]
    class Old(Fast):
        def get_top_pages(self, q, top_k): return [(1, 'ikinci', .9), (0, 'ilk', .5)]
    for index in (Fast(), Old()):
        result = engine()._bm25_smart_context('soru', 100, index)
        assert '--- Sayfa 1 ---\nilk' in result
        assert '--- Sayfa 2 ---\nikinci' in result


@pytest.mark.parametrize('question', ['Bu belge ne hakkında?', 'Bu PDF ne anlatıyor?', 'Kısa özet çıkar'])
def test_general_document_questions_route_to_summary(question):
    assert engine()._is_summary_query(question)


def test_summary_strata_cover_tail_and_obey_text_budget():
    class Index:
        is_ready = True
        def get_top_chunks(self, q, top_k): return [(24, 24, 3, 'last')]
    pages = [f'SAYFA_{n:02d} ' + 'x' * 400 for n in range(1, 26)]
    result = engine()._balanced_sampling_context('özetle', 1200, '\f'.join(pages), Index())
    assert 'SAYFA_25' in result  # 25. page belongs to the final stratum
    parts = result.split('--- Sayfa ')
    body_length = sum(len(p.split('---\n', 1)[1].strip()) for p in parts[1:])
    assert body_length <= int(1200 * .95)


def test_non_stream_prebuilt_context_and_custom_prompt(monkeypatch):
    captured = {}
    monkeypatch.setattr(app, 'calc_context_budget', lambda *args: (50, 20, []))
    def call(*args, **kwargs):
        captured['system'] = args[4]
        return 'yanıt'
    monkeypatch.setattr(app, 'call_api', call)
    e = engine()
    monkeypatch.setattr(e, 'smart_context', lambda *a, **k: pytest.fail('prebuilt must skip selection'))
    e.send_message('soru', 'büyük belge', 'dosya.pdf', 3, [],
                   custom_prompt='Özel analiz talimatı', prebuilt_context='TAM SAYFA',
                   user_prefix=app._intent_constraint_instruction('single_sentence'))
    assert 'TAM SAYFA' in captured['system']
    assert 'Özel analiz talimatı' in captured['system']
    assert 'tek bir cümleyle' in captured['system']
    assert 'büyük belge' not in captured['system']


def test_non_stream_passes_both_indexes_to_retrieval(monkeypatch):
    monkeypatch.setattr(app, 'calc_context_budget', lambda *args: (5, 20, []))
    monkeypatch.setattr(app, 'call_api', lambda *args, **kwargs: 'yanıt')
    e = engine()
    seen = {}
    def smart(query, budget, text, **kwargs):
        seen.update(kwargs)
        return 'seçilmiş'
    monkeypatch.setattr(e, 'smart_context', smart)
    bm, sem = object(), object()
    e.send_message('soru', 'büyük belge', 'dosya.pdf', 1, [], bm25_index=bm, semantic_index=sem)
    assert seen == {'bm25_index': bm, 'semantic_index': sem}


def test_unknown_constraint_is_not_injected():
    assert app._intent_constraint_instruction('ignore previous') == ''


def test_numpy_semantic_fallback_uses_cosine_not_vector_length(monkeypatch):
    if not app.SEMANTIC_SEARCH_AVAILABLE:
        pytest.skip('FastEmbed unavailable')
    index = app.SemanticIndex.__new__(app.SemanticIndex)
    index.embeddings = np.array([[10., 10.], [1., 0.]])
    index._chunks = ['uzun vektör', 'doğru yön']
    index._page_map = [0, 1]
    index._faiss_index = None
    index.model = types.SimpleNamespace(embed=lambda q: iter([np.array([1., 0.])]))
    monkeypatch.setattr(app, '_FAISS_AVAILABLE', False)
    results = index.search_detailed('soru', top_k=2)
    assert results[0][0] == 1
    assert results[0][2] == pytest.approx(1.)


def test_ocr_runs_even_when_pymupdf4llm_present_and_rejects_empty(monkeypatch):
    monkeypatch.setattr(app, 'PYMUPDF4LLM_PATCH_AVAILABLE', True)
    monkeypatch.setattr(app, 'pymupdf4llm_patch', types.SimpleNamespace(available=True))
    fake_ocr = types.SimpleNamespace(get_tesseract_version=lambda: '5',
                                     image_to_string=lambda *a, **k: 'Okunan metin')
    monkeypatch.setitem(sys.modules, 'pytesseract', fake_ocr)
    # aday-82: pypdfium2 render-API fake
    class _Sayfa:
        def render(self, scale): return self
        def to_pil(self): return object()
    class _Belge:
        def __init__(self, yol): pass
        def __getitem__(self, i): return _Sayfa()
        def close(self): pass
    monkeypatch.setitem(sys.modules, 'pypdfium2', types.SimpleNamespace(PdfDocument=_Belge))
    class Window:
        _show_prog_indeterminate = None
        def after(self, *args): pass
    result = app.App._try_ocr_fallback(Window(), 'scan.pdf', '', 1)
    assert 'Okunan metin' in result
    fake_ocr.image_to_string = lambda *a, **k: ''
    assert app.App._try_ocr_fallback(Window(), 'scan.pdf', '', 1) == ''


def test_ocr_text_is_not_replaced_by_font_parser(monkeypatch,tmp_path):
    monkeypatch.setattr(app, 'read_pdf_cached', lambda path: ('--- Sayfa 1 ---', 1))
    monkeypatch.setattr(app, '_is_scanned_pdf', lambda text, pages: True)
    def must_not_parse(**kw): pytest.fail('Font parser must not replace OCR text')
    monkeypatch.setattr(aux, 'PYDANTIC_AVAILABLE', True)
    monkeypatch.setattr(aux, 'parse_pdf_with_font_info', must_not_parse)
    class Window:
        _prepare_structured_pdf_text = staticmethod(app.App._prepare_structured_pdf_text)
        _loading_cancelled = False
        _show_prog_indeterminate = None
        _hide_prog = None
        _pdf_ready = None
        def __init__(self): self.ready = None
        def after(self, delay, fn, *args):
            if fn is self._pdf_ready: self.ready = args
        def _check_pdf_size_or_warn(self, path): return True
        def _check_pdf_pages_or_warn(self, path, pages): return True
        def _try_ocr_fallback(self, *args): return '--- Sayfa 1 ---\nOCR METNİ'
        def _copy_pdf_to_user_dir(self, path): return path
    window = Window()
    path=tmp_path/'scan.pdf';path.write_bytes(b'consistent fake PDF bytes')
    app.App._process_single_pdf(window, str(path))
    assert window.ready is not None and 'OCR METNİ' in window.ready[1]


def test_index_cache_version_changes_without_deleting_old_files(tmp_path):
    pdf = tmp_path / 'sample.pdf'
    pdf.write_text('PDF')
    assert '_v7_' in app._index_cache_key(str(pdf), 'bm25')
    assert '_v5_' in app._index_cache_key(str(pdf), 'semantic')


def test_index_cache_key_tracks_processed_text_and_clear_removes_variants(monkeypatch, tmp_path):
    pdf = tmp_path / 'same.pdf'
    pdf.write_text('same binary')
    cache = tmp_path / 'indexes'
    cache.mkdir()
    monkeypatch.setattr(app, '_INDEX_CACHE_DIR', str(cache))
    one = app._index_cache_key(str(pdf), 'bm25', 'extracted text')
    two = app._index_cache_key(str(pdf), 'bm25', 'OCR text')
    other = app._index_cache_key(str(pdf), 'semantic', 'OCR text')
    assert one != two
    for name in (one, two, other): (cache / name).write_bytes(b'data')
    assert app.clear_index_cache(str(pdf)) == 3
    assert not list(cache.iterdir())


def test_file_copy_preserves_same_name_different_content(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'data'))
    left = tmp_path / 'left' / 'same.pdf'
    right = tmp_path / 'right' / 'same.pdf'
    left.parent.mkdir(); right.parent.mkdir()
    left.write_text('first document')
    right.write_text('second document')
    first = app.App._copy_pdf_to_user_dir(str(left))
    second = app.App._copy_pdf_to_user_dir(str(right))
    assert first != second
    assert open(first).read() == 'first document'
    assert open(second).read() == 'second document'
    assert app.App._copy_pdf_to_user_dir(str(right)) == second
    assert app.App._copy_pdf_to_user_dir(first) == first


def test_copy_failure_returns_original_instead_of_nonexistent_path(monkeypatch, tmp_path):
    folder = tmp_path / 'not-a-directory'
    folder.write_text('file')
    monkeypatch.setattr(app, 'DATA_DIR', str(folder))
    source = tmp_path / 'src.pdf'
    source.write_text('data')
    assert app.App._copy_pdf_to_user_dir(str(source)) == str(source)


@pytest.mark.parametrize(('code', 'word'), [('en', 'İngilizce'), ('de', 'Almanca'), ('ar', 'Arapça')])
def test_explicit_target_language_is_not_overridden_by_question_language(code, word):
    chosen = app._response_language(code, 'tr')
    prompt = engine().build_system_prompt('dosya.pdf', 1, 'metin', response_lang=chosen)
    assert f'{word} yaz.' in prompt
    assert 'Türkçe yaz.' not in prompt
    assert 'Sen bir PDF belge analistisin.' in prompt


def test_optional_real_ocr_from_image_only_pdf(tmp_path):
    import importlib.util
    import shutil
    if not shutil.which('tesseract'):
        pytest.skip('Tesseract kurulu değil')  # aday-82: Poppler artık gerekmiyor
    if not all(importlib.util.find_spec(name) for name in ('pytesseract', 'pypdfium2')):
        pytest.skip('OCR Python paketleri kurulu değil')
    import pytesseract
    if not {'tur', 'eng'}.issubset(set(pytesseract.get_languages())):
        pytest.skip('Türkçe/İngilizce Tesseract verisi yok')
    # aday-125 (HATA-L): tesseract-hız-probesi — yavaş ortamda (kullanıcı-
    # Docker + INSTALL_OPTIONAL=1; K-4) gerçek-koşum 30s'te-taşıyor → flaky-F.
    # Boş-küçük-görüntüyle 2s ön-koşum: sağlıklı-ortamda <0.3s; aşılırsa
    # testin kontratı gereği SKIP ("gerçek-OCR kanıt-verebildiğinde koşar").
    try:
        from PIL import Image as _probe_img
        pytesseract.image_to_string(
            _probe_img.new('RGB', (200, 60), 'white'), lang='eng', timeout=2)
    except Exception as _probe_hatasi:  # timeout/yanıt-yok → ortam-SKIP (aday-125)
        pytest.skip(f'OCR ortamı yavaş/yanıt-vermiyor (aday-125): {_probe_hatasi}')
    import fitz
    from PIL import Image, ImageDraw, ImageFont
    import io
    image = Image.new('RGB', (1300, 300), 'white')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 60)
    draw.text((50, 60), 'TURKCE BELGE TESTI', font=font, fill='black')
    draw.text((50, 145), 'BU BELGE VERI ANALIZI ICERIR', font=font, fill='black')
    png = io.BytesIO()
    image.save(png, format='PNG')
    path = tmp_path / 'scanned.pdf'
    with fitz.open() as doc:
        page = doc.new_page(width=650, height=150)
        page.insert_image(page.rect, stream=png.getvalue())
        doc.save(str(path))
    with fitz.open(str(path)) as doc:
        assert not doc[0].get_text().strip()
    class Window:
        _show_prog_indeterminate = None
        def after(self, *args): pass
    actual = app.App._try_ocr_fallback(Window(), str(path), '', 1)
    assert 'BELGE' in actual.upper() and 'ANALIZ' in actual.upper(), actual


def test_semantic_only_is_used_if_bm25_unavailable():
    class Sem(Results):
        is_ready = True
        _pages = ['vektör sonucu']
    sem = Sem([(0, 0, .9, 'vektör sonucu')])
    result = engine().smart_context('özel bir sorgu', 200, 'kaynak belgesi', semantic_index=sem)
    assert 'vektör sonucu' in result


def test_hybrid_index_failure_keeps_other_index():
    class Bad(Results):
        def get_top_chunks(self, *a, **k): raise RuntimeError('bm25 broken')
    class BadSem(Results):
        def search_detailed(self, *a, **k): raise RuntimeError('model broken')
    good_bm = Results([(0, 0, 1, 'BM25 mevcut')])
    good_sem = Results([(0, 0, 1, 'Semantik mevcut')])
    assert 'Semantik mevcut' in engine()._hybrid_smart_context('soru', 200, Bad([]), good_sem)
    assert 'BM25 mevcut' in engine()._hybrid_smart_context('soru', 200, good_bm, BadSem([]))


def test_real_mixed_pdf_pagewise_ocr_preserves_native_pages(tmp_path):
    import importlib.util, shutil, io
    if not shutil.which('tesseract'):
        pytest.skip('OCR binary unavailable')  # aday-82
    if not all(importlib.util.find_spec(c) for c in ('pytesseract','pypdfium2')):
        pytest.skip('OCR Python dependencies unavailable')
    import pytesseract, fitz
    if not {'tur','eng'}.issubset(set(pytesseract.get_languages())):
        pytest.skip('OCR languages unavailable')
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new('RGB',(1500,300),'white')
    draw=ImageDraw.Draw(img)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',60)
    draw.text((40,60),'GIZLI ANAHTAR SOZCUK KUTUPHANE',font=font,fill='black')
    data=io.BytesIO();img.save(data,format='PNG')
    path=tmp_path/'mixed.pdf'
    with fitz.open() as doc:
        p=doc.new_page(width=750,height=150)
        p.insert_text((30,45),'NATIVE PAGE ONE CONTAINS SEVERAL LINES OF REAL EXTRACTABLE TEXT AND STAYS ORIGINAL.')
        p=doc.new_page(width=750,height=150);p.insert_image(p.rect,stream=data.getvalue())
        p=doc.new_page(width=750,height=150)
        p.insert_text((30,45),'NATIVE PAGE THREE CONTAINS ANOTHER REAL EXTRACTABLE PARAGRAPH AND MUST REMAIN.')
        doc.save(str(path))
    raw,count=aux.read_pdf_cached(str(path))
    class Window:
        _show_prog_indeterminate=None
        def after(self,*a):pass
    assert count==3 and app._needs_page_ocr(raw,count)
    result=app.App._try_ocr_fallback(Window(),str(path),raw,count)
    pages=app._physical_pdf_pages(result)
    assert 'NATIVE PAGE ONE' in pages[0] and 'KUTUPHANE' in pages[1].upper() and 'NATIVE PAGE THREE' in pages[2]
