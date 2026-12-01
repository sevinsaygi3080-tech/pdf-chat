"""aday-90m: Ollama num_ctx ana-yollarda GÖNDERİLİR (DIŞ-ANALİZ-12 #P2-1).

Eski-durum (analiz+doğrulama): akış-yolu OpenAI-uyumlu /v1/chat/completions
ucunda num_ctx YOK; num_ctx parametresi çağrı-yerinden geliyordu ama
payload'a aktarılmıyordu; akışsız [:1] ilk-uçtu → num_ctx'siz-OpenAI-uç;
native-ep (num_ctx'li) kullanım-dışı; _parse_ollama_native_stream_line hiç
çağrılmıyordu (A14 done_reason ölü); uzun-PDF bağlamı sunucu-varsayılanında
(yerelde 2048) kırılıyordu. Yama: ANA-uç native (stream=True +
options.num_ctx/num_predict; parser canlı — prompt_eval/eval logu ile
kırılma-görünürlüğü), OpenAI-ep yedek; _ollama_endpoints native-ÖNCE
(call_ollama [:1] artık num_ctx'li); _ollama_num_ctx_etkili — env
PDFCHAT_OLLAMA_NUM_CTX > param, kelepçe 2048..131072.
"""
import json
import pathlib

import pytest

app = pytest.importorskip("pdf_chat_app_v44")  # src PYTHONPATH ile gelir

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src"
       / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


# ════════════════ pinler ════════════════

def test_90m_pinleri():
    # akış: native-ÖNCE + options.num_ctx/num_predict + OpenAI-yedek
    assert SRC.count("endpoints = [native_ep]") == 1  # TEK-uç (duran-karar)
    assert '"parse": _parse_ollama_native_stream_line,' in SRC
    assert '"num_ctx": _ollama_num_ctx_etkili(num_ctx),' in SRC
    assert '"num_predict": max_completion,' in SRC
    # _ollama_endpoints: native-liste-openai'dan-ÖNCE ([:1] native-tüketir)
    b0 = SRC.index("def _ollama_endpoints")
    b1 = SRC.index("def _log_ollama_api_response")
    govde = SRC[b0:b1]
    assert govde.index("+ \"/api/chat\"") < govde.index("+ \"/v1/chat/completions\"")
    # parser-canlı: def + kullanım (eski-sürümde-count=1 yalnız-def)
    assert SRC.count("_parse_ollama_native_stream_line") >= 2
    # kırılma-görünürlüğü
    assert "prompt_eval=%s eval=%s" in SRC
    # çağrı-yeri: chars→token dönüşümü + bayat-yorum-gitti
    assert "num_ctx=max(2048, min(32768, max_ctx // 4))" in SRC
    assert "OpenAI uyumlu uç noktada num_ctx ayarı gönderilmez" not in SRC
    # helper-tek-def + env-override + kelepçe
    assert SRC.count("def _ollama_num_ctx_etkili") == 1
    assert "PDFCHAT_OLLAMA_NUM_CTX" in SRC
    assert "max(2048, min(131072, deger))" in SRC


def test_90m_num_ctx_etkili(monkeypatch):
    f = app._ollama_num_ctx_etkili
    monkeypatch.delenv("PDFCHAT_OLLAMA_NUM_CTX", raising=False)
    assert f(32768) == 32768          # param-yolu
    assert f(20000) == 20000          # clamp-altı-değil
    assert f(0) == 32768              # geçersiz-param → varsayılan
    assert f(1_000_000) == 131072     # üst-kelepçe
    assert f(500) == 2048             # alt-kelepçe
    monkeypatch.setenv("PDFCHAT_OLLAMA_NUM_CTX", "8192")
    assert f(32768) == 8192           # env-param'i-ezer
    monkeypatch.setenv("PDFCHAT_OLLAMA_NUM_CTX", "bok")
    assert f(32768) == 32768          # geçersiz-env → param-yolu
    monkeypatch.setenv("PDFCHAT_OLLAMA_NUM_CTX", "999999999")
    assert f(32768) == 131072         # env-de-kelepçe


# ════════════════ sahte-ağ: native-ana + openai-yedek ════════════════

class _Yanit:
    def __init__(self, status_code=200, satirlar=(), text=""):
        self.status_code = status_code
        self._satirlar = list(satirlar)
        self.text = text
        self.kapandi = False

    def iter_lines(self, decode_unicode=False):
        return iter(self._satirlar)

    def close(self):
        self.kapandi = True

    def json(self):
        return {}


