"""Okuma konumu + yer imleri (2026-11-09, onaylı aday 6).

Görüntüleyici sayfa değişiminde son konum data/user/okuma altına yazılır;
'❖ Yer İmi' düğmesi (etiket diyaloglu) ve 'yer imi ekle: X' sohbet komutu
im koyar; '❖ Yer İmleri' listesi Git/Kaldır satırları sunar; belge aktifleş-
tiğinde konum hatırlatması sohbete düşer (status ezilmez).
"""
import json
import os
import time

import pytest

import pdf_chat_app_v44 as app
import pdfchat_okuma as omod
import pdfchat_quiz  # noqa: F401  (import zinciri smoke)

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ── Modül ───────────────────────────────────────────────────────────────

def test_okuma_modulu_konum_ve_yer_imleri(tmp_path):
    k = omod.konum_yaz(tmp_path, 'Rapor 2026.pdf', 14)
    assert k['sayfa'] == 14
    assert omod.konum_oku(tmp_path, 'Rapor 2026.pdf')['sayfa'] == 14
    omod.konum_yaz(tmp_path, 'Rapor 2026.pdf', 0)          # ≥1 sabitlenir
    assert omod.konum_oku(tmp_path, 'Rapor 2026.pdf')['sayfa'] == 1
    assert omod.konum_oku(tmp_path, 'yok.pdf') is None
    im1 = omod.yer_imi_ekle(tmp_path, 'Rapor 2026.pdf', 3, 'kritik tablo')
    im2 = omod.yer_imi_ekle(tmp_path, 'Rapor 2026.pdf', 12)
    imler = omod.yer_imleri_oku(tmp_path, 'Rapor 2026.pdf')
    assert len(imler) == 2 and im2['etiket'] == 's.12'
    assert im1['etiket'] == 'kritik tablo'
    assert omod.yer_imi_sil(tmp_path, 'Rapor 2026.pdf', 'yok') is False
    assert omod.yer_imi_sil(tmp_path, 'Rapor 2026.pdf', im1['id']) is True
    assert omod.yer_imleri_temizle(tmp_path, 'Rapor 2026.pdf') == 1
    assert omod.yer_imleri_oku(tmp_path, 'Rapor 2026.pdf') == []
    # bozuk JSON patlamaz
    kl = omod._klasor(tmp_path)
    (kl / 'imler-bozuk.pdf.json').write_text('{bozuk', encoding='utf-8')
    (kl / 'konum-bozuk.pdf.json').write_text('[1', encoding='utf-8')
    assert omod.yer_imleri_oku(tmp_path, 'bozuk.pdf') == []
    assert omod.konum_oku(tmp_path, 'bozuk.pdf') is None
    liste = omod.im_listesi_metni('x.pdf', [
        {'sayfa': 2, 'etiket': 'a'}, {'sayfa': 5, 'etiket': ''}])
    assert liste.count('•') == 2 and 's.2 — a' in liste
    assert omod.tum_konumlar(tmp_path)  # bozuk hariç kayıtlar duruyor


# ── Çözümleyiciler ──────────────────────────────────────────────────────

def test_im_cozumleyiciler():
    E, G, S = app._parse_im_ekle, app._parse_im_goster, app._parse_im_sil
    poz_e = [('yer imi ekle: kritik tablo', 'kritik tablo'),
             ('yer imi: önemli', 'önemli'), ('im ekle: deneme', 'deneme'),
             ('yer imi ekle', ''), ('yer imi ekleyin: sonuçlar', 'sonuçlar'),
             ('yer imi ekle: temizle', 'temizle')]
    poz_g = ['yer imlerim', 'imlerim', 'yer imimi göster', 'yer imimi',
             'yer imlerimi göster', 'imlerimi göster']
    poz_s = ['yer imlerimi sil', 'yer imlerini temizle',
             'yer imlerinin tümünü sil', 'imlerimi sil', 'yer imlerini sil']
    neg_e = ['yer imlerim', 'yer imlerini sil', 'not: önemli',
             'not ekle: yer imi', 'yedeği çevir', '', 'yer imini özetle',
             'quiz oluştur', 'yer imleri', 'yer imlerini temizle']
    neg_g = ['yer imi ekle: x', 'yer imlerimi sil', 'yedeği özetle', '',
             'yer imi çevir', 'not ekle: yer imlerim', 'yer imi ekle',
             'not: yer imleri',
             # kişisiz biçimler: PDF'in gömülü yer imleri disk aracına ait
             'yer imlerini listele', 'yer imlerini göster', 'yer imleri',
             'belge yer imlerini listele', 'pdf yer imleri']
    neg_s = ['yer imleri', 'yer imi ekle: x', 'yedeği sil', '',
             'imleri çıkar', 'yer imi ekle: temizle', 'yer imi: sonuç',
             'imlerim', 'yer imi ekle', 'yer imlerini listele',
             'belge yer imlerini göster']
    for sorgu, bek in poz_e:
        assert E(sorgu) == bek, f'E {sorgu!r} → {E(sorgu)!r}'
    for sorgu in poz_g:
        assert G(sorgu) is True, f'G {sorgu!r}'
    for sorgu in poz_s:
        assert S(sorgu) is True, f'S {sorgu!r}'
    for sorgu in neg_e:
        assert E(sorgu) is None, f'E NEG {sorgu!r} → {E(sorgu)!r}'
    for sorgu in neg_g:
        assert G(sorgu) is False, f'G NEG {sorgu!r}'
    for sorgu in neg_s:
        assert S(sorgu) is False, f'S NEG {sorgu!r}'


