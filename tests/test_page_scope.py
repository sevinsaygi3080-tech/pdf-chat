"""Explicit physical-page queries must not be redirected by retrieval or summary routing."""
import re,types,os,time
import pytest
import pdf_chat_app_v44 as app
from pdfchat_local_actions import parse_page_reference,parse_local_action,build_page_context,_PAGE_SCOPE_MARKER


def pdf(pages):return '\f'.join(f'--- Sayfa {i} ---\n{text}' for i,text in enumerate(pages,1))


@pytest.mark.parametrize('q,expected',[
 ('42. sayfayı özetle',(42,)),('Sayfa 30 hakkında ne düşünülüyor?',(30,)),
 ('2-4. sayfaları özetle',(2,3,4)),('2. ve 4. sayfaları karşılaştır',(2,4)),
 ('3. sayfa ile 5. sayfayı kıyasla',(3,5)),('son sayfayı özetle',(61,)),
 ('ilk sayfada ne var?',(1,)),('on birinci sayfayı özetle',(11,)),
 ('20nci sayfayı özetle',(20,)),('sf. 12 özetle',(12,)),('page 5 summary',(5,)),
])
def test_page_reference_scope(q,expected):
    assert parse_page_reference(q,61).pages==expected


@pytest.mark.parametrize('q',['2025 yılında ne yaşandı?', '10 kişi şirketi kurdu',
                              'Bir rapor 12 ay sürdü', '13.5 sayfada ne var?'])
def test_numbers_that_are_not_page_references_are_not_reinterpreted(q):
    assert parse_page_reference(q,61) is None


@pytest.mark.parametrize('q',['0. sayfayı özetle','-1. sayfa nedir','64. sayfa ne diyor?',
                              'sayfa 5-2 özetle','1-9999. sayfaları özetle'])
def test_invalid_scope_is_an_error(q):
    ref=parse_page_reference(q,61)
    assert ref and ref.error


@pytest.mark.parametrize('q',['61. sayfanın tamamını yaz','61. sayfanın tamamını göster','sayfa 61 tamamını yaz'])
def test_exact_page_reproduction_is_local_command(q):
    action=parse_local_action(q)
    assert action and action.kind=='page' and action.value=='61'


def test_scoped_summary_uses_target_even_with_no_indices_or_wrong_results():
    pages=[f'Bu sayfa {i} için eşsiz içerik ve açıklama.' for i in range(1,62)]
    text=pdf(pages);e=app.ChatEngine('ollama','','test')
    class Wrong:
        is_ready=True
        def get_top_chunks(self,*args,**kwargs):pytest.fail('page scope should bypass BM25')
        def search_detailed(self,*args,**kwargs):pytest.fail('page scope should bypass semantic')
    out=e.smart_context('42. sayfayı özetle',3000,text,Wrong(),Wrong())
    assert '--- Sayfa 42 ---' in out and pages[41] in out
    assert not re.search(r'--- Sayfa (?!42\b)\d+ ---',out)
    assert _PAGE_SCOPE_MARKER not in out


def test_page_range_in_budget_never_includes_unrequested_pages():
    pages=[('METİN_%02d '%i)*100 for i in range(1,8)]
    ref=parse_page_reference('2-4. sayfaları özetle',7)
    out=build_page_context(pdf(pages),7,ref,1800)
    assert _PAGE_SCOPE_MARKER in out and len(out)<=int(1800*.95)
    assert re.findall(r'--- Sayfa (\d+) ---',out)==['2','3','4']
    assert all(f'METİN_{i:02}' in out for i in (2,3,4))
    assert 'METİN_01' not in out and 'METİN_05' not in out


def test_full_page_text_has_no_chunk_overlap_or_false_source():
    original=('Bir başlangıç ve çok uzun metin. '*100)+'SONDEĞER'
    out=app.ChatEngine('ollama','','test').smart_context('2. sayfada ne yazıyor?',10000,pdf(['birinci',original,'üçüncü']))
    assert out=='\n--- Sayfa 2 ---\n'+original.strip()
    assert '[...]' not in out and '--- Sayfa 1 ---' not in out


