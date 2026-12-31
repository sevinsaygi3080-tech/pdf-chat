"""Yedekleme / geri yükleme (2026-11-09, onaylı aday 5).

data/user tek ZIP'e alınır ('user/' öneki + manifest) ve manifestsiz/geçersiz
arşiv reddedilerek, yol kaçışları atlanarak geri yüklenir. Sohbet komutu
('yedek oluştur' / 'geri yükle') ve kenar çubuğu '☁ Yedek' düğmesi paneli
açar; panel dosya seçim diyaloglarıyla çalışır (testlerde monkeypatch).
"""
import json
import time
import zipfile
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app
import pdfchat_yedek as ymod

GUI = pytest.mark.skipif(not __import__('os').environ.get('DISPLAY'),
                         reason='X11 gerekli')


# ── Modül ───────────────────────────────────────────────────────────────

def test_yedek_olustur_bilgi_geri_yukle_ve_uzerine_yazma(tmp_path):
    data = tmp_path / 'data'
    (data / 'notlar').mkdir(parents=True)
    (data / 'sessions').mkdir()
    (data / 'pdf').mkdir()
    (data / 'notlar' / 'a.pdf.json').write_text('[]', encoding='utf-8')
    (data / 'sessions' / 's1.json').write_text('{"x":1}', encoding='utf-8')
    (data / 'pdf' / 'b.pdf').write_bytes(b'%PDF')
    (data / '.son-yedek.json').write_text('{}', encoding='utf-8')
    hedef = tmp_path / 'yedek.zip'
    ok, yol, sayi = ymod.yedek_olustur(data, hedef)
    assert ok and hedef.exists() and sayi == 3  # işaret dosyası hariç
    bilgi = ymod.yedek_bilgi(hedef)
    assert bilgi['dosya'] == 3 and bilgi['manifest']['surum'] == 1
    assert bilgi['manifest']['dosya_sayisi'] == 3
    d2 = tmp_path / 'data2'
    d2.mkdir()
    ok2, _m, s2 = ymod.yedekten_geri_yukle(hedef, d2)
    assert ok2 and s2 == 3
    assert (d2 / 'notlar' / 'a.pdf.json').read_text(encoding='utf-8') == '[]'
    assert (d2 / 'pdf' / 'b.pdf').read_bytes() == b'%PDF'
    # üzerine yazma: bozulan dosya restore ile geri gelir
    (data / 'notlar' / 'a.pdf.json').write_text('[9]', encoding='utf-8')
    (data / 'yeni.txt').write_text('fazlalık', encoding='utf-8')
    ok3, _m3, s3 = ymod.yedekten_geri_yukle(hedef, data)
    assert ok3 and s3 == 3
    assert (data / 'notlar' / 'a.pdf.json').read_text(encoding='utf-8') == '[]'
    assert (data / 'yeni.txt').exists()  # fazlalıklar DOKUNULMAZ
    # işaret dosyası
    ymod.son_yedek_yaz(data, yol, '2026-11-09 19:40:00', 3)
    isaret = ymod.son_yedek_oku(data)
    assert isaret['dosya'] == 3 and isaret['yol'] == str(hedef)
    assert ymod.son_yedek_oku(tmp_path / 'yok') is None