# ── GUI: görüntüleyici konumu + im diyalogu + liste ─────────────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user').mkdir(parents=True, exist_ok=True)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    return w


def _kucuk_pdf(yol, n=3):
    import fitz
    d = fitz.open()
    for i in range(n):
        sayfa = d.new_page()
        for j in range(12):
            sayfa.insert_text((72, 72 + j * 16),
                              f"Sayfa {i + 1} / {n} satir {j} dolgu metni "
                              "belgeyi zenginlestirir ayrica.")
    d.save(str(yol))
    d.close()


@GUI
def test_okuma_konumu_kaydi_ve_son_dugmesi(monkeypatch, tmp_path):
    import tkinterweb
    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'okuma-deneme.pdf'
        _kucuk_pdf(pdf)
        w._open_html_viewer(str(pdf))
        win = [c for c in w.winfo_children() if hasattr(c, '_not_vurgula')][0]
        win.update()
        # sayfa 2'ye git → konum kaydı yazılmalı
        win._sayfaya_git(2)
        win.update()
        assert w._last_viewer_page == 2
        kayit = omod.konum_oku(tmp_path / 'user', 'okuma-deneme.pdf')
        assert kayit and kayit['sayfa'] == 2
        win.destroy()
        w.update()
        # kapanışta entry'deki sayfa (2) tekrar yazılır
        kayit = omod.konum_oku(tmp_path / 'user', 'okuma-deneme.pdf')
        assert kayit['sayfa'] == 2
        # yeni görüntüleyicide ⌂ Son düğmesi görünür ve çalışır
        w._open_html_viewer(str(pdf))
        win2 = [c for c in w.winfo_children() if hasattr(c, '_not_vurgula')][-1]
        win2.update()
        dugmeler = []

        def _topla(wdg):
            for c in wdg.winfo_children():
                try:
                    if str(c.cget('text')).startswith('⌂ Son'):
                        dugmeler.append(c)
                except Exception:
                    pass
                _topla(c)

        _topla(win2)
        assert dugmeler, '⌂ Son düğmesi yok'
        assert str(dugmeler[0].cget('text')) == '⌂ Son okunan: s.2'  # aday-70
        win2.destroy()
        w.update()
    finally:
        w.destroy()


