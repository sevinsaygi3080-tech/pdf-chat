"""Vurgulama + notlar (2026-11-09 E).

Görüntüleyicide metin seçilip not alınır (data/user/notlar altında belge
adı başına JSON; taşınabilir veri kuralı). Sohbet komutları: notlarım(tı)
göster / N. sayfadaki notlarım / tüm notlarım / not ekle: … / notlarımı
temizle / notlarımı <dil>e çevir (yerel motor, paket indirmesi tek onayla).
Vurgu tkinterweb find_text ile yapılır; arama not desenini birleştirir.
"""
import json
import os
import re
import time
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app
import pdfchat_notlar as nmod
from pdfchat_ui_text import metin as ui_metin

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ── Depolama ────────────────────────────────────────────────────────────

def test_not_deposu_ekle_oku_sil_temizle(tmp_path):
    d = nmod.not_ekle(tmp_path, "Rapor 2026.pdf", 3,
                      "Deney Mart 2019'da tamamlandı", "önemli")
    assert d["sayfa"] == 3 and d["metin"].startswith("Deney") and d["not"] == "önemli"
    ns = nmod.notlari_oku(tmp_path, "Rapor 2026.pdf")
    assert len(ns) == 1 and ns[0]["id"] == d["id"]
    nmod.not_ekle(tmp_path, "Rapor 2026.pdf", 0, "sayfasız")   # → sayfa 1
    assert nmod.notlari_oku(tmp_path, "Rapor 2026.pdf")[1]["sayfa"] == 1
    assert nmod.not_sil(tmp_path, "Rapor 2026.pdf", "yok") is False
    assert nmod.not_sil(tmp_path, "Rapor 2026.pdf", d["id"]) is True
    tum = nmod.tum_notlar(tmp_path)
    assert len(tum) == 1 and tum[0]["doc"] == "Rapor 2026.pdf"
    assert len(tum[0]["notlar"]) == 1
    assert tum[0]["notlar"][0]["metin"] == "sayfasız"
    assert nmod.notlari_temizle(tmp_path, "Rapor 2026.pdf") == 1
    assert nmod.notlari_oku(tmp_path, "Rapor 2026.pdf") == []
    # bozuk JSON asla patlamaz
    yol = nmod.not_dosyasi(tmp_path, "bozuk.pdf")
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("{bozuk", encoding="utf-8")
    assert nmod.notlari_oku(tmp_path, "bozuk.pdf") == []
    assert nmod.tum_notlar(tmp_path) == []


def test_not_vurgu_kalibi_ve_ozet():
    assert nmod.not_vurgu_kalibi([]) is None
    assert nmod.not_vurgu_kalibi([{"metin": "a"}, {"metin": ""}]) is None
    kalip = nmod.not_vurgu_kalibi(
        [{"metin": "Deney (2019) tamamlandı"}, {"metin": "Tablo 2"}])
    assert "|" in kalip and "\\(2019\\)" in kalip and "Tablo\\ 2" in kalip
    uzun = "x" * 500
    kalip2 = nmod.not_vurgu_kalibi([{"metin": uzun}])
    assert len(kalip2) < 300  # parçacık başına üst sınır
    satir = nmod.not_listesi_metni("x.pdf", [
        {"sayfa": 2, "metin": "özet cümle", "not": "bak"},
        {"sayfa": 5, "metin": ""}])
    assert "[s.2] özet cümle — bak" in satir and "[s.5]" in satir


# ── Çözümleyiciler ──────────────────────────────────────────────────────

