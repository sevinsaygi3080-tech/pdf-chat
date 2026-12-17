"""aday-185: performans-regresyon ölçümü — ~1000-sayfalık sentetik derlem.

Koşum: ``python tests/benchmark_performans.py [--gate]``

Kalite kapıları kuruldu (aday-176/178/184); maliyet tarafı ölçülmeden kalmıştı:
bm25s↔fallback değişimlerinin indeks-süresi / sorgu-gecikmesi / bellek bedeli
görünmüyordu. Bu araç deterministik sentetik Türkçe derlemde (10 kitap ×
100 sayfa) dört ölçüm alır:

- ``indeks_saniye``  : BM25 ana-yolu, tam derlem (1000 sayfa)
- ``sorgu_ort_ms``/``sorgu_p95_ms`` : get_top_chunks, 2 tur × 40 sorgu
  (1. tur önbellek-ısıtma; metrik 2. turdan — kullanıcı-görü sıcak gecikme)
- ``bellek_mb``      : tracemalloc-peak, ayrı derlem-geçişi (süre-ölçümü
  kirletmesin diye)
- ``yedek_*``        : kütüphane-fallback 200-sayfalık alt-kümede — bilgi-düzeyi
  (fallback yalnız bm25s-yok durumunda yaşar; kaba-regresyon gözlemi)

Eşikler GEVŞEK (baseline ~3×): makine-yüküne dayanıklı; amaç kaba-gerileme
(sınıf-atlama) yakalamak, değil milisaniye-polisliği.
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import time
import tracemalloc

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import benchmark_synthetic_qa as bq  # noqa: E402  (aynı lemmatizer + fallback)

app = bq.app
_DeterministicLemmatizer = bq._DeterministicLemmatizer
_StandardLibraryBM25 = bq._StandardLibraryBM25

KITAP = 10
SAYFA = 100
SORGU = 40

# Deterministik Türkçe sözcük-havuzu (rastgele-değil: aritmetik-seçki).
_HAVUZ = (
    "fındık zeytin buğday mısır çay şeker un süt yağ peynir zeytinyağı "
    "hasat ürün verim ton kilo fiyat pazar ticaret ihracat ithalat üretim "
    "tüketim stok ambar depo tarla bahçe ağaç tohum sulama gübre iklim "
    "yağmur sıcaklık don rüzgâr toprak sulak kuru verimli verimsiz "
    "bölge ilçe köy kent nüfus işçi çiftçi kooperatif birlik dernek "
    "kredi borç faiz sübvansiyon destek primi eğitim sağlık yol elektrik "
    "su algı ölçüm deney sonuç rapor istatistik oran yüzde artış düşüş"
).split()

_SORGU_KALIPLARI = (
    "{w} hakkında ne söyleniyor?",
    "{w} kaç ton üretildi?",
    "{w} neden önemli?",
    "{w} nedir, ne demektir?",
    "{w} nasıl ölçülür?",
    "{w} hangi bölgede yetişir?",
    "{w} fiyatı nasıl belirlenir?",
    "{w} için hangi destek var?",
)


def derlem_uret(kitap: int = KITAP, sayfa: int = SAYFA) -> str:
    """Deterministik sentetik derlem — iki çağrı birebir aynı metni üretir."""
    sayfalar: list[str] = []
    n = len(_HAVUZ)
    for k in range(kitap):
        for s in range(1, sayfa + 1):
            cumleler = []
            for j in range(14):
                taban = k * 977 + s * 131 + j * 37
                kelimeler = [_HAVUZ[(taban * (i + 3) + i * i) % n]
                             for i in range(9)]
                cumleler.append(" ".join(kelimeler).capitalize() + ".")
            sayfalar.append(
                f"--- Sayfa {s} ---\nKitap {k + 1}, bölüm {s}: "
                + " ".join(cumleler))
    return "\f".join(sayfalar)


def sorgular_uret(adet: int = SORGU) -> list[str]:
    n = len(_HAVUZ)
    out = []
    for i in range(adet):
        w = _HAVUZ[(i * 29 + 11) % n]
        kalip = _SORGU_KALIPLARI[i % len(_SORGU_KALIPLARI)]
        out.append(kalip.format(w=w))
    return out


def olc(kitap: int = KITAP, sayfa: int = SAYFA) -> dict:
    """Dört ölçümü alır — deterministik derlem, zaman-bağımlı süreler."""
    derlem = derlem_uret(kitap, sayfa)
    sorgular = sorgular_uret()
    sonuc: dict = {"sayfa": kitap * sayfa, "sorgu": len(sorgular)}

    # 1) indeksleme süresi (ana-yol, tam derlem)
    t0 = time.perf_counter()
    index = app.BM25PageIndex(_DeterministicLemmatizer())
    index.build(derlem)
    sonuc["indeks_saniye"] = time.perf_counter() - t0
    sonuc["backend"] = (getattr(index, "_engine", None)
                        or type(index).__name__)
    if not index.is_ready:
        raise RuntimeError("ana BM25 indeksi kurulamadı")

    # 2) sorgu gecikmesi (2 tur; metrik = sıcak 2. tur)
    gecikmeler: list[float] = []
    for tur in range(2):
        gecikmeler = []
        for q in sorgular:
            t1 = time.perf_counter()
            index.get_top_chunks(q, top_k=8)
            gecikmeler.append((time.perf_counter() - t1) * 1000.0)
    gecikmeler.sort()
    sonuc["sorgu_ort_ms"] = sum(gecikmeler) / len(gecikmeler)
    sonuc["sorgu_p95_ms"] = gecikmeler[int(len(gecikmeler) * 0.95) - 1]

    # 3) indeksleme belleği (ayrı geçiş; tracemalloc süre-ölçümünü yavaşlatır)
    tracemalloc.start()
    index2 = app.BM25PageIndex(_DeterministicLemmatizer())
    index2.build(derlem)
    _, tepe = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    sonuc["bellek_mb"] = tepe / (1024 * 1024)

    # 4) yedek-yol (bilgi-düzeyi; 200-sayfa alt-küme)
    alt = "\f".join(derlem.split("\f")[:200])
    t2 = time.perf_counter()
    yedek = _StandardLibraryBM25()
    yedek.build(alt)
    yedek_sure = time.perf_counter() - t2
    t3 = time.perf_counter()
    for q in sorgular[:5]:
        yedek.get_top_chunks(q, top_k=8)
    sonuc["yedek_indeks_saniye"] = yedek_sure
    sonuc["yedek_sorgu_ort_ms"] = (time.perf_counter() - t3) / 5 * 1000.0
    return sonuc


# ── gevşek eşikler (baseline 2026-12-17: 2,51 s / 1,5 ms / 4,7 ms / 8 MB) ──

ESIKLER = {
    "indeks_saniye": 8.0,     # ~3,2× baseline
    "sorgu_ort_ms": 5.0,      # ~3,3× — fallback-swap burada yakalanır
    "sorgu_p95_ms": 20.0,     # ~4× (tek-tık çıkmaz payı)
    "bellek_mb": 25.0,        # ~3× — sınıf-atlaması (yanlışlıkla metin-tutma) burada
}


def esikleri_degerlendir(olcumler: dict) -> list[str]:
    """Eşik-aşanları döndürür (boş liste = kapı-yeşil)."""
    asimlar = []
    for anahtar, esik in ESIKLER.items():
        deger = olcumler.get(anahtar)
        if deger is not None and deger > esik:
            asimlar.append(f"{anahtar}: {deger:.1f} > {esik} (gevşek eşik)")
    return asimlar


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gate", action="store_true")
    args = p.parse_args()

    t0 = time.perf_counter()
    o = olc()
    sure = time.perf_counter() - t0
    print(f"Performans ölçümü ({o['sayfa']} sayfa, {o['sorgu']} sorgu; "
          f"backend={o['backend']}; toplam {sure:.1f}s)")
    print(f"  indeksleme  : {o['indeks_saniye']:.2f} s (tam derlem)")
    print(f"  sorgu gecik. : ort {o['sorgu_ort_ms']:.1f} ms, "
          f"p95 {o['sorgu_p95_ms']:.1f} ms (sıcak, {o['sorgu']} sorgu)")
    print(f"  indeksleme belleği : {o['bellek_mb']:.0f} MB (tracemalloc-tepe)")
    print(f"  yedek-yol (200 sayfa, bilgi): indeks {o['yedek_indeks_saniye']:.2f} s, "
          f"sorgu ort {o['yedek_sorgu_ort_ms']:.1f} ms")

    if not args.gate:
        return 0
    asimlar = esikleri_degerlendir(o)
    if asimlar:
        print("GATE KIRMIZI — performans eşik-aşımı:")
        for a in asimlar:
            print("  -", a)
        return 1
    print("GATE OK — performans gevşek eşiklerde.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
