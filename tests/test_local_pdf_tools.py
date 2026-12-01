"""Model-free PDF actions: bounded output, attribution and no network fallback."""
import os
from pathlib import Path
import pytest
import fitz
import pdf_chat_app_v44 as app
from pdfchat_local_actions import LocalAction, parse_local_action, execute_local_action


def run(query, text='--- Sayfa 1 ---\nÖrnek', count=1, path='', index=None):
    action = parse_local_action(query)
    assert action is not None, query
    return execute_local_action(action, text, count, app._physical_pdf_pages, pdf_path=path, bm25_index=index)


@pytest.mark.parametrize('query,kind,value', [
    ('2-4. sayfaları göster', 'range', '2-4'), ('sayfa 2-4', 'range', '2-4'),
    ('Bu belge kaç sayfa?', 'stats', 'pages'), ('kelime sayısı', 'stats', 'words'),
    ('karakter sayısı', 'stats', 'chars'), ('belge istatistikleri', 'stats', 'all'),
    ('PDF üstverisi', 'metadata', ''), ('yer imlerini listele', 'toc', ''),
    ('başlıkları listele', 'headings', ''), ('tabloları göster', 'tables', ''),
    ('e-postaları listele', 'candidates', 'email'), ('tarihleri listele', 'candidates', 'date'),
    ('telefonları listele', 'candidates', 'phone'), ('bağlantıları listele', 'candidates', 'url'),
    ('sayıları listele', 'candidates', 'number'), ('bm25: sözleşme süresi', 'bm25', 'sözleşme süresi'),
    ('hesapla: 12,5 * 3', 'calculate', '12,5 * 3'),
])
def test_explicit_commands(query, kind, value):
    assert parse_local_action(query) == LocalAction(kind, value)


@pytest.mark.parametrize('query', [
    '2-4. sayfaları özetle', 'tarihleri yorumla', 'tablolardaki rakamları karşılaştır',
    'başlıkları açıkla', 'yazarın amacı nedir?', 'sözleşme ne zaman bitiyor?',
    'belgedeki sayıların anlamı nedir?', 'e-postaların kime ait olduğunu söyle',
])
def test_ambiguous_interpretation_not_intercepted(query):
    assert parse_local_action(query) is None


def test_range_preserves_physical_blank_and_limits():
    text = '--- Sayfa 1 ---\nİlk\f--- Sayfa 2 ---\n\f--- Sayfa 3 ---\nSon'
    result = run('1-3. sayfaları göster', text, 3)
    assert result.pages == (1, 2, 3) and 'Çıkarılabilir metin yok' in result.text
    assert 'Sayfa 3' in result.text and 'Son' in result.text
    assert not run('0-2. sayfaları göster', text, 3).pages
    assert not run('3-2. sayfaları göster', text, 3).pages
    assert 'en fazla 10' in run('1-11. sayfaları göster', text, 20).text
    assert 'belirlenemedi' in run('sayfa 1-2', 'sınır yok', 2).text


def test_range_clips_large_each_page_and_discloses():
    text = '\f'.join(f'--- Sayfa {i} ---\n' + 'X'*20000 for i in (1, 2))
    result = run('1-2. sayfaları göster', text, 2)
    assert result.text.count('6.000 karakterle sınırlandı') == 2
    assert len(result.text) < 12500


def test_stats_count_extracted_text_not_page_headers():
    text = '--- Sayfa 1 ---\nBir iki\f--- Sayfa 2 ---\nÜç'
    result = run('belge istatistikleri', text, 2)
    assert 'Fiziksel sayfa sayısı: 2' in result.text
    assert 'kelime sayısı: 3' in result.text
    assert 'OCR' in result.text