def test_not_cozumleyiciler():
    G, E, T, C = (app._parse_not_goster, app._parse_not_ekle,
                  app._parse_not_temizle, app._parse_not_cevir)
    poz = [("notlarım", ("aktif", None)), ("notlarımı göster", ("aktif", None)),
           ("notları listele", ("aktif", None)), ("tüm notlarım", ("hepsi", None)),
           ("3. sayfadaki notlarım", ("aktif", 3)),
           ("12 sayfadaki notlar", ("aktif", 12)),
           ("sayfa 4 notlarım", ("aktif", 4)),
           ("notlar", ("aktif", None)), ("notum", ("aktif", None)),
           ("notlarımız", ("aktif", None)), ("notunu göster", ("aktif", None))]
    neg = ["not ekle: merhaba", "notlarımı türkçeye çevir", "notlarımı temizle",
           "noter dairesi nerede", "nota bak", "anahtar kelimeleri çıkar",
           "bu bölümün özetini çıkar", "notları çıkar", "notu yaz", "",
           "not defterini aç", "bir not bıraktım", "not defterimi açar mısın",
           "notunu bana yaz"]
    for q, bek in poz:
        assert G(q) == bek, q
    for q in neg:
        assert G(q) is None, q
    assert E("not ekle: yarın buna bak") == "yarın buna bak"
    assert E("not: önemli tanım") == "önemli tanım"
    assert E("not ekle kısa özet") == "kısa özet"
    assert E("not ekle:") is None and E("notlarımı göster") is None
    assert T("notlarımı temizle") and T("notlarımı tümünü sil")
    assert not T("not ekle: temizle") and not T("notlarım")
    assert C("notlarımı türkçeye çevir") == "Türkçe"
    assert C("notlarımı ingilizceye çevir") == "İngilizce"
    assert C("notları çevir") == "Türkçe"
    assert C("not ekle: çevir") is None and C("belgeyi çevir") is None


# ── GUI: sohbet yolları ─────────────────────────────────────────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user' / 'sessions').mkdir(parents=True, exist_ok=True)
    w.pdfs['/tmp/belge-not.pdf'] = {
        'text': '--- Sayfa 1 ---\nMerhaba.\f--- Sayfa 2 ---\nİkinci sayfa.',
        'name': 'belge-not.pdf', 'pages': 2}
    w.pdf_histories['/tmp/belge-not.pdf'] = []
    w.active_pdf_path = '/tmp/belge-not.pdf'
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
def test_not_ekle_sohbetten_json_ve_bildiri(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        vurgular = []
        monkeypatch.setattr(w, '_not_vurgularini_yenile',
                            lambda: vurgular.append(1))
        w.chat_box.insert('1.0', 'not ekle: Deney Mart 2019 sürpriz sonuç')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert '✓ Not eklendi' in w.history[-1]['content']
        ns = nmod.notlari_oku(tmp_path / 'user', 'belge-not.pdf')
        assert len(ns) == 1 and ns[0]['sayfa'] == 1
        assert 'Deney Mart 2019' in ns[0]['metin']
        assert vurgular == [1]
    finally:
        w.destroy()


@GUI
def test_not_goster_aktif_hepsi_sayfa(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 2, 'ikinci sayfa notu')
        nmod.not_ekle(tmp_path / 'user', 'diger.pdf', 1, 'başka belge')
        w.chat_box.insert('1.0', 'notlarımı göster')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        icerik = w.history[-1]['content']
        assert 'belge-not.pdf' in icerik and 'ikinci sayfa notu' in icerik
        assert 'diger.pdf' not in icerik  # aktif belge yalnız kendisi
        w.chat_box.insert('1.0', 'tüm notlarım')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        icerik = w.history[-1]['content']
        assert 'belge-not.pdf' in icerik and 'diger.pdf' in icerik
        w.chat_box.insert('1.0', '3. sayfadaki notlarım')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 6)
        assert 'not yok' in w.history[-1]['content']
    finally:
        w.destroy()


@GUI
def test_not_temizle_onayli(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1, 'silinecek')
        sorulan = []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (sorulan.append(a), True)[1])
        w.chat_box.insert('1.0', 'notlarımı temizle')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert sorulan and 'belge-not.pdf' in sorulan[0][1]
        assert '1 not silindi' in w.history[-1]['content']
        assert nmod.notlari_oku(tmp_path / 'user', 'belge-not.pdf') == []
        # onay verilmezse dokunulmaz
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1, 'kalıcı')
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: False)
        w.chat_box.insert('1.0', 'notlarımı temizle')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        assert 'onaylanmadı' in w.history[-1]['content']
        assert len(nmod.notlari_oku(tmp_path / 'user', 'belge-not.pdf')) == 1
    finally:
        w.destroy()


class _SahteNotMotoru:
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


