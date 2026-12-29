"""aday-90n: UI-kilit-bloklaması + TPM-görünürlük + on_retry-duran-kararı.

DIŞ-ANALİZ-12 (#5, #6) küçük-yamalar:
- _on_map_reduce_toggle: eski acquire("pdf") UI-callback'te meşgul kilitte
  5s donduruyordu → try_acquire; False-setlemesi kilitsiz güvenli (safe-
  default), meşgulde ayrı durum-metni.
- _update_token_label: acquire→try_acquire_ctx×2 (UI 5s DONMAZ; history-
  meşgul→etiketi-koru; pdf-meşgul→1500ms sessiz yeniden-dene); token-
  önbelleği (aynı metin-uzunluğu → estimate_tokens TEK SEFER); TPM-bütçesi
  Groq'ta etikette GÖRÜNÜR ("TPM bütçesi: N/dk").
- call_api: on_retry parametresi taşınır-ama-tetiklenmez (duran-karar:
  otomatik-retry yok, maliyet-özdeş) — docstring-belgesi.
"""
import logging
import pathlib
import time

import pytest

from pdfchat_ui_text import METINLER

app = pytest.importorskip("pdf_chat_app_v44")  # src PYTHONPATH ile gelir

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src"
       / "pdf_chat_app_v44.py").read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


def _kilidi_retry_ile_tut(ad, alindi, kaldirma):
    while True:
        try:
            with app.lock_mgr.acquire(ad):
                alindi.set()
                kaldirma.wait(timeout=15)
                return
        except RuntimeError:
            continue


# ════════════════ pinler ════════════════

def test_90n_pinleri():
    # toggle: acquire-BEKLEME-cümlesi-gitti; try_acquire+iki-dalı
    assert 'with lock_mgr.acquire("pdf"):\n            self._map_reduce_mode = False' not in SRC
    assert SRC.count("aday-90n (DIŞ-ANALİZ-12 #6): UI-callback kilit BEKLEMEZ") == 1
    assert METINLER["map_reduce_arkaplan"]["tr"] == '⚠ Map-reduce kapalı (arkaplan işlemi sürüyor)'
    # token-label: try_acquire_ctx×2 + önbellek + TPM-metni
    assert SRC.count('with lock_mgr.try_acquire_ctx("history") as alindi:') == 1
    assert SRC.count('with lock_mgr.try_acquire_ctx("pdf") as pdf_alindi:') == 1
    # önbellek-attrs __dict__ üzerinden (custom __setattr__ skeleton-güvenli)
    assert SRC.count('_oz["_token_lbl_key"] = len(_pdf_metin)') == 1
    # TPM metni sözlükten gelir (9b2e293); v44 yalnız biçimlendirir
    assert METINLER["token_tpm_eki"]["tr"] == " | TPM bütçesi: {limit}/dk"
    assert "token_tpm_eki" in SRC
    # call_api-belgesi
    assert SRC.count("on_retry parametresi çağrı-yerlerinden") == 1
    assert SRC.count("ölü-parametre-temizliği ayrı-adayda-değerlendirilir") == 1


# ════════════════ GUI ════════════════

def _app_kur(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, "_async_preload_system_data", lambda self: None)
    monkeypatch.setattr(app.App, "_startup_load", lambda self: None)
    monkeypatch.setattr(app.App, "_preload_lemmatizer", lambda self: None)
    monkeypatch.setattr(type(app.CONFIG), "SESSION_DIR",
                        property(lambda self: str(tmp_path / "ses")))
    (tmp_path / "ses").mkdir(exist_ok=True)
    return app.App()


