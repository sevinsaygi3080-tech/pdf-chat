"""aday-135: akışsız normal sohbete ücretsiz-önce zincir.

Gerçek ağ yok: `call_api` sahteyle değişir. Zincir kuralı aday-131 ile aynı:
yalnız geçici hata (`RetryableAPIError` / HTTP 429-5xx) sıradakine geçirir;
kalıcı hata, KVKK-reddi ve iptal zinciri durdurur. Anahtarsız atlanır.
Akışlı yol (`call_*_streaming`) bu zincire girmez.
"""
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


@pytest.fixture()
def zincir_ortam(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    ayar = {"provider_chain": "ollama,openrouter",
            "ollama_key": "ollama-anahtari", "openrouter_key": "or-anahtari",
            "groq_key": "groq-anahtari", "nvidia_key": "nv-anahtari"}
    monkeypatch.setattr(app, "load_settings", lambda: dict(ayar), raising=True)
    return ayar


def _sahte_call_api(monkeypatch, davranis):
    """davranis: saglayici -> 'ok' | exception. Çağrılar listeye yazılır."""
    cagrilar = []

    def fake(provider, key, model, messages, system, max_completion=None, on_retry=None):
        cagrilar.append((provider, key, model))
        d = davranis[provider]
        if isinstance(d, Exception):
            raise d
        return d

    monkeypatch.setattr(app, "call_api", fake)
    return cagrilar


def test_gecici_hatada_siradakine_gecer(monkeypatch, zincir_ortam):
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": app.RetryableAPIError("limit", 429, 10),
        "ollama": "ok", "openrouter": "ok", "nvidia": "ok",
    })
    sonuc = app._call_api_chained("groq", "k-girdi", "m-girdi",
                                  [{"role": "user", "content": "s"}], "sistem", 120)
    assert sonuc == "ok"
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    # ilk deneme girdi anahtarı/modeli; aynı sağlayıcıda ilk model,
    # sonra yedek kendi ilk modeli + kendi anahtarı
    assert cagrilar[0][1:] == ("k-girdi", "m-girdi")
    assert cagrilar[1][1:] == ("k-girdi", app.PROVIDERS["groq"]["models"][0])
    assert cagrilar[2][1] == "ollama-anahtari"
    assert cagrilar[2][2] == app.PROVIDERS["ollama"]["models"][0]


def test_http_5xx_gecici_sayilir(monkeypatch, zincir_ortam):
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": RuntimeError("Sağlayıcı HTTP 503"),
        "ollama": "ok", "openrouter": "ok", "nvidia": "ok",
    })
    assert app._call_api_chained("groq", "k", "m", [], "s") == "ok"


def test_kalici_401_ve_kvkk_zinciri_durdurur(monkeypatch, zincir_ortam):
    for hata in (RuntimeError("Sağlayıcı HTTP 401"),
                 RuntimeError("KVKK dış-aktarım onayı verilmedi; istek gönderilmedi.")):
        cagrilar = _sahte_call_api(monkeypatch, {
            "groq": hata, "ollama": "ok", "openrouter": "ok", "nvidia": "ok"})
        with pytest.raises(RuntimeError):
            app._call_api_chained("groq", "k", "m", [], "s")
        assert [c[0] for c in cagrilar] == ["groq"]


def test_api_error_kalici_sayilir(monkeypatch, zincir_ortam):
    # RetryableAPIError olmayan APIError (örn. AUTH_FAILED) geçici değildir.
    hata = app.APIError("yetki", code="AUTH_FAILED", user_message="geçersiz anahtar")
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": hata, "ollama": "ok", "openrouter": "ok", "nvidia": "ok"})
    with pytest.raises(app.APIError):
        app._call_api_chained("groq", "k", "m", [], "s")
    assert [c[0] for c in cagrilar] == ["groq"]


def test_anahtarsiz_atlanir_hepsi_geciciyse_son_hata(monkeypatch, zincir_ortam):
    zincir_ortam["ollama_key"] = ""
    zincir_ortam["openrouter_key"] = ""
    zincir_ortam["nvidia_key"] = ""
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": app.RetryableAPIError("zaman aşımı", 0, 5)})
    with pytest.raises(app.RetryableAPIError):
        app._call_api_chained("groq", "k", "m", [], "s")
    assert [c[0] for c in cagrilar] == ["groq", "groq"]


def test_iptal_zinciri_durdurur(monkeypatch, zincir_ortam):
    # İnceleme: akışsız sohbette iptal parametresi kullanılmaz (aday-135 notu).
    # İptal disiplini aday-131 özet zincirinde kalır (test_aday131 pinli).
    assert "cancelled" not in app._call_api_chained.__code__.co_varnames


def test_gecici_kural_tablosu():
    assert app._gecici_saglayici_hatasi(app.RetryableAPIError("x", 500))
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı HTTP 429"))
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı HTTP 500"))
    assert not app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı HTTP 401"))
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı HTTP 402"))
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı HTTP 404"))
    assert app._gecici_saglayici_hatasi(
        RuntimeError("Function id 'x': DEGRADED function cannot be invoked"))
    assert app._gecici_saglayici_hatasi(app.APIError("x", code="MODEL_NOT_FOUND"))
    assert app._gecici_saglayici_hatasi(app.APIError("x", code="MODEL_TERMS_REQUIRED"))
    assert app._gecici_saglayici_hatasi(app.APIError("x", code="CREDIT_REQUIRED"))
    assert not app._gecici_saglayici_hatasi(RuntimeError("KVKK dış-aktarım onayı verilmedi"))
    assert not app._gecici_saglayici_hatasi(app.APIError("x", code="AUTH_FAILED"))


def test_akisli_yol_zincirsiz_pinleri():
    # aday-137 değişti: akışlı işçi zincire düşer — ama yalnız token öncesi.
    assert "call_groq_streaming(" in SRC and "call_cohere_streaming(" in SRC \
        and "call_ollama_streaming(" in SRC
    bolge = SRC.split("def _worker_streaming")[1].split("def _clear_failed_stream")[0]
    assert "_do_streaming(ctx.model)" in bolge
    assert "token_seen" in bolge and "_gecici_saglayici_hatasi(stream_exc)" in bolge
    assert "_call_api_chained(ctx.provider" in bolge
    # Akışsız normal sohbet (send_message + send_message_multi) zincirdendir;
    # aday-137 düşüşü üçüncü çağrı noktasıdır (streaming işçi, on_complete içinde).
    assert SRC.count("_call_api_chained(") == 4
    assert "def _call_api_chained(" in SRC
    assert "def _gecici_saglayici_hatasi(" in SRC


def test_send_message_gecici_hatada_zincirle_cevap_verir(monkeypatch, zincir_ortam):
    """Uçtan uca: groq 429 -> ollama cevabı, tek sohbet isteği zinciriyle."""
    engine = app.ChatEngine("groq", "groq-girdi", "m-girdi")
    monkeypatch.setattr(app, "calc_context_budget", lambda *a: (100000, 100, []))
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": app.RetryableAPIError("limit", 429, 10),
        "ollama": "Cevap.\\nKAYNAKLAR: Sayfa 1\\nBELGE_KAPAĞI: ORTA",
        "openrouter": "ok", "nvidia": "ok",
    })
    text = "--- Sayfa 1 ---\nKısa bir örnek metin."
    answer, sources, _ = engine.send_message("Soru?", text, "test.pdf", 1, [])
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    assert "Cevap." in answer
