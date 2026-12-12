"""aday-146: boş ya da yalnız boşluk yanıt geçici sayılır.

Canlı kanıt: OpenRouter bir kez boş yanıt verdi; aynı soruya sonra
doğru yanıt verdi. Boş yanıt kalıcı hata sayılırsa zincir durur.
Gerçek ağ yok: `call_api` sahteyle değişir.
"""
import pytest

import pdf_chat_app_v44 as app


@pytest.fixture()
def zincir_ortam(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    ayar = {"provider_chain": "ollama,openrouter",
            "ollama_key": "ollama-anahtari", "openrouter_key": "or-anahtari",
            "groq_key": "groq-anahtari", "nvidia_key": "nv-anahtari"}
    monkeypatch.setattr(app, "load_settings", lambda: dict(ayar), raising=True)
    return ayar


def _sahte_call_api(monkeypatch, davranis):
    cagrilar = []

    def fake(provider, key, model, messages, system, max_completion=None, on_retry=None):
        cagrilar.append((provider, key, model))
        d = davranis[provider]
        if isinstance(d, Exception):
            raise d
        return d

    monkeypatch.setattr(app, "call_api", fake)
    return cagrilar


def test_bos_yanit_siradaki_saglayiciya_gecer(monkeypatch, zincir_ortam):
    cagrilar = _sahte_call_api(monkeypatch, {
        "openrouter": RuntimeError("openrouter boş yanıt döndürdü"),
        "groq": "Ankara", "ollama": "Ankara", "nvidia": "Ankara",
    })
    sonuc = app._call_api_chained("openrouter", "k-girdi", "m-girdi", [], "s")
    assert sonuc == "Ankara"
    assert [c[0] for c in cagrilar] == ["openrouter", "ollama"]


def test_yalniz_bosluk_yanit_siradaki_saglayiciya_gecer(monkeypatch, zincir_ortam):
    def fake(provider, key, model, messages, system, max_completion=None, on_retry=None):
        return "   " if provider == "groq" else "Ankara"

    monkeypatch.setattr(app, "call_api", fake)
    sonuc = app._call_api_chained("groq", "k", "m", [], "s")
    assert sonuc == "Ankara"


def test_bos_yanit_kurali_tablosu():
    assert app._gecici_saglayici_hatasi(RuntimeError("openrouter boş yanıt döndürdü"))
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı boş yanıt döndürdü"))
    assert app._gecici_saglayici_hatasi(RuntimeError("Cohere API boş content döndürdü"))
    assert app._gecici_saglayici_hatasi(RuntimeError("API boş choices döndürdü: {}"))
    assert app._gecici_saglayici_hatasi(RuntimeError("API boş yanıt döndürdü"))
    assert not app._gecici_saglayici_hatasi(RuntimeError("KVKK dış-aktarım onayı verilmedi"))


def test_kalici_hata_yine_zinciri_durdurur(monkeypatch, zincir_ortam):
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": RuntimeError("Sağlayıcı HTTP 401"),
        "ollama": "ok", "openrouter": "ok", "nvidia": "ok",
    })
    with pytest.raises(RuntimeError, match="401"):
        app._call_api_chained("groq", "k", "m", [], "s")
    assert [c[0] for c in cagrilar] == ["groq"]
