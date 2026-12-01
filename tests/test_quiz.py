"""Çevrimdışı quiz (2026-11-09, onaylı aday 4).

Belge metninden TAMAMEN BELİRLEYİCİ çoktan-seçmeli sorular: en uzun durak-
dışı sözcük maskelenir, çeldiriciler aynı belgeden, doğru konumu i%4 ile
döner; rastgelelik yok (aynı belge → aynı quiz). Sohbet: 'quiz oluştur' /
'5 soruluk quiz' / '3. sayfadan quiz'; kenar çubuğu '? Quiz' düğmesi.
"""
import os
import time

import pytest

import pdf_chat_app_v44 as app
import pdfchat_quiz as qmod

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')

SAYFALAR = [
    (1, "Osmanlı İmparatorluğu on dokuzuncu yüzyılda geniş topraklara sahipti "
        "ve idari reformlar yapıldı. Tanzimat Fermanı ile hukuk düzeninde köklü "
        "değişiklikler gerçekleştirildi. Yeni nizamiye orduları kuruldu ve "
        "eğitim kurumları modernleştirildi."),
    (2, "Sanayi Devrimi üretim biçimlerini kökten dönüştürdü ve kentlere göç "
        "hızlandı. Demiryolu hatlarının yaygınlaşması ticaret hacmini gözle "
        "görülür biçimde artırdı. Buharlı makineler fabrika düzeninin "
        "temelini oluşturdu ve işbölümü derinleşti. Kömür üretimi her yıl "
        "yeni rekorlar kırdı ve sermaye birikimi hızlandı."),
]


# ── Modül: belirleyici üretim ───────────────────────────────────────────

def test_quiz_uret_yapi_ve_belirleyicilik():
    sorular = qmod.quiz_uret(SAYFALAR, 4)
    assert len(sorular) == 4
    for s in sorular:
        assert len(s['secenekler']) == qmod.SECENEK_SAYISI
        assert len(set(s['secenekler'])) == qmod.SECENEK_SAYISI  # tekrar yok
        dogru = s['secenekler'][s['dogru']]
        assert dogru not in s['soru']          # maske gerçekten kapattı
        assert qmod._MASKE in s['soru']
        assert 1 <= s['sayfa'] <= 2
        # çeldiriciler gerçek belge sözcükleri
        tumu = " ".join(m for _n, m in SAYFALAR).casefold()
        for secenek in s['secenekler']:
            assert secenek.casefold() in tumu
    assert sorular == qmod.quiz_uret(SAYFALAR, 4)   # determinizm
    # doğru konumları sabit_desenli döner (i % 4)
    assert [s['dogru'] for s in sorular] == [0, 1, 2, 3]
    assert qmod.quiz_uret([(1, 'kısa metin')]) == []
    assert len(qmod.quiz_uret(SAYFALAR, 99)) <= qmod.SORU_SINIRI


def test_quiz_uret_sayfa_suzme_ve_celdirici_tekrarsiz():
    tek = qmod.quiz_uret([SAYFALAR[0]], 3)
    assert tek and all(s['sayfa'] == 1 for s in tek)
    havuz = qmod._kelime_havuzu(SAYFALAR)
    assert len(havuz) >= 10   # çeldirici havuzu doygun
    for s in qmod.quiz_uret(SAYFALAR, 4):
        kelimeler = [k.casefold() for k in s['secenekler']]
        assert len(set(kelimeler)) == 4  # doğru+çeldirici çakışmaz


# ── Çözümleyici ─────────────────────────────────────────────────────────

def test_quiz_cozumleyici():
    P = app._parse_quiz_istegi
    poz = [('quiz oluştur', (None, None)), ('quiz', (None, None)),
           ('5 soruluk quiz', (5, None)), ('quiz yap', (None, None)),
           ('3. sayfadan quiz', (None, 3)), ('quiz sayfa 2', (None, 2)),
           ('5 soruluk quiz hazırla', (5, None)),
           ('2. sayfada 5 soruluk quiz', (5, 2)),
           ('QUIZ OLUŞTUR', (None, None))]
    neg = ['belgeyi çevir', 'quiz notu ekle', "quiz'i sil", 'quiz özetle',
           'not ekle: quiz', 'quiz karşılaştır', 'sayfa 5 metnini yaz', '',
           'quiz analizi çıkar', 'quizleri temizle']
    for sorgu, bek in poz:
        assert P(sorgu) == bek, sorgu
    for sorgu in neg:
        assert P(sorgu) is None, sorgu


