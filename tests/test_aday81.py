"""aday-81: ExceptionManager + hata-tipleri pdfchat_errors'e taşındı (m8,
konservatif-kapsam). UINotifier v44'te kalır; UI-kanalı hook ile bağlanır
(davranış birebir). KULLANIM-AĞACI: eski L4950-5104; bağımlılık yalnız
json/tk/log. merged tarafı 0 gerçek-sessiz (aday-66 kapatmış) → wiring yok
(yok-iş-uydurma-yasak); modül paylaşıma hazır.
"""
from pathlib import Path

import logging

import pdfchat_errors as pe
import pdf_chat_app_v44 as v44
import pytest

V44SRC = Path(v44.__file__).read_text(encoding="utf-8")
PESRC = Path(pe.__file__).read_text(encoding="utf-8")


def test_isim_uyumu_v44_ihrakleri_suruyor():
    for ad in ("ExceptionManager", "AppError", "APIError", "RetryableAPIError",
               "NetworkError", "StreamingError", "PDFError", "CacheError"):
        assert getattr(v44, ad) is getattr(pe, ad), ad
    assert '"ExceptionManager",' in V44SRC  # __all__ korunur


def test_tasima_temizligi():
    assert "class ExceptionManager" not in V44SRC
    assert "class UINotifier" in V44SRC  # UI katmanı v44'te kalır
    assert "set_ui_notify_hook(lambda _msg, _level: UINotifier.notify(_msg, _level))" in V44SRC
    # leaf-modül v44'e geri-referans vermez
    assert "pdf_chat_app_v44" not in PESRC


def test_handle_davranisi_korundu():
    # fallback + MRO (aday-66 düzeltmesi): FileNotFoundError → OSError stratejisi
    # aday-67 kuralı: caplog KULLANMA (pdfchat propagate=False). Kanıt 2026-11-14:
    # caplog pytest-9.2.0'da yakalar ama Docker (pytest 8.4.2) yakalamaz →
    # --test Docker koşumunda 2F. Logger'a doğrudan geçici handler bağlanır.
    kayitlar: list[logging.LogRecord] = []

    class _Yakala(logging.Handler):
        def emit(self, kayit: logging.LogRecord) -> None:
            kayitlar.append(kayit)

    lg = logging.getLogger("pdfchat")
    h = _Yakala(level=logging.ERROR)
    lg.addHandler(h)
    try:
        sonuc = pe.ExceptionManager.handle(
            FileNotFoundError("dosya yok"), "test-bağlam", fallback={"ok": 1})
    finally:
        lg.removeHandler(h)
    assert sonuc == {"ok": 1}
    assert any("test-bağlam: dosya yok" in k.getMessage() for k in kayitlar)


def test_ui_hook_apierror_da_cagrilir(monkeypatch):
    alinan = []
    monkeypatch.setattr(pe, "_ui_notify_hook",
                        lambda msg, level: alinan.append((msg, level)))
    pe.ExceptionManager.handle(pe.APIError("apı-patos", code="X"),
                               "bağlam-x", notify_user=None)
    assert len(alinan) == 1
    assert alinan[0][1] == "error"
    assert "bağlam-x" in alinan[0][0]


def test_ui_hook_yoksa_sessiz(monkeypatch):
    monkeypatch.setattr(pe, "_ui_notify_hook", None)
    # TypeError notify-edici-tip: hook yok → sadece log; crash yok
    assert pe.ExceptionManager.handle(TypeError("tp"), "bağlam-y") is None


def test_v44_hook_gercek_kanala_bagli():
    # import-sırasında kurulan kanal: UINotifier'a gider (UI-yoksa log'a düşer)
    assert v44.UINotifier._app is None or hasattr(v44.UINotifier, "_status_method")
    # kanal-tipli çağrı: UINotifier._app None → yalnız log (crash yok)
    pe.ExceptionManager.handle(pe.PDFError("pdf-patos"), "kanal-teni", notify_user=True)
