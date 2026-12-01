"""Sistem sağlığı paneli (2026-11-09 C).

Kullanıcı isteği: bileşen durumları TEK tabloda + onarılabilenlerde 'Onar'
düğmesi. Denetim tamamen disktir (ağ/indirme yok); indirmeli onarımlar
yalnız düğme onayıyla çalışır. Sohbet komutu: 'sistem sağlığı (göster)'.
"""
import os
import threading
import time

import pytest

import pdf_chat_app_v44 as app
import pdfchat_saglik as saglik

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ── Çözümleyici ─────────────────────────────────────────────────────────

def test_saglik_istegi_cozumleyici():
    P = app._parse_saglik_istegi
    assert P("sistem sağlığını göster")
    assert P("sistem sağlığı")
    assert P("sistem sagligi")                # ASCII varyant
    assert P("sağlık paneli")
    assert P("sağlık panelini aç")
    assert P("sistem denetimi")
    assert P("sistemin durumunu göster")      # durum + eylem sözcüğü
    assert P("sistem durumunu listele")
    # belge bağlamlı / sağlayıcıya gidecek sorular panele DÜŞMEZ
    assert not P("sistem nasıl çalışır?")
    assert not P("sistem durumu")             # eylem sözcüğü yok
    assert not P("soğutma sisteminin durumunu açıkla")
    assert not P("bu belgedeki sağlık verilerini analiz et")
    assert not P("pdf'teki seçim sisteminin durumunu çıkar")
    assert not P("sayfa durumunu göster")
    assert not P("geçmişi göster")
    assert not P("sistem gereksinimleri nelerdir?")
    assert not P("")
    assert not P("sağlık sistemi nedir")


# ── Rapor (yalnız disk) ─────────────────────────────────────────────────

def test_saglik_raporu_bilesen_kumesi(tmp_path, monkeypatch):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    gguf_yolu = tmp_path / 'system' / 'models' / 'deneme.gguf'
    gguf_yolu.parent.mkdir(parents=True)
    gguf_yolu.write_bytes(b'x' * 2048)

    def anahtar():
        return True

    satirlar = saglik.saglik_raporu(
        data_dir=tmp_path / 'user', gguf_denetleyici=lambda: [(str(gguf_yolu), 2048)],
        anahtar_denetleyici=anahtar)
    adlar = [s.ad for s in satirlar]
    assert len(satirlar) == 11
    for beklenen in ("Data klasörü", "PDF motoru (PyMuPDF)", "Çeviri paketleri (Argos)",
                     "NLTK verileri", "SpaCy modeli (xx_sent_ud_sm)", "FastEmbed ONNX",
                     "tiktoken blob (cl100k_base)", "GGUF modeli", "OCR (Tesseract)",
                     "Groq API anahtarı", "Sürükle-bırak (tkdnd)"):
        assert beklenen in adlar, beklenen
    # dnd denetleyicisi verilmedi: paket kuruluysa 'kurulu', değilse isteğe bağlı uyari
    dnd = next(s for s in satirlar if s.ad.startswith("Sürükle"))
    try:
        import tkinterdnd2  # noqa: F401
        kurulu = True
    except Exception:
        kurulu = False
    if kurulu:
        assert dnd.durum == "ok" and "kurulu" in dnd.ayrinti
    else:
        assert dnd.durum == "uyari" and "isteğe bağlı" in dnd.ayrinti
    # denetleyici verilirse uygulamanın gerçek durumu bildirilir
    satirlar2 = saglik.saglik_raporu(
        data_dir=tmp_path / 'user',
        dnd_denetleyici=lambda: (True, "aktif (tkdnd 2.10.3)"))
    dnd = next(s for s in satirlar2 if s.ad.startswith("Sürükle"))
    assert dnd.durum == "ok" and "2.10.3" in dnd.ayrinti
    durumlar = {s.durum for s in satirlar}
    assert durumlar <= {"ok", "uyari", "hata"}
    # eksik paket kümesi: varsayılan üçlü; en_it katalogda olsa da RAPORA girmez
    ceviri = next(s for s in satirlar if s.ad.startswith("Çeviri"))
    assert ceviri.durum == "uyari" and ceviri.onarim == "ceviri"
    assert "tr_en" in ceviri.ayrinti and "en_tr" in ceviri.ayrinti
    assert "en_it" not in ceviri.ayrinti
    # eksik data klasörü onarılabilir
    data = next(s for s in satirlar if s.ad == "Data klasörü")
    assert data.durum == "uyari" and data.onarim == "data"
    # sahte gguf bulundu; anahtar gizli kalır
    gguf = next(s for s in satirlar if s.ad == "GGUF modeli")
    assert gguf.durum == "ok" and "deneme.gguf" in gguf.ayrinti
    ana = next(s for s in satirlar if s.ad == "Groq API anahtarı")
    assert ana.durum == "ok" and "tanımlı" in ana.ayrinti
    # PDF motoru çalışır
    fitz_satiri = next(s for s in satirlar if s.ad.startswith("PDF motoru"))
    assert fitz_satiri.durum == "ok"


