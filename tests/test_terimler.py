"""Aday 8 (2026-11-09): çeviri terim sözlüğü.

Modül (CRUD + limitler + bozuk JSON), terim_uygula (kaynak koşulu,
tr-duyarsız, sözcük sınırı), çözümleyici envanteri, sohbet komutları
(ekle/göster/sil/temizle-onayı) ve belge çevirisi işçisinde uçtan uca
sözlük uygulaması.
"""
import io
import json
import os
import time

import pytest

import pdfchat_terimler as T
import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ─────────────── modül ───────────────

def test_modul_crud_limitler_bozuk_json(tmp_path):
    k = T.terim_ekle(tmp_path, "Gestell", "konumlandırma")
    assert k["adet"] == 1 and k["terim"] == "Gestell"
    T.terim_ekle(tmp_path, "KİTAP", "book")  # anahtar tr-küçük
    assert T.terimler_oku(tmp_path) == {"gestell": "konumlandırma",
                                        "kitap": "book"}
    # güncelleme: aynı terim yeni karşılık
    T.terim_ekle(tmp_path, "gestell", "çerçeve")
    assert T.terimler_oku(tmp_path)["gestell"] == "çerçeve"
    assert len(T.terimler_oku(tmp_path)) == 2
    assert T.terim_sil(tmp_path, "K\u0130TAP") is True  # ayn\u0131 anahtar
    assert T.terim_sil(tmp_path, "yok") is False
    assert T.terimleri_temizle(tmp_path) == 1
    assert T.terimler_oku(tmp_path) == {}
    # bozuk JSON → boş sözlük, yazım onarır
    (tmp_path / "terimler.json").write_text("{bozuk", encoding="utf-8")
    assert T.terimler_oku(tmp_path) == {}
    T.terim_ekle(tmp_path, "a", "b")
    assert T.terimler_oku(tmp_path) == {"a": "b"}
    # limitler: 60 karakter kırpma, 500 kayıt (eski silinir)
    k2 = T.terim_ekle(tmp_path, "x" * 100, "y" * 100)
    assert len(k2["terim"]) == 60 and len(k2["karsilik"]) == 60
    with pytest.raises(ValueError):
        T.terim_ekle(tmp_path, "  ", "b")
    sozluk = {f"t{i:03d}": f"k{i}" for i in range(500)}
    (tmp_path / "terimler.json").write_text(
        json.dumps(sozluk, ensure_ascii=False), encoding="utf-8")
    k3 = T.terim_ekle(tmp_path, "yeni", "deger")
    assert k3["adet"] == 500 and "t000" not in T.terimler_oku(tmp_path)
    assert T.terimler_oku(tmp_path)["yeni"] == "deger"
    # çift gösterim: orijinal büyüklük korunur
    T.terim_ekle(tmp_path, "GestellX", "karşılıkX")
    cift = T.terimler_oku_cift(tmp_path)
    assert cift["gestellx"] == ("GestellX", "karşılıkX")


