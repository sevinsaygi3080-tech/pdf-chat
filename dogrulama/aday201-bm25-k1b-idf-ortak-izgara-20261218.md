# aday-201 eki — Gerçek-derlem BM25 ortak ızgara: k1/b × idf_method (2026-12-18)

**Amaç:** k1/b ile idf_method'u birlikte taramak; ayar bölümünde kararlı bir kazanç var mı görmek; kararlıysa kazananı test bölümünde eşleştirilmiş permütasyon testiyle doğrulamak ve varsayılanı ancak o zaman değiştirmek.

## Yöntem

- Araç: `tests/benchmark_bm25_k1b_idf.py`. Aynı altın set (152 çift, 9 kitap), aynı ayar/test bölmesi (`benchmark_bm25_k1b.egitim_test_bol`, tohum 201): **ayar = 79, test = 73**.
- Izgara: k1 ∈ {0.8, 1.0, 1.2, 1.5, 1.8, 2.0} × b ∈ {0.3, 0.4, 0.5, 0.6, 0.75, 0.9} × idf_method ∈ {lucene, robertson, atire} = **108 nokta**, yalnız ayar bölümünde.
- method=lucene, delta=0.5 sabit. Önceki ölçüm: lucene/robertson/atire terim-sıklığı bileşeni sıralamayı değiştirmez; BM25L/BM25+ geride.
- Gerçek motor: derlem başına bir kez `BM25PageIndex` kurulur; her noktada aynı token'larla `bm25s.BM25(k1, b, delta=0.5, method="lucene", idf_method=...)` kurulup gerçek `get_top_chunks`/sayfa toplama yolu kullanılır.
- Taban: k1=1.5, b=0.75, idf=lucene (bugünkü varsayılan).
- **Ayar kararlılık şartı:** kazananın ayar MRR farkı > 0, %95 bootstrap GA alt sınırı > 0, iki yönlü işaret-değiştirme permütasyon p < 0,05 ve her kitap tek tek dışarıda bırakıldığında kalan ayar MRR farkı > 0 (hiçbir tek kitap kazancı taşımıyor).
- Kararlıysa kazanan test bölümünde tabana karşı bir kez sınanır: aynı MRR/GA/p kuralı. Test anlamlı değilse varsayılan değişmez.

## Ayar bölümü (79 çift)

Taban: pair@1 %73,4, pair@5 %93,7, MRR 0,8231.

Kazanan: **k1=1.5, b=0.4, idf=robertson** — pair@1 %77,2, pair@5 %93,7, MRR **0,8461**.

| Metrik | Fark (kazanan−taban) | %95 GA | p (permütasyon) |
|--------|----------------------|--------|------------------|
| MRR | +0,0231 | [+0,0001, +0,0523] | **0,1290** |
| pair@5 | +0,0000 | [0,0000, 0,0000] | 1,0000 |

Kitap bazlı fark (MRR): goswami +0,1444, kitap1 +0,0250, sinirlar +0,0119, orgut −0,0014, diğer 5 kitap 0. Pozitif 3, negatif 1; en düşük kitap-dışı (LOO) fark +0,0075.

En iyi 10 nokta:

| k1 | b | idf_method | pair@1 | pair@5 | MRR |
|----|---|------------|--------|--------|-----|
| 1.5 | 0.4 | robertson | %77,2 | %93,7 | **0,8461** |
| 2.0 | 0.5 | robertson | %77,2 | %93,7 | 0,8461 |
| 1.8 | 0.5 | robertson | %77,2 | %93,7 | 0,8459 |
| 1.5 | 0.3 | robertson | %77,2 | %93,7 | 0,8455 |
| 1.8 | 0.4 | robertson | %77,2 | %92,4 | 0,8449 |
| 0.8 | 0.3 | robertson | %75,9 | %93,7 | 0,8410 |
| 0.8 | 0.4 | robertson | %75,9 | %93,7 | 0,8407 |
| 1.5 | 0.5 | robertson | %75,9 | %93,7 | 0,8405 |
| 2.0 | 0.3 | lucene | %75,9 | %93,7 | 0,8398 |
| 2.0 | 0.6 | robertson | %75,9 | %93,7 | 0,8398 |

idf_method başına ayar en iyisi:

| idf_method | k1 | b | pair@1 | pair@5 | MRR |
|------------|----|---|--------|--------|-----|
| lucene | 2.0 | 0.3 | %75,9 | %93,7 | 0,8398 |
| robertson | 1.5 | 0.4 | %77,2 | %93,7 | **0,8461** |
| atire | 2.0 | 0.3 | %75,9 | %93,7 | 0,8391 |

## Test bölümü

Kazanan ayar kararlılık şartını sağlamadı (permütasyon p=0,1290 ≥ 0,05). Bu yüzden **test bölümü ölçülmedi**; test verisi kullanılmadı.

## Karar

- **Ayar bölümünde kararlı kazanç yok:** en iyi noktanın MRR farkı +0,0231; GA alt sınırı sıfırın hemen üstünde (+0,0001) ama iki yönlü permütasyon p=0,1290. Kazanç çoğunlukla `goswami` kitabından geliyor (+0,1444); 9 kitabın 5'inde fark sıfır, 1'inde hafif negatif.
- Test onayı yapılmadı; **varsayılanlar değişmedi:** k1=1.5, b=0.75, idf_method=lucene (bm25s kütüphane varsayılanı).
- Ortak tarama ayrı bir kazanç üretmedi: önceki tek-boyutlu taramaların kazananları (k1/b: 2.0/0.3, idf: robertson) burada da ayar bölümünde benzer küçük farklarla kaldı; hiçbiri kararlılık şartını geçmedi.
- Ürün kodu değişmedi. Yeni test: `tests/test_bm25_k1b_idf.py` (4 test — 108 nokta kapsamı, kitap-LOO kararlılığı, karar kuralı).

## Yeniden üretme

```
.venv/bin/python tests/benchmark_bm25_k1b_idf.py
```
