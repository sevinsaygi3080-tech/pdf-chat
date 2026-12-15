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
    assert [c[0] for c in cagrilar] == ["openrouter", "openrouter", "ollama"]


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
    assert app._gecici_saglayici_hatasi(RuntimeError("Sağlayıcı geçersiz yanıt döndürdü"))
    assert app._gecici_saglayici_hatasi(RuntimeError("ollama boş yanıt döndürdü"))
    assert not app._gecici_saglayici_hatasi(RuntimeError("KVKK dış-aktarım onayı verilmedi"))


def test_ollama_native_bos_icerik_ham_json_donmez():
    for veri in ({}, {"message": {}}, {"message": {"content": ""}},
                 {"message": {"content": "   "}}, {"message": None}):
        with pytest.raises(RuntimeError, match="boş yanıt"):
            app._parse_ollama_native_response(veri)
    assert app._parse_ollama_native_response(
        {"message": {"content": "cevap"}}) == "cevap"


def test_ollama_openai_bos_icerik_gecici():
    with pytest.raises(RuntimeError, match="geçersiz yanıt") as e:
        app._parse_ollama_openai_response(
            {"choices": [{"message": {"content": None}}]})
    assert app._gecici_saglayici_hatasi(e.value)
    assert app._parse_ollama_openai_response(
        {"choices": [{"message": {"content": "   "}}]}) == "   "


def test_ozet_bos_length_ayni_saglayicida_kalir(zincir_ortam):
    cagrilar = []

    def fake_once(provider, key, model, message, system, cancelled, **kw):
        cagrilar.append(provider)
        if provider == "groq":
            return "", "length"
        return "Ankara", "stop"

    metin, neden, sag = app._call_economic_summary_chained(
        "groq", "k", "m", "soru", "sistem", lambda: False, once_fn=fake_once)
    assert (metin, neden, sag) == ("", "length", "groq")
    assert cagrilar == ["groq"]


def test_ozet_bos_yanit_siradaki_saglayiciya_gecer(zincir_ortam):
    def fake_once(provider, key, model, message, system, cancelled, **kw):
        return ("   ", "stop") if provider == "groq" else ("Ankara", "stop")

    metin, neden, sag = app._call_economic_summary_chained(
        "groq", "k", "m", "soru", "sistem", lambda: False, once_fn=fake_once)
    assert (metin, sag) == ("Ankara", "ollama")


def test_ozet_zincir_belge_baglamini_her_halkaya_tasir(zincir_ortam):
    cagrilar = []

    def fake_once(provider, key, model, message, system, cancelled, **kw):
        cagrilar.append((provider, kw.get("privacy_documents"), kw.get("chat_id")))
        return ("   ", "stop") if provider == "groq" else ("Ankara", "stop")

    belgeler = (("ozet-hash", "ad.pdf"),)
    chat_id = "/veri/ad.pdf"
    metin, neden, sag = app._call_economic_summary_chained(
        "groq", "k", "m", "soru", "sistem", lambda: False,
        once_fn=fake_once, privacy_documents=belgeler, chat_id=chat_id)
    assert (metin, sag) == ("Ankara", "ollama")
    assert cagrilar == [("groq", belgeler, chat_id), ("groq", belgeler, chat_id), ("ollama", belgeler, chat_id)]


def test_kalici_hata_yine_zinciri_durdurur(monkeypatch, zincir_ortam):
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": RuntimeError("Sağlayıcı HTTP 401"),
        "ollama": "ok", "openrouter": "ok", "nvidia": "ok",
    })
    with pytest.raises(RuntimeError, match="401"):
        app._call_api_chained("groq", "k", "m", [], "s")
    assert [c[0] for c in cagrilar] == ["groq"]
