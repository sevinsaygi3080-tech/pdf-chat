"""'Belgeyi çevir' — tüm belgenin yerel sayfa-sayfa çevirisi (2026-11-09 B).

Kullanıcı seçimi (ask_user): sayfa sayfa çevirmek yerine 'belgeyi türkçeye
çevir' ile belgenin tamamı arka planda yerel motorla çevrilir; çıktı iki
sütunlu (Özgün | Çeviri) HTML'e yazılır ve uygulama içi pencerede açılır
(Docker'da sistem tarayıcısı olmadan da çalışır). İptal: 'belge çevirisini
iptal et' — sayfalar arasında durur, kısmi çıktıyı kaydeder.
"""
import os
import time

import pytest

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def test_belge_ceviri_istegi_cozumleyici():
    P = app._parse_belge_ceviri_istegi
    assert P("belgeyi türkçeye çevir") == "Türkçe"
    assert P("belgeyi ingilizceye çevir") == "İngilizce"
    assert P("tüm belgeyi çevir") == "Türkçe"
    assert P("dokümanı ingilizceye çevir") == "İngilizce"
    assert P("pdf'i türkçeye çevir") == "Türkçe"
    assert P("belgeyi çevir") == "Türkçe"
    assert P("belgeyi italyancaya çevir") == "İtalyanca"
    # sayfa/parça istekleri belge yoluna düşmez
    assert P("sayfa 3'ü türkçeye çevir") is None
    assert P("3. sayfayı çevir") is None
    assert P("sayfayı ingilizceye çevir") is None
    assert P("belgeyi tabloya çevir") is None
    assert P("belgedeki tabloyu türkçeye çevir") is None
    # çeviri isteği olmayanlar
    assert P("bu belge ne hakkında?") is None
    assert P("belgeyi özetle") is None
    assert P("ingilizce yaz") is None


def test_belge_ceviri_iptali_cozumleyici():
    P = app._parse_belge_ceviri_iptali
    assert P("belge çevirisini iptal et")
    assert P("çeviriyi durdur")
    assert P("çeviri iptal")
    assert P("çevirisini iptal et")
    assert not P("belgeyi türkçeye çevir")
    assert not P("bu belge ne hakkında?")


def test_belge_ceviri_html_yaz(tmp_path):
    yol = tmp_path / 'cikti.html'
    satirlar = [(1, "Merhaba dünya.", "Hello world."),
                (2, "İkinci sayfa.", "Second page.")]
    assert app.belge_ceviri_html_yaz("deneme.pdf", "tr", "en", satirlar, yol)
    html = yol.read_text(encoding='utf-8')
    assert "Merhaba dünya." in html and "Hello world." in html
    assert "İkinci sayfa." in html and "Second page." in html
    assert 'id="pdfchat-ara"' in html  # arama çubuğu eklendi
    assert "<th>Sayfa</th>" in html and "<th>Özgün</th>" in html
    # boş çıktı da yazılır
    assert app.belge_ceviri_html_yaz("deneme.pdf", "tr", "en", [], yol)
    assert "Çevrilecek sayfa yok" in yol.read_text(encoding='utf-8')


def test_belge_ceviri_html_senkron_gezinme(tmp_path):
    """Aday 7: senkron iki dilli görünüm — sayfa satırları çapalı, içindekiler
    çip şeridi JS'siz <a href="#sayfa-N"> ile her ortamda çalışır."""
    yol = tmp_path / 'senkron.html'
    satirlar = [(1, "Bir.", "One."), (2, "İki.", "Two."), (3, "Üç.", "Three.")]
    assert app.belge_ceviri_html_yaz("senkron.pdf", "tr", "en", satirlar, yol)
    html = yol.read_text(encoding='utf-8')
    for n in (1, 2, 3):
        assert f'id="sayfa-{n}"' in html
        assert f'href="#sayfa-{n}"' in html
    # satır sırası: sayfa-1 sayfa-2'den önce
    assert html.index('id="sayfa-1"') < html.index('id="sayfa-2"') < html.index('id="sayfa-3"')
    # çip şeridi + özet
    assert 'class="cipler"' in html
    assert '3 sayfa' in html
    # sayfa hücresindeki numara da çapalı (tkinterweb'te tıklanabilir)
    assert '<a class="git" href="#sayfa-2">2</a>' in html
    # başlık tablosu korunur (eski assertion eşdeğeri)
    assert "<th>Sayfa</th>" in html and "<th>Özgün</th>" in html and "<th>Çeviri</th>" in html


