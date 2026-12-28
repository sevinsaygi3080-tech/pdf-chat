"""aday-109: OpenRouter sağlayıcı (kullanıcı-istemi: "ollama artık
kullanılamıyorsa onun yerine openrouter deneyelim", 2026-11-18).
OpenRouter = OpenAI-uyumlu ağ geçidi (https://openrouter.ai/api/v1;
kaynaklar 2026-11): ':free' sonekli modeller ücretsiz katman;
'openrouter/free' yönlendiricisi kullanılabilir ücretsiz modeli seçer.
Ollama KALDIRILMADI (yerel-ollama hâlâ geçerli yol) — OpenRouter EKLENDİ.
Davranış-kanıtı: offline fake-session unit (gerçek-ağ YOK)."""
import pathlib
import re

import pytest

import pdf_chat_app_v44 as app

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_109_providers_kaydi():
    pr = app.PROVIDERS["openrouter"]
    assert pr["label"] == "OpenRouter"
    assert pr["placeholder"] == "sk-or-v1-..."
    assert "openrouter/free" in pr["models"]
    assert any(m.endswith(":free") for m in pr["models"])
    assert app.CONFIG.OPENROUTER_TIMEOUT_SEC == 90
    assert "openrouter" in app._rate_limit_locks
    assert "openrouter" in app._last_api_call_times


def test_109_kaynak_pinleri():
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    for a in ("https://openrouter.ai/api/v1/chat/completions",
              "OPENROUTER_API_KEY",
              '"openrouter": _check_openrouter_cloud_key',
              'https://openrouter.ai/api/v1/auth/key',  # aday-152: kimlikli anahtar ucu (public /models degil)
              "return call_openrouter(api_key, model, messages, system, max_completion)",
              "elif provider == \"openrouter\":                    # aday-109",
              'provider in ("groq", "openrouter", "nvidia", "particle")'):
        assert a in s, a
    assert len(re.findall(r'provider not in \("ollama", "openrouter", "nvidia", "particle"\)', s)) == 2
    man = (KOK / "man" / "pdf-chat-nuitka.1").read_text(encoding="utf-8")
    assert "OPENROUTER_API_KEY" in man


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


def test_109_call_openrouter_basarili(_cevrimdisi):
    sonuc = app.call_openrouter("sk-or-v1-x", "openrouter/free",
                                [{"role": "user", "content": "selam"}],
                                "SISTEM")
    assert sonuc == "TAMAM"
    g = _cevrimdisi.gorulen
    assert g["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert g["redirect"] is False
    assert g["json"]["max_tokens"] == 4096          # None → 4096-kelepçe
    assert g["json"]["stream"] is False
    assert g["json"]["messages"][0] == {"role": "system", "content": "SISTEM"}
    assert g["headers"]["Authorization"] == "Bearer sk-or-v1-x"
    assert "HTTP-Referer" in g["headers"] and "X-Title" in g["headers"]


def test_109_call_openrouter_401_mesaj(_cevrimdisi, monkeypatch):
    # aday-151: 401 AUTH_FAILED + net mesaj; ham sağlayıcı metni kullanıcıya gitmez.
    oturum = _Oturum(_Yanit(401, {"error": {"message": "No auth credentials"}}))
    monkeypatch.setattr(app, "_get_groq_session", lambda: oturum)
    with pytest.raises(app.APIError) as exc:
        app.call_openrouter("kotu", "openrouter/free",
                            [{"role": "user", "content": "selam"}], "S")
    assert exc.value.code == "AUTH_FAILED"


def test_109_kvkk_kapisi(monkeypatch):
    monkeypatch.setattr(app, "_dis_aktarim_onayi_iste", lambda p, d=None, c=None: False)
    with pytest.raises(RuntimeError, match="KVKK"):
        app.call_openrouter("sk", "openrouter/free",
                            [{"role": "user", "content": "selam"}], "S")