def test_yedek_guvence_manifestsiz_ve_yol_kacisi(tmp_path):
    kotu = tmp_path / 'kotu.zip'
    with zipfile.ZipFile(kotu, 'w') as z:
        z.writestr('user/x.txt', 'a')
    ok, ileti, _s = ymod.yedekten_geri_yukle(kotu, tmp_path / 'd1')
    assert not ok and 'manifest' in ileti
    ok_b = ymod.yedek_bilgi(tmp_path / 'hic-yok.zip')
    # aday-66: eksik/bozuk arşiv 'hata' alanıyla teşhir edilir
    assert ok_b['manifest'] is None and ok_b['dosya'] == 0
    assert 'okunamadı' in ok_b.get('hata', '')
    # yol kaçışı atlanır, öneksiz girdi atlanır, meşru dosya alınır
    kotu2 = tmp_path / 'kotu2.zip'
    with zipfile.ZipFile(kotu2, 'w') as z:
        z.writestr('user/alt/ok.txt', 'x')
        z.writestr('../kacti.txt', 'kötü')
        z.writestr('d user/dis.txt', 'kö')
        # aday-53 (G9): manifest İÇERİĞİ doğrulanır → geçerli manifest şart
        z.writestr(ymod._MANIFEST, json.dumps({
            "uygulama": "pdf-chat", "surum": ymod._YEDEK_SURUMU,
            "dosya_sayisi": 1}))
    d4 = tmp_path / 'd4'
    d4.mkdir()
    ok2, _m2, s2 = ymod.yedekten_geri_yukle(kotu2, d4)
    assert ok2 and s2 == 1
    assert (d4 / 'alt' / 'ok.txt').read_text() == 'x'
    assert not (tmp_path / 'kacti.txt').exists()
    assert not (d4 / 'd user').exists()
    # veri klasörü yoksa yedekleme açıkça başarısız
    ok3, _m3, s3 = ymod.yedek_olustur(tmp_path / 'yok', tmp_path / 'z.zip')
    assert not ok3 and s3 == 0


# ── Çözümleyici ─────────────────────────────────────────────────────────

def test_yedek_cozumleyici():
    P = app._parse_yedek_istegi
    poz = ['yedek oluştur', 'yedekle', 'yedek al', 'yedekleme yap',
           'geri yükle', 'yedeğimi geri yükle', 'yedek paneli',
           'Yedek Oluştur', 'verilerimi geri yükle']
    neg = ['yedeği sil', 'yedekleri temizle', 'belgeyi geri yükle sil',
           'yedeği kaldır', 'yedek çevir', 'not ekle: yedek', 'quiz oluştur',
           'yedeği karşılaştır', '', 'yedeği özetle', 'yedekleri çıkar']
    for sorgu in poz:
        assert P(sorgu) is True, sorgu
    for sorgu in neg:
        assert P(sorgu) is False, sorgu


# ── GUI: panel, oluştur, geri yükle ─────────────────────────────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user' / 'notlar').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'user' / 'sessions').mkdir(parents=True, exist_ok=True)
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    return w


def _bekle_panel(w, kosul, zaman_asimi=10):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.03)
    return bool(kosul())