def test_belge_ceviri_html_150_sayfa_grup_cipleri(tmp_path):
    """>150 sayfada çipler 10'lu gruplara küçülür (şerit tek satırda kalır)."""
    yol = tmp_path / 'buyuk.html'
    satirlar = [(n, f"ö {n}", f"c {n}") for n in range(1, 201)]
    assert app.belge_ceviri_html_yaz("buyuk.pdf", "tr", "en", satirlar, yol)
    html = yol.read_text(encoding='utf-8')
    assert '<a class="cip" href="#sayfa-1">1&ndash;10</a>' in html
    assert '<a class="cip" href="#sayfa-191">191&ndash;200</a>' in html
    assert html.count('class="cip"') == 20  # 200/10 grup
    # tekil çip yok; satır çapaları (id + git) yine her sayfada
    assert 'class="cip" href="#sayfa-5"' not in html
    assert 'id="sayfa-200"' in html


class _SahteBelgeMotoru:
    def __init__(self):
        self.cagrilar = []

    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        self.cagrilar.append((metin, hedef))
        return f"[{kaynak}->{hedef}] {metin}", f"{kaynak}->{hedef}"

    def kapat(self):
        pass


class _SahteHtmlFrame:
    def __init__(self, master, messages_enabled=False):
        self.yol = None

    def pack(self, **k):
        pass

    def load_file(self, p):
        self.yol = str(p)

    def find_text(self, *a, **k):
        return 1


def _kur(monkeypatch, tmp_path, sistem=None):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    if sistem is not None:
        monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(sistem))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, '_belge_ceviri_klasoru', lambda: tmp_path / 'cev')
    w.pdfs['/tmp/belge-test.pdf'] = {
        'text': '--- Sayfa 1 ---\nMerhaba.\f--- Sayfa 2 ---\nİkinci sayfa metni.',
        'name': 'belge-test.pdf', 'pages': 2}
    w.pdf_histories['/tmp/belge-test.pdf'] = []
    w.active_pdf_path = '/tmp/belge-test.pdf'
    w.history = []
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    return w


def _bekle(w, kosul, zaman_asimi=15):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


@GUI
def test_belge_ceviri_uctan_uca_onay_html_pencere(monkeypatch, tmp_path):
    """Paket yok + onay verilir: tek çift indirilir, 2 sayfa çevrilir, HTML
    yazılır ve uygulama içi pencere HtmlFrame'i yükler."""
    import tkinterweb
    w = _kur(monkeypatch, tmp_path, sistem=tmp_path / 'system')
    try:
        sorulan, indirilen = [], []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (sorulan.append(a), True)[1])
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda c, progress=None: (indirilen.append(c), 'indirildi')[1])
        monkeypatch.setattr(app, '_YerelCeviri', _SahteBelgeMotoru)
        monkeypatch.setattr(tkinterweb, 'HtmlFrame', _SahteHtmlFrame)
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        yanit = w.history[-1]
        assert yanit['model'] == 'yerel-ceviri'
        assert 'tamamlandı' in yanit['content'] and '2 sayfa' in yanit['content']
        # tam olarak bir onay + tek çift indirme
        assert len(sorulan) == 1 and indirilen == ['tr_en']
        # HTML çıktısı: iki sütun, iki sayfa
        dosyalar = list((tmp_path / 'cev').glob('*.html'))
        assert len(dosyalar) == 1
        icerik = dosyalar[0].read_text(encoding='utf-8')
        assert 'Merhaba.' in icerik
        # html.escape '>'yı &gt; yapar (doğru kaçış)
        assert '[tr-&gt;en] Merhaba.' in icerik
        assert 'İkinci sayfa metni.' in icerik
        # pencere açıldı ve HtmlFrame dosyayı yükledi
        pencereler = [c for c in w.winfo_children()
                      if hasattr(c, '_belge_html_frame')]
        assert pencereler, 'belge çevirisi penceresi açılmadı'
        assert pencereler[0]._belge_html_frame.yol == str(dosyalar[0])
    finally:
        w.destroy()


