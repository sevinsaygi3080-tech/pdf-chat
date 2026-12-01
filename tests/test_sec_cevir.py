"""Seç-Çevir popup'ı (2026-11-09, onaylı aday 2).

Görüntüleyicide seçilen metin '⚡ Seç-Çevir' ile yerel Argos motoruna gider:
serbest çeviri (ekstraktif seçkiye ASLA düşmez), hedef tr/en/it, paket
indirmesi tek onayla, it→tr pivotu gerekli_ciftler'den gelir; işçi Tk'ye
dokunmaz (SimpleQueue + after pompa), popup kapanırsa meşgul bayrağı temizlenir.
"""
import os
import threading
import time

import pytest

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    # Varsayılan: tüm çeviri paketleri YÜKLÜ → gerçek mesaj kutusu hiç açılmaz
    # (xvfb altında askyesno bloklardı); paket-onay testi kendi yamasını kurar.
    monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
    monkeypatch.setattr(app, '_get_spacy_nlp', lambda: None)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    return w


def _bekle(w, kosul, zaman_asimi=15):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.03)
    return bool(kosul())


class _SahteMotor:
    def __init__(self):
        self.cagrilar = []
        # Kapı AÇIK: normal testlerde cevir anında döner; yalnız kapanma
        # testi motor.kilit.clear() ile bekletir.
        self.kilit = threading.Event()
        self.kilit.set()

    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        self.cagrilar.append((kaynak, hedef, metin))
        self.kilit.wait(timeout=10)
        return f"[{kaynak}->{hedef}] {metin}", f"{kaynak}->{hedef}"

    def kapat(self):
        pass


def _sonuc_oku(kutu):
    kutu.configure(state='normal')
    icerik = kutu.get('1.0', 'end-1c')
    kutu.configure(state='disabled')
    return icerik


@GUI
def test_sec_cevir_uctan_uca_ve_kopyala(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        motor = _SahteMotor()
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        indirilen = []
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda c, progress=None: indirilen.append(c))
        metin = "The quick brown fox jumps over the lazy dog near the river."
        w._sec_cevir_penceresi(metin)
        pencereler = [c for c in w.winfo_children()
                      if hasattr(c, '_sec_cevir_btn')]
        assert pencereler, 'seç-çevir penceresi açılmadı'
        win = pencereler[0]
        win.update()
        # İngilizce metin → hedef öndoldu Türkçe
        assert win._sec_hedef_menu.get() == 'Türkçe'
        assert metin in win._sec_metin_t.get('1.0', 'end-1c')
        assert win._sec_kopyala_btn.cget('state').startswith('disabled')
        win._sec_cevir_btn.invoke()
        assert _bekle(w, lambda: '✓' in win._sec_durum.cget('text'))
        assert motor.cagrilar == [('en', 'tr', metin)]
        assert _sonuc_oku(win._sec_sonuc_t) == f'[en->tr] {metin}'
        assert win._sec_cift.cget('text') == 'en->tr (yerel Argos)'
        assert not win._sec_kopyala_btn.cget('state').startswith('disabled')
        win._sec_kopyala_btn.invoke()
        assert w.clipboard_get() == f'[en->tr] {metin}'
        assert indirilen == []  # paketler yüklüydü, indirme yok
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_sec_cevir_paket_onayi_evet_hayir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        motor = _SahteMotor()
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        monkeypatch.setattr(app, '_ceviri_metin_dili', lambda m: 'it')
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yok')
        indirilen = []
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda c, progress=None: indirilen.append(c))
        sorulan = []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (sorulan.append(a), True)[1])
        # it→tr pivotu: it_en + en_tr gerektiğinde TEK onay
        w._sec_cevir_penceresi("Questa frase italiana parla della della città.")
        win = [c for c in w.winfo_children() if hasattr(c, '_sec_cevir_btn')][0]
        win.update()
        win._sec_hedef_menu.set('Türkçe')
        win._sec_cevir_btn.invoke()
        assert _bekle(w, lambda: '✓' in win._sec_durum.cget('text'))
        assert sorulan and 'it_en' in sorulan[0][1] and 'en_tr' in sorulan[0][1]
        assert sorted(indirilen) == ['en_tr', 'it_en']
        assert motor.cagrilar and motor.cagrilar[0][:2] == ('it', 'tr')
        win.destroy()
        # Onay verilmezse: indirme + çeviri YOK
        motor.cagrilar.clear()
        indirilen.clear()
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: False)
        w._sec_cevir_penceresi("Questa frase italiana parla della della città.")
        win2 = [c for c in w.winfo_children()
                if hasattr(c, '_sec_cevir_btn')][-1]
        win2.update()
        win2._sec_hedef_menu.set('Türkçe')
        win2._sec_cevir_btn.invoke()
        win2.update()
        assert 'onaylanmadı' in win2._sec_durum.cget('text')
        assert indirilen == [] and motor.cagrilar == []
        win2.destroy()
    finally:
        w.destroy()


