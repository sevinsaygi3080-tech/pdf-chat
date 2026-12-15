# Çevrimdışı ekstraktif yol — NEDEN yeniden ölçümü, 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Kod değişmedi. Çevrimiçi yol koşulmadı.

## Yöntem

- PDF: `Dirençlilikten Nefret Ediyorum.pdf`. 61 sayfa.
- Aynı 10 soru. Aynı çevrimdışı yol: `pdfchat_yerel_anlam` + BM25.
- BM25 kurulumu 65 saniye sürdü. Ölçüm dışıdır.
- Puan kuralı aynıdır: tam doğru = 2, kısmi = 1, yanlış/boş = 0.

## Sonuç

| Soru tipi | Eski puan | Yeni puan |
|---|---|---|
| nedir | 2 | 2 |
| ne-zaman | 1 | 1 |
| kaç | 2 | 2 |
| kim | 1 | 1 |
| neden | 1 | 1 |
| nasıl | 2 | 2 |
| nerede | 1 | 1 |
| özet | 2 | 2 |
| liste | 1 | 1 |
| genel | 1 | 1 |
| **Toplam** | **14/20** | **14/20** |

## NEDEN sorusu

- **NEDEN puanı değişmedi: 1/2.** Ama sıra değişti.
- Önce: ilgisiz "çünkü" cümleleri (s. 13, s. 24) en üstteydi.
- Şimdi: ilgili "bu yüzden" cümlesi (s. 4) ilk sırada.
- Liste hâlâ gürültülü. Nedeni tek başına açıklamıyor. Puan o yüzden 1 kaldı.

## Notlar

- 10 sorudan 9'u bire bir aynı cevap verdi. Yalnız NEDEN sırası değişti.
- Hız: ortalama 0,14 saniye.
