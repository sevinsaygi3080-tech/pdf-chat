# aday-201 — Gerçek-derlem BM25 k1/b ızgara ölçümü ve anlamlılık testi

**Tarih:** 2026-12-18
**Amaç:** Gerçek derlemde k1/b ayarını ölçmek; altın seti ayar/test bölmek; kazanan adayı eşleştirilmiş anlamlılık testiyle sınamak ve varsayılan kararını kanıtlamak.

## Yöntem

- Araç: `tests/benchmark_bm25_k1b.py` — gerçek BM25 yolu (`BM25PageIndex` / bm25s 0.2.14), 152 çift, 9 kitap.
- Bölme: kitap bazlı deterministik ve tabakalı (`egitim_test_bol`, tohum 201). Her kitabın çiftleri sayfa+soruya göre sıralanıp sabit tohumla karıştırılır; çift indeksler ayara, tek indeksler teste gider.
  - Sonuç: **ayar = 79 çift, test = 73 çift**.
- Izgara: k1 ∈ {0.8, 1.0, 1.2, 1.5, 1.8, 2.0} × b ∈ {0.3, 0.4, 0.5, 0.6, 0.75, 0.9} = **36 nokta**. Her nokta gerçek `BM25PageIndex` kurulumuyla (`PDFCHAT_BM25_K1`/`PDFCHAT_BM25_B`) çalıştırıldı.
- Seçim: yalnız ayar bölümünde MRR (eşitlikte pair@5, pair@1).
- Test: seçilen aday, taban (kütüphane varsayılanı 1.5/0.75) ile test bölümünde **eşleştirilmiş bootstrap** (%95 GA, 10.000 yeniden örnekleme) ve **iki yönlü işaret-değiştirme permütasyon testi** (p, 10.000 permütasyon) ile karşılaştırıldı; tohum 201. Izgara yalnız ayar bölümünde seçildi; test metrikleri seçilen aday ve taban için bir kez hesaplandı. Karar kuralı: MRR farkı > 0, GA alt sınırı > 0 ve p < 0,05 ise varsayılan değişir.

## Ayar bölümü (79 çift)

Taban (1.5/0.75): pair@1 %73,4, pair@5 %93,7, MRR 0,8231.

En iyi 10 nokta:

| k1 | b | pair@1 | pair@5 | MRR |
|----|---|--------|--------|-----|
| 2.0 | 0.3 | %75,9 | %93,7 | **0,8398** |
| 2.0 | 0.4 | %74,7 | %93,7 | 0,8334 |
| 1.8 | 0.5 | %74,7 | %93,7 | 0,8305 |
| 2.0 | 0.5 | %74,7 | %93,7 | 0,8303 |
| 1.8 | 0.6 | %74,7 | %92,4 | 0,8301 |
| 2.0 | 0.6 | %74,7 | %92,4 | 0,8299 |
| 1.5 | 0.4 | %74,7 | %93,7 | 0,8297 |
| 1.5 | 0.5 | %73,4 | %92,4 | 0,8236 |
| 1.5 | 0.6 | %73,4 | %92,4 | 0,8236 |
| 1.8 | 0.3 | %73,4 | %93,7 | 0,8235 |

Ayar bölümü kazananı: **k1=2.0, b=0.3** (ayar MRR 0,8398).

## Test bölümü (73 çift) — seçilen aday vs taban

| Ayar | pair@1 | pair@5 | MRR |
|------|--------|--------|-----|
| Taban (1.5/0.75) | %60,3 | %91,8 | 0,7363 |
| Aday (2.0/0.3) | %60,3 | %93,2 | 0,7381 |

Eşleştirilmiş bootstrap (n=73, 10.000 örnek):

| Metrik | Fark (aday−taban) | %95 GA | p |
|--------|-------------------|--------|---|
| MRR | +0,0018 | [−0,0204, +0,0269] | 0,8031 |
| pair@5 | +0,0137 | [0,0000, +0,0411] | 1,0000 |

pair@5'te yalnız bir sorgu farklıdır; iki yönlü işaret-değiştirme testinde
tek farklı sorgunun işareti çevrilince de aynı büyüklük oluştuğu için p=1'dir.

## Karar

- Aday, test bölümünde tabana karşı **anlamlı iyileşme göstermedi** (MRR GA sıfırı içeriyor).
- **Varsayılan değişmedi: k1=1.5, b=0.75** (kütüphane varsayılanı). Env ile ayarlama (`PDFCHAT_BM25_K1`/`PDFCHAT_BM25_B`) yalnız deneysel kullanım için duruyor.
- Ayar bölümündeki kazanç (MRR +1,7 puan) test bölümünde +0,2 puana düştü; ızgara farkları gürültü sınırında. Daha önce kayda geçen doğrulanmamış "b=0.4/k1=1.8 kazanan" iddiası bu ölçümle desteklenmiyor.
- `tests/test_bm25_k1b.py`: bölme ve anlamlılık testi için 4 pin.

## Yeniden üretme

```
.venv/bin/python tests/benchmark_bm25_k1b.py
```
