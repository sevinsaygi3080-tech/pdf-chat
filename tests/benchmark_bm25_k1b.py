"""Gerçek-derlem BM25 k1/b ızgara ölçümü — ayar/test bölmesi ve anlamlılık testi.

Altın set (tests/gercek_altin_set.toml) kitap bazında deterministik olarak
ayar/test diye bölünür. Izgara yalnız AYAR bölümünde taranır; kazanan aday
TEST bölümünde tabana (kütüphane varsayılanı 1.5/0.75) karşı eşleştirilmiş
bootstrap ile sınanır. Anlamlı iyileşme yoksa varsayılan değişmez.

Run: ``python tests/benchmark_bm25_k1b.py``
"""
from __future__ import annotations

import os
import random
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_gercek_derlem as gd  # noqa: E402
import benchmark_synthetic_qa as bq  # noqa: E402

TOHUM = 201
BOOTSTRAP = 10000
K1_IZGARA = (0.8, 1.0, 1.2, 1.5, 1.8, 2.0)
B_IZGARA = (0.3, 0.4, 0.5, 0.6, 0.75, 0.9)
TABAN = (1.5, 0.75)


def egitim_test_bol(ciftler: list[dict], tohum: int = TOHUM) -> tuple[list[dict], list[dict]]:
    """Kitap bazlı deterministik, tabakalı ayar/test bölmesi (her kitap yarı yarıya)."""
    kitaplar: dict[str, list[dict]] = {}
    for c in ciftler:
        kitaplar.setdefault(c["kitap"], []).append(c)
    ayar: list[dict] = []
    test: list[dict] = []
    for kitap in sorted(kitaplar):
        grup = sorted(kitaplar[kitap], key=lambda c: (c["sayfa"], c["soru"]))
        random.Random(f"aday201:{tohum}:{kitap}").shuffle(grup)
        ayar.extend(grup[0::2])
        test.extend(grup[1::2])
    return ayar, test


def _siralamalar(indeksler: dict, ciftler: list[dict]) -> list[int | None]:
    sonuc: list[int | None] = []
    for c in ciftler:
        sayfa_sirasi = gd._sayfa_siralamasi(indeksler[c["kitap"]], c["soru"])
        sonuc.append(sayfa_sirasi.index(c["sayfa"] - 1) + 1
                     if (c["sayfa"] - 1) in sayfa_sirasi else None)
    return sonuc


def _puan(rank: int | None) -> float:
    return 1.0 / rank if rank else 0.0


def eslesmis_anlamlilik(sira_a: list[int | None], sira_b: list[int | None],
                        adet: int = BOOTSTRAP) -> dict:
    """A-B farkı için eşleştirilmiş bootstrap (%95 GA, iki yönlü p).

    Metrikler: MRR ve pair@5. Aynı sorgu kümesi ve sabit tohum → tekrarlanabilir.
    """
    if len(sira_a) != len(sira_b) or not sira_a:
        raise ValueError("eşleştirilmiş sıralama listeleri boş veya farklı uzunlukta")
    n = len(sira_a)
    fark_mrr = [_puan(a) - _puan(b) for a, b in zip(sira_a, sira_b)]
    fark_hit5 = [(1.0 if a and a <= 5 else 0.0) - (1.0 if b and b <= 5 else 0.0)
                 for a, b in zip(sira_a, sira_b)]
    gozlem_mrr = sum(fark_mrr) / n
    gozlem_hit5 = sum(fark_hit5) / n
    rng = random.Random(TOHUM)
    mrr_ornek = []
    hit5_ornek = []
    for _ in range(adet):
        indeksler = [rng.randrange(n) for _ in range(n)]
        mrr_ornek.append(sum(fark_mrr[i] for i in indeksler) / n)
        hit5_ornek.append(sum(fark_hit5[i] for i in indeksler) / n)

    def _ozet(gozlem: float, ornek: list[float]) -> dict:
        sirali = sorted(ornek)
        alt = sirali[int(0.025 * adet)]
        ust = sirali[int(0.975 * adet) - 1]
        alt_taraf = sum(1 for x in ornek if x <= 0)
        ust_taraf = sum(1 for x in ornek if x >= 0)
        p = min(1.0, 2 * (min(alt_taraf, ust_taraf) + 1) / (adet + 2))
        return {
            "fark": gozlem,
            "ga95": [alt, ust],
            "p": p,
        }

    return {
        "n": n,
        "mrr": _ozet(gozlem_mrr, mrr_ornek),
        "pair_at_5": _ozet(gozlem_hit5, hit5_ornek),
    }


