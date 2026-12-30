"""Regresyon testleri: Groq stream hata yolu, bağlantı kapanışı, Türkçe
küçük harf eşleşmesi ve Groq model/limit tablosu senkronu.

Ana uygulama (pdf_chat_app_v44.py) çok ağır bağımlılıklar yüklediği için bu
testler dosyayı import etmez; ilgili fonksiyonları AST ile çıkarıp izole
bir ad uzayında çalıştırır (aday 12: dış inceleme dosyasından uyarlanmıştır).

Uyarlamalar (aday 12):
- Skorlama testleri uygulama-bağımsızdır: hem fonksiyon-içi ``from
  merged_auxiliary_modules import tr_lower_saf`` hem çıplak-global biçimde
  geçer (sahte modül sys.modules'a enjekte edilir).
- Model-listesi testi, PROVIDERS['groq']['models'] ↔ GROQ_MODEL_LIMITS
  senkron değişkenini denetler; kapatılmış modellerin listeden çıkarılması
  gibi ürün kararlarını dayatmaz (bilgi notu tasarımı test_groq_budget ile
  sabitlidir).

Çalıştırma:
    PDFCHAT_SRC=/yol/pdf_chat_app_v44.py \
    PDFCHAT_MERGED=/yol/merged_auxiliary_modules.py \
    python -m pytest tests/test_regression_stream_tr.py -v
"""
import ast
import json
import os
import re
import sys
import types
from typing import Callable

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.environ.get("PDFCHAT_SRC", os.path.join(ROOT, "src", "pdf_chat_app_v44.py"))
MERGED = os.environ.get("PDFCHAT_MERGED", os.path.join(ROOT, "src", "merged_auxiliary_modules.py"))