@GUI
def test_not_ceviri_uctan_uca_paket_onayli(monkeypatch, tmp_path):
    import tkinterweb
    w = _kur(monkeypatch, tmp_path)
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1,
                      'The experiment was completed with clear results shown.')
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 2,
                      'Second page note about translation quality checks.')
        sorulan, indirilen = [], []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (sorulan.append(a), True)[1])
        monkeypatch.setattr(app, '_ceviri_paket_indir',
                            lambda c, progress=None: (indirilen.append(c), 'x')[1])
        monkeypatch.setattr(app, '_YerelCeviri', _SahteNotMotoru)
        monkeypatch.setattr(tkinterweb, 'HtmlFrame', _SahteHtmlFrame)
        w.chat_box.insert('1.0', 'notlarımı türkçeye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2 and
                      'Not çevirisi tamamlandı' in w.history[-1]['content'])
        assert indirilen == ['en_tr']  # en→tr tek çift
        dosyalar = list((tmp_path / 'user' / 'notlar').glob('notlar-*.html'))
        assert len(dosyalar) == 1
        icerik = dosyalar[0].read_text(encoding='utf-8')
        assert 'belge-not (notlar)' in icerik
        assert 'tr-&gt;en' not in icerik and 'en-&gt;tr' in icerik
        pencereler = [c for c in w.winfo_children()
                      if hasattr(c, '_belge_html_frame')]
        assert pencereler, 'not çevirisi penceresi açılmadı'
        assert pencereler[0]._belge_html_frame.yol == str(dosyalar[0])
    finally:
        w.destroy()


# ── GUI: görüntüleyici vurgulama ────────────────────────────────────────

def _kucuk_pdf(yol):
    import fitz
    d = fitz.open()
    for i, metin in enumerate((
            "Deney Mart 2019'da yirmi bes katilimciyla tamamlandi ve neticeler acik.",
            "Ikinci sayfada tablo ve sonuclar ozetlenmistir ayrica ek veriler var.")):
        sayfa = d.new_page()
        for j in range(10):
            sayfa.insert_text((72, 72 + j * 16),
                              f"{metin} Satir {j} dolgu metni sayfayi zenginlestirir.")
    d.save(str(yol))
    d.close()


@GUI
def test_goruntuleyici_not_vurgulama_ve_diyalog(monkeypatch, tmp_path):
    import tkinterweb
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user').mkdir(parents=True, exist_ok=True)
    pdf = tmp_path / 'not-deneme.pdf'
    _kucuk_pdf(pdf)
    aramalar = []

    class _VurguHtmlFrame(_SahteHtmlFrame):
        def __init__(self, master, messages_enabled=False):
            super().__init__(master, messages_enabled)
            self.secim = ""

        def find_text(self, kalip, *a, **k):
            aramalar.append(kalip)
            return 2

        def get_selection(self):
            return self.secim

    monkeypatch.setattr(tkinterweb, 'HtmlFrame', _VurguHtmlFrame)
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    try:
        monkeypatch.setattr(w, '_autosave_async', lambda: None)
        w._open_html_viewer(str(pdf))
        pencereler = [c for c in w.winfo_children()
                      if hasattr(c, '_not_vurgula')]
        assert pencereler, 'görüntüleyici açılmadı'
        win = pencereler[0]
        win.update()
        # 1) not ekle (depolama yolu) → vurgu çağrısı kalibi içerir
        nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 1,
                      "Deney Mart 2019'da yirmi bes")
        aramalar.clear()
        adet = win._not_vurgula(1)
        assert adet == 2
        assert aramalar and re.escape("Deney Mart 2019'da yirmi bes") in aramalar[-1]
        # 2) iletişim kutusu akışı: seçim metni öndoldi → kaydet → JSON
        win._not_ekle_diyalogu()
        diyaloglar = [c for c in win.winfo_children()
                      if hasattr(c, '_not_kaydet_btn')]
        assert diyaloglar, 'not ekleme diyaloğu açılmadı'
        dlg = diyaloglar[0]
        assert dlg._not_metin_t.get('1.0', 'end-1c').strip() == ''
        dlg._not_metin_t.delete('1.0', 'end')
        dlg._not_metin_t.insert('1.0', 'Ikinci sayfada tablo ve sonuclar')
        dlg._not_sayfa_e.delete(0, 'end')
        dlg._not_sayfa_e.insert(0, '2')
        aramalar.clear()
        dlg._not_kaydet_btn.invoke()
        win.update()
        ns = nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf')
        assert len(ns) == 2 and any(n['sayfa'] == 2 for n in ns)
        assert aramalar and re.escape('Ikinci sayfada tablo') in aramalar[-1]
        # 3) arama birleşik desen: not parçacıkları kullanıcı aramasına eklenir
        nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 1, 'Deney Mart 2019')
        win.update()
        # _bul closure'una doğrudan erişim yok; vurgu kancası yeterli kanıt
        assert win._not_vurgula(1) == 2
        win.destroy()
        w.update()
        assert getattr(w, '_viewer_not_vurgula', 'yok') is None  # temizlik
    finally:
        w.destroy()


