"""zincir-bozuk-model: bozuk model/erişim hatası zincirde sıradakine geçer.

Canlı kanıt 2026-12-15: Bolt HTTP 400 DEGRADED; Groq metinlerinde
model yok ve koşul onayı; Ollama HTTP 402 kredi yok. Zincir bunlarda
durursa kullanıcı yanıt alamaz. Kimlik, KVKK ve iptal durur.
Gerçek ağ yok: `call_api` ve oturum sahteyle değişir.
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


@pytest.mark.parametrize("hata", [
    app.APIError("x", code="MODEL_NOT_FOUND"),
    app.APIError("x", code="MODEL_TERMS_REQUIRED"),
    app.APIError("x", code="CREDIT_REQUIRED"),
    RuntimeError("Function id 'x': DEGRADED function cannot be invoked"),
])
def test_bozuk_model_siradaki_saglayiciya_gecer(monkeypatch, zincir_ortam, hata):
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": hata, "ollama": "ok", "openrouter": "ok", "nvidia": "ok"})
    assert app._call_api_chained("groq", "k", "m", [], "s") == "ok"
    # aynı sağlayıcının sağlıklı ilk modeli, sonra sıradaki sağlayıcı
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    assert cagrilar[1][1:] == ("k", app.PROVIDERS["groq"]["models"][0])


def test_kayitli_model_ilk_modelse_ayni_saglayici_atlanir(monkeypatch, zincir_ortam):
    ilk = app.PROVIDERS["groq"]["models"][0]
    cagrilar = _sahte_call_api(monkeypatch, {
        "groq": app.APIError("x", code="MODEL_NOT_FOUND"),
        "ollama": "ok", "openrouter": "ok", "nvidia": "ok"})
    assert app._call_api_chained("groq", "k", ilk, [], "s") == "ok"
    assert cagrilar[0][2] == ilk
    # Kayıtlı zaten ilk model ise yedek ilk farklı modeldir (ikinci).
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    assert cagrilar[1][2] == app.PROVIDERS["groq"]["models"][1]


class _Yanit:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri

    def json(self):
        return self._veri

    def close(self):
        pass


def _kur(monkeypatch, yanit):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: True)
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda p: None)
    monkeypatch.setattr(app, "_run_qa_request_guard", lambda: None)
    session = type("S", (), {"post": lambda self, *a, **kw: yanit})()
    monkeypatch.setattr(app, "_get_groq_session", lambda: session)


def test_openai_402_kredi_kodu(monkeypatch):
    _kur(monkeypatch, _Yanit(402, {"detail": "credit"}))
    with pytest.raises(app.APIError) as exc:
        app.call_nvidia("k", "m", [], "s")
    assert exc.value.code == "CREDIT_REQUIRED"
    assert app._gecici_saglayici_hatasi(exc.value)


def test_openai_404_model_kodu(monkeypatch):
    _kur(monkeypatch, _Yanit(404, {"detail": "model"}))
    with pytest.raises(app.APIError) as exc:
        app.call_openrouter("k", "m", [], "s")
    assert exc.value.code == "MODEL_NOT_FOUND"
    assert app._gecici_saglayici_hatasi(exc.value)


class _OzetYaniti:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri

    def json(self):
        return self._veri

    def close(self):
        pass


def test_ozet_yolu_nvidia_degraded_govdesini_korur(monkeypatch):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: True)
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda p: None)
    degerler = iter([
        _OzetYaniti(400, {"detail": "Function id 'x': DEGRADED function cannot be invoked"}),
        _OzetYaniti(200, {"choices": [{"message": {"content": "ozet"}, "finish_reason": "stop"}], "usage": {}}),
    ])
    monkeypatch.setattr(app.requests, "post", lambda *a, **kw: next(degerler))
    with pytest.raises(RuntimeError, match="DEGRADED") as exc:
        app._call_economic_summary_once(
            "nvidia", "k", "nvidia/nemotron-3.5-bolt-e4b", "soru", "sistem", lambda: False)
    assert app._gecici_saglayici_hatasi(exc.value)
    metin, neden = app._call_economic_summary_once(
        "nvidia", "k", "m", "soru", "sistem", lambda: False)
    assert (metin, neden) == ("ozet", "stop")


def test_ozet_degraded_siradaki_saglayiciya_gecer(monkeypatch, zincir_ortam):
    cagrilar = []

    def fake_once(provider, key, model, message, system, cancelled, **kw):
        cagrilar.append(provider)
        if provider == "nvidia":
            raise RuntimeError("Function id 'x': DEGRADED function cannot be invoked")
        return ("ozet", "stop")

    metin, neden, sag = app._call_economic_summary_chained(
        "nvidia", "k", "m", "soru", "sistem", lambda: False, once_fn=fake_once)
    assert (metin, sag) == ("ozet", "ollama")
    assert cagrilar == ["nvidia", "nvidia", "ollama"]
