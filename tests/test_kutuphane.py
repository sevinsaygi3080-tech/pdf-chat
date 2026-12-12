"""Kütüphane paneli (2026-11-09, onaylı aday 3).

Oturumdaki belgeler + kalıcı data/pdf kopyaları tek pencerede; satır
eylemleri kanonik yöntemlere delege eder (_set_active_pdf / _remove_pdf /
_dosyalari_yuklemeye_basla / _open_html_viewer). Sohbet komutu: 'kütüphane'
/ 'belgelerim' / 'belge listesi' (çevir/özetle/sil… eylem sözcükleri reddi).
"""
import os
import time

import pytest

import pdf_chat_app_v44 as app
import pdfchat_notlar as nmod

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user' / 'pdf').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'user' / 'notlar').mkdir(parents=True, exist_ok=True)
    w.pdfs['/kitap/rapor-a.pdf'] = {
        'text': '--- Sayfa 1 ---\nA.\f--- Sayfa 2 ---\nB.',
        'name': 'rapor-a.pdf', 'pages': 2, 'words': 120, 'chars': 600}
    w.pdfs['/kitap/rapor-b.pdf'] = {
        'text': '--- Sayfa 1 ---\nC.',
        'name': 'rapor-b.pdf', 'pages': 1, 'words': 40, 'chars': 200}
    w.pdf_histories['/kitap/rapor-a.pdf'] = [
        {'role': 'user', 'content': 'selam'}, {'role': 'assistant', 'content': 'merhaba'}]
    w.pdf_histories['/kitap/rapor-b.pdf'] = []
    w.active_pdf_path = '/kitap/rapor-a.pdf'
    w.history = list(w.pdf_histories['/kitap/rapor-a.pdf'])
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    # Kalıcı klasör: rapor-b oturumda zaten var → listelenmez; c.pdf listelenir
    (tmp_path / 'user' / 'pdf' / 'c-belgesi.pdf').write_bytes(b'%PDF-1.4 sahte')
    (tmp_path / 'user' / 'pdf' / 'rapor-b.pdf').write_bytes(b'%PDF-1.4 sahte')
    return w


def _satir(win, yol):
    return win._kutuphane_satirlar[yol]


@GUI
def test_pdf_sidebar_keeps_library_items_visible(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.geometry("1280x728")
        for path in w.pdfs:
            w._add_pdf_widget(path)
        w.update()
        assert len(w.pdfs) == 2
        assert w.pdf_list_frame._parent_frame.winfo_height() >= 112
    finally:
        w.destroy()


@GUI
def test_kutuphane_paneli_ozet_ve_satirlar(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        nmod.not_ekle(tmp_path / 'user', 'rapor-a.pdf', 1, 'bir not')
        win = w._kutuphane_paneli()
        win.update()
        assert win._kutuphane_satirlar.keys() == {
            '/kitap/rapor-a.pdf', '/kitap/rapor-b.pdf'}
        a = _satir(win, '/kitap/rapor-a.pdf')
        b = _satir(win, '/kitap/rapor-b.pdf')
        assert str(a['aktif'].cget('state')) == 'disabled'   # zaten aktif
        assert str(b['aktif'].cget('state')) != 'disabled'
        metin = str(a['ozet'].cget('text'))
        assert 'not: 1' in metin and 'sohbet: 2 ileti' in metin
        assert '2 sayfa' in metin and '120 kelime' in metin
        metin_b = str(b['ozet'].cget('text'))
        assert 'not: 0' in metin_b and 'sohbet: 0 ileti' in metin_b
        # kalıcı bölüm: c-belgesi.pdf var; rapor-b oturumda olduğundan yok
        assert list(win._kalici_satirlar) == ['c-belgesi.pdf']
        # ikinci çağrı yeni pencere AÇMAZ, mevcudu odaklar
        win2 = w._kutuphane_paneli()
        assert win2 is win
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_kutuphane_aktif_yap_degistirir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        win = w._kutuphane_paneli()
        win.update()
        _satir(win, '/kitap/rapor-b.pdf')['aktif'].invoke()
        win.update()
        assert w.active_pdf_path == '/kitap/rapor-b.pdf'
        assert w.history == []
        # panel yeniden doldu: artık rapor-b'nin düğmesi pasif
        assert str(_satir(win, '/kitap/rapor-b.pdf')['aktif'].cget('state')) == 'disabled'
        assert str(_satir(win, '/kitap/rapor-a.pdf')['aktif'].cget('state')) != 'disabled'
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_kutuphane_kaldir_onayli_ve_notlar_kalir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        nmod.not_ekle(tmp_path / 'user', 'rapor-b.pdf', 1, 'kalıcı not')
        cevaplar = []
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: (cevaplar.append(a), True)[1])
        win = w._kutuphane_paneli()
        win.update()
        _satir(win, '/kitap/rapor-b.pdf')['kaldir'].invoke()
        win.update()
        assert cevaplar and 'rapor-b.pdf' in cevaplar[0][1]
        assert '/kitap/rapor-b.pdf' not in w.pdfs
        assert '/kitap/rapor-b.pdf' not in win._kutuphane_satirlar
        assert nmod.notlari_oku(tmp_path / 'user', 'rapor-b.pdf')  # notlar duruyor
        # şimdi rapor-b kalıcı klasörde oturum-dışı olduğundan listelenir
        assert 'rapor-b.pdf' in win._kalici_satirlar
        # onay verilmezse dokunulmaz
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: False)
        _satir(win, '/kitap/rapor-a.pdf')['kaldir'].invoke()
        assert '/kitap/rapor-a.pdf' in w.pdfs
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_kutuphane_goruntule_ve_kalici_yukle(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        acilan, yuklenen = [], []
        monkeypatch.setattr(w, '_open_viewer_dialog', lambda p: acilan.append(p))  # aday-87b: Görüntüle → seçim-diyaloğu
        monkeypatch.setattr(w, '_dosyalari_yuklemeye_basla',
                            lambda yollar: yuklenen.extend(yollar))
        win = w._kutuphane_paneli()
        win.update()
        _satir(win, '/kitap/rapor-a.pdf')['goruntule'].invoke()
        assert acilan == ['/kitap/rapor-a.pdf']
        win._kalici_satirlar['c-belgesi.pdf']['yukle'].invoke()
        assert yuklenen == [str(tmp_path / 'user' / 'pdf' / 'c-belgesi.pdf')]
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_kutuphane_sohbet_komutu_acar(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.chat_box.insert('1.0', 'belgelerim')
        w._send()
        son = time.monotonic() + 10
        while time.monotonic() < son:
            w.update()
            if getattr(w, '_kutuphane_pencere', None) is not None:
                break
            time.sleep(0.03)
        win = getattr(w, '_kutuphane_pencere', None)
        assert win is not None and win.winfo_exists()
        assert w.history and w.history[-1]['role'] == 'user'
        assert w.history[-1]['content'] == 'belgelerim'
        # eylem sözcüklü sorgu panele gitmez (özetle → panel değil, normal akış)
        w._kutuphane_pencere = None
        w.chat_box.insert('1.0', 'kütüphaneyi özetle')
        w._send()
        w.update()
        assert getattr(w, '_kutuphane_pencere', None) is None
        win.destroy()
    finally:
        w.destroy()
