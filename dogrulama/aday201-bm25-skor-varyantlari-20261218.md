# aday-201 eki — Gerçek-derlem BM25 skorlama varyantı taraması (2026-12-18)

**Amaç:** bm25s skorlama varyantlarını (method, idf_method, BM25L/BM25+ delta) gerçek derlemde taramak; kazananı test bölümünde eşleştirilmiş permütasyon testiyle doğrulamak ve varsayılan kararını kanıtlamak.

## Yöntem

- Araç: `tests/benchmark_bm25_varyant.py` — aynı altın set (152 çift),
  ayar/test bölmesi ve anlamlılık testi `benchmark_bm25_k1b.py`'den ortak:
  ayar=79, test=73 (kitap bazlı, tohum 201).
- Kapsam: method ∈ {lucene, robertson, atire, bm25l, bm25+}; idf_method ∈
  {lucene, robertson, atire} (method=None varsayılanı method'un kendisiyle aynı
  olduğundan ayrı koşulmaz); BM25L/BM25+ için delta ∈ {0.5, 1.0}.
  Toplam **21 varyant**. k1=1.5, b=0.75 sabit (aday-201 kararı).
- Taban: **method=lucene, idf_method=lucene, delta=0.5** (bugünkü varsayılan).
- Izgara yalnız ayar bölümünde seçildi (MRR; eşitlikte pair@5, pair@1). Test
  ölçümü kazanan ve taban için bir kez; %95 GA eşleştirilmiş bootstrap ve
  iki yönlü işaret-değiştirme permütasyon p'si (10.000, tohum 201).
- Gerçek kurulum: derlem başına bir kez `BM25PageIndex` kurulur; her varyant
  aynı token'larla `bm25s.BM25(k1, b, delta, method, idf_method)` motoruyla
  puanlanır ve gerçek `get_top_chunks`/sayfa toplama yolu kullanılır.

## Ayar bölümü (79 çift)

| method | idf_method | delta | pair@1 | pair@5 | MRR |
|--------|------------|-------|--------|--------|-----|
| lucene | robertson | 0.5 | %74,7 | %92,4 | **0,8292** |
| robertson | robertson | 0.5 | %74,7 | %92,4 | 0,8292 |
| atire | robertson | 0.5 | %74,7 | %92,4 | 0,8292 |
| lucene | lucene | 0.5 | %73,4 | %93,7 | 0,8231 |
| robertson | lucene | 0.5 | %73,4 | %93,7 | 0,8231 |
| atire | lucene | 0.5 | %73,4 | %93,7 | 0,8231 |
| lucene | atire | 0.5 | %73,4 | %93,7 | 0,8226 |
| robertson | atire | 0.5 | %73,4 | %93,7 | 0,8226 |
| atire | atire | 0.5 | %73,4 | %93,7 | 0,8226 |
| bm25+ | lucene | 0.5 | %55,7 | %86,1 | 0,6942 |

Tam liste: BM25+ en iyi 0,6942 (idf=lucene, delta=0.5); BM25L en iyi 0,6433
(idf=lucene, delta=0.5); BM25L/BM25+ delta=1.0 hepsinde daha düşük
(en iyi 0,6364 / 0,6126). Kalan 21 varyantın tamamı taban 0,8231'in ya
üstünde ya altında; kazanan üçlü 0,8292 ile aynı skorda.

Not (bm25s 0.2.14 formülleri): lucene ve robertson terim-sıklığı bileşeni
birebir aynıdır; atire bunun `(k1+1)` katıdır — sıralamayı değiştirmez.
Bu yüzden aynı idf_method altında üç method birebir aynı metrikleri verir;
fark yalnız idf_method'dan gelir.

## Test bölümü (73 çift) — kazanan vs taban

Kazanan: method=lucene, idf_method=robertson, delta=0.5 (eşitliği ilk gelen).

| Ayar | pair@1 | pair@5 | MRR |
|------|--------|--------|-----|
| Taban (lucene/lucene/0.5) | %60,3 | %91,8 | 0,7363 |
| Aday (lucene/robertson/0.5) | %60,3 | %93,2 | 0,7402 |

Eşleştirilmiş test (n=73):

| Metrik | Fark (aday−taban) | %95 GA | p |
|--------|-------------------|--------|---|
| MRR | +0,0039 | [−0,0183, +0,0288] | 0,6231 |
| pair@5 | +0,0137 | [0,0000, +0,0411] | 1,0000 |

## Karar

- Aday, test bölümünde tabana karşı **anlamlı iyileşme göstermedi** (MRR GA
  sıfırı içeriyor, p=0,6231).
- **Varsayılan değişmedi:** method=lucene, idf_method=lucene, delta=0.5
  (bm25s kütüphane varsayılanları). BM25L ve BM25+ bu derlemde belirgin
  geride; method değişiklikleri sıralamayı değiştirmiyor.
- Ürün kodu değişmedi; tarama betiği kanıt aracı olarak eklendi.
  `tests/test_bm25_k1b.py`: varyant listesi kapsam/tekil pin (1 test).

## Yeniden üretme

```
.venv/bin/python tests/benchmark_bm25_varyant.py
```
