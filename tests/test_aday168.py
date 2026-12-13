"""aday-168: normal açılış çevrimdışı kalsın.

Token sayacı, cl100k_base blob'u diskte yokken tiktoken.get_encoding'i
çağırmaz (bu çağrı ağdan indirmeye ve bloklamaya yol açar).
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pdf_chat_app_v44 as app
from pdfchat_models import TIKTOKEN_BLOB


def _sifirla(monkeypatch):
    monkeypatch.setattr(app, "_HF_TOKENIZER", None)
    monkeypatch.setattr(app, "_HF_TOKENIZER_CHECKED", False)


def test_blob_yoksa_tiktoken_cagrilmaz(monkeypatch, tmp_path):
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    cagrilar = []

    def fail(*args, **kwargs):
        cagrilar.append(args)
        raise AssertionError("tiktoken ağa çıktı")

    monkeypatch.setitem(sys.modules, "tiktoken", types.SimpleNamespace(get_encoding=fail))
    _sifirla(monkeypatch)
    assert app.estimate_tokens("Türkçe deneme metni") > 0
    assert cagrilar == []


def test_blob_varsa_tiktoken_yuklenir(monkeypatch, tmp_path):
    (tmp_path / TIKTOKEN_BLOB).write_bytes(b"blob")
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))

    class Enc:
        def encode(self, metin):
            return [1, 2, 3]

    monkeypatch.setitem(sys.modules, "tiktoken",
                        types.SimpleNamespace(get_encoding=lambda ad: Enc()))
    _sifirla(monkeypatch)
    assert app.estimate_tokens("Türkçe deneme metni") == 3


def test_kaynakta_guard_get_encoding_oncesinde():
    kaynak = Path(app.__file__).read_text(encoding="utf-8")
    guard = kaynak.index("_tiktoken_blob_var()")
    encoding = kaynak.index('get_encoding("cl100k_base")', guard)
    assert guard < encoding
