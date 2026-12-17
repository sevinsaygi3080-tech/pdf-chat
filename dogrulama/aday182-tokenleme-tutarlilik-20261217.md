# aday-182 — Tokenleştirme tutarlılık denetimi

**Tarih:** 2026-12-17 · **Karar: KABUL — 3 sapma onarıldı, birleşim testi pin'lendi**

## Görev

"Sıradaki işler" 6: depoda en az dört ayrı Türkçe küçültme/tokenize noktası;
aday-175 katlamasının yalnız BM25'e uygulanması ayrışmanın ilk bedeliydi.
Tek paylaşılan yardımcıya toplama + birleşim testi.

## Envanter (7 nokta)

| # | nokta | küçültme | katlama | durum |
|---|---|---|---|---|
| 1 | BM25 `_tokenize` (v44:11993 + merged:2241) | tr_lower ✓ | OCR_KATLAMA ✓ (aday-175/176) | tutarlı — pipeline_signature pin'li, dokunulmadı |
| 2 | soru-tipi desenleri + anlam özellikleri (yerel_anlam:283,355,72) | tr_lower ✓ | — | tutarlı |
| 3 | history_search | tr_lower ✓ | **✗ yoktu** | **onarıldı** (aday-182) |
| 4 | puanlayıcı `ozellikler` (ogrenen_puanlayici:41) | **✗ çıl `.lower()`** | — | **onarıldı** (aday-182) |
| 5 | TurkishNormalizer (merged:1551) | tr_lower ✓ | **✗ yoktu** | **onarıldı** (aday-182) |
| 6 | `_tokenize_for_tfidf` (merged:4559, intent) | `.lower()` + kendi ASCII-katlaması | kendi yolu | tasarım-farkı — dokunulmadı (SHA-kilitli TF-IDF vocab riski; İ yolu 'i̇'→'i' temizliğiyle zaten çözülüyor) |
| 7 | v44 tr_lower ImportError-yedeği (v44:11712) | merged ile aynı formül | — | tutarlı — pin'li, dokunulmadı |

## Onarılan 3 sapma + kanıtları

### 1. Puanlayıcı: çıl `.lower()` — neden_isareti büyük-harf yüzeyde 0

`'İ'.lower()` → 'i̇' (i + U+0307, 2 kr) → `nedeniyle|dolayı` desenleri kırılıyor:

```
öncesi: 'BU NEDENİYLE plan gecikti.' → neden_isareti=0.0  ('bu nedeniyle' → 1.0)
sonrası: 1.0
```

`dusuk = tr_lower(cumle)` (merged tek-kaynağı; ImportError-yedekli).

### 2. History-search: OCR-katlamasız — 'Findık' içeriği 'Fındık' sorgusuyla eşleşmez

aday-175 katlaması yalnız BM25'e uygulanmıştı; geçmiş-sohbet araması katlamasız:

```
öncesi: content "…Findık hasadı…" × sorgu "Fındık" → []
sonrası: [(0, 1, 8)] — '2021'×'2O2l' de eşleşir; konum haritası hizalı
        (tablo 1:1, kaynak-ofset korunur, özgün yüzey snippet'te)
```

`needle` ve `hay` karakter-başına `OCR_KATLAMA` (pdfchat_bm25_compat'tan;
ImportError-yedek tablo). `_esle`'nin uyumsuzluk-guard'ı katlamalı
kıyasla güncellendi.

### 3. TurkishNormalizer: aday-175 ile kırılan BM25-paritesi

Sınıf sözleşmesi "BM25PageIndexFast._tokenize ile TAM AYNI pipeline" —
aday-175/176 katlamayı BM25'e ekleyince normalizer geride kaldı:

```
öncesi: 'fındık' → ['fındık']   (BM25: ['findik'])
sonrası: ['findik']; '6B4'/'6b4' → ['bb4'] (Karadeniz vakası)
```

`tokens.append(stem.translate(OCR_KATLAMA))` — stop süzgeci gerçek kökle,
katlama kök çıktısında (BM25 ile aynı sıra). Not: SemanticSearchEngine
canlı-uygulamada kullanılmıyor (yalnız test_models) — ölü-yol söz-onarımı.

## Birleşim testi

`tests/test_aday182.py` (7 pin, hepsi geçti): adversarial alfabe (İ/I/Ş/Ğ/Ç/Ö/Ü
→ tek harf, birleşik-nokta yok), katlama 1:1-uzunluk güvencesi, kanonik çiftler
(fındık/findık, yağ/yag, 2021/2O2l, 6B4/6b4), history OCR-bulma + konum-haritası,
puanlayıcı İ-yüzeyleri, normalizer paritesi.

Etkilenen mevcut testler yeşil: test_history_search + test_ogrenen_puanlayici +
test_standart_uyumu + test_aday90o → 36 passed, 1 skipped. ruff temiz.

## Kapılar

- `benchmark_puanlayici.py --gate`: **GATE OK** — değerler değişiklik-öncesiyle
  birebir aynı (kapalı 0,835 → açık 0,831; aynı tek çift kitap1 s.23). Özellik
  düzeltmesi altın-set ölçümünü kıpırdatmıyor; yalnız büyük-harf yüzeyleri
  düzeltiyor (pin'li).
- `benchmark_anlam_semantik.py --gate`: semantik-yol kodu aday-182'de
  **değişmedi** (diff: yalnız ogrenen_puanlayici + history_search + merged/
  TurkishNormalizer). Kapının sıcak-kasa marker'ı (tests/.anlam_vektor_cache/
  kapsama.json) 2026-12-17 gecesi iki kez silindi; **kök-neden teşhis edildi**:
  00:50'de başlatılan tam-süit pytest koşumunun bash-sarmalayıcısı öldürülmüş
  ama python-yetimi 3,5 saat daha koşmuş ve içindeki bir-iki test kasa
  dizinini siliyormuş (silme, yetim öldürülünce durdu; izleyici-dosyasıyla
  doğrulandı). Yetim öldürüldü; kasa yeniden dolduruldu (276 sn — tahminden
  çok daha hızlı) ve `--gate --gate-onbellek-ister` **GATE OK** verdi
  (75,3/86,0/0,831; ilk-madde 47,3 — aday-181 doğrulamasıyla birebir).

## Kalan risk (kayda geçti, kapsam-dışı)

- `extract_summary.py:54,86,112`: kendi İ-öncesi-translate'i var; satır-özet
  eşleşmesi kendi içinde tutarlı.
- `finans_dogrulama.py:159,278`: 'TAKSİT'.lower() → 'taksi̇t' (i̇) deseni
  kaçırabilir — modülün kendi İ-güvenli yardımcısı (45. satır) var ama o iki
  nokta çıl-lower. Ayrı aday.

## Dosyalar

- `src/pdfchat_ogrenen_puanlayici.py` — tr_lower (aday-182)
- `src/pdfchat_history_search.py` — OCR_KATLAMA (aday-182)
- `src/merged_auxiliary_modules.py` — TurkishNormalizer katlama (aday-182)
- `tests/test_aday182.py` — 7 pin
- `dogrulama/aday182-tokenleme-tutarlilik-20261217.md` — bu kayıt