def test_regex_candidates_include_page_and_do_not_invent_meaning():
    text = ('--- Sayfa 1 ---\nSözleşme 29.02.2024, mail: kisi@example.com.\n'
            'Telefon +90 212 555 12 34. Bağlantı https://example.com/yol.\f'
            '--- Sayfa 2 ---\nYanlış tarih 31.02.2024. Tutar 12,50%.')
    dates = run('tarihleri listele', text, 2)
    assert '29.02.2024' in dates.text and '31.02.2024' not in dates.text and dates.pages == (1,)
    email = run('e-postaları listele', text, 2)
    assert 'kisi@example.com' in email.text and email.pages == (1,)
    phone = run('telefonları listele', text, 2)
    assert '+90 212 555 12 34' in phone.text and phone.pages == (1,)
    urls = run('bağlantıları listele', text, 2)
    assert 'https://example.com/yol' in urls.text and urls.pages == (1,)
    numbers = run('sayıları listele', text, 2)
    assert '12,50%' in numbers.text and 'garanti edilmez' in numbers.text


def test_candidate_limit_and_unknown_page():
    text = ' '.join(f'u{i}@example.com' for i in range(31))
    result = run('e-postaları listele', text, 2)
    assert 'İlk 30 aday' in result.text and not result.pages
    assert 'Sayfa konumu bilinmiyor' in result.text


def test_bm25_returns_candidates_not_interpretations():
    import numpy as np
    class Index:
        is_ready = True
        def get_top_chunks(self, query, top_k):
            assert query == 'sözleşme süresi' and top_k == 5
            return [(0, np.int64(1), 0.8, 'Sözleşme süresi iki yıldır.')]
    result = run('bm25: sözleşme süresi', 'A\fB', 2, index=Index())
    assert result.pages == (2,) and 'kesin yanıt' in result.text and 'iki yıldır' in result.text
    result = run('bm25: sözleşme süresi', 'A\fB', 2)
    assert 'henüz hazır değil' in result.text and not result.pages


def test_calculator_bounded_and_has_no_pdf_claim():
    result = run('hesapla: 12,5 * (3 + 1)')
    assert '50.0' in result.text and 'PDF’den doğrulanmadı' in result.text
    assert 'yapılamadı' in run('hesapla: 1 / 0').text
    assert 'yapılamadı' in run('hesapla: 2 ** 10').text
    assert 'yapılamadı' in run('hesapla: 999999999999999999999999 * 999999999999999999999999').text
    assert parse_local_action('hesapla: __import__("os")') is not None  # rejected safely by executor
    assert 'yapılamadı' in run('hesapla: __import__("os")').text


def test_heading_candidates_are_not_claimed_as_definitive():
    text = '--- Sayfa 1 ---\n# Giriş\nMetin\f--- Sayfa 2 ---\n## Sonuç\nİçerik'
    result = run('başlıkları listele', text, 2)
    assert result.pages == (1, 2) and 'kesin değildir' in result.text
    assert 'Giriş' in result.text and 'Sonuç' in result.text
    assert 'bulunmadığı anlamına gelmez' in run('başlıkları listele', 'düz yazı', 1).text


@pytest.fixture
def sample_pdf(tmp_path):
    path = tmp_path / 'ornek.pdf'
    doc = fitz.open()
    pg = doc.new_page()
    pg.insert_text((50, 70), 'First page')
    for x in (50, 200, 350): pg.draw_line((x, 150), (x, 240), color=(0, 0, 0), width=1)
    for y in (150, 180, 210, 240): pg.draw_line((50, y), (350, y), color=(0, 0, 0), width=1)
    for x, y, txt in ((60, 170, 'Name'), (210, 170, 'Price'), (60, 200, 'Apple'), (210, 200, '20'), (60, 230, 'Orange'), (210, 230, '30')):
        pg.insert_text((x, y), txt, fontsize=10)
    doc.new_page().insert_text((50, 70), 'Second page')
    doc.set_metadata({'title': 'Example title', 'author': 'Example author'})
    doc.set_toc([[1, 'First chapter', 1], [1, 'Second chapter', 2]])
    doc.save(str(path)); doc.close()
    return str(path)


def test_actual_pdf_metadata_and_embedded_bookmarks(sample_pdf):
    result = run('PDF üstverisi', path=sample_pdf, count=2)
    assert 'Example title' in result.text and 'Example author' in result.text and 'sayfa sayısı: 2' in result.text
    result = run('yer imlerini listele', path=sample_pdf, count=2)
    assert 'First chapter' in result.text and 'Second chapter' in result.text
    assert result.pages == (1, 2)
    missing = run('PDF üstverisi', path='/no/file.pdf')
    assert 'okunamadı' in missing.text and not missing.pages