def test_terim_uygula_kaynak_kosulu_tr_duyarsiz():
    sozluk = T.terim_ekle(tmp_path := __import__("pathlib").Path(
        __import__("tempfile").mkdtemp()), "Gestell", "konumlandırma")
    _ = sozluk
    d = T.terimler_oku(tmp_path)
    # kaynakta var + çıktıda büyük harfli → değişir
    m, n = T.terim_uygula("Das Gestell steht dort.", "Das GESTELL steht.",
                          d)
    assert m == "Das konumlandırma steht." and n == 1
    # kaynakta yok → dokunulmaz (yanlış pozitif koruması)
    m2, n2 = T.terim_uygula("İlgisiz cümle.", "GESTELL remains.", d)
    assert m2 == "GESTELL remains." and n2 == 0
    # sözcük sınırı: Gestelle değişmez
    m3, n3 = T.terim_uygula("Gestell", "Gestelle dawstwa", d)
    assert m3 == "Gestelle dawstwa" and n3 == 0
    # Türkçe duyarsızlık: KİTAP/kitap/Kitap aynı anahtar; noktasız-I'lı
    # 'KITAP' (=kıtap) kasıtlı olarak EŞLEŞMEZ — doğru Türkçe davranışı
    T.terim_ekle(tmp_path, "kitap", "book")
    d2 = T.terimler_oku(tmp_path)
    m4, n4 = T.terim_uygula("bu KİTAP iyi", "the Kitap is good", d2)
    assert m4 == "the book is good" and n4 == 1
    m4b, n4b = T.terim_uygula("bu KİTAP iyi", "the KITAP is good", d2)
    assert m4b == "the KITAP is good" and n4b == 0
    # karşılıktaki ters bölü desen-geri-başvurusu sanılmaz
    T.terim_ekle(tmp_path, "x1", r"back\1slash")
    m5, n5 = T.terim_uygula("x1", "the x1 token", T.terimler_oku(tmp_path))
    assert m5 == "the back\\1slash token" and n5 == 1
    # boş girdiler hızlı yol
    assert T.terim_uygula("x", "", d) == ("", 0)
    assert T.terim_uygula("x", "y", {}) == ("y", 0)


# ─────────────── çözümleyici envanteri ───────────────

def test_cozumleyici_envanteri():
    E_poz = [("terim ekle: Gestell = konumlandırma",
              ("Gestell", "konumlandırma")),
             ("terim: Gestell = framework", ("Gestell", "framework")),
             ("terim ekle framework = çerçeve", ("framework", "çerçeve")),
             ("terim ekleyin: silme = deletion", ("silme", "deletion")),
             ("terim ekle: terimler = terms", ("terimler", "terms")),
             ("terim al: özet = summary", ("özet", "summary"))]
    E_neg = ["terimlerim", "terimleri sil", "not ekle: terim x = y", "",
             "terimi çevir", "terim sil: x", "quiz oluştur", "terim ekle",
             "terim: hiç eşittir yok", "terim ekle: " + "a" * 70 + " = b"]
    G_poz = ["terimlerim", "terimleri göster", "terim listesi",
             "terimlerim neler", "terimleri listele", "terim listesini göster"]
    G_neg = ["terim ekle: x = y", "terimleri sil", "terimi özetle", "",
             "terim çevir", "not ekle: terimlerim", "terim ne demek",
             "terim sil: x"]
    S_poz = [("terimleri sil", True), ("terimleri temizle", True),
             ("terimlerimin tümünü sil", True),
             ("terim sil: Gestell", "Gestell"),
             ("terimi kaldır: özet", "özet")]
    S_neg = ["terimleri göster", "terim ekle: x = y", "yedeği sil", "",
             "terim çevirisi", "terimlerim", "notları sil", "terim: x = y",
             "terim ekle"]
    for q, bek in E_poz:
        assert app._parse_terim_ekle(q) == bek, q
    for q in E_neg:
        assert app._parse_terim_ekle(q) is None, q
    for q in G_poz:
        assert app._parse_terim_goster(q), q
    for q in G_neg:
        assert not app._parse_terim_goster(q), q
    for q, bek in S_poz:
        assert app._parse_terim_sil(q) == bek, q
    for q in S_neg:
        assert app._parse_terim_sil(q) is None, q


# ─────────────── sohbet komutları (GUI) ───────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app.messagebox, 'askyesno', lambda *a, **k: True)
    monkeypatch.setattr(app.messagebox, 'showinfo', lambda *a, **k: None)
    monkeypatch.setattr(app.messagebox, 'showerror', lambda *a, **k: None)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'))
    w.history = []
    w._enable_input()
    w.chat_box.delete('1.0', 'end')
    w._ph_active = False
    return w