class _Oturum:
    def __init__(self, url_cevap):
        self.url_cevap = url_cevap   # url-uzantısı → _Yanit
        self.posted = []

    def post(self, url, **kw):
        self.posted.append((url, kw.get("json")))
        for uzanti, yanit in self.url_cevap.items():
            if url.endswith(uzanti):
                return yanit
        raise AssertionError(f"beklenmeyen url: {url}")


def _stream_kos(monkeypatch, oturum, num_ctx=32768):
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda *a, **k: None)
    monkeypatch.setattr(app, "_run_qa_request_guard", lambda: None)
    monkeypatch.setattr(app, "_get_ollama_session", lambda: oturum)
    tokenler: list[str] = []
    tamam: list[str] = []
    app.call_ollama_streaming(
        "anahtar", "test-modeli",
        [{"role": "user", "content": "soru"}],
        "sistem", on_token=tokenler.append,
        on_complete=lambda s: tamam.append(s),
        max_completion=512, num_ctx=num_ctx,
    )
    return tokenler, tamam


def test_90m_ana_yol_native_num_ctx_gonderilir(monkeypatch):
    oturum = _Oturum({"/api/chat": _Yanit(satirlar=[
        b'{"message":{"content":"mer"},"done":false}',
        b'{"message":{"content":"haba"},"done":false}',
        b'{"done":true,"done_reason":"stop","prompt_eval_count":1234,'
        b'"eval_count":56}',
    ])})
    tokenler, tamam = _stream_kos(monkeypatch, oturum, num_ctx=32768)
    # TEK istek: native-uç; OpenAI-uca-gidilmedi
    assert len(oturum.posted) == 1
    url, payload = oturum.posted[0]
    assert url.endswith("/api/chat")
    assert payload["stream"] is True
    assert payload["options"]["num_ctx"] == 32768
    assert payload["options"]["num_predict"] == 512
    assert tokenler == ["mer", "haba"]
    assert tamam == ["merhaba"]      # on_complete TAM-metinle


def test_90m_env_override_akisa_uygulanir(monkeypatch):
    monkeypatch.setenv("PDFCHAT_OLLAMA_NUM_CTX", "8192")
    oturum = _Oturum({"/api/chat": _Yanit(satirlar=[
        b'{"message":{"content":"x"},"done":false}',
        b'{"done":true,"done_reason":"stop"}',
    ])})
    _stream_kos(monkeypatch, oturum, num_ctx=32768)
    assert oturum.posted[0][1]["options"]["num_ctx"] == 8192


def test_90m_native_404_ikinci_endpoint_yasak(monkeypatch):
    # DURAN-KARAR (test_runtime_log_fixes): hata-sonrası İKİNCİ istek YOK.
    # 90m bunu değiştirmez — native-404 → akış-biter (RetryableAPIError),
    # yalnız BİR istek yapılmış olur.
    oturum = _Oturum({"/api/chat": _Yanit(status_code=404, text="yok")})
    with pytest.raises(app.RetryableAPIError):
        _stream_kos(monkeypatch, oturum)
    assert len(oturum.posted) == 1
    assert oturum.posted[0][0].endswith("/api/chat")
    assert oturum.posted[0][1]["options"]["num_ctx"] == 32768


def test_90m_aksiz_call_ollama_native_once(monkeypatch):
    # akışsız-yol: [:1] ARTIK native (num_ctx'li-payload)
    monkeypatch.setattr(app, "_enforce_rate_limit", lambda *a, **k: None)
    monkeypatch.setattr(app, "_run_qa_request_guard", lambda: None)
    posted: list[tuple[str, dict]] = []

    class _JsonYanit:
        status_code = 200
        text = ""
        def json(self):
            return {"message": {"content": "cevap"}, "done": True}
        def close(self):
            pass

    class _OturumJson:
        def post(self, url, **kw):
            posted.append((url, kw.get("json")))
            return _JsonYanit()

    monkeypatch.setattr(app, "_get_ollama_session", lambda: _OturumJson())
    sonuc = app.call_ollama("anahtar", "m", [{"role": "user", "content": "s"}], "sys", 256)
    assert sonuc == "cevap"
    url, payload = posted[0]
    assert url.endswith("/api/chat")            # [:1]-native-seçti
    assert payload["options"]["num_ctx"] == 32768  # num_ctx-GİTTİ