def test_oversized_single_page_marks_cut_and_keeps_tail():
    page='BAŞLANGIÇ '+('ABC abc içerik. '*2000)+' SON_KISIM'
    out=build_page_context(pdf(['diğer',page]),2,parse_page_reference('2. sayfayı özetle',2),800)
    assert len(out)<=760 and out.startswith(_PAGE_SCOPE_MARKER)
    assert 'BAŞLANGIÇ' in out and 'SON_KISIM' in out and 'metni atlandı' in out


def test_many_target_pages_sample_and_disclose_omitted():
    pages=[f'SAYFA_{i:02d} '+('örnek metin. '*20) for i in range(1,62)]
    ref=parse_page_reference('1-61. sayfaları özetle',61)
    out=build_page_context(pdf(pages),61,ref,4000)
    labels=re.findall(r'--- Sayfa (\d+) ---',out)
    assert out.startswith(_PAGE_SCOPE_MARKER) and 'dışarıda kaldı' in out
    assert len(labels)<=12 and labels[0]=='1' and labels[-1]=='61' and len(out)<=3800


def test_empty_ocr_page_is_not_described_as_content():
    out=build_page_context(pdf(['birinci','[OCR hatası]','üçüncü']),3,parse_page_reference('2. sayfa',3),1000)
    assert 'OCR başarısız' in out and '--- Sayfa 2 ---' in out


