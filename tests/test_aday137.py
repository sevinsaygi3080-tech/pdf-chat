"""aday-137: akışlı sohbette ilk kelime öncesi geçici hatada akışsız zincire düşüş.

Kural: _do_streaming hiç token akıtmadan (token_seen=False, stream_finished=
False) ve iptal yokken geçici hata verirse _call_api_chained denenir; cevap
on_complete'e gider. Token akmışsa, akış bitmişse, iptal varsa ya da hata
kalıcıysa (KVKK, HTTP 401) düşüş OLMAZ — hata dış except'e gider.

Gerçek Tk/ağ yok: _worker_streaming düz fake App nesnesiyle koşulur;
call_*_streaming ve call_api sahteyle değişir.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


@pytest.fixture()
def ortam(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    ayar = {"provider_chain": "ollama,openrouter",
            "ollama_key": "ollama-anahtari", "openrouter_key": "or-anahtari",
            "groq_key": "groq-anahtari", "nvidia_key": "nv-anahtari"}
    monkeypatch.setattr(app, "load_settings", lambda: dict(ayar), raising=True)
    monkeypatch.setattr(app, "_yalniz_yerel_aktif", lambda: False)
    monkeypatch.setattr(app, "calc_context_budget", lambda *a: (100000, 100, []))
    tamaml = []
    monkeypatch.setattr(app, "iscten_after", lambda w, ms, fn, *a, **k: fn(*a, **k))
    monkeypatch.setattr(app, "lock_mgr", SimpleNamespace(
        acquire=lambda *a, **k: __import__("contextlib").nullcontext(),
        release=lambda *a, **k: None))
    monkeypatch.setattr(app, "messagebox",
                        SimpleNamespace(showerror=lambda *a, **k: tamaml.append(("hata", a))))
    return {"call_api": [], "tamam": tamaml}


def _ctx():
    out = SimpleNamespace(x=1)
    return SimpleNamespace(
        api_key="groq-girdi", user_text="soru?", history_snapshot=[],
        pdf_txt="--- Sayfa 1 ---\nKısa bir örnek metin.", pdf_name="test.pdf",
        pages=1, model="m-girdi", provider="groq", active_at_send="test.pdf",
        cancelled_ref=[False], librarian_fetched_text=None, librarian_plan=None,
        enhanced_prompt=None, intent_toml=None, intent_toml_source="regex",
        preproc_pdf_context=None, preproc_pdf_pages=0, preproc_pdf_size=0.0,
        qa_record=None, qa_meta=None,
        outer_bubble=SimpleNamespace(destroy=lambda: None),
        text_widget=SimpleNamespace()), out


def _sahte_app():
    obj = SimpleNamespace()
    obj._shutting_down = False
    obj._local_preprocessor = None
    obj._preproc_timeout = 1
    obj._settings = {}
    obj.pdf_histories = {"test.pdf": []}
    obj.history = []
    obj._response_counter = 0
    obj.msg_area = SimpleNamespace(_msg_widgets=set(), _streaming_active=True)
    obj._all_visible_messages = []
    obj._streaming_text_widgets = []
    obj.send_btn = SimpleNamespace(configure=lambda **k: None)
    obj._set_status = lambda *a, **k: None
    obj._update_streaming_ui = staticmethod(lambda *a, **k: None)
    obj._streaming_finalize_scroll = lambda *a, **k: None
    obj._add_msg = lambda *a, **k: None
    obj._update_token_label = lambda: None
    obj._qa_indexes_snapshot = lambda *a, **k: (None, None, lambda *a, **k: None)
    obj._qa_identity_for_snapshot = lambda *a, **k: ""
    obj._maybe_add_ai_msg = lambda *a, **k: None
    obj._deliver_offline_answer = lambda *a, **k: None
    obj._clear_failed_stream = lambda ctx: None
    obj._pdf_sistem_promptu = lambda *a, **k: None
    obj.update_idletasks = lambda: None
    return obj


def _kos(monkeypatch, davranis, ortam):
    def fake_stream(api_key, model, messages, system, on_token=None,
                    on_complete=None, max_completion=None, cancelled_ref=None, **kw):
        d = davranis
        if isinstance(d, tuple) and d and d[0] == "token_then_raise":
            on_token(d[1])
            raise d[2]
        if isinstance(d, Exception):
            raise d
        on_token("metin")
        on_complete("Cevap.\\nKAYNAKLAR: Sayfa 1\\nBELGE_KAPAĞI: ORTA")
    monkeypatch.setattr(app, "call_groq_streaming", fake_stream)
    monkeypatch.setattr(app, "call_cohere_streaming", fake_stream)
    cagrilar = []

    def fake_call_api(provider, key, model, messages, system,
                      max_completion=None, on_retry=None):
        cagrilar.append((provider, key, model))
        if provider == "groq":
            raise app.RetryableAPIError("limit", 429, 10)
        return "Zincir cevabı.\\nKAYNAKLAR: Sayfa 1\\nBELGE_KAPAĞI: ORTA"
    monkeypatch.setattr(app, "call_api", fake_call_api)
    sahte = _sahte_app()
    ctx, _ = _ctx()
    app.App._worker_streaming(sahte, ctx)
    return cagrilar


def test_ilk_kelime_oncesi_gecici_hatada_zincire_duser(monkeypatch, ortam):
    cagrilar = _kos(monkeypatch, app.RetryableAPIError("limit", 429, 10), ortam)
    assert [c[0] for c in cagrilar] == ["groq", "groq", "ollama"]
    assert cagrilar[0][1:] == ("groq-girdi", "m-girdi")
    assert cagrilar[1][1:] == ("groq-girdi", app.PROVIDERS["groq"]["models"][0])
    assert cagrilar[2][1] == "ollama-anahtari"


def test_token_aktiktan_sonra_zincire_dusmez(monkeypatch, ortam):
    cagrilar = _kos(monkeypatch,
                    ("token_then_raise", "kelime",
                     app.RetryableAPIError("limit", 429, 10)), ortam)
    assert cagrilar == []


def test_kalici_http_401_zincire_dusmez(monkeypatch, ortam):
    cagrilar = _kos(monkeypatch, RuntimeError("Sağlayıcı HTTP 401"), ortam)
    assert cagrilar == []


def test_kvkk_reddi_zincire_dusmez(monkeypatch, ortam):
    cagrilar = _kos(
        monkeypatch,
        RuntimeError("KVKK dış-aktarım onayı verilmedi; istek gönderilmedi."),
        ortam)
    assert cagrilar == []


def test_basari_halikanin_zinciri_cagirmaz(monkeypatch, ortam):
    cagrilar = _kos(monkeypatch, "ok", ortam)
    assert cagrilar == []


def test_kaynak_pini():
    bolge = SRC.split("def _worker_streaming")[1].split("def _clear_failed_stream")[0]
    assert "token_seen = False" in bolge
    assert "if token:" in bolge and "token_seen = True" in bolge
    assert "aday-137" in bolge
    assert "token_seen or stream_finished" in bolge
    assert "_call_api_chained(ctx.provider, ctx.api_key, ctx.model" in bolge
    assert "on_complete(_call_api_chained(" in bolge
    # Düşüş dalında iç kapsam tekrarı yok; QA yerelleri dış finally'de temizlenir.
    dusus = bolge.split("except Exception as stream_exc:")[1].split("finally:")[0]
    assert "_QA_SCOPE_LOCAL.active" not in dusus
    assert "_QA_REQUEST_GUARD_LOCAL.active" not in dusus
