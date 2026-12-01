"""aday-72: S.N atlama ↔ açılış-geri-yükleme yarışı düzeltmesi.

Kullanıcı kanıtı (2026-11-13): görüntüleyici kapalıyken yanıttaki S.N
düğmesine basılınca görüntüleyici açılıyor; aday-70 geri-yüklemesi (son
okunan/imin koyulduğu sayfa) atlamayla yarışıp geç kalabiliyordu — canlı
kanıt: deneme-0'da hedef 4 iken son sayfa 3 oldu. Düzeltme: bekleyen-atlama
işareti; geri-yükleme işaret varken KALICI vazgeçer, atlama kendi hedefine
gider ve işareti temizler.
"""
import os
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def test_aday72_pinler():
    src = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    # son-tarih S.N kapalı-görüntüleyici yolunda, açmadan ÖNCE set edilir
    assert 'self._aday72_atlama_son = time.monotonic() + 15.0' in src
    # geri-yükleme son-tarih penceresinde KALICI vazgeçer (yeniden planlamaz)
    assert ('if time.monotonic() < float(\n'
            '                        getattr(self, "_aday72_atlama_son", 0.0) '
            'or 0.0):') in src
    # atlama başarı ve tükenme dallarında son-tarihi kapatır
    assert src.count('self._aday72_atlama_son = 0.0') == 2
    # yeni pencere sayfa-durumunu sıfırlar (bayat-pin/son-sayfa yarışı)
    assert 'self._last_viewer_page = 0' in src
    assert 'self._aday70_sayfa_pin = None' in src
    # restore bu pencerede atlama indi ise de vazgeçer (v2 deliği)
    assert 'if int(getattr(self, "_last_viewer_page", 0) or 0) > 0:' in src


def _kucuk_pdf(yol, n=5):
    import fitz

    d = fitz.open()
    for i in range(n):
        sayfa = d.new_page()
        for j in range(6):
            sayfa.insert_text((72, 72 + j * 18),
                              f"Sayfa {i + 1} / {n} satir {j} dolgu metni "
                              "belgeyi zenginlestirir ayrica.")
    d.save(str(yol))
    d.close()


def _kur(monkeypatch, tmp_path):
    import pdf_chat_app_v44 as app

    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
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
def test_sn_atlamasi_geri_yuklemeyi_ezmez(monkeypatch, tmp_path):
    """Kapalı görüntüleyicide S.N: son-sayfa HEDEF olmalı, konum değil."""
    import pdfchat_okuma as omod

    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'yarıs.pdf'
        _kucuk_pdf(pdf)
        omod.konum_yaz(tmp_path / 'user', 'yarıs.pdf', 3)  # im/son-okunan
        w.pdfs[str(pdf)] = {'text': 'içerik', 'name': 'yarıs.pdf', 'pages': 5}
        w.active_pdf_path = str(pdf)
        w._kaynak_sayfasina_git(4)  # görüntüleyici kapalı → açılır
        assert _bekle(w, lambda: getattr(w, '_last_viewer_page', 0) == 4), \
            'S.N hedefine gidilemedi'
        time.sleep(1.2)  # geç-gelen yarış-döngüsü penceresi
        for _ in range(20):
            w.update()
            time.sleep(0.05)
        assert getattr(w, '_last_viewer_page', 0) == 4, \
            'geri-yükleme atlamayı eziyor (aday-72 yarışı geri döndü)'
        assert float(getattr(w, '_aday72_atlama_son', 0.0)) == 0.0, \
            'son-tarih başarıdan sonra kapanmalı'
        kayit = omod.konum_oku(tmp_path / 'user', 'yarıs.pdf')
        assert kayit and kayit['sayfa'] == 4  # konum hedefe yazıldı
    finally:
        w.destroy()


@GUI
def test_isaret_varken_geri_yukleme_vazgecer(monkeypatch, tmp_path):
    """İşaret set iken _open_html_viewer restore yapmaz (kalıcı vazgeçiş)."""
    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'isaret.pdf'
        _kucuk_pdf(pdf)
        import pdfchat_okuma as omod
        omod.konum_yaz(tmp_path / 'user', 'isaret.pdf', 3)
        import time as _t
        w._aday72_atlama_son = _t.monotonic() + 15.0  # bekleyen S.N atlaması
        w._open_html_viewer(str(pdf))
        time.sleep(2.5)  # restore penceresi (ilk deneme 600 ms)
        for _ in range(30):
            w.update()
            time.sleep(0.05)
        assert getattr(w, '_last_viewer_page', 0) != 3, \
            'son-tarih penceresinde geri-yükleme çalıştı (aday-72 bozuldu)'
    finally:
        w.destroy()
