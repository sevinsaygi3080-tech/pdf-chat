"""Uncertain local citation candidates, physical pages and safe routing."""
import pytest
import pdf_chat_app_v44 as app
from pdfchat_citation_inventory import scan_pages, format_inventory
from pdfchat_local_actions import LocalAction, parse_local_action, execute_local_action


def test_exact_commands_and_other_questions_are_not_intercepted():
    for query in ('atıf denetimi', 'atıfları listele', 'atıf ve kaynakça denetimi', 'kaynakça adayları'):
        assert parse_local_action(query) == LocalAction('citation_inventory')
    for query in ('atıf ara: Fusaro', 'kaynakça ara: Fusaro'):
        assert parse_local_action(query) == LocalAction('citation_inventory', 'Fusaro')
    for query in ('atıf denetimini açıkla', 'kaynakçayı yorumla', 'atıf ara:', 'kaynakları doğrula'):
        assert parse_local_action(query) is None


def test_varied_narrative_parenthetical_and_unicode_citations():
    text = ('Smith (2020) ve (Fusaro, 2017a). Smith ve Jones (2020). '
            'Smith et al. (2020). Yılmaz vd. (2021). de La Boétie (1576). García (2020).')
    inv = scan_pages([text])
    assert len(inv.citations) == 7
    assert [(c.author,c.year) for c in inv.citations] == [
        ('Smith','2020'), ('Fusaro','2017a'), ('','2020'), ('','2020'),
        ('','2021'), ('de La Boétie','1576'), ('García','2020')]
    assert 'Tespit: (Fusaro, 2017a)' in inv.citations[1].text


def test_exact_unique_author_year_match_is_candidate_only():
    body = 'Smith (2020) açıklıyor; Fusaro (2017a) öne sürüyor. Yılmaz vd. (2021).'
    ref = '## Kaynakça\nSmith, J. (2020). A.\nFusaro, D. (2017a). B.\nYılmaz, A. (2021). C.\n'
    inv = scan_pages([body,ref])
    assert [(a.author,a.year,b.page) for a,b in inv.matches] == [('Smith','2020',2),('Fusaro','2017a',2)]
    out,sources = format_inventory(inv)
    assert 'Atıf sayfa 1' in out and 'Künye adayı sayfa 2' in out
    assert set(sources)=={1,2}
    assert 'aynı eseri veya iddianın doğruluğunu kanıtlamaz' in out


def test_no_fabricated_match_for_duplicate_or_wrong_suffix():
    inv = scan_pages(['Smith (2020) ve Fusaro (2017b).',
                      'Smith, J. (2020). A.\nSmith, A. (2020). B.\nFusaro, D. (2017a). C.'])
    assert len(inv.entries)==3 and not inv.matches


def test_numbered_notes_and_superscripts_are_not_linked():
    inv = scan_pages(['Kelime⁴ Sonra kelime.¹⁷ 10⁵ üs değeri.',
                      '1. A. Gramsci, Kitap, Torino 2011.\n2. Aynı yazar, Kitap.\n'
                      '3. A.g.e., s. 4.\n17. D. Fusaro, Pensare altrimenti, Torino 2017.'])
    assert len(inv.marks)==2 and len(inv.entries)==4
    assert not inv.matches
    out,sources = format_inventory(inv,'Fusaro')
    assert 'Fusaro' in out and 'Fiziksel sayfa 2' in out
    assert 'otomatik ilişkilendirilmez' in out and set(sources)=={2}


def test_wrapped_entry_stays_on_its_physical_page():
    inv = scan_pages(['3. C. Castelli, Resilienza e creatività,\nTeorie e tecniche, Milano 2011.\n',
                      'Önceki notun devamı, tek başına 2020.\n4. D. Fusaro, Kitap, Torino 2017.'])
    assert len(inv.entries)==2
    assert 'Milano 2011' in inv.entries[0].text and inv.entries[0].page == 1
    assert 'Önceki notun devamı' not in inv.entries[0].text
    assert inv.entries[1].page==2 and inv.entries[1].author=='Fusaro'


