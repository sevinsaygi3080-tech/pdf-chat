"""aday-87: kenar-çubuğu yalnız-aktif-PDF + kütüphane 'Görüntüle' → seçim-diyaloğu.

Kullanıcı-talebi (2026-11-15): "pdf dosyaları kısmında aktif olan pdf
dosyalarının gözükmesi yeterli, zaten kütüphane kısmı var" + kütüphane
'Görüntüle'nin doğal (görsel) görünüm sunabilmesi.

87a: _add_pdf_widget yalnız aktifin satırını üretir; _set_active_pdf yeni
aktifin satırını GARANTİLER ve diğer satırları yok eder (ensure-blok;
pdf-kilidi DIŞINDA — _add_pdf_widget kendi pdf-kilidini alır).
87b: kütüphane 'Görüntüle' artık _open_viewer_dialog açar (Metin/Görsel/HTML
seçimi); eski davranış (_open_html_viewer) dialog'un HTML seçeneğinde yaşamaya
devam eder. Görüntüleyici motoru PyMuPDF kalır (aday-87 kapsamı).
"""
import os

import pytest

import pdf_chat_app_v44 as app

V44SRC = open(app.__file__, encoding="utf-8").read()
KUTUPHANE_SRC = open(os.path.join(os.path.dirname(app.__file__),
                                  "pdfchat_kutuphane_ui.py"),
                     encoding="utf-8").read()
PDF_WIDGET_SRC = open(os.path.join(os.path.dirname(app.__file__),
                                   "pdfchat_pdf_widget_ui.py"),
                      encoding="utf-8").read()


def test_87a_add_widget_aktif_guard_pini():
    assert "if path != self.active_pdf_path:\n        return" in PDF_WIDGET_SRC
    # açıklama-payını koru (bilinçli-tasarım-kaydı)
    assert "aday-87a" in PDF_WIDGET_SRC


def test_87a_set_active_ensure_blok_pini():
    assert ("for _eski in [p for p in self.pdf_widgets if p != path]:\n"
            "            self.pdf_widgets[_eski][\"frame\"].destroy()\n"
            "            del self.pdf_widgets[_eski]\n"
            "        self._add_pdf_widget(path)") in V44SRC
    # ensure-blok pdf-kilidi DIŞINDA olmalı (deadlock-kuralı): _add_pdf_widget
    # çağrısı 'with lock_mgr.acquire("pdf")' gövdesinde YOK. aday-120b pin-
    # evrimi (4): switch-hook, geçiş-return ile ensure ARASINA kendi pdf-
    # kilidini ekledi → kayıt-kopya-kilit-sınırı kayıttan-GERİYE (rindex)
    # aranır; ayrıca hook-kilidi ensure'den ÖNCE kapanır.
    ensure = V44SRC.index("self._add_pdf_widget(path)\n\n        # FIX C")
    kilit = V44SRC.rindex('with lock_mgr.acquire("pdf")', 0, ensure)
    blok_sonu = V44SRC.rindex("info = self.pdfs[path].copy()", 0, kilit)
    assert blok_sonu < kilit < ensure, "ensure-blok pdf-kilidi içinde kalmasın"
    hook_sonu = V44SRC.index("self._start_document_indexes(path, geri_text)", 0, ensure)
    assert hook_sonu < ensure  # aday-120b hook-kilidi ensure'den önce kapandı


def test_87b_kutuphane_goruntule_diyalog_pini():
    assert "command=lambda p=path: self._open_viewer_dialog(p)" in KUTUPHANE_SRC
    # eski-doğrudan-HTML-çağrısı kütüphane satırından kalktı
    assert "command=lambda p=path: self._open_html_viewer(p)" not in KUTUPHANE_SRC
    assert "def _open_viewer_dialog(self, pdf_path: str) -> None:" in V44SRC


GUI = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="X11 gerekli")


@pytest.fixture
def gui(monkeypatch, tmp_path):
    monkeypatch.setattr(type(app.CONFIG), "SETTINGS_FILE",
                        property(lambda self: str(tmp_path / "settings.toml")))
    monkeypatch.setattr(app, "_load_api_key_secure", lambda *a: "")
    monkeypatch.setattr(app, "_save_api_key_secure", lambda *a: False)
    for name in ("_startup_load", "_async_preload_system_data", "_preload_lemmatizer"):
        monkeypatch.setattr(app.App, name, lambda self: None)
    w = app.App()
    yield w
    w.destroy()


@GUI
def test_87a_yalniz_aktif_satir_uretilir(gui):
    w = gui
    assert not w.active_pdf_path
    w._add_pdf_widget("/tmp/kitap_a.pdf")  # aktif-yok → satır-yok
    assert w.pdf_widgets == {}
    w.active_pdf_path = "/tmp/kitap_a.pdf"
    w._add_pdf_widget("/tmp/kitap_a.pdf")  # aktif → 1 satır
    assert list(w.pdf_widgets) == ["/tmp/kitap_a.pdf"]
    w._add_pdf_widget("/tmp/kitap_b.pdf")  # aktif-değil → eklenmez
    assert list(w.pdf_widgets) == ["/tmp/kitap_a.pdf"]
    # aktif-değişimi simülasyonu: ensure-blok davranışı (destroy-diğerleri)
    w.active_pdf_path = "/tmp/kitap_b.pdf"
    w._add_pdf_widget("/tmp/kitap_b.pdf")
    for eski in [p for p in w.pdf_widgets if p != "/tmp/kitap_b.pdf"]:
        w.pdf_widgets[eski]["frame"].destroy()
        del w.pdf_widgets[eski]
    w._add_pdf_widget("/tmp/kitap_b.pdf")
    assert list(w.pdf_widgets) == ["/tmp/kitap_b.pdf"]
