"""aday-132: NVIDIA NIM sağlayıcı (OpenAI-uyumlu, integrate.api.nvidia.com/v1).

Canlı kanıt (2026-12-12): anahtar geçerlidir; sohbet modelleri
nvidia/nemotron-3.5-bolt-e4b, minimaxai/minimax-m3.1-flash,
nvidia/nemotron-3.5-lightning-30b-a3b yanıt verir. Güvenlik/gömme
modelleri listede görünür ama sohbet için kullanılamaz — listeye konulmaz.
Davranış-kanıtı: offline fake-session unit (gerçek-ağ YOK)."""
import os
import pathlib
import re

import pytest

import pdf_chat_app_v44 as app

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_132_providers_kaydi():
    pr = app.PROVIDERS["nvidia"]
    assert pr["label"] == "NVIDIA"
    assert pr["placeholder"] == "nvapi-..."
    # Sıra varsayılan sırası: canlı kanıt 2026-12-15 inkling/laguna/kimi
    # katalogda 200 verdi; minimax zaman aşımı, bolt HTTP 400 DEGRADED —
    # ikisi de öne alınmaz, en sonda kalır.
    assert pr["models"] == [
        "thinkingmachines/inkling-2-small",
        "poolside/laguna-xs-2.1",
        "moonshotai/kimi-k3.1-pro",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "minimaxai/minimax-m3.1-flash",
        "nvidia/nemotron-3.5-bolt-e4b",
    ]
    assert "google/gemma-3-4b-it" not in pr["models"]  # canlıda 404 verdi
    assert app.CONFIG.NVIDIA_TIMEOUT_SEC == 90
    assert "nvidia" in app._rate_limit_locks
    assert "nvidia" in app._last_api_call_times
    assert app._KVKK_SAGLAYICI_ETIKET["nvidia"] == "NVIDIA" if hasattr(app, "_KVKK_SAGLAYICI_ETIKET") else True


def test_132_kaynak_pinleri():
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    for a in ("https://integrate.api.nvidia.com/v1/chat/completions",
              "NVIDIA_API_KEY",
              '"nvidia": _check_nvidia_cloud_key',
              "https://integrate.api.nvidia.com/v1/chat/completions",  # aday-152: kimlikli deneme (public /models degil)
              "return call_nvidia(api_key, model, messages, system, max_completion)",
              'elif provider == "nvidia":                        # aday-132',
              'provider in ("groq", "openrouter", "nvidia", "particle")'):
        assert a in s, a
    assert len(re.findall(r'provider not in \("ollama", "openrouter", "nvidia", "particle"\)', s)) == 2
    man = (KOK / "man" / "pdf-chat-nuitka.1").read_text(encoding="utf-8")
    assert "NVIDIA_API_KEY" in man


class _Yanit:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri
        self.kapandi = False

    def json(self):
        if self._veri is None:
            raise ValueError("bozuk gövde")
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


def test_132_call_nvidia_basarili(_cevrimdisi):
    sonuc = app.call_nvidia("nvapi-x", "nvidia/nemotron-3.5-bolt-e4b",
                            [{"role": "user", "content": "selam"}], "SISTEM")
    assert sonuc == "TAMAM"
    g = _cevrimdisi.gorulen
    assert g["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert g["redirect"] is False
    assert g["json"]["max_tokens"] == 4096          # None → 4096-kelepçe
    assert g["json"]["stream"] is False
    assert g["json"]["messages"][0] == {"role": "system", "content": "SISTEM"}
    assert g["headers"]["Authorization"] == "Bearer nvapi-x"


def test_132_call_nvidia_hata_govdesi(_cevrimdisi, monkeypatch):
    oturum = _Oturum(_Yanit(404, {"status": 404, "title": "Not Found",
                                  "detail": "Function not found for account"}))
    monkeypatch.setattr(app, "_get_groq_session", lambda: oturum)
    with pytest.raises(app.APIError) as exc:
        app.call_nvidia("nvapi-x", "google/gemma-3-4b-it",
                        [{"role": "user", "content": "selam"}], "S")
    assert exc.value.code == "MODEL_NOT_FOUND"
    assert app._gecici_saglayici_hatasi(exc.value)


def test_132_call_nvidia_bos_yanit_hatasi(_cevrimdisi, monkeypatch):
    oturum = _Oturum(_Yanit(200, {"choices": [{"message": {"content": ""},
                                              "finish_reason": "stop"}]}))
    monkeypatch.setattr(app, "_get_groq_session", lambda: oturum)
    with pytest.raises(RuntimeError, match="boş yanıt"):
        app.call_nvidia("nvapi-x", "nvidia/nemotron-3.5-bolt-e4b",
                        [{"role": "user", "content": "selam"}], "S")


def test_132_kvkk_kapisi(monkeypatch):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: False)
    with pytest.raises(RuntimeError, match="KVKK"):
        app.call_nvidia("nvapi-x", "nvidia/nemotron-3.5-bolt-e4b",
                        [{"role": "user", "content": "selam"}], "S")


def test_132_zincir_sirasi_nvidia_son(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    monkeypatch.setattr(app, "load_settings", lambda: {"provider_chain": ""}, raising=True)
    assert app._provider_chain_sirasi("groq") == ["groq", "ollama", "openrouter", "nvidia", "particle"]
    monkeypatch.setenv("PDFCHAT_PROVIDER_CHAIN", "nvidia")
    assert app._provider_chain_sirasi("groq") == ["groq", "nvidia", "ollama", "openrouter", "particle"]


def test_132_akis_siz_ozet_yolu(monkeypatch):
    """_call_economic_summary_once NVIDIA dalı: tek POST, choices parse."""
    import requests as _rq

    gorulen = {}

    class _R:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "OZET"},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 1}}

        def close(self):
            pass

    def fake_post(url, headers=None, json=None, timeout=None, allow_redirects=False):
        gorulen.update(url=url, headers=headers, json=json, redirect=allow_redirects)
        return _R()

    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: True)
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda p: None)
    monkeypatch.setattr(app.requests, "post", fake_post)
    metin, neden = app._call_economic_summary_once(
        "nvidia", "nvapi-x", "nvidia/nemotron-3.5-bolt-e4b",
        "soru", "sistem", lambda: False)
    assert (metin, neden) == ("OZET", "stop")
    assert gorulen["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert gorulen["redirect"] is False


def test_151_nvidia_401_jwt_metni_kullaniciya_temiz_gider(_cevrimdisi, monkeypatch):
    """aday-151: NVIDIA 401 gövdesi net anahtar mesajına döner. Ham sağlayıcı
    metni (Invalid JWT serialization...) kullanıcıya ulaşmaz; zincir geçmez."""
    oturum = _Oturum(_Yanit(401, {"status": 401, "title": "Unauthorized",
                                   "detail": "Invalid JWT serialization: Missing dot delimiter(s)"}))
    monkeypatch.setattr(app, "_get_groq_session", lambda: oturum)
    with pytest.raises(app.APIError) as exc:
        app.call_nvidia("nvapi-x", "nvidia/nemotron-3.5-bolt-e4b", [{"role": "user", "content": "selam"}], "S")
    assert exc.value.code == "AUTH_FAILED"
    assert "Invalid JWT" not in str(exc.value) and "Missing dot" not in exc.value.user_message
    assert "anahtarı doğrulanamadı" in exc.value.user_message
    assert not app._gecici_saglayici_hatasi(exc.value)