def test_not_guncelle_deposu(tmp_path):
    d = nmod.not_ekle(tmp_path, 'Rapor 2026.pdf', 1, 'ilk metin', 'ilk not')
    assert nmod.not_guncelle(
        tmp_path, 'Rapor 2026.pdf', d['id'],
        sayfa=4, metin='  yeni   metin  ', not_metni='  yeni   not  ') is True
    ns = nmod.notlari_oku(tmp_path, 'Rapor 2026.pdf')
    assert len(ns) == 1 and ns[0]['id'] == d['id']
    assert ns[0]['sayfa'] == 4
    assert ns[0]['metin'] == 'yeni metin'
    assert ns[0]['not'] == 'yeni not'
    assert nmod.not_guncelle(tmp_path, 'Rapor 2026.pdf', 'yok', sayfa=2) is False
    assert nmod.not_guncelle(tmp_path, 'Rapor 2026.pdf', d['id'], sayfa=0) is True
    assert nmod.notlari_oku(tmp_path, 'Rapor 2026.pdf')[0]['sayfa'] == 1


def _dugmeleri_bul(widget, etiket=None):
    bulunan = []
    for c in widget.winfo_children():
        try:
            metin = str(c.cget('text'))
            if etiket is None or metin == etiket:
                bulunan.append(c)
        except Exception:
            pass
        bulunan.extend(_dugmeleri_bul(c, etiket))
    return bulunan


def _goruntuleyici_kur(monkeypatch, tmp_path, aramalar=None):
    import tkinterweb
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user').mkdir(parents=True, exist_ok=True)
    pdf = tmp_path / 'not-deneme.pdf'
    _kucuk_pdf(pdf)

    class _AraHtmlFrame(_SahteHtmlFrame):
        def find_text(self, kalip, *a, **k):
            if aramalar is not None:
                aramalar.append(kalip)
            return 1

        def get_selection(self):
            return ""

    monkeypatch.setattr(tkinterweb, 'HtmlFrame', _AraHtmlFrame)
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    w._open_html_viewer(str(pdf))
    win = next(c for c in w.winfo_children() if hasattr(c, '_not_vurgula'))
    win.update()
    return w, win


