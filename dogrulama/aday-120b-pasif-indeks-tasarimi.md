# aday-120b — Pasif belge-indeks bırakması: TASARIM BELGESİ (yama-değil)

Durum: Aşama-1..4 UYGULANDI + Aşama-5 semantik-ölçüm TAMAMLANDI (2026-11-19). Aşama-5 HÜKMÜ: semantik-bırakma adayı DÜŞÜK-DEĞERLİ — kapatma-önerisi (ölçüm-kanıtı Aşama-5'te; final karar kullanıcıda). Genel-in-flight-guard: KAPATILDI (envanter — Aşama-4).
Uygulama-aşaması ayrı-onay isteyecek. Kaynak: harici bellek-analizi
(aday-120a ile aynı raporun "Hâlâ RAM tüketen → 1. pasif-indeks" maddesi).

## 1. Hedef
Birden fazla belge açıkken `self.pdfs` kayıtlarında biriken BM25/semantik
indeks-NESNELERI bellekte birikir; pasif belgelerin indeksleri düşürülüp
aktifleşince disk-cache'ten (index_cache; imzalı, aday-111) geri yüklenir.

## 2. Ölçülmüş kod-gerçekleri (2026-11-19, satır-kanıtlı)
- Kayıt-dict: `{text, pages, words, chars, name, bm25_index, semantic_index,
  loaded_pdf_sha256}` — **3 farklı oluşturma-şekli**: `_pdf_ready` (16525),
  `_document_ready` (16558), restore-yolu (16962 — bu-şekilde bm25-key-yok!),
  ayrıca 21647. Yama bu-çok-şekle dokunursa hepsi-eşlenmeli.
- Kayıt-çıkarma yalnız-kapanışta (17014-bölgesi: pop + widget-silme +
  aktif-seçimi) → pasif-belge-lifecycle-kancası YOK.
- **Restore-yolu zaten TAM** (16955-bölgesi): `path not in self.pdfs` →
  `read_pdf_cached` (diskcache-sıcak-ise-ucuz) → `_start_restored_indexes`
  → `_add_pdf_widget` → aktif-set. Yani kayıt-TAM-silinirse sistem
  kendiliğinden-kurtuluyor — bu, seçenek-A'yı neredeyse-sıfır-infra yapar.
- Tek-central-switch: `_set_active_pdf` (16976 aktif-set) — bırakma-kancası
  tek-sitede bağlanabilir.
- Geri-yükleme-imzası hazır: `load_index_from_disk(pdf_path, index_type,
  text=None)` (1776); serialize-tarafı imza+sha-pimli (aday-111 pin-evrimi).
- `None-index` durumu her-yerde-hazır: kayıtlar `bm25_index: None` ile
  doğuyor → B-seçeneği sorgu-yollarında sıfır-şok.
- In-flight-guard örüntüsü mevcut: aday-67 `hizmette_mi` (semantic-side,
  18972) — BM25-tarafı için benzer-guard tasarımın parçası.

## 3. İki-seçenek (amaç-bölünmesi)
### Seçenek-B — yalnız index-NESNELERINI düşür (önerilen-ilk-aşama)
- `self.pdfs[path]["bm25_index"] = None`, `["semantic_index"] = None`
  (kayak-text/pages/word-metaları kalır → restore-erken; RAM-kazanç =
  indeks-büyüklüğü: BM25-korpus-tokenlar + float16-embeddings + ONNX-nesneleri
  [model-tarafı zaten 120a/18881-idle-unload'da]).
- Tetik-1: `_set_active_pdf` — yeni-aktif-setlenirken DİĞER tüm pasiflerin
  indeksleri düşürülür (önce save_index_to_disk garanti-değilse-atla: disk-
  cache zaten-kurulmuş-olmalı; kurulu-değilse o-belge için bırakma-ERTELenir
  — "disk-imzası-yoksa-düşme" kuralı; aksi-hâlde geri-yükleme rebuild-pahalı).
- Tetik-2: `_memory_watch_tick` (120a) — eşik-altında pasif-indeksleri de
  düşür (öncelik: en-uzun-süre-pasif-önce; LRU-defter küçük-dict).
- In-flight-guard: bırakılmadan-önce o-belgeye-tutuk-arka-plan-job yok mu
  (çeviri/embedding/index-build-thread_tracker) — varsa-ertele (aday-67-hizası).
- Geri-yükleme: sorgu-yolunda `bm25_index is None` → `load_index_from_disk`
  (imza+sha-uyumluysa) → yoksa-rebuild (ölçüm-adımı-2'deki-ms-ile-kabul).
- Riskler: disk-imzası-eski-belgelerde-yok (eski-oturum-kayıtları) → ilk-turda
  bırakma-sayısı-düşük — normal; GUI-istatistikleri metalar-aynı-kalır.

### Seçenek-A — kayıt-tam-bırakma (ikinci-aşama, ayrı-aday)
- `self.pdfs.pop(path)` → text dahil-RAM-kazancı; restore-yolu-ZATEN-var
  (16955) otomatik-devralır; widget-kapanış-akışından-ayrı-yönetilmeli
  (pop-sitesi-kapanışta-widget-da-siliyor — pasif-pop'ta widget-KALMALI).
- Daha-büyük-kazanç, daha-fazla-yüzey: aktif-sayaçları/çeviri-job'ları
  path-başvuruları → kapsam-taraması-şart. Bu-bedenle-ayrı-tur.

## 4. Ölçüm-adımları (yama-ÖNCESİ şart — ölçümsüz-yama-yok)
1. **BM25-rebuild-ms bench:** tek-belge (gerçek-tez-PDF) için `idx.build()`
   3-ölçüm-ortalaması → analist'in "~50 ms" iddiasının-bizim-belge-boyunda
   doğrusu. Hedef: kabul-eşiği buna-göre-setlenir (≤200 ms-seffaf, üstünde-
   tartışılır).
2. **VMRSS-log hattı:** açılış / her-indeks-build-sonrası / her-bırakma-
   sonrası / her-geri-yükleme-sonrası `VmRSS` (from /proc/self/status)
   log.debug — PDFCHAT_MEMORY_DEBUG=1 ile-görünür (aday-120-watch-hattına
   tek-log-eki).
3. **Senaryo-ölçümü:** 5-belge-aç → sırayla-aktif-geç (pasif-bırakmalar-
   tetiklenir) → VMRSS-eğrisi; beklenen: pasif-indeks-büyüklükleri-toplamı
   kadar-düşüş (float16-vectors zaten-yarı; ONNX-oturumu-ayrı-zaten-120a).

## 5. Aşama-planı (onaylı-adımlar)
- **Aşama-1 (ölçüm):** bench-script (tests-altı-yok, scripts/altı-araç;
  koşum-Xvfb-ritüeli ile) + VmRSS-log-ekle → ölçüm-sonucu-rapora.
- **Aşama-2 (yama-B):** `_release_passive_indexes` + switch-hook + watch-
  entegrasyon + in-flight-guard + geri-yükleme-dalları → 6-pin + ×3-koşum +
  GUI-grup-koşumu.
- **Aşama-3 (yama-A, ayrı-aday):** tam-bırakma — kapsam-taraması-sonrası.

## 6. Kabul-kriterleri
- Pasif-belgeye-sorgu → otomatik-geri-yükleme şeffaf (kullanıcı-bekleme-
  farkı = disk-oku+rebuild-ms; UX-uyarı-yok, arka-plan).
- VMRSS-düşüşü ölçülür-belgelenir (ölçüm-eğrisi-dis-rapora).
- 2818P-tabanı-kırılmaz; hijye-guardları (aday-66/83) ilk-geçişte-pas.
- Zeyrek/kural-vektörleri dokunulmaz (120a-kapsamı-değişmez).

## Aşama-1 SONUÇ (2026-11-19, ölçüm-kaniti) — TASARIM-GÜNCELLEMESİ
**Bench (scripts/bm25_bench.py; gerçek-belge: "Biat Ayrımı İşlenmiş Tez 419.pdf",
130 sayfa, 499.389 karakter, 1795 paragraf; bm25s-motoru; lemma-süre-dışı=1769ms):**
koşum-1 19434 ms, koşum-2 20071 ms, koşum-3 20007 ms → **ort=19837 ms, med=20007,
min/max=19434/20071** (çalışma-istatistiği-stabil: %3-spread).
**Bulgu:** harici-raporun "BM25-rebuild ~50 ms" iddiası bizim-gerçek-tez-belgesinde
**~400× yanlış** — belge-bağımlı-büyüklük; 130-sayfalık-tez ~20 saniye.
**Tasarım-etkisi (kural-KATI-laşır):**
1. Bırakma SADECE disk-cache-imzası-doğrulanmışsa (signature+sha aday-111) —
   imza-yoksa/eskiyse ERTELE (hiç-düşme). Aksi-hâlde pasif-belge-aktifleşmesi
   ~20s-rebuild = UX-katastrof.
2. YENİ-ölçüm-adımı: **disk-load-ms bench** (serialize→load round-trip;
   pickle-deserialization-rebuild'den-hızlı-olmalı — olmuyorsa-bırakma-fikri
   BM25-için-tartışılır-hale-düşer; semantik-vektör-tarafı-ayrı-değerlendirilir).
3. Rebuild-yolu UX'te asla-senkron-olmamalı: restore-senk-ile-20s = arayüz-
   donması → restore-disk-yolu-asenkron + "indeks-hazırlanıyor" durumu
   (mevcut-progress-örüntüsü).
4. Analist'in öneri-repozisyonu düzeltildi: "50 ms kabul-edilebilir" varsayımı
   belge-sınıfsız-genelleme idi — ölçümsüz-tahmin-dersi (aday-65-ruhu).

## Aşama-1 FINAL — disk-load-ms bench (2026-11-19) → 120b-B KİLİTLENDİ
Bench-app-dizilimi: save_index_to_disk(ok=True, 538.5 ms; bm25_v7_*.pkl
1.841.638 B) → load_index_from_disk ×3: **587.5 / 585.6 / 614.1 ms →
ort=595.7, med=587.5** (HIT×3; 1795-parça; ready=True; logger: "bm25 indeks
cache HIT"). **KARAR: restore/rebuild = 19.876/595.7 = 33×** — pasif-BM25-
bırakma (disk-imzası-KATI + asenkron-restore) kabul: pasif-belgeye-dönüş
≈0,6 s-arka-plan vs 20 s-rebuild. B-yolu-TAM-onay-büyüklüğü; bm25s-motoru
pickle-den-restore-EDİLMEZ — _rebuild_engine corpus-tokenlardan (kod-kararı;
hâlâ-33×-çünkü-tokenleştirme+lemma-maliyeti-saved-data-da-yok).
**Bench-dersi (kayıt):** loader modül-global `_lemmatizer` kullanır (1188;
lazy). Bench-context'te ensure-edilmeden-load → stemmer-uyumsuzluğu → sessiz-
None→"miss". App'te preload (12561-thread) bu-yüzden-sorunsuz — ama 120b-
yamasında mismatch-yolu LOUD-loglanmalı (sessiz-20s-rebuild tuzak-birakılmasın).
**İlk-bench-artifact notu:** lemmatizer'siz-ilk-koşumda 3×"deserialize
başarısız" (7.5 ms) görüldü — gerçek-bug-değil (doküman-bu-dersle-birlikte).

## Aşama-2 yama-B UYGULANDI (2026-11-19) — 7-siteli-surgical-patch
1. `_bm25_cache_file_exists(pdf_path)` (modül, _index_cache_key-ardı): v7-
   dosya-adı-öneki-glob (yol+mtime+boyut-özü) — bırakma-İZNİ; imza-bütünlüğü
   load'da-tam-doğrulanır (glob-yeterli; prepare_index_text-çağrılmaz).
2. `_release_passive_indexes(sebep, hedef=None)` (App-metodu, tick-ardı):
   aktif-asla-bırakılmaz; in-flight-guard `_bm25_build_active`; cache-yoksa
   ERTELE; bound-4'lü-pop; her-bırakma/erteleme-loglu. Metalar-kalır.
3. Trigger-1 (switch): `_set_active_pdf` — `if old_active == path: return`
   sonrası `hedef=old_active` bırakma + pasif-geri-aktifleşme (`not
   newly_loaded` koru: restore-yoluna-çift-build-YOK) → `_start_document_indexes`
   (disk-HIT ~0.6 s; miss→LOUD-rebuild).
4. Trigger-2 (watch): `_memory_watch_tick` düşük-RAM-dalı — tüm-pasif-
   cache-imzalı-bırakma + sayı-loglu ('dusuk-ram').
5. Guard-yaşam-döngüsü: `_start_document_indexes`→True; `_build_bm25_index`
   cache-arm-sonu→False + build-arm-`finally`→False. Takılma-güvenli-yön:
   bırakma-atlanır (bellek-kalır, bozulma-YOK); sonraki-build-temizler.
6. LOUD-rebuild-log: miss-dalı-girişi "BM25 disk-HIT yok — arka plan
   rebuild başlıyor (büyük belgelerde ~20 s)" — sessiz-20s-yasak (bench-
   dersi-madde-2).
7. Docstring-gerçekleri: 2×bayat-"~50ms"→"~0.6 s (33×-kazanç)".
Send-yolu (None-güvenli): `_collect_send_pdf_data`→bm25_index=None→
degrade — bozulma-YOK; semantik-tarafı-kapsam-dışı (120a-idle-unload-
halleder). Pin-evrimi: test_aday120b 6-pin (yardımcılar+hooklar+docstring).


## Aşama-3 — düzeltmeler UYGULANDI (2026-11-19; harici-analist-doğrulaması-sonrası)
Harici-inceleme hükümü (12-maddeden-9-GERÇEK/2-YANLIŞ/1-karışık; sha-yaş-kanıtı:
inceleyicinin-seti karışık-yaşlı — A2-zip + A1-doc + pre-120a-merged) → bu-bölüm:
1. **İmza-kapısı** `_bm25_disk_identity_ok(pdf_path, index_obj)`: disk-dict
   `_type/_stemmer/_bm25_pipeline_signature` ≡ bellekteki-indeksin
   pipeline_signature'ı. Bozuk/eski-cache → ERTELE (Aşama-2-glob'u-yetersizdi;
   inceleyicinin-tam-gösterdiği-boşluk-kapandı). `_bm25_cache_file_exists`
   SİLİNDİ (ölü-kod-temizliği).
2. **TOCTOU-güvenli-bırakıcı:** imza-kontrolü pdf-kilidi DIŞINDA; dönünce
   kimlik (is not _nesne ×2) + `_bm25_build_active` + aktiflik yeniden-doğrulanır.
3. **LOUD-nedeni:** `_deserialize_index` bm25-dalı 7-log-site (lemmatizer-yok /
   sürüm-stemmer / imza-yok / pipeline-uyuşmazlık / şekil / motor-kurulum /
   motor-verisi-yok) — sessiz-None→miss-yasak (bench-artifact dersi-kodsuz-
   kalmadı).
4. **Bench-tekrar-üretilebilirliği:** `scripts/bm25_bench.py --disk` rejimi
   (save+load round-trip; geçici-cache; gerçek-app-func'ları; lemma-global'den
   — ders-gömülü); yol-adayları (src/, betik, parent); tp.close(). Argümansız-
   get_text_bounded-fallback kalktı (analist-TypeError-iddiası YANLIŞ —
   imza: tüm-argümanlar-default; temizlik-yine-de-doğru).
5. **GUI-grup-koşumu:** xvfb_tum.sh ritüeli (Xvfb :99, 10'arlık-grup,
   zaman-aşımında-teker-teke) — Aşama-2'de-eksikti (GERÇEK-bulgu); bu-turda-
   koşuldu (sonuç dis-raporda).
6. **Açık-adaylar (bilinçli):** semantik-indeks-bırakma. (Genel-in-flight-
   guard Aşama-4'te envanterle-KAPATILDI.) Harici-diff'in warmup-hunk'ı
   ATLANDI — 120a'dan-beri-zaten-mevcut (merged:5189; bayat-pre-120a-
   kopyaya-bakıldığı-için-kaçmış).


## Aşama-4 — in-flight envanteri ve kapanış (2026-11-19)
**Genel-in-flight-guard: KAPATILDI — ek-guard-gerekmez** (harici-inceleyici-
envanteri + bağımsız-doğrulama-uyumlu). Gerçek-alan-erişimli-fonksiyon:
**15 (metodoloji-A** — tekrar-üretim: `scripts/envanter_tara.py`; log: `dogrulama/loglar/envanter_ast_metodolojiA.log`. Kalıp-seti: .get/atama/dict-literal/pop + nested-FunctionDef-dahil. İnceleyici-B-taraması 13/8/birleşim-16 üretir (farklı-kalıp-seti; nested-sınırı) — sayılar METODOLOJİ-ETİKETLİDİR; sonuç (ek-guard-gerekmez) TÜM-metodolojilerde-aynı. İlk-inceleyici-14 sayısı `_build_semantic_index`-okuma-hit'ini-atlamıştı):
- **Okuyucular-anlık-görüntü** (kilit-altı-referans; bırakma-sonrası eski-
  referans-refcount'la-yaşar; `_bm25_bound_to_record`/`is not` reddeder):
  `_send` (17241), `_qa_indexes_snapshot` (19277), `snapshot_current`
  (nested ×4), `_collect_send_pdf_data`, `send_message_multi` (9937),
  `_worker`/`run` (worker-örüntüleri), `_start_local_action`,
  `_build_semantic_index` (okuma-hit'i).
- **Eksik-indeks-şeffaf-degrade:** 7887: "**Arama durumu:** BM25 indeksi
  hazır değil veya kullanılamıyor; mevcut anlamsal/yedek seçim kullanıldı."
- **Kurucu-tek:** `_build_bm25_index` (16704 cache-arm + 16746 build-arm;
  token+flag-guard'lı). **Silici-tek:** `_release_passive_indexes`
  (çifte-yeniden-doğrulamalı). Başlatıcılar: `_pdf_ready`/`_document_ready`/
  `_set_active_pdf` ("bm25_index": None-dict-literal).
- **çeviri/embedding/OCR-işçileri:** 15-listede-yok → bm25_index'e-DOKUNMAZ.
→ BM25-tarafında-korunacak-yarış-yok; genel-guard-yazmaya-gerek-yok.
`_semantic_build_token`-temizlenmez-bulgusu semantik-adayına-devirli.

**Bench-kanıt-durumu:** scripts/bm25_bench.py (--disk; finally-restore;
yol-adayları; tp.close; lemma-global-dersi) Aşama-3-turnünde-GERÇEK-KOŞULDU
(tez-PDF smoke n=2): kaydetme 543.7 ms; yükleme 589.3/625.0 → **ort=607.1 ms**
(inline-A1-595.7'ye-+%1.9 → inceleyicinin-önerdiği-±%20-kabul-kriteri-
KARŞILANDI). İnceleyicinin "gerçek-koşum-yapılmadı" gözlemi yükleme-seti-
sınırlı-erişimden (yalnız-ast.parse) — kanıt: dis-rapor + Drive-zip.
Güncel-bench-kullanıcıya-sunuldu. API-uyumu-teyit: `_INDEX_CACHE_DIR=""`
(1397); BM25PageIndex-koşullu-modül-tanımı (10591-alias/10595-fallback);
lemma/save/load-mevcut.

**Kalan-tek-açık-aday:** semantik-indeks-bırakma (bilinçli-erteleme) —
önerilen-adım-sırası: (1) semantic_index-okuyan/yazan-envanter (Aşama-4-
yöntemiyle); (2) `_semantic_build_token`-temizleme-örüntüsü (BM25-flag-
örüntüsünün-eşi); (3) disk-v5-imza-kapısı-eşdeğeri (model-kimliği-uyumsuzluk-
LOUD); (4) ölçüm: semantic-embeddings-RAM-büyüklüğü + bırakma-kazancı
(ölçümsüz-yama-yok); (5) onay → yama.


## Aşama-5 — semantik-bırakma ölçümü ve HÜKÜM (2026-11-19)
**Envanter (AST; alan-erişimi):** semantic_index'e-DOKUNAN 8-fonksiyon:
`_semantic_bound_to_record` (1413), `send_message_multi` (9937),
`_build_bm25_index` (16664 — dizgi-paylaşım-okuma), `_build_semantic_index`
(16766 — **tek-yazıcı**; nested-`install`-16785-tek-yayıncı, token-guard +
`_semantic_model_keepalive` + scheduler-entegrasyonlu), `_collect_send_pdf_data`
(19180), `_qa_indexes_snapshot` (19277), `_worker` (20015). Okuyucular-kilit-
altı-snapshot (refcount-güvenli); degradе-şeffaf. `_semantic_build_token`
hiç-temizlenmiyor (BM25-flag-eşi-yok) — yalnız-publish-guard'da-anlam taşıyor.

**Mimari-bulgu (bench-stderr kanıtı):** embedding **AYRI-PROSES**te
("Embedding süreci hazır (pid=…)"; modül-dosyası `src/pdfchat_embed_islem.py:114`, logger-adı `pdfchat.embed_islem` — getLogger:37; alıntı-log-biçimidir): ONNX-model-RAM
çocuk-prosesi-de; vektörler+FAISS parent'ta. Asıl-RAM-yiyici=model-prosesi —
**zaten aday-120a idle-unload'ında-idiyor** (kapat_sureci+model=None).

**Ölçümler (sandbox, 1982MB-cgroup):**
1. **Gerçek-build: İMKÂNSIZ — 3×OOM-Kill (RC=137)** (tam-tez 60k/20k-alt-ölçek;
   hep-build-start'ında; çocuk-arena-spike > ~1300MB-bakiye). Tam-ölçüm
   kullanıcı-makinesi-işi (ölçüm-reçetesi: scripts-bench-semantic-gövdesi
   Aşama-5-loglarında).
2. **Inference-siz-restore (sentetik N=1000×384, kendi-serializer'ımızla):**
   HIT×3 = 3075.3 / 391.8 / 373.5 ms → **sıcak-oturum ≈ 0.4 s; soğuk-ilk
   ≈ 3 s (embed-çocuğu-yeniden-spawn: 21686→21692-pid-kanıtı)**; pkl fp32.
3. **RAM-büyüklük (tam-tez-matematiği):** 1795-parça × 384-dim: fp32-disk
   2.65 MB; RAM-fp16 (aday-43) ≈ 1.33 MB + FAISS-IndexFlatIP 2.65 MB +
   metadata → **≈ 4-5 MB/belge-marginal** (chunks-BM25-le-paylaşımlı, aday-42).
4. RAM-bırakma-simülasyonu: idx-del → VmRSS 268.6→233.9 (çocuk+trim-iadesi).

**HÜKÜM — semantik-bırakma adayı DÜŞÜK-DEĞERLİ (kapatma-önerisi):**
- Kazanç ≈ 4-5 MB/belge (model-RAM-120a'da-çözülmüş) vs BM25-adayının
  33×-kazanç-motivasyonu-yanında-peşin-küçük.
- Restore-soğuk-ilk ≈ 3 s + **düşük-RAM-tetikleyicisiyle-ÇELİŞKİ**: bırakmanın
  sebebi-düşük-RAM iken restore-embed-çocuğu-spawn eder (RAM-baskısı-ARTAR);
  sıcak-oturumda-bile-oturum-şart (3×OOM-bu-maliyeti-sandbox'ta-kanıtladı).
- Karmaşıklık: oturum-kimliği-uyum-şartı + rebuild-dalı + keepalive/scheduler
  entegrasyonu — BM25-yamasından-istisnai-kapsamlı.
- **Öneri:** aday KAPATILSIN; belge-bu-hükümle-kapanır. İstisna: kullanıcı
  "kullanıcı-makinesinde-tam-build-ölçümü (gerçek-re-embed-ms + gerçek-RAM)"
  isterse ayrı-ölçüm-turu (ölçümsüz-yama-yok kuralı-yine-geçerli) — yama-
  kararı-o-ölçüm-sonrasında.


### Aşama-5 EK — kanıt-paketi (2026-11-19; harici-doğrulama-talebi-karşılığı)
İnceleyici-tespitleri: kod-7-madde-✓ birebir; eksikler KANIT-SUNUMUYDU →
`dogrulama/loglar/` (33-dosya, zip-içi):
- A3-headless-×3 (a3R1/2/3.log: 2823P+901S-satırı), A2-×3, **xvfb-21-grup-logu**
  (3717P+7S-kanıt), semantik-bench-4-log (OOM-×3-stderr + sentetik-restore-
  HIT-satırları: 3075.3/391.8/373.5 ms + VmRSS-268.6→233.9).
- **Sayı-uyumsuzluğu hüküm:** metodoloji-farkı-kanıtlandı; script+log-ile-
  tekrar-üretilebilir (yukarıda). Birleşim-A: 17 (kesişim-6).
- **Bench-yeni-koşum (log: bm25_bench_disk_smoke.log):** kaydetme 554.1 ms;
  yükleme 588.7/597.8 → **ort 593.2 ms** — 3-koşum-bandı 593.2/595.7/607.1
  (±%2.4) → A1-kanıtı-bant-içi-tekrarlanabilir.
- Aşama-5-hüküm bu-kanıt-paketinin-loglarıyla-desteklidir; inceleyici-her-
  sayıyı-log-satırına-karşı-kontrol-edebilir (zip: Drive-son-yayın).


### Canlı-doğrulama (kullanıcı-makinesi, 2026-11-24) — B-yaması ÇALIŞIYOR
Docker-oturumu-log-satırları (aday-121-zip'ten): pasif-belge-yeniden-aktif
(17083) → bm25-cache-HIT 2680.4 ms (2456-paragraf; Tez428: 2421.1 ms) →
pasif-bırakma "gecis" (19186; 0-ERTELENDİ — cache-mevcut). embed_islem:114
+ pid=36 = AYRI-PROSES-canlı (Aşama-5-teyit; semantic-HIT-soğuk 7594.1 ms ≈
soğuk-ilk-ölçümü-uyumlu). Özet: bırakma→disk-restore-döngüsü-endüstride-
görüldü; hüküm-kanıtla-uyumlu.
