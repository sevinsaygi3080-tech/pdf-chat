"""aday-201: BM25 k1/b env-ayarlanabilirliği.

Varsayılanlar bm25s/rank_bm25 kütüphane-varsayılanlarıyla aynıdır (k1=1.5, b=0.75);
env verilmeden davranış değişmez. PDFCHAT_BM25_K1 / PDFCHAT_BM25_B.
"""
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))


def _mod():
    import merged_auxiliary_modules as m
    return m


def test_varsayilanlar_kutuphane_varsayilanlariyla_ayni(monkeypatch):
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    assert _mod().bm25_ayarlar() == (1.5, 0.75)


def test_env_ustune_yazma(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BM25_K1", "1.8")
    monkeypatch.setenv("PDFCHAT_BM25_B", "0.4")
    assert _mod().bm25_ayarlar() == (1.8, 0.4)


def test_bozuk_env_degere_duser(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BM25_K1", "saçma")
    monkeypatch.setenv("PDFCHAT_BM25_B", "")
    assert _mod().bm25_ayarlar() == (1.5, 0.75)


def test_kurulum_noktalari_env_kancasini_kullanir():
    """bm25s.BM25()/BM25Okapi kurulumları ayar-fonksiyonundan beslenmeli."""
    src = (KOK / "src/merged_auxiliary_modules.py").read_text(encoding="utf-8")
    assert "bm25s.BM25(k1=_k1, b=_b)" in src  # ana-yol
    assert "BM25Okapi(self._corpus_tokens, k1=_k1, b=_b)" in src  # fallback
    v44 = (KOK / "src/pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "BM25Okapi(self._corpus_tokens, k1=_k1, b=_b)" in v44  # v44-fallback