def _veriyi_yukle():
    toml = tomllib.loads(gd.CIFT_DOSYASI.read_text(encoding="utf-8"))
    ciftler = toml["cift"]
    yollar = gd._kitap_yollari(toml.get("kaynak", {}))
    metinler: dict[str, str] = {}
    sayfa_metinleri: dict[str, list[str]] = {}
    for anahtar in sorted({c["kitap"] for c in ciftler}):
        yol = yollar.get(anahtar)
        if yol is None or not yol.is_file():
            continue
        metin, sayfa_sayisi = bq.app.read_pdf_cached(str(yol))
        metinler[anahtar] = metin
        sayfa_metinleri[anahtar] = metin.split("\f")
        if len(sayfa_metinleri[anahtar]) != sayfa_sayisi:
            print(f"UYARI: {anahtar} sayfa bölmesi uyuşmuyor")
    olculen = [c for c in ciftler if c["kitap"] in metinler]
    if not olculen:
        return [], {}, []
    bozuk = []
    for c in olculen:
        sayfalar = sayfa_metinleri[c["kitap"]]
        if not (1 <= c["sayfa"] <= len(sayfalar)):
            bozuk.append((c, "sayfa aralık-dışı"))
            continue
        if gd._metin_duz(c["capa"]) not in gd._metin_duz(sayfalar[c["sayfa"] - 1]):
            bozuk.append((c, "çapa sayfada yok"))
    if bozuk:
        for c, neden in bozuk:
            print(f"ALTIN-SET BOZUK: {c['kitap']} s.{c['sayfa']}: {neden}")
        raise SystemExit(1)
    return olculen, metinler, sorted(metinler)


def _indeksleri_kur(metinler: dict[str, str], k1: float, b: float) -> dict:
    os.environ["PDFCHAT_BM25_K1"] = repr(k1)
    os.environ["PDFCHAT_BM25_B"] = repr(b)
    return {k: gd._indeks_kur(m) for k, m in metinler.items()}


def main() -> None:
    ciftler, metinler, _kitaplar = _veriyi_yukle()
    if not ciftler:
        print("ATLANDI: ölçülecek PDF yok.")
        return
    ayar_ciftleri, test_ciftleri = egitim_test_bol(ciftler)
    print(f"Altın set: {len(ciftler)} çift → ayar={len(ayar_ciftleri)}, test={len(test_ciftleri)}")

    sonuclar: dict[tuple[float, float], dict] = {}
    for k1 in K1_IZGARA:
        for b in B_IZGARA:
            indeksler = _indeksleri_kur(metinler, k1, b)
            ayar_sira = _siralamalar(indeksler, ayar_ciftleri)
            test_sira = _siralamalar(indeksler, test_ciftleri)
            sonuclar[(k1, b)] = {
                "ayar": gd._metrikler(ayar_sira),
                "test": gd._metrikler(test_sira),
                "ayar_sira": ayar_sira,
                "test_sira": test_sira,
                "backend": getattr(next(iter(indeksler.values())), "_engine", "?"),
            }
            m = sonuclar[(k1, b)]["ayar"]
            print(f"  k1={k1:<4} b={b:<4} ayar: pair@1={m['pair_at_1']:.3f} "
                  f"pair@5={m['pair_at_5']:.3f} MRR={m['mrr']:.4f}")

    def anahtar(sonuc: dict) -> tuple:
        m = sonuc["ayar"]
        return (round(m["mrr"], 6), m["pair_at_5"], m["pair_at_1"])

    kazanan_param = max(sonuclar, key=lambda p: anahtar(sonuclar[p]))
    kazanan = sonuclar[kazanan_param]
    taban = sonuclar[TABAN]
    print("\nAyar bölümü en iyisi: k1=%s b=%s (ayar MRR=%.4f, pair@5=%.3f)" % (
        kazanan_param[0], kazanan_param[1],
        kazanan["ayar"]["mrr"], kazanan["ayar"]["pair_at_5"]))

    test_fark = eslesmis_anlamlilik(kazanan["test_sira"], taban["test_sira"])
    print(f"Test bölümü (n={test_fark['n']}):")
    for ad, m in (("taban", taban["test"]), ("aday", kazanan["test"])):
        print(f"  {ad}: pair@1={m['pair_at_1']:.3f} pair@5={m['pair_at_5']:.3f} "
              f"MRR={m['mrr']:.4f}")
    for ad in ("mrr", "pair_at_5"):
        f = test_fark[ad]
        print(f"  {ad}: fark={f['fark']:+.4f} GA95=[{f['ga95'][0]:+.4f}, "
              f"{f['ga95'][1]:+.4f}] p={f['p']:.4f}")
    anlamli = (test_fark["mrr"]["fark"] > 0 and test_fark["mrr"]["ga95"][0] > 0
               and test_fark["mrr"]["p"] < 0.05)
    if kazanan_param == TABAN:
        print("KARAR: taban (1.5/0.75) ayar bölümünde de önde; varsayılan değişmez.")
    elif anlamli:
        print(f"KARAR: varsayılan k1={kazanan_param[0]}, b={kazanan_param[1]} olmalı "
              "(test bölümünde anlamlı iyileşme).")
    else:
        print("KARAR: fark test bölümünde anlamlı değil; varsayılan 1.5/0.75 kalır.")

    # Kanıt tablosu için tam liste (ayar MRR'ye göre azalan).
    print("\nAyar sıralaması (ilk 10):")
    for p in sorted(sonuclar, key=lambda x: anahtar(sonuclar[x]), reverse=True)[:10]:
        m = sonuclar[p]["ayar"]
        t = sonuclar[p]["test"]
        print(f"  k1={p[0]:<4} b={p[1]:<4} ayar MRR={m['mrr']:.4f} | "
              f"test MRR={t['mrr']:.4f} pair@5={t['pair_at_5']:.3f}")


if __name__ == "__main__":
    main()
