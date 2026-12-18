# aday-198 — Gurultu-regresyon bisect'i: suçlu aday-196'nın 3→b girdisi; çıkarıldı (2026-12-18)

## Soru
aday-196'da gurultu-kapısı kırmızı alınca floor "pin-çürümesi" gerekçesiyle
düşürülmüştü — bisect bu açıklamayı YANLIŞLADI. Suçlu-commit avı:

## Bisect (worktree-izole, 62 commit doğrusal-koşum)
```
7cb4420 aday-195 → Genel: pair@1=33.3%, pair@5=100.0%, MRR=0.611  ← son-iyi
ea820c8 aday-196 → Genel: pair@1=25.0%, pair@5=91.7%,  MRR=0.496  ← ilk-kötü
```
**Düşüş aday-196'nın fold-genişlemesinden.** aday-196 kaydındaki "eski-tabloyla
da özdeş/kırmızı" A/B'si GEÇERSİZDİ: `PYTHONPATH=/tmp/src_eski` ile eski-src
koşulmaya çalışılmış, ama süit kendi `sys.path.insert(0, src)`'i ile
çalışma-dizini-src'sini öne almış — iki koşum da YENİ tabloyu ölçmüş.
(Usul-dersi: PYTHONPATH-gölgeleme, süit-içi sys.path.insert'e karşı güçsüz;
eski-kod A/B'si yalnız worktree/checkout ile yapılmalı.)

## Girdi-bazlı duyarlılık (yen girdilerin her birini tek-tek çıkarma)
| Tablo | gurultu pair@5 | gurultu MRR | rakam hit@1 | rakam katlanmaz2 |
|---|---|---|---|---|
| TAM (5 yeni girdi) | %91,7 | 0,496 | %93,3 | %90 |
| 9→b-yok | %91,7 | 0,496 | — | — |
| **2→b-yok** | **%100** | **0,611** | **%73,3** | **%0** |
| 7→t-yok | %91,7 | 0,496 | — | — |
| **3→b-yok** | **%100** | **0,611** | **%95,0** | **%100** |
| z→b-yok | %91,7 | 0,496 | — | — |

Okuma:
- **2→b ŞART**: çıkarılması rakam'ı 73,3'e düşürüyor (Karadeniz 624/6B4 sınıfı
  katlanmaz2 %0). Gurultu-bedeli tek-başına görünmez ama 3→b ile birleşince
  çarpışma üretiyor.
- **3→b SAF-MALİYET**: '3'ün OCR-varyantları ('B','b') tr_lower+identity ile
  ZATEN 'b'ye iner — 3→b eşleşmeye hiç katkı-sız; yalnız rakam-tarafında
  2/6/8→b sınıfına bir girdi daha ekleyip idf'yi bozuyor. aday-195'ün A/B'si
  tabloyu BÜTÜN olarak sınamıştı; girdi-ayrımı hiç yapılmamıştı.
- Çıkarma kararı: **3→b kaldırıldı** → gurultu aday-176 seviyesine döndü
  (%100/0,611), rakam İYİLEŞTİ (%93,3→%95,0; katlanmaz2 %90→%100).
- 9→g, 7→t, z→b: gurultu'da bedava (etkisiz) — z→b'nin kelime-yüzü bedeli
  ('denib' pinleri) sürüyor ama rakam-kazancı z→b ile değil (bkz. 2→b);
  z→b'nin rakam-katkısı 6Z4-varyantı — pinli, kalıyor.

## Uygulanan değişiklikler
- `src/pdfchat_bm25_compat.py` + `src/pdfchat_history_search.py` (yedek-parite):
  OCR_KATLAMA'dan "3": "b" çıkarıldı (15 girdi); yorum düzeltildi.
- `tests/test_aday196.py`: ('324','b24') çifti kısıldan çıkarıldı; tablo-uzunluk
  16→15; açıklama-yorumlar aday-198'e güncellendi.
- `tests/benchmark_ocr_gurultu.py`: floor aday-176 orijinaline döndü
  (0,30/1,00/0,60) — geçici "pin-çürümesi" yorumu düzeltildi.
- `tests/benchmark_ocr_rakam.py`: eşik-yorumu güncellendi (%95,0 ölçümü).
- aday-196 kaydına DÜZELTME bölümü eklendi (kayıt-sessiz-yeniden-yazılmadı).

## Doğrulama (final tablo: 9g/2b/7t/zb)
- gurultu --gate: GATE OK — pair@1=33,3% / **pair@5=100,0% / MRR=0,611**
- rakam --gate: GATE OK — **hit@1=%95,0 / MRR=0,969**
- synthetic_qa --gate: GATE OK (%95,8); soru-tipi 48/48
- gerçek-derlem: %67,7 / %90,3 / 0,783 — değişmedi (tutarlı-fold nötrlüğü)
- test_aday196/176/182/bm25_rank_fallback/history_search: 58 passed
- '2021'→'bobl' (2→b) ve 'deniz'→'denib' (z→b) pinleri ETKİLENMEDİ (3→b yoktu).

## Kanıt-kültür çıkarımları
1. **Girdi-bazlı duyarlılık, tablo-düzeyi A/B'nin yerini tutmaz**: 5-girdilik
   bir genişlemede her girdi tek-tek ölçülmeli (aday-195'te kaçan şey bu).
2. **PYTHONPATH-eski-kod A/B'si güvenilmez**: süit-içi sys.path.insert gölgeler;
   worktree-kullan.
3. **Kapı-kırmızısı önce suçlu-tespiti, sonra eşik-kararı**: aday-196'daki
   hızlı-floor-düşürme, gerçek-regresyonu gizleyebilirdi (bu kez kendi
   bisect'imiz yakaladı).

## Nihai-kanıt (commit-sonrası yetkili-koşum)
AppImage commit-sonrası derlendi (BUILD-COMMIT=751ea5f, "duman testleri geçti");
`ci_yerel.sh tam`: **CI-YEREL YEŞİL — 9 benchmark-kapısı OK (250 sn) +
tam-suite 4132 passed / 0 FAILED (38dk) + appimage-dumani OK (51 sn)**
(ci-sonuclari/ci-olaylar.log, 2026-12-18 11:44-12:24).
