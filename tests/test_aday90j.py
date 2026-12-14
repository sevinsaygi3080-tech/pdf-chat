"""aday-90j: belge-hatırlama zinciri telemetrisi + sessiz-abort sertleştirmesi.

Kullanıcı bildirimi: "kütüphaneden yükle ile yüklenen ve sonra aktif edilen
belge bir daha ki uygulama açılışında hatırlanmıyor." — E2E (sandbox, iki
ayrı süreç): Yükle→aktif→settings.toml pdf_list+active_pdf DOĞRU yazılıyor;
taze açılışta pdfs+widgets+aktif=hatırlandı. Kullanıcı makinesinde zincirin
bir halkası farklı gidiyor; o noktada uygulamanın telemetrisi YOKTU (beklen-
meyen hata after-callback'te sessizce restore'u iptal ediyordu, log yok).
aday-90j = ölçüm paketi (davranış-değişikliği yok; tek istisna: beklenmeyen
hata artık loglanır ve settings pdf_list'iyle DEVAM edilir):

  kayıt-ucu : "aday-90j pdf-list kaydı: ok=%s n=%d aktif=%r dosya=%s"
  açılış-ucu: "aday-90j başlangıç: settings pdf_list=%d aktif=%r mevcut=%d"
  boş-dalı  : "aday-90j: settings pdf_list boş — son-oturum-sorusuna-düşülüyor"
  uygulama  : "aday-90j geri-yükleme: loaded=%d target=%r"
  abort     : "aday-90j: startup-geçmiş-yüklemesi beklenmeyen hata — ..."
"""
import logging
import pathlib

import pytest

app = pytest.importorskip("pdf_chat_app_v44")  # src PYTHONPATH ile gelir

SRC = pathlib.Path(app.__file__).read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


# ════════════════ pinler ════════════════

def test_90j_pinleri():
    # dört telemetri-ucu + abort-sertleştirmesi — her biri TAM BİR yerde
    for ad, sayi in (
        ("aday-90j pdf-list kaydı", 1),
        ("aday-90j başlangıç: settings pdf_list", 1),
        ("aday-90j: settings pdf_list boş", 1),
        ("aday-90j geri-yükleme: loaded", 1),
        ("aday-90j: startup-geçmiş-yüklemesi beklenmeyen hata", 1),
    ):
        assert SRC.count(ad) == sayi, (ad, SRC.count(ad))
    # kayıt-ucu hâlâ settings'e yazıyor (davranış-koruma)
    assert 'self._settings["pdf_list"] = paths' in SRC
    assert 'self._settings["active_pdf"] = active' in SRC
    assert "save_settings(self._settings)" in SRC
    # abort-sertleştirmesi: except Exception bloğu (None,None) döndürür
    assert "pdf_histories_data = None" in SRC
    assert "saved_session_id = None" in SRC
    # session prompt is scheduled only outside tests (no real-home lock)
    # sessiz-pass yasak (aday-66-hijyeni) — yeni bloklarda yok
    yeni_bolge = SRC[SRC.index("aday-90j: startup-geçmiş-yüklemesi"):]
    assert "pass" not in yeni_bolge[:yeni_bolge.index("return pdf_histories_data")]
    satirlar = [s.strip() for s in SRC.splitlines()]
    satir = "_test_disinda_zamanla(self, 0, self._check_last_session)"
    assert satirlar.count(satir) == 1
    i = satirlar.index(satir)
    assert satirlar[i].startswith("_test_disinda_zamanla(")  # tek guard-helper
    assert "Son Oturumu Yükle" in SRC


def test_90j_kayit_uci_ayni_kilitte_degil():
    # save_settings lock DIŞINDA (mevcut-davranış); log satırı son-olarak
    blok = SRC[SRC.index("def _save_pdf_list"):SRC.index("def _on_retry")]
    assert blok.index("save_settings(self._settings)") < blok.index(
        "aday-90j pdf-list kaydı")


# ════════════════ GUI: beklenmeyen-hata-sertleştirmesi ════════════════

def _app_kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, "_async_preload_system_data", lambda self: None)
    monkeypatch.setattr(app.App, "_startup_load", lambda self: None)
    monkeypatch.setattr(app.App, "_preload_lemmatizer", lambda self: None)
    monkeypatch.setattr(type(app.CONFIG), "SESSION_DIR",
                        property(lambda self: str(tmp_path / "ses")))
    (tmp_path / "ses").mkdir(exist_ok=True)
    return app.App()


@GUI
def test_90j_beklenmeyen_hata_loglanir_ve_devam_eder(monkeypatch, tmp_path, caplog):
    a = _app_kur(monkeypatch, tmp_path)
    (tmp_path / "ses" / "s1.toml").write_text("x = 1\n", encoding="utf-8")

    def _patla(_yol):
        raise RuntimeError("adam-90j test-patlaması")

    monkeypatch.setattr(app, "load_session_compressed", _patla)
    # aday-90d lever: caplog-handler'ı doğrudan bağla (finally-remove)
    lg = logging.getLogger("pdfchat")
    eski_seviye = lg.level
    lg.addHandler(caplog.handler)
    caplog.handler.setLevel(logging.INFO)
    try:
        hist, sid = a._load_startup_pdf_histories([str(tmp_path / "yok.pdf")])
        assert hist is None and sid is None  # fırlatmaz — (None, None)
        assert any("aday-90j: startup-geçmiş-yüklemesi beklenmeyen hata" in r.getMessage()
                   for r in caplog.records)
    finally:
        lg.removeHandler(caplog.handler)
        lg.setLevel(eski_seviye)
    a.destroy()
