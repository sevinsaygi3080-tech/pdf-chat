"""Pencereye belge sürükle-bırak (2026-11-09 D).

Kullanıcı isteği: PDF'yi dosya yöneticisinden pencereye sürükleyip bırakarak
yükleme. tkinterdnd2 İSTEĞE BAĞLIDIR: paket/tkdnd ikilisi yoksa uygulama
aynen açılır (bağımlılık riski = 0), yalnız özellik kapalı kalır. Bırakılan
dosyalar _browse ile AYNI doğrulama+yükleme yolundan geçer
(_dosyalari_yuklemeye_basla); uzantı filtresi iletişim kutusu listesinden
türetilir ('*.*' hariç). Gerçek XDND sürüklemesi sanal ekranda simüle
edilemediğinden aktivasyon tkdnd kaydı/bağıyla, bırakma işleyicisi sahte
olayla (SimpleNamespace.data) sınanır — tkdnd'nin %D ikamesi gerçek
bırakmada C katmanından gelir; işleyicinin sözleşmesi aynıdır.
"""
import os
import sys
import time
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


# ── Filtre (saf mantık) ─────────────────────────────────────────────────

def test_surukle_filtre_desteklenen_turler():
    kabul, red = app._surukle_yollari_filtrele(
        ["/a/rapor.pdf", "/b/kitap.epub", "/c/ses.mp3", "", "  ", "/d/not.txt"])
    # epub uygulama tarafından desteklenir (iletişim kutusu listesiyle aynı)
    assert kabul == ["/a/rapor.pdf", "/b/kitap.epub", "/d/not.txt"]
    assert red == ["ses.mp3"]


def test_surukle_uzantilar_iletisim_kutusuyla_ayni():
    """'*.*' asla kabul listesine çevrilmez; zip/exe dışarıda kalır."""
    u = app._surukle_desteklenen_uzantilar()
    assert ".pdf" in u and ".docx" in u
    for tehlikeli in (".zip", ".exe", ".sh", "."):
        assert tehlikeli not in u


# ── Aktivasyon ──────────────────────────────────────────────────────────

def _kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    # Yüklenen belgeler DATA_DIR/user/pdf altına kopyalanır; tmp'ye yönlendir.
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / 'user'), raising=False)
    w = app.App()
    monkeypatch.setattr(w, '_autosave_async', lambda: None)
    (tmp_path / 'user' / 'sessions').mkdir(parents=True, exist_ok=True)
    w._enable_input()
    w._ph_active = False
    return w


def _senkron_yukleyici(monkeypatch):
    """İşçiyi ana iş parçacığında koşturur: _process_single_document işçiden
    Tk çağırır; mainloop'suz test ortamında 'main thread is not in main loop'
    üretir (önceden var olan headless kısıtı — B bölümündeki pompa kuralı).
    Üretimde thread_tracker kullanılır; burada yalnız sınama düzeneği."""
    class _Senkron:
        def start(self, target=None, args=(), name="", **k):
            target(*args)
    monkeypatch.setattr(app, 'thread_tracker', _Senkron())


def _bekle(w, kosul, zaman_asimi=15):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