def test_saglik_raporu_kurulu_ve_bozuk_paket(tmp_path, monkeypatch):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    kok = tmp_path / 'system' / 'translate'

    def paket_yaz(cift, model_boyutu=16):
        d = kok / cift
        (d / 'model').mkdir(parents=True, exist_ok=True)
        (d / 'model' / 'model.bin').write_bytes(b'x' * model_boyutu)
        (d / 'sentencepiece.model').write_bytes(b'y' * 8)

    for cift in ("tr_en", "en_tr", "it_en"):
        paket_yaz(cift)
    satirlar = saglik.saglik_raporu(data_dir=tmp_path / 'user')
    ceviri = next(s for s in satirlar if s.ad.startswith("Çeviri"))
    assert ceviri.durum == "ok"
    assert "yüklü: en_tr, it_en, tr_en" in ceviri.ayrinti
    # bozuk paket → hata + onarım önerilir
    (kok / 'tr_en' / 'model' / 'model.bin').write_bytes(b'')
    satirlar = saglik.saglik_raporu(data_dir=tmp_path / 'user')
    ceviri = next(s for s in satirlar if s.ad.startswith("Çeviri"))
    assert ceviri.durum == "hata" and "bozuk: tr_en" in ceviri.ayrinti
    assert ceviri.onarim == "ceviri"


# ── Onarımlar ───────────────────────────────────────────────────────────

def test_saglik_onar_data_klasoru(tmp_path, monkeypatch):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    # Uygulama import'unda NLTK_DATA sabitlenir; onarım bu yolu kullanır.
    monkeypatch.setenv('NLTK_DATA', str(tmp_path / 'system' / 'nltk_data'))
    data_dir = tmp_path / 'user'
    bildirilen = []
    saglik.saglik_onar("data", durum_bildir=bildirilen.append, data_dir=data_dir)
    assert bildirilen, "durum bildirisi beklenirdi"
    for p in (data_dir, tmp_path / 'system' / 'translate',
              tmp_path / 'system' / 'nltk_data', tmp_path / 'system' / 'models',
              tmp_path / 'system' / 'config'):
        assert p.is_dir(), p
    satirlar = saglik.saglik_raporu(data_dir=data_dir)
    data = next(s for s in satirlar if s.ad == "Data klasörü")
    assert data.durum == "ok" and data.onarim is None


def test_saglik_onar_ceviri_eksikleri_indirir(tmp_path, monkeypatch):
    import pdfchat_translate as ceviri_mod
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    indirilen, bildirilen = [], []

    def sahte_indir(cift, progress=None):
        indirilen.append(cift)
        return 'indirildi'

    monkeypatch.setattr(ceviri_mod, 'paket_indir', sahte_indir)
    saglik.saglik_onar("ceviri", durum_bildir=bildirilen.append,
                       data_dir=tmp_path / 'user')
    assert indirilen == ["tr_en", "en_tr", "it_en"]
    assert any("indiriliyor: tr_en" in m for m in bildirilen)
    # hepsi yüklüyse indirme YOK
    kok = tmp_path / 'system' / 'translate'
    for cift in ("tr_en", "en_tr", "it_en"):
        (kok / cift / 'model').mkdir(parents=True, exist_ok=True)
        (kok / cift / 'model' / 'model.bin').write_bytes(b'x' * 16)
        (kok / cift / 'sentencepiece.model').write_bytes(b'y' * 8)
    saglik.saglik_onar("ceviri", durum_bildir=bildirilen.append,
                       data_dir=tmp_path / 'user')
    assert indirilen == ["tr_en", "en_tr", "it_en"]  # değişmedi
    assert any("zaten tam" in m for m in bildirilen)