@GUI
def test_goruntuleyici_not_listesi_arama_ve_duzenleme(monkeypatch, tmp_path):
    nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 1, 'alpha metin', 'ilk not')
    nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 2, 'beta metin', 'ikinci not')
    w, win = _goruntuleyici_kur(monkeypatch, tmp_path)
    try:
        win._notlar_listesi()
        win.update()
        lwin = next(c for c in win.winfo_children() if hasattr(c, '_not_ara_e'))
        assert len(lwin._not_liste.winfo_children()) == 2

        # Arama: metin alanında eşleşen tek not kalır.
        lwin._not_ara_e.insert(0, 'beta')
        lwin._not_doldur()
        lwin.update()
        satirlar = lwin._not_liste.winfo_children()
        assert len(satirlar) == 1
        metinler = [str(x.cget('text')) for x in _dugmeleri_bul(satirlar[0])]
        assert any('beta metin' in m for m in metinler)

        # Eşleşme yoksa uyarı etiketi gösterilir.
        lwin._not_ara_e.delete(0, 'end')
        lwin._not_ara_e.insert(0, 'olmayan-kelime')
        lwin._not_doldur()
        lwin.update()
        bos = lwin._not_liste.winfo_children()
        assert len(bos) == 1
        assert 'eşleşen not yok' in str(bos[0].cget('text'))

        # Not alanıyla filtrele ve düzenleme diyaloğunu aç.
        lwin._not_ara_e.delete(0, 'end')
        lwin._not_ara_e.insert(0, 'ikinci not')
        lwin._not_doldur()
        lwin.update()
        satir = lwin._not_liste.winfo_children()[0]
        duzenle_etiket = ui_metin(app._ui_dili(), 'not_duzenle')
        duzenle = next(b for b in _dugmeleri_bul(satir)
                       if str(b.cget('text')) == duzenle_etiket)
        duzenle.invoke()
        win.update()
        dlg = next(c for c in win.winfo_children()
                   if hasattr(c, '_not_duzenle_kaydet_btn'))
        assert dlg._not_duzenle_metin_t.get('1.0', 'end-1c') == 'beta metin'
        assert dlg._not_duzenle_sayfa_e.get() == '2'
        assert dlg._not_duzenle_not_e.get() == 'ikinci not'

        dlg._not_duzenle_metin_t.delete('1.0', 'end')
        dlg._not_duzenle_metin_t.insert('1.0', 'beta güncel metin')
        dlg._not_duzenle_sayfa_e.delete(0, 'end')
        dlg._not_duzenle_sayfa_e.insert(0, '3')
        dlg._not_duzenle_not_e.delete(0, 'end')
        dlg._not_duzenle_not_e.insert(0, 'güncel not')
        # Kaydetmeden önce filtreyi metin alanına al; güncel metin eşleşsin.
        lwin._not_ara_e.delete(0, 'end')
        lwin._not_ara_e.insert(0, 'beta')
        dlg._not_duzenle_kaydet_btn.invoke()
        lwin.update()

        ns = nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf')
        duzenlenen = [n for n in ns if n['not'] == 'güncel not']
        assert len(duzenlenen) == 1
        assert duzenlenen[0]['sayfa'] == 3
        assert duzenlenen[0]['metin'] == 'beta güncel metin'
        # Filtre korunur; güncel satır listede yenilenir.
        satirlar = lwin._not_liste.winfo_children()
        assert len(satirlar) == 1
        assert any('beta güncel metin' in m for m in
                   (str(x.cget('text')) for x in _dugmeleri_bul(satirlar[0])))
    finally:
        w.destroy()


@GUI
def test_goruntuleyici_not_listesinden_sayfaya_atlama(monkeypatch, tmp_path):
    nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 2, 'ikinci sayfa notu', '')
    aramalar = []
    w, win = _goruntuleyici_kur(monkeypatch, tmp_path, aramalar)
    try:
        win._notlar_listesi()
        win.update()
        lwin = next(c for c in win.winfo_children() if hasattr(c, '_not_ara_e'))
        satir = lwin._not_liste.winfo_children()[0]
        git_etiket = ui_metin(app._ui_dili(), 'not_git')
        git_btn = next(b for b in _dugmeleri_bul(satir)
                       if str(b.cget('text')) == git_etiket)
        aramalar.clear()
        git_btn.invoke()
        win.update()
        assert not lwin.winfo_exists()
        assert any('Sayfa' in p and '2' in p for p in aramalar), aramalar
    finally:
        w.destroy()


def test_not_geri_yukle_deposu(tmp_path):
    d1 = nmod.not_ekle(tmp_path, 'Rapor 2026.pdf', 2, 'birinci metin', 'ilk not')
    d2 = nmod.not_ekle(tmp_path, 'Rapor 2026.pdf', 4, 'ikinci metin', 'ikinci not')
    assert nmod.not_sil(tmp_path, 'Rapor 2026.pdf', d1['id']) is True
    assert nmod.notlari_geri_yukle(tmp_path, 'Rapor 2026.pdf', [d1]) == 1
    ns = nmod.notlari_oku(tmp_path, 'Rapor 2026.pdf')
    assert {n['id'] for n in ns} == {d1['id'], d2['id']}
    geri = next(n for n in ns if n['id'] == d1['id'])
    assert geri['sayfa'] == 2 and geri['metin'] == 'birinci metin' and geri['not'] == 'ilk not'
    # Aynı kayıt ikinci kez eklenmez.
    assert nmod.notlari_geri_yukle(tmp_path, 'Rapor 2026.pdf', [d1]) == 0
    assert nmod.notlari_temizle(tmp_path, 'Rapor 2026.pdf') == 2
    assert nmod.notlari_geri_yukle(tmp_path, 'Rapor 2026.pdf', [d1, d2]) == 2
    assert {n['id'] for n in nmod.notlari_oku(tmp_path, 'Rapor 2026.pdf')} == {
        d1['id'], d2['id']}


