"""Gerçek-derlem BM25 skorlama varyantı taraması (bm25s).

Ayar/test bölmesi ve anlamlılık testi `benchmark_bm25_k1b.py` ile ortaktır.
Izgara yalnız AYAR bölümünde taranır; kazanan aday TEST bölümünde tabana
(lucene, idf=lucene, delta=0.5 — bugünkü varsayılan) karşı sınanır.
Kapsam: method (lucene/robertson/atire/bm25l/bm25+), idf_method
(None=method, lucene, robertson, atire) ve BM25L/BM25+ için delta (0.5, 1.0).
k1/b sabit 1.5/0.75 (aday-201 kararı).

Run: ``python tests/benchmark_bm25_varyant.py``
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import bm25s  # noqa: E402

import benchmark_bm25_k1b as kb  # noqa: E402
import benchmark_gercek_derlem as gd  # noqa: E402

K1 = 1.5
B = 0.75
TABAN = ("lucene", "lucene", 0.5)  # idf_method=None → method (lucene)


def varyantlar() -> list[tuple[str, str, float]]:
    """(method, idf_method, delta) listesi — tekrarsız, deterministik."""
    gorulen: set[tuple[str, str, float]] = set()
    sonuc: list[tuple[str, str, float]] = []
    for method in ("lucene", "robertson", "atire", "bm25l", "bm25+"):
        idfler = ("lucene", "robertson", "atire")
        # None (=method) ve method'un kendisi aynı etkiye sahiptir; tekilleştir.
        for idf in (method,) + tuple(x for x in idfler if x != method):
            deltalar = (0.5, 1.0) if method in ("bm25l", "bm25+") else (0.5,)
            for delta in deltalar:
                anahtar = (method, idf, delta)
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sonuc.append(anahtar)
    return sonuc


def _motor_kur(index, method: str, idf_method: str, delta: float):
    engine = bm25s.BM25(k1=K1, b=B, delta=delta, method=method, idf_method=idf_method)
    engine.index(index._corpus_tokens, show_progress=False)
    index._bm25 = engine
    index._engine = "bm25s"


def _sirala(indeksler: dict, ciftler: list[dict],
            method: str, idf_method: str, delta: float) -> list[int | None]:
    for idx in indeksler.values():
        _motor_kur(idx, method, idf_method, delta)
    return kb._siralamalar(indeksler, ciftler)


def main() -> None:
    ciftler, metinler = kb._veriyi_yukle()
    if not ciftler:
        print("ATLANDI: ölçülecek PDF yok.")
        return
    ayar_ciftleri, test_ciftleri = kb.egitim_test_bol(ciftler)
    print(f"Altın set: {len(ciftler)} çift → ayar={len(ayar_ciftleri)}, test={len(test_ciftleri)}")

    os.environ.pop("PDFCHAT_BM25_K1", None)
    os.environ.pop("PDFCHAT_BM25_B", None)
    indeksler = {k: gd._indeks_kur(m) for k, m in metinler.items()}
    if any(getattr(i, "_engine", None) != "bm25s" for i in indeksler.values()):
        print("ATLANDI: bm25s motoru kurulamadı.")
        return

    ayar_sonuc: dict[tuple[str, str, float], dict] = {}
    for v in varyantlar():
        sira = _sirala(indeksler, ayar_ciftleri, *v)
        ayar_sonuc[v] = gd._metrikler(sira)
        m = ayar_sonuc[v]
        print(f"  method={v[0]:<9} idf={v[1]:<9} delta={v[2]:<3} "
              f"ayar: pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")

    def anahtar(sonuc: dict) -> tuple:
        return (round(sonuc["mrr"], 6), sonuc["pair_at_5"], sonuc["pair_at_1"])

    kazanan = max(ayar_sonuc, key=lambda v: anahtar(ayar_sonuc[v]))
    print(f"\nAyar bölümü en iyisi: method={kazanan[0]} idf={kazanan[1]} delta={kazanan[2]} "
          f"(ayar MRR={ayar_sonuc[kazanan]['mrr']:.4f})")

    kazanan_test = _sirala(indeksler, test_ciftleri, *kazanan)
    taban_test = _sirala(indeksler, test_ciftleri, *TABAN)
    fark = kb.eslesmis_anlamlilik(kazanan_test, taban_test)
    print(f"Test bölümü (n={fark['n']}):")
    for ad, sira in (("taban", taban_test), ("aday", kazanan_test)):
        m = gd._metrikler(sira)
        print(f"  {ad}: pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")
    for ad in ("mrr", "pair_at_5"):
        f = fark[ad]
        print(f"  {ad}: fark={f['fark']:+.4f} GA95=[{f['ga95'][0]:+.4f}, "
              f"{f['ga95'][1]:+.4f}] p={f['p']:.4f}")
    anlamli = (fark["mrr"]["fark"] > 0 and fark["mrr"]["ga95"][0] > 0
               and fark["mrr"]["p"] < 0.05)
    if kazanan == TABAN:
        print("KARAR: taban ayar bölümünde de önde; varsayılan değişmez.")
    elif anlamli:
        print(f"KARAR: varsayılan method={kazanan[0]} idf={kazanan[1]} delta={kazanan[2]} olmalı.")
    else:
        print("KARAR: fark test bölümünde anlamlı değil; varsayılan (lucene/lucene/0.5) kalır.")

    print("\nAyar sıralaması (ilk 10):")
    for v in sorted(ayar_sonuc, key=lambda x: anahtar(ayar_sonuc[x]), reverse=True)[:10]:
        m = ayar_sonuc[v]
        print(f"  method={v[0]:<9} idf={v[1]:<9} delta={v[2]:<3} "
              f"pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")


if __name__ == "__main__":
    main()
