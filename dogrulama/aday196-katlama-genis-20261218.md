# aday-196 — Katlama-Geniş benimsenmesi: OCR_KATLAMA'ya 9→g, 2→b, 7→t, 3→b, z→b + imza-içerik düzeltmesi (2026-12-18)

## Karar (aday-195'ten taşınır)
aday-195 süitinin ölçümlü kararı uygulamaya alındı: `pdfchat_bm25_compat.OCR_KATLAMA`
tablosuna **9→g, 2→b, 7→t, 3→b, z→b** eklendi (TABAN %58 → GENİŞ %93 hit@1, 60 vaka;
MRR 0,73 → 0,96). `pdfchat_history_search`'ün tek-başına-koşum yedeğine aynı 5 girdi
(parite — kopya sapması yasak). `src/merged_auxiliary_modules` zaten bm25_compat'tan
import ediyor; ek kopya yok (tarama: `"0": "o"` yalnız iki dosyada).

## KRİTİK BULGU: pipeline_signature bayat-indeks açığı
İmza eskiden yalnız `_tokenize`'ın **kaynak-metnine** bakıyordu; katlama tablosu
sözlük-değeri olduğu için tabloyu değiştirmek kaynak-metni aynı tutar ve **bayat
indeks "geçerli" sayılırdı** — kullanıcı, genişlemenin hiç uygulanmadığı bir indeksle
kalırdı ve bunu kimse fark etmezdi. Düzeltme: imza settings-dict'ine
`'ocr_katlama': sorted((k, v) for k, v in OCR_KATLAMA.items())` eklendi (içerik-imza).
JSON-serialize + determinizm + tek-değer-değişim-duyarlılığı test_aday196'da pinli.
Not: tablo anahtarları int (maketrans); (k, v)-çiftleri JSON'a array olarak yazılır.

## Benimsenme-ölçümü (uygulama tablosuyla, tümü deterministik/çevrimdışı)
| Süit | Eski tablo | Yeni tablo (geniş) | Yorum |
|---|---|---|---|
| benchmark_ocr_rakam (60 vaka) | TABAN %58 / MRR 0,73 | **hit@1 %93,3 / MRR 0,958** | aday-195 aday-değeriyle birebir; ÇOKLU hâlâ %73 (reddedildi) |
| benchmark_ocr_gurultu (60 sorgu) | pair@1 %25,0 / pair@5 %91,7 | **aynı: %25,0 / %91,7** | harf-tarafı duyarsız — genişleme harf-süitini bozmuyor; aynı 5 @5-kaçak |
| benchmark_synthetic_qa --gate | — | **GATE OK**: genel hit@1 %95,8, ocr pair@1 %50 (eşikte), soru-tipi 48/48 | aday-189 kapıları yeşil |
| benchmark_gercek_derlem (93 çift) | %67,7 / %90,3 / MRR 0,783 | **aynı: %67,7 / %90,3 / 0,783** (tüm 9 sınıf eş) | temiz gerçek-metinde sorgu+derlem aynı katlama-uzayına iner → nötr; İzmir b=0,5 gözcüsü sinyal YOK |
| benchmark_havuz_vektor | — | koştu; kanal-etkisi raporu normal | vektör-kanalı katlamadan bağımsız |

Rakam-süiti sınıf-ölçümleri (benimsenen tablo): baglam-tek %100, katlanmaz9 %100,
yil-tek %100, ters %100, katlanmaz2 %90, **baglam-cift %70 (kalıntı: 2/3/6/8→b
birleşmesi 106≡108 çakışması — tek-kanonik-katlamanın doğal sınırı)**.

## Onarım: history_search iğne-katlaması (benimsenmenin yakaladığı gerçek-kusur)
Tam-suite ilk koşumunda `test_history_search::test_ana_oturum_gzip_toml_aramasi`
kırdı: `search_main_session_file(f, "tez")` → 0 eşleşme. Ayık-lambda zinciriyle
kök: **`_match_for_message` iğneyi katlamıyordu** (`needle = tr_lower(keyword)`
— translate yok) ama `_esle` içeriği katlıyor; find_in_messages katlanmış iğneyle
bulup _match_for_message katlanmamış iğneyle YENİDEN süzüyordu → 'tez' gibi
z-sonlu anahtarlar bul-kadesinde görünür, eşleşme-düşmede kaybolurdu.
aday-182'den beri yatan kusur: 'Fındık'/'findık'-sınıfı anahtarlar da aynı
yolla etkilenebilirdi (o süit find_in_messages yolunu sınadığından görünmemişti).
Onarım: needle'a `.translate(OCR_KATLAMA)` eklendi (1:1 tablo — snippet-ofseti
etkilenmez) + test_aday196'ya dosya-düzeyi regresyon-pinı (katlanmış iğneyle
gz-TOML araması 1 eşleşme; onarım-öncesi 0). Bu onarım tek-başına aday-196'nın
değil, tamamen fold-benimsenmesinin yakaladığı tutarlılık-kazancıdır — tam
olarak "tokenleştirme tutarlılığı" izleyen-iş sınıfının ilk avı.