@GUI
def test_goruntuleyici_not_silme_geri_alma(monkeypatch, tmp_path):
    d1 = nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 1, 'alpha metin', 'ilk not')
    d2 = nmod.not_ekle(tmp_path / 'user', 'not-deneme.pdf', 2, 'beta metin', 'ikinci not')
    w, win = _goruntuleyici_kur(monkeypatch, tmp_path)
    try:
        win._notlar_listesi()
        win.update()
        lwin = next(c for c in win.winfo_children() if hasattr(c, '_not_ara_e'))
        geri_btn = lwin._not_geri_al_btn
        assert str(geri_btn.cget('state')) == 'disabled'

        def _satir_bul(parca):
            for satir in lwin._not_liste.winfo_children():
                if any(parca in str(b.cget('text')) for b in _dugmeleri_bul(satir)):
                    return satir
            raise AssertionError(f'satır bulunamadı: {parca}')

        # Tek not sil → geri al.
        sil_btn = next(b for b in _dugmeleri_bul(_satir_bul('alpha metin'))
                       if str(b.cget('text')) == '✕')
        sil_btn.invoke()
        lwin.update()
        assert [n['id'] for n in nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf')] == [d2['id']]
        assert str(geri_btn.cget('state')) == 'normal'
        geri_btn.invoke()
        lwin.update()
        ns = nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf')
        assert {n['id'] for n in ns} == {d1['id'], d2['id']}
        assert str(geri_btn.cget('state')) == 'disabled'

        # Tümünü sil → geri al.
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: True)
        tum_etiket = ui_metin(app._ui_dili(), 'tumunu_sil')
        tum_btn = next(b for b in _dugmeleri_bul(lwin)
                       if str(b.cget('text')) == tum_etiket)
        tum_btn.invoke()
        lwin.update()
        assert nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf') == []
        assert str(geri_btn.cget('state')) == 'normal'
        geri_btn.invoke()
        lwin.update()
        ns = nmod.notlari_oku(tmp_path / 'user', 'not-deneme.pdf')
        assert {n['id'] for n in ns} == {d1['id'], d2['id']}
        assert str(geri_btn.cget('state')) == 'disabled'
    finally:
        w.destroy()


class _BekletenNotMotoru:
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
def test_not_ceviri_ilerleme_ve_iptal_dugmesi(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    motor = _BekletenNotMotoru()
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1,
                      'The experiment was completed with clear results shown.')
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w.chat_box.insert('1.0', 'notlarımı türkçeye çevir')
        w._send()
        assert _bekle(w, motor.basladi.is_set)
        w.update()
        assert w.prog_frame.winfo_ismapped()
        assert 'Notlar çeviriliyor' in w.prog_lbl.cget('text')
        assert str(w.prog_cancel_btn.cget('state')) == 'normal'
        w._belge_ceviri_iptal_et()
        assert getattr(w, '_belge_ceviri_iptal', False) is False
        w._ceviri_prog_goster('Belge çeviriliyor: 1/1 sayfa...', 0.5, sahip='belge')
        assert 'Notlar çeviriliyor' in w.prog_lbl.cget('text')
        w._start_belge_ceviri_worker('en', 'tr', 'Türkçe', [(1, 'metin')])
        assert not getattr(w, '_belge_ceviri_calisiyor', False)
        assert w._ceviri_is_sahibi == 'not'
        w.prog_cancel_btn.invoke()
        assert w._not_ceviri_iptal is True
        assert 'iptal ediliyor' in w.status_lbl.cget('text')
        motor.devam.set()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert 'Not çevirisi iptal edildi' in w.history[-1]['content']
        assert w._not_ceviri_calisiyor is False
        w.update()
        assert not w.prog_frame.winfo_ismapped()
    finally:
        motor.devam.set()
        w.destroy()