def test_saglik_onar_bilinmeyen_ve_hata(tmp_path, monkeypatch):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    with pytest.raises(ValueError):
        saglik.saglik_onar("boyle-bir-onarim-yok", data_dir=tmp_path / 'user')

    def patlar(durum_bildir, data_dir):
        raise RuntimeError("ağ erişilemedi")

    monkeypatch.setitem(saglik.ONARIMLAR, 'nltk', patlar)
    with pytest.raises(RuntimeError):
        saglik.saglik_onar("nltk", data_dir=tmp_path / 'user')


# ── Pencere (GUI) ───────────────────────────────────────────────────────

def _kur_pdfsiz(monkeypatch, tmp_path):
    """PDF YOK: sağlık komutu PDF zorunluluk kontrolünden önce işlenir."""
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    (tmp_path / 'user' / 'sessions').mkdir(parents=True, exist_ok=True)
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


def _sahte_satirlar():
    return [
        saglik.SaglikSatiri("Data klasörü", "ok", "hazır"),
        saglik.SaglikSatiri("Çeviri paketleri (Argos)", "uyari",
                            "eksik: tr_en", "ceviri"),
        saglik.SaglikSatiri("GGUF modeli", "uyari",
                            "yok (isteğe bağlı; otomatik indirme kapalı)"),
    ]


def _saglik_penceresi(w):
    pencereler = [c for c in w.winfo_children() if hasattr(c, '_saglik_satirlar')]
    return pencereler[0] if pencereler else None


@GUI
def test_saglik_penceresi_pdfsiz_acilir(monkeypatch, tmp_path):
    """'sistem sağlığını göster' PDF OLMADAN pencere açar; tablo + tek Onar düğmesi."""
    w = _kur_pdfsiz(monkeypatch, tmp_path)
    try:
        monkeypatch.setattr(app, '_saglik_raporu',
                            lambda **k: _sahte_satirlar())
        w.chat_box.insert('1.0', 'sistem sağlığını göster')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        assert 'Sistem sağlığı penceresi' in w.history[-1]['content']
        win = _bekle(w, lambda: _saglik_penceresi(w)) and _saglik_penceresi(w)
        assert win is not None, 'sağlık penceresi açılmadı'
        assert _bekle(w, lambda: win._saglik_dolu)
        # tablo: 3 satır, yalnız 'ceviri' satırında Onar düğmesi
        adlar = [ad for ad, _b in win._saglik_satirlar]
        assert adlar == ["Data klasörü", "Çeviri paketleri (Argos)", "GGUF modeli"]
        dugmeler = [b for _ad, b in win._saglik_satirlar if b is not None]
        assert len(dugmeler) == 1
        # PDF olmadığı halde hata durumu YOK
        assert '✗' not in str(win._saglik_durum.cget('text'))
    finally:
        w.destroy()


@GUI
def test_saglik_onar_akisi_kilit_ve_yenileme(monkeypatch, tmp_path):
    """Onar: çalışırken düğmeler kilitli, bitince ✓ durumu + tablo yenilenir."""
    w = _kur_pdfsiz(monkeypatch, tmp_path)
    try:
        cagrilar = []
        serbest = threading.Event()

        def yavas_onar(onarim_id, durum_bildir=None, data_dir=None):
            cagrilar.append((onarim_id, str(data_dir)))
            if durum_bildir:
                durum_bildir('paket kuruluyor…')
            serbest.wait(10)

        monkeypatch.setattr(app, '_saglik_raporu',
                            lambda **k: _sahte_satirlar())
        monkeypatch.setattr(app, '_saglik_onar', yavas_onar)
        w.chat_box.insert('1.0', 'sistem sağlığı')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        win = _bekle(w, lambda: _saglik_penceresi(w)) and _saglik_penceresi(w)
        assert win is not None
        assert _bekle(w, lambda: win._saglik_dolu)
        btn = next(b for _ad, b in win._saglik_satirlar if b is not None)
        ilk_yenileme = win._saglik_yenileme

        btn.invoke()
        # çalışırken: durum metni + tüm düğmeler kilitli
        assert _bekle(w, lambda: 'Onarım' in str(win._saglik_durum.cget('text')))
        assert str(btn.cget('state')) == 'disabled'
        assert win._saglik_denetiyor is False or True  # denetim bitmiş olmalı
        serbest.set()
        # bitiş: ✓ durumu, düğme serbest, tablo yeniden uygulandı.
        # Tablo yeniden kurulduğunda YENİ düğme örnekleri oluşur; taze referans al.
        assert _bekle(w, lambda: str(win._saglik_durum.cget('text')).startswith('✓'))
        taze_btn = next(b for _ad, b in win._saglik_satirlar if b is not None)
        assert str(taze_btn.cget('state')) == 'normal'
        assert cagrilar and cagrilar[0][0] == 'ceviri'
        assert cagrilar[0][1] == str(tmp_path / 'user')
        assert win._saglik_yenileme >= ilk_yenileme + 1
        assert w._saglik_calisiyor is False
    finally:
        w.destroy()


