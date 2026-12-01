"""Tıklanabilir kaynak sayfaları: sohbetten görüntüleyiciye sayfa geçişi.

2026-11-09 kullanıcı seçimi (ask_user): yanıttaki 'Aday sayfalar: 3, 7' düz
yazıydı; kullanıcı numarayı okuyup görüntüleyicide elle 'Git' diyordu. Artık
S.N düğmesi görüntüleyicide o sayfaya atlar (görüntüleyici kapalıysa etkin
PDF ile açılır; HTML yüklenene kadar kısa aralıklarla denenir).
"""
import os
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def _kur(monkeypatch):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    return w


def _sahte_goruntuleyici(w, adet=1):
    w._viewer_toplam_dummy = None  # nitelik adı çakışması olmasın
    w._viewer_html_frame = SimpleNamespace(
        find_text=lambda *a, **k: adet)
    w._viewer_win = SimpleNamespace(
        winfo_exists=lambda: True, lift=lambda: None, focus_set=lambda: None)


def _bul_dugmeler(w, metin):
    bulunan = []

    def _topla(wdg):
        for c in wdg.winfo_children():
            try:
                if isinstance(c, app.ctk.CTkButton) and c.cget('text') == metin:
                    bulunan.append(c)
            except Exception:
                pass
            _topla(c)

    _topla(w.msg_area)
    return bulunan


def _bekle(w, kosul, zaman_asimi=10):
    import time
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


def test_kaynak_gecis_kaynak_bloklari_bagli():
    kaynak = open(app.__file__, encoding='utf-8').read()
    assert 'def _kaynak_sayfasina_git(' in kaynak
    assert kaynak.count('command=lambda sp=_pn: self._kaynak_sayfasina_git(sp)') == 2
    assert 'self._viewer_html_frame = html_frame' in kaynak
    assert 'win.bind("<Destroy>", _viewer_yok)' in kaynak


@GUI
def test_sn_dugmesi_gecis_metodunu_cagirir(monkeypatch):
    """Hem _add_msg hem _rebuild_chat_ui yolunda S.N düğmeleri vardır ve
    tıklandığında sayfayı _kaynak_sayfasina_git'e iletir."""
    w = _kur(monkeypatch)
    try:
        yakalanan = []
        monkeypatch.setattr(app.App, '_kaynak_sayfasina_git',
                            lambda self, p: yakalanan.append(p))
        w._add_msg('assistant', 'yanıt gövdesi', sources=[2, 5])
        d2 = _bul_dugmeler(w, 'S.2')
        d5 = _bul_dugmeler(w, 'S.5')
        assert d2 and d5, '_add_msg yolunda S.N düğmesi yok'
        d5[-1].invoke()
        assert yakalanan == [5]
        # rebuild yolu (oturum yüklemesi)
        yakalanan.clear()
        w._rebuild_chat_ui([
            {'role': 'user', 'content': 'soru'},
            {'role': 'assistant', 'content': 'yanıt', 'sources': [7]},
        ])
        d7 = _bul_dugmeler(w, 'S.7')
        assert d7, '_rebuild_chat_ui yolunda S.N düğmesi yok'
        d7[-1].invoke()
        assert yakalanan == [7]
    finally:
        w.destroy()


@GUI
def test_gecis_acik_goruntuleyicide_sayfa_basligini_bulur(monkeypatch):
    """Görüntüleyici açıkken: sayfa başlığı bulunur, _last_viewer_page ve
    durum güncellenir, pencere öne getirilir."""
    w = _kur(monkeypatch)
    try:
        kaldirildi = []
        goruntuleyici = SimpleNamespace(
            winfo_exists=lambda: True, lift=lambda: kaldirildi.append('lift'),
            focus_set=lambda: None)
        w._viewer_win = goruntuleyici
        w._viewer_html_frame = SimpleNamespace(find_text=lambda *a, **k: 1)
        w._last_html_page_count = 10
        w._kaynak_sayfasina_git(3)
        _bekle(w, lambda: getattr(w, '_last_viewer_page', 0) == 3)
        assert w._last_viewer_page == 3
        assert kaldirildi == ['lift']
    finally:
        w.destroy()


@GUI
def test_gecis_kapali_goruntuleyiciyi_acar(monkeypatch):
    """Görüntüleyici kapalıysa etkin PDF ile açılır ve atlama denenir."""
    w = _kur(monkeypatch)
    try:
        acilan = []

        def _sahte_ac(pdf):
            acilan.append(pdf)
            _sahte_goruntuleyici(w)

        monkeypatch.setattr(w, '_open_html_viewer', _sahte_ac)
        yol = '/tmp/kaynak-test.pdf'
        w.pdfs[yol] = {'text': 'içerik', 'name': 'kaynak-test.pdf', 'pages': 4}
        w.active_pdf_path = yol
        w._kaynak_sayfasina_git(2)
        assert acilan == [yol]
        _bekle(w, lambda: getattr(w, '_last_viewer_page', 0) == 2)
        assert w._last_viewer_page == 2
    finally:
        w.destroy()


@GUI
def test_gecis_sinir_disinda_denemez(monkeypatch):
    """Sayfa toplamı aşıyorsa görüntüleyicide arama başlamaz; durum hata verir."""
    w = _kur(monkeypatch)
    try:
        durumlar = []
        monkeypatch.setattr(w, '_set_status',
                            lambda k, m: durumlar.append((k, m)))
        _sahte_goruntuleyici(w)
        w._last_html_page_count = 10
        w._kaynak_sayfasina_git(99)
        assert getattr(w, '_last_viewer_page', 0) != 99
        assert any(k == 'err' and 'sınır dışında' in m for k, m in durumlar)
        # sayfa sayısı bilinmiyorsa (0) arama yine denenir (kalıpsız desen)
        durumlar.clear()
        w._last_html_page_count = 0
        w._kaynak_sayfasina_git(4)
        _bekle(w, lambda: getattr(w, '_last_viewer_page', 0) == 4)
        assert w._last_viewer_page == 4
    finally:
        w.destroy()
