# Dördüncü dış-analiz doğrulaması (2026-11-11, aday-47)

Analizcinin "önceden uygulanmışlar" listesi (64 MiB render-LRU, RD-300,
widget-havuzu kaldırılmış) DOĞRU — okuma-derinliği yüksek. Satır-satır karar:

## GERÇEK (kod-kanıtı + canlı-yeniden-üretim)

**1. terim kaynak-sözcük-sınırı (pdfchat_terimler ~165): GERÇEK.**
`terim_uygula` kaynak-tarafında `if anahtar not in kaynak_t` (alt-dizge),
hedef-tarafında `(?<!\w)…(?!\w)` (sınırlı) kullanıyor. Canlı-repro:
`terim_uygula("Gestellen", "GESTELL", {"gestell": "SAHA"})` → `"SAHA", 1`
(terim kaynatta SÖZCÜK değilken hedef değişmiş); `"Gestellendirme"` de
tetikliyor. Öneri (kaynakta da sınır-doğrulaması + negatif test) doğru;
mevcut test-fixture'ı (test_terimler:65 "Das Gestell steht dort.") post-fix'i
geçer. NOT: öneri-diff'indeki `\\w` markdown-kaçışı; gerçek kodda `\w` ve
kaynak-tarafı zaten tr_kucult-lanmış olduğundan düz `re.escape` yeterli.

**2. tr_lower uzun-metin önbellek-bypass: GERÇEK (aday-35'te doğrulanmış
bulgunun tekrarı).** merged:79-80 `@lru_cache(4096)` + `tr_lower_saf` kardeş
(70); v44-yedeği:10269 aynı (aday-9 yedeği). >1024 baypas önerisi
davranış-dışı (çıktı birebir) ve makul; "v44 yedeğine de uygula" notu doğru.
EK-BULGU (öneri kaçırmış): v44:10279 `_normalize_turkish` da `lru_cache(4096)`
ve uzun-metinde üstüne ek birikir — kapsama alınmalı.

## KISMEN — biri bayat, biri gerçek

**3. FAISS normalizasyonu: KISMEN-BAYAT.**
- **Build-yeri ÖNERİSİ SAHTE/TEHLİKELİ:** `normed = (self.embeddings /
  norms).astype(np.float32)` build'de ARTIK YOK — aday-43 yerinde
  `self.embeddings /= norms` yaptı. Öneri-diff'i uygulanırsa aday-43
  GERİYE-GİDER (tam-kopya geri gelir).