# ── GUI: sohbet yolu + pencere + kontrol ────────────────────────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    metin = "\f".join(f"--- Sayfa {n} ---\n{m}" for n, m in SAYFALAR)
    w.pdfs['/kitap/tarih.pdf'] = {'text': metin, 'name': 'tarih.pdf', 'pages': 2,
                                  'words': 900, 'chars': len(metin)}
    w.pdf_histories['/kitap/tarih.pdf'] = []
    w.active_pdf_path = '/kitap/tarih.pdf'
    w.history = []
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    return w


def _quiz_penceresi(w):
    return [c for c in w.winfo_children() if hasattr(c, '_quiz_sorular')][-1]


@GUI
def test_quiz_sohbet_komutu_pencere_ve_kontrol(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.chat_box.insert('1.0', 'quiz oluştur')
        w._send()
        son = time.monotonic() + 10
        while time.monotonic() < son:
            w.update()
            if any(hasattr(c, '_quiz_sorular') for c in w.winfo_children()):
                break
            time.sleep(0.03)
        win = _quiz_penceresi(w)
        win.update()
        assert len(win._quiz_sorular) == app._QUIZ_VARSAYILAN_ADET
        assert len(win._quiz_secim) == len(win._quiz_sorular)
        assert w.history and w.history[-1]['content'] == 'quiz oluştur'
        # 2 doğru + 3 boş/yanlış karışımı: 1. doğru, 2. yanlış, kalan boş
        win._quiz_secim[0].set(win._quiz_sorular[0]['dogru'])
        yanlis = (win._quiz_sorular[1]['dogru'] + 1) % 4
        win._quiz_secim[1].set(yanlis)
        win._quiz_kontrol_btn.invoke()
        win.update()
        skor = win._quiz_skor.cget('text')
        assert '1/5' in skor, skor
        renkler = [str(k.cget('border_color')) for k in win._quiz_kartlar]
        assert renkler[0] == str(app.C['green'])
        assert renkler[1] == str(app.C['err'])
        # hepsi doğru → ✓ öneki
        for i, s in enumerate(win._quiz_sorular):
            win._quiz_secim[i].set(s['dogru'])
        win._quiz_kontrol_btn.invoke()
        assert str(win._quiz_skor.cget('text')).startswith('✓ 5/5')
        win.destroy()
    finally:
        w.destroy()


@GUI
def test_quiz_sayfa_suzme_sinir_ve_dugme(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        bildiriler = []
        monkeypatch.setattr(app.messagebox, 'showinfo',
                            lambda *a, **k: bildiriler.append(a))
        w.chat_box.insert('1.0', '2. sayfadan quiz')
        w._send()
        son = time.monotonic() + 10
        while time.monotonic() < son:
            w.update()
            if any(hasattr(c, '_quiz_sorular') for c in w.winfo_children()):
                break
            time.sleep(0.03)
        win = _quiz_penceresi(w)
        win.update()
        assert all(s['sayfa'] == 2 for s in win._quiz_sorular)
        win.destroy()
        # geçersiz sayfa → pencere YOK, bildiri
        w.chat_box.insert('1.0', '9. sayfadan quiz')
        w._send()
        w.update()
        assert not any(hasattr(c, '_quiz_sorular')
                       for c in w.winfo_children())
        assert w.history[-1]['content'].startswith('✗ tarih.pdf')
        # kenar çubuğu düğmesi: 5 soruluk pencere
        w._quiz_dugmesi()
        for _ in range(20):
            w.update()
            if any(hasattr(c, '_quiz_sorular') for c in w.winfo_children()):
                break
            time.sleep(0.03)
        win2 = _quiz_penceresi(w)
        win2.update()
        assert len(win2._quiz_sorular) == app._QUIZ_VARSAYILAN_ADET
        win2.destroy()
    finally:
        w.destroy()


@GUI
def test_quiz_pdf_yok_ve_kisa_metin(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        w.active_pdf_path = ''
        w.chat_box.insert('1.0', 'quiz oluştur')
        w._send()
        w.update()
        assert '✗ Quiz için önce bir PDF' in w.history[-1]['content']
        assert not any(hasattr(c, '_quiz_sorular')
                       for c in w.winfo_children())
        # kısa metin → yetersiz bildirisi
        w.pdfs['/kitap/kisa.pdf'] = {'text': '--- Sayfa 1 ---\nKısa.',
                                     'name': 'kisa.pdf', 'pages': 1,
                                     'words': 1, 'chars': 5}
        w.pdf_histories['/kitap/kisa.pdf'] = []
        w.active_pdf_path = '/kitap/kisa.pdf'
        w.chat_box.insert('1.0', 'quiz oluştur')
        w._send()
        w.update()
        assert 'yetersiz' in w.history[-1]['content']
        assert not any(hasattr(c, '_quiz_sorular')
                       for c in w.winfo_children())
    finally:
        w.destroy()
