"""aday-80: m4 (bozuk-200-yanıt → temiz RuntimeError; ham KeyError/TypeError
sızamaz) + m10 (startup-guard uyarıları UI durum-satırına taşınır) + dış-
analist-test-fikirlerinin yerli-halefleri (davranışsal çıkış-kodu ve
worker-propagation testleri; retry_after/__cause__ pinleri).

Analist testleri AST-exec ile ayrı-namespace'te çalıştırıyordu; burada gerçek
modül + monkeypatch kullanılır (sandbox'ımız modülleri doğrudan içe aktarabilir).
"""
import logging
import threading
import types

import pytest
import requests

import merged_auxiliary_modules as ma
import pdf_chat_app_v44 as v44

V44SRC = Path_src = None  # noqa — pinler için kaynak aşağıda okunur
from pathlib import Path as _Path
V44SRC = _Path(v44.__file__).read_text(encoding="utf-8")


class _Yanit:
    def __init__(self, veri, kod=200):
        self.status_code = kod
        self._veri = veri

    def json(self):
        return self._veri

    def close(self):
        pass


class _Cikti(Exception):
    def __init__(self, kod):
        self.kod = kod


# ── m4: bozuk-200-şekilleri ─────────────────────────────────────────
@pytest.mark.parametrize("saglayici,veri", [
    ("ollama", {}),                              # message yok
    ("ollama", {"message": {}}),                 # content yok
    ("ollama", {"message": "düz-metin"}),        # message dict değil
    ("cohere", {"message": {"content": 7}}),     # blok-listesi değil
    ("cohere", {"message": {"content": [3, 4]}}),# bloklar dict değil
    ("groq", {}),                                # choices yok
    ("groq", {"choices": []}),                   # choices boş
    ("groq", {"choices": [{"message": {}}]}),    # content yok
    ("groq", {"choices": ["dizi-değil-dict"]}),  # seçim dict değil
])
def test_bozuk_200_temiz_runtimeerror(monkeypatch, saglayici, veri):
    monkeypatch.setattr(v44.requests, "post", lambda *a, **k: _Yanit(veri))
    monkeypatch.setattr(v44, "_enforce_rate_limit", lambda _p: None)
    if saglayici == "groq":
        monkeypatch.setattr(v44, "_prepare_groq_request",
                            lambda m, msgs, sis, mt: (sis, msgs, 100))
    # Not: content-içeriği boş-dizge'e düşen bozuk-shape'ler mevcut
    # "boş yanıt" dalına gider; ikisi de temiz-RuntimeError'dır (ham
    # KeyError/TypeError DEĞİL — m4'ün amacı bu).
    with pytest.raises(RuntimeError, match="yanıt döndürdü"):
        v44._call_economic_summary_once(
            provider=saglayici, key="anahtar", model="model-x",
            message="soru", system="sistem", cancelled=lambda: False)


def test_saglikli_yanit_hala_gecer(monkeypatch):
    monkeypatch.setattr(v44.requests, "post", lambda *a, **k: _Yanit(
        {"message": {"content": "merhaba dünya"}}))
    monkeypatch.setattr(v44, "_enforce_rate_limit", lambda _p: None)
    yanit, _ = v44._call_economic_summary_once(
        provider="ollama", key="a", model="m", message="s",
        system="sis", cancelled=lambda: False)
    assert yanit == "merhaba dünya"


def test_parse_ollama_sekilsiz_secim():
    assert v44._parse_ollama_openai_response(
        {"choices": [{"message": {"content": "ok"}}]}) == "ok"
    for bozuk in ({"choices": [{}]}, {"choices": ["x"]},
                  {"choices": [{"message": {"content": 5}}]}):
        with pytest.raises(RuntimeError, match="geçersiz yanıt"):
            v44._parse_ollama_openai_response(bozuk)


# ── m10: guard yüzeyi ───────────────────────────────────────────────
def test_guard_yuzeyi_pinleri():
    assert "_STARTUP_GUARD_FAILURES: list[str] = []" in V44SRC
    assert "_STARTUP_GUARD_FAILURES.extend(_failures)" in V44SRC
    satir = "self.after(900, self._startup_guard_uyari)"
    assert V44SRC.count(satir) == 1
    assert "Başlangıç sağlık-kontrolü" in V44SRC
    assert V44SRC.count("_test_disinda_zamanla(self, 500, self._async_preload_system_data)") == 1
    satirlar = [s.strip() for s in V44SRC.splitlines()]
    satir = "_test_disinda_zamanla(self, 500, self._async_preload_system_data)"
    i = satirlar.index(satir)
    assert satirlar[i].startswith("_test_disinda_zamanla(")



