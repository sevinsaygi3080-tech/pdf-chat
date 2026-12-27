"""aday-62: oturum-yönetimi özelliği geri getirildi (kullanıcı kararı
"özellik-geri-gelsin" — dış-rapor-8 G1'de bilinçli-hariç bırakılan
_load_session_file/_delete_session/_delete_all_sessions üçlüsü tarayıcıya
"Eski oturum dosyaları" bölümüyle yeniden bağlandı).
Desen: tests/test_gecmis_goster.py (per-test @GUI; kaynak-pinleri headless).
AYNI-process kuralı: gecmis_goster ile birlikte koşulmalı (aynı pencere-altyapısı).
"""
import os
import types
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app
from pdfchat_ui_text import METINLER

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ─────────────── mantık (headless) ───────────────

def test_legacy_liste_siralama_ve_suzme(tmp_path):
    (tmp_path / 'a.toml').write_text('x', encoding='utf-8')
    (tmp_path / 'b.toml.gz').write_bytes(b'x')
    (tmp_path / 'c.txt').write_text('x', encoding='utf-8')      # hariç
    (tmp_path / 'd.toml').write_text('x', encoding='utf-8')
    os.utime(tmp_path / 'a.toml', (1000, 1000))
    os.utime(tmp_path / 'b.toml.gz', (2000, 2000))
    os.utime(tmp_path / 'd.toml', (3000, 3000))
    liste = app._legacy_session_dosyalari(str(tmp_path))
    assert [Path(f).name for f in liste] == ['d.toml', 'b.toml.gz', 'a.toml']


def test_legacy_liste_olmayan_klasor_bos(tmp_path):
    assert app._legacy_session_dosyalari(str(tmp_path / 'yok')) == []


def test_kaynak_pinleri():
    kaynak = Path(app.__file__).read_text(encoding='utf-8')
    kaynak += Path(app.__file__).with_name('pdfchat_oturum_tarayici_ui.py').read_text(encoding='utf-8')
    for ad in ('_load_session_file', '_delete_session', '_delete_all_sessions'):
        assert kaynak.count(f'def {ad}(') == 1, ad
    assert 'def _legacy_session_dosyalari(' in kaynak
    assert 'legacy_files = _legacy_session_dosyalari()' in kaynak
    assert 'not pdf_files and not legacy_files' in kaynak
    assert METINLER['eski_oturumlar']['tr'] == '— Eski oturum dosyaları —'
    assert 'self._load_session_file(f, win)' in kaynak
    assert 'self._delete_session(f, rf)' in kaynak
    assert 'self._delete_all_sessions(win)' in kaynak
    assert METINLER['eski_oturumlari_sil']['tr'] == 'Eski oturumların tümünü sil'
    assert '"eski_oturumlari_sil"' in kaynak


# ─────────────── GUI (xvfb) ───────────────────────

def _app_kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setattr(type(app.CONFIG), 'SESSION_DIR',
                        property(lambda self: str(tmp_path)))
    monkeypatch.setattr(type(app.CONFIG), 'PDF_SESSIONS_DIR',
                        property(lambda self: str(tmp_path / 'pdf_sessions')))
    (tmp_path / 'pdf_sessions').mkdir(exist_ok=True)  # üretimde import-zamanı makedirs var
    return app.App()


def _tum_cocuklar(w):
    for c in w.winfo_children():
        yield c
        yield from _tum_cocuklar(c)


@GUI
def test_tarayici_eski_oturum_bolumu_gosterir(monkeypatch, tmp_path):
    w = _app_kur(monkeypatch, tmp_path)
    try:
        app.save_session_compressed(str(tmp_path / 'eski1.toml.gz'),
                                    {'pdf_path': '', 'history': []})
        app.save_session_compressed(str(tmp_path / 'eski2.toml.gz'),
                                    {'pdf_path': '', 'history': []})
        w._open_session_browser()
        toplevel = [x for x in _tum_cocuklar(w)
                    if isinstance(x, app.ctk.CTkToplevel)
                    and x.title() == 'PDF Geçmiş Oturumları']
        assert toplevel, 'tarayıcı-penceresi-açılmadı'
        win = toplevel[0]
        butonlar = [c.cget('text') for c in _tum_cocuklar(win)
                    if isinstance(c, app.ctk.CTkButton)]
        assert 'Eski oturumların tümünü sil' in butonlar
        assert butonlar.count('Yükle') >= 2 and butonlar.count('Sil') >= 2
        etiketler = [c.cget('text') for c in _tum_cocuklar(win)
                     if isinstance(c, app.ctk.CTkLabel)]
        assert '— Eski oturum dosyaları —' in etiketler
        assert any('eski1.toml.gz' in t for t in etiketler)
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_sil_tekli_dosya_kaldirir(monkeypatch, tmp_path):
    w = _app_kur(monkeypatch, tmp_path)
    try:
        f = tmp_path / 'silinecek.toml.gz'
        app.save_session_compressed(str(f),
                                    {'session_id': '20260101_000000_test', 'history': []})
        assert f.exists()
        yok_edilen = []
        sahte_satir = types.SimpleNamespace(destroy=lambda: yok_edilen.append(1))
        w._delete_session(str(f), sahte_satir)
        assert not f.exists()
        assert yok_edilen, 'satır-yok-edilmedi'
    finally:
        w.destroy()