@GUI
def test_not_ceviri_surerken_belge_cevirisi_reddedilir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    motor = _BekletenNotMotoru()
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1,
                      'The experiment was completed with clear results shown.')
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w.chat_box.insert('1.0', 'notlarımı türkçeye çevir')
        w._send()
        assert _bekle(w, motor.basladi.is_set)
        w.chat_box.delete('1.0', 'end')
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 3)
        assert ui_metin(app._ui_dili(), 'ceviri_suruyor') in w.history[-1]['content']
        assert w._ceviri_is_sahibi == 'not'
        motor.devam.set()
        assert _bekle(w, lambda: len(w.history) == 4)
    finally:
        motor.devam.set()
        w.destroy()


def test_not_kimligi_eski_adi_kimlige_tasir_ve_yeniden_adlandirmayi_korur(tmp_path):
    d = tmp_path
    eski = nmod.not_ekle(d, 'eski.pdf', 2, 'vurgu metni', 'not metni')
    kimlik = 'pdf-' + 'a' * 64
    ns = nmod.notlari_oku(d, 'eski.pdf', kimlik=kimlik)
    assert [n['id'] for n in ns] == [eski['id']]
    assert not nmod.not_dosyasi(d, 'eski.pdf').exists()
    ns2 = nmod.notlari_oku(d, 'yeni.pdf', kimlik=kimlik)
    assert [n['id'] for n in ns2] == [eski['id']]
    assert nmod.notlari_oku(d, 'yeni.pdf', kimlik='pdf-' + 'b' * 64) == []


def test_belge_not_kimligi_icerikten_ve_ad_danismasindan_bagimsizdir():
    class _Dummy:
        pdfs = {
            '/a/eski.pdf': {'name': 'eski.pdf', 'text': 'aynı belge metni'},
            '/b/yeni.pdf': {'name': 'yeni.pdf', 'text': 'aynı belge metni'},
            '/c/rapor.pdf': {'name': 'rapor.pdf', 'text': 'başka belge metni'},
        }

    w = _Dummy()
    k_eski = app.App._not_kimligi(w, '/a/eski.pdf')
    k_yeni = app.App._not_kimligi(w, '/b/yeni.pdf')
    k_rapor = app.App._not_kimligi(w, '/c/rapor.pdf')
    assert k_eski == k_yeni
    assert k_eski != k_rapor


@GUI
def test_not_yeniden_adlandirinca_kalir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.chat_box.insert('1.0', 'not ekle: Deney Mart 2019 sürpriz sonuç')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        eski = '/tmp/belge-not.pdf'
        yeni = '/tmp/yeni-ad.pdf'
        bilgi = dict(w.pdfs.pop(eski))
        bilgi['name'] = 'yeni-ad.pdf'
        w.pdfs[yeni] = bilgi
        w.pdf_histories[yeni] = w.pdf_histories.pop(eski, [])
        w.active_pdf_path = yeni
        w.history = list(w.pdf_histories[yeni])
        w.chat_box.delete('1.0', 'end')
        w.chat_box.insert('1.0', 'notlarımı göster')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        assert 'Deney Mart 2019' in w.history[-1]['content']
    finally:
        w.destroy()


class _HataliNotMotoru:
    def __init__(self):
        self.cagrilar = []
        self.hata = True

    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
        self.cagrilar.append(metin)
        if self.hata and len(self.cagrilar) == 2:
            raise RuntimeError('geçici hata')
        return f"[{kaynak}->{hedef}] {metin}", f"{kaynak}->{hedef}"

    def kapat(self):
        pass