@GUI
def test_90n_toggle_kilit_mesgulken_donmaz(monkeypatch, tmp_path):
    import threading
    a = _app_kur(monkeypatch, tmp_path)
    kaldirma = threading.Event()
    kilit_alindi = threading.Event()

    def _tut():
        _kilidi_retry_ile_tut("pdf", kilit_alindi, kaldirma)

    t = threading.Thread(target=_tut, daemon=True)
    t.start()
    assert kilit_alindi.wait(timeout=30)
    durumlar: list[tuple[str, str]] = []
    monkeypatch.setattr(a, "_set_status", lambda k, m: durumlar.append((k, m)))
    try:
        bas = time.monotonic()
        a._on_map_reduce_toggle()          # eski: 5s beklerdi
        sure = time.monotonic() - bas
        assert sure < 1.0                  # DONMADI
        assert a._map_reduce_mode is False  # safe-default kilitsiz-setlendi
        assert durumlar[-1][1] == "⚠ Map-reduce kapalı (arkaplan işlemi sürüyor)"
    finally:
        kaldirma.set()
        t.join(timeout=5)
    # kilit-açılınca- normal-metin
    a._on_map_reduce_toggle()
    assert durumlar[-1][1] == "⚠ Map-reduce kapalı: tek istek tercihi etkin"
    a.destroy()


@GUI
def test_90n_token_label_kilit_mesgulken_donmaz(monkeypatch, tmp_path):
    import threading
    a = _app_kur(monkeypatch, tmp_path)
    a.provider = "groq"
    a.model_var.set("openai/gpt-oss-20b")
    a.pdf_histories["/k.pdf"] = [{"role": "user", "query_num": 1, "content": "s"}]
    a.history = [{"role": "user", "query_num": 1, "content": "s"}]
    a.active_pdf_path = "/k.pdf"
    a.pdfs["/k.pdf"] = {"text": "merhaba dünya " * 50, "pages": 1}
    monkeypatch.setattr(app, "calc_context_budget",
                        lambda m, p, h: (700, 100, h))
    # history-MEŞGUL → hızlı-return (eski: 5s bekle + RuntimeError)
    kaldirma = threading.Event()
    kilit_alindi = threading.Event()

    def _tut():
        _kilidi_retry_ile_tut("history", kilit_alindi, kaldirma)

    t = threading.Thread(target=_tut, daemon=True)
    t.start()
    assert kilit_alindi.wait(timeout=30)
    try:
        eski_etiket = a.token_lbl.cget("text")
        bas = time.monotonic()
        a._update_token_label()
        assert time.monotonic() - bas < 1.0
        assert a.token_lbl.cget("text") == eski_etiket  # etiketi-koru
    finally:
        kaldirma.set()
        t.join(timeout=5)
    # AÇIK → TPM-metni GÖRÜNÜR + önbellek: 2.çağrı-tokenize-etmez
    cagri = {"n": 0}
    gercek = app.estimate_tokens

    def _say(x):
        cagri["n"] += 1
        return gercek(x)

    monkeypatch.setattr(app, "estimate_tokens", _say)
    a._update_token_label()
    ilk = cagri["n"]
    metin = a.token_lbl.cget("text")
    assert "TPM bütçesi:" in metin and "/dk" in metin
    assert ilk == 1 and ilk > 0
    a._update_token_label()                # aynı-metin-uzunluğu → önbellek
    assert cagri["n"] == ilk               # yeniden-tokenize-YOK
    a.destroy()


@GUI
def test_90n_token_label_pdf_mesgul_kisa_yeniden_dene(monkeypatch, tmp_path):
    import threading
    a = _app_kur(monkeypatch, tmp_path)
    a.provider = "groq"
    a.pdf_histories["/k.pdf"] = [{"role": "user", "query_num": 1, "content": "s"}]
    a.history = [{"role": "user", "query_num": 1, "content": "s"}]
    a.active_pdf_path = "/k.pdf"
    a.pdfs["/k.pdf"] = {"text": "metin", "pages": 1}
    monkeypatch.setattr(app, "calc_context_budget",
                        lambda m, p, h: (700, 100, h))
    planlanan: list = []
    monkeypatch.setattr(a, "after", lambda ms, fn: planlanan.append((ms, fn)))
    kaldirma = threading.Event()
    kilit_alindi = threading.Event()

    def _tut():
        _kilidi_retry_ile_tut("pdf", kilit_alindi, kaldirma)

    t = threading.Thread(target=_tut, daemon=True)
    t.start()
    assert kilit_alindi.wait(timeout=30)
    try:
        bas = time.monotonic()
        a._update_token_label()
        assert time.monotonic() - bas < 1.0    # beklemeye-DÜŞMEDİ
        assert planlanan and planlanan[-1][0] == 1500
    finally:
        kaldirma.set()
        t.join(timeout=5)
    a.destroy()
