"""aday-90k: kapanış, indeks-iş-parçağı kilit-meşgulken gelirse temiz-kapanış.

Kullanıcı-logu (2026-11-16, Docker): semantic indeks iş-parçağı 'pdf'
kilitini ~17s tuttu; _on_close→_autosave→_prepare_save_data 5s kilit-
zaman-aşımı → RuntimeError _on_close'dan FIRLADI (eski except-tuple
OSError/KeyError/ValueError'ydu) → destroy() çalışmadı → pencere-zombi;
kullanıcı 3 dk sonra ikinci-kez-kapatmak-zorunda kaldı. aday-90k:
RuntimeError-özel-dalı → kalan-işler-beklenir (≤20s) → kayıt-bir-kez-
yeniden-denir → olmasa-bile KAPANIŞ-devam (destroy-always).
"""
import logging
import pathlib
import threading
import time

import pytest

app = pytest.importorskip("pdf_chat_app_v44")  # src PYTHONPATH ile gelir

SRC = pathlib.Path(app.__file__).read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


def _kilidi_retry_ile_tut(ad, alindi, kaldirma, sure=15):
    while True:
        try:
            with app.lock_mgr.acquire(ad):
                alindi.set()
                kaldirma.wait(timeout=sure)
                return
        except RuntimeError:
            continue


# ════════════════ pinler ════════════════

def test_90k_pinleri():
    # RuntimeError-özel-dalı + yeniden-deneme + kapanış-devam — birer-adet
    assert SRC.count("aday-90k: kapanış-kaydı kilidi-meşgul") == 1
    assert SRC.count("kayıt-yeniden-deniyor") == 1
    assert SRC.count("aday-90k: kapanış-kaydı kilit-açılınca-tamamlandı") == 1
    assert SRC.count(
        "aday-90k: kapanış-kaydı yeniden-denemede-de-başarısız") == 1
    # yeniden-denetim: kalan-işler join_all(≤20s) ile beklenir
    assert "thread_tracker.join_all(timeout=20.0)" in SRC
    # ikinci-denetim-de-tüm-kapanış-türleri-yakalanır (RuntimeError-dahil)
    assert ("except (OSError, KeyError, ValueError, RuntimeError):\n"
            "                log.exception(\n"
            '                    "aday-90k') in SRC
    # eski-davranış-korunur: OSError/KeyError/ValueError-yine-içeride
    assert 'except (OSError, KeyError, ValueError) as e:\n            log.exception("Kapanış kaydı hatası: %s", e)' in SRC


# ════════════════ GUI: gerçek-_on_close-senaryosu ════════════════

def _app_kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, "_async_preload_system_data", lambda self: None)
    monkeypatch.setattr(app.App, "_startup_load", lambda self: None)
    monkeypatch.setattr(app.App, "_preload_lemmatizer", lambda self: None)
    monkeypatch.setattr(type(app.CONFIG), "SESSION_DIR",
                        property(lambda self: str(tmp_path / "ses")))
    monkeypatch.setattr(type(app.CONFIG), "PDF_SESSIONS_DIR",
                        property(lambda self: str(tmp_path / "pses")))
    (tmp_path / "ses").mkdir(exist_ok=True)
    (tmp_path / "pses").mkdir(exist_ok=True)
    return app.App()