def test_filter_uses_all_of_detected_entry_not_just_shown_excerpt():
    body = '1. A. Smith, ' + 'Uzun ' * 100 + 'SONARANANKELIME, 2020.'
    inv = scan_pages([body])
    out,source = format_inventory(inv,'SONARANANKELIME')
    assert 'Numaralı not/künye veya künye satırı: 1 aday' in out
    assert '[kısaltıldı]' in out and source==(1,)


def test_skipped_pages_headings_and_output_bounds():
    pages=['', '[OCR hatası]', '[boş sayfa]', 'x'*500001,
           '## Kaynakça\n' + '\n'.join(f'{i}. A. Smith, Work, 2020.' for i in range(1,20))]
    inv=scan_pages(pages)
    assert inv.scanned == 1 and inv.skipped==(1,2,3,4) and inv.headings[0].page==5
    out,sources=format_inventory(inv)
    assert 'atlanan: 4' in out and 'ilk 12 gösteriliyor' in out
    assert 'Fiziksel sayfa 5' in out and 5 in sources


def test_unknown_page_boundaries_stop_and_no_api(monkeypatch):
    monkeypatch.setattr(app, 'call_api', lambda *a, **k: pytest.fail('ağ çağrısı olmamalı'))
    result=execute_local_action(LocalAction('citation_inventory'), 'sınırı olmayan Smith (2020)', 2, app._physical_pdf_pages)
    assert 'doğrulanamadı' in result.text and not result.pages
    result=execute_local_action(LocalAction('citation_inventory'), '--- Sayfa 1 ---\nSmith (2020)', 1, app._physical_pdf_pages)
    assert '0 API çağrısı' in result.text and result.pages==(1,)


def test_context_false_positives_are_exposed_and_not_called_verified():
    inv=scan_pages(['Diego Fusaro (Torino, 1983).'])
    out,_=format_inventory(inv)
    assert '(Torino, 1983)' in out
    assert 'yer/kurum adı veya kitap başlığı yanlış aday olabilir' in out
    assert 'Web doğrulaması yapılmadı' in out


def test_global_candidate_cap_discloses_omissions_and_disables_false_uniqueness(monkeypatch):
    import pdfchat_citation_inventory as inventory
    monkeypatch.setattr(inventory, 'MAX_STORED', 1)
    inv = inventory.scan_pages(['Smith (2020) kelime¹ ve kelime².',
                                'Smith, J. (2020). A.\nSmith, A. (2020). B.'])
    assert not inv.matches
    assert ('künye',1) in inv.overflow and ('üst simge',1) in inv.overflow
    out,_ = inventory.format_inventory(inv)
    assert 'Bellek sınırı' in out and 'eşleştirme yapılmaz' in out


def test_too_many_lines_are_explicitly_skipped():
    inv = scan_pages(['a\n'*50001, 'Smith (2020)'])
    assert inv.skipped == (1,) and inv.scanned == 1
    text,_ = format_inventory(inv)
    assert 'çok satırlı' in text and 'İlk atlanan sayfalar: 1' in text


