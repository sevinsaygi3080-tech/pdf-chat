# OCR gürültü getirme benchmark'ı — taban çizgisi, 2026-12-16

`tests/benchmark_ocr_gurultu.py` ilk ölçümü. aday-175 (i/ı katlaması)
değerlendirmesini el seçimi 2 vakadan, tohumlu şablon-üretilmiş süite taşır:
her vakada OCR-bozuk kanıt sayfası + temiz decoy sayfası vardır.

## Kurulum

- Tohum 175; %12 bozulma oranı (uygun karakter başına); deterministik ve
  çevrimdışı — model/ağ çağrısı yok.
- 40 arka-plan sayfası + vaka başına kanıt+decoy = 160 sayfa.
- 3 karışım ailesi × 20 konu = 60 sorgu:
  - `harf`  : Türkçe harf karışmaları (ı↔i, ş↔s, ğ↔g, ç↔c, ö↔o, ü↔u)
  - `rakam` : rakam/harf karışmaları (0↔O, 1↔l, 5↔S, 6↔b, 8↔B)
  - `karma` : ikisi birden

## Sonuçlar — backend=bm25s 0.2.14 (CI-python, `.venv`)

| Aile   | n  | pair@1 | pair@5 | MRR   |
|--------|----|--------|--------|-------|
| harf   | 20 | %40,0  | %80,0  | 0,558 |
| rakam  | 20 | %35,0  | %80,0  | 0,575 |
| karma  | 20 | %25,0  | %70,0  | 0,450 |
| **Genel** | 60 | **%33,3** | **%76,7** | **0,528** |

@5'i kaçıran 14 vaka: ocr-harf-01/08/11/19, ocr-rakam-03/04/11/19,
ocr-karma-00/06/10/12/14/17 (hepsi rank=None — kanıt ilk 5'te yok).

Yedek-backend (stdlib-bm25-fallback; bm25s'siz ortam) kıyası: Genel
%33,3/%75,0 MRR 0,518 (harf %70/%70, rakam %20/%80, karma %10/%75).
İki backend de pair@1'de zayıf; taban çizgisi bm25s satırıdır (CI backend'i).

## Yorum

- aday-175 katlaması yalnız ı↔i dilimini emer; ş/s, ğ/g, ç/c, ö/o, ü/u
  dilimleri ile `rakam` ailesi bilinen boşluktur — benchmark bunu ölçmek
  içindir, el-seçimi örnek artık gerekmez.
- `karma` en zayıf aile (%25 pair@1): iki karışımın bileşkesi token-benzerliğini
  en çok bozan durum.
- Sonuçlar koşumdan koşuma sabittir (tohum 175; iki backend'de de tekrarlandı).

## Kapı kararı

Bu süit **henüz CI kapısı değil**. Sıralama: (1) taban çizgisi bu kayıtla
sabitlendi; (2) harf/rakam karışımını emen normalizasyon (aday önerisi:
tokenize öncesi harita-tabanlı katlama veya çift-katlamalı tarama) ölçülür;
(3) düzeltmenin kanıtlanmış seviyesinde `--gate` eşikleri yazılıp
`scripts/ci_yerel.sh`'a [4/5] benchmark-kapısına eklenir.

Bu tarihte doğrulanan kapılar: `benchmark_synthetic_qa.py --gate` ve
`benchmark_soru_tipi.py --gate` hem `.venv` (bm25s) hem fallback python ile
GATE OK — `ci_yerel.sh` [4/5] adımı eşikleri koruyor.

## aday-176 katlaması — kapıya bağlandı (aynı gün, 2. ölçüm)

(2). adım tamamlandı: `pdfchat_bm25_compat.OCR_KATLAMA` tablosu kök
ÇIKTISINA uygulanır (aday-175 noktasının genişlemesi): ş→s, ğ→g, ç→c, ö→o,
ü→u ve rakam-şaşması 0→o, 1→l, 5→s, 6→b, 8→b. Sorgu ve derlem aynı
katlamalı kök uzayında buluşur; `pipeline_signature` _tokenize kaynağını
hash'lediği için indeks-önbelleği otomatik geçersizleşir.

| Aile   | aday-175 (bm25s) | aday-176 (bm25s) | aday-176 (stdlib) |
|--------|------------------|-------------------|-------------------|
| harf   | %40 / %80 / 0,558 | %40 / **%100** / 0,625 | **%100** / %100 / 1,000 |
| rakam  | %35 / %80 / 0,575 | %40 / **%100** / 0,667 | %0 / **%100** / 0,500 |
| karma  | %25 / %70 / 0,450 | %20 / **%100** / 0,542 | %0 / **%100** / 0,333 |
| **Genel** | %33,3 / %76,7 / 0,528 | %33,3 / **%100** / **0,611** | %33,3 / **%100** / 0,611 |

(rank_bm25-fallback motoru da bm25s ile aynı: %33,3/%100/0,611.)

- **pair@5 üç motorda da %100** — @5 kaçırılan 14 vaka sıfırlandı.
- **MRR 0,528→0,611.** pair@1 değişmedi (%33,3): temiz decoy, bozuk kanıtı
  birebir-eşleşme tercihiyle geçmeye devam ediyor — havuz metriği olan
  pair@5 bu yüzden kapı metriğidir; pair@1 iyileştirmesi ayrı aday konusu.
- Aile dağılımı motora göre değişiyor (stdlib'de harf %100, rakam/karma %0)
  ama Genel metrikler üçünde de aynı; kapı bu yüzden Genel'e pinli.

### Kapı eşikleri (benchmark_ocr_gurultu.py --gate)

Üç motorun ortak kanıtlanmış tabanı: `overall_pair_at_1 ≥ 0,30`,
`overall_pair_at_5 ≥ 1,00`, `overall_mrr ≥ 0,60`.
`ci_yerel.sh` [4/5] adımı artık üç kapıyı da koşar.

### Pin testleri

`tests/test_aday176.py` (17 test): karışım-sınıfı birleşimi, fast/fallback
aynı kök uzayı, rakam-karışımlı OCR kanıtının getirilmesi. aday-175 pinleri
yeni kök uzayına çevrildi: `iç→ic`, `müdür→mudur`, `müzik→muzik`,
`müze→muze`, `iğdir→igdir` (test_zeyrek, test_bm25_surface_stopwords,
test_bm25_question_particles).

### Kalan bilinen boşluk

pair@1'de decoy-öncelik: bozuk kanıt, temiz ama farklı içerikli decoy'a
karşı BM25'te birebir eşleşme yüzünden kaybediyor. Çare katlama değil
(skorlama sorunu); ayrı aday.
