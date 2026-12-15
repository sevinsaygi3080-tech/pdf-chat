"""aday-152: NVIDIA/OpenRouter anahtar kontrolü public /models kullanmaz.

Canlı kusur: kötü 11-karakter NVIDIA anahtarı GET /models 200 aldığı için
"doğrulandı" görünüyordu. OpenRouter: /api/v1/auth/key. NVIDIA: katalogda
hâlâ listeli modelle kimlikli küçük sohbet denemesi (kötü anahtarla
bilinmeyen model 404 verir — canlı kanıt). Groq/Cohere eski yol korunur.
"""
import pytest

import pdf_chat_app_v44 as app

KATALOG = {"object": "list", "data": [{"id": "nvidia/nemotron-3.5-bolt-e4b"},
                                       {"id": "minimaxai/minimax-m3.1-flash"},
                                       {"id": "nvidia/nemotron-3.5-lightning-30b-a3b"},
                                       {"id": "thinkingmachines/inkling-2-small"},
                                       {"id": "poolside/laguna-xs-2.1"},
                                       {"id": "moonshotai/kimi-k3.1-pro"},
                                       {"id": "baska/model"}]}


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


def _kur(monkeypatch, kaydet, sohbet=None, katalog=None, sohbet_modelleri=None):
    """GET: katalog (NVIDIA) ya da auth/key (OpenRouter) yanıtı; POST: sohbet.
    sohbet_modelleri: {model: _Yanit} — model bazlı POST yanıtı (fallback testi)."""
    def fake_get(url, **kw):
        kaydet.append(("GET", url, kw))
        if "integrate.api.nvidia.com" in url:
            return katalog if katalog is not None else _Yanit(200, KATALOG)
        return sohbet if sohbet is not None else _Yanit(401, {"error": {"message": "User not found.", "code": 401}})

    def fake_post(url, **kw):
        kaydet.append(("POST", url, kw))
        if sohbet_modelleri is not None:
            return sohbet_modelleri[kw["json"]["model"]]
        return sohbet

    monkeypatch.setattr(app.requests, "get", fake_get)
    monkeypatch.setattr(app.requests, "post", fake_post)


def test_152_openrouter_kotu_anahtar_401_err(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri)
    durum, mesaj = app._check_models_cloud_key("openrouter", "sk-or-v1-fake")
    assert durum == "err" and "401" in mesaj
    metod, url, _kw = cagri[0]
    assert metod == "GET" and url == "https://openrouter.ai/api/v1/auth/key"


def test_152_openrouter_gecerli_anahtar_ok(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(200, {"data": {"label": "x", "usage": 0}}))
    durum, _m = app._check_models_cloud_key("openrouter", "sk-or-v1-real")
    assert durum == "ok"
    assert cagri[0][1] == "https://openrouter.ai/api/v1/auth/key"


def test_152_openrouter_public_models_200_ile_karistirilmaz(monkeypatch):
    """Public /models gövdesi gelse bile 'data' sözlüğü yoksa ok olmaz."""
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(200, {"object": "list", "data": [{"id": "x"}]}))
    durum, _m = app._check_models_cloud_key("openrouter", "kotu")
    assert durum == "warn"


def test_152_nvidia_kotu_anahtar_401_jwt_err(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(401, {"status": 401, "title": "Unauthorized",
                                                  "detail": "Invalid JWT serialization: Missing dot delimiter(s)"}))
    durum, mesaj = app._check_models_cloud_key("nvidia", "nv-ana-kisa")
    assert durum == "err" and "401" in mesaj
    assert "Invalid JWT" not in mesaj and "Missing dot" not in mesaj
    assert [c[0] for c in cagri] == ["GET", "POST"]
    assert cagri[0][1] == "https://integrate.api.nvidia.com/v1/models"
    assert "Authorization" not in cagri[0][2].get("headers", {})
    metod, url, kw = cagri[1]
    assert metod == "POST" and url == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert kw["json"]["max_tokens"] == 8
    assert kw["json"]["model"] == "thinkingmachines/inkling-2-small"