def _load(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _extract_function(path, name):
    src = _load(path)
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
    raise LookupError(f"{name} bulunamadı: {path}")


class RetryableAPIError(Exception):
    """Gerçek sınıfın yerine geçen, aynı ada sahip stub. Testler ad üzerinden kontrol eder."""

    def __init__(self, message, status_code=None, retry_after=None):
        super().__init__(message)
        self.status_code = status_code


class _Log:
    def debug(self, *a, **k):
        pass

    def warning(self, *a, **k):
        pass


class _ExceptionManager:
    @staticmethod
    def handle(e, ctx, notify_user=False):
        pass


class _FakeResp:
    """requests.Response benzeri: iter_lines ve close. Kapatılınca okuma hata verir."""

    def __init__(self, lines):
        self._lines = lines
        self.closed = False

    def iter_lines(self):
        for line in self._lines:
            if self.closed:
                raise RuntimeError("read from closed response")
            yield line

    def close(self):
        self.closed = True


@pytest.fixture(scope="module")
def consume_stream():
    code = _extract_function(SRC, "_consume_groq_stream")
    ns = dict(
        json=json, re=re, Callable=Callable,
        RetryableAPIError=RetryableAPIError,
        ExceptionManager=_ExceptionManager, log=_Log(),
        _parse_groq_stream_line=lambda line: None,
        # aday-90o: consume-artık-düşen-satır-telemetrisi-helper'ını çağırır
        # (izole-ns için gerçek holder+helper kopyası verilir; log-stub sessiz)
        _GROQ_STREAM_DUSUK={"value": 0},
        _STREAM_STATE=types.SimpleNamespace(finish_reason=None),
    )

    def _log_groq_dusuk():
        ns["_GROQ_STREAM_DUSUK"]["value"] = 0

    def _set_last_finish_reason(reason):
        if reason:
            ns["_STREAM_STATE"].finish_reason = reason

    ns["_log_groq_dusuk"] = _log_groq_dusuk
    ns["_set_last_finish_reason"] = _set_last_finish_reason
    import requests  # fonksiyon imzası requests.Response kullanıyor
    ns["requests"] = requests
    exec(code, ns)
    return ns["_consume_groq_stream"]


PRETTY_TPM_BODY = (
    b'{\n'
    b'  "error": {\n'
    b'    "message": "Request too large for model. Limit 30000, Requested 93139",\n'
    b'    "type": "tokens"\n'
    b'  }\n'
    b'}'
).split(b"\n")


def test_multiline_tpm_error_body_is_retryable(consume_stream):
    """Çok satırlı JSON TPM hatası 429 retry olarak algılanmalı (aday 11)."""
    resp = _FakeResp(PRETTY_TPM_BODY)
    with pytest.raises(RetryableAPIError) as info:
        consume_stream(resp, lambda t: None, None)
    assert "TPM" in str(info.value)
    assert info.value.status_code == 429


def test_non_json_body_is_retryable_not_jsondecode(consume_stream):
    """JSON olmayan 200 gövdesi JSONDecodeError değil RetryableAPIError olmalı (aday 11)."""
    resp = _FakeResp([b"<html>502 Bad Gateway</html>"])
    with pytest.raises(RetryableAPIError):
        consume_stream(resp, lambda t: None, None)


def test_non_dict_error_field_is_stringified(consume_stream):
    """Aday 12: {'error': 'düz-metin'} gövdesi AttributeError değil RetryableAPIError olmalı."""
    resp = _FakeResp(['{"error": "model erişimi kapalı"}'.encode("utf-8")])
    with pytest.raises(RetryableAPIError) as info:
        consume_stream(resp, lambda t: None, None)
    assert "model erişimi kapalı" in str(info.value)


def test_json_list_body_is_retryable(consume_stream):
    """Aday 11: dict olmayan JSON (ör. liste) sessiz boş dönüş değil RetryableAPIError olmalı."""
    resp = _FakeResp([b'["yanlis","bicim"]'])
    with pytest.raises(RetryableAPIError):
        consume_stream(resp, lambda t: None, None)


def test_response_closed_when_callback_raises(consume_stream):
    """on_token istisna fırlatırsa response yine de kapanmalı (aday 11 sızıntı)."""
    sse = [b'data: {"x":1}', b'data: {"x":2}', b'data: [DONE]']
    resp = _FakeResp(sse)

    def boom(_token):
        raise ValueError("ui callback hatası")

    # _parse_groq_stream_line her satırda bir delta üretsin
    consume_stream.__globals__["_parse_groq_stream_line"] = lambda line: "t"
    try:
        with pytest.raises(ValueError):
            consume_stream(resp, boom, None)
    finally:
        consume_stream.__globals__["_parse_groq_stream_line"] = lambda line: None
    assert resp.closed is True


def test_response_closed_on_normal_completion(consume_stream):
    """Normal bitişte de kapanmalı (mevcut davranışın korunduğunu doğrular)."""
    sse = [b'data: {"x":1}', b'data: [DONE]']
    resp = _FakeResp(sse)
    consume_stream.__globals__["_parse_groq_stream_line"] = lambda line: "t"
    try:
        tokens, cancelled = consume_stream(resp, lambda t: None, None)
    finally:
        consume_stream.__globals__["_parse_groq_stream_line"] = lambda line: None
    assert cancelled is False and tokens == ["t"]
    assert resp.closed is True


def test_done_olmadan_biten_akis_interrupted_olur(consume_stream):
    ns = consume_stream.__globals__
    ns["_STREAM_STATE"].finish_reason = None
    ns["_parse_groq_stream_line"] = lambda line: "t"
    try:
        tokens, cancelled = consume_stream(_FakeResp([b'data: {"x":1}']),
                                           lambda t: None, None)
    finally:
        ns["_parse_groq_stream_line"] = lambda line: None
    assert cancelled is False and tokens == ["t"]
    assert ns["_STREAM_STATE"].finish_reason == "interrupted"


def test_akis_ortasinda_hata_olayi_yukseltilir(consume_stream):
    hata = b'data: {"error":{"message":"akis koptu"}}'
    with pytest.raises(RetryableAPIError) as info:
        consume_stream(_FakeResp([hata]), lambda t: None, None)
    assert "Akış hatası" in str(info.value)


# ---------------------------------------------------------------- Türkçe harf

def _load_tr_lower_saf():
    code = _extract_function(MERGED, "tr_lower_saf")
    ns = {}
    exec(code, ns)
    return ns["tr_lower_saf"]


def test_tr_lower_saf_maps_dotless_i():
    """Yardımcı fonksiyonun kendisi doğru: I→ı, İ→i."""
    f = _load_tr_lower_saf()
    assert f("IRAK") == "ırak"
    assert f("İSTANBUL") == "istanbul"


@pytest.fixture()
def tr_lower_saf_ortami(monkeypatch):
    """Skorlama fonksiyonu izole ad uzayında çalışır; fonksiyon-içi
    'from merged_auxiliary_modules import tr_lower_saf' satırı, gerçek modül
    path'te yoksa bile çalışsın diye sahte modül enjekte edilir (aday 12:
    uygulama-bağımsızlık — çıplak-global biçim de aynı testte geçer)."""
    sahte = types.ModuleType("merged_auxiliary_modules")
    sahte.tr_lower_saf = _load_tr_lower_saf()
    monkeypatch.setitem(sys.modules, "merged_auxiliary_modules", sahte)
    return sahte.tr_lower_saf


def test_chunk_scoring_matches_turkish_uppercase(tr_lower_saf_ortami):
    """Bulgu 3: sorgu 'Irak' → anahtar 'ırak'; metindeki 'IRAK' de eşleşmeli."""
    code = _extract_function(SRC, "_score_chunk_relevance")
    ns = {"tr_lower_saf": tr_lower_saf_ortami}
    exec(code, ns)
    score = ns["_score_chunk_relevance"]

    class FakeSelf:
        def _extract_keywords(self, query):
            # Gerçek _extract_keywords 'Irak' için tr_lower ile 'ırak' üretir.
            return ["ırak"], {"ırak"}

    chunk = {"text": "IRAK SAVAŞI. Bu bölümde IRAK ve çevresi anlatılır."}
    assert score(FakeSelf(), "Irak", chunk) == 4.0  # iki geçiş × 2 (exact)


def test_chunk_scoring_matches_dotted_capital_i(tr_lower_saf_ortami):
    """Bulgu 3: 'İstanbul' metinde, 'istanbul' anahtarıyla eşleşmeli."""
    code = _extract_function(SRC, "_score_chunk_relevance")
    ns = {"tr_lower_saf": tr_lower_saf_ortami}
    exec(code, ns)

    class FakeSelf:
        def _extract_keywords(self, query):
            return ["istanbul"], {"istanbul"}

    chunk = {"text": "İstanbul'da bir gün. İSTANBUL."}
    assert ns["_score_chunk_relevance"](FakeSelf(), "istanbul", chunk) == 4.0


# ------------------------------------------------- Groq model/limit senkronu

def _ast_annassign_value(tree, hedef_ad):
    """AnnAssign <ad>: T = <değer> düğümünün değer AST'sini döndürür."""
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == hedef_ad:
            return node.value
    raise LookupError(f"{hedef_ad} bulunamadı")


def _dict_elema(dik_dugum, anahtar):
    """ast.Dict düğümünde anahtarın DEĞER DÜĞÜMÜNÜ döndürür (literal_eval'siz —
    kardeş değerler subscript gibi sabit-olmayan ifadeler içerebilir)."""
    for k, v in zip(dik_dugum.keys, dik_dugum.values):
        if isinstance(k, ast.Constant) and k.value == anahtar:
            return v
    raise LookupError(f"anahtar bulunamadı: {anahtar}")


def test_groq_models_and_limit_table_stay_in_sync():
    """Aday 12: PROVIDERS['groq']['models'] ⊆ GROQ_MODEL_LIMITS — liste ile
    token-bütçe tablosu kaymasın. Kapatılmış modeller bilgi notuyla listede
    kalabilir; bu tasarım test_groq_budget.py ile sabitlidir (ürün kararı
    test edilemez, TUTARLILIK test edilir)."""
    tree = ast.parse(_load(SRC))
    groq = _dict_elema(_ast_annassign_value(tree, "PROVIDERS"), "groq")
    models = ast.literal_eval(_dict_elema(groq, "models"))
    assert models, "PROVIDERS['groq']['models'] boş/çözülemedi"
    limits = ast.literal_eval(_ast_annassign_value(tree, "GROQ_MODEL_LIMITS"))
    assert limits, "GROQ_MODEL_LIMITS boş/çözülemedi"
    listede_olmayan = set(models) - set(limits)
    assert not listede_olmayan, f"Limit tablosunda olmayan modeller: {listede_olmayan}"
