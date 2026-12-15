# Çevrimdışı ekstraktif yol — yeniden ölçüm, 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Kod değişmedi. Çevrimiçi yol koşulmadı.

## Yöntem

- PDF: `Dirençlilikten Nefret Ediyorum.pdf`. 61 sayfa.
- Aynı 10 soru. Aynı çevrimdışı yol: `pdfchat_yerel_anlam` + BM25.
- BM25 kurulumu 79 saniye sürdü. Ölçüm dışıdır.
- Puan kuralı aynıdır: tam doğru = 2, kısmi = 1, yanlış/boş = 0.

## Sonuç

| Soru tipi | Algı | Yol | Eski puan | Yeni puan |
|---|---|---|---|---|
| nedir | NEDIR | anlama | 2 | 2 |
| ne-zaman | NE_ZAMAN | anlama | 1 | 1 |
| kaç | KAC | anlama | 2 | 2 |
| kim | KIM | anlama | 1 | 1 |
| neden | NEDEN | anlama | 0 | 1 |
| nasıl | NASIL | anlama | 2 | 2 |
| nerede | NEREDE | anlama | 0 | 1 |
| özet | OZET | anlama | 2 | 2 |
| liste | LISTE | anlama | 1 | 1 |
| genel | GENEL | klasik | 1 | 1 |
| **Toplam** | | | **12/20** | **14/20** |

## Notlar

- Puan değişti: 12/20 → 14/20. Fark +2.
- NEDIR ve NEREDE artık doğru algılanıyor. İki soru da anlama yolundan geçiyor.
- Neden ve nerede 0'dan 1'e çıktı. İkisi de hâlâ kısmi cevap veriyor.
- Yeni cevaplar bir önceki tekrar ölçümüyle bire bir aynıdır (10/10).
  Kod değişmediği için sonuç değişmedi.
- Hız: ortalama 0,20 saniye. Aralık 0,04-0,96 saniye.
