"""aday-70: anlık sayfa izleme + açılış geri yükleme + im sayfa düzeltme.

Kullanıcı bildirimi (2026-11-13): (1) yer imi listede yanlış sayfayı
gösteriyordu — _last_viewer_page yalnız atlamalarda set edildiğinden
kaydırma sırasında bayat kalıyordu; (2) "⌂ Son" butonu anlık konum sanılıyordu
(halbuki geçen oturumun kısayoluydu). Bu dosya hem kaynak pinlerini hem
okuma-modülü davranışını ve (Xvfb'de) gerçek açılış geri yüklemesini test eder.
"""
import os
import time
from pathlib import Path

import pytest

import pdfchat_okuma as omod

ROOT = Path(__file__).resolve().parent.parent

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def test_yer_imi_duzenle_sayfa_duzeltir_etiket_korur(tmp_path):
    ad = 'duzenle-deneme.pdf'
    im = omod.yer_imi_ekle(tmp_path, ad, 23, 'yanlış sayfa')
    duzeltildi = omod.yer_imi_duzenle(tmp_path, ad, im['id'], 5)
    assert duzeltildi and duzeltildi['sayfa'] == 5
    imler = omod.yer_imleri_oku(tmp_path, ad)
    assert len(imler) == 1 and imler[0]['sayfa'] == 5
    assert imler[0]['etiket'] == 'yanlış sayfa'  # etiket/ts/id korunur
    # olmayan id dokunmaz, kaydı döndürmez
    assert omod.yer_imi_duzenle(tmp_path, ad, 'imYOK', 9) is None
    assert omod.yer_imleri_oku(tmp_path, ad)[0]['sayfa'] == 5
    # sayfa < 1 clamp'lenir
    omod.yer_imi_duzenle(tmp_path, ad, im['id'], 0)
    assert omod.yer_imleri_oku(tmp_path, ad)[0]['sayfa'] == 1


def test_aday70_v44_pinleri():
    src = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    # (a) açılış geri yükleme: başlık-find ile, yeniden-denenmeli (600 ms)
    assert 'def _acilista_geri_yukle' in src
    assert 'win.after(600, _acilista_geri_yukle)' in src
    assert 'win.after(900, lambda: _acilista_geri_yukle(kalan - 1))' in src
    # (b) 500 ms sayfa izleyici + odak koruması + hassas pin
    assert 'def _sayfa_izleyici' in src
    assert 'win.after(500, _sayfa_izleyici)' in src
    assert 'if _page_odak["icinde"]:' in src
    assert '_aday70_sayfa_pin' in src
    assert 'page_entry.insert(0, str(_tahmin))' in src
    # atlamalar kesin sayfayı yazar (izleyici tahmini ezmesin)
    assert src.count('self._aday70_sayfa_pin = {') == 3
    # (c) im listesinde düzenlenebilir sayfa (Git kaydedip gider)
    assert 'def _im_git' in src
    assert '_yer_imi_duzenle(DATA_DIR, Path(pdf_path).name, im_id, n)' in src
    # (d) kapanışta kutu boşsa izlenen sayfaya düşer
    assert 'str(int(getattr(self, "_last_viewer_page", 0) or 0))' in src
    # (e) buton metni kısayol olduğunu söylüyor (sözlükten)
    from pdfchat_ui_text import metin
    assert metin("tr", "tb_son_okunan").startswith("⌂ Son okunan: s.")
    assert '_ui_metin(_ui_dili(), "tb_son_okunan")' in src


def test_aday70_okuma_modulu_duzenle_var():
    src = (ROOT / 'src' / 'pdfchat_okuma.py').read_text(encoding='utf-8')
    assert 'def yer_imi_duzenle' in src


def _kucuk_pdf(yol, n=3):
    import fitz

    d = fitz.open()
    for i in range(n):
        sayfa = d.new_page()
        for j in range(6):
            sayfa.insert_text((72, 72 + j * 16),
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


def _bekle(w, kosul, zaman_asimi=12):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


@GUI
def test_acilista_son_okunan_sayfaya_geri_yukleme(monkeypatch, tmp_path):
    """Konum kaydı >1 ise görüntüleyici HTML yüklenince o sayfaya atlar."""
    import tkinterweb  # noqa: F401 — Xvfb ortam kontrolü

    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'geri-yukle.pdf'
        _kucuk_pdf(pdf)
        omod.konum_yaz(tmp_path / 'user', 'geri-yukle.pdf', 2)
        w._open_html_viewer(str(pdf))
        win = [c for c in w.winfo_children() if hasattr(c, '_not_vurgula')][-1]
        try:
            assert _bekle(w, lambda: getattr(w, '_last_viewer_page', 0) == 2), \
                'açılışta son okunan sayfaya geri yüklenmedi'
            assert w._last_viewer_page == 2
            # kapanışta konum korunsun (kutu izleyiciyle dolu)
            win.destroy()
            w.update()
            kayit = omod.konum_oku(tmp_path / 'user', 'geri-yukle.pdf')
            assert kayit and kayit['sayfa'] == 2
        finally:
            try:
                win.destroy()
            except Exception:
                pass
    finally:
        w.destroy()