# ── analist-fikri-1: davranışsal çıkış-kodu ─────────────────────────
class _Uygulama:
    def __init__(self):
        pass

    def mainloop(self):
        pass


@pytest.mark.parametrize("app_turu,beklenen", [
    ("temiz", 0),
    ("klavye-kesmesi", 0),
    ("cokme", 1),
])
def test_cikis_kodu_davranissal(monkeypatch, app_turu, beklenen):
    class _App:
        def __init__(self):
            pass

        def mainloop(self):
            if app_turu == "klavye-kesmesi":
                raise KeyboardInterrupt
            if app_turu == "cokme":
                raise RuntimeError("kritik-hata")

    monkeypatch.setattr(v44, "App", _App)
    monkeypatch.setattr(v44, "_BACKGROUND_INCOMPLETE_AT_SHUTDOWN", True)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    monkeypatch.setattr(v44.os, "_exit",
                        lambda kod: (_ for _ in ()).throw(_Cikti(kod)))
    with pytest.raises(_Cikti) as yakalanan:
        v44.main()
    assert yakalanan.value.kod == beklenen


# ── analist-fikri-2: worker-hatası çağırana ulaşır ───────────────────
def test_worker_runtimeerror_cagirana_ulasir(monkeypatch):
    # aday-67 kuralı: caplog yerine logger'a geçici handler (pytest-8/9 farkı
    # kanıtlandı 2026-11-14: caplog Docker-pytest-8.4.2'de pdfchat'i yakalamıyor)
    kayitlar: list[logging.LogRecord] = []

    class _Yakala(logging.Handler):
        def emit(self, kayit: logging.LogRecord) -> None:
            kayitlar.append(kayit)

    _lg = logging.getLogger("pdfchat")  # pdfchat.rich_renderer çocuk kayıtları buraya akar
    _h = _Yakala(level=logging.WARNING)
    _lg.addHandler(_h)
    inst = object.__new__(ma.LocalPreprocessor)
    inst._gguf_config = {}

    class _Model:
        def __call__(self, prompt, **kwargs):
            raise RuntimeError("boom-native")

    inst._model = _Model()
    for ad, deger in (("_llm_timeout_count", 0), ("_llm_disabled", False),
                      ("_llm_disable_time", 0.0), ("_llm_reenable_interval", 60.0),
                      ("_llm_warmup_calls", 0), ("_llm_model_preloaded", False),
                      ("_llm_consecutive_success", 0), ("_llm_last_inference_ms", 0.0)):
        monkeypatch.setattr(ma.LocalPreprocessor, ad, deger, raising=False)
    kilit = threading.Lock()
    monkeypatch.setattr(ma.LocalPreprocessor, "_llm_inference_lock", kilit)
    try:
        sonuc = inst._llm_analyze_query("test sorgu", timeout=5.0)
    finally:
        _lg.removeHandler(_h)
    assert sonuc == {}
    mesajlar = [k.getMessage() for k in kayitlar]
    assert any("LLM analiz hatası" in m for m in mesajlar)
    assert any("boom-native" in m for m in mesajlar)
    assert all("sonuç yok" not in m for m in mesajlar)
    assert not kilit.locked(), "kilit işçi-finally'de serbest kalmalı"


# ── analist-fikri-3: retry_after + __cause__ pinleri ────────────────
@pytest.mark.parametrize("agci,gecikme", [
    (requests.exceptions.Timeout("yavaş"), 5),
    (requests.exceptions.ConnectionError("kopuk"), 3),
])
def test_ag_cevirisi_retry_after_ve_neden(monkeypatch, agci, gecikme):
    monkeypatch.setattr(v44.requests, "post",
                        lambda *a, **k: (_ for _ in ()).throw(agci))
    monkeypatch.setattr(v44, "_enforce_rate_limit", lambda _p: None)
    with pytest.raises(v44.RetryableAPIError) as yakalanan:
        v44._call_economic_summary_once(
            provider="ollama", key="a", model="m", message="s",
            system="sis", cancelled=lambda: False)
    assert yakalanan.value.retry_after == gecikme
    assert yakalanan.value.__cause__ is agci