- **Cache-load-yeri GERÇEK:** reader (v44:1545) hâlâ `normed = (… / norms)
  .astype(np.float32)` — bölme-geçici + astype-kopyası = 2 tam-geçici.
  Önerilen `_faiss_normalized_copy` (copy=True + yerinde /=) reader'da 1
  tam-geçici kurtarır (build'e DOKUNMADAN).

## SAHTE / TEHLİKELİ

**4. "BM25 `_corpus_tokens`'ı cache-yazımından sonra bırak": RED.**
Tokenlar cache-GERİ-YÜKLEMEDE zorunlu (v44:1484 `index._corpus_tokens =
data.get(...)` → `_rebuild_engine` tokenlardan kurar) ve serialize'da
(1391). Bırakmak v5-geri-yüklemeyi ve sonraki kayıtları kırar.

## GERÇEK ama ön-ölçüm-şartlı (öneri kendi notuyla)

**5. segments/owners/weights partili üretim:** yapısal-gerçek (build'de
tüm-belge girdi-listeleri); katı hesap (strict zip, produced==segments)
korunmalı → ayrı tur, RSS-ölçümüyle.

## BAYAT

**6. "float16'i ölçümsüz önermem": BAYAT** — aday-43 ölçümü yapıldı
(benchmark_fp16_recall: recall@10 100/100, maks-delta 5.4e-5) ve uygulandı;
öneri bizim son durumdan habersiz.

## Karar

- Onay-bekleyen yama-seti: **(1) terim kaynak-sınırı + negatif test,
  (2) tr_lower baypas (merged + v44-yedeği + _normalize_turkish),
  (3-reader) reader tek-geçici yardımcısı (build'e dokunmadan).**
- Reddedilen: (3-build geri-alma), (4) tokens-bırakma.
- Erteleme: (5) partili-üretim — ölçüm-turu.

## aday-48 UYGULAMA KAYDI (2026-11-11, "DEVAM ET" = onaylı yama-seti 1+2+3)

**Y7 — terim kaynak-sözcük-sınırı (pdfchat_terimler):** kaynak-tarafı artık
`(?<!\w){re.escape(anahtar)}(?!\w)` desenle aranıyor (kaynak_t tr_kucult'lu →
düz escape; \w Unicode-aware → Türkçe komşuluklar sözcük-sayılır — hedef-
tarafıyla aynı kural). Canlı-repro düzeldi: Gestellen→GESTELL artık (0),
bağımsız 'Das Gestell' (1), tr-duyarsız 'DAS GESTELL' (1). Negatif-testler
test_bellek_aday48'de sabit.

**Y8 — tr_lower/_normalize_turkish >1024 kr baypası:** merged'da lru katmanı
`_tr_lower_onbellekli`'a taşındı; `tr_lower` KISA=önbellekli / >1024=ham
(tr_lower_saf). v44 ImportError-dalı aynı politika (`_ham_tr_kucult`);
`_normalize_turkish` ham+önbellekli+wrapper üçlüsüne bölündü. Çıktı birebir;
**kimlik-pini (app.tr_lower is aux.tr_lower) KORUNDU** (bayat-pin taraması
aday-46 dersiyle YAMADAN ÖNCE yapıldı — test_inceleme_yamalari:79).

**Y9 — FAISS cache-load tek-geçici:** `_faiss_normlu_kopya` (copy=True +
yerinde /=; girdi değişmez; fp16 upcast) reader'da eski iki-geçicili biçimin
yerini aldı; **build-yeri aday-43 yerinde-normalize olarak KALDI** (aday-47
kararı). Bit-eşdeğerlik eski-yolla testli.

**Testler:** test_bellek_aday48 **10P** (terim ×3 — bir tanesi benim ilk
test-hedef hatam yakalanıp düzeltildi: hedef-metin terim İÇERMELİ; tr_lower
baypas + önbellek-sayı; kimlik-pini; _normalize baypas; v44-yedek kaynak-
pini; faiss-yardımcı + bit-eşdeğerlik + kaynak-pinleri). Regresyon:
inceleme+terim+bm25-kimlik 29P+2S; semantic×2+core; bellek-ailesi 35P+1S ve
13P+1S; core 10P; ruff + py_compile yeşil.

Reddedilenler (aday-47) uygulanmadı: build-kopya-geri-alma, tokens-bırakma.
Ertelenen: segments partili-üretim (ölçüm-turu).

## zincir-6 (2. koşum) + aday-49 (2026-11-11)

2424P/867S/7F+3E — 4 grup: (1) aday-45 GUI-skipif eklendi (ekran-sız 5×SKIP,
ekran-lı 5P); (2) 5 semantic-test (local_pdf_tools 245, build_abandonment 69,
compatibility 135+151, shared 101) PDFCHAT_EMBED_ISLEM=yerel — aday-44
süreç-yolunun TextEmbedding-patch'lerini öldürmesi Docker'da (model-cache boş)
gerçek-motor-aramasına düşüyordu; (3) aday-41 literal-'⏹' → \u23f9 (DejaVu-
glf pini; kaynakta literal-0); (4) kayıtsız slow/gui-mark kaldırıldı.
Üretim-kodu yalnız escape-satırı. Koşumlar: ekran-sız 121P+20S + 28P+1S;
ekran-lı aday-45 5P; ruff yeşil.

## zincir-6 (3. koşum) + aday-50: paket-bütünlüğü guard'ı (2026-11-11)

Faz-1 İLK KEZ TAM YEŞİL: 2429P/872S (aday-49 delta birebir: semantic +5P,
aday-45 +5S, benchmark F→S, ui_glyphs F→P). Faz-2 (Xvfb grubu 1-29) tek F:
test_unload_zamanlayicisi_onceki_gorevi_iptal_eder_ve_yenisini_kurar
(('cancel','old-job') vs +('schedule',300000,…)). Test ADAY-49 PAKETİNDE YOK:
tüm-zip dizesi-taraması 0 hit; faz-1/faz-2 aynı RO-mount'u kullanır. Kullanıcı
şüpheli dosyayı yükledi (uploads/test_embedding_tuning.py): 264 satır/12
test; hata-satırı 169 birebir; aday-44-öncesi sabit 5*60_000 scheduler-API'si;
4 test güncel dosyada hiç yok; skipif YOK → ağaç bayat, çare temiz-çıkarım
(faz-1/faz-2 ayrımı uzaktan kesin açıklanamıyor; pytest '???' kaynak-gösterimi
dosyanın koşum öncesi/sırasında farklı olduğuna işaret eder).
KALICI ÇÖZÜM (aday-50, 'DEVAM ET' onayı): MANIFEST.sha256 (package_final.py
üretir; zip 271. dosya) + scripts/paket_dogrula.py (EKSİK/UYUŞMUYOR/FAZLA;
data + __pycache__/.pytest_cache/.ruff_cache/*.pyc yoksayılır) + pdf-chat.sh
--test başında guard (imaj-derlemesinden ÖNCE; fail-fast + temiz-çıkarım
talimatı) + bağımsız --dogrula. Testler: test_bellek_aday50 7P + tuning
7P+1S; ruff yeşil. E2E kanıt (sandbox): temiz-çıkarım→'Paket-bütünlüğü OK'
exit 0; tek-satır-mutasyon→'UYUŞMUYOR: tests/test_embedding_tuning.py' + exit 1.

## zincir-6 (4. koşum) + aday-51 (2026-11-11)

aday-50 guard'ı gerçek ağaçta ilk denemede OK ('Paket-bütünlüğü OK:
/home/elma/pdf-chat'); delta birebir (2429+6P−5F=2430P, 872+1S=873S).
5F = test_manager mock-projeleri MANIFEST'siz → aday-50 guard'ı --test/--all
başında düşürüyordu (benim-hata; 5 test: all_invokes, tkinterweb_rebuild,
xvfb_init, mounts_live, failed_xvfb_group). Fix: _manifest_yaz helper'ı
(subprocess'ten hemen önce; önbellek/symlink hariç tüm ağaç; 20 site) —
stub/fake dosyaları mock-projeye SONRADAN eklendiği için üretim son-an.
Sandbox: test_manager 33P; ruff yeşil. Üretim-kodu değişmedi.

## aday-65 (2026-11-12): madde-5 partili-üretim — ÖLÇÜM-TURU TAMAM, madde KAPANDI (geri-alma-kararı)

Uygulandı→ölçüldü→GERİ-ALINDI (dr4'ün-kendi-şartı "ön-ölçüm-şartlı"nin-sonucu).
Gerçek-yol-ölçümü (tests/benchmark_embed_window.py; gerçek-fastembed; ayrı-
süreç; aynı-sentez-belge 900-parça → 1710-girdi İKİ-koşumda-birebir-aynı):
- ÖN (tüm-belge-listeleri): tepe 1209.8 MB, build 65.2 s
- SON (partili, pencere-256): tepe 1225.4 MB, build 62.1 s
→ Liste+tokenizasyon-fazı modele/ONNX-baskınına-görede-~%1 (gürültü-bantı);
KAZANÇ-NÖTR. Yama-matematiği-birebir-doğrulandıydı (fake-Engine testleri:
pencere-4 vs tek-pencere np.array_equal + segment-sırası-eşit) AMA sürüm-
imzası recipe_source=build-kaynağı-içerir → kaynağın-değişmesi mevcut-
semantic-disk-cache'i-geçersizleştirirdi (kullanıcıda ~645s-rebuild) —
ölçülmüş-kazanç-nötr-yken bu-maliyet-anlamsız → GERİ-AL. Kanıt: v44-şu-an
aday-64-paketindeki-v44-ile-BYTE-BİREBİR (zip-diff ✓) → cache-imzası-değişmedi.
Madde-5 KAPANDI (ölçüm-kararı; tekrar-önerilmez — çok-büyük-dokümanda-kazanç
linear-ama-~%5-altı). Kalıcı-artefakt: benchmark_embed_window.py (RSS-ölçüm-
aracı; yük/save-sahte, model-gerçek, ayrı-süreç-kuralı).
Test-dersleri (aday-65): WordLevel-tokenizer-uzun-satırı-az-token'a-indirir →
bölme-testi-embedding_slices-yoluyla-deterministik-yapılmalı; acquire_embedding
havuzu-sahte-factory'yi-önbellekler → autouse-pool-clear-fixture zorunlu;
build-hataları-kapıda-yutulur (log.warning) → raise-testi-caplog'la.
