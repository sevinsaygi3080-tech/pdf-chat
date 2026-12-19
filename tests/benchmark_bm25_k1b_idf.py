"""Gerçek-derlem BM25 ortak ızgara: k1/b × idf_method (bm25s).

Ayar/test bölmesi ve eşleştirilmiş anlamlılık testi
`benchmark_bm25_k1b.py` ile ortaktır. 6 k1 × 6 b × 3 idf_method = 108
nokta yalnız AYAR bölümünde taranır. Kazananın ayar bölümündeki kazancı
"kararlı" sayılır ancak ve ancak:
- ayar MRR farkı > 0, %95 bootstrap GA alt sınırı > 0, permütasyon p < 0,05;
- her kitap tek tek dışarıda bırakıldığında kalan ayar MRR farkı > 0.
Kararlıysa kazanan TEST bölümünde tabana karşı bir kez sınanır (aynı
eşleştirilmiş test); test de anlamlıysa varsayılan değişebilir.

method=lucene sabittir: bm25s 0.2.14'te lucene/robertson/atire terim-sıklığı
bileşeni sıralamayı değiştirmez; delta=0.5 (BM25L/BM25+ bu derlemde geride).

Run: ``python tests/benchmark_bm25_k1b_idf.py``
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

K1_IZGARA = kb.K1_IZGARA
B_IZGARA = kb.B_IZGARA
IDF_SECENEKLERI = ("lucene", "robertson", "atire")
TABAN = (1.5, 0.75, "lucene")
METHOD = "lucene"
DELTA = 0.5


def kombinasyonlar() -> list[tuple[float, float, str]]:
    """(k1, b, idf_method) — 108 nokta, deterministik."""
    return [
        (k1, b, idf)
        for k1 in K1_IZGARA
        for b in B_IZGARA
        for idf in IDF_SECENEKLERI
    ]


def _motor_kur(index, k1: float, b: float, idf_method: str) -> None:
    engine = bm25s.BM25(
        k1=k1, b=b, delta=DELTA, method=METHOD, idf_method=idf_method)
    engine.index(index._corpus_tokens, show_progress=False)
    index._bm25 = engine
    index._engine = "bm25s"


def _sirala(indeksler: dict, ciftler: list[dict],
            k1: float, b: float, idf_method: str) -> list[int | None]:
    for idx in indeksler.values():
        _motor_kur(idx, k1, b, idf_method)
    return kb._siralamalar(indeksler, ciftler)


def _mrr(sira: list[int | None]) -> float:
    return gd._metrikler(sira)["mrr"]


def kitap_stabilitesi(sira_aday: list[int | None], sira_taban: list[int | None],
                      ciftler: list[dict]) -> dict:
    """Kitap bazlı MRR farkı ve her kitabı dışarıda bırakma sonuçları.

    Döndürür: {"kitap_farklari": {kitap: fark}, "min_loo": float,
    "pozitif_kitap": int, "negatif_kitap": int, "kararli": bool}
    """
    if len(sira_aday) != len(sira_taban) or len(sira_aday) != len(ciftler):
        raise ValueError("sıralama ve çift listeleri aynı uzunlukta olmalı")
    if not sira_aday:
        raise ValueError("boş liste")
    kitaplar = sorted({c["kitap"] for c in ciftler})
    farklar: dict[str, list[float]] = {k: [] for k in kitaplar}
    for c, a, t in zip(ciftler, sira_aday, sira_taban):
        farklar[c["kitap"]].append(kb._puan(a) - kb._puan(t))
    kitap_farklari = {
        k: (sum(v) / len(v) if v else 0.0) for k, v in farklar.items()}
    toplam = sum(sum(v) for v in farklar.values())
    n = len(sira_aday)
    loo = []
    for k in kitaplar:
        kalan = n - len(farklar[k])
        if kalan <= 0:
            continue
        loo.append((toplam - sum(farklar[k])) / kalan)
    min_loo = min(loo) if loo else 0.0
    pozitif = sum(1 for v in kitap_farklari.values() if v > 0)
    negatif = sum(1 for v in kitap_farklari.values() if v < 0)
    return {
        "kitap_farklari": kitap_farklari,
        "min_loo": min_loo,
        "pozitif_kitap": pozitif,
        "negatif_kitap": negatif,
        "kararli": min_loo > 0 and pozitif > negatif,
    }


def _anlamli(fark: dict) -> bool:
    mrr = fark["mrr"]
    return mrr["fark"] > 0 and mrr["ga95"][0] > 0 and mrr["p"] < 0.05


def main() -> None:
    ciftler, metinler = kb._veriyi_yukle()
    if not ciftler:
        print("ATLANDI: ölçülecek PDF yok.")
        return
    ayar_ciftleri, test_ciftleri = kb.egitim_test_bol(ciftler)
    print(f"Altın set: {len(ciftler)} çift → ayar={len(ayar_ciftleri)}, "
          f"test={len(test_ciftleri)}")

    os.environ.pop("PDFCHAT_BM25_K1", None)
    os.environ.pop("PDFCHAT_BM25_B", None)
    indeksler = {k: gd._indeks_kur(m) for k, m in metinler.items()}
    if any(getattr(i, "_engine", None) != "bm25s" for i in indeksler.values()):
        print("ATLANDI: bm25s motoru kurulamadı.")
        return

    # Izgara yalnız ayar bölümünde taranır; test sıralaması buraya girmez.
    ayar_siralamalari: dict[tuple[float, float, str], list[int | None]] = {}
    ayar_sonuc: dict[tuple[float, float, str], dict] = {}
    for k1, b, idf in kombinasyonlar():
        sira = _sirala(indeksler, ayar_ciftleri, k1, b, idf)
        ayar_siralamalari[(k1, b, idf)] = sira
        ayar_sonuc[(k1, b, idf)] = gd._metrikler(sira)

    def anahtar(sonuc: dict) -> tuple:
        return (round(sonuc["mrr"], 6), sonuc["pair_at_5"], sonuc["pair_at_1"])

    kazanan = max(ayar_sonuc, key=lambda p: anahtar(ayar_sonuc[p]))
    km = ayar_sonuc[kazanan]
    print("\nAyar bölümü en iyisi: k1=%s b=%s idf=%s "
          "(ayar MRR=%.4f, pair@5=%.3f, pair@1=%.3f)" % (
              kazanan[0], kazanan[1], kazanan[2],
              km["mrr"], km["pair_at_5"], km["pair_at_1"]))

    taban_ayar = ayar_siralamalari[TABAN]
    kazanan_ayar = ayar_siralamalari[kazanan]
    ayar_fark = kb.eslesmis_anlamlilik(kazanan_ayar, taban_ayar)
    stab = kitap_stabilitesi(kazanan_ayar, taban_ayar, ayar_ciftleri)
    print(f"Ayar bölümü karşılaştırması (n={ayar_fark['n']}):")
    for ad, sira in (("taban", taban_ayar), ("aday", kazanan_ayar)):
        m = gd._metrikler(sira)
        print(f"  {ad}: pair@1={m['pair_at_1']:.3f} "
              f"pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")
    for ad in ("mrr", "pair_at_5"):
        f = ayar_fark[ad]
        print(f"  {ad}: fark={f['fark']:+.4f} "
              f"GA95=[{f['ga95'][0]:+.4f}, {f['ga95'][1]:+.4f}] p={f['p']:.4f}")
    print(f"  kitaplar: pozitif={stab['pozitif_kitap']} "
          f"negatif={stab['negatif_kitap']} min_LOO={stab['min_loo']:+.4f} "
          f"kararlı={stab['kararli']}")
    for kitap, fark in stab["kitap_farklari"].items():
        print(f"    {kitap}: {fark:+.4f}")

    kararli = _anlamli(ayar_fark) and stab["kararli"]
    if not kararli:
        print("\nKARAR: ayar bölümünde kararlı kazanç yok "
              "(GA/p veya kitap-LOO şartı sağlanmadı); test aşamasına "
              "geçilmedi, varsayılan değişmez.")
    else:
        kazanan_test = _sirala(indeksler, test_ciftleri, *kazanan)
        taban_test = _sirala(indeksler, test_ciftleri, *TABAN)
        test_fark = kb.eslesmis_anlamlilik(kazanan_test, taban_test)
        print(f"\nTest bölümü (n={test_fark['n']}):")
        for ad, sira in (("taban", taban_test), ("aday", kazanan_test)):
            m = gd._metrikler(sira)
            print(f"  {ad}: pair@1={m['pair_at_1']:.3f} "
                  f"pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")
        for ad in ("mrr", "pair_at_5"):
            f = test_fark[ad]
            print(f"  {ad}: fark={f['fark']:+.4f} "
                  f"GA95=[{f['ga95'][0]:+.4f}, {f['ga95'][1]:+.4f}] p={f['p']:.4f}")
        if _anlamli(test_fark):
            print(f"\nKARAR: varsayılan k1={kazanan[0]}, b={kazanan[1]}, "
                  f"idf_method={kazanan[2]} olmalı (testte anlamlı iyileşme).")
        else:
            print("\nKARAR: fark test bölümünde anlamlı değil; varsayılan "
                  "(k1=1.5, b=0.75, idf=lucene) kalır.")

    print("\nAyar sıralaması (ilk 10):")
    for p in sorted(ayar_sonuc, key=lambda x: anahtar(ayar_sonuc[x]),
                    reverse=True)[:10]:
        m = ayar_sonuc[p]
        print(f"  k1={p[0]:<4} b={p[1]:<4} idf={p[2]:<9} "
              f"pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} "
              f"MRR={m['mrr']:.4f}")

    print("\nidf_method başına ayar en iyisi:")
    for idf in IDF_SECENEKLERI:
        en = max((p for p in ayar_sonuc if p[2] == idf),
                 key=lambda p: anahtar(ayar_sonuc[p]))
        m = ayar_sonuc[en]
        print(f"  idf={idf:<9} k1={en[0]:<4} b={en[1]:<4} "
              f"pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} "
              f"MRR={m['mrr']:.4f}")


if __name__ == "__main__":
    main()