def test_real_pdf_table_is_local_page_attributed_and_not_assumed_header(sample_pdf):
    result = run('tabloları göster', path=sample_pdf, count=2)
    assert 'tablo adayları' in result.text and 'Apple' in result.text and 'Price' in result.text
    assert 'başlık varsayılmadı' in result.text and result.pages == (1,)
    assert '| Sütun 1 | Sütun 2 |' in result.text
    assert '2/2 sayfa denendi' in result.text


def test_table_scan_bound_reports_actual_pages_examined():
    class Doc:
        page_count = 2
        def __getitem__(self, i):
            class Table:
                def extract(self): return [['A', 'B'], ['1', '2']]
            class Page:
                def find_tables(self): return type('T', (), {'tables': [Table() for _ in range(5)]})()
            return Page()
    from pdfchat_local_actions import _pdf_tables
    result = _pdf_tables(Doc())
    assert '1/2 sayfa denendi' in result.text
    assert 'tüm tablolar gösterilmiyor olabilir' in result.text


def test_pages_and_occurrences_scan_all_pages_without_model():
    text = '--- Sayfa 1 ---\nIŞIK ve ışık\f--- Sayfa 2 ---\nİŞ\f--- Sayfa 3 ---\nIşık'
    result = run('sayfalar: ışık', text, 3)
    assert result.pages == (1, 3) and '1, 3' in result.text
    count = run('say: ışık', text, 3)
    assert 'toplam 3 kez' in count.text and count.pages == (1, 3)
    unpaged = run('sayfalar: ışık', 'IŞIK', 5)
    assert not unpaged.pages and 'sınırları bilinmiyor' in unpaged.text


def test_standard_mode_starts_both_keyword_and_semantic_workers(monkeypatch):
    # Eski hafif kip ortam değişkeni de semantik aramayı artık kapatmaz.
    monkeypatch.setenv('PDFCHAT_LIGHT', '1')
    monkeypatch.setattr(app, 'SEMANTIC_SEARCH_AVAILABLE', True)
    launches = []
    monkeypatch.setattr(app.thread_tracker, 'start', lambda **kwargs: launches.append(kwargs['name']))
    class Dummy:
        _build_bm25_index = object()
        _build_semantic_index = object()
    app.App._start_document_indexes(Dummy(), '/tmp/p.pdf', 'metin')
    assert len(launches) == 2
    assert any(name.startswith('bm25_') for name in launches)
    assert any(name.startswith('semantic_') for name in launches)


def test_preloader_checks_both_fastembed_and_spacy(monkeypatch):
    monkeypatch.setenv('PDFCHAT_LIGHT', '1')
    p = app.SystemDataPreloader()
    calls = []
    monkeypatch.setattr(p, '_check_and_download_nltk', lambda: None)
    monkeypatch.setattr(p, '_check_gguf_model', lambda: None)
    monkeypatch.setattr(p, '_check_and_download_fastembed', lambda: calls.append('fastembed'))
    monkeypatch.setattr(p, '_check_and_download_spacy', lambda: calls.append('spacy'))
    p.check_all()
    assert calls == ['spacy', 'fastembed']


@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')
def test_gui_real_pdf_metadata_and_table_without_key_or_online(monkeypatch, sample_pdf):
    from test_local_actions import setup_app, wait_for
    w = setup_app(monkeypatch)
    try:
        text, pages = app.read_pdf_cached(sample_pdf)
        w.pdfs[sample_pdf] = {'text': text, 'name': Path(sample_pdf).name, 'pages': pages}
        w.pdf_histories[sample_pdf] = []
        w.active_pdf_path = sample_pdf
        w.history = []
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: pytest.fail('yerel işlem için onay gereksiz'))
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a, **k: pytest.fail('API anahtarı gereksiz'))
        monkeypatch.setattr(w, '_start_streaming_worker', lambda *a, **k: pytest.fail('ağ kullanılmamalı'))
        for command, expected in [('PDF üstverisi', 'Example title'), ('tabloları göster', 'Apple')]:
            w.chat_box.insert('1.0', command)
            before = len(w.history)
            w._send()
            wait_for(w, lambda: len(w.history) == before + 2)
            assert expected in w.history[-1]['content'] and w.history[-1]['model'] == 'yerel'
        assert w.history[-1]['sources'] == [1]
    finally:
        w.destroy()


