# aday-185 — performans-regresyon ölçümü (1000-sayfalık sentetik derlem)

**Tarih:** 2026-12-17 · **Karar: KABUL — kapı ci_yerel [4/5]'e bağlandı**

## Görev

"Sıradaki işler" 9: kalite kapıları kurulduysa da bm25s/bm25s-fallback
değişimlerinin maliyet tarafı hiç ölçülmemişti; "hız için kaliteden vazgeç"
gerilemelerine tek savunma buydu.

## Araç

`tests/benchmark_performans.py` — deterministik sentetik Türkçe derlem
(10 kitap × 100 sayfa = 1000 sayfa; aritmetik-seçkili havuz, iki çağrı
birebir aynı metin) üzerinde dört ölçüm:

| ölçüm | yöntem |
|---|---|
| `indeks_saniye` | BM25 ana-yolu, tam derlem |
| `sorgu_ort_ms`/`sorgu_p95_ms` | get_top_chunks, 2 tur × 40 sorgu; metrik sıcak 2. turdan |
| `bellek_mb` | tracemalloc-tepe, **ayrı** derlem-geçişi (süre-ölçümü kirletmesin) |
| `yedek_*` | kütüphane-fallback 200-sayfa alt-kümede — bilgi-düzeyi |

## Baseline ve eşikler (2026-12-17, bm25s backend)

```
indeksleme       : 2,51 s / 2,03 s (iki koşum; tam derlem)
sorgu gecikmesi  : ort 1,5→0,5 ms, p95 4,7→0,9 ms (sıcak)
indeksleme belleği: 8 MB (tracemalloc-tepe)
yedek-yol (200 sayfa): indeks 0,20-0,23 s, sorgu ort 4,6-4,8 ms
toplam koşum     : 13,6-18,3 sn
```

Eşikler baseline'ın ~3-4×'ü (**gevşek** — amaç kaba-gerileme/sınıf-atlama,
milisaniye-polisliği değil): `indeks_saniye 8,0 · sorgu_ort_ms 5,0 ·
sorgu_p95_ms 20,0 · bellek_mb 25,0`.

**Yakalama-güvencesi:** sessiz backend-swap (bm25s→fallback) sorgu-ort'ta
yakalanır — yedek-yol 200-sayfada bile 4,6 ms; 1000-sayfada eşik-üstü olur.
Yanlışlıkla metin-tutma (bellek sınıf-atlaması) 25 MB eşiğinde yakalanır.

## Pin'ler

`tests/test_aday185.py` (4 pin): derlem-determinizmi + boyut, sorgu-adet/biçim,
eşik-makina birim-davranışı (aşım-raporlama), eşik-sabitleri.
Zaman-bağımlı ölçümler pin'lenmez — benchmark'ın kendi işi. ruff temiz.

## Kapı bağlamı

`ci_yerel.sh` [4/5] zincirinin sonuna `benchmark_performans.py --gate`
eklendi (etiket güncellendi; bash -n kanıtlı). Toplam CI-artışı ~14 sn.

## Dosyalar

- `tests/benchmark_performans.py` — ölçüm aracı + gevşek eşikler
- `tests/test_aday185.py` — 4 pin
- `scripts/ci_yerel.sh` — [4/5] zincirine ekleme
- `dogrulama/aday185-performans-olcumu-20261217.md` — bu kayıt

Not: Eşikler makine-yereline duyarlıysa CI'da yanlış-KIRMIZI üretebilir;
aşım görülürse önce eşik mi gerileme mi olduğuna baseline-koşumuyla bakılır
(kayda işlenir).
