"""aday-131: akışsız sağlayıcı zinciri (ücretsiz önce, ağ yoksa çevrimdışı akışı).

Gerçek ağ yok: _call_economic_summary_once sahteyle değişir.
Sıra kuralı: ilk sağlayıcı kullanıcının seçimi; sonra ayar/env zinciri.
Geçici hatada (RetryableAPIError / HTTP 429-5xx) sıradaki denenir.
Kalıcı hatada (401 vb.) ve KVKK-reddinde zincir durur. Anahtarsız atlanır.
"""
import os

import pytest

import pdf_chat_app_v44 as app


def _sahte_once(monkeypatch, davranis):
    """davranis: saglayici -> 'ok' | exception. Çağrılar listeye yazılır."""
    cagrilar = []

    def fake(provider, key, model, message, system, cancelled, **kw):
        cagrilar.append((provider, key, model))
        d = davranis[provider]
        if isinstance(d, Exception):
            raise d
        return (f"yanıt-{provider}", "stop")

    monkeypatch.setattr(app, "_call_economic_summary_once", fake)
    return cagrilar


@pytest.fixture()
def zincir_ortam(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    monkeypatch.setattr(app, "load_settings", lambda: {
        "ollama/provider_chain": "",
    }, raising=True)
    # load_settings dict'i: provider_chain + anahtarlar
    ayar = {"provider_chain": "ollama,openrouter",
            "ollama_key": "ollama-anahtari", "openrouter_key": "or-anahtari",
            "groq_key": "groq-anahtari"}
    monkeypatch.setattr(app, "load_settings", lambda: dict(ayar), raising=True)
    return ayar


def test_sira_ilk_saglayici_once_tekrarsiz(zincir_ortam):
    assert app._provider_chain_sirasi("groq") == ["groq", "ollama", "openrouter", "nvidia", "particle"]
    assert app._provider_chain_sirasi("cohere") == ["cohere", "ollama", "openrouter", "groq", "nvidia", "particle"]


def test_gecici_hatada_siradakine_gecer(monkeypatch, zincir_ortam):
    cagrilar = _sahte_once(monkeypatch, {
        "groq": app.RetryableAPIError("limit", 429, 10),
        "ollama": "ok",
        "openrouter": "ok",
    })
    metin, neden, saglayici = app._call_economic_summary_chained(
        "groq", "k-girdi", "m-girdi", "soru", "sistem", lambda: False)
    assert (metin, neden, saglayici) == ("yanıt-ollama", "stop", "ollama")
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    # ilk deneme girdi anahtarı/modeli; aynı sağlayıcıda ilk model,
    # sonra yedek kendi ilk modeli + kendi anahtarı
    assert cagrilar[0][1:] == ("k-girdi", "m-girdi")
    assert cagrilar[1][1:] == ("k-girdi", app.PROVIDERS["groq"]["models"][0])
    assert cagrilar[2][1] == "ollama-anahtari"
    assert cagrilar[2][2] == app.PROVIDERS["ollama"]["models"][0]


def test_http_5xx_gecici_sayilir(monkeypatch, zincir_ortam):
    cagrilar = _sahte_once(monkeypatch, {
        "groq": RuntimeError("Sağlayıcı HTTP 503"),
        "ollama": "ok",
        "openrouter": "ok",
    })
    _, _, saglayici = app._call_economic_summary_chained(
        "groq", "k", "m", "soru", "sistem", lambda: False)
    assert saglayici == "ollama"


def test_kalici_401_zinciri_durdurur(monkeypatch, zincir_ortam):
    cagrilar = _sahte_once(monkeypatch, {
        "groq": RuntimeError("Sağlayıcı HTTP 401"),
        "ollama": "ok",
        "openrouter": "ok",
    })
    with pytest.raises(RuntimeError, match="401"):
        app._call_economic_summary_chained("groq", "k", "m", "soru", "sistem", lambda: False)
    assert [c[0] for c in cagrilar] == ["groq"]


def test_kvkk_reddi_zinciri_durdurur(monkeypatch, zincir_ortam):
    cagrilar = _sahte_once(monkeypatch, {
        "groq": RuntimeError("KVKK dış-aktarım onayı verilmedi; istek gönderilmedi."),
        "ollama": "ok",
        "openrouter": "ok",
    })
    degisiklik = []
    with pytest.raises(RuntimeError, match="KVKK"):
        app._call_economic_summary_chained(
            "groq", "k", "m", "soru", "sistem", lambda: False,
            on_provider_change=degisiklik.append)
    assert [c[0] for c in cagrilar] == ["groq"] and degisiklik == []


def test_anahtarsiz_atlanir_hepsi_geciciyse_son_hata(monkeypatch, zincir_ortam):
    zincir_ortam["ollama_key"] = ""
    zincir_ortam["openrouter_key"] = ""
    cagrilar = _sahte_once(monkeypatch, {
        "groq": app.RetryableAPIError("zaman aşımı", 0, 5),
    })
    with pytest.raises(app.RetryableAPIError):
        app._call_economic_summary_chained("groq", "k", "m", "soru", "sistem", lambda: False)
    assert [c[0] for c in cagrilar] == ["groq", "groq"]


def test_iptal_zinciri_durdurur(monkeypatch, zincir_ortam):
    dur = [False]

    def fake(provider, key, model, message, system, cancelled, **kw):
        dur[0] = True
        raise app.RetryableAPIError("limit", 429, 10)

    monkeypatch.setattr(app, "_call_economic_summary_once", fake)
    with pytest.raises(RuntimeError, match="İptal"):
        app._call_economic_summary_chained("groq", "k", "m", "soru", "sistem", lambda: dur[0])


def test_env_sirasi_ayarlari_ezer(monkeypatch):
    monkeypatch.setenv("PDFCHAT_PROVIDER_CHAIN", "openrouter,ollama")
    monkeypatch.setattr(app, "load_settings", lambda: {"provider_chain": "groq"}, raising=True)
    assert app._provider_chain_sirasi("cohere") == ["cohere", "openrouter", "ollama", "groq", "nvidia", "particle"]
