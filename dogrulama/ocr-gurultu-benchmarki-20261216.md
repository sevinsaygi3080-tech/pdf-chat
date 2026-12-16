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