@GUI
def test_sec_cevir_ayni_dil_engeli_ve_ust_sinir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        motor = _SahteMotor()
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        tr_metin = ("Bu cümle Türkçe görünmektedir ve içinde bir çok yaygın "
                    "durak sözcüğü birlikte bulunmaktadır ayrıca.")
        w._sec_cevir_penceresi(tr_metin)
        win = [c for c in w.winfo_children() if hasattr(c, '_sec_cevir_btn')][0]
        win.update()
        assert win._sec_hedef_menu.get() == 'İngilizce'  # tr metin → en öndoldu
        win._sec_hedef_menu.set('Türkçe')
        win._sec_cevir_btn.invoke()
        win.update()
        assert 'zaten' in win._sec_durum.cget('text')
        assert motor.cagrilar == []
        win.destroy()
        # 4000 karakter sınırı: popup'a giren metin kırpılır
        w._sec_cevir_penceresi('x' * 5000)
        win2 = [c for c in w.winfo_children()
                if hasattr(c, '_sec_cevir_btn')][-1]
        assert len(win2._sec_metin_t.get('1.0', 'end-1c')) == 4000
        win2.destroy()
    finally:
        w.destroy()


@GUI
def test_sec_cevir_popup_kapanirsa_bayrak_temizlenir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        motor = _SahteMotor()
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w._sec_cevir_penceresi(
            "The quick brown fox jumps over the lazy dog near the river.")
        win = [c for c in w.winfo_children() if hasattr(c, '_sec_cevir_btn')][0]
        win.update()
        win._sec_cevir_btn.invoke()
        assert _bekle(w, lambda: getattr(w, '_sec_cevir_calisiyor', False))
        motor.kilit.clear()  # çeviriyi beklet
        win.destroy()  # çeviri sürerken popup kapandı
        motor.kilit.set()  # işçiye bırak
        assert _bekle(w, lambda: not getattr(w, '_sec_cevir_calisiyor', True))
    finally:
        motor.kilit.set()
        w.destroy()


@GUI
def test_goruntuleyici_sec_cevir_dugmesi_secimi_tasir(monkeypatch, tmp_path):
    import tkinterweb
    import fitz
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user' / 'notlar').mkdir(parents=True, exist_ok=True)
    bildirilen = []
    monkeypatch.setattr(app.messagebox, 'showinfo',
                        lambda *a, **k: bildirilen.append(a))
    monkeypatch.setattr(app.messagebox, 'showerror',
                        lambda *a, **k: bildirilen.append(('hata',) + a))
    pdf_yolu = tmp_path / 'sec-cevir-deneme.pdf'
    d = fitz.open()
    sayfa = d.new_page()
    for j in range(12):
        sayfa.insert_text((72, 72 + j * 16),
                          f"Sarıkamış harekâtı 1914 kışında gerçekleşti. Satir {j} "
                          "dolgu metni sayfayi zenginlestirir.")
    d.save(str(pdf_yolu))
    d.close()
    w = _kur(monkeypatch, tmp_path)
    try:
        tasinan = []

        def _sahte_pencere(metin):
            tasinan.append(metin)

        monkeypatch.setattr(w, '_sec_cevir_penceresi', _sahte_pencere)

        class _SecimHtmlFrame:
            def __init__(self, master, messages_enabled=False):
                self.secim = "Sarıkamış harekâtı 1914 kışında gerçekleşti."

            def pack(self, **k):
                pass

            def load_file(self, p):
                pass

            def find_text(self, *a, **k):
                return 0

            def get_selection(self):
                return self.secim

        monkeypatch.setattr(tkinterweb, 'HtmlFrame', _SecimHtmlFrame)
        w._open_html_viewer(str(pdf_yolu))
        win = [c for c in w.winfo_children()
               if hasattr(c, '_not_vurgula')][0]
        win.update()
        dugmeler = []

        def _topla(wdg):
            for c in wdg.winfo_children():
                if hasattr(c, 'cget'):
                    try:
                        if str(c.cget('text')) == '⚡ Seç-Çevir':
                            dugmeler.append(c)
                    except Exception:
                        pass
                _topla(c)

        _topla(win)
        assert dugmeler, '⚡ Seç-Çevir düğmesi yok'
        dugmeler[0].invoke()
        assert tasinan == ["Sarıkamış harekâtı 1914 kışında gerçekleşti."]
        # Boş seçim → popup YOK, bilgilendirme
        win._not_vurgula  # noqa: B018  (çapa hâlâ yerinde)
        dugmeler[0].master  # noqa: B018
        _SecimHtmlFrame.get_selection = lambda self: "   "
        dugmeler[0].invoke()
        assert len(tasinan) == 1  # boş seçim taşınmadı
        assert len(bildirilen) == 1  # kullanıcı bilgilendirildi
        win.destroy()
    finally:
        w.destroy()
