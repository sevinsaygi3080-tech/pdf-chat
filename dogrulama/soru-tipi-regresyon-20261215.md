# Soru-tipi yönlendirme — toplu regresyon ölçümü, 2026-12-15

Bu rapor, ardışık soru-tipi düzeltmelerinin ("nedeni nedir" → NEDEN;
"neresinde" ve "kaçıncı bölümde" → NEREDE; "hangi bölümünde";
"ne demektir" → NEDIR) **hepsi bir aradayken** ilk toplu ölçümüdür.
Çevrimiçi yol koşulmadı; ölçüm tamamen deterministik ve çevrimdışıdır.

## 1. Soru-tipi yönlendirme (`tests/benchmark_soru_tipi.py`)

Etiketli 48 sorguluk set (10 tip; düzeltilmiş kalıplar + gündelik kalıplar):

- **Ölçüm sonrası: 48/48 = %100** (tip başına ayrıntı betik çıktısında).
- Ölçüm öncesi sonda: 36/40 — dört gerçek kapsam boşluğu bulundu ve
  kapatıldı (`pdfchat_yerel_anlam._SORU_DESENLERI`, tek-satır desenler):
  1. `hangi yılda` / `hangi dönemde` → GENEL'e düşüyordu; NE_ZAMAN deseni
     ek/dur eklerini (yılda, dönemde, yılında, ayda…) kapsayacak genişletildi.
  2. `kaçıncı deney` → GENEL'e düşüyordu; KAC'a `kaçıncı <sözcük>` deseni
     eklendi — yer-sözcükleri (bölümde/sayfada/kısımda) önden-bakışla hariç
     tutuldu, böylece "kaçıncı bölümde → NEREDE" düzeltmesi bozulmadı.
  3. `maddeleri sırala` ve `bir liste ver` → GENEL'e düşüyordu; LISTE'ye
     `sırala` ve `liste` desenleri eklendi.
- Düzeltilen desenlerle mevcut test paketi (yerel-anlam + çevrimdışı akışlar,
  227 test) sapma göstermedi.

## 2. Sentezik kanıt-getirme (`tests/benchmark_synthetic_qa.py`)

- 69 sayfa, 24 sorgu; backend=bm25s; indeks 0,046 s.
- Altın sayfa+kanıt çifti: **hit@1=%91,7, hit@5=%100, MRR=0,958**.
- native n=20 %100/%100 MRR 1,000; table n=2 %100/%100 MRR 1,000;
  ocr n=2 %0/%100 MRR 0,500 (OCR bozukluklu iki zorlu durum; ikisi de @5'te
  bulunuyor, ilk sıradaki karışıklık bilinen OCR kafa-karışıklığıdır).

## Sonuç

- Tip yönlendirmesi etiketli sette %100; getirme metriği önceki seviyesini
  koruyor. Bundan sonraki tip/getirme değişiklikleri bu iki benchmarkı
  referans almalı.
- OCR ilk-sıra karışıklığı (n=2) bilinen boşluk olarak açık duruyor; ayrı iş.
