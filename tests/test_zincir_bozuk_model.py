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
    assert [c[0] for c in cagrilar] == ["groq", "ollama"]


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
