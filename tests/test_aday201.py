"""aday-201: BM25 k1/b env-ayarlanabilirliği.

Varsayılanlar bm25s/rank_bm25 kütüphane-varsayılanlarıyla aynıdır (k1=1.5, b=0.75);
env verilmeden davranış değişmez. PDFCHAT_BM25_K1 / PDFCHAT_BM25_B.
Üç kurulum noktası da aynı kaynağı (`pdfchat_bm25_compat.bm25_ayarlar`) kullanır.
"""
import ast
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

import merged_auxiliary_modules as aux  # noqa: E402
from pdfchat_bm25_compat import bm25_ayarlar  # noqa: E402

METIN = "kitap ansiklopedi " * 8 + "\f" + "deniz mercan " * 8


class _Lemma:
    def get_stem(self, word):
        return word.lower()


def _v44_fallback_class():
    import pdf_chat_app_v44 as app

    tree = ast.parse(Path(app.__file__).read_text(encoding="utf-8"))
    branch = next(n for n in tree.body if isinstance(n, ast.If)
                  and isinstance(n.test, ast.Name) and n.test.id == "BM25S_PATCH_AVAILABLE")
    cls = next(n for n in branch.orelse if isinstance(n, ast.ClassDef) and n.name == "BM25PageIndex")
    namespace = dict(vars(app))
    exec(compile(ast.Module(body=[cls], type_ignores=[]), app.__file__, "exec"), namespace)
    return namespace["BM25PageIndex"]


def test_varsayilanlar_kutuphane_varsayilanlariyla_ayni(monkeypatch):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    assert bm25_ayarlar() == (1.5, 0.75)


def test_env_ustune_yazma(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BM25_K1", "1.8")
    monkeypatch.setenv("PDFCHAT_BM25_B", "0.4")
    assert bm25_ayarlar() == (1.8, 0.4)


def test_bozuk_env_degere_duser(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BM25_K1", "saçma")
    monkeypatch.setenv("PDFCHAT_BM25_B", "")
    assert bm25_ayarlar() == (1.5, 0.75)


@pytest.mark.parametrize("k1,b", [(None, None), ("1.8", "0.4")])
def test_bm25s_ana_yolu_env_ayarini_uygular(monkeypatch, k1, b):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    if k1 is not None:
        monkeypatch.setenv("PDFCHAT_BM25_K1", k1)
        monkeypatch.setenv("PDFCHAT_BM25_B", b)
    idx = aux.BM25PageIndexFast(_Lemma())
    idx.build(METIN)
    assert idx._engine == "bm25s"
    beklenen = (float(k1), float(b)) if k1 is not None else (1.5, 0.75)
    assert (idx._bm25.k1, idx._bm25.b) == beklenen
    assert idx.get_top_chunks("kitap", 1)


@pytest.mark.parametrize("k1,b", [(None, None), ("1.8", "0.4")])
def test_merged_rank_bm25_fallbacki_env_ayarini_uygular(monkeypatch, k1, b):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    if k1 is not None:
        monkeypatch.setenv("PDFCHAT_BM25_K1", k1)
        monkeypatch.setenv("PDFCHAT_BM25_B", b)
    monkeypatch.setattr(aux, "BM25S_AVAILABLE", False)
    idx = aux.BM25PageIndexFast(_Lemma())
    idx.build(METIN)
    assert idx._engine == "rank_bm25_fallback"
    beklenen = (float(k1), float(b)) if k1 is not None else (1.5, 0.75)
    assert (idx._bm25.k1, idx._bm25.b) == beklenen
    assert idx.get_top_chunks("kitap", 1)


@pytest.mark.parametrize("k1,b", [(None, None), ("1.8", "0.4")])
def test_v44_fallbacki_env_ayarini_uygular(monkeypatch, k1, b):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    if k1 is not None:
        monkeypatch.setenv("PDFCHAT_BM25_K1", k1)
        monkeypatch.setenv("PDFCHAT_BM25_B", b)
    cls = _v44_fallback_class()
    idx = cls(_Lemma())
    idx.build(METIN)
    beklenen = (float(k1), float(b)) if k1 is not None else (1.5, 0.75)
    assert (idx._bm25.k1, idx._bm25.b) == beklenen
    assert idx.get_top_chunks("kitap", 1)


def test_env_skoru_degistirir(monkeypatch):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    idx = aux.BM25PageIndexFast(_Lemma())
    idx.build(METIN)
    varsayilan = idx.get_top_chunks("kitap", 1)[0][2]

    monkeypatch.setenv("PDFCHAT_BM25_K1", "1.8")
    monkeypatch.setenv("PDFCHAT_BM25_B", "0.4")
    idx = aux.BM25PageIndexFast(_Lemma())
    idx.build(METIN)
    degisen = idx.get_top_chunks("kitap", 1)[0][2]
    assert degisen != varsayilan