@GUI
def test_surukle_birak_etkinlesir_bag_kurulur(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        assert w._surukle_birak_etkinlestir() is True
        assert w._surukle_birak_aktif is True
        assert w._surukle_birak_hedef_sayisi >= 1
        # kök <<Drop>> bağı tkdnd ikame şablonuyla kurulu (bindtags: tüm
        # alt widget'lardan düşen olay da bu bağıa ulaşır)
        bag = w.tk.eval('bind . <<Drop>>')
        assert 'surukle_birak' in bag and '%D' in bag
        # idempotent: ikinci çağrı durumu bozmaz
        assert w._surukle_birak_etkinlestir() is True
        aktif, bilgi = w._surukle_birak_durumu()
        assert aktif and 'tkdnd' in bilgi and 'belge bırakılabilir' in bilgi
    finally:
        w.destroy()


@GUI
def test_surukle_birak_paket_yoksa_uygulama_acilir(monkeypatch, tmp_path):
    """tkinterdnd2 yoksa: etkinleştirme False, uygulama AYNEN çalışır (risk=0)."""
    monkeypatch.setitem(sys.modules, 'tkinterdnd2', None)
    monkeypatch.setitem(sys.modules, 'tkinterdnd2.TkinterDnD', None)
    w = _kur(monkeypatch, tmp_path)
    try:
        assert w._surukle_birak_etkinlestir() is False
        assert w._surukle_birak_aktif is False
        aktif, bilgi = w._surukle_birak_durumu()
        assert not aktif and 'isteğe bağlı' in bilgi
        # desteklenmeyen içerikle de patlamaz (yükleme yoluna hiç girmez)
        assert w._surukle_birak(SimpleNamespace(data='/tmp/a.zip', action='copy')) == 'copy'
        assert 'a.zip' in str(w.status_lbl.cget('text'))
    finally:
        w.destroy()


# ── Bırakma işleyicisi ──────────────────────────────────────────────────

@GUI
def test_surukle_isleyici_bosluklu_yol_yukler_reddi_bildirir(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        assert w._surukle_birak_etkinlestir() is True
        yakalanan = []
        monkeypatch.setattr(w, '_dosyalari_yuklemeye_basla',
                            lambda yollar: yakalanan.append(list(yollar)))
        # tkdnd verisi: boşluklu yol {…} ile sarılır; splitlist çözer
        ev = SimpleNamespace(
            data='{/tmp/uzun klasör/rapor.pdf} /tmp/ozet.txt /tmp/arsiv.zip',
            action='ask')
        assert w._surukle_birak(ev) == 'ask'
        assert yakalanan == [['/tmp/uzun klasör/rapor.pdf', '/tmp/ozet.txt']]
        assert '2 dosya' in str(w.status_lbl.cget('text'))
        # yalnızca desteklenmeyen: yükleme YOK, ad bildirilir
        yakalanan.clear()
        w._surukle_birak(SimpleNamespace(data='/tmp/arsiv.zip', action='copy'))
        assert yakalanan == []
        assert 'arsiv.zip' in str(w.status_lbl.cget('text'))
        # boş veri: sessiz bilgi
        w._surukle_birak(SimpleNamespace(data='', action='copy'))
        assert 'yüklenebilir dosya yok' in str(w.status_lbl.cget('text'))
    finally:
        w.destroy()


# ── Ortak yükleme yolu (gerçek PDF) ─────────────────────────────────────

def _kucuk_pdf(yol):
    import fitz
    d = fitz.open()
    sayfa = d.new_page()
    # OCR uyarısını tetiklememek için yeterli metin (az-metin sayfa uyarısı
    # doğru davranıştır; bu test onu sınamaz).
    satirlar = [f"Surukle birak deneme belgesi, paragraf {i}. Bu sayfa yeterli "
                f"miktarda metin içerir; ayristirma ve indeksleme normal isler."
                for i in range(12)]
    for i, metin in enumerate(satirlar):
        sayfa.insert_text((72, 72 + i * 16), metin)
    d.save(str(yol))
    d.close()


@GUI
def test_dosyalari_yuklemeye_basla_gercek_pdf_yukler(monkeypatch, tmp_path):
    w = _kur(monkeypatch, tmp_path)
    try:
        _senkron_yukleyici(monkeypatch)
        # Bellek düzenği: bu test ayrıştırma+yükleme yolunu sınar; ağır arka
        # plan indeksleri (BM25/FastEmbed ONNX) kapsam dışıdır.
        monkeypatch.setattr(w, '_start_document_indexes', lambda *a, **k: None)
        pdf = tmp_path / 'suruklenen.pdf'
        _kucuk_pdf(pdf)
        uyari = []
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a: uyari.append(a))
        monkeypatch.setattr(app.messagebox, 'showerror', lambda *a: uyari.append(a))
        w._dosyalari_yuklemeye_basla([str(pdf)])
        # Uygulama belgeyi data/user/pdf altına kopyalayıp O yolla kaydeder;
        # ad üzerinden doğrula.
        assert _bekle(w, lambda: any(
            os.path.basename(k) == pdf.name for k in w.pdfs)), 'PDF yüklenemedi'
        kayit = next(v for k, v in w.pdfs.items()
                     if os.path.basename(k) == pdf.name)
        assert kayit['pages'] >= 1
        assert not uyari, uyari
    finally:
        w.destroy()


@GUI
def test_browse_diyalogu_ortak_yolu_kullanir(monkeypatch, tmp_path):
    """Yeniden düzenleme sonrası _browse (iletişim kutusu) da aynı yoldan yükler."""
    w = _kur(monkeypatch, tmp_path)
    try:
        _senkron_yukleyici(monkeypatch)
        monkeypatch.setattr(w, '_start_document_indexes', lambda *a, **k: None)
        pdf = tmp_path / 'diyalog.pdf'
        _kucuk_pdf(pdf)
        monkeypatch.setattr(app.filedialog, 'askopenfilenames',
                            lambda *a, **k: (str(pdf),))
        uyari = []
        monkeypatch.setattr(app.messagebox, 'showwarning', lambda *a: uyari.append(a))
        monkeypatch.setattr(app.messagebox, 'showerror', lambda *a: uyari.append(a))
        w._browse()
        assert _bekle(w, lambda: any(
            os.path.basename(k) == pdf.name for k in w.pdfs)), '_browse ile PDF yüklenemedi'
        assert not uyari, uyari
    finally:
        w.destroy()
