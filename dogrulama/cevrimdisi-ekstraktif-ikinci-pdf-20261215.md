# Çevrimdışı ekstraktif yol — ikinci PDF ölçümü, 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Kod değişmedi. Çevrimiçi yol koşulmadı.
Birinci PDF raporu: `cevrimdisi-ekstraktif-yeniden-olcum-20261215.md` (14/20).
İlk karşılaştırma: `cevrimdisi-ekstraktif-vs-cevrimici-20261215-tekrar.md`.

## Yöntem

- İkinci PDF: `Örgütlerin Psikanalizi.pdf`. 70 sayfa, 332.137 karakter.
- Birinci PDF: `Dirençlilikten Nefret Ediyorum.pdf`. 61 sayfa, 298.152 karakter.
- Aynı 10 soru tipi. Sorular bu kitaba uyarlandı. Tip karışımı aynıdır:
  NEDIR, NE_ZAMAN, KAC, KIM, NEDEN, NASIL, NEREDE, OZET, LISTE, GENEL.
- Çevrimdışı yol aynıdır: `pdfchat_yerel_anlam` + BM25.
- BM25 kurulumu 50 saniye sürdü. Ölçüm dışıdır.
- Puan kuralı aynıdır: tam doğru = 2, kısmi = 1, yanlış/boş = 0.

## Sonuç

| Soru tipi | PDF 1 (puan/yol) | PDF 2 (puan/yol) |
|---|---|---|
| nedir | 2 / anlama | 1 / anlama |
| ne-zaman | 1 / anlama | 0 / anlama |
| kaç | 2 / anlama | 0 / anlama |
| kim | 1 / anlama | 1 / anlama |
| neden | 1 / anlama | 1 / anlama |
| nasıl | 2 / anlama | 2 / anlama |
| nerede | 1 / anlama | 1 / anlama |
| özet | 2 / anlama | 2 / anlama |
| liste | 1 / anlama | 0 / anlama |
| genel | 1 / klasik | 1 / klasik |
| **Toplam** | **14/20** | **9/20** |

## Gözlemler

- **Algı 10/10 doğru.** İki PDF'te de soru tipleri doğru algılandı.
  Yol seçimi de aynıdır: 9 soru anlama yolu, 1 soru (genel) klasik yol.
- **Puan 14/20 → 9/20 düştü.** Fark puanlama ağırlıklıdır, algı değil.
- **Nedir 2 → 1.** PDF 2'de tanım cümlesi var (s. 40). Ama seçki önce
  yayın bilgisi ve içindekiler cümleleriyle doluyor. Tanım arkada kalıyor.
- **Ne-zaman 1 → 0.** Tarihli cümleler bulundu (1959, 1951, 1953, 1948).
  Ama sorulan "kitabın ilk yayın tarihi" (1978, s. 1) seçkide yok.
- **Kaç 2 → 0.** Sayı cümleleri bulundu. Ama gerçek sayı sorulmadı:
  metinde "psikanaliz" 38 kez geçiyor. Cevap bu sayıyı vermiyor.
- **Liste 1 → 0.** Bölüm başlıkları yerine yayın bilgisi blokları seçildi.
- **NEDEN 1 → 1.** Yeni kural çalıştı. Cevap tek cümle (335 karakter).
  Önceki dolu liste (14 cümle) gitti. Cümle kısmen ilgili: savunma
  teknikleri vurgusu var. Ama "neden savunur" sorusunu tam karşılamıyor.
- **Nasıl 2, özet 2 aynı kaldı.** İki PDF'te de doğru cümleler seçildi.

## Sonuç: genelleniyor mu?

- **Hayır, tek PDF sonucu genellenmiyor.** Aynı kod, aynı soru tipleri:
  PDF 1'de 14/20, PDF 2'de 9/20.
- **Algı katmanı genelleniyor.** 10/10 tip doğru, yol seçimi kararlı.
  Bu, soru tipi desenlerinin PDF'ten bağımsız çalıştığını gösterir.
- **Puan genellenmiyor.** Fark, seçkinin içeriğinden geliyor. PDF 2'nin
  ilk sayfaları yayın bilgisi ve içindekiler blokları içeriyor. Bu bloklar
  kök örtüşmesi yüksek olduğu için seçkiyi dolduruyor.

## Notlar

- Hız: ortalama 0,22 saniye. PDF 1 ile aynı mertebe.
- BM25 kurulumu: PDF 2'de 50 saniye. PDF 1'de 65 saniye.