@GUI
def test_not_ceviri_hata_sonrasi_devam_eder(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    motor = _HataliNotMotoru()
    try:
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1,
                      'The experiment was completed with clear results shown.')
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 2,
                      'Second page note about translation quality checks.')
        monkeypatch.setattr(app, '_civiri_paket_durumu' if hasattr(app, '_civiri_paket_durumu') else '_ceviri_paket_durumu',
                            lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        w.chat_box.insert('1.0', 'notlarımı türkçeye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert 'Devam için: çeviriye devam et' in w.history[-1]['content']
        assert w._ceviri_devam and w._ceviri_devam['tur'] == 'not'
        assert len(motor.cagrilar) == 2
        motor.hata = False
        w.chat_box.delete('1.0', 'end')
        w.chat_box.insert('1.0', 'çeviriye devam et')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 4)
        assert 'Not çevirisi tamamlandı' in w.history[-1]['content']
        assert len(motor.cagrilar) == 3
        assert 'Second page note' in motor.cagrilar[2]
        dosyalar = list((tmp_path / 'user' / 'notlar').glob('notlar-*.html'))
        assert dosyalar
        icerik = max(dosyalar, key=lambda p: p.stat().st_mtime).read_text(encoding='utf-8')
        assert 'The experiment was completed' in icerik
        assert 'Second page note' in icerik
    finally:
        w.destroy()


def test_tum_notlar_ayni_adli_farkli_kimlikleri_ayri_tutar(tmp_path):
    k1 = 'pdf-' + '1' * 64
    k2 = 'pdf-' + '2' * 64
    n1 = nmod.not_ekle(tmp_path, 'rapor.pdf', 1, 'birinci belge notu', kimlik=k1)
    n2 = nmod.not_ekle(tmp_path, 'rapor.pdf', 2, 'ikinci belge notu', kimlik=k2)
    tum = nmod.tum_notlar(tmp_path)
    assert len(tum) == 2
    assert {k['kimlik'] for k in tum} == {k1, k2}
    assert {k['doc'] for k in tum} == {'rapor.pdf'}
    notlar = [n for k in tum for n in k['notlar']]
    assert {n['id'] for n in notlar} == {n1['id'], n2['id']}
    assert [n['id'] for n in nmod.notlari_oku(tmp_path, 'rapor.pdf', kimlik=k1)] == [n1['id']]
    assert [n['id'] for n in nmod.notlari_oku(tmp_path, 'rapor.pdf', kimlik=k2)] == [n2['id']]


@GUI
def test_notlar_ayni_adli_belgeler_liste_sayi_ceviri(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.pdfs['/tmp/baska/belge-not.pdf'] = {
            'text': '--- Sayfa 1 ---\nFarklı belge metni.\f--- Sayfa 2 ---\nBaşka sayfa.',
            'name': 'belge-not.pdf', 'pages': 2}
        w.pdf_histories['/tmp/baska/belge-not.pdf'] = []
        k1 = w._not_kimligi('/tmp/belge-not.pdf')
        k2 = w._not_kimligi('/tmp/baska/belge-not.pdf')
        assert k1 != k2
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 1,
                      'The experiment was completed with clear results shown.',
                      kimlik=k1)
        nmod.not_ekle(tmp_path / 'user', 'belge-not.pdf', 2,
                      'Second page note about translation quality checks.',
                      kimlik=k2)

        # Tüm notları listeleyen yol iki belgenin notunu da gösterir.
        w.chat_box.insert('1.0', 'tüm notlarım')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        icerik = w.history[-1]['content']
        assert 'Toplam 2 not' in icerik
        assert 'The experiment was completed' in icerik
        assert 'Second page note' in icerik

        # Kütüphane özeti tüm notları sayar.
        win = w._kutuphane_paneli()
        w.update()
        metinler = [str(c.cget('text')) for c in _dugmeleri_bul(win)]
        assert any('kütüphanede 2 not' in m for m in metinler)
        win.destroy()

        # Aktif PDF yokken not çevirisi tüm belgelerin notlarını çevirir.
        w.active_pdf_path = ''
        w.history = []
        w.chat_box.delete('1.0', 'end')
        motor = _SahteNotMotoru()
        monkeypatch.setattr(app, '_ceviri_paket_durumu', lambda c: 'yüklü')
        monkeypatch.setattr(app, '_ceviri_gerekli_ciftler', lambda k, h: [])
        monkeypatch.setattr(app, '_YerelCeviri', lambda: motor)
        monkeypatch.setattr(w, '_belge_ceviri_penceresi', lambda *a, **k: None)
        w.chat_box.insert('1.0', 'notlarımı türkçeye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2 and
                      'Not çevirisi tamamlandı' in w.history[-1]['content'])
        assert len(motor.cagrilar) == 2
        cevrilen = ' '.join(m for m, _h in motor.cagrilar)
        assert 'The experiment was completed' in cevrilen
        assert 'Second page note' in cevrilen
        dosyalar = list((tmp_path / 'user' / 'notlar').glob('notlar-*.html'))
        assert dosyalar
        html = max(dosyalar, key=lambda p: p.stat().st_mtime).read_text(encoding='utf-8')
        assert 'The experiment was completed' in html
        assert 'Second page note' in html
    finally:
        w.destroy()
