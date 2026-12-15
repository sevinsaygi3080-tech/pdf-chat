# Öğrenen puanlayıcı — ilk ölçüm, 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Çevrimiçi yol koşulmadı.

## Yöntem

- Motor: `pdfchat_yerel_anlam` + küçük lojistik puanlayıcı.
- Puanlayıcı: 11 özellik, numpy ile eğitildi. Yeni bağımlılık yok.
- Eğitim: iki kitabın metninden 118 örnek (en iyi 3 / en kötü 3 cümle).
- Eğitim doğruluğu: 111/118 = %94.
- Model dosyası: `src/pdfchat_puanlayici.json` (488 bayt).

## Sonuç

| PDF | Kurallı yol | Öğrenen puanlayıcı |
|---|---|---|
| `Dirençlilikten Nefret Ediyorum.pdf` (61 sayfa) | 14/20 | **13/20** |
| `Örgütlerin Psikanalizi.pdf` (70 sayfa) | 9/20 | **9/20** |

## Gözlemler

- **NEDIR (PDF 1): 2 → 1.** Önce tanım cümlesi ilk sıradaydı.
  Şimdi tanım cümlesi listede geriye düştü. İlk üç cümle tanım değil.
- **NEDEN (PDF 1 ve PDF 2): 1 → 1.** Cevap kısa kaldı.
  Yalnız işaretli cümleler kaldı (4 cümle). Önce 14 cümle vardı.
- **Diğer tipler aynı kaldı.** Ne-zaman, kaç, kim, nasıl, nerede,
  özet, liste, genel puanları değişmedi.
- **Hız aynı:** ortalama 0,10 → 0,09-0,12 saniye.

## Sonuç

- Öğrenen puanlayıcı toplam puanı yükseltmedi.
- Kazanç: NEDEN cevabı kısa kaldı. Puanlayıcı sıralamayı bozdu mu
  diye NEDIR'de bir kayıp oldu.
- Bu sürüm varsayılan olarak açık değildir. Model dosyası
  kaldırılırsa kurallı yol aynen çalışır.
- İyileştirme için veri gerekir: kullanıcı geri bildirimi ve
  doğru cümle işaretleri.

## Sürüm kilidi (2026-12-15 eki)

- Sevk edilen model dosyası `src/pdfchat_puanlayici.json` SHA-256 ile
  testlere kilitlendi: `tests/test_ogrenen_puanlayici.py::
  test_sevkedilen_model_kimligi` (0795c43c…e148e) ve yükleme/tutarlılık
  testi. Model yeniden eğitilirse test bilinçli bozulur; yeni ölçüm bu
  dosyaya eklenip kilit güncellenmelidir.