@GUI
def test_yedek_paneli_olustur_ve_geri_yukle(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        # gerçek diyaloğun xvfb altında bloklamasını önle
        bildiriler_olu, hatalar = [], []
        monkeypatch.setattr(app.messagebox, 'showinfo',
                            lambda *a, **k: bildiriler_olu.append(a))
        monkeypatch.setattr(app.messagebox, 'showerror',
                            lambda *a, **k: hatalar.append(a))
        # 1) veri: bir not + bir oturum dosyası
        (tmp_path / 'user' / 'notlar' / 'kitap.pdf.json').write_text(
            json.dumps([{'sayfa': 1, 'metin': 'not-a'}]), encoding='utf-8')
        (tmp_path / 'user' / 'sessions' / 'oturum.json').write_text(
            '{"h":1}', encoding='utf-8')
        win = w._yedekleme_paneli()
        win.update()
        assert 'henüz yedek alınmamış' in str(win._yedek_bilgi.cget('text'))
        # 2) yedek oluştur (dosya diyaloğu monkeypatch)
        hedef = tmp_path / 'secilen-yedek.zip'
        monkeypatch.setattr(app.filedialog, 'asksaveasfilename',
                            lambda **k: str(hedef))
        win._yedek_olustur_btn.invoke()
        win.update()
        assert hedef.exists()
        assert ymod.yedek_bilgi(hedef)['dosya'] == 2
        isaret = ymod.son_yedek_oku(tmp_path / 'user')
        assert isaret and isaret['dosya'] == 2
        assert any('Yedek oluşturuldu' in m.get('content', '')
                   for m in w.history if m.get('role') == 'assistant')
        # 3) veriyi boz: notu sil + fazlalık ekle
        (tmp_path / 'user' / 'notlar' / 'kitap.pdf.json').unlink()
        (tmp_path / 'user' / 'fazlalik.txt').write_text('x', encoding='utf-8')
        # 4) geri yükle (onay EVET)
        monkeypatch.setattr(app.filedialog, 'askopenfilename',
                            lambda **k: str(hedef))
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: True)
        win._geri_yukle_btn.invoke()
        win.update()
        assert (tmp_path / 'user' / 'notlar' / 'kitap.pdf.json').exists()
        assert (tmp_path / 'user' / 'fazlalik.txt').exists()  # fazlalık durur
        assert any('Geri yükleme tamamlandı' in m.get('content', '')
                   for m in w.history if m.get('role') == 'assistant')
        # 5) onay HAYIR → veri değişmez
        (tmp_path / 'user' / 'notlar' / 'kitap.pdf.json').unlink()
        monkeypatch.setattr(app.messagebox, 'askyesno',
                            lambda *a, **k: False)
        win._geri_yukle_btn.invoke()
        win.update()
        assert not (tmp_path / 'user' / 'notlar' / 'kitap.pdf.json').exists()
        assert any('onaylanmadı' in m.get('content', '')
                   for m in w.history if m.get('role') == 'assistant')
        # 6) ikinci çağrı yeni pencere açmaz
        assert w._yedekleme_paneli() is win
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_yedek_sohbet_komutu_dugme_gecersiz_dosya(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.chat_box.insert('1.0', 'yedek oluştur')
        w._send()
        assert _bekle_panel(w, lambda: getattr(w, '_yedek_pencere', None)
                           is not None and w._yedek_pencere.winfo_exists())
        assert w.history[-1]['content'] == 'yedek oluştur'
        win = w._yedek_pencere
        # PDF yokken de çalıştı (kenar çubuğu düğmesi de aynı yolu kullanır)
        # geçersiz dosya seçilirse hata diyalogu + veri dokunulmaz
        kotu = tmp_path / 'kotu.zip'
        with zipfile.ZipFile(kotu, 'w') as z:
            z.writestr('rastgele.txt', 'x')
        monkeypatch.setattr(app.filedialog, 'askopenfilename',
                            lambda **k: str(kotu))
        hatalar = []
        monkeypatch.setattr(app.messagebox, 'showerror',
                            lambda *a, **k: hatalar.append(a))
        monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: False)
        win._geri_yukle_btn.invoke()
        win.update()
        assert hatalar and 'okunamadı' in hatalar[0][1]
        # kenar çubuğu düğmesi paneli odaklar (yeni pencere yok)
        eski = w._yedek_pencere
        w._yedekleme_paneli()
        assert w._yedek_pencere is eski
        win.destroy()
    finally:
        w.destroy()