def test_local_help_lists_discoverable_operations():
    result = run('yerel yardım')
    assert 'tabloları göster' in result.text and 'bm25:' in result.text


def test_semantic_model_initializes_normally_and_respects_offline_option(monkeypatch):
    if not app.SEMANTIC_SEARCH_AVAILABLE:
        pytest.skip('FastEmbed paketi yok')
    monkeypatch.setenv('PDFCHAT_LIGHT', '1')
    monkeypatch.setenv('PDFCHAT_AUTO_DOWNLOAD', '0')
    # aday-49: init varsayılan olarak embedding'i AYRI SÜREÇTE kurar; bu test
    # app.TextEmbedding'i sahteyle değiştirir — süreç-yolunu devre-dışı bırakıp
    # eski süreç-içi dalına geç (patch canlı kalır).
    monkeypatch.setenv('PDFCHAT_EMBED_ISLEM', 'yerel')
    captured = {}
    class Embedding:
        def __init__(self, **kwargs): captured.update(kwargs)
    monkeypatch.setattr(app, 'TextEmbedding', Embedding)
    index = app.SemanticIndex()
    assert index.model is not None and captured['threads'] == 2
    assert captured['local_files_only'] is True


def test_spacy_loader_works_when_available(monkeypatch):
    from types import SimpleNamespace
    expected = object()
    monkeypatch.setenv('PDFCHAT_LIGHT', '1')
    monkeypatch.setattr(app, 'SPACY_AVAILABLE', True)
    monkeypatch.setattr(app, 'SPACY_MODEL_LOADED', False)
    monkeypatch.setattr(app, 'SPACY_NLP', None)
    monkeypatch.setattr(app, '_SPACY_MODEL_PATH', '/no/such/model')
    monkeypatch.setattr(app, 'spacy', SimpleNamespace(load=lambda *a, **k: expected))
    assert app._get_spacy_nlp() is expected



@pytest.mark.parametrize('command,content,sources', [('PDF üstverisi','Example title',()),('yer imlerini listele','First chapter',(1,2)),('tabloları göster','Apple',(1,))])
@pytest.mark.parametrize('state',['match','unknown','invalid','mismatch'])
def test_disk_pdf_tools_loaded_identity(sample_pdf,monkeypatch,command,content,sources,state):
    import hashlib
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();digest={'match':sha,'unknown':None,'invalid':'A'*64,'mismatch':'0'*64}[state]
    if state in ('invalid','mismatch'):monkeypatch.setattr(fitz,'open',lambda *a,**k:pytest.fail('PDF açılmamalı'))
    result=execute_local_action(parse_local_action(command),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=digest)
    if state in ('match','unknown'):
        assert content in result.text and result.pages==sources and ('kimliği bilinmiyor' in result.text.lower())==(state=='unknown')
    else:assert 'yeniden açın' in result.text and not result.pages and content not in result.text


@pytest.mark.parametrize('command,content', [('PDF üstverisi','Example title'),('yer imlerini listele','First chapter'),('tabloları göster','Apple')])
@pytest.mark.parametrize('event',['snapshot','cancel','same-stat'])
@pytest.mark.parametrize('phase',['read','final'])
def test_disk_pdf_tools_change_or_cancel_discards_all(sample_pdf,monkeypatch,command,content,event,phase):
    import hashlib,pdfchat_ocr_index as ix,pdfchat_page_numbering as pn
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();st=pn._stat_key(sample_pdf);changed=[False]
    if event=='same-stat':monkeypatch.setattr(ix,'_stat',lambda p:st);monkeypatch.setattr(pn,'_stat_key',lambda p:st)
    def progress(msg):
        if (phase=='read' and ('okunuyor' in msg or 'sayfa 2/' in msg)) or (phase=='final' and 'sonrasında yeniden doğrulanıyor' in msg):
            changed[0]=True
            if event=='same-stat':
                with open(sample_pdf,'ab') as f:f.write(b' ')
    result=execute_local_action(parse_local_action(command),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=sha,
        progress=progress,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not result.pages and content not in result.text
    assert ('durduruldu' in result.text.lower() if event=='cancel' else 'değişti' in result.text.lower())


@pytest.mark.parametrize('command',['PDF üstverisi','yer imlerini listele','tabloları göster'])
def test_disk_pdf_tools_snapshot_exception_before_hash(sample_pdf,monkeypatch,command):
    import pdfchat_ocr_index as ix
    monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('hash'))
    r=execute_local_action(parse_local_action(command),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,snapshot_current=lambda:1/0)
    assert 'yeniden açın' in r.text and not r.pages