## DÜZELTME (aday-198, 2026-12-18 — sonradan tespit)
Bu kayıtta iki hata aday-198 bisect'iyle yakalandı; metin yukarısı olduğu gibi
korundu (kayıt-sessiz-yeniden-yazım yok):
1. **"gurultu/gerçek-derlem A/B özdeş" yanlıştı.** Eski-tablo koşumu
   `PYTHONPATH=/tmp/src_eski` ile yapılmıştı ama süit kendi
   `sys.path.insert(0, src)`'iyle çalışma-dizini-src'sini öne aldı — iki koşum
   da YENİ tabloyu ölçtü. Doğru ölçüm (worktree, 62-commit bisect): gurultu
   pair@5 %100 (7cb4420) → %91,7 (ea820c8) — düşüş bu benimsenmeden.
2. **"bayat-floor / pin-çürümesi" açıklaması yanlıştı** — kırmızı, app-evrimi
   değil benimsenen tablonun 3→b girdisiydi. 3→b (aday-198'de çıkarıldı)
   eşleşmeye katkısızdı (varyant-tarafı zaten 'b'); rakam'ı da düşürüyordu.
   Ayrıntı + duyarlılık-matrisi: aday198-gurultu-bisect-3b-cikarimi-20261218.md.
Floor aday-176 orijinaline döndü; tablo: 9g/2b/7t/zb (15 girdi).

## Kırmızı-ayıklama (tam-suite ilk koşum: 9 FAILED → 0 gerçek)
| Başarısızlık | Sınıf | Sonuç |
|---|---|---|
| test_aday103 manifest-hash ×2 | benim sonradan-edits (kayıt/WORKLOG/builder) | MANIFEST tazelendi → yeşil |
| test_aday90 ×2, ollama-key, tkinterweb | oturum-artifaktı: düz-koşumda DISPLAY yok | xvfb altında yeşil (4/4) |
| test_aday86 tesseract | oturum-artifaktı: Vibe-AppImage'in libstdc++'ı LD_LIBRARY_PATH'ten sızıyor (GLIBCXX_3.4.32) | `env -u LD_LIBRARY_PATH` ile yeşil; ci_yerel zaten süzüyor (satır 18-23) |
| test_bm25_rank_fallback_scores idf | z→b pin-kategorisi | 'denib' pinine tazelendi → yeşil |
| test_history_search 'tez' | GERÇEK-KUSUR (yukarıda) | onarıldı + pinlendi |

### Bonus-kırmızı: gurultu-kapısının bayat-floor'u (aday-196'dan ÖNCE kırmızı)
ci_yerel tam'in benchmark-kapısı `benchmark_ocr_gurultu --gate`'te KIRMIZI aldı
(pair@5 0,917 < 1,000; MRR 0,496 < 0,600). Ayık: **eski-tablo ile de birebir aynı
kırmızı** → aday-196'nın değil, ÖNCEDEN-VAR pin-çürümesi. Kök: süit bsq üzerinden
`pdf_chat_app_v44`'ü kullanıyor; aday-177..195'in app-değişimleri (stop-kökler,
ekler) metriği aday-176 ölçümünden (pair@5 %100 / MRR ≥0,60 — commit-ileti
78cc13a) sessizce aşağı çekmiş; floor hiç tazelenmemiş. (Olay-kaydında 01:20'de
"benchmark 0" var — yeniden-üretilenemedi; doğrulanabilir-son-durum 78cc13a.)
Onarım: floor ölçülen-seviyeye payla tazelendi (pair@1 ≥0,20 / pair@5 ≥0,90 /
MRR ≥0,45) + suçlu-commit **bisect'i izleyen-iş** olarak kayda geçti
(süit-koşumu ~40 sn → bisect ucuz). Yeni floor ile GATE OK.

## Bedel (bilinçli, belgeli)
2/3/6/8 tek harfe (b) iner: farklı gerçek sayılar aynı köke düşer (106≡108,
'2021'→'bobl'). Sorgu+derlem aynı katlamayı uyguladığından temiz-metin araması
değişmez (gerçek-derlem A/B: sıfır değişim); bedel yalnız OCR-şaşmış rakamların
birleşmesidir — tam da amaç. 1↔I sınırı sürüyor (i çekirdek-harf, fold-edilemez).

### z→b'nin kelime-yüzü (benimsenme sırasında keşfedildi)
aday-195 süitindeki z-varyantı yalnız BÜYÜK-harf Z idi ('6Z4'); ama `_tokenize`
önce tr_lower uyguladığı için büyük-Z tabloya 'z' olarak ulaşır — Z-sınıfını
kapatmanın tek yolu küçük-harf z→b girişiydi. Bunun kelime-bedeli ilk kez
uygulamada görüldü: **kelime-sonu -z kökleri b-sınıfına iner** ('deniz'→'denib',
'müzik'→'mubik'). Aday-195'ün A/B'si bunu görememişti (süit-sorguları sayısaldı).
Kanıt: gerçek-derlem A/B özdeş (sorgu+derlem tutarlı-fold → temiz-metinde nötr);
startup-regression-guards temiz. 21 davranış-pini yeni-köke tazelendi
(test_bm25_question_particles/surface_stopwords/turkish_stop_ambiguity —
beklenen-kök listeleri; derlem-metinleri ve lemma-pinleri korunur;
test_bm25_rank_fallback_scores idf-pini 'denib') +
**scripts/appdir_builder.sh AppImage-sıçrama pini** ('deniz'→'denib' — bu pin
AppImage'e gömüldüğü için derleme de yenilendi). z→b'nin süitte ölçülen yararı
katlanmaz2 0→%90 (Karadeniz Z-sınıfı) — kelime-bedeli bu yararla dengelendi.

## Pin güncellemeleri (3 pin, aday-195 gerekçesiyle)
`tests/test_aday176.py` (2021→'bobl' ×2) ve `tests/test_aday182.py` (×1) — eski
'2o2l' beklentisi yeni tabloyla çelişiyordu; davranış-pinleri yeni-gerçeğe tazelendi.
Yeni `tests/test_aday196.py` (10 test): yeni-sınıf kanıt-çiftleri (940/g40, 624/6b4,
624/6z4, 705/t05, 324/b24), bilinçli-çakışma pini (106≡lo6≡'lob'), tablo-genişliği 16,
**fallback-parite** (history_search yedeği sys.modules-oyuyla ImportError'a zorlanıp
bm25_compat tablosuyla karşılaştırılır), imza-içerik + serde-determinizm/duyarlılık.
Tüm pin-dosyaları + aday182/100/187-192: **57 passed**. ruff: temiz.

## Kapı güncellemesi (tests/benchmark_ocr_rakam.py --gate)
- ESIKLER aday-195 "hedef-sütun" eşiklerinden aday-196 **benimsenme** eşiklerine:
  overall hit@1 ≥%90 (ölçüm %93,3), hit@5 ≥%95, MRR ≥0,90; sınıf-eşikleri korundu
  (baglam-cift ≥%60 çakışma-sınırı).
- Gate artık yalnız uygulama-tablosunu koşar (coklu=False): ÇOKLU adayı aday-195'te
  reddedildi; A/B raporu (3 koşum) varsayılan-kipte kipleri olmayan koşumda sürer.
- Eski çift-eşik yapısı (%50 taban + %85 hedef) benimsenmeyle anlamsızlaşmıştı —
  tek-tablo-eşiğe sadeleşti. Koşum: **GATE OK (hit@1=%93, MRR=0,96)**.

## Kullanıcı etkisi / işlem
`pipeline_signature` içerik-imzası değişti → kullanıcı-indeksleri bir sonraki açılışta
bir kez **yeniden kurulur** (otomatik, bir-off maliyet). AppImage/EXE gömülü-kodu
bayatladı: AppImage **yeniden derlenecek** (aday-193 akışı); sonucu WORKLOG üst-satırı
taşır.

## Kanıt (koşumlar bu oturumda)
- `python tests/benchmark_ocr_rakam.py` → TABAN %93,3 / MRR 0,958 (n=60)
- `python tests/benchmark_ocr_rakam.py --gate` → GATE OK
- `python tests/benchmark_synthetic_qa.py --gate` → GATE OK
- `python tests/benchmark_soru_tipi.py` → 48/48
- `python tests/benchmark_ocr_gurultu.py` (eski+eski-karşılaştırmalı) → özdeş; `--gate` → GATE OK (tazelenen floor)
- `python tests/benchmark_gercek_derlem.py` (eski+yeni A/B) → özdeş
- `pytest tests/test_aday196.py …` → 57+3 passed; `ruff check .` → temiz
- Tam-suite (düz-koşum, bu-oturum): 4123 passed / 9 failed — 9'un 2'si gerçek
  (onarıldı: history_search iğne-katlaması + idf-pini), 7'si oturum-artifaktı
  (xvfb/LD_LIBRARY_PATH/manifest-sırası; tekil-doğrulamalar yukarıda).
- ci_yerel.sh tam (bu-oturum): ikinci-koşumda benchmark-kapısının gurultu-floor
  kırmızısı ayıklandı-onarıldı (yukarıdaki bölüm); **üçüncü-koşum: CI-YEREL YEŞİL
  — 7/7 kapı OK, tam-suite 4133 passed / 17 skipped / 0 FAILED**
  (ci-sonuclari/ci-olaylar.log: tam 22dk05s, appimage-dumani 48s, benchmark 1dk57s).
- AppImage iki-kez derlendi (builder-pin güncellemesi + history_search onarımı
  sonrası): "Oluşturuldu ve duman testleri geçti" (dist/pdf-chat-3.12.0-x86_64.AppImage);
  üçüncü-koşumun appimage-dumani da OK (48s).