def test_oturum_geri_yukleme_kimlik_ve_mezar_tasiyla_birlesir(tmp_path):
    kaynak = tmp_path / 'kaynak'
    hedef = tmp_path / 'hedef'
    oturum_yolu = Path('pdf_sessions') / 'doc.toml'
    app._pdf_oturum_dosyasini_yaz(str(kaynak / oturum_yolu), {
        '_meta': {
            'pdf_path': '/kaynak/kitap.pdf',
            'doc_id': 'pdf-abc',
            'schema_version': 2,
            'session_revisions': {'session_s1': 2},
        },
        'session_s1': [
            {'id': 'msg-ortak', 'rev': 2, 'role': 'user',
             'content': 'kaynak güncel'},
            {'id': 'msg-yeni', 'rev': 1, 'role': 'assistant',
             'content': 'kaynak yeni'},
            {'id': 'msg-silinen', 'rev': 1, 'role': 'user',
             'content': 'kaynakta silindi'},
            {'id': 'msg-yerel-silinen', 'rev': 1, 'role': 'user',
             'content': 'yerelde silinmiş eski kayıt'},
        ],
        '_tombstones': {'session_s1': {'msg-silinen': 2}},
    })
    app._pdf_oturum_dosyasini_yaz(str(hedef / oturum_yolu), {
        '_meta': {
            'pdf_path': '/hedef/kitap.pdf',
            'doc_id': 'pdf-abc',
            'schema_version': 2,
            'session_revisions': {'session_s1': 1},
        },
        'session_s1': [
            {'id': 'msg-ortak', 'rev': 1, 'role': 'user',
             'content': 'hedef eski'},
            {'id': 'msg-yerel', 'rev': 1, 'role': 'assistant',
             'content': 'hedefte kalan'},
        ],
        '_tombstones': {'session_s1': {'msg-yerel-silinen': 3}},
    })
    arsiv = tmp_path / 'oturum-yedek.zip'
    ok, _yol, _sayi = ymod.yedek_olustur(kaynak, arsiv)
    assert ok

    ok2, ileti, sayi = ymod.yedekten_geri_yukle(arsiv, hedef)
    assert ok2, ileti
    assert sayi == 1

    veri = app._pdf_oturum_verisini_oku(str(hedef / oturum_yolu))
    mesajlar = veri['session_s1']
    kimlikler = {m['id'] for m in mesajlar}
    assert kimlikler == {'msg-ortak', 'msg-yeni', 'msg-yerel'}
    ortak = next(m for m in mesajlar if m['id'] == 'msg-ortak')
    assert ortak['content'] == 'kaynak güncel' and ortak['rev'] == 2
    oluler = veri['_tombstones']['session_s1']
    assert oluler['msg-silinen'] >= 2 and oluler['msg-yerel-silinen'] >= 3
    assert veri['_meta']['pdf_path'] == '/hedef/kitap.pdf'
    assert veri['_meta']['schema_version'] == 2
    assert veri['_meta']['session_revisions']['session_s1'] >= 2


def test_oturum_geri_yukleme_esit_revizyonu_yerelde_tutar(tmp_path):
    kaynak = tmp_path / 'kaynak'
    hedef = tmp_path / 'hedef'
    oturum_yolu = Path('pdf_sessions') / 'doc.toml'
    ortak_meta = {'pdf_path': '/ortak/kitap.pdf', 'doc_id': 'pdf-abc',
                  'schema_version': 2}
    app._pdf_oturum_dosyasini_yaz(str(kaynak / oturum_yolu), {
        '_meta': ortak_meta,
        'session_s1': [
            {'id': 'msg-esit', 'rev': 1, 'role': 'user',
             'content': 'yedekteki düzenleme'},
        ],
    })
    app._pdf_oturum_dosyasini_yaz(str(hedef / oturum_yolu), {
        '_meta': ortak_meta,
        'session_s1': [
            {'id': 'msg-esit', 'rev': 1, 'role': 'user',
             'content': 'yereldeki düzenleme'},
        ],
    })
    arsiv = tmp_path / 'esit-rev.zip'
    ok, _yol, _sayi = ymod.yedek_olustur(kaynak, arsiv)
    assert ok
    ok2, ileti, _sayi = ymod.yedekten_geri_yukle(arsiv, hedef)
    assert ok2, ileti
    veri = app._pdf_oturum_verisini_oku(str(hedef / oturum_yolu))
    mesaj = veri['session_s1'][0]
    assert mesaj['content'] == 'yereldeki düzenleme'
    assert mesaj['rev'] == 2


def test_oturum_geri_yukleme_farkli_dokumani_birlestirmez(tmp_path):
    kaynak = tmp_path / 'kaynak'
    hedef = tmp_path / 'hedef'
    oturum_yolu = Path('pdf_sessions') / 'ayni-ad.pdf.toml'
    app._pdf_oturum_dosyasini_yaz(str(kaynak / oturum_yolu), {
        '_meta': {'pdf_path': '/kaynak/ayni-ad.pdf', 'doc_id': 'pdf-backup'},
        'session_s1': [
            {'id': 'msg-1', 'rev': 1, 'role': 'user', 'content': 'başka belge'},
        ],
    })
    app._pdf_oturum_dosyasini_yaz(str(hedef / oturum_yolu), {
        '_meta': {'pdf_path': '/hedef/ayni-ad.pdf', 'doc_id': 'pdf-local'},
        'session_s1': [
            {'id': 'msg-1', 'rev': 1, 'role': 'user', 'content': 'yerel belge'},
        ],
    })
    arsiv = tmp_path / 'doc-uyusmaz.zip'
    ok, _yol, _sayi = ymod.yedek_olustur(kaynak, arsiv)
    assert ok
    ok2, ileti, _sayi = ymod.yedekten_geri_yukle(arsiv, hedef)
    assert ok2, ileti
    veri = app._pdf_oturum_verisini_oku(str(hedef / oturum_yolu))
    assert veri['_meta']['doc_id'] == 'pdf-local'
    assert veri['session_s1'][0]['content'] == 'yerel belge'


