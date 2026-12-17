# aday-195 — OCR rakam-karışım süiti: 60 şablon-vaka, iki aday-onarımın ölçümlü kararı (2026-12-18)

## Sorun
aday-175 iki ELLE seçilmiş vakadan (Karadeniz 6B4, İzmir 275 bın) türetilmişti;
fold-genellemesi ve rakam-karışımı n=2'den ölçülemiyordu. Ayrıca bu kayıt ilk kez
gösterdi: **aday-175 vakalarının sorguları sayısız olduğu için rakam-kanalı BM25'te
hiç yoklanmıyordu** — 6B4 hikâyesi süstü, ürün-sözcüğü ayırıyordu.

## Süit (tests/benchmark_ocr_rakam.py)
- 60 deterministik vaka, 6 desen-sınıfı: baglam-tek/cift (decoy'lar bölge+ürün+yıl
  PAYLAŞIR — ayırt-edici kanal yalnız sayı), katlanmaz9 (9→g), katlanmaz2 (2→B/Z —
  Karadeniz sınıfı), yil-tek (2O21), ters (bin→b0n).
- Sorgu GERÇEK sayıyı taşır (kullanıcı doğruladığı sayıyı yazar); kanıtta sayı
  Tesseract-tarzı bozuk; 2 rakam-paylaşan decoy + 61 dolgu sayfası.
- benchmark_synthetic_qa'nın mini-BM25'i (aynı katlamalı uzay) ile ölçer; --json,
  --taban, --gate kipleri.

## Ölçüm zinciri (süit-kendi-hataları dahil — kanıt kültürü)
1. v1 decoy'lar bağlamı paylaşmıyordu → hit@1=%100 (ölçüsüz süit); v2 ile sıkılaştırıldı.
2. v2'de sorgudan sayıyı koymayı atlamışım → %0; sorgu-sayısı eklendi → **TABAN %58
   hit@1 / MRR 0,73**.
3. Sınıf-ayrımı: katlanabilir sınıflar (0/1/5/6/8) 70-100%; **katlanmaz9 ve
   katlanmaz2 %0** (OCR_KATLAMA'da 9/2/3/7/4-yok); baglam-cift %70 (katlama-çakışması).

## İki aday-onarımın A/B kararı
| Aday | hit@1 | MRR | Karar |
|---|---|---|---|
| TABAN (bugünkü OCR_KATLAMA) | %58 | 0,73 | — |
| ÇOKLU-GÖSTERİM (belge-tarafı ters-genişletme, derinlik-1, yeniden-katlamalı) | %53→48 | 0,72 | **REDDEDİLDİ** |
| KATLAMA-GENİŞ (+9→g, 2→b, 7→t, 3→b, z→b — simetrik) | **%93** | **0,96** | **KABUL: aday-196'da uygulamaya** |

- Çoklu-gösterim (değer-listesindeki aday) bu biçimiyle **yanlış-eşleşme üretiyor**:
  decoy sayfaların varyant-token'ları sorgu-token'larına çakışıyor. Karar ölçümle
  verildi — tahminle değil. (Derinlik-2 / sorgu-tarafı genişletme denenmedi:
  maliyet-patlama + tek-yönlü-kayıp argümanı zaten çürümüştü.)
- Katlama-Geniş sınıf-bazında: katlanmaz9 0→100, yil-tek 70→100, katlanmaz2 0→90,
  baglam-tek 80→100, ters 100; **baglam-cift %70 (kalıntı)**.
- Kalıntı-kayıp iki köken: (a) **katlama-çakışması** — 106≡108 (6/8→b birleşmesi)
  idf'yi düşürür, kısa-decoy uzunluk-normalizasyonuyla geçer; tek-kanonik-katlamanın
  doğal sınırı, aşımı vektör-kanalı/puanlayıcı işi. (b) **1↔I bilinen-sınır** —
  I→i olarak katlanamaz (i çekirdek-harf; i→l Türkçeyi yok eder); süitte 1-varyantı
  l/L olarak temsil ediliyor, I-sınırı kayda alındı.

## Kapı
`--gate`: taban (uygulamanın bugünkü davranışı) hit@1≥%50, hit@5≥%95 +
katlama2 hedef-sütunu: overall hit@1≥%85, hit@5≥%95, MRR≥0,90; sınıf-eşikleri
(baglam-cift ≥%60 çakışma-sınırıyla). Eşikler 2026-12-18 ölçümüne kilitli.
Şu an ci_yerel'e BAĞLI DEĞİL — aday-196 (fold-benimseme) ile birlikte bağlanmalı.

## Sonraki adım (aday-196 — kullanıcı kararı)
`OCR_KATLAMA`'ya 9→g, 2→b, 7→t, 3→b, z→b eklemek: pipeline_signature değişir →
kullanıcı-indeksleri bir kez yeniden kurulur; aday-175 vakaları ve gerçek-derlem
sonra tekrar ölçülür (gerileme-gözcüsü: aday-189 kapıları).