@GUI
def test_belge_ceviri_onay_verilmeyince_indirmez(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path, sistem=tmp_path / 'system')
    try:
        sorulan = []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (sorulan.append(a), False)[1])
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda *a, **k: pytest.fail('onay yokken indirme başlamamalı'))

        class _Olmayan:
            def cevir(self, *a, **k):
                pytest.fail('onay yokken çeviri başlamamalı')

            def kapat(self):
                pass

        monkeypatch.setattr(app, '_YerelCeviri', _Olmayan)
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert len(sorulan) == 1
        assert 'onaylanmadı' in w.history[-1]['content']
        assert not (tmp_path / 'cev').exists()
    finally:
        w.destroy()


@GUI
def test_belge_zaten_hedef_dildeyse_cevrilmez(monkeypatch, tmp_path):
    """Belge ilk sayfası hedef dilde tespit edilirse çeviri başlamaz."""
    w = _kur(monkeypatch, tmp_path, sistem=tmp_path / 'system')
    try:
        w.pdfs['/tmp/belge-test.pdf']['text'] = (
            '--- Sayfa 1 ---\n'
            'The experiment was completed and the results are clear for all '
            'the participants in this study of language and translation.\f'
            '--- Sayfa 2 ---\nMore English text follows here in this page.')
        monkeypatch.setattr(app, '_YerelCeviri',
                            lambda *a, **k: pytest.fail('aynı dilde çeviri başlamamalı'))
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert 'zaten' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_iptal_komutu_bayrak_kurar(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w._belge_ceviri_calisiyor = True
        w._belge_ceviri_iptal = False
        w.chat_box.insert('1.0', 'belge çevirisini iptal et')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert w._belge_ceviri_iptal is True
        assert 'iptal ediliyor' in w.history[-1]['content']
        # iş yoksa bilgilendirir
        w._belge_ceviri_calisiyor = False
        w.chat_box.delete('1.0', 'end')
        w.chat_box.insert('1.0', 'belge çevirisini iptal et')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        assert 'Çalışan belge çevirisi yok' in w.history[-1]['content']
    finally:
        w.destroy()


class _BekletenBelgeMotoru:
    def __init__(self):
        import threading
        self.basladi = threading.Event()
        self.devam = threading.Event()

    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        self.basladi.set()
        self.devam.wait(5)
        return f"[{kaynak}->{hedef}] {metin}", f"{kaynak}->{hedef}"

    def kapat(self):
        pass


@GUI
def test_belge_ceviri_ilerleme_ve_iptal_dugmesi(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    motor = _BekletenBelgeMotoru()
    try:
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, motor.basladi.is_set)
        w.update()
        assert w.prog_frame.winfo_ismapped()
        assert 'Belge çeviriliyor' in w.prog_lbl.cget('text')
        assert str(w.prog_cancel_btn.cget('state')) == 'normal'
        w._not_ceviri_iptal_et()
        assert getattr(w, '_not_ceviri_iptal', False) is False
        w._ceviri_prog_goster('Notlar çeviriliyor: 1/1…', 0.5, sahip='not')
        assert 'Belge çeviriliyor' in w.prog_lbl.cget('text')
        w._start_not_ceviri_worker('belge-test.pdf', 'tr', 'en', [(1, 'metin')])
        assert not getattr(w, '_not_ceviri_calisiyor', False)
        assert w._ceviri_is_sahibi == 'belge'
        w.prog_cancel_btn.invoke()
        assert w._belge_ceviri_iptal is True
        assert 'iptal ediliyor' in w.status_lbl.cget('text')
        motor.devam.set()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert w.history[-1]['content'].startswith('■ Belge çevirisi iptal edildi')
        assert w._belge_ceviri_calisiyor is False
        w.update()
        assert not w.prog_frame.winfo_ismapped()
    finally:
        motor.devam.set()
        w.destroy()


def test_ceviri_devam_cozumleyici():
    P = app._parse_ceviri_devam
    assert P("çeviriye devam et")
    assert P("çeviriyi sürdür")
    assert P("kaldığın yerden devam et")
    assert not P("belgeyi türkçeye çevir")
    assert not P("çeviriyi durdur")


class _IlkCagriBekletenBelgeMotoru:
    def __init__(self):
        import threading
        self.basladi = threading.Event()
        self.devam = threading.Event()
        self.cagrilar = []

    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        self.cagrilar.append(metin)
        if len(self.cagrilar) == 1:
            self.basladi.set()
            self.devam.wait(5)
        return f"[{kaynak}->{hedef}] {metin}", f"{kaynak}->{hedef}"

    def kapat(self):
        pass


@GUI
def test_belge_ceviri_iptal_sonrasi_devam_eder(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    motor = _IlkCagriBekletenBelgeMotoru()
    try:
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, motor.basladi.is_set)
        w.prog_cancel_btn.invoke()
        motor.devam.set()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert 'Devam için: çeviriye devam et' in w.history[-1]['content']
        assert w._ceviri_devam and w._ceviri_devam['tur'] == 'belge'
        assert len(motor.cagrilar) == 1
        w.chat_box.delete('1.0', 'end')
        w.chat_box.insert('1.0', 'çeviriye devam et')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        assert 'Belge çevirisi tamamlandı' in w.history[-1]['content']
        assert len(motor.cagrilar) == 2
        assert motor.cagrilar[1] == 'İkinci sayfa metni.'
        dosyalar = list((tmp_path / 'cev').glob('*.html'))
        assert dosyalar
        icerik = max(dosyalar, key=lambda p: p.stat().st_mtime).read_text(encoding='utf-8')
        assert 'Merhaba.' in icerik and 'İkinci sayfa metni.' in icerik
        assert 'sayfa-1' in icerik and 'sayfa-2' in icerik
    finally:
        motor.devam.set()
        w.destroy()


@GUI
def test_ceviri_gecmisi_paneli_listeler_acar_siler(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'))
        cev = tmp_path / 'cev'
        cev.mkdir(parents=True, exist_ok=True)
        doc_html = cev / 'deneme-tr-en-20261217-010000.html'
        doc_html.write_text('<html>belge</html>', encoding='utf-8')
        not_dir = tmp_path / 'user' / 'notlar'
        not_dir.mkdir(parents=True, exist_ok=True)
        not_html = not_dir / 'notlar-deneme-tr-en-20261217-010100.html'
        not_html.write_text('<html>not</html>', encoding='utf-8')
        (not_dir / 'deneme.json').write_text('{}', encoding='utf-8')

        win = w._ceviri_gecmisi_paneli()
        w.update()
        kayitlar = win._ceviri_gecmisi_kayitlar
        assert ('belge', str(doc_html)) in kayitlar
        assert ('not', str(not_html)) in kayitlar
        assert all(p != str(not_dir / 'deneme.json') for _, p in kayitlar)

        acilan = []
        monkeypatch.setattr(
            w, '_belge_ceviri_penceresi',
            lambda ad, yol, baslik=None: acilan.append((ad, str(yol), baslik)))
        win._ceviri_gecmisi_satirlar[str(doc_html)]['ac'].invoke()
        win._ceviri_gecmisi_satirlar[str(not_html)]['ac'].invoke()
        assert acilan[0][1] == str(doc_html)
        assert 'Belge çevirisi' in acilan[0][2]
        assert acilan[1][1] == str(not_html)
        assert 'Notlar' in acilan[1][2]

        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: True)
        win._ceviri_gecmisi_satirlar[str(doc_html)]['sil'].invoke()
        w.update()
        assert not doc_html.exists()
        assert not_html.exists()
        assert ('belge', str(doc_html)) not in win._ceviri_gecmisi_kayitlar
        assert ('not', str(not_html)) in win._ceviri_gecmisi_kayitlar
    finally:
        w.destroy()
