import tomllib

import pytest

import pdf_chat_app_v44 as app


@pytest.fixture
def consent_config(monkeypatch, tmp_path):
    cfg = app.sys_cfg
    monkeypatch.setattr(cfg, "_data", dict(cfg._data))
    monkeypatch.setattr(cfg, "_file_path", str(tmp_path / "config.toml"))
    monkeypatch.setattr(cfg, "_dirty", False)
    cfg.set("gizlilik.yalniz_yerel", True)
    cfg.set("gizlilik.izinli_belge_saglayici_hashleri", [])
    monkeypatch.setattr(app, "_test_ortami", lambda: False)
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", None)
    with app._DOCUMENT_CHAT_CONSENTS_LOCK:
        app._DOCUMENT_CHAT_CONSENTS.clear()
    yield cfg
    with app._DOCUMENT_CHAT_CONSENTS_LOCK:
        app._DOCUMENT_CHAT_CONSENTS.clear()


def test_local_only_default_config_and_legacy_environment_precedence(monkeypatch):
    cfg = app.sys_cfg
    monkeypatch.setattr(cfg, "_data", {})
    monkeypatch.delenv("PDFCHAT_YEREL_SENARYO", raising=False)
    monkeypatch.delenv("PDFCHAT_GIZLILIK_YALNIZ_YEREL", raising=False)
    assert cfg.get("gizlilik.yalniz_yerel") is True
    assert app._yalniz_yerel_etkin() is True

    cfg._data["gizlilik.yalniz_yerel"] = False
    assert app._yalniz_yerel_etkin() is False
    monkeypatch.setenv("PDFCHAT_GIZLILIK_YALNIZ_YEREL", "1")
    assert app._yalniz_yerel_etkin() is False
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    assert app._yalniz_yerel_etkin() is True
    monkeypatch.setenv("PDFCHAT_GIZLILIK_YALNIZ_YEREL", "0")
    assert app._yalniz_yerel_etkin() is True
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "0")
    assert app._yalniz_yerel_etkin() is False
    monkeypatch.delenv("PDFCHAT_YEREL_SENARYO")
    monkeypatch.setenv("PDFCHAT_GIZLILIK_YALNIZ_YEREL", "1")
    assert app._yalniz_yerel_etkin() is False


def test_allow_chat_is_scoped_to_chat_and_document(consent_config, monkeypatch):
    documents = (("sha256-document", "report.pdf"),)
    calls = []

    def consent(provider, requested_documents, chat_id):
        calls.append((provider, requested_documents, chat_id))
        return "allow_chat"

    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI", consent)
    assert app._dis_aktarim_onayi_iste("groq", documents, "chat-a") is True
    assert app._dis_aktarim_onayi_iste("groq", documents, "chat-a") is True
    assert len(calls) == 1
    assert app._dis_aktarim_onayi_iste("cohere", documents, "chat-a") is True
    assert len(calls) == 2
    assert calls[-1][0] == "cohere"
    assert app._dis_aktarim_onayi_iste("groq", documents, "chat-b") is True
    assert len(calls) == 3


def test_remember_document_persists_provider_scoped_hash(consent_config, monkeypatch):
    documents = (("sha256-document", "report.pdf"),)
    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI",
                        lambda *_args: "remember_document")

    assert app._dis_aktarim_onayi_iste("groq", documents, "chat-a") is True
    with open(consent_config._file_path, "rb") as stream:
        saved = tomllib.load(stream)
    assert saved["gizlilik"]["yalniz_yerel"] is True
    assert saved["gizlilik"]["izinli_belge_saglayici_hashleri"] == [
        "groq:sha256-document"
    ]

    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI",
                        lambda *_args: pytest.fail("remembered document prompted again"))
    assert app._dis_aktarim_onayi_iste("groq", documents, "chat-b") is True

    provider_prompts = []
    monkeypatch.setattr(
        app, "_DIS_AKTARIM_ONAYI",
        lambda provider, *_args: (provider_prompts.append(provider) or "cancel"),
    )
    assert app._dis_aktarim_onayi_iste("cohere", documents, "chat-b") is False
    assert provider_prompts == ["cohere"]


def test_cancel_blocks_request_before_network(consent_config, monkeypatch):
    requests = []

    def unexpected_request(*args, **kwargs):
        requests.append((args, kwargs))
        raise AssertionError("cancelled document text reached the provider")

    monkeypatch.setattr(app, "_DIS_AKTARIM_ONAYI",
                        lambda *_args: "cancel")
    monkeypatch.setattr(app.requests, "post", unexpected_request)

    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        app._call_economic_summary_once(
            "groq", "test-key", "test-model", "question", "document context",
            lambda: False,
            privacy_documents=(("sha256-document", "report.pdf"),),
            chat_id="chat-a",
        )
    assert requests == []


def test_document_send_fails_closed_without_ui_consent_even_in_tests(
    consent_config, monkeypatch
):
    monkeypatch.setattr(app, "_test_ortami", lambda: True)
    assert app._dis_aktarim_onayi_iste(
        "groq", (("sha256-document", "report.pdf"),), "chat-a"
    ) is False