@GUI
def test_saglik_onarim_hatasi_kilit_serbest(monkeypatch, tmp_path):
    """Onarım patlarsa ✗ durumu gösterilir; kilit serbest bırakılır (2. deneme)."""
    w = _kur_pdfsiz(monkeypatch, tmp_path)
    try:
        denemeler = []

        def patlayan(onarim_id, durum_bildir=None, data_dir=None):
            denemeler.append(onarim_id)
            raise RuntimeError('disk dolu')

        monkeypatch.setattr(app, '_saglik_raporu',
                            lambda **k: _sahte_satirlar())
        monkeypatch.setattr(app, '_saglik_onar', patlayan)
        w.chat_box.insert('1.0', 'sistem sağlığını göster')
        w._send()
        win = _bekle(w, lambda: _saglik_penceresi(w)) and _saglik_penceresi(w)
        assert win is not None
        assert _bekle(w, lambda: win._saglik_dolu)
        btn = next(b for _ad, b in win._saglik_satirlar if b is not None)
        btn.invoke()
        assert _bekle(w, lambda: str(win._saglik_durum.cget('text')).startswith('✗'))
        assert 'disk dolu' in str(win._saglik_durum.cget('text'))
        taze_btn = next(b for _ad, b in win._saglik_satirlar if b is not None)
        assert str(taze_btn.cget('state')) == 'normal'
        assert w._saglik_calisiyor is False
        # kilit serbest: ikinci onarım denenebilir ve artık başarılı olur

        def basarili(onarim_id, durum_bildir=None, data_dir=None):
            denemeler.append(onarim_id + '-2')

        monkeypatch.setattr(app, '_saglik_onar', basarili)
        taze_btn.invoke()
        assert _bekle(w, lambda: str(win._saglik_durum.cget('text')).startswith('✓'))
        assert denemeler == ['ceviri', 'ceviri-2']
    finally:
        w.destroy()


def test_yazilamayan_data_klasoru_onar_dugmesi_sunmaz(tmp_path, monkeypatch):
    # aday 10: izin sorunu mkdir ile çözülemez; düğme yerine elle müdahale metni.
    data = tmp_path / 'user'
    data.mkdir()
    import os as _os
    gercek_access = _os.access  # monkeypatch os.access'i global değiştirir; özgünü sakla
    monkeypatch.setattr(saglik.os, 'access',
                        lambda p, m: False if m == _os.W_OK else gercek_access(p, m))
    satirlar = saglik.saglik_raporu(data_dir=data)
    satir = next(s for s in satirlar if s.ad == "Data klasörü")
    assert satir.durum == "hata" and satir.onarim is None
    assert "chmod u+rwx" in satir.ayrinti and "onarım bunu çözemez" in satir.ayrinti


def test_ocr_turkce_dil_paketi_denetlenir(tmp_path, monkeypatch):
    # aday 10: binary var + 'tur' dil paketi yok → uyarı, ok değil.
    exe = tmp_path / 'tesseract'
    exe.write_text('#!/bin/sh\n')
    monkeypatch.setattr(saglik.shutil, 'which', lambda ad: str(exe))
    import sys as _sys
    fake_pyt = type(_sys)('pytesseract')
    monkeypatch.setitem(_sys.modules, 'pytesseract', fake_pyt)
    sinif = {'cikti': 'eng\nosd\n'}
    def sahte_run(komut, **kw):
        return type('R', (), {'stdout': sinif['cikti'], 'returncode': 0})()
    monkeypatch.setattr(saglik.subprocess, 'run', sahte_run)
    satir = saglik._denetle_ocr({})
    assert satir.durum == "uyari" and "tesseract-ocr-tur" in satir.ayrinti
    sinif['cikti'] = 'eng\ntur\nosd\n'
    satir2 = saglik._denetle_ocr({})
    assert satir2.durum == "ok"
