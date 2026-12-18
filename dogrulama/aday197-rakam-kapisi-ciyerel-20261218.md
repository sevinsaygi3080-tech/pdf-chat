# aday-197 — Rakam-kapısı ci_yerel'e bağlandı + AppImage tazelik-bekçisi kanıtı (2026-12-18)

## Karar
aday-195 kaydının açık-ucu kapanıyor: `tests/benchmark_ocr_rakam.py --gate`
(60 şablon-vaka, aday-196 benimsenme-eşikleri: hit@1 ≥%90 / MRR ≥0,90 /
sınıf-eşikleri) **ci_yerel.sh [4/5] benchmark-kapısı zincirine** eklendi —
gurultu'dan hemen sonra, gerçek-derlem'den önce. Zincir artık 9 benchmark:
sentetik QA + soru-tipi + OCR gürültü + **OCR rakam** + gerçek-derlem + fusion
+ anlam-semantik + havuz-vektör + performans. Getirme-kalitesi artık hem
harf- (gurultu) hem rakam-kanalında kapılı — aday-195'ün "kimse zorunlu
koşmuyor" bulgusu kapanıyor.

## Doğrulama
- `bash -n` sözdizimi OK; `ci_yerel.sh duman` koşumu: **benchmark 0 (130 sn)**
  — zincirdeki 9 kapının tamamı GATE OK; rakam-kapısı çıktısı:
  `GATE OK — rakam-karışım süiti eşiklerde (hit@1=93%, MRR=0.96)`.
- Benchmark-adımı süresi 102 → 130 sn (+%27): rakam-süitinin kapı-maliyeti
  ~28 sn — kabul.

## Kanıt-yan-ürün: AppImage tazelik-bekçisi çalışıyor
Duman-koşumunda `appimage-dumani` 0-sn-KIRMIZI aldı:
`HATA: BUILD-COMMIT 7cb4420 sonrasi src/ degisimi var (1 commit, ilk: ea820c8);
gomulu kod bayat.` — aday-196'da AppImage, commit'ten ÖNCE derlendiği için
gömülü-kod damgası bir-commit-bayattı ve bekçi bunu yakaladı. Sünger-değil:
bekçi tam işini yapıyor. Onarım: commit-SONRASI yeniden derleme
(BUILD-COMMIT=ea820c8) + kural kayda geçti: **AppImage'i commit'ten sonra
derle**, yoksa tazelik-bekçisi bir-commit-bayat KIRMIZI verir.

## Sonuç
- ci_yerel zinciri: 9 benchmark-kapısı + tam-suite + appimage-dumanı — yeşil
  (duman-koşumu kanıtı yukarıda; taze-AppImage ile appimage-dumani tekrar OK).
- Kayıt + WORKLOG + MANIFEST tazelendi; paket_dogrula OK.