@pytest.mark.parametrize('command,content', [('PDF üstverisi','Example title'),('yer imlerini listele','First chapter'),('tabloları göster','Apple')])
@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_disk_pdf_tools_final_hash_then_guard(sample_pdf,monkeypatch,command,content,event):
    import hashlib,pdfchat_ocr_index as ix
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();changed=[False];calls=[];old=ix._hash_file
    def hashed(*a,**k):
        v=old(*a,**k);calls.append(1)
        if len(calls)==2:changed[0]=True
        return v
    monkeypatch.setattr(ix,'_hash_file',hashed)
    r=execute_local_action(parse_local_action(command),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=sha,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert len(calls)==2 and not r.pages and content not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('command,content,sources',[('PDF üstverisi','Example title',[]),('yer imlerini listele','First chapter',[1,2]),('tabloları göster','Apple',[1])])
@pytest.mark.parametrize('state',['match','unknown','mismatch','snapshot'])
def test_gui_disk_pdf_tools_identity(sample_pdf,monkeypatch,command,content,sources,state):
    import hashlib,pdfchat_local_actions as local
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        text,pages=app.read_pdf_cached(sample_pdf);w.pdfs[sample_pdf]={'text':text,'name':'test.pdf','pages':pages,'loaded_pdf_sha256':None if state=='unknown' else ('0'*64 if state=='mismatch' else sha)};w.pdf_histories[sample_pdf]=[];w.active_pdf_path=sample_pdf;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=local._pdf_action
        if state=='snapshot':
            def replace(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[sample_pdf]={**w.pdfs[sample_pdf]}
                return value
            monkeypatch.setattr(local,'_pdf_action',replace)
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state in ('match','unknown'):
            assert content in out and w.history[-1]['sources']==sources and ('kimliği bilinmiyor' in out.lower())==(state=='unknown')
        else:assert 'yeniden açın' in out and content not in out and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_table_detector_interruption_not_downgraded_to_page_error(sample_pdf,monkeypatch,event):
    import hashlib,pdfchat_table_evidence as te
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();changed=[False];old=te.find_line_tables
    def detect(page):
        result=old(page);changed[0]=True;return result
    monkeypatch.setattr(te,'find_line_tables',detect)
    r=execute_local_action(LocalAction('tables'),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=sha,
        cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not r.pages and 'Apple' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_table_lock_wait_interruptible(sample_pdf,monkeypatch,event):
    import threading,hashlib,pdfchat_table_evidence as te
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();waiting=threading.Event();changed=threading.Event();result=[]
    def work():result.append(execute_local_action(LocalAction('tables'),'--- Sayfa 1 ---\nX\f--- Sayfa 2 ---\nY',2,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=sha,
        progress=lambda m:waiting.set() if 'algılayıcısı bekleniyor' in m else None,cancelled=lambda:changed.is_set() and event=='cancel',snapshot_current=lambda:not(changed.is_set() and event=='snapshot')))
    monkeypatch.setattr(te,'find_line_tables',lambda *a,**k:pytest.fail('kilit beklenirken tarama'))
    with te.TABLE_LOCK:
        t=threading.Thread(target=work);t.start()
        try:
            assert waiting.wait(5);changed.set();t.join(3);assert not t.is_alive()
        finally:changed.set()
    assert len(result)==1 and not result[0].pages and ('durduruldu' in result[0].text if event=='cancel' else 'yeniden açın' in result[0].text)


@pytest.mark.parametrize('command',['PDF üstverisi','yer imlerini listele','tabloları göster'])
def test_disk_pdf_tools_page_count_mismatch(sample_pdf,command):
    import hashlib
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest()
    r=execute_local_action(parse_local_action(command),'--- Sayfa 1 ---\nX',1,app._physical_pdf_pages,pdf_path=sample_pdf,loaded_pdf_sha256=sha)
    assert not r.pages and 'sayfa sayısı uyuşmuyor' in r.text


@pytest.mark.parametrize('command',['PDF üstverisi','yer imlerini listele','tabloları göster'])
@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_disk_pdf_tools_record_replaced(sample_pdf,monkeypatch,command,phase):
    import hashlib,pdfchat_ocr_index as ix
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        text,pages=app.read_pdf_cached(sample_pdf);w.pdfs[sample_pdf]={'text':text,'name':'test.pdf','pages':pages,'loaded_pdf_sha256':sha};w.pdf_histories[sample_pdf]=[];w.active_pdf_path=sample_pdf;w.history=[]
        if phase=='before_worker':
            old=w._record_user_message_for_send
            def replace(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[sample_pdf]={**w.pdfs[sample_pdf]}
                return value
            monkeypatch.setattr(w,'_record_user_message_for_send',replace);monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('hash'))
        else:
            old=app.execute_local_action
            def replace(*a,**k):
                value=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):w.pdfs[sample_pdf]={**w.pdfs[sample_pdf]}
                return value
            monkeypatch.setattr(app,'execute_local_action',replace)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0',command);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'Apple' not in out and 'First chapter' not in out and 'Example title' not in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_table_stop_during_detector_discards_partial(sample_pdf,monkeypatch):
    import hashlib,time,pdfchat_table_evidence as te
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    sha=hashlib.sha256(Path(sample_pdf).read_bytes()).hexdigest();w=setup_app(monkeypatch);calls=[];stopped=[]
    try:
        text,pages=app.read_pdf_cached(sample_pdf);w.pdfs[sample_pdf]={'text':text,'name':'test.pdf','pages':pages,'loaded_pdf_sha256':sha};w.pdf_histories[sample_pdf]=[];w.active_pdf_path=sample_pdf;w.history=[];old=te.find_line_tables
        def slow(page):calls.append(1);time.sleep(.4);return old(page)
        monkeypatch.setattr(te,'find_line_tables',slow);monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'));monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
        def stop():
            if calls:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','tabloları göster');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'].lower() and 'Apple' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


# ── sayfa-hedefli tablo gösterimi (2026-11-09 tasarım: sohbet grid widget) ──

def test_sayfa_tablosu_parse():
    assert parse_local_action("sayfa 55'teki tabloyu göster") == LocalAction('page_tables', '55-55')
    assert parse_local_action('55. sayfadaki tabloları yaz') == LocalAction('page_tables', '55-55')
    assert parse_local_action('sayfa 3-4 tablolarını listele') == LocalAction('page_tables', '3-4')
    assert parse_local_action('sayfa 55 tablosunu getir') == LocalAction('page_tables', '55-55')
    # belgelik komut yerinde kalır
    assert parse_local_action('tabloları göster') == LocalAction('tables', '')


def test_sayfa_tablosu_hedefli_tarama(sample_pdf):
    r = run("sayfa 1'teki tabloyu göster", path=sample_pdf, count=2)
    assert 'tablo adayları' in r.text and 'Apple' in r.text
    assert '1/1 istenen sayfa denendi' in r.text
    assert r.pages == (1,)


def test_sayfa_tablosu_bos_sayfa(sample_pdf):
    r = run('sayfa 2 tablolarını listele', path=sample_pdf, count=2)
    assert 'tespit edilemedi' in r.text and '1/1 istenen sayfa denendi' in r.text


def test_sayfa_tablosu_aralik_ve_gecersiz(sample_pdf):
    r = run('sayfa 1-2 tablolarını göster', path=sample_pdf, count=2)
    assert 'Apple' in r.text and r.pages == (1,)
    hata = run('sayfa 9 tablosunu yaz', path=sample_pdf, count=2)
    assert 'Geçersiz sayfa aralığı' in hata.text and 'Belge 2 sayfa' in hata.text
