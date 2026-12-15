# sklearn çevrimdışı karşılaştırma — 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Ürün koduna dokunulmadı.
Çevrimiçi yol koşulmadı.

## Yöntem

- Aynı 118 örnek kullanıldı. Örnekler `scripts/egit_puanlayici.py`
  mantığıyla yeniden kuruldu: iki PDF metninden, her soru için
  en iyi 3 ve en kötü 3 cümle. Doğrulama: `örnek: 118`.
- Aynı iki PDF kullanıldı:
  `Dirençlilikten Nefret Ediyorum.pdf` (61 sayfa) ve
  `Örgütlerin Psikanalizi.pdf` (70 sayfa).
- Aynı 10'ar soru kullanıldı. Liste `/tmp/offline_learn.py`
  içindeki Q1 ve Q2 ile bire bir aynıdır.
- Karşılaştırılan modeller aynı 11 özelliği kullandı:
  mevcut numpy lojistiği, sklearn lojistiği (ölçekli),
  sklearn RandomForest (300 ağaç), sklearn
  HistGradientBoosting.
- sklearn yalnız `.venv` içine geçici kuruldu (1.10.0).
  `requirements.txt` değişmedi. Çalışma anı kodu değişmedi.
- Puanlama kuralı: tam doğru = 2, kısmi = 1, yanlış/boş = 0.
  Puanlar yalnız gövdedeki `•` cümlelerinden verildi.
  Kurallı yol bu ölçümde PDF 1'de 14/20 ve PDF 2'de 9/20 verdi.
  Bu değerler eski raporlarla aynıdır.

## Çapraz doğrulama (118 örnek, grup = soru)

Grup, aynı sorunun örneklerini aynı katmanda tutar.
Model görmediği sorunun cümlelerini sınar.

| Bölme | Model | Doğru | Doğruluk | AUC | Log-loss |
|---|---|---|---|---|---|
| GroupKFold (5) | numpy lojistiği (mevcut) | 109/118 | %92,4 | 0,943 | 0,298 |
| GroupKFold (5) | sklearn lojistiği | 111/118 | %94,1 | 0,963 | 0,221 |
| GroupKFold (5) | sklearn RandomForest | 110/118 | %93,2 | 0,961 | 0,233 |
| GroupKFold (5) | sklearn HistGradientBoosting | 112/118 | %94,9 | 0,968 | 0,249 |
| Leave-One-Group-Out | numpy lojistiği (mevcut) | 109/118 | %92,4 | 0,944 | 0,293 |
| Leave-One-Group-Out | sklearn lojistiği | 109/118 | %92,4 | 0,968 | 0,224 |
| Leave-One-Group-Out | sklearn RandomForest | 111/118 | %94,1 | 0,964 | 0,214 |
| Leave-One-Group-Out | sklearn HistGradientBoosting | 112/118 | %94,9 | 0,972 | 0,234 |

Tam eğitim doğruluğu (aynı 118 örnek):
numpy 111/118, sklearn lojistiği 111/118,
RandomForest 113/118, HistGradientBoosting 113/118.

## Uçtan uca sonuç (aynı 10 soru, aynı puan kuralı)

| Yapılandırma | PDF 1 | PDF 2 | Değişen cevap sayısı |
|---|---|---|---|
| Kurallı yol | 14/20 | 9/20 | — |
| numpy lojistiği (mevcut) | **13/20** | **9/20** | PDF 1: 9/10, PDF 2: 8/10 |
| sklearn lojistiği | **13/20** | **9/20** | PDF 1: 8/10, PDF 2: 8/10 |
| sklearn RandomForest | **13/20** | **9/20** | PDF 1: 8/10, PDF 2: 9/10 |
| sklearn HistGradientBoosting | **13/20** | **9/20** | PDF 1: 9/10, PDF 2: 9/10 |

"Değişen cevap sayısı" kurallı yola göre metni değişen soru sayısıdır.

## Gözlemler

- **Toplam puan hiç yükselmedi.** Dört öğrenen model de
  PDF 1'de 13/20, PDF 2'de 9/20 verdi. Kurallı yol 14/20 ve 9/20 dir.
  Kaybedilen tek puan her modelde NEDIR sorusudur (PDF 1).
- **NEDIR (PDF 1): 2 → 1.** Kurallı yol tanım cümlesini ilk sıraya
  koydu (s. 7). Dört model de ilk sırayı değiştirdi. Tanım cümlesi
  geriye düştü. İlk üç cümle tanım olmadı.
- **NEDEN aynı kaldı: 1/2.** İlgili "bu yüzden" cümlesi (s. 4)
  her modelde ilk sırada kaldı. PDF 2'de ilgili cümle
  (s. 66) RandomForest ve HistGradientBoosting'de ilk sırayı
  kaybetti. Puan yine de 1 kaldı.
- **Diğer tipler aynı kaldı.** Ne-zaman, kaç, kim, nasıl,
  nerede, özet, liste, genel puanları değişmedi.
- **Hız büyüdü.** Ortalama süreler: kurallı 0,12-0,15 sn,
  numpy 0,07-0,09 sn, sklearn lojistiği 0,10-0,13 sn,
  RandomForest 5,50-6,65 sn, HistGradientBoosting 0,28-0,34 sn.
  RandomForest aday başına tek tek çağrıldı. Bu yüzden yavaştır.
  Toplu çağrı hızı azaltır. Ama puan kazancı yoktur.

## Sonuç

- sklearn bu veri ve bu özelliklerle daha iyi motor vermedi.
- Çapraz doğrulamada küçük kazanç var. En çok 3 örnek farkı var.
  Bu fark, uçtan uca cevap puanına yansımadı.
- Sorun araç değildir. Sorun veri ve özellik sayısıdır.
  118 örnek ve 11 özellik ile sınır aşılamadı.
- Gerçek kazanç için etiketli veri gerekir:
  kullanıcı geri bildirimi ve doğru cümle işaretleri.
  Ayrıca soru ile cümle arasındaki anlam benzerliği gerekir.
- Ürün kodu değişmedi. sklearn `requirements.txt` içine girmedi.
  Bu karşılaştırma yalnız geçici ölçümde kaldı.