@GUI
def test_im_diyalogu_json_yazar_ve_liste_calişir(monkeypatch, tmp_path):
    import tkinterweb
    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'im-deneme.pdf'
        _kucuk_pdf(pdf)
        w._open_html_viewer(str(pdf))
        win = [c for c in w.winfo_children() if hasattr(c, '_not_vurgula')][0]
        win.update()
        win._im_diyalogu()
        diyaloglar = [c for c in win.winfo_children()
                      if hasattr(c, '_im_kaydet_btn')]
        assert diyaloglar, 'yer imi diyaloğu açılmadı'
        dlg = diyaloglar[0]
        dlg._im_etiket_e.insert('0', 'kritik bölüm')
        dlg._im_kaydet_btn.invoke()
        win.update()
        imler = omod.yer_imleri_oku(tmp_path / 'user', 'im-deneme.pdf')
        assert len(imler) == 1 and imler[0]['etiket'] == 'kritik bölüm'
        # listeyi aç: satır Git/Kaldır çapaları
        lwin = win._imler_penceresi()
        lwin.update()
        assert list(lwin._im_satirlar.keys()) == [imler[0]['id']]
        omod.yer_imi_ekle(tmp_path / 'user', 'im-deneme.pdf', 2, 'ikinci')
        lwin._imler_yenile()
        lwin.update()
        assert len(lwin._im_satirlar) == 2
        imler = omod.yer_imleri_oku(tmp_path / 'user', 'im-deneme.pdf')  # tazele
        assert len(imler) == 2
        # Kaldır (ilk im silinir, 'ikinci' kalır)
        lwin._im_satirlar[imler[0]['id']]['kaldir'].invoke()
        lwin.update()
        kalan = omod.yer_imleri_oku(tmp_path / 'user', 'im-deneme.pdf')
        assert len(kalan) == 1 and kalan[0]['etiket'] == 'ikinci'
        lwin.destroy()
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_im_sohbet_komutlari(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        pdf = tmp_path / 'sohbet-im.pdf'
        _kucuk_pdf(pdf)
        w._open_html_viewer(str(pdf))
        win = [c for c in w.winfo_children() if hasattr(c, '_not_vurgula')][0]
        win.update()
        win._sayfaya_git(3)
        w.update()
        # aktif yapılmadı — sohbet imi için aktif PDF gerekir
        w.pdfs[str(pdf)] = {'text': '--- Sayfa 1 ---\n' + ('kelime ' * 80),
                            'name': 'sohbet-im.pdf', 'pages': 3,
                            'words': 90, 'chars': 500}
        w.pdf_histories[str(pdf)] = []
        w.active_pdf_path = str(pdf)
        w.history = []
        w._enable_input()
        w.chat_box.delete('1.0', 'end')
        w._ph_active = False
        w.chat_box.insert('1.0', 'yer imi ekle: önemli formül')
        w._send()
        w.update()
        assert '✓ Yer imi eklendi (s.3): önemli formül' in w.history[-1]['content']
        imler = omod.yer_imleri_oku(tmp_path / 'user', 'sohbet-im.pdf')
        assert len(imler) == 1 and imler[0]['sayfa'] == 3
        # listeleme
        w.chat_box.insert('1.0', 'yer imlerim')
        w._send()
        w.update()
        assert '❖ sohbet-im.pdf — 1 yer imi:' in w.history[-1]['content']
        assert 's.3 — önemli formül' in w.history[-1]['content']
        # temizleme onay HAYIR → kalır
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: False)
        w.chat_box.insert('1.0', 'yer imlerimi sil')
        w._send()
        w.update()
        assert 'onaylanmadı' in w.history[-1]['content']
        assert len(omod.yer_imleri_oku(tmp_path / 'user', 'sohbet-im.pdf')) == 1
        # onay EVET → temizlenir
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: True)
        w.chat_box.insert('1.0', 'yer imlerimi sil')
        w._send()
        w.update()
        assert '1 yer imi silindi' in w.history[-1]['content']
        assert omod.yer_imleri_oku(tmp_path / 'user', 'sohbet-im.pdf') == []
        win.destroy()
        w.update()
    finally:
        w.destroy()


@GUI
def test_aktif_degisimde_konum_hatirlatmasi(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        omod.konum_yaz(tmp_path / 'user', 'hatirla.pdf', 7)
        for ad in ('hatirla.pdf', 'sifir.pdf'):
            w.pdfs[f'/kitap/{ad}'] = {'text': '--- Sayfa 1 ---\n' + ('kelime ' * 80),
                                      'name': ad, 'pages': 1, 'words': 90,
                                      'chars': 500}
            w.pdf_histories[f'/kitap/{ad}'] = []
        w._set_active_pdf('/kitap/hatirla.pdf')
        w.update()
        assert w.active_pdf_path == '/kitap/hatirla.pdf'
        bildiri = [m['content'] for m in w.history
                   if m.get('role') == 'assistant' and 'son okuma konumu' in m.get('content', '')]
        assert bildiri and 's.7' in bildiri[-1]
        # kayıt yoksa bildiri YOK — her PDF'in kendi history'si var
        w._set_active_pdf('/kitap/sifir.pdf')
        w.update()
        hatirla_hist = w.pdf_histories.get('/kitap/hatirla.pdf') or []
        bildiri_h = [m for m in hatirla_hist
                     if m.get('role') == 'assistant' and 'son okuma konumu' in m.get('content', '')]
        assert len(bildiri_h) == 1
        sifir_b = [m for m in w.history
                   if m.get('role') == 'assistant' and 'son okuma konumu' in m.get('content', '')]
        assert len(sifir_b) == 0
    finally:
        w.destroy()