@GUI
def test_sohbet_terim_komutlari(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        # ekle
        w.chat_box.insert('1.0', 'terim ekle: Gestell = konumlandırma')
        w._send()
        w.update()
        assert 'Terim kaydedildi: Gestell = konumlandırma' in w.history[-1]['content']
        assert T.terimler_oku(tmp_path / 'user') == {'gestell': 'konumlandırma'}
        # ikinci terim + göster
        w.chat_box.insert('1.0', 'terim ekle: Seinsgeschichte = varlık tarihi')
        w._send()
        w.update()
        w.chat_box.insert('1.0', 'terimlerim')
        w._send()
        w.update()
        liste = w.history[-1]['content']
        assert '❖ Terim sözlüğü (2 terim)' in liste
        assert 'Gestell = konumlandırma' in liste
        # tek terim sil
        w.chat_box.insert('1.0', 'terim sil: Gestell')
        w._send()
        w.update()
        assert 'Terim silindi: Gestell' in w.history[-1]['content']
        assert T.terimler_oku(tmp_path / 'user') == {
            'seinsgeschichte': 'varlık tarihi'}
        # bulunamayan
        w.chat_box.insert('1.0', 'terim sil: yokluk')
        w._send()
        w.update()
        assert 'bulunamadı' in w.history[-1]['content']
        # temizle: onay stub'ı True → tümü silinir
        w.chat_box.insert('1.0', 'terimleri temizle')
        w._send()
        w.update()
        assert '1 terim silindi' in w.history[-1]['content']
        assert T.terimler_oku(tmp_path / 'user') == {}
        # boş sözlük gösterimi kullanım örneği verir
        w.chat_box.insert('1.0', 'terimlerim')
        w._send()
        w.update()
        assert 'terim ekle:' in w.history[-1]['content']
    finally:
        w.destroy()


# ─────────────── belge çevirisi uçtan uca ───────────────

class _SahteMotor:
    def cevir(self, metin, hedef, kaynak=None, spacy_nlp=None):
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


def _bekle(w, kosul, zaman_asimi=15):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


@GUI
def test_belge_cevirisinde_sozluk_uygulanir(monkeypatch, tmp_path):
    import tkinterweb
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    monkeypatch.setattr(app.messagebox, 'askyesno',
                        lambda *a, **k: True)  # paket onayı
    monkeypatch.setattr(app, '_ceviri_paket_indir',
                        lambda c, progress=None: None)
    monkeypatch.setattr(app, '_YerelCeviri', _SahteMotor)
    monkeypatch.setattr(tkinterweb, 'HtmlFrame', _SahteHtmlFrame)
    # sözlük: kaynak sayfada Gestell geçiyor; sahte motor onu çevirmeden
    # kopyalıyor → çıktıdaki Gestell 'çerçeve' olmalı
    T.terim_ekle(tmp_path / 'user', 'Gestell', 'çerçeve')
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'))
    try:
        w.pdfs['/tmp/sozluk-test.pdf'] = {
            'text': '--- Sayfa 1 ---\nGestell üzerine kısa bölüm.',
            'name': 'sozluk-test.pdf', 'pages': 1}
        w.pdf_histories['/tmp/sozluk-test.pdf'] = []
        w.active_pdf_path = '/tmp/sozluk-test.pdf'
        w.history = []
        w._enable_input()
        w.chat_box.delete('1.0', 'end')
        w._ph_active = False
        w.chat_box.insert('1.0', 'belgeyi ingilizceye çevir')
        w._send()
        assert _bekle(w, lambda: len(w.history) == 2)
        yanit = w.history[-1]['content']
        assert 'Sözlük: 1 terim uygulandı' in yanit, yanit
        dosyalar = list((tmp_path / 'cev' if False else
                         app._belge_ceviri_klasoru()).glob('*.html'))
        assert len(dosyalar) == 1
        icerik = dosyalar[0].read_text(encoding='utf-8')
        assert 'çerçeve' in icerik
        # kaynak sütunundaki terim korunur
        assert 'Gestell' in icerik
    finally:
        w.destroy()