@GUI
def test_90k_kilit_mesgulken_kapanis_temiz_tamamlanir(monkeypatch, tmp_path, caplog):
    a = _app_kur(monkeypatch, tmp_path)
    monkeypatch.setattr(app.App, "_save_api_key", lambda self, validate=True: True)
    monkeypatch.setattr(app.App, "_apply_startup_provider_model", lambda self: None)
    yikildi = []
    monkeypatch.setattr(app.App, "destroy", lambda self: yikildi.append(True))

    # _prepare_save_data self.history'yi pdf_histories'e AYAZAR — ikisi-de
    # tohumlanmalı (aksi-halde sync boş-listeyle-ezer → kayıt-yok)
    a.pdf_histories[str(tmp_path / "k.pdf")] = [
        {"role": "user", "query_num": 1, "content": "merhaba"}]
    a.history = [{"role": "user", "query_num": 1, "content": "merhaba"}]
    a.active_pdf_path = str(tmp_path / "k.pdf")

    lg = logging.getLogger("pdfchat")
    eski_seviye = lg.level
    lg.addHandler(caplog.handler)
    caplog.handler.setLevel(logging.INFO)
    # join-all-timeout kısalt (test kilidi-Timer ile-6s'te-bırakıyor;
    # gerçek-logda-semantic ~17s tuttu > 5s kilit-zaman-aşımı)
    monkeypatch.setattr(type(app.CONFIG), "THREAD_JOIN_TIMEOUT_SEC",
                        property(lambda self: 0.5))

    kaldirma = threading.Event()
    kilidi_alindi = threading.Event()

    def _kilidi_tut():
        _kilidi_retry_ile_tut("pdf", kilidi_alindi, kaldirma)

    t = threading.Thread(target=_kilidi_tut, name="sembolik-indeks")
    t.start()
    assert kilidi_alindi.wait(timeout=30)
    # ilk-acquire 5s'te-zaman-aşımına-uğradıktan-SONRA bırak → yeniden-deneme
    # kilit-açılınca-başarılı-olsun (aday-90k'nin-temiz-yolu)
    threading.Timer(6.0, kaldirma.set).start()
    try:
        a._on_close()  # eskiden: RuntimeError→callback-exception→zombi
    finally:
        lg.removeHandler(caplog.handler)
        lg.setLevel(eski_seviye)
    t.join(timeout=5)

    mesajlar = [r.getMessage() for r in caplog.records]
    assert any("aday-90k: kapanış-kaydı kilidi-meşgul" in m for m in mesajlar)
    assert any("kayıt-yeniden-deniyor" in m for m in mesajlar)
    assert any("aday-90k: kapanış-kaydı kilit-açılınca-tamamlandı" in m
               for m in mesajlar)
    # KRİTİK: destroy-ÇAĞRILDI (zombi-yok — kullanıcı-logundaki-hata)
    assert yikildi == [True]
    # veri-kayıp-yok: yeniden-denetim kaydı-gerçekten-yazdı
    oturumlar = list((tmp_path / "ses").glob("*.toml*"))
    assert oturumlar, "kapanış-kaydı yeniden-denemede-oluşmalıydı"


@GUI
def test_90k_kalici_kilit_kapanisi_yine_de_bitirir(monkeypatch, tmp_path, caplog):
    a = _app_kur(monkeypatch, tmp_path)
    monkeypatch.setattr(app.App, "_save_api_key", lambda self, validate=True: True)
    yikildi = []
    monkeypatch.setattr(app.App, "destroy", lambda self: yikildi.append(True))

    # _prepare_save_data self.history'yi pdf_histories'e AYAZAR — ikisi-de
    # tohumlanmalı (aksi-halde sync boş-listeyle-ezer → kayıt-yok)
    a.pdf_histories[str(tmp_path / "k.pdf")] = [
        {"role": "user", "query_num": 1, "content": "merhaba"}]
    a.history = [{"role": "user", "query_num": 1, "content": "merhaba"}]
    a.active_pdf_path = str(tmp_path / "k.pdf")

    lg = logging.getLogger("pdfchat")
    eski_seviye = lg.level
    lg.addHandler(caplog.handler)
    caplog.handler.setLevel(logging.INFO)
    monkeypatch.setattr(type(app.CONFIG), "THREAD_JOIN_TIMEOUT_SEC",
                        property(lambda self: 0.3))

    # kalici-kilit: iş-parçağı-bitmeyecek (uzun-tutuş; daemon)
    kaldirma = threading.Event()
    kilidi_alindi = threading.Event()

    def _sonsuz_tut():
        _kilidi_retry_ile_tut("pdf", kilidi_alindi, kaldirma, sure=30)

    t = threading.Thread(target=_sonsuz_tut, name="takilan-indeks", daemon=True)
    t.start()
    assert kilidi_alindi.wait(timeout=30)
    try:
        a._on_close()
    finally:
        lg.removeHandler(caplog.handler)
        lg.setLevel(eski_seviye)
    kaldirma.set()

    mesajlar = [r.getMessage() for r in caplog.records]
    assert any("aday-90k: kapanış-kaydı kilidi-meşgul" in m for m in mesajlar)
    assert any("aday-90k: kapanış-kaydı yeniden-denemede-de-başarısız" in m
               for m in mesajlar)
    # KRİTİK: kilit-hiç-açılmadı-yine-de-destroy (pencere-asla-zombi-kalmaz)
    assert yikildi == [True]
    a.destroy = lambda: None  # çift-destroy-koruması (gerçek-destroy-yoktu)