def test_invalid_number_never_calls_api(monkeypatch):
    calls=[];monkeypatch.setattr(app,'calc_context_budget',lambda *a:(500,100,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:calls.append(a))
    answer,sources,_=app.ChatEngine('ollama','key','model').send_message('64. sayfayı özetle',pdf(['ilk','son']),'x.pdf',2,[])
    assert 'bulunmuyor' in answer and not sources and calls==[]


def test_short_document_normal_send_limits_context_to_requested_page(monkeypatch):
    calls=[];monkeypatch.setattr(app,'calc_context_budget',lambda *a:(4000,100,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(a) or 'İkinci sayfa.\nKAYNAKLAR: 2\nBELGE_KAPAĞI: ORTA'))
    answer,sources,_=app.ChatEngine('ollama','key','model').send_message('2. sayfayı özetle',pdf(['GİZLİ_BİR','İKİNCİ','ÜÇÜNCÜ']),'x.pdf',3,[])
    assert len(calls)==1 and 'İKİNCİ' in calls[0][4] and 'GİZLİ_BİR' not in calls[0][4]
    assert sources==[2] and 'Kapsam notu' in answer
    assert 'Arama durumu' not in answer


def test_truncated_target_page_disclosure_comes_from_app_not_model(monkeypatch):
    calls=[];monkeypatch.setattr(app,'calc_context_budget',lambda *a:(600,100,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(a) or 'Bir cevap.\nKAYNAKLAR: 2'))
    answer,_,_=app.ChatEngine('ollama','key','model').send_message('2. sayfayı açıkla',pdf(['ilk','çok uzun '*1000]),'x.pdf',2,[])
    assert len(calls)==1 and 'Sayfa kapsamı uyarısı' in answer and _PAGE_SCOPE_MARKER in calls[0][4]


def test_legacy_librarian_fetch_adds_actual_page_labels(monkeypatch):
    import merged_auxiliary_modules as aux
    librarian=aux.LibrarianMode()
    intent=librarian.detect_intent('sayfa 42 açıkla')
    monkeypatch.setattr(librarian,'fetch_pages',lambda *a:['GERÇEK 42'])
    plan,context=librarian.create_plan(intent,61,'içerik','example.pdf')
    assert plan.fetched_pages==1 and context=='--- Sayfa 42 ---\nGERÇEK 42'
    assert app._validate_context_sources([42],context,61)[0]==[42]


def test_page_count_word_is_not_explicit_page():
    assert parse_page_reference('61 sayfalık belgenin ana konusu nedir?',61) is None
    assert parse_page_reference('sayfa 13.5 nedir',61) is None


def test_explicit_page_vs_other_document_sections_includes_both(monkeypatch):
    text=pdf(['denizcilik HEDİYE diğer bağlam','KONU denizcilik asıl sayfa','denizcilik başka açıklama'])
    engine=app.ChatEngine('ollama','','model')
    out=engine.smart_context('2. sayfayı belgenin diğer sayfaları ile karşılaştır',2400,text)
    assert '--- Sayfa 2 ---' in out and 'asıl sayfa' in out
    assert re.search(r'--- Sayfa (?:1|3) ---',out)
    assert len(out)<=2400


def test_prebuilt_librarian_context_is_bounded_and_disclosed(monkeypatch):
    monkeypatch.setattr(app,'calc_context_budget',lambda *a:(500,100,[]))
    calls=[];monkeypatch.setattr(app,'call_api',lambda *a,**k:(calls.append(a) or 'Yanıt.\nKAYNAKLAR: 42'))
    prebuilt='--- Sayfa 42 ---\n'+('ÖZEL_SAYFA42 '*200)
    answer,sources,_=app.ChatEngine('ollama','x','m').send_message('özgün soru',prebuilt,'x.pdf',61,[],prebuilt_context=prebuilt)
    assert len(calls)==1 and 'Sayfa kapsamı uyarısı' in answer and sources is None
    assert 'Kaynak uyarısı' in answer  # Tam belge yoksa fiziksel kaynak doğrulanamaz.
    assert _PAGE_SCOPE_MARKER in calls[0][4] and len(app._cap_prebuilt_page_context(prebuilt,500))<=475


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X display required')
def test_gui_streaming_original_scope_survives_misleading_enhanced_prompt(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    w=app.App()
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    try:
        w.update()
        path='/tmp/page-scope-stream.pdf';q='2. sayfayı özetle'
        w.active_pdf_path=path;w.pdfs[path]={};w.pdf_histories[path]=[]
        class BadPreproc:
            def process_query(self,*a,**k):pytest.fail('Explicit page should bypass rewriting')
        w._local_preprocessor=BadPreproc()
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(600,200,[]))
        calls=[]
        def fake(*args,on_token,on_complete,**kwargs):
            calls.append(args);on_token('Yanıt.');on_complete('Yanıt.\nKAYNAKLAR: 2, 3')
        monkeypatch.setattr(app,'call_ollama_streaming',fake)
        text=pdf(['YALNIZ_1',('İKİNCİ_SAYFA '*500)+'HEDEF_SON','YALNIZ_3'])
        # An incorrect rewritten query must not change original page selection.
        w._start_streaming_worker('dummy',q,[{'role':'user','content':q}],text,'x.pdf',3,'m','ollama',path,None,None,'3. sayfayı özetle',None)
        deadline=time.monotonic()+10
        def wait():
            if not w.msg_area._streaming_active or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        replies=[m for m in w.pdf_histories[path] if m['role']=='assistant']
        assert len(calls)==1 and len(replies)==1
        system=calls[0][3]
        assert '--- Sayfa 2 ---' in system and 'İKİNCİ_SAYFA' in system
        assert 'YALNIZ_1' not in system and 'YALNIZ_3' not in system
        assert 'Sayfa kapsamı uyarısı' in replies[0]['content'] and replies[0]['sources']==[2]
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X display required')
@pytest.mark.parametrize('q',['42. sayfayı özetle','son sayfayı açıkla'])
def test_gui_validation_does_not_prefetch_librarian_for_resolved_page(monkeypatch,q):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    w=app.App()
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    try:
        w.update();path='/tmp/page-validation.pdf'
        w.active_pdf_path=path;w.pdfs[path]={'pages':61,'text':pdf(['metin']*61)}
        w._cross_pdf_mode=False;w._local_preprocessor=None
        class Librarian:
            def detect_intent(self,*a,**k):pytest.fail('Page was already resolved; librarian must not fetch')
        w._librarian_mode=Librarian();w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False;w.chat_box.insert('1.0',q)
        monkeypatch.setattr(w,'_save_api_key',lambda:True)
        result=w._validate_and_get_send_text()
        assert result==q and w._librarian_fetched_text is None
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X display required')
def test_gui_invalid_page_uses_local_result_without_api_key(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    w=app.App()
    monkeypatch.setattr(w,'_autosave_async',lambda:None)
    try:
        w.update();path='/tmp/invalid-page.pdf';text=pdf(['ilk','son'])
        w.active_pdf_path=path;w.pdfs[path]={'pages':2,'text':text,'name':'x.pdf'}
        w.pdf_histories[path]=[];w._cross_pdf_mode=False
        w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0','64. sayfayı özetle')
        monkeypatch.setattr(w,'_validate_and_get_send_text',lambda:pytest.fail('No API validation for invalid page'))
        monkeypatch.setattr(w,'_start_streaming_worker',lambda *a,**k:pytest.fail('No API request'))
        w._send()
        deadline=time.monotonic()+10
        def wait():
            if any(m.get('role')=='assistant' for m in w.pdf_histories[path]) or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        messages=[m for m in w.pdf_histories[path] if m.get('role')=='assistant']
        assert len(messages)==1 and 'bulunmuyor' in messages[0]['content']
    finally:w.destroy()


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X display required')
def test_gui_normal_worker_page_scope_disables_map_reduce_and_preprocessor(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    w=app.App();monkeypatch.setattr(w,'_autosave_async',lambda:None)
    try:
        w.update();path='/tmp/test-normal-page.pdf';q='2. sayfayı özetle'
        text=pdf(['YALNIZ_1','İKİNCİ_SAYFA '+('veri '*300),'YALNIZ_3'])
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':3,'name':'x.pdf'};w.pdf_histories[path]=[]
        w._cross_pdf_mode=False;w._map_reduce_mode=True;w._settings['streaming_enabled']=False
        class BadPreproc:
            def process_query(self,*a,**k):pytest.fail('Explicit page must bypass preprocessor')
        w._local_preprocessor=BadPreproc();w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0',q);w.api_entry.delete(0,'end');w.api_entry.insert(0,'mock')
        monkeypatch.setattr(w,'_save_api_key',lambda:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(600,100,[]))
        monkeypatch.setattr(app.ChatEngine,'send_message_map_reduce',lambda *a,**k:pytest.fail('Page must not invoke map-reduce'),raising=False)  # aday-61: ölü-tanım silindi; geri-gelirse-yine-fail
        calls=[]
        def fake(*args,**kwargs):
            calls.append(args);return 'İkinci sayfa.\nKAYNAKLAR: 2\nBELGE_KAPAĞI: ORTA'
        monkeypatch.setattr(app,'call_api',fake)
        w._send();deadline=time.monotonic()+10
        def wait():
            if (any(m.get('role')=='assistant' for m in w.pdf_histories[path]) and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        messages=[m for m in w.pdf_histories[path] if m.get('role')=='assistant']
        assert len(calls)==1 and len(messages)==1
        assert 'İKİNCİ_SAYFA' in calls[0][4] and 'YALNIZ_3' not in calls[0][4]
        assert 'Sayfa kapsamı uyarısı' in messages[0]['content'] and messages[0]['sources']==[2]
    finally:w.destroy()


def test_uncertain_physical_page_count_never_calls_api(monkeypatch):
    calls=[];monkeypatch.setattr(app,'calc_context_budget',lambda *a:(2000,100,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:calls.append(a))
    answer,_,_=app.ChatEngine('ollama','x','m').send_message('2. sayfayı özetle','Sınır işareti olmayan metin','x.pdf',3,[])
    assert 'doğrulanamadı' in answer and not calls


def test_local_full_page_reproduction_rejects_uncertain_boundaries():
    from pdfchat_local_actions import execute_local_action
    action=parse_local_action('2. sayfanın tamamını yaz')
    result=execute_local_action(action,'--- Sayfa 2 ---\nYanlış etiket riski',3,app._physical_pdf_pages)
    assert not result.pages and 'sınırları' in result.text and 'Yanlış etiket riski' not in result.text


def test_too_small_budget_for_any_target_page_never_calls_api(monkeypatch):
    calls=[];monkeypatch.setattr(app,'calc_context_budget',lambda *a:(20,20,[]))
    monkeypatch.setattr(app,'call_api',lambda *a,**k:calls.append(a))
    answer,_,_=app.ChatEngine('ollama','x','m').send_message('2. sayfayı özetle',pdf(['bir','iki '*100]),'x.pdf',2,[])
    assert not calls and 'çevrimiçi istek yapılmadı' in answer


@pytest.mark.skipif(not os.environ.get('DISPLAY'),reason='X display required')
def test_gui_forced_legacy_map_reduce_still_uses_one_normal_request(monkeypatch):
    monkeypatch.setattr(app.App,'_async_preload_system_data',lambda self:None)
    monkeypatch.setattr(app.App,'_startup_load',lambda self:None)
    monkeypatch.setattr(app.App,'_preload_lemmatizer',lambda self:None)
    w=app.App();monkeypatch.setattr(w,'_autosave_async',lambda:None)
    try:
        w.update();path='/tmp/test-map-choice.pdf';q='Yazarın yaklaşımı hakkında ne düşünüyorsun?'
        text=pdf(['Birinci bölüm.','İkinci bölüm.','Üçüncü bölüm.'])
        w.active_pdf_path=path;w.pdfs[path]={'text':text,'pages':3,'name':'x.pdf'};w.pdf_histories[path]=[]
        w._cross_pdf_mode=False;w._map_reduce_mode=True;w._settings['streaming_enabled']=False
        w._local_preprocessor=None;w._enable_input();w.chat_box.delete('1.0','end');w._ph_active=False
        w.chat_box.insert('1.0',q);w.api_entry.delete(0,'end');w.api_entry.insert(0,'mock')
        monkeypatch.setattr(w,'_save_api_key',lambda:True)
        monkeypatch.setattr(app,'calc_context_budget',lambda *a:(600,100,[]))
        monkeypatch.setattr(app.ChatEngine,'send_message_map_reduce',lambda *a,**k:pytest.fail('Legacy mode invoked'),raising=False)  # aday-61
        calls=[]
        def fake(*args,**kwargs):calls.append(args);return 'Bir yanıt.'
        monkeypatch.setattr(app,'call_api',fake)
        w._send();deadline=time.monotonic()+10
        def wait():
            if (any(m.get('role')=='assistant' for m in w.pdf_histories[path]) and not app.lock_mgr._locks['send'][1].locked()) or time.monotonic()>deadline:w.quit()
            else:w.after(50,wait)
        w.after(50,wait);w.mainloop();w.update()
        messages=[m for m in w.pdf_histories[path] if m.get('role')=='assistant']
        assert len(calls)==1 and len(messages)==1
    finally:w.destroy()


def test_sayfa_metnini_yaz_dogal_ifadeleri_tam_sayfa_aktarimi():
    """'sayfa N metnini yaz' TAM SAYFA yerel aktarımıdır; BM25 seçkisi değil.

    2026-11-09 kullanıcı bildirimi: bu ifadeler yerel eyleme düşmüyor,
    çevrimdışı arama yanıtı başka sayfalardan cümleler seçiyordu.
    """
    from pdfchat_local_actions import parse_local_action
    cases = [
        ("sayfa 55 metnini yaz", "page", "55"),
        ("sayfa 55 metnini göster", "page", "55"),
        ("55. sayfanın metnini ver", "page", "55"),
        ("sayfa 55'in metnini kopyala", "page", "55"),
        ("7. sayfa metnini buraya aktar", "page", "7"),
        ("sayfa 55-57 metnini yaz", "range_full", "55-57"),
        ("sayfa 3-4 metinlerini getir", "range_full", "3-4"),
    ]
    for s, kind, val in cases:
        a = parse_local_action(s)
        assert a is not None, s
        assert a.kind == kind and str(a.value) == val, (s, a.kind, a.value)


def test_eski_tam_sayfa_desenleri_degismedi():
    from pdfchat_local_actions import parse_local_action
    assert parse_local_action("2. sayfanın tamamını yaz").kind == "page"
    assert parse_local_action("sayfa 5'in tamamını göster").kind == "page"
    a = parse_local_action("sayfa 2-4 arasında yer alan metnin tamamını aktar")
    assert a.kind == "range_full" and a.value == "2-4"
    # çeviri isteği yerel tam-sayfa eylemine dönüşmemeli
    assert parse_local_action("sayfa 55'i ingilizceye çevir") is None