def test_oturum_geri_yukleme_mezar_tasi_oturumunu_tasir(tmp_path):
    kaynak = tmp_path / 'kaynak'
    hedef = tmp_path / 'hedef'
    oturum_yolu = Path('pdf_sessions') / 'doc.toml'
    meta = {'pdf_path': '/ortak/kitap.pdf', 'doc_id': 'pdf-abc'}
    app._pdf_oturum_dosyasini_yaz(str(kaynak / oturum_yolu), {
        '_meta': meta,
        '_tombstones': {'session_s1': {'msg-old': 4}},
    })
    app._pdf_oturum_dosyasini_yaz(str(hedef / oturum_yolu), {
        '_meta': meta,
        'session_s1': [
            {'id': 'msg-old', 'rev': 1, 'role': 'user', 'content': 'eski'},
            {'id': 'msg-yeni', 'rev': 1, 'role': 'user', 'content': 'yeni'},
        ],
    })
    arsiv = tmp_path / 'mezar-only.zip'
    ok, _yol, _sayi = ymod.yedek_olustur(kaynak, arsiv)
    assert ok
    ok2, ileti, _sayi = ymod.yedekten_geri_yukle(arsiv, hedef)
    assert ok2, ileti
    veri = app._pdf_oturum_verisini_oku(str(hedef / oturum_yolu))
    kimlikler = {m['id'] for m in veri['session_s1']}
    assert kimlikler == {'msg-yeni'}
    assert veri['_tombstones']['session_s1']['msg-old'] >= 4


def test_oturum_geri_yukleme_cakisma_kayitlarini_korur(tmp_path):
    kaynak = tmp_path / 'kaynak'
    hedef = tmp_path / 'hedef'
    oturum_yolu = Path('pdf_sessions') / 'doc.toml'
    meta = {'pdf_path': '/ortak/kitap.pdf', 'doc_id': 'pdf-abc'}
    app._pdf_oturum_dosyasini_yaz(str(kaynak / oturum_yolu), {
        '_meta': meta,
        'session_s1': [
            {'id': 'msg-1', 'rev': 1, 'role': 'user', 'content': 'kaynak'},
        ],
        '_conflicts': {'session_s1': [
            {'id': 'msg-1', 'winner': 'gelen', 'local': {'content': 'eski'},
             'incoming': {'content': 'kaynak'}},
        ]},
    })
    app._pdf_oturum_dosyasini_yaz(str(hedef / oturum_yolu), {
        '_meta': meta,
        'session_s1': [
            {'id': 'msg-1', 'rev': 1, 'role': 'user', 'content': 'yerel'},
        ],
        '_conflicts': {'session_s1': [
            {'id': 'msg-2', 'winner': 'yerel', 'local': {'content': 'yerel'},
             'incoming': {'content': 'başka'}},
        ]},
    })
    arsiv = tmp_path / 'cakisma-kayit.zip'
    ok, _yol, _sayi = ymod.yedek_olustur(kaynak, arsiv)
    assert ok
    ok2, ileti, _sayi = ymod.yedekten_geri_yukle(arsiv, hedef)
    assert ok2, ileti
    veri = app._pdf_oturum_verisini_oku(str(hedef / oturum_yolu))
    kayitlar = veri['_conflicts']['session_s1']
    assert {k['id'] for k in kayitlar} == {'msg-1', 'msg-2'}
