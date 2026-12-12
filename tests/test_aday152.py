"""aday-152: NVIDIA/OpenRouter anahtar kontrolü public /models kullanmaz.

Canlı kusur: kötü 11-karakter NVIDIA anahtarı GET /models 200 aldığı için
"doğrulandı" görünüyordu. OpenRouter: /api/v1/auth/key. NVIDIA: küçük
sohbet denemesi. Groq/Cohere eski /models yolu korunur.
"""
import pytest
import requests

import pdf_chat_app_v44 as app


class _Yanit:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri
        self.kapandi = False

    def json(self):
        if self._veri is None:
            raise ValueError("bozuk")
        return self._veri

    def close(self):
        self.kapandi = True


def _kur(monkeypatch, yanit, kaydet):
    def fake_get(url, **kw):
        kaydet.append(("GET", url, kw))
        return yanit
    def fake_post(url, **kw):
        kaydet.append(("POST", url, kw))
        return yanit
    monkeypatch.setattr(app.requests, "get", fake_get)
    monkeypatch.setattr(app.requests, "post", fake_post)


def test_152_openrouter_kotu_anahtar_401_err(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(401, {"error": {"message": "User not found.", "code": 401}}), cagri)
    durum, mesaj = app._check_models_cloud_key("openrouter", "sk-or-v1-fake")
    assert durum == "err" and "401" in mesaj
    metod, url, _kw = cagri[0]
    assert metod == "GET" and url == "https://openrouter.ai/api/v1/auth/key"


def test_152_openrouter_gecerli_anahtar_ok(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(200, {"data": {"label": "x", "usage": 0}}), cagri)
    durum, _m = app._check_models_cloud_key("openrouter", "sk-or-v1-real")
    assert durum == "ok"
    assert cagri[0][1] == "https://openrouter.ai/api/v1/auth/key"


def test_152_openrouter_public_models_200_ile_karistirilmaz(monkeypatch):
    """Public /models 200 gövdesi auth/key'e gelse bile 'data' sözlüğü yoksa ok olmaz."""
    cagri = []
    _kur(monkeypatch, _Yanit(200, {"object": "list", "data": [{"id": "x"}]}), cagri)
    durum, _m = app._check_models_cloud_key("openrouter", "kotu")
    assert durum == "warn"


def test_152_nvidia_kotu_anahtar_401_jwt_err(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(401, {"status": 401, "title": "Unauthorized",
                                    "detail": "Invalid JWT serialization: Missing dot delimiter(s)"}), cagri)
    durum, mesaj = app._check_models_cloud_key("nvidia", "nv-ana-kisa")
    assert durum == "err" and "401" in mesaj
    assert "Invalid JWT" not in mesaj and "Missing dot" not in mesaj
    metod, url, kw = cagri[0]
    assert metod == "POST" and url == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert kw["json"]["max_tokens"] == 8
    assert kw["json"]["model"] == "nvidia/nemotron-3.5-bolt-e4b"


def test_152_nvidia_gecerli_anahtar_ok(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}), cagri)
    durum, _m = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "ok"


def test_152_nvidia_bos_choices_ok_degildir(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(200, {"choices": []}), cagri)
    assert app._check_models_cloud_key("nvidia", "nvapi-x")[0] == "warn"


def test_152_groq_eski_yol_korunur(monkeypatch):
    cagri = []
    _kur(monkeypatch, _Yanit(200, {"object": "list", "data": [{"id": "m"}]}), cagri)
    durum, _m = app._check_models_cloud_key("groq", "gsk_x")
    assert durum == "ok"
    assert cagri[0][1] == "https://api.groq.com/openai/v1/models"