@pytest.mark.parametrize('query',['atıf denetimi','atıf ara: Smith'])
@pytest.mark.parametrize('event',['snapshot','cancel'])
@pytest.mark.parametrize('phase',['before','page'])
def test_citation_snapshot_cancel_discards_partial(query,event,phase):
    changed=[phase=='before'];messages=[];text='--- Sayfa 1 ---\nSmith (2020)\f--- Sayfa 2 ---\nSmith, J. (2020). A.'
    def progress(msg):
        messages.append(msg)
        if phase=='page' and 'sayfa 2/' in msg:changed[0]=True
    result=execute_local_action(parse_local_action(query),text,2,app._physical_pdf_pages,
        progress=progress,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not result.pages and 'Smith' not in result.text
    assert 'durduruldu' in result.text if event=='cancel' else 'yeniden açın' in result.text


def test_citation_snapshot_exception_fails_before_scan(monkeypatch):
    import pdfchat_citation_inventory as ci
    monkeypatch.setattr(ci,'_note_entries',lambda *a,**k:pytest.fail('taranmamalı'))
    r=execute_local_action(LocalAction('citation_inventory'),'--- Sayfa 1 ---\nSmith (2020)',1,app._physical_pdf_pages,snapshot_current=lambda:1/0)
    assert 'yeniden açın' in r.text and not r.pages


@pytest.mark.parametrize('event',['snapshot','cancel'])
def test_citation_discard_change_during_format(monkeypatch,event):
    import pdfchat_citation_inventory as ci
    changed=[False];old=ci.format_inventory
    def formatted(*a,**k):
        out=old(*a,**k);changed[0]=True;return out
    monkeypatch.setattr(ci,'format_inventory',formatted)
    r=execute_local_action(LocalAction('citation_inventory'),'--- Sayfa 1 ---\nSmith (2020)',1,app._physical_pdf_pages,cancelled=lambda:changed[0] and event=='cancel',snapshot_current=lambda:not(changed[0] and event=='snapshot'))
    assert changed[0] and not r.pages and 'Smith' not in r.text and ('durduruldu' in r.text if event=='cancel' else 'yeniden açın' in r.text)


def test_citation_long_page_checks_inside_line_iteration():
    import pdfchat_citation_inventory as ci
    calls=[]
    def check():
        calls.append(1)
        if len(calls)==2:raise InterruptedError()
    with pytest.raises(InterruptedError):ci._note_entries(('x\n'*500),1,check=check)
    assert len(calls)==2


@pytest.mark.parametrize('query',['atıf denetimi','atıf ara: Smith'])
@pytest.mark.parametrize('state',['normal','record_changed','sha_changed'])
def test_gui_citation_loaded_snapshot(monkeypatch,query,state):
    import os,pdfchat_citation_inventory as ci
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/citation-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSmith (2020)\f--- Sayfa 2 ---\nSmith, J. (2020). A.','name':'test.pdf','pages':2,'loaded_pdf_sha256':'0'*64};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        old=ci.format_inventory
        if state!='normal':
            def change(*a,**k):
                out=old(*a,**k)
                with app.lock_mgr.acquire('pdf'):
                    if state=='record_changed':w.pdfs[path]={**w.pdfs[path]}
                    else:w.pdfs[path]['loaded_pdf_sha256']='1'*64
                return out
            monkeypatch.setattr(ci,'format_inventory',change)
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content']
        if state=='normal':assert 'Smith' in out and w.history[-1]['sources']==[1,2] and 'disk' in out.lower()
        else:assert 'yeniden açın' in out and not w.history[-1]['sources'] and 'Smith' not in out
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text')
    finally:w.destroy()


@pytest.mark.parametrize('query',['atıf denetimi','atıf ara: Smith'])
@pytest.mark.parametrize('phase',['before_worker','before_delivery'])
def test_gui_citation_record_replaced_at_boundaries(monkeypatch,query,phase):
    import os,pdfchat_citation_inventory as ci
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/citation-no-disk.pdf'
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSmith (2020)','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        if phase=='before_worker':old=w._record_user_message_for_send
        else:old=app.execute_local_action
        def change(*a,**k):
            out=old(*a,**k)
            with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return out
        if phase=='before_worker':
            monkeypatch.setattr(w,'_record_user_message_for_send',change);monkeypatch.setattr(ci,'_note_entries',lambda *a,**k:pytest.fail('tarama'))
        else:monkeypatch.setattr(app,'execute_local_action',change)
        monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        w.chat_box.insert('1.0',query);w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        out=w.history[-1]['content'];assert 'yeniden açın' in out and 'Smith' not in out and not w.history[-1]['sources']
    finally:w.destroy()


def test_gui_citation_stop_during_scan(monkeypatch):
    import os,time,pdfchat_citation_inventory as ci
    from test_local_actions import setup_app,wait_for
    if not os.environ.get('DISPLAY'):pytest.skip('X11 gerekli')
    w=setup_app(monkeypatch);path='/tmp/citation-no-disk.pdf';calls=[];stopped=[];old=ci._note_entries
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nSmith (2020)','name':'test.pdf','pages':1};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        def slow(*a,**k):calls.append(1);time.sleep(.4);return old(*a,**k)
        monkeypatch.setattr(ci,'_note_entries',slow);monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        def stop():
            if calls:stopped.append(1);w.send_btn.invoke()
            else:w.after(20,stop)
        w.after(20,stop);w.chat_box.insert('1.0','atıf denetimi');w._send();wait_for(w,lambda:len(w.history)==2 and not app.lock_mgr._locks['send'][1].locked(),timeout=20)
        assert calls and stopped and 'durduruldu' in w.history[-1]['content'] and 'Smith' not in w.history[-1]['content'] and not w.history[-1]['sources']
    finally:w.destroy()


def test_citation_never_reads_disk_or_starts_ocr_or_model(monkeypatch):
    import fitz,pdfchat_ocr_index as ix,pdfchat_ocr_compare as oc
    monkeypatch.setattr(fitz,'open',lambda *a,**k:pytest.fail('disk PDF okunmamalı'))
    monkeypatch.setattr(ix,'_hash_file',lambda *a,**k:pytest.fail('disk hash'))
    monkeypatch.setattr(oc,'compare_loaded_page',lambda *a,**k:pytest.fail('OCR'))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    r=execute_local_action(LocalAction('citation_inventory'),'--- Sayfa 1 ---\nSmith (2020)',1,app._physical_pdf_pages,pdf_path='/does/not/exist.pdf',loaded_pdf_sha256='not-checked')
    assert 'Smith' in r.text and r.pages==(1,) and 'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez' in r.text


def test_citation_format_filter_checks_periodically():
    import pdfchat_citation_inventory as ci
    inv=ci.scan_pages([' '.join('Smith (2020)' for _ in range(140))]);calls=[]
    def check():
        calls.append(1)
        if len(calls)==3:raise InterruptedError()
    with pytest.raises(InterruptedError):ci.format_inventory(inv,'Smith',check=check)
    assert len(calls)==3


def test_tam_ad_atif_apa_kunye_soyadiyla_eslesir():
    # aday 10: 'Ahmet Yılmaz (2020)' ↔ 'Yılmaz, A. (2020)' eski tam-dize anahtarıyla kaçardı.
    inv = scan_pages(["Ahmet Yılmaz (2020) bunu savundu.",
                      "## Kaynakça\nYılmaz, A. (2020). Genel Bakış.\n"])
    assert [(a.author, b.author) for a, b in inv.matches] == [("Ahmet Yılmaz", "Yılmaz")]


def test_suzgec_tespit_etiketine_takilmaz():
    inv = scan_pages(["Smith (2020) önemli bulgu."])
    out, _ = format_inventory(inv, term="tespit")
    assert "Smith" not in out          # 'Tespit: ' rapor-süsü süzgece girmez
    out2, _ = format_inventory(inv, term="smith")
    assert "Smith" in out2             # gerçek içerik yine bulunur


def test_numarali_apa_kunye_soyadiyla_eslesir():
    # aday 13: '1. Yılmaz, A. (2020).' biçimli numaralı künye authornuz adaydı;
    # artık Soyadı+yıl çıkarılır ve 'Yılmaz (2020)' atfıyla eşleşir.
    inv = scan_pages(["Yılmaz (2020) bunu savundu.",
                      "## Kaynakça\n1. Yılmaz, A. (2020). Genel Bakış.\n"])
    assert ("Yılmaz", "2020") in [(e.author, e.year) for e in inv.entries]
    assert [(a.author, b.page) for a, b in inv.matches] == [("Yılmaz", 2)]


def test_kose_parantezli_numarali_kunye_eslesir():
    # tur-3: '[1] Yılmaz, A. (2010).' köşeli-parantez numaralı biçim de eşleşir.
    inv = scan_pages(["Giriş metni.",
                      "[1] Yılmaz, A. (2010). Kitap adı. Ankara: Yayın.",
                      "Yılmaz (2010) bunu söyler."])
    assert [(a.author, a.page, b.page) for a, b in inv.matches] == [("Yılmaz", 3, 2)]


def test_cok_yazarli_numarali_kunye_eslesmez():
    # tur-3: çok yazarlı numaralı künye belirsizdir; 'Yılmaz (2010)' atfıyla EŞLEŞMEZ
    # (_APA'nın tek-yazar biçimi çok yazarı zaten reddeder → yazar'sız aday kalır).
    inv = scan_pages(["[1] Yılmaz, A. ve Demir, B. (2010). Kitap.",
                      "Yılmaz (2010) bunu söyler."])
    assert not inv.matches
