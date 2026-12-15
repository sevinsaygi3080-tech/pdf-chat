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
  ocr n=2 %50/%100 MRR 0,750 (aday-175 öncesi: %0/%100 MRR 0,500).

## Sonuç

- Tip yönlendirmesi etiketli sette %100; getirme metriği önceki seviyesini
  koruyor. Bundan sonraki tip/getirme değişiklikleri bu iki benchmarkı
  referans almalı.
- **aday-175 (2026-12-15): OCR i/ı katlaması eklendi** — `BM25PageIndexFast`
  ve fallback `BM25PageIndex` `_tokenize`, kök ÇIKTISINA ı→i katlaması
  uyguluyor (girdiye değil: kökleyici gerçek Türkçe yüzeyi görür,
  '-lığı/-lar' ek desenleri bozulmaz). Sorgu ve derlem aynı katlamalı kök
  uzayında buluşur: 'fındık'/'findık' → 'findik', 'zeytin'/'zeytın' → 'zeyt'.
  Karadeniz OCR vakası 1. sıraya taşındı; token-sözleşmesi sabitleyen
  testler katlamalı kök biçimlerine ('varlik', 'misir', 'kiyisi', 'iğdir')
  güncellendi.
- **Kalan OCR boşluğu (İzmir vakası, 2. sırada — gap 0,23)**: kanıt sayfası
  katlamayla 'zeyt'×2 içerirken decoy 'zeyt'×1; ancak decoy 14 token ile daha
  kısa ve 5 ayrık sorgu-kökünün 4'ünde eşit — b=0,75 uzunluk-normu 4 ortak
  terimi decoy lehine çeviriyor, tf=2 doyması bunu karşılamıyor. Duyarlılık:
  b=0,5 (k1=1,2/1,5) İzmir'i 1. sıraya taşıyor, native/table sapmıyor —
  ama global bir BM25 parametresi 2 vakalık sentetik sete göre ayarlanmadı;
  gerçek-derlem doğrulaması olan ayrı iş olarak açık.
- **Windows-EXE (Docker) doğrulaması ENGELLİ**: bookworm/wine 8.0 msiexec'te
  'Unhandled stack overflow' (ilk MSI, 1,5 sn); trixie/wine 10.0 aynı adımda
  sessiz rc=1. MSI-ayıklama (msi_cikar.py) ve wineprefix sağlam; arıza
  msiexec kurulum-adımında. Kök-cause için etkileşimli wine teşhisi veya
  gerçek-Windows-koşturucusu gerekli; Dockerfile kanıtlanmış bookworm
  yapılandırmasında tutuldu (yalnız python3-minimal→python3 düzeltmesi).
