"""Particle AI saglayicisi (OpenAI-uyumlu, https://api.particle.ai/v1).

Canli kanit (2026-12-27): /v1/models Bearer pai- anahtariyla 200 doner;
gecersiz anahtar 401. Sohbet ucu OpenAI-uyumlu /chat/completions'tir.
Davranis-kaniti: cevrimdisi fake-session unit (gercek ag YOK)."""

import pathlib

import pytest

import pdf_chat_app_v44 as app

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_particle_providers_kaydi():
    pr = app.PROVIDERS["particle"]
    assert pr["label"] == "Particle"
    assert pr["placeholder"] == "pai-..."
    assert pr["models"][0] == "particle-1"
    assert "z-ai/glm-5.3-flash" in pr["models"]
    assert app.CONFIG.PARTICLE_TIMEOUT_SEC == 90
    assert "particle" in app._rate_limit_locks
    assert "particle" in app._last_api_call_times
    assert app.App._KVKK_SAGLAYICI_ETIKET["particle"] == "Particle"


def test_particle_zincirde_son_sira(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    monkeypatch.setattr(app, "load_settings", lambda: {"provider_chain": ""}, raising=True)
    assert app._provider_chain_sirasi("groq")[-1] == "particle"


def test_particle_call_api_yonlendirir(monkeypatch):
    gorulen = {}

    def fake_call_particle(api_key, model, messages, system, max_completion=None):
        gorulen.update(api_key=api_key, model=model, messages=messages,
                       system=system, max_completion=max_completion)
        return "TAMAM"

    monkeypatch.setattr(app, "call_particle", fake_call_particle)
    sonuc = app.call_api("particle", "pai-x", "particle-1",
                         [{"role": "user", "content": "selam"}], "SISTEM", 128)
    assert sonuc == "TAMAM"
    assert gorulen == {"api_key": "pai-x", "model": "particle-1",
                       "messages": [{"role": "user", "content": "selam"}],
                       "system": "SISTEM", "max_completion": 128}


class _Yanit:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri
        self.kapandi = False

    def json(self):
        if self._veri is None:
            raise ValueError("bozuk govde")
        return self._veri

    def close(self):
        self.kapandi = True


class _Oturum:
    def __init__(self, yanit):
        self._yanit = yanit
        self.gorulen = None

    def post(self, url, headers=None, json=None, timeout=None, allow_redirects=False):
        self.gorulen = {"url": url, "headers": headers, "json": json,
                        "timeout": timeout, "redirect": allow_redirects}
        return self._yanit


@pytest.fixture()
def _cevrimdisi(monkeypatch):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: True)
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda p: None)
    monkeypatch.setattr(app, "_run_qa_request_guard", lambda: None)
    oturum = _Oturum(_Yanit(200, {"choices": [{"message": {"content": "TAMAM"},
                                              "finish_reason": "stop"}],
                                   "usage": {"prompt_tokens": 5,
                                             "completion_tokens": 2}}))
    monkeypatch.setattr(app, "_get_groq_session", lambda: oturum)
    return oturum


def test_particle_call_basarili(_cevrimdisi):
    sonuc = app.call_particle("pai-x", "particle-1",
                              [{"role": "user", "content": "selam"}], "SISTEM")
    assert sonuc == "TAMAM"
    g = _cevrimdisi.gorulen
    assert g["url"] == "https://api.particle.ai/v1/chat/completions"
    assert g["redirect"] is False
    assert g["json"]["max_tokens"] == 4096
    assert g["json"]["stream"] is False
    assert g["headers"]["Authorization"] == "Bearer pai-x"
    assert g["timeout"] == app.CONFIG.PARTICLE_TIMEOUT_SEC


def test_particle_kvkk_kapisi(monkeypatch):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: False)
    with pytest.raises(RuntimeError, match="KVKK"):
        app.call_particle("pai-x", "particle-1",
                          [{"role": "user", "content": "selam"}], "SISTEM")