def test_152_nvidia_gecerli_anahtar_ok(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}))
    durum, _m = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "ok"


def test_152_nvidia_bos_choices_ok_degildir(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(200, {"choices": []}))
    assert app._check_models_cloud_key("nvidia", "nvapi-x")[0] == "warn"


def test_152_nvidia_bozuk_modelden_calisana_duser(monkeypatch):
    """Canlı kanıt 2026-12-15: inkling ilk sırada 200 verdi; minimax zaman
    aşımı, bolt HTTP 400 DEGRADED verdi. Denetim katalogdaki sıradaki
    modele düşer; çalışan model ok verir. Sıra: inkling > laguna > kimi >
    lightning > minimax > bolt."""
    cagri = []
    _kur(monkeypatch, cagri, sohbet_modelleri={
        "thinkingmachines/inkling-2-small": _Yanit(400, {"status": 400, "title": "Bad Request",
                                                    "detail": "DEGRADED function cannot be invoked"}),
        "poolside/laguna-xs-2.1": _Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}),
        "moonshotai/kimi-k3.1-pro": _Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}),
        "nvidia/nemotron-3.5-lightning-30b-a3b": _Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}),
        "minimaxai/minimax-m3.1-flash": _Yanit(400, {"status": 400, "title": "Bad Request",
                                                    "detail": "DEGRADED function cannot be invoked"}),
        "nvidia/nemotron-3.5-bolt-e4b": _Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}),
    })
    durum, mesaj = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "ok" and "anahtarı geçerli" in mesaj
    post_modelleri = [kw["json"]["model"] for metod, _url, kw in cagri if metod == "POST"]
    assert post_modelleri == ["thinkingmachines/inkling-2-small", "poolside/laguna-xs-2.1"]


def test_152_nvidia_tum_deneme_modelleri_bozuksa_warn(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet_modelleri={
        "thinkingmachines/inkling-2-small": _Yanit(400, {}),
        "poolside/laguna-xs-2.1": _Yanit(400, {}),
        "moonshotai/kimi-k3.1-pro": _Yanit(400, {}),
        "nvidia/nemotron-3.5-bolt-e4b": _Yanit(400, {}),
        "minimaxai/minimax-m3.1-flash": _Yanit(400, {}),
        "nvidia/nemotron-3.5-lightning-30b-a3b": _Yanit(400, {}),
    })
    durum, mesaj = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "warn" and "400" in mesaj
    assert [c[0] for c in cagri] == ["GET", "POST", "POST", "POST", "POST", "POST", "POST"]


def test_152_nvidia_model_katalogda_yoksa_deneme_yok(monkeypatch):
    """Deneme modeli katalogdan kalkmışsa sohbet çağrılmaz; sonuç belirsiz (warn)."""
    cagri = []
    _kur(monkeypatch, cagri, katalog=_Yanit(200, {"object": "list", "data": [{"id": "baska/model"}]}),
         sohbet=_Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}))
    durum, mesaj = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "warn" and "bulunamadı" in mesaj
    assert [c[0] for c in cagri] == ["GET"]


def test_152_nvidia_katalog_hatasi_deneme_yok(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, katalog=_Yanit(500, {}),
         sohbet=_Yanit(200, {"choices": [{"message": {"content": "Selam"}}]}))
    durum, _m = app._check_models_cloud_key("nvidia", "nvapi-x")
    assert durum == "warn"
    assert [c[0] for c in cagri] == ["GET"]


def test_152_groq_eski_yol_korunur(monkeypatch):
    cagri = []
    _kur(monkeypatch, cagri, sohbet=_Yanit(200, {"object": "list", "data": [{"id": "m"}]}))
    durum, _m = app._check_models_cloud_key("groq", "gsk_x")
    assert durum == "ok"
    assert cagri[0][1] == "https://api.groq.com/openai/v1/models"
