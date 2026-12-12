# Dış-rapor-8 doğrulaması (2026-11-12) — ölü-kod taraması: "gerçek mi sahte mi?"

Rapor: AST tanım-atıf grafiği + vulture iddiasıyla ~1.840 ölü satır (%3,3).
**Baz-teyidi: raporun md5'i (`c98b5217…`) ve 25.037-satır bizim GÜNCEL ağaçla
birebir** → aday-60a-sonrası ağaca bakmış (dış-5/6/7'nin bayatlık-sorunu YOK).
Yöntem-imiz: ~80 tanım-iddiasının TAMAMINA AST-tanım-sayımı + TANIM-DIŞI-tam-atıf
taraması (src+tests+scripts, head-SİZ) + şüpheli-sitelerin satır-içerik-denetimi.

## HÜKÜM: GERÇEK ve yüksek-kalite — 2 yanlış girdi (biri tehlikeli)

### Doğrulanan kitleler (rapor ✓)
- **v44 tanımlar (32):** 30'u ÖLÜ-DOĞRULANDI (tanım-dışı-atıf-yok: call_local,
  librarian_mode_query, _retry_call, _delete_session, _check_gguf_model_exists,
  get_all_sessions_for_pdf, _parse_ollama_native_stream_line, get_health_report,
  _after_history_load, _show_older_messages, _delete_all_sessions, get_cache_stats,
  _total_msg_count, _on_theme_change, remove_by_prefix, try_acquire_ctx,
  to_toml_string, is_separator_line, _table_preference_from_messages,
  np_array_to_list, _highlight_search_results, set_section, reload, is_table_line,
  _scroll_to_bottom, _start_ollama_key_check, FuzzyKeywordMatcherFast*,
  RepetitionDetector.detected*) — (*: kaba-grep'te CANLI-göründü; satır-içeriği
  yalnız YORUM/docstring-mention → ölü). 2'si TEST-BAĞLI (rapor §6 doğru:
  send_message_map_reduce ← test_page_scope:249,302; safe_after ← iscten_migration:92
  + inceleme:48; _iscten_after ← inceleme:40).
- **merged tanımlar (42):** HEPSİ ölü/yalnız-kendi-dosyası-docstring+__all__-mention
  (ThreadedLocalPreprocessor, VNLPPatch, RuntimeProtectionLinux, TableSupport,
  MACDetector, epub_to_document, parse_markdown_to_document [v44:16230 YALNIZ
  docstring-akış-açıklaması — çağrı-değil], tokenize [siteler başka-symbol], …).
- **vnlp_patch (5):** process_user_query/process_pdf_text/enrich_keywords
  (yalnız-kendi-dosyası), has_cjk_chars, get_status → ölü ✓ (%20,8-iddiası tutarlı).
- **_page_known, _hepsini_kapat:** ölü ✓.
- **Ölü-sabitler (11/11 ✓):** _CACHE_FILE, _TERIM_KOK_DESENI, BM25ChunkIndex
  (yalnız-docstring), v44-FASTEMBED_AVAILABLE (yalnız 267/271-atanıyor — merged'ın
  kendi-ayrı-flag'i canlı, karışmadı), MAX_VISIBLE_MESSAGES, CHAR_PER_TOKEN,
  PDF_NAME_MAX_TOOLBAR, SCROLL_DELAY_MS, AUTOSAVE_INDICATOR_MS, MAP_REDUCE_* (2).
- **Etkisiz-atamalar (7/7 ✓):** 24573 hedef_yolu (raporun "yalnız yan-etki
  (content-type) için çağrılıyor" notu DÜRÜST — silinirse-çağrı-kalmalı!), 8661
  best_chunk_idx, 3663 table_finish_callback (kabul-edilip-saklanmıyor + 19335'te
  boşuna-lambda), 19717 map_reduce_mode (gövde-okumuyor), 12590-12594 arama-
  artıkları, 5369 _table_repeat_threshold.
- **_pages-ikiz DOĞRULANDI:** 10057 & 10634 — 25-satır-gövde-hash'i BİREBİR-eşit.
- **sessiz-except 105: BEŞ-İSABET-EXACT** (app 71 / merged 10 / embed 7 / yedek 5 /
  models 4 — AST-sayımı-birebir).
- **__all__ 107-export ✓**; star-import-yok → gerçek-kullanıma-indirgem-mümkün.
- **_guvenli_ad-kural-farkı ✓** (notlar stem[:60] vs okuma tam-ad[:80] — drift-riski-real).
- **getattr-tuzakları ✓** (RATE_LIMIT_* canlı — rapor kendi-s_uncu).

### RAPOR-YANLIŞ (2)
1. **TEHLİKELİ: `pdfchat_chunking.split_document_chunks` (144-147) "ölü" DEĞİL —**
   TAM-TERSİ: 16-atıf; v44 BM25/Semantic build-yolunun gerçek-bölücüsü + 3-test-
   dosyası import ediyor (aday-60a-fix'te-geçtik). Silinirse app+test KIRILIR.
   (Raporun ref-grafı cross-module-import'u kaçırmış.)
2. **`SharedEmbedding.build_slot` "ölü" kanıtlanamaz:** v44:16682
   `getattr(model, "build_slot", None)` + çağrı-var → raporun-KENDİ-getattr-
   kuralıyla-çelişiyor. Dinamik-atıf-varken-silinmez.
- Ders-kaydı: ölü-kararı-için satır-içerik-denetimi ŞART (docstring/prose-mention
  3-kez-false-pozitif-üretti: FuzzyKeywordMatcherFast, detected,
  parse_markdown_to_document — hepsi-için-içerik-bakıldı, karışıklık-çözüldü).

## aday-61 ÖNERİSİ (uygulama-YOK; onay-bekler; kademeli)
1. **Grup-1 (yüksek-getiri, ~470 satır):** send_message_map_reduce
   (test_page_scope-pini-ile-BİRLİKTE-yeniden-düzenlenir), call_local,
   _load_session_file (+_delete_session/_delete_all_sessions — oturum-UI üçlüsü
   AYRI-karar: özellik-geri-gelirse-yanlış-silme), librarian_mode_query, _retry_call
2. **Grup-2 (merged ~290 satır):** 5-ölü-sınıf + 42-listesi + __all__-gerçek-kullanıma
   -indirgem (star-import-yok-güvenli; aday-60-pinleri-ile-uyumlu)
3. **Grup-3 (etkisiz-atamalar):** 7-madde — hedef_yolu ÇAĞRI-KALARAK, best_chunk_idx,
   map_reduce_mode (çağıran-arg'larıyla), arama-artıkları, _table_repeat_threshold
4. **Grup-4:** _pages-ikiz-birleştirme (ortak-mixin/yardımcı — davranış-eşdeğer),
   _guvenli_ad-tek-modüle-alma (İKİ-modül-import-değişir + testler)
5. **Grup-5 (düşük):** vnlp 5-ölü-fonksiyon; ölü-sabitler (11)
Kapanış-kuralı (aday-60a-dersti): her-grup → tam-pin-taraması + --collect-only
0-error + aynı-process-koşum + ruff + paket.
Süreç-notu: sessiz-except-105 için AST-kapı (rapor-önerisi) = ayrı-karar.

## aday-61 G1 UYGULANDI (2026-11-12, "devam et"=onay)

SİLİNEN (415-satır; 25037→24622): send_message_map_reduce (197), call_local
(107), librarian_mode_query (58), _retry_call (46), MAP_REDUCE_CHUNK_PAGES +
MAP_REDUCE_OVERLAP (kohezif; MAX_CHUNKS/EARLY_EXIT kalır — G5-cascade).
OTURUM-UI-ÜÇLÜSÜ (_load_session_file/_delete_session/_delete_all_sessions)
BİLİNÇLİ-HARİÇ: özellik-kararı-kullanıcıda. Test-pini-öncesi-ders-uygulandı:
test_page_scope:249/302 setattr-pinleri → raising=False (pin-ANLAMI-korunur:
tanım-geri-gelir-ve-çağrılırsa-yine-fail).

Gates (SERT-kural): tam-pin-taraması → yalnız 2-bilinçli-pin; TÜM-tests
--collect-only → 3381/0-ERROR; aynı-process (page_scope-xvfb + iscten +
inceleme + qa + lifecycle + retrieval + aday60) → 203P+2S; ruff yeşil.
Not: raporun-G1-tahmini ~470 idi — fark = oturum-üçlüsü-hariç (62+37+15=114).

## aday-61 G2 UYGULANDI (2026-11-12, "devam et"=onay)

merged_auxiliary_modules: 5-ölü-sınıf silindi (ThreadedLocalPreprocessor 114,
VNLPPatch 84, RuntimeProtectionLinux 46, TableSupport 32, MACDetector 16) +
__all__ 107→40 (kullanım-unionu: from-import + attr [aux/mm/merged] +
string-getattr; **TurkishNormalizer "merged."-alias'ıyla-CANLI-çıktı — düşme-
listesinden-çıkarıldı**, A60a-kuralı-yine-kanıtlandı) + header-docstring-dürüst-
güncelleme. Boyut: 10.739→10.284 (−455). İki-uygulama-tuzak-dersti: (1) __all__-
regex-miss → write-fail → sınıf-silmesi-de-KAYBOLDU (tek-script-tekilliği;
import-assert-bunu-yakaladı); (2) sınıf-silme-yeniden-koşuldu.

Gates: tam-pin (5-sınıf) → yalnız-header-silme-kaydı ✓; ruff yeşil ✓;
collect-only 3381/0-ERROR ✓; aynı-process-koşum: 9-dosyalık-batch **204P+2S**
(aday60'sız) + aday60-TAM-yalnız **10P**.

## KİRLİK-KAYDI (G2-dışı; eski-izolasyon-borcu)

test_bellek_aday60::test_y2_capraz_thread_salim_defteri_temizler + test_okuma
GUI-testleri same-process'te (xvfb): okuma-×2-fail (im_komutları-IndexError,
konum-hatirlatma). İzolasyon-daraltması: kirletici-birebir-Y2-thread-testi
(nonsdaemon-thread+join → sonraki-Tk-örnekleme Tcl/threading-edge şüphesi);
G2-dokunmadı (okuma-G0-beri-değişmedi; Y2-testi-de). Kanıt: daraltma-zinciri
(9'lu→4'lü→3'lü→birebir) + aday60'sız-yeşil + aday60-yalnız-yeşil.
FOLLOW-UP (aday-61x önerisi): Y2-testine-Tcl-init-guard (mini-Tk-create/destroy
öncesi) veya okuma-GUI-testleri-batch-ayrımı — kullanıcı-istersen.

## aday-61 G3+G5 UYGULANDI (2026-11-12, "devam et"=onay) + İKİ-YENİ-RAPOR-DÜZELTMESİ

**Düzeltme-A (TEHLİKE-ÖNLENDİ):** _hepsini_kapat RAPOR-YANLIŞ — @atexit.register-
süslü (dekoratör-satırı-ad-içermediği-için-tarama-ölü-sanmıştı; benim-dis-8-
taramam da öyle demişti — İKİMİZ-de-yanılmışız). Silinse çıkışta embedding-çocuk-
süreçleri sızardı. KORUNDU (import-zinciri-kanıtı).
**Düzeltme-B:** map_reduce_mode-PARAM ile self._map_reduce_mode-ATTR farklı:
attr CANLI (17527-okuma, 12153/13331-yazma) → yalnız _worker-param (19301→) +
3.-pozisyon-geçiş-argümanı (18760) HİZALI-silindi (attr-kalır).

G3 (etkisiz): worker-param+geçiş, best_chunk_idx→_, hedef_yolu→yalın-çağrı
(content-type-yan-etki-korunur — raporun-notu-uygulandı), table_finish-
callback-ölü-lambda ×3-satır (lokasyon-temelli; trailing-space-tuzuçası-kayıtlı),
__slots__-girdi+atama (_table_repeat_threshold), arama-artıkları init×3+reset×1,
_highlight_search_results (gövde-pass; G3'e-eklendi).
G5: sabitler ×9 (7-sabit + BM25ChunkIndex-alias+docstring-mention + v44-
FASTEMBED-×2 — merged'ın-kendi-flag'i-KALIR), vnlp 6-fonksiyon (rapor 5 +
cascade: enrich_query_with_ner yalnız-ölenden-besleniyordu; _CJK_RANGES 147'de-
CANLI→KALIR; _count_diff 299'da-CANLI→KALIR), _page_known. vnlp: 525→377 (−148).

Boyutlar: v44 24621→24598 (−23), vnlp −148, local_actions −4. Toplam-G1+G2+G3+G5:
**−1.042 satır** (26.776 → 25.573; 25.037+10.739'tan).
Gates: F401-oto-fix (src) + ruff All-checks-passed; collect-only 3381/0-ERROR;
aynı-process 227P+2S (xvfb, 10-dosya) + aday60-yalnız 10P; tam-pin-taraması →
yalnız-3-bilinçli-kalan (merged-flag, atexit-def, backward-compat-def).

## aday-61 G4 UYGULANDI (2026-11-12, "devam et"=onay) + BİR-RET

1) _pages-ikizi → ortak-yardımcı: _sayfalari_birlestir(chunks, page_map,
chunk_metadata) modül-düzeyi (sayfa-metni-çek-bölgesinde); SemanticIndex +
BM25PageIndex property'leri delegasyon-aşağısı (aday-41-önbellek + taze-kopya-
sözleşmesi KORUNDU). Canlı-kanıt: build→_pages 2-sayfa, önbellek-tutarlı,
taze-kopya (p1 is not p2). Satır: 24598→24599 (−20-property + +19-yardımcı;
amaç-dedup, satır-değil).
2) _guvenli_ad-BİRLEŞTİRME RET: kurallar bilinçli-farklı ve DİSK-ANAHTARINA-
BAĞLI (notlar stem-60; okuma tam-ad-80) — tekilleştirme mevcut konum/im/not
dosyalarını yetim-bırakır. Yerine çapraz-uyarı-docstring (iki-modül;
davranış-sız). Raporun-drift-riski-bulgusu bu-şekilde-mitigasyon.

Gates: ruff yeşil; collect-only 3381/0-ERROR; aynı-process 227P+2S (10-dosya-
xvfb) + aday60-yalnız 10P. TOPLAM aday-61 (G1+G2+G3+G5+G4): ~-1.042 satır +
ikiz/yardımcı-dedup; v44 25.037→24.599, merged 10.739→10.284, vnlp 525→377.
aday-61 TAMAMLANDI.

## aday-62 (2026-11-12): OTURUM-YÖNETİMİ ÖZELLİĞİ GERİ GETİRİLDİ (kullanıcı: "özellik-geri-gelsin")

G1'de bilinçli-hariç bırakılan üçlü (_load_session_file 62, _delete_session 37,
_delete_all_sessions 15 — HEPSİ-canlı-amaçsız-duruyordu) tarayıcı-penceresine
("PDF Geçmiş Oturumları" _open_session_browser) "Eski oturum dosyaları" bölümüyle
yeniden bağlandı: (1) modül-düzeyi _legacy_session_dosyalari(klasor=None) —
.toml/.toml.gz mtime-desc, testlenebilir; (2) erken-dönüş artık legacy-varsa-
pencere-açar; (3) bölüm: satır-başına ad+KB+mtime + [Yükle]→_load_session_file +
[Sil]→_delete_session + "Eski oturumların tümünü sil"→_delete_all_sessions
(kendi-askyesno'su-var). Yeni-sistem (pdf-session) bölümü-dokunulmadı.

Testler: test_oturum_aday62 (5P: liste-sıralama/süzme, olmayan-klasör, 8-kaynak-
pini, GUI-tarayıcı-bölümü-canlı [App+xvfb, buton/etiket-dolaşımı], GUI-sil-tekli).
İki-test-dersi: (1) save_session_compressed data'sız session_id → load
.corrupt-karantinaya-taşıyor (üretim-doğru; test-data düzeltildi);
(2) monkeypatch'li PDF_SESSIONS_DIR mkdir'siz → listdir-FileNotFoundError
(üretimde import-zamanı makedirs-var). Gates: ruff yeşil; collect 3386/0-error
(+5); aynı-process 39P (aday62+gecmis_goster+okuma+inceleme+iscten-xvfb);
aday60-yalnız 10P (bilinen-borç). v44: 24.599→24.667 (+68).

## aday-62a (2026-11-12): 7. KOŞUMUN 2F'si — İKİSİ DE BENİM; kök+düzeltme

**F1 (üretim — G4 off-by-one):** G4'te _sayfalari_birlestir yardımcısını
_sayfa_metni_cek'in end_lineno'suna YANLIŞ indeksle eklemiştim → yardımcı
fonksiyonun İÇİNE girdi ve son `return ""`'i yuttu (helper 19-satır-olmuştu) →
sınır-dışı-sayfa None dönerdi (sözleşme ""). test_ikinci_kaynaklar yakaladı
(sözleşme-testi işini yaptı ✓). Fix: yutulan ölü-return helper'dan çıkarıldı +
`return ""` geri. Kanıt: ("A\fB\fC",2)=="B", (…,9)=="", düz-metin-korunur,
_pages-önbellek/taze-kopya OK.
**F2 (test — singleton-kirliliği):** benim aday-60 Y2-testleri
`app.LockManager()` çağırıyordu; LockManager `__new__`-SINGLETON (1146;
ConfigManager da öyle) → lm = app.lock_mgr'in KENDİSİ; test try_acquire("send")
ile bitip bırakınca gerçek-kilit kirli kaldı → lifecycle'nin
test_normal_worker_... ön-koşul-acquire'ı düştü. İzolasyon-kırılmazlığı
gizliyordu: xvfb-pencerelerimde GUI-popülasyon-farkı + Docker'da-GUI-skip.
Bisect-zinciri (60-dosya→30→15→8→4→2→Y2) + DIAG (send-locked:True, _sahip-dolu)
kökü-gösterdi. Fix: Y2-testleri özel-kilit-adı ("aday60-y2-test*") + açık-
release. Ders-kayıtları: (1) singleton-sınıf-testleri özel-ad KULLANMALI;
(2) xvfb-pencere-kanıtı Docker-popülasyonunu temsil etmez — koşum-fix'lerinde
env -u DISPLAY ile-mirror-koş.
Gates: [60+lifecycle] 64P; TAM a→o-penceresi+lifecycle (Docker-mirror)
**1893P/620S 0-F**; collect 3391/0-error; ruff yeşil.

## ZİNCİR-6 / 7. KOŞUM — TAM YEŞİL (2026-11-12, kullanıcı-çıktısı; aday-62a-paketi)

- **--test headless:** 2518P / 876S / **F=0** (6.-koşum: 2472P/14F → tam-temiz)
- **--test Xvfb (5-grup):** 466P+3S, 448P+2S, 1351P, 606P+1S, 459P+1S (1-warning:
  fastembed mean-pooling — bilinen-upstream-uyarı), 56P+1S → 3390-test-yeşil
- **--appimage:** model-doğrulama ✓, appimagetool/runtime paket-içi ✓,
  build ✓ → **dist/pdf-chat-3.12.0-x86_64.AppImage**; duman ×2 OK ("Uygulama
  penceresi, normal yanıt, tkinterweb ve Tk yıkıcı kuyruğu OK"); Argos
  tr_en/en_tr/it_en indirildi-pinli
- **--run (Docker):** Startup-guard 4/4; sistem-paketleri 4/4; kullanıcı 61-
  sayfalık-PDF: 625-element, BM25-build 177.8s (1182-parça), **"Embedding
  süreci hazır (pid=34)"** ✓, Semantic-build 644.7s, **aday-44 idle-unload
  ×2-canlı** ("ONNX belleği bırakıldı"); sorgular: ollama-402→**çevrimdışı-
  ekstraktif-yedek** ✓ (kredi-bitti-bilinen), **Groq-stream ✓** (budget-
  kısaltma-warning-normal), extract-intent ✓; autosave + pdf-session ✓;
  rich/tablo-grid ✓
- **Keyring (aday-63 Docker-beklentisi-teyit):** "Keyring kullanılamıyor —
  ollama/groq/cohere DÜZ METİN" ×3 → Docker'da-SecretService-yok → A5-uyarısı
  (migrasyon-log'suz-beklenen: taşıma-başarısızsa-log-yok-kuralı). Host-
  AppImage'ta-GNOME-keyring-varsa-migrasyon-görünecek (takip).
- İzleme-kalananlar: F1-çeviri-henüz-denemedi (paketler-hazır); tarayıcı-
  "Eski oturum dosyaları" bölümü-açılmadı-görünüyor; ~90-ileti-kırpma-2-mesajla
  tetiklenmez-beklenen.
SONUÇ: zincir-6'nın-en-büyük-yeşil-koşumu; 0-beklenmedik.

## aday-61x (2026-11-12): FOLLOW-UP KAPANDI — "Tcl-edge" şüphesi YANLIŞTI (düzeltme-kaydı)

G2-kirlik-kaydındaki "nondaemon-thread+join → Tcl/threading-edge" şüphesi
YANLIŞ çıktı: test_okuma GUI-testleri w._send() akışıyla GERÇEK 'send'
kilidini alır — aday-60 Y2-testinin singleton (app.lock_mgr) üzerinden
bıraktığı KİRİLİ send-kilidi o-akışı blokluyordu (history-boş → IndexError/
assert-fail). Aynı-kök, iki-belirti: lifecycle-ön-koşul-acquire + okuma-_send.
Nedensel-kanıt: özel-ad+release-fix (aday-62a) sonrası ORİJİNAL-reprolar
yeşil — [60+xss+okuma] xvfb 20P (G2'de 2F-ydi), [60+okuma+gecmis_goster]
xvfb 21P. aday-61x'in-Tcl-guard-işine GEREK YOK; yerine kalıcı-guard:
Y2-testlerine rezerve-ad-invariantı ({send,pdf,history,ui} ∩ _sahip = ∅)
+ docstring-singleton-dersi. Gates: [60]-yalnız 10P; collect 3391/0-error;
ruff yeşil. Ders: belirtili-olmayan-"şüphe"yi-kayda-geçirirken-mekanizma-
kanıtı-da-aranmalı (A10-deseni).

## 8.-KOŞUM — SANDBOX-FAZI (2026-11-12, "devam et"=aday-66-paketi-tam-doğrulama)

**A) TAM-HEADLESS (tek-process): 2530P + 875S, 0-F — 156.99 s** ✓ (7.-koşum:
2518P/876S; +12P = aday-64/66 yeni-testler; skip -1).

**B) XVFB (grup-yöntemi — 7.-koşum-precedenti; tek-process-yapısal-yavaş:
48%-at-1750s iki-denemede): TÜM-GRUPLAR 0-F.**
- G1 aday60-YALNIZ 10P (kural-kayıdı) + G1+G2-kompozisyon 43P ✓
- G3 672P+3S (145s) · G4a 229P (26s) · G4b-dörtlü: 496P+255P+203P+81P=1035P ✓
- G5 905P+3S (92s) · G6 parçalı: 39P + 70P(bireysel 4-dosya) + 102P + 15P +
  266P+2S ✓ — hesaplanan-toplam ≈3384 (3405-Δ21: grup-bazlı skip/sınır-sayımı).

**C) --appimage ve D) --run: Docker-gated — sandbox'ta-Docker-yok → kullanıcı-
tarafında (pdf-chat.sh --appimage/run_all; 7.-koşumdaki-yöntem).**

**8.-KOŞUM-TANILARI (yeni-dersler):**
1. **tmpfs-/tmp (992M-RAM) dolması = asma/F/Killed-kökeni:** kill-artıkları +
   test-/tmp-yazımları tmpfs'i doldurur (Errno 28) → RAM-baskısı (tmpfs=RAM) →
   OOM-kill. ÇÖZÜM-DESENİ: TMPDIR=disk'e-yönlendir (TMPDIR=$HOME/k8tmp) +
   kill-artıklarını-bracket-pkill ile temizle (pkill-kendi-komutunu-kenetler!)
   → asma/F TAMAMI geçici-ydi; temiz-koşuda-birebir-yeşil.
2. **4-dosya-triple-çapraz-etkileşim (surukle_birak+table_and_text+caption+
   evidence):** grup-koşusunda Errno-39 (fastembed-model-dir rename/rmdir-race;
   paylaşılan-pdfchat-tests- kökü) — DETERMINİST; 6/6-çift-✓ → koşum 2+2-ile
   tamamlandı. G2-deseni-ailesi (kompozisyon-duyarlı); aday-66-DEĞİL (yalnız-
   logging-değişimi; mekanizma-preloader/model-dir — önceden-varolan-sınıf).
3. venv-sandbox = Python-3.13.18 (ortam-kur; kullanıcı-makinesi 3.12.16 —
   koşum-karşılaştırmasında-not).

## 8.-KOŞUM KULLANICI-ÇIKTISI + aday-66a DÜZELTME (2026-11-12/13)

Kullanıcı-Docker-koşumu (--test): **2527P+876S + 4F** — F'lerin-4'ü-de-aday-66-
caplog-testleri; stderr'de-uyarılar-DOĞRU-emis-yaparken caplog.records-BOŞ →
caplog root-propagation-bağımlılığı kullanıcı-pytest'inde-farklı (requirements'ta
pytest-PİNİ-yok → Docker-build-farklı-sürüm; sandbox-9.2.0-yeşildi). Ürün-kodu-
doğru (uyarılar-çıktı ✓). **aday-66a-fix:** 4-test caplog'UN-tamamen-çıkartıldı →
kaynak-logger'a-doğrudan-handler helper'ı (_pdfchat_log_yakala; her-dosyada-
özet, pytest-sürümünden-bağımsız). Ek-sandık-dersleri: (1) basetemp-PARENT-dizini
yoksa pytest-9.2 FNF verir (mkdir -p-hijyeni; 3×-tekrarlanabilir-kanıt);
(2) docstring-içine-import-sokma-tuzagi (55-docstring-repair).
Gates: 18P+2S-birlikte, 66-xvfb 8P, 55-xvfb 7P, dokunulan-kompozisyon 115P
(xvfb), collect 3404, ruff yeşil. Beklenti: kullanıcı --test-yeşil → zinciri
(--appimage/--run) tamamlayabilir.

## 8.-KOŞUM KULLANICI-TAM-ÇIKTISI (2026-11-13, aday-66a-paketi) — ZİNCİR-ÇALIŞTI; SEMANTİK-BUILD-KONUSU-AÇIK

**A) --test headless: 2531P + 876S, 0-F (450.7s)** ✓ — aday-66a'nın-4-düzeltmesi-
tutarlı (önceki-4F artık-yeşil; 2527+4=2531).
**B) Xvfb 6-grup (pdf-chat.sh iç-kabuk): 466+3S, 451+2S, 1315P, 635+1S,
438+1S+1-warning(fastembed mean-pooling-bilinen-upstream), 94+1S = 3399P+8S 0-F** ✓
**C) --appimage ✓:** model-dogrulama → import/Zeyrek/BM25-kimlik/OCR-duman ×2
(headless + extracted; headless-smoke'taki tk.Tk() TclError beklenen-desen) →
dist/pdf-chat-3.12.0-x86_64.AppImage (520.6 MB squashfs) + Argos tr_en/en_tr/it_en
pinli-indirildi (114+118+83 MB).
**D) --run:** guard 4/4 ✓; preloader 4/4 (NLTK/SpaCy/FastEmbed-pinned/tiktoken;
Argos yüklü); 2-PDF (61-sayfa + 130-sayfa) → BM25 ×2 (97.7s/1182-parça + 67.4s/
2310-parça) ✓; **Embedding süreci hazır (pid=31)** ✓ (aday-44-süreç-yolu-canlı);
Groq-stream ✓ (finish_reason=stop ×2); Cohere-stream ✓ (COMPLETE);
keyring-"DÜZ METİN" ×2 (groq/cohere — Docker-beklentisi); autosave+session ✓;
temiz-kapanış ✓.

**TEK-KONU — SEMANTİK-BUILD ×2 BAŞARISIZ (graceful):**
- 03:06:43 + 03:22:42: "Embedding süreci 900 sn'de yanıt vermedi" (aday-66-
  select-timeout ×2-FIRED) → "Semantic indeks hata: EOF/zaman-aşımı" →
  BM25-only devam; sohbet-akışı-HİÇ-bozulmadı (Groq/Cohere-yanıtlar-tam).
- **Kanıt-zinciri (log):** pid=31 kimlik-cevabı-HIZLI (02:50:08 hazır) ama
  embed-isteğine-900s-sessizlik; 03:00:10 **idle-unload IN-FLIGHT-isteğin-
  ORTASINDA** ateşlendi ("ONNX belleği bırakıldı"); 03:06:43-timeout'tan-2s-
  sonra PDF2'nin-kimlik-doğrulaması **KeyError 'kimlik'** aldı (aday-66-sarması
  doğru-teşhis: "kimlik yanıtı biçimi geçersiz") → **GEÇ-YETİŞEN STALE EMBED-
  YANITI boruda-bekliyordu** → çocuk-ölü-değil YAVAŞ'tı (ilk-model-yüklemesi+
  çıkarım >900s; 7.-koşumda-toplam-644.7s — bu-koşumda 2-PDF-yarışı+RAM-baskısı
  eşiği-aşırıyor). pid=48-restart ✓; ikinci-çocukta-da-embed-900s-sessiz.
- **aday-66-kapısı-DEĞERİNİ-GÖSTERDİ:** eski-kodda-burası-SONSUZ-ASILMA-olurdu;
  şimdi-loglu-graceful-fail + oto-restart + sistem-yaşamaya-devam.
- **aday-67 ÖNERİLERİ (onay-bekler — davranış-değişikliği):** (1) timeout-sonrası
  stale-yanıt-tahliyesi (okunabilir-hepsini-at → desync-zehirlenmesi-sonu);
  (2) idle-unload'a in-flight-guard (istek-havada-ysa-bırakma); (3) varsayılan-
  timeout 900→1800 (veya-kullanıcı-çevresiyle-DENEME: **kod-yok!**
  `PDFCHAT_EMBED_OKUMA_TIMEOUT=2400 ./pdf-chat.sh --run` — yavaş-çocuk-
  hipotezini-doğrudan-sınar).

## aday-67 UYGULANDI (2026-11-13, "devam et"=onay) — embedding-dayanıklılık 3-madde

(1) **Zaman-aşımı → çocuk-KURBAN** (embed_islem._oku): stale-yanıt-tahliyesi —
8.-koşum-kanıtı (geç-yetişen embed-yanıtı kimlik-doğrulamasını-KeyError'ladı);
satır-sınırı-bilinmediğinden-resync-imkânsız → boru-yok-edilir, EPIPE-kanıtı
test'te (stale-yazım-artık-fiziksel-imkânsız). (2) **idle-unload in-flight-
guard** (_unload_semantic_model): hizmette_mi()-True-iken kapat_sureci-
ERTELENİR (model+sayac kor; sonraki-turda-bırakır) — havada-istek-varken-
build-öldürme-yok. (3) **varsayılan-900→1800s** (PDFCHAT_EMBED_OKUMA_TIMEOUT
levieri-aynen; yavaş-çocuk-headroom). Testler test_bellek_aday67 **4P**
(timeout-kill+EPIPE-tahliye; hizmette_mi-exchange-sayacı; guard-skip+sonra-
bırak; 1800-pin+env-levar-pini) + aday-66-fake'ine-_hizmette (beklenen-bakım).
**66a-TEŞHİS-DÜZELTMESİ (önemli):** 4F'nin-kökü-pytest-sürümü-DEĞİL → **v44:106
`log.propagate = False`** (uzun-süreçli-tasarım: root'a-ikinci-yazmayı-engelle)
→ caplog root-capture'ı-HER-ortamda-kırar; sandbox-geçmişse-farklı-mekanizmada-
dikkat-başkası-yok. aday-66a'nın-direct-handler-fix'i-herhalde-doğruydu; ders:
pdfchat-logger'ı-için-caplog-HİÇ-kullanılmaz (direct-handler-standart;
aday-67-testlerinde-bir-daha-caplog-tuzak-düştüm-→-4P'ye-geçtim).
Gates: ruff yeşil; collect 3408; embed/pool/semantic-batch 39P+1S; aday60 10P.

## 9.-KOŞUM SANDBOX-FAZI (2026-11-13, aday-67-paketi) — HEPSİ-0-F

**A) TAM-HEADLESS: 2534P + 875S, 0-F (131.8s)** ✓ (+3P: aday-67-testleri).
**B) XVFB (grup; dersler-uygulanır: basetemp-parent-mkdir, bracket-pkill-ayrı-
call, tmpfs-hijyeni, viewer-grubu-4'lük):** G1-aday60-yalnız 10P · G2-kompozisyon
37P · G3 492P+2S · G4 872P+1S · G5 1018P · G6 505P+3S · G7-yarı ve-4'lük-parçalar
(66P, 105P, 29P+1S, 41P) + G7b 225P+2S — toplam ≈3400P+8S **0-F** (tek-warning:
fastembed mean-pooling-bilinen). G7 (viewer-ağır-grubu) ilk-denemede-1700s-aşıldı
→ OOM-Killed-4'lük-deseni (8.-koşum-G6-precedenti uygulanıp-yeşile-çözüldü;
pkill-kendi-komutunu-yeme-dersi-bir-kez-daha-tecrübe-edildi: pytest-metni-içeren
komutta-asla-pkill-yok — ayrı-call).
**C/D --appimage/--run: Docker-gated → kullanıcı-tarafı (aday-67-paketi-aynı:
8db1af62…e30f6).** Beklenti: --test-2534P-0-F; --run'da semantik-artık-1800s-
eşiği + stale-tahliye + unload-guard ile-yeşile-yakın (kullanıcı-çıktısı-beklenir).

## 9.-KOŞUM KULLANICI-ÇIKTISI (2026-11-13, aday-68-paketi; ~07:36-08:00 oturumu)

--run: guard 4/4 ✓; preloader 4/4 ✓; 61-sayfa-PDF → document-cache ✓; BM25-ready
145.5s/1182-parça ✓; Embedding-süreci hazır pid=31 (07:51:50) ✓; Groq-stream ✓
(finish=stop; "Bu belge ne hakkında?" → 1963-char-yanıt); HTML-viewer ×8 açılış/
temizlik-döngüsü ✓ (tmp-dir-her-seferinde-siliniyor); SpaCy-sistem-dizinden ✓;
keyring-"DÜZ METİN" ×2 (ollama/groq — Docker-beklentisi); session+autosave ✓;
**temiz-kapanış ✓**.
**SEMANTİK-BUILD: YİNE-TAMAMLANAMADI ama-BU-SEFER-FARKLI-KALIP:** hiç-timeout-
log'u-YOK (8.-koşumdaki-900s-WARNING-bile-gelmedi). Zaman-çizgisi: embed-ready
07:51:50 → kullanıcı-kapanışı 08:00:30 (8-dk-40s) → build-hâlâ-çalışırken-kapandı
(1800s-eşiğine-HENÜZ-ulaşmamıştı). SemanticIntentResolver-07:57:04-ÇALIŞTI
(57-şablon-embed) → çocuk-modeli-yükleyip-embed-yapabiliyor; build-embed-isteği
(1182-segment) req_lock-kuyruğunda-yavaşlıyor/bekliyor. Kapanış-graceful:
"semantic=1 tamamlanamadı; sonraki açılışta yeniden hazırlanabilir" ✓ (aday-67-
kurban/guard-yolları-bu-oturumda-fire-etmedi — istek-son-suçlanmadı).
**HÜKÜM:** Sistem-B-tarafı-SAGLAM (sohbet/viewer/session/kapanış-hiç-bozulmadı);
semantik-yavaş-çocuk-hipotezi-HÂLÂ-canlı AMA 1800s-bekleme-kullanıcı-sabrını-
çözmez → kök-inceleme (çocuk-neden-8dk+?) benim-tarafımda-Docker-RAM-profilinde
ölçülemez → kullanıcı-davranış-verisi-gerekiyor (uzun-beklemeli-tek-PDF-denemesi
VEYA kid-side ölçüm: /data/system/models/fastembed-pinned-tekrar-kopyalanıyor-mu
her-açılışta?). Semantik-artık-KAPALI-konu-değil: izleme-listesinde, sistem-
sağlığına-dokunmuyor.
**Kullanıcı-hata-bildirimi (HTML-viewer sayfa-jump):** vurgulama-sayfa-23'te
iken-yanıt-penceresinde-başka-sayfa-seçince-viewer-sayfa-23'te-kalıyor →
kod-kanıt-incelemesi-yapıldı (bkz. aday-68-sonrası-bölüm).

## aday-68-sonrası: KULLANICI-HATA-BİLDİRİMİ — HTML-viewer sayfa-jump (2026-11-13)

**Bildirim:** "pymupdf html sayfasında vurgulanan metin sayfa 23'te iken yanıt
penceresinden sayfa 2 seçildiğinde yine sayfa 23 gösteriliyor — hata mı?"
**Kod-kanıtı:** _kaynak_sayfasina_git (v44:23242-23297) — mekanizma:
hf.find_text("Sayfa N / toplam", select=1) + 12×350ms-retry; BULUNURSA
_last_viewer_page+okuma-konumu+status-ok; BULUNAMAZSA yalnız status-err
("Sayfa N başlığı görüntüleyicide bulunamadı") ve **viewer-sayfası-DOKUNULMADAN
kalır**. Vurgulama-sıçraması (sayfa-23) FARKLI-yoldan geliyor (viewer-internal
highlight-anchor; çalışıyor) → kullanıcıda "diğer tıklama çalışmıyor" izlenimi.
**HÜKÜM: GERÇEK-hata/eksik-düşme-yolu** — find_text-eşleşmezse (viewport-sınırlı
arama veya başlık-biçimi-farkı) jump-sessiz-fail → bayat-sayfa-kalır.
**aday-69-ÖNERİ (onay-bekler):** HTML-generator'da her-sayfaya `id="pdf-sayfa-N"`
anchor + _kaynak_sayfasina_git'e-find_text-fail-fallback (fragment/anchor-jump
veya yview-fraction-yaklaşık-atlama) + fail-durumunda-SESSİZ-değil-mesaj.
Kod-değişikliği-onay-sizde.

## aday-69 UYGULANDI (2026-11-13): HTML-goruntuleyici sayfa-jump (kullanici-bildirimi)

Belirti: vurgu-alintisi sayfa-23'e atlyordu; kaynak-dugmesiyle sayfa-2 secilince
goruntuleyici 23'te kaliyordu. KOK (kod-kaniti): pdfchat_pdf_html.py CSS'inde
'text-transform: uppercase' → gorunen baslik 'SAYFA 2 / 61'; iki-jump-sitesi
(v44:23271 kaynak-dugmesi + v44:23589 Git kutusu) find_text('Sayfa 2 / 61')
aradigindan bulamiyordu → sessiz-fail → bayat-sayfa. Vurgu-yolu calisiyordu
cunku alinti-metni normal-case'te.
FIX: (1) CSS'ten text-transform kaldirildi (docstring'e kalici kural notu);
(2) iki-jump-sitesi cift-desen fallback ('Sayfa N / M' + 'SAYFA N / M' —
donusmemis eski-HTML'lerde de calisir); (3) status-mesajlari yonlendirmeli
("goruntuleyiciyi yeniden acmayi deneyin" / "Sayfa N basligi bulunamadi").
Testler test_aday69 2P (donusturucu-cikti: text-transform-deklarasyonu-YOK +
birebir-basliklar + anchor'lar; v44 cift-desen pinleri). Test-dersi: benim-
kendi-CSS-yorumum 'text-transform' kelimesini icerdiginden 'not in' kontrolu
yakaladi → kontrol ':'-lu deklarasyon formuna sikilasti (test dogru calisti).
Gates: ruff yesil; collect 3411; kompozisyon 84P.

## 10. KOŞUM SANDBOX FAZI (2026-11-13, aday-68+69 paketi) — 0-F + KRİTİK-PİN-YAKALAMA

A) TAM HEADLESS: 2537P + 875S, 0-F (137.5s). İlk-koşumda-1F: test_pdf_viewer
eski-tek-desen-kaynak-pinini-sabitliyordu (aday-69-arayüz-değişikliği) →
yeni-çift-desen-pinine-güncellendi (aday-64-değişen-arayüz-dersi-uygulam) →
tekrar-koşum 2537P 0-F. B) XVFB: G1-aday60-yalnız 10P; G2-kompozisyon 40P;
G3 492P+2S; G4 872P+1S; G5 1018P; G6 505P+3S; G7-ağır-grup-OOM → 4'lük-parça-
deseni (9.-koşum-önecedenti): 66/105/29/57/83/73/39/14P → tüm-0-F (toplam
≈3430P+9S; tek-warning fastembed mean-pooling bilinen).
**KRİTİK-YAKALAMA:** pin-düzeltmesi-pakette-yoktu → kullanıcı-Docker --test'i
tam-bu-hatayı-alacaktı; paket-YENİDEN-BUILD + upload (yeni-sha, aynı-ad).
C/D --appimage/--run kullanıcı-tarafı.

## 10. KOŞUM KULLANICI ÇIKTISI (2026-11-13, PDFCHAT_EMBED_OKUMA_TIMEOUT=2400 ile)

run: guard 4/4; preloader 4/4 (NLTK kopyalandı); 130-sayfa-PDF; BM25 210.6s/
2310-parça ✓; Embedding pid=31 ✓; SemanticIntentResolver 57 şablon embed ✓
(çocuk embed yapıyor); Cohere stream ✓ (COMPLETE); HTML viewer ×4 döngü ✓;
keyring düz metin ×3 (beklenen); autosave + temiz kapanış ✓.
SEMANTİK: yine tamamlanamadı ama kullanıcı 08:32:58'de başlayan build'i
08:38:07'de kapattı (~5 dk); 2400 sn eşiğine ulaşmadı, timeout log'u YOK.
Hesap: 7. koşumda 1182-segment 645 sn sürmüştü (kullanıcı makinesi) → 2310
segment ≈ 20-25 dk. TEŞHİS: build ÇALIŞIYOR, kullanıcı beklemesinden kısa.
ÖNEMLİ: build hiç tamamlanmadığı için önbelleğe hiç yazılamadı ("cache'de
kayıt yok" her koşumda) → BİR KEZ (~25 dk) beklenirse önbelleğe yazar ve
sonraki açılışlar anında yükler. Kullanıcıya iletildi.

## KULLANICI BİLDİRİMİ: yer imi hataları (2026-11-13) — KÖK BULUNDU (aday-70 önerisi onay bekler)

Bildirim: (1) "önce yer imi ekliyor listede gösteriyor sonra göstermiyor";
(2) "ilk gösterilen sayfa son yazıyor yer imi yanındaki buton üzerinde".

KANIT ZİNCİRİ:
- Disk katmanı TEMİZ (canlı roundtrip): ekle→oku→ekle→oku→yeniden oku = 2 im
  kalıcı; Türkçe belge adıyla imler dosyası doğru. Yer imleri ASLA kaybolmuyor.
- Kök 1 (yanlış sayfaya kaydetme): _im_diyalogu sayfa'yı _last_viewer_page'den
  alır; bu değişken YALNIZ iki başarılı JUMP'ta set ediliyor (v44:23287, 23614);
  viewer AÇILIŞINDA ve KAYDIRMADA hiç güncellenmiyor; viewer açıkken eski
  değerde kalıyor → kullanıcı 5. sayfadayken im "son atladığı sayfaya"
  kaydediliyor. Listenin ilk satırı hep aynı bayat "son" sayfayı gösterir;
  kullanıcının "o sayfanın imi yok" deneyimi budur (im var ama yanlış sayfada).
- Kök 2 (buton karmaşası): "❖ Yer İmi"nin yanındaki buton "⌂ Son: s.N" — bu bir
  GEÇİŞ KISAYOLU (önceki oturumun son okuma sayfası); sayfa göstergesi DEĞİL.
  Viewer açılışta sayfa 1'den başlar ama buton eski oturumun "son" değerini
  gösterir → kullanıcı bunu anlık konum sanıyor.
- Yan bulgu: HTML viewer page_entry boş başlıyor (placeholder "1") → kullanıcı
  Git kullanmadıysa kapanışta okuma konumu da yazılmıyor.

aday-70 PLANI (onay bekler): (a) viewer açılışında _last_viewer_page + page_entry
geri yüklenen sayfayla başlasın; (b) HtmlFrame.yview ile 500 ms örnekleyici
(API sandbox'ta doğrulandı) → kaydırırken anlık sayfa izlensin; (c) yer imi
penceresinde sayfa DÜZENLENEBİLİR olsun (doğru sayfaya im garantisi);
(d) kapanış konum kaydı izlenen sayfayı kullansın; (e) buton metni netleşsin
("⌂ Son okunan: s.N").

## aday-70 UYGULANDI (2026-11-13): anlık sayfa izleme + açılış geri yükleme + im sayfa düzeltme

Kullanıcı bildiriminin 5 maddesi tam: (a) viewer açılışta okuma konumuna atlar
(_acilista_geri_yukle: başlık-find, load_file eşzamansız olduğundan 600ms'de
başlar, 12×900ms yeniden dener, unload-guard'lı; aday-69 çift-desen fallback
aynen); (b) 500ms sayfa-izleyici (yview-fraksiyon → yaklaşık sayfa; kutu
odaktayken yazmaz; atlamalar hassas-pin tutar — _kaynak_sayfasina_git,
_sayfaya_git, restore üçünde pin-set; pin toleransı 0.75/toplam); (c) im
listesinde sayfa DÜZENLENEBİLİR (satırda CTkEntry + "Git kaydedip gider";
okuma-modülüne yer_imi_duzenle eklendi: etiket/ts/id korunur, <1 clamp,
olmayan-id None); (d) kapanış konumu kutu boşsa izlenen sayfaya düşer;
(e) buton "⌂ Son okunan: s.N" (kısayol olduğu açık).

Gates (kendiminkiler 3'ü yakaladı): aday69 çift-desen sayacı 1→2 (restore 3.
site; pin güncellendi), aday60 yazma-yolu sayacı 4→5 (+yer_imi_duzenle; pin
güncellendi), aday66 bare-pass gerekçesi: 4 yeni pass'e yerinde yorum.
test_okuma '⌂ Son: s.2' pini '⌂ Son okunan: s.2'ye güncellendi.

Koşumlar: TAM HEADLESS 2540P+876S 0-F (177s; ilk koşum 3F — üçü kendi kapılarım,
yukarıdaki uyumlamalarla 0). XVFB: G1 10P; G2 39P; G3 667P+3S; G4 1216P (ilk
koşum 1F-geçici, tekrar 0-F); G5 955P+3S; G6-ağır OOM→9×4'lük-parça
520P+3S 0-F. ruff temiz. Gerçek-GUI testi: test_acilista_son_okunan_sayfaya_
geri_yukleme (konum-yaz→viewer-aç→_bekle==2→kapanış-koruma) Xvfb'de GEÇTİ.

## DATA-KORUYUCU PAKET YENİLEME (2026-11-13, kullanıcı sorusu üzerine kanıt taraması)

Soru: "var olan data klasörü yoklanacak, varsa yeniden indirilmeyecek miydi?"
CEVAP: EVET — her katmanda yoklama var (kod kanıtlı):
- çeviri paketleri: install_translate_paketleri.py:50 "{cift}: yüklü (atlandı,
  ağ kullanılmadı)"; 10. koşumdaki 315MB indirme data-sıfırdandı (rm -rf sonrası
  ilk açılış).
- preloader: _check_* → "yüklü/kopyalandı" yoklaması, "4/4 hazır".
- config: config.toml varsa "56 ayar yüklendi" (anahtarlar dahil); yoksa varsayılan.
- BM25: load_index_from_disk('bm25') hazır ise cache'den bağlanır; "yeni build"
  yalnız yoksa (v44:16177-16230).
- semantik: v44:16281-16288 — hazır cache varsa "Semantic indeks cache'den
  yüklendi"; yoksa "kayıt yok; yeni build". Cache data'da olduğu sürece kalıcı.
- PAKET data İÇERMİYOR: package_final SKIP_DIRS'da 'data' + assert (:57) →
  unzip -o asla config/anahtar/oturum/ileri-ezemez.
YÖNTEM: dosya-silmesi olmayan turlarda "rm -rf YOK; yalnız unzip -o" (data
korunur). Dosya-silen turlarda: data'yı kenara taşı → rm -rf → unzip → data'yı
geri koy. Kullanıcının şu anki data'sı 10. koşumdan beri dolu (çeviri+anahtarlar+
oturum+BM25 cache); aday-70 paketini yalnız unzip -o ile alırsa hepsi korunur.

## SEMANTİK ÖNBELLEK UÇTAN-UCA KANITI (2026-11-13, sandbox) — YOL KAPANDI

Kullanıcının ~25 dk'lık semantik beklemesinden önce tek doğrulanmamış yol
build→save→yeni-süreç-load idi; kod-dokunmadan kanıtlandı:
- ORTAM BULGUSU: sandbox RAM toplam 1982 MB → önceki TÜM OOM'ların (test-grup
  G7/G6 + tam-App e2e "Killed") gerçek kökü. 4'lük-parça deseni kalıcı kural;
  tam-App+ONNX e2e sandbox'ta çevresel olarak imkansız (kod sorunu değil).
- Kanıt A (App'siz modül düzeyi, GERÇEK gömme): PDFCHAT_EMBEDDING_THREADS=1 +
  OMP_NUM_THREADS=1 + FASTEMBED_CACHE_DIR ile Q8 ONNX: 36 parça 3.5 sn,
  is_ready=True → save_index_to_disk → semantic_v5_*.pkl (71.581 B) yazıldı.
- Kanıt B (YENİ süreç): load_index_from_disk → RELOAD_OK 1.73 sn, parca=36,
  is_ready=True.
- Tam-App BM25 e2e de kanıtlandı (aynı gün, iki örnekli betik): run-2
  "bm25 indeks cache HIT (2639.5 ms)" + "BM25 cache'den yüklendi".
- Yan not: FASTEMBED_CACHE_DIR env pdfchat_models uzantısıdır (fastembed
  kendisi okumaz); doğru yerel-düzeni ensure_fastembed(True) kurar
  (qdrant onnx-Q, 241 MB). Elle HF indirme farklı düzene iner → uygulama
  bulamaz; --models yolu zaten bunu doğru yapar.
- SONUÇ: kullanıcının 2310-parça build'i 7.-koşum hızıyla ~20-25 dk; tamamlanınca
  önbellek KALICI (data-koruyucu güncellemeler korunur); sonraki açılışlar
  1-3 sn'de yükler. Bekleme güvenli; canlı-paket değişmedi.

## TÜM BİLGİSAYAR-SİDE BAKİYE KAPANDI (2026-11-13, "devam et" turu)

- F1-NETLEŞME: F1-çeviri KOD-işi ZATEN aday-32'de TAMAM (README-arsiv
  "Serbest-çeviri yönlendirme deliği kapatıldı", 36P); izlemedeki
  "F1-çeviri-denemedi" = kullanıcı-koşumunda denenmemiş → kullanıcı-tarafı.
- CANLI-PAKET İÇERİK-KANITI (10.-koşum-pin-kaçırma dersiyle): zip içinden
  pdfchat_okuma (yer_imi_duzenle ×1), v44 (aday-70 işaretleri ×8),
  test_aday70 (4 test) teyit; 3 kritik dosya zip↔workspace sha-birebir.
- Bakiye TAMAMEN kullanıcı-tarafı: aday-70 denemesi (kaydır→im ekle→doğru
  sayfa), ~25 dk semantik beklemesi, F1 cümle-isteği denemesi
  ("ingilizce cümle buraya" ingilizceye çevir), tarayıcı-bölümü açması,
  ollama-kredisi.

## 11. KOŞUM KULLANICI ÇIKTISI + ADAY-71 TEŞHİS-YAMASI (2026-11-13)

KOŞUM HÜKMÜ: (a) --test Docker'da İLK KEZ TAM YEŞİL: headless 2541P+877S 0-F
(6:37) + 6-Xvfb-grubu 3410P+8S 0-F → aday-70 paketi kullanıcı-makinesinde
doğrulandı. (b) --appimage: 520.57 MB, duman-testleri OK (headless-import'taki
$DISPLAY traceback'ı bilinen/beklenen import-dumanı yolu). (c) --run: data
sıfırdan (rm -rf'li eski-talimatla kuruldu; config "bulunamadı", anahtarlar +
315MB çeviri yeniden) — data-koruyucu yöntem bundan sonra geçerli. BM25
2310-parça 147.4s ✓. Groq sorgu ✓ (build-sırasında-sorgu engel değil).
SEMANTİK — GERÇEK ZAMAN-AŞIMI KURBANI İLK KEZ GÖRÜLDÜ: bu turda
PDFCHAT_EMBED_OKUMA_TIMEOUT verilmedi → varsayılan 1800s. Akış 13:22:32'de
(ilk dilimin ilk grup-yanıtlarından hemen sonra) SUSTU; 13:52:32'de 1800s
doldu → pid=31 kurban → build temiz-fail (aday-67 amacı: sistem ayakta ✓,
oturum+autosave ✓). KANITLA ELENDİ: (1) boşta-bırakma masum — guard build'in
motorunu korudu (kayıtta "ertelendi" yok; bırakılan (1 oturum) resolver
oturumu; pid=31'e EOF gelmedi). (2) kurban yolu doğru çalıştı. KALAN ŞÜPHELİ:
çocuk sürecin ONNX/tokenizer katmanında tek-dilim içinde takılma (canlı-ama-
sessiz; boru-açık; resolver'in kendi oturumu 13:45:22'de sorunsuz).
ADAY-71 (teşhis-only, davranış-yoksunu — aday-33 örneği): (1) çocukta batch-
başı stderr kaydı "[embed-çocuk] batch N/M (x.x sn)" + grup-yazma kaydı;
(2) ana-tarafta dilim-başı "Embed isteği: N metin (dilim i/N)" + grup-başı
"Embed yanıtı: N vektör (son=...)"; (3) v44 build döngüsünde 256-segmentte
bir "Semantik build: X/Y segment gömüldü (sn)". Gerçek-çocuk smoku: 300 metin
× 2 dilim telemetri ✓. Koşumlar: ilgili 53P + TAM HEADLESS 2540P+876S 0-F.
SONRAKİ KULLANICI-KOŞUMU: PDFCHAT_EMBED_OKUMA_TIMEOUT=10800 ile aç, build
bitene dek (veya hata-dek) bekle; takılırsa kayıt hangi batch'te olduğunu
gösterecek → kesin kök.

## ADAY-72 UYGULANDI (2026-11-13): S.N atlama ↔ açılış-geri-yükleme YARIŞI düzeltildi

KULLANICI BİLDİRİMİ: "yanıtın altındaki sayfa numaralarına (S.N) tıklayıp sayfayı
yer imlerine kaydedince, geri yanıta dönüp başka bir sayfaya tıklayınca yer
imlerine eklenen sayfaya gidiyor." Kullanıcı bugünkü paketi kurmamıştı (aday-70
kodundaydı) → kusur aday-70'in kendi restore'unda.

KANIT: (1) canlı-repro (kapalı-viewer + konum=3 + S.4): 3 denemede 1'inde
restore kazandı (son-sayfa 3; istenen 4) → yarış zamanlama-bağlı. (2) test-
ortamı ölçümü: "Geri-yükleme ... 3 açıldı" S.N BAŞARISINDAN sonra → İKİ DELİK:
[a] S.N başarısı geçici işareti restore'un İLK denemesinden ÖNCE temizliyordu;
[b] restore pencere-kurulumunda okunan BAYAT konumu (3) kullanıyordu; dosyadaki
yeni konum (4) değil.

DÜZELTME (v2, üç katman): (1) _kaynak_sayfasina_git kapalı-dalında 15 sn'lik
_atlama_son son-tarihi (restore'un tüm ilk-deneme penceresini kapatır);
(2) her yeni viewer penceresi _last_viewer_page=0 + pin=None (bayat App-durumu
taşınmaz); (3) restore ilk denemesinde (a) son-tarih aktif VEYA (b) BU pencerede
zaten atlama indi ise KALICI vazgeçer. Başarı/tükenme son-tarihi kapatır (sonraki
normal açılışlar etkilenmesin). S.N başarısızsa restore konuma düşmek meşru.

GATE-GEÇMİŞİ: v1 (yalnız işaret) Xvfb-E2E'de yakalandı → v2. Koşumlar: repro
3×4 deterministik; test_aday72 2-GUI-E2E (S.N ezmez + işaret-vazgeçer) + pinler;
hedefli headless 7P; Xvfb 18P; TAM HEADLESS 2541P+878S 0-F (150s). Ölçüm-logları
kalıcı: restore-jump INFO ("Geri-yükleme: son okunan sayfa N açıldı"), izleyici
değişimi DEBUG.

## 12. KOŞUM KULLANICI ÇIKTISI + ADAY-73 KÖK-FİX (2026-11-13) — SEMANTİK GİZEMİ ÇÖZÜLDÜ

KOŞUM: (a) --test YİNE TAM YEŞİL (aday-72 paketi): 2542P+879S + 6-Xvfb-grubu
3489P+8S 0-F; (b) --appimage -7 OK (520.57 MB); (c) --run: data YİNE SIFIR
(config bulunamadı + çeviri re-download; kullanıcı rm -rf alışkanlığı — data-
koruyucu 'unzip -o' hatırlatılacak). ADAY-71 TELEMETRİSİ SUÇLUYU GÖSTERDİ:
"Embed isteği: 256 metin (dilim 1/18)" → çocuk batch 16→256, grup 128+128+
boş-son → ana "Semantik build: 256/4373 segment gömüldü (63 sn)" → ANINDA
"Semantic indeks hata: embedding yanıtı biçimi geçersiz".

KÖK (kesin): dilim boyu _YANIT_GRUBU (128) katına denk gelince çocuk final
tamponu boş kalır ve {adet:0, boyut:0, b64:"", son:True} gönderir; aday-60'ın
aday-66-mirası sıkı doğrulaması (boyut<=0) bu MEŞRU mesajı reddediyordu.
_ISTEK_GRUBU=256 olduğundan İLK dilim daima 256 → her >255-segment belgede
build DAİMA ilk dilimin sonunda ölüyordu. 11.-koşumun sessiz-ölümü aynı
noktanın yavaş-çocuk varyantıydı (grup-2 BM25-CPU yarışıyla gecikmiş; bugün
BM25 107s'de bitince grup-2 geldi ve asıl hata görünür oldu).

ADAY-73 FİX: _embed_tek'te boş-son grubu kabulü — {adet:0, boyut:0, b64:"",
son:True} → dilim-bitişi olarak dön (return); her-İKİ-kabul-koşulu-başka-biçim
(adet==0 ama son-yok / b64-ücretli / boyut≠0) YİNE "biçimi geçersiz" (aday-66
koruması aynen; kapı-testi yeşil).

KANIT: (1) sahte-akış 256-dilim → 256 vektör hatasız (eski kod: çökerdi);
(2) GERÇEK-ÇOCUK 300-metin (256+44, iki dilim) → "TELEMETRI: toplam vektör 300"
— aynı senaryo fix-öncesi GERÇEKTEN çöküyordu; (3) TAM HEADLESS 2547P+878S 0-F
(+7 aday-73 testi). Kullanıcı-makinesi beklentisi: 4373 segment ≈ 18 dilim ≈
63 sn/dilim ≈ ~19-20 dk → build ARTIK TAMAMLANIR → önbelleğe yazılır →
sonraki açılışlar saniyeler-içinde yükler.

## 13. KOŞUM KULLANICI ÇIKTISI + ADAY-74 (2026-11-13) — aday-73 fix ÜRETİMDE DOĞRULANDI, yeni katman-donması görüldü

KOŞUM: --test TAM YEŞİL (aday-73 paketi): 2548P+879S + 6-Xvfb-grubu (3419P+8S;
tek-warning bilinen mean-pooling) 0-F; --appimage -7 OK; --run: data YİNE
SIFIR (config bulunamadı + 315MB çeviri re-download; 3.-kez → kullanıcıya
'unzip -o' hatırlatması tekrar). BM25 151.2s/2310 ✓. Build SÜRERKEN iki
Groq sorgusu sorunsuz ✓.

ADAY-73 DOĞRULAMASI: tarihî ölüm-sınırı AŞILDI — "Embed isteği: 256 (dilim
1/18)" → çocuk batch 16→256 + grup 128+128+boş-son → "Semantik build:
256/4373 (65 sn)" ve "biçimi geçersiz" YOK → boş-son kabulü üretime kanıtlı.

YENİ BULGU: dilim-2 isteği HİÇ gönderilmemiş (17:13:48 → 17:16:10 2m22s
sessiz; hata-yok, kurban-yok [OKUMA_TIMEOUT verilmedi, 1800s dolmadı];
kapanışta "semantic=1 tamamlanamadı"). Kesin çıkarımlar: çocuk SAĞLIKLI
(sadece-1 dilim döngüsünü bitirdi; resolver'in 17:14:16'daki 57-şablon
embed'i sorunsuz); ana-taraf _oku'da DEĞİL (boş-son boruda-ama-okunmadı-
olsaydı sonraki _oku anında dönerdi; dilim-2-log'u yazılmadan donma) →
donma havuz/SharedEmbedding katmanında (üç aday: kilit-bekleme-sessiz-
döngüsü / motor-üreteci-tetiklemesi / başka-katman).

ADAY-74 (teşhis-only): 4 markör — (1) pool._checked_model_lock spin-
sayacı (150 turda WARNING "Havuz kilidi bekleniyor"); (2) pool.embed
milestone (256'da bir) + StopIteration'da "Havuz akışı bitti: N vektör";
(3) _embed_tek boş-son-okundu INFO "Embed boş-son grubu alındı; dilim
bitti"; (4) _embed_akis_icerde dilim-kapanışı "Embed dilim tamamlandı:
N vektör". SONRAKİ KOŞUMDA donma-katmanı: eksik-markörle kesinleşecek.

KANIT: gerçek-çocuk+HAVUZ-zinciri 300-metin (256+44): TÜM markörler doğru
sırayla (dilim-1 → Havuz:256 → boş-son-alındı → dilim-tamamlandı → dilim-2
→ Havuz akışı bitti: 300) ✓. İlgili 46P; TAM HEADLESS: ilk koşum 1F-geçici
→ tekrar 2547P+878S 0-F.

## 14. KOŞUM KULLANICI ÇIKTISI + ADAY-75 KÖK-FİX (2026-11-13) — DONMA KÖKÜ: BORU-DESYNC

KOŞUM: --test TAM YEŞİL (aday-74 paketi) 2549P+879S + 6-Xvfb-grubu ~3420P 0-F;
--appimage -7 OK; --run: data YİNE SIFIR (4.-kez; 'unzip -o' hatırlatması).
aday-73 fix YİNE üretimde kanıtlandı: dilim-1 (256/4373, 58 sn) boş-son dahil
TAMAMLANDI; "biçimi geçersiz" YOK. aday-74 markörleri TEŞHİSİ KESİNLEŞTİRDİ:
"Embed boş-son grubu alındı" YOK (çocuk stderr'inde yazılıydı!) + "Havuz kilidi
bekleniyor" YOK + kurban grup-2-okumasından TAM 1800 sn sonra (17:50:27→18:20:27;
11.-koşumda da 13:22:32→13:52:32 TAM 1800) → KÖK: aday-66'nın select-okuması ile
Python BufferedReader desync'i — ~260 KB'lik grup-satırını readline okurken
SONRAKİ satırı da userspace-tamponuna çekiyor; sonraki _oku çekirdek-borusunda
select yapıp BOŞ görüyor; boş-son boruda-ama-userspace'te → 1800 sn falso-bekleme
→ falso-kurban. Tüm tarihî donma/kurban koşumları (9/11/12/13) aynı tek kök.

ADAY-75 FİX: _oku HAM-FD satır-okuyucuya geçti — select + os.read(65536) +
KENDİ bytearray-tamponumuz (over-read desync'i kökten yok; satır-bölme bizde).
Sahte-akış (fileno-yok) test-yolunda eski davranış korundu; _kurban + _json_coz
ortak-yollara alındı (davranış aynen). test_bellek_aday67 _musteri yardımcısına
_ham_tampon alanı eklendi (arayüz-değişimi-dersi).

KANIT: (1) gerileme-testi üretim-senaryosunu deterministik taklit eder: 49 KB
satır + ardındaki satır aynı 8KB-dilime düşecek şekilde ayarlı — eski kodda
ikinci okuma falso-bekleme; yeni kod ANINDA; (2) gerçek-çocuk+havuz 300-metin
(256+44): boş-son-alındı + dilim-tamamlandı + Havuz-akışı-bitti: 300 ✓;
(3) kurban/EOF/çoklu-satır testleri davranışı korur; (4) TAM HEADLESS 2552P
+878S 0-F (160s). NOT: 'no tests ran' kararsızlığı listede OLmayan dosya
adındanmış (test_bellek_aday66 yok; tail-1 ERROR'u gizliyordu) — dikkat.

BEKLENTİ (kullanıcı-makinesi): 4373 segment ≈ 18 dilim ≈ 58-65 sn/dilim ≈
~18-20 dk → "Semantic indeks hazır (yeni build)" → önbellek KALICI; sonraki
açılışlar saniyeler-içinde. Bu turda PDFCHAT_EMBED_OKUMA_TIMEOUT=10800 verildi
(ilk kez); aday-75 ile artık zorunlu değil ama tavsiye: beklemeyi korusun.

## 15. KOŞUM KULLANICI ÇIKTISI (2026-11-13) — TARİHÎ: SEMANTİK BUILD İLK KEZ TAMAMLANDI + ADAY-76

aday-75 paketiyle (TIMEOUT=10800, tek --run): BM25 230.8s/2310 ✓; SEMANTİK
BUILD UÇTAN-UCA TAMAMLANDI: 18 dilim × 256 metin + son dilim 21 → "Havuz
akışı bitti: 4373 vektör aktarıldı" → "Semantik: 2310 ortak parça, 4373
token-sınır kontrollü girdi" → "Semantik: 2310 parça dizgisi BM25 ile
paylaşıldı" (aday-42 ✓) → "Semantic indeks hazır (yeni build): 1391.1 sn"
(≈23 dk; öngörü 18-25 dk bandında). MARKÖR-ZİNCİRİ TAM (aday-73+75 kanıtı):
her dilimde "boş-son alındı; dilim bitti" ✓; grup-2-yanıtı ↔ boş-son-alındı
AYNI saniyede (19:17:20) → desync YOK (aday-75 üretim-kanıtı); dilim-2→18
saniyesinde başladı → 13./14.-koşum donmaları TARİH; model-boşta-bırakma
(19:24:54, guard'lı) build'i BOZMADI ✓. Kapanış temiz. NOT: data YİNE SIFIR
(5.-kez; config bulunamadı + 315MB re-download) → kullanıcı 'unzip -o'
hatırlatması yine iletildi. AÇIK TEK SORU: save_index_to_disk başarısı
DEBUG'ta olduğundan 19:37'deki cache-yazımı log'dan KANITLANAMIYOR →
aday-76.

ADAY-76 (2026-11-13): (1) save_index_to_disk başarısı INFO'ya: "X indeks
cache diske yazıldı: <ad> (<boyut> B)" — sonraki koşumda kalıcılığın
doğrudan kanıtı + sessiz-save-fail artık görünmez-değil (WARNING zaten
vardı, başarılı-yol görünmezdi); (2) gürültü-polish: çocuk-batch stderr
64'te bir (4×aşağı), grup-yanıtı DEBUG'e (markör-kanıt-görevi bitti;
dilim-başı/bitişi + boş-son + havuz-milestone + build-ilerleme INFO kaldı).
test_aday76 2-pin. Koşumlar: hedefli 53P; TAM HEADLESS 2554P+878S 0-F.
Sandbox-e2e-notu: e2e save-aşaması OOM (exit 137; 2GB-sandbox limiti; gömme
tamamlandıktan sonra) — save-yolu kanıtı aday-73-e2e'de mevcut; yeni-log
pin'lerle kaplı.

## 16. KOŞUM KULLANICI ÇIKTISI (2026-11-13) — İKİNCİ TAM-BUILD (ÇIPLAK) + ADAY-76 ÜRETİM-KANITI + DATA-SIFIR #6

Kullanıcı bu turda PDFCHAT_EMBED_OKUMA_TIMEOUT VERMEDİ (INSTALL_OPTIONAL=1
yalnız) → 1800-sn falso-kurban GELMEDİ, build 1355.5 sn'de TAMAMLANDI →
aday-75 çıplak-üretim-kanıtı (env-desteği olmadan da stabil). aday-76'nın
iki INFO-kanıtı üretimde GÖRÜNDÜ: "bm25 indeks cache diske yazıldı:
bm25_v7_7e6212763908bc85_a785967aaf71af01.pkl (2857964 B)" (20:26:37) ve
"semantic indeks cache diske yazıldı:
semantic_v5_7e6212763908bc85_a785967aaf71af01.pkl (4515796 B)" (20:47:01).
Gürültü-polish üretimde: çocuk-batch 64'te bir (4 satır/dilim ✓), "Embed
yanıtı" INFO'su kayboldu (DEBUG'e indi ✓). BM25 132.3 sn (15.-koşumda 230.8);
18 dilim; dilim-süreleri 49-97 sn (BM25-çakışması ilk 2 dilimi yavaşlattı);
"Havuz akışı bitti: 4373" ✓; boşta-bırakma 20:34:55 build'i bozmadı (15.-
koşum-tutarlı). Cache-ANAHTARI deterministik: 15. ve 16. koşumda aynı dosya-
adları (7e6212763908bc85_a785967aaf71af01) → data korunursa sonraki açılış
"cache'den yüklendi" vermeli.

KRİTİK SORUN: "Semantic cache'de kayıt yok; bu koşuda yeni build alınacak"
→ 15.-koşum önbelleği YOK; config.toml bulunamadı + 315 MB çeviri yeniden
indirildi → DATA ALTINCI KEZ SIFIR. BETİK MASUM: pdf-chat.sh data'yı her
yerde '-v "$ROOT/data:/data"' ile kalıcı bağlıyor; içeride data-silen satır
yok (rm'ler yalnız .fastembed-build/dist/xauth-geçicileri). Silme
kullanıcı-tarafında bir yerde (muhtemelen paket-güncelleme ritüeli: klasörü
silip taze zip açma). Sonuç: kullanıcının 2×~23 dk build-ememişliği
data-silme ritüelinin kurbanı; kod-tarafı eksiksiz. ADAY-77 ADAYI: data'yı
proje-dışına taşıma (kullanıcı-kararı bekliyor; taşınabilir-data-kararıyla
gerilir) veya Launcher'da data-sağlık-satırı.

## ADAY-77 UYGULANDI (2026-11-13): KALICI DATA PROJE-DIŞINA TAŞINDI (kullanıcı-kararlı)

16.-koşum-sonrası iki soruya verilen yanıtlar: (1) GÜNCELLEME-RİTÜELİ =
"klasörü sil + zip'i taze aç" → data-sıfır zincirinin KESİN KÖKÜ (betik
masumdu); (2) KARAR: data proje-dışına taşinsın (aday-77 onaylandı).
UYGULAMA (yalnız pdf-chat.sh + testler; Dockerfile/AppImage-davranışı
aynen): DATA_ROOT=${PDFCHAT_DATA_ROOT:-$HOME/pdf-chat-data}; 13
"$ROOT/data"-referansı → "$DATA_ROOT" (bağlamalar, model-dizini,
kalıcılık-ekoları); check_project artık proje-içi data OLUŞTURMAZ;
aday77_data_tasi() (mv -nT + find -print0; gizli-dosya dahil; iki-dolu-kopya
→ UYARI+dokunma; mv-başarısızlığında kaynak-korunur) prepare'de
user/system-mkdir'den ÖNCE; migrate_legacy_home yeni kökte çalışır.
DUMAN-TESTİ YAKALADI: ilk yazımda DATA_ROOT=${HOME:-...} zinciri ayarlı
HOME'da $HOME'UN KENDİNİ veriyordu → kullanıcıda data ev-dizinine saçilirdi;
if-blok ile düzeltildi (smoke: "Data yeri: /home/user/pdf-chat-data" ✓).
TESTLER: test_aday77 5-pin (referans-yok, tanım, prepare-sırası,
Dockerfile-değişmez, gerçek-kabuk taşıma-davranışı 3-senaryo: A-taşınır+gizli-
dosya+B-dokunma+C-no-op; subprocess-env PATH-dersi: env= tüm-ortemi değiştirir
→ {**os.environ,**env}); test_manager 13-eski-sözleşme PDFCHAT_DATA_ROOT'e
uyarlandı (mock-docker model-dosyaları $PDFCHAT_DATA_ROOT'a; fresh-run artık
data_dis/user+system + proje-içi-data-YOK; legacy-home 3-testi taşıma-
zinciri-sonrası data_dis yollarını doğrular; mount-assertleri data_dis).
KOŞUMLAR: manager 33P→(uyarlama)46P; aday77+manager 38P; TAM HEADLESS 2559P
+878S 0-F (2554+5-aday77; toplam-koleksiyon tutarlı). BEKLENTİ (kullanıcı):
'unzip -o' + tek --run → "aday-77: proje-içi data kalıcı yere taşınıyor:
/home/elma/pdf-chat-data" → 20:47-semantik-önbelleği (4,5 MB) KURTULUR →
aynı tez-açılışında "Semantic indeks cache'den yüklendi" + "cache HIT" →
semantik-izleme RESMEN KAPANIR. 315 MB çeviri-indirme de bir-kez-olur.

## 17. KOŞUM KULLANICI ÇIKTISI (2026-11-14 05:08-06:02) — ÇEVİRİ-KALICILIK ÜRETİMDE KANITLANDI + ÜÇÜNCÜ TAM-BUILD + İLK SOHBET

aday-77 paketiyle (1kdtIKmk) İKİNCİ koşum: ÇEVİRİ-PAKETLERİ "yüklü (atlandı,
ağ kullanılmadı)" ×3 → önceki koşumdaki 315 MB indirme YENİ-KALICI-YERDE
(~/pdf-chat-data) HAYATTA KALDI; kullanıcı-şüphesi ("her çalışmada
indiriliyor") ÇÖZÜLDÜ: o indirme tek-kerelik-meşru dolumdu; sandbox-iki-koşum
kanıtıyla birleşince zincir: installer atla ✓ (üretim). "aday-77 taşıma"
banner'ı YOK → taşıma-koşumundan ÖNCE ~/pdf-chat/data zaten yoktu (ritüel
20:47-önbelleğini öldürmüş; beklenen-kayıp). SEMANTİK BUILD #3 TAMAMLANDI:
880.3 sn (en-hızlı; 1391.1→1355.5→880.3); 18 dilim boş-son ✓; kurban YOK;
"semantic indeks cache diske yazıldı: semantic_v5_7e6212763908bc85…pkl
(4515796 B)" 05:24:18 → önbellek ARTIK ~/pdf-chat-data içinde (aday-77
kalıcı-yeri) → SONRAKİ açılışta "cache'den yüklendi" beklenir; ritüel
yapsa bile önbellek artık silinemez-yerde. BM25 de #3 build (158.4 sn) +
diske yazıldı (2857989 B). MİLESTONE — İLK GERÇEK SOHBET: "Bu belge ne
hakkında?" → cascade-tfidf 0.80 → SemanticIntent 1.00 general_search →
balanced_sampling 10874 kar → Groq TPM-uyarısıyla kısaltma (4266+2133/8000)
→ stream finish_reason=stop → rich render OK → _autosave: 2 mesaj →
"Session saved successfully" → "PDF oturumu kaydedildi … total_sessions=1"
→ SOHBET+OTURUM-KALICILIK zinciri uçtan uca İLK KEZ üretimde. Keyring yok →
groq-anahtarı düz-metin (aday-63-alternatifi; bilinen). GROQ ANAHTARI
ÇALIŞTI (401/402-çağı bıraktı).

## XVFB-GUI TURU (sandbox, 2026-11-14) — 0-F; 13.-KOŞUM 23F ÇEVRE-KÖKLÜ KALIYOR

13.-koşum-sonrası bekletilen GUI-turu koşuldu: 16 grup × 10 dosya, TAMAMINDA
geçti → toplam 3429P + 9S, HATA=0 (aday-77 betik-cerrahisi + aday-75/76
dahil tüm son-koşum değişiklikleriyle GUI-tarafı sağlam). Önceki deneme
17-hata YALNIZ ÇEVRE dersi idi: xvfb_tum.sh basetemp-sizdi; pytest
varsayılanı /tmp'ye yazınca RAM-tabanlı-tmpfs (~1GB) DOLDU →
sqlite3.OperationalError "database or disk is full" (kod-degil). FIX:
xvfb_tum.sh'e --basetemp=/home/user/pytest-tmp/xvfb (+mkdir) eklendi.
KALICI-DERS: uzun/tüm-turlarda --basetemp HER-ZAMAN-ver; /tmp küçük-tmpfs.
13.-koşum'un 23F'si bu bulgularla birlikte kullanıcının docker-Xvfb
çevresine (yerel-ayar/kod-sayfa) sabitlenmiş durumda; kod-tarafında GUI-test
regresyonu YOK. İstenirse kalıcı-onarım adayı: Dockerfile'e UTF-8-locale ENV
(imaj-yeniden-derleme-maliyeti aday-65-kuralıyla tartılır; ölçüm-yok-yama-yok).

## DÜZELTME (2026-11-14): "13.-KOŞUM 23F/GBK" KALINTISI HATALIYDI — DOCKER-XVFB LOCALE-YAMASI İPTAL

Önceki Xvfb-turu-girdisinde "13.-koşum 23 GUI-F; yerel-ayar/kod-sayfa
sabitlenmiş" ifadesi geçti. KAYIT-DENETİMİ: 13.-koşum girdisi (yukarıda)
XVFB AŞAMASINI 3419P+8S **0-F** olarak kaydeder; 14.-koşum ~3420P 0-F;
workspace'te GBK/cp936/23F kalıntısı HİÇBİR kayıtta YOK. "23F/GBK" sıkışmış
oturum-özetinden gelen yanlış kalıntıdır; sonraki modele geçmiş ve kullanıcıya
yanlış aktarılmıştır. SONUÇ: Docker-Xvfb locale-onarımı için ÖLÇÜLEBİLİR SORUN
YOK → Dockerfile ENV-yaması İPTAL (aday-65: ölçümsüz-yama-yok; imaj-
yeniden-derleme-maliyeti de ortadan kalktı). GUI sağlığı üç bağımsız kaynakla
kanıt: 13.-koşum docker 3419P 0-F, 14.-koşum docker ~3420P 0-F, sandbox
Xvfb-turu 3429P 0-F (basetemp-dersi bu turdan GERÇEK ve geçerli).

## ADAY-78 (2026-11-14): HATA-YAKALAMA KÜMESİ-1 — kullanıcı-getirilen dış-analizden, kod-kanıtından sonra (onaylı)

HÜKÜM (madde-madde kod-dogrulama): dış-analiz büyük-ölçüde gerçek (satır-
sayıları 24895/10291 birebir; faulthandler-yok, os._exit(0), dar-tuple, fitz-
sınıfları-sıfır, guard-yalnız-log kanıtlandı); 3 eksik: (4a) parse-ollama boş-
choices'i ZATEN koruyor; (6) "model kaldırıldı" iddiası workspace'te yok ve
17.-koşumda Groq canlı çalıştı (web-doğrulamasız yamalanmaz); (3) dar-tuple
yalnız işçi-değil: merged'de 4 site var (4009 _serialize_toml-fallback,
6182/6233 process_query-graceful, 5660 _inference_worker) — yalnız 5660
işçi-sessiz-ölümü-maskelemesi kanıtlı; diğer üçü bilinçli DOKUNULMADI
(genişletme gerçek-bug'ları graceful-degradasyonun altına saklayabilirdi).

UYGULANAN: (1) faulthandler crash.log (DATA/logs; handle modül-düzeyinde;
guard'lı — açılamazsa yalnız uyarı; başlatma-ASLA-engellenmez); (2) main()
çıkış-kodu koruması: _exit_code=0/1 + os._exit(_exit_code) — İSTİSNA-BİLE-0
DEĞİL ARTIK (davranış-değişikliği-bilinçli; launcher/CI notu: çöküşte 1);
(3) _inference_worker except Exception + log.debug(exc_info) + konteyner
(kalan _error_container.append sayısı 1 — tek-işçi); (5) özet-post sarması:
Timeout→RetryableAPIError(0,5), ConnectionError→RetryableAPIError(0,3),
_groq_post ile tutarlı. ZİNCİR-KANITI (analiz'in açık-sorusu): 4 çağrı-
sitesi zincirinde RequestException-yakalayıcı YOK (global-grep); uçlar
geniş except Exception (UI-komut) → çeviri aynı-erişim, daha-iyi-
sınıflandırma; ham-Timeout⊂OSError düşenleri (7600/7668/7815) çağrıdan-
ÖNCEKİ try'lara ait → etkileşim-yok. KANIT: test_aday78 6P (faulthandler-
attr+pin, çıkış-kodu-pini, işçi+komşu-koruma-pini, çeviri-fonksiyonel
ollama-path Timeout/ConnectionError parametrize); hedefli 132P; TAM HEADLESS
2565P+878S 0-F. DERSLER: (a) substring-pin sarılı-satırı da yakalar → yapı-
pini kullan; (b) grep-çıktısını head ile kesme — 4. eski-tuple-siteyi
gizlemişti (6233, process_query; graceful, dokunulmadı). KALAN (analiz'den,
onay-bekler): 4 (extract-yardımcısı), 6 (web-doğrulama→ModelUnavailable),
7 (fitz-sınıfları), 9 (utf-8 hijyeni), 10 (guard-UINotifier), 8 (errors.py
refactor — ayrı-oturum).

## ADAY-79 (2026-11-14): m6-WEB-DOĞRULAMA+REHBERLİK, m7-FITZ-SINIFLARI, m9-UTF8 — analiz-kalan kümesi-2

m6 DOĞRULANDI (web, çoklu-kaynak): Groq 17.06.2026'da duyurdu; llama-3.1-8b-
instant + llama-3.3-70b-versatile 16.08.2026'da kaldırıldı (free/Developer);
bugün itibarıyla her çağrı 404 model_not_found (GitHub-PR'leri birebir
senaryo). Önerilen yerine-geçenler: openai/gpt-oss-20b/120b, qwen/qwen3.6-27b.
UYGULAMA (iade-edilmiş-kör-dal dersiyle): İLK yamam blanket-404→
MODEL_UNAVAILABLE idi; TAM-TURDA test_runtime_log_fixes'in MEVCUT ince-
sözleşmeleri (model_not_found→MODEL_NOT_FOUND, diğer-404→HTTP_NOT_FOUND;
downstream 9365-9367) KIRILDI → kör-dal KALDIRILDI; rehberlik MEVCUT
MODEL_NOT_FOUND dalına AYIRT-EDİCİ eklendi (yalnız ölü-çift: kesin tarih +
öneri-modelleri). Katalogdan ölü-çift çıkarıldı (limits+payload-uyum+
rehberlik-tuple'ları bilinçli KORUNUR — kayıtlı-yapılandırma yolu);
_groq_model_info notu gerçeğe hizalandı (eski "Enterprise gerekir" metni
yanıltıcıydı). DERSLER: (1) yama-öncesi sözleşme-taraması hedefi-AŞMALI —
"404" grep'i MODEL_NOT_FOUND/HTTP_NOT_FOUND'ı görmemişti (farklı dosya,
farklı terim); tam-tur bunu yakaladı (tam-turun değeri). (2) Path.open'da
mode İLK konumsal-argümandır (AST-yürüyücüsü düzeltildi). (3) venv/locale
her-tur (ruff yeniden-kuruldu).
m7: read_pdf zincirine sınıf-katmanı (EmptyFileError→PDF_EMPTY YENİ-mesaj;
FileDataError→PDF_CORRUPT) + görüntüleyiciye sınıf-dalları; eski string-
eşleme (şifreli/bozuk) KORUNDU — analiz kısmen-stale'di (mesaj-diferansiyasi
zaten vardı; eksik olan boş-dosya + drift-dayanıklılık).
m9: GERÇEK sayım: v44 text-open-siz 0 (!), merged 2 (meminfo + json_path;
 Türkçe-JSON okuması). Analiz'in "19" fitz/pdfplumber/webbrowser/Path-binary
karışımlıydı. AST-pini testte (kalıntı==0; Path.open-mode kuralıyla).
TESTLER: test_aday79 8P; test_groq_budget sözleşmeleri güncel-gerçeğe
(katalog-ölü-çift-yok + limits-kalır + not-metni); hedefli 185P; TAM
HEADLESS 2572P+878S 0-F. KALAN (analiz): m4 extract-yardımcısı, m10
guard-UINotifier, m8 errors.py refactor (ayrı-oturum).

## ADAY-80 (2026-11-14): m4-BOZUK-YANIT + m10-GUARD-UI + ANALİST-TEST-FİKİRLERİNİN YERLİ-HALEFLERİ

m4: ekonomik-parse (6490-6496) ham KeyError/TypeError sızdırıyordu (yalnız
finally var; dış-except YOK; çağıran-graceful'lar (OSError,RuntimeError,
ValueError) KeyError'ı kaçırmıyor→UI-generic) → üç-dal şekil-güvenli get-
zincirleri + mevcut isinstance-guard temiz RuntimeError üretir; içerik-boş-
düşen shape'ler mevcut "boş yanıt" dalına gider (ikisi de temiz). Aynı
sağlamlaştırma _parse_ollama_openai_response'da (şekilsiz-seçim→"geçersiz
yanıt"; boş-choices davranışı KORUR). m10: guard-failures eskiden yalnız
log.critical (analiz "yalnız log" doğru ama seviye info-değil-di); main()
artık _STARTUP_GUARD_FAILURES global'ini doldurur; App.__init__ after(900,
_startup_guard_uyari) → durum-satırı: "Başlangıç sağlık-kontrolü: N uyarı —
log'a bakın" (toast-yok; _set_status/tk-hataları guard'lı).
ANALİST-TESTLERİ HÜKÜMÜ ("testler faydalı mı"): FİKİRLER faydalı-3 — (1)
davranışsal çıkış-kodu (bizde yalnız kaynak-piniydi), (2) davranışsal
worker-propagation (kilit-serbestliği dahil), (3) retry_after/__cause__
pinleri → ÜÇÜ DE yerli-halefleriyle (gerçek-modül+monkeypatch; AST-exec
DEĞİL — bizim sandbox import-edebilir; onunkinde customtkinter yoktu)
test_aday80'e alındı. DOSYALAR kendileri kabul-EDİLMEDİ: SRC_DIR='../new'
varsayılanı bize-uymaz, unittest+global requests.post-swap kırılgan,
test_regression_min tam-duplikat, AST-exec ns'leri gerçek-main/işçi-
gövdesiyle kalibrasyon-istiyordu (kırılganlık=bizde zaten var-olan kaplama).
DERSLER: (1) aday-78-sarması satır-no'ları ~9 kaydırmıştı — eski-okumadan
çapa-kurmak byte-farkı (tek/çift-tırnak) + kaymayı beraber getirir; çapayı
taze-okumadan al. (2) cohere-broken-shape mevcut boş-dala düşer → test-
kabul "yanıt döndürdü" genişletildi. TESTLER: test_aday80 18P; hedefli
203P; TAM HEADLESS 2590P+878S 0-F. KALAN (analiz): m8 errors.py refactor
(ayrı-oturum; kullanıcı-kararı).

## ADAY-81 (2026-11-14): m8-REFRACTOR (KONSERVATİF) — ExceptionManager pdfchat_errors'e TAŞINDI

KULLANIM-AĞACI-ŞEMASI (aday-61-zorunlu): taşınan-birim = 7 hata-tipi (AppError/
APIError/RetryableAPIError/NetworkError/StreamingError/PDFError/CacheError,
eski L4950-5001) + ExceptionManager (eski L5003-5104, 4197 kar.); bağımlılık
yalnız json/tk/log (CONFIG/DATA_DIR/typing dışı: SIFIR → leaf-uyumlu).
UINotifier v44'te KALIR (iscten_after+UIExceptionHandler bağımlılıkları v44'e
özgü; sürüklenmesi kapsam-patlatır) → UI-kanalı set_ui_notify_hook ile:
handle'nın notify-dalı hook-yönlendirmeli (davranış birebir: aynı-argümanlı
UINotifier.notify; v44 import-sırasında bağlar). v44'ten AST-span kesimi
(4950-5104) + from-import bloğu (adlar v44-API'sinde yaşamaya-devam;
__all__ ✓; 53-kullanım erişimi ✓). ANALİST-STALE-KANITI: "merged'de 12
sessiz-pass" DOĞRU DEĞİL — aday-66 hijyen-turu kapatmış (2026-11-14 gerçek-
sayım: merged=0, v44=33-aday [kapsam-dışı, sonraki-oturum-adayı]) → merged-
wiring YAPILMADI (yok-iş-uydurma-yasak); modül paylaşıma-hazır. DERS: AST-
span-splice dosya-sonu-newline'ını yuttu → test_standart_uyumu yakaladı
(guard-görevi; printf '\n' onarım). TESTLER: test_aday81 6P (isim-uyumu/
taşıma-temizliği/MRO+fallback/hook-on/hook-yok/gerçek-kanal); hedefli 126P
(EM-süitleri dahil); TAM HEADLESS 2596P+878S 0-F. ANLİST-MADDeleri DURUM:
1✓(78) 2✓(78) 3✓(78) 4✓(80) 5✓(78) 6✓(79-web) 7✓(79) 8✓(81-konservatif;
v44-33-aday-taraması-sonraki) 9✓(79) 10✓(80) — DIŞ-ANALİZ TÜMÜYLE KAPANDI.

## aday-82 UYGULANDI (2026-11-14): PyPDF2→pypdf + Poppler→pypdfium2 (dış-analiz-maddeleri-11/12)
KULLANICI-getirilen-dış-analiz kod-kanıtı+web-doğrulaması: PyPDF2-L2727/3228/3231/3244
ölü-fallback (fitz→PyPDF2→None-zinciri; PyPDF2-hiçbir-requirements'ta-YOK → import-crash
garanti); pdf2image-import-L15575+tek-callsite-L15602 (thread_count=1, tek-sayfa-döngü);
PdfWriter-0-kullanım. ask_user-onayı: EVRE-A="pypdf'e-geçiş" (ölü-dalı-silme-RED),
EVRE-B="Poppler→pypdfium2" (onaylı; DPI-lever-koru). UYGULAMA:
- EVRE-A: motor-zinciri `from pypdf import PdfReader as _PypdfReader; PDF_ENGINE="pypdf"`;
  dal `elif PDF_ENGINE == "pypdf": _PypdfReader(f)`; mesajlar "PDF şifreli (pypdf)"/
  "pypdf okuma hatası". pypdf-zaten-requirements-L7'deydi (yeni-bağımlılık-YOK).
- EVRE-B: `_try_ocr_fallback`-import `pypdfium2 as pdfium`; callsite
  `with _PDFIUM_REND_KILIDI: _pdf_doc=pdfium.PdfDocument(path); _bitmap=_pdf_doc[idx].
  render(scale=_ocr_dpi()/72.0); images.append(_bitmap.to_pil()); finally: _pdf_doc.close()`;
  `_PDFIUM_REND_KILIDI=threading.Lock()` (_ocr_dpi-üstü); DPI-lever PDFCHAT_OCR_DPI-korundu
  (scale=dpi/72.0-dönüşümü); UX-metni "Tesseract ve dil verilerini kontrol edin".
- Dağıtım: requirements-optional `pypdfium2>=4.30,<8` (pdf2image-silindi); Dockerfile
  poppler-utils'suz; pdf-chat.sh 3-guard `'import pytesseract, pypdfium2[, pymupdf4llm],
  shutil; assert shutil.which("tesseract"); assert {"tur","eng"} <= get_languages()'`.
- FONKSİYONEL-KANIT (Türkçe-gömülü-font-PDF): DejaVuSans.ttf+fitz-insert_font ile sınama-PDF;
  pypdf-okuma + pypdfium2-render (dusuk<yuksek-piksel) + OCR-fallback gerçek-kütüphane-ile.
- TESTLER: yeni tests/test_aday82.py 7P (4-pin: pypdf2-gitti/pdf2image-gitti/kilit+scale/
  dağıtım-betik-guard+Dockerfile+requirements; 3-fonksiyonel). Mock-fake'ler güncellendi:
  aday58r+doc_qa (pypdfium2-zinciri PdfDocument→[i]→render(scale)→to_pil→close),
  retrieval (tesseract-only+find_spec), benchmark S4. DÜZELTMELER (benim-2F): doc_qa
  sınıf-gövdesi `render=render` NameError (Python-kapsam-tuzağı → metot-yazıldı);
  aday58r-dpi-pin 'dpi=_ocr_dpi()'→'scale=_ocr_dpi() / 72.0'.
- KOŞUMLAR: hedefli 83P→268P+27S; TAM-HEADLESS **2603P+878S 0-F** (koşum-23;
  aday-81-2596+7-yeni). EKSIK-İKİ-GERÇEKLEŞTİ: PyPDF2=ölü-fallback+pypdf-zaten-L7'de;
  dağıtım-katmanı-tamamen-eksikti (pdf2image-requirements'ta-yoktu).

## aday-83 TARAMASI (2026-11-14, "devam et"=önerilen-sıradaki): v44 sessiz-except envanteri — YAMA-YOK
aday-81-notundaki "v44-33-aday-taraması" AÇILDI. Guard-yöntemiyle (birebir
test_except_hijyeni_aday66) gerçek-sayım: **v44=55, toplam=79** — izinli-JSON ile
eşit (guard-yeşil; aday-82 sayımı değiştirmedi). DÜZELTME: aday-81-kaydındaki
"v44=33-aday" tanımsız-ölçümdü, yeniden-üretilemedi (aday-61x-dersi: mekanizma-
kanıtı-şart). Sınıflandırma: A=35 Tk/UI-yaşam-döngüsü (bilinçli-desen), B=12
temizlik-yarışı, C3=3 tkinterweb-geniş (haklı), C2=4 daraltma-adayı (18426/23289/
24425/24440), D=1 şüpheli (L20019 attr-set'te-AttributeError). Yama-katmanları:
T1=50-yorum (davranış-değişmez; izinli 55→5), T2=4-tip-daraltma (onay-şartlı),
T3=1-None-guard. TAM-RAPOR: dogrulama/aday83-v44-sessiz-except-taramasi-20261114.md
(site-tablosu-55-satır). Onay-bekliyor.

## aday-83 UYGULANDI (2026-11-14, ask_user-onayı "T1+T2+T3"): v44 sessiz-except TAM-TEMİZLİK
T1=50-gerekçe-yorumu (satır-koruyan); T2=4-tip-daraltma (after_cancel/lift+focus/
destroy→(RuntimeError, tk.TclError); configure→tk.TclError; dış-log.debug'lı-Exception
kasıtlı-korundu); T3=_stop_streaming-try/except→msg_area-None-guard (ölü-dal-kanıtı:
msg_area yalnız-L12954-ataması). izinli-JSON v44 55→0 / toplam 79→24. test_aday83 5P
(dersler: IsNot; aynı-adlı-iç-fn-birleşmesi→(fn-son-adı,try-çağrısı)-pin; nested-Try-
tarama). KOŞUMLAR: hedefli 57P; TAM-HEADLESS 2608P+878S 0-F (koşum-24); Xvfb-hedefli
46P+1S. Rapor: dogrulama/aday83-v44-sessiz-except-taramasi-20261114.md.

## aday-82a (2026-11-14): KULLANICI-BUILD-HATASI — Dockerfile devam-satırı-yorumu; kök+düzeltme+lint
KULLANICI-çıktısı (INSTALL_OPTIONAL=1 ./pdf-chat.sh --run): imaj-rebuild'da
`dockerfile parse error on line 16: unknown instruction: &&`. KÖK (benim-aday-82-
düzenlemem): `fi \  # aday-82: poppler-utils → pypdfium2 (pip)` — Dockerfile'da
satır-ortası `#` yorum DEĞİLDİR; `\`-sonrası metin devam-satırını bozar → sonraki
`&& rm -rf` ayrıştırıcıda yalnız-kalır. Sandbox'ta Docker-olmadığından build-
kanıtım yoktu; içerik-grep'i bu-sınıfı-yakalamaz (DERS: Dockerfile-düzenlemesi
lint'siz-çıkma). DÜZELTME: yorum kendi-satırına taşındı (`# aday-82: …` L9-10)
+ `fi \` temiz. LINT-TESTİ (test_aday82::test_dockerfile_devam_satiri_yorum_yasak):
(1) `\`-sonlu satırda son-`\`-sonrası yalnız-boşluk; (2) açık-devam yokken
`&&/||`-başlangıcı yasak. Lint-ilk-yazımda koşul-tersti (devam-VARken-&&-geçerli);
repro-kanıtı: kırık-L15-dizisi lint-e takılır. SIRALAMA: pdf-chat.sh/scripts '\ #'
taraması temiz; requirements-yorumları pip-uyumlu (# öncesi boşluk). KOŞUM: hedefli
46P; TAM-HEADLESS 2609P+878S 0-F (koşum-25; +1 lint-testi).

## aday-82 CANLI-KOŞUM (2026-11-14 12:46-13:03, KULLANICI-çıktısı — Docker, INSTALL_OPTIONAL=1)
BUILD ✓: 1200.9s 20/20 (imaj sha256:f4830290a6fb…); aday-82a-parse-düzeltmesi CANLI-
kanıtlandı (önceki-çıktıda-L16-unknown-instruction'dı). [2/15] apt 226.1s; [5/15] pip
requirements-optional 871.5s (pypdfium2-dahil). FastEmbed-pinned SHA-✓ (ağ-kullanmadan,
kalıcı-klasörden); Argos tr_en/en_tr/it_en yüklü (ağ-yok). UYGULAMA: guard 4/4;
PDF-Engine pymupdf; oturum-restore 2-mesaj (Biat Ayrımı Tez 419, 130-sayfa/1032-element);
BM25 cache HIT 2894.7ms (2310-parça — bm25_v7-pickle-çalışıyor).
SEMANTİK MISS→TAM-REBUILD 940.2s (4373-segment, 18-dilim, ~50-55s/dilim) →
semantic_v5_7e6212763908bc85_a785967aaf71af01.pkl (4515796 B) yeniden-yazıldı.
MISS-KÖKÜ (kod-kanıtı): SemanticIndex._cache_signature = embedding_identity(model,
recipe_source=inspect.getsource(SemanticIndex.build)) — build-kaynağı imza-bileşeni;
78→83-aday-yamaları-değiştirdi → bir-defalık-invalidation (beklenen; 8192.8ms-MISS-
"model/işleyiciyle-uyumsuz" mesajı-bu-dalı). HIT-KANITI SIRADAKİ-BAŞLANGIÇTA beklenir
(aynı-paket+aynı-PDF → cache'den-yükleme-satırı). YENİ-KURAL: SemanticIndex.build-ile-
dokunan-aday-yamaları-kullanıcı-semantik-cache'ini-invalid eder (940s-rebuild-bedeli) —
build-dokunma-kaçınılmazsa-kayda-yaz.
DİĞER-KANITLAR: idle-unload 12:57:11 build-ORTASINDA ×1 (aday-44; embed-çocuk-pid=34-
ayrı-ONNX-süreç → build-kesintisiz-devam — by-design-geçişim-kanıtı). Groq-stream ×2 ✓
(summarize-intent-0.95-semantic / extract-1.00-tfidf; budget-shortening-warning-normal);
rich-render ✓; HTML-görüntüleyici-açılıp-geçici-dizin-temizlendi ✓; autosave 4-mesaj ✓;
temiz-kapanış. OCR-fallback(OCR+OCR)/pypdf-dalı-bu-koşumda-tetiklenmedi (metin-katmanlı-
PDF; fonksiyonel-kanıt-sandbox-test_aday82'de).

## TAM-XVFB (2026-11-14, koşum-26) — 16/17-grup-OK; 1-ADAY-79-STALE-TEST-bulundu+düzeltildi
TAM-XVFB (xvfb_tum.sh, 17-grup): **3478P + 8S + 1F**, 2-bilinen-warning. Tek-F:
test_provider_key_validation::test_groq_model_menu_keeps_old_choice_and_labels_
account_restrictions — test-aday-79-ÖNCESİ-sözleşmeyi-piniyor ('Enterprise'
etiketi llama-3.3-70b-versatile için); aday-79-m6 bu-etiketi web-kanıtlı
"16.08.2026'da kaldırıldı + öneri(openai/gpt-oss-20b…)" ile-değiştirmişti
(kod-yorumu: eski-not-gerçeği-yansıtmıyordu). Neden-şimdi: aday-79'dan-beri-
TAM-XVFB-çalışmamıştı (yalnız-headless; bu-GUI-test-orada-skip). DÜZELTME
(yerli-halef): test-adı → ..._labels_model_status; llama-pin → 'kaldırıldı'
+ '16.08.2026' + 'openai/gpt-oss-20b'-öneri. Kod-değişikliği-YOK (yalnız-
test). Dosya-Xvfb-27P ✓; ruff-yeşil. DERS: davranış-değiştiren-adaydan-sonra
TAM-XVFB-de-koşulmalı (headless-skip-GUI-kör-noktası). Paket-yeniden-
derlendi (aynı-src, test-düzeltmesi-içinde).

## SEMANTİK-HIT-KANITI (2026-11-14 13:33-13:43, KULLANICI-çıktısı) — BEKLEYEN-KANIT-KAPANDI ✓
Kullanıcı-2.-başlatma: `semantic indeks cache HIT (7038.0 ms)` + `Semantic indeks
cache'den yüklendi` (v44:1743/16254); BM25-HIT 3196.6ms ✓. Rebuild-940.2s→yükleyici-
~7s. Aynı-oturumda "Konuları özetle" → cascade-semantic general_search 0.97 →
Groq-stream ✓ (2890-char); yeni-oturum-geçişi + autosave ✓; temiz-kapanış.
aday-67-izleme-listesindeki-semantik-HIT-kullanıcı-koşumu-KAPANDI.

## aday-80/81-TEST-DÜZELTMESİ (2026-11-14): Docker---test-2F — pytest-8/9-caplog-farkı (MEKANİZMA-KANITLI)
Kullanıcı-zinciri `--test && --appimage && --run` (paket-f08cff…): Docker-içi-tam-
headless **2608P+879S+2F** (koşum-kullanıcı-1): test_aday80::test_worker_runtimeerror_
cagirana_ulasir + test_aday81::test_handle_davranisi_korundu — İKİSİNDE-caplog.text
BOŞ ama kayıtlar-stderr'de. KÖK (empirik-kanıt-sandbox'ta): sandbox-pytest-9.2.0
2P; requirements-'pytest>=8,<9'-un-Docker-kurduğu-**pytest-8.4.2**-ile-aynı-2-test
**2F** (birebir-repro). pytest-9-caplog-handler'ı-propagate=False-"pdfchat"-logger'ına-
da-erişir; pytest-8-yalnız-root → pdfchat-L106-propagate=False-Docker'da-caplog'u-
boş-bırakır. PROJE-KURALI (aday-67, test_bellek_aday67:89): "caplog KULLANILMAZ —
pdfchat-propagate=False" — aday-80/81-testlerim-bu-kurala-uyup-sandbox-9.2.0-ile-
yeşil-sanmıştı. DÜZELTME (yalnız-test; kod-değişikliği-YOK): iki-test-caplog→
logger'a-doğrudan-geçici-logging.Handler (aday-67-kuralı). DOĞRULAMA: pytest-8.4.2
**24P** ✓ (repro-düzeldi) + pytest-9.2.0 **28P** ✓ (aday67-dahil); ruff ✓; TAM-
HEADLESS-sandbox **2609P+878S 0-F** (koşum-27). DERSLER: (1) aday-67-kuralı-bütün-
yeni-log-assertlerinde-zorunlu; (2) sandbox-pytest-9≠Docker-pytest-8 → log/caplog-
davranış-farkları-Docker-'--test'-te-ilk-koşumda-ortaya-çıkar; yeni-test-suite-
Docker-'--test'-le-DE-doğrulanmalı (GUI-kör-noktasına-benzer-sürüm-kör-noktası).
APPIMAGE+RUN-zinciri-'--test'-F'te-durdu (&&-zinciri) → kullanıcı-'--run'-kısmını-
ayrı-koştu (HIT-kanıtı-o-koşumdan).

## ZİNCİR-TAM YEŞİL (2026-11-14 13:44-15:03, KULLANICI-çıktısı): --test && --appimage && --run ✓
aday-82a+83-paketi (9c711336…) kullanıcıda UÇTAN-UCA:
- **--test headless (Docker):** 2610P+879S **0F** (aday-80/81-caplog-düzeltmesi-
  Docker'da-doğrulandı; sandbox-2609P+878S ile ±1 ortam-koşullu test/skip;
  F=0-önemli). Önceki-Docker-koşumu-2608P+2F idi → düzeltme-kanıtlandı.
- **--test Xvfb (6-grup, 166-dosya):** 231+3s / 607+1s / 993+1s / 790 / 562+1s /
  298+2s → **3481P+8S 0-F** (aday-79-stale-test-düzeltmesi-Docker'da-doğrulandı;
  sandbox-TAM-XVFB-3478P+1F idi → o-F-düzeltmeyle-gitti).
- **--appimage:** model-SHA ✓ (paket-içi); import-dumanı headless (tk-TclError-
  traceback-BEKLENEN: display-yok-import-doğrulaması, ConfigManager-devam-ediyor);
  Xvfb-GUI-duman ×2 "Uygulama penceresi, normal yanıt, tkinterweb, Tk-yıkıcı-kuyruk
  OK"; appimagetool+runtime-PAKET-İÇİ (ağ-kullanmadan-önbellek); mksquashfs 498.7MB
  → /output/.pdf-chat-3.12.0-7.AppImage → dist/pdf-chat-3.12.0-x86_64.AppImage ✓.
- **--run:** guard 4/4; BM25-HIT 5727.7ms; **SEMANTİK-HIT 8560.5ms** (2.-üst-üste-
  HIT → cache-kararlı; v44:1743); "Konuları özetle" → semantic-intent 0.97 →
  Groq-stream ✓ (2561-char, finish_reason=stop); oturum-geçişi + autosave ✓;
  temiz-kapanış.
DURUM: aday-82/82a/83-sürümü-uçtan-uca-DOĞRULANDI. Son-tam-zincir-chain-6'ydı
(2026-11-12); aradan-79→83-beş-aday-geçti. Paket-değişmedi — yeniden-upload-YOK.

## aday-84 (2026-11-14, ask_user-onayı A+B): ana-pencere alt-şeridi ekran-dışıydı — ölçüm+A+B-yama
KULLANICI-BİLDİRİMİ: "PDF dosyaları altındaki pencere çizgisi+ bilgi-notu
görünmüyor". Xvfb-1366x768@100dpi-ÖLÇÜM (kullanıcı-senaryosu; tk-scaling 1.389):
kenar-çubuğu-İSTENEN-toplam 987px; pencere 1280x820 > ekran 768 → sep(741)/
token(773)/istatistik(977) ekran-dışı. İki-sebep: (A) 820-pencere-ekrandan-yüksek;
(B) liste+filler-weight'siz + istatistik-çerçevesi-CTkFrame-200px-hayaleti.
YAMA: A=geometry min(config, ekran-40) + fallback; B1=liste-satırına-tek-weight
(taşma-bütçesi-listeden); B2=filler-KALDIRILDI; B3=istatistik height=68+
propagate-kapalı. YAMA-SONRASI-ÖLÇÜM (en-kötü-500px-master bile): liste 212→1px-
absorbe; sep/token/istatistik 520/525/557 GÖRÜNÜR. Invariant: sabit-bütçe 635 ≤
MIN 660. TESTLER: tests/test_aday84.py 5 (3-headless-pin + 2-GUI; GUI-invariant:
weight'siz-bütçe ≤ minsize; winfo_class-TK-döndürdü→grid-satır-tespiti; @GUI-
decorator-unutma=ERROR-dersi). KOŞUMLAR: hedefli-Xvfb 67P+1S; TAM-HEADLESS
2612P+880S 0-F (koşum-28); TAM-XVFB koşum-29-ayrı-kayıt. RAPOR:
dogrulama/aday84-alt-serit-ekran-disi-20261114.md. DAVRANIŞ-NOTU: dar-pencerede
liste-kısaldı-scroll'lu (bilinçli-takas); 1080p+-ekranlarda açılış-değişmedi.

## aday-84 KOŞUM-29 — TAM-XVFB TAM YEŞİL (2026-11-14, xvfb_tum.sh 17-grup)
**3484P + 8S + 0-F** (G1 58, G2 85, G3 95+1s, G4 212, G5 228, G6 180+1s, G7 122,
G8 542, G9 374, G10 372, G11 256, G12 210, G13 216+3s, G14 117, G15 151+1s,
G16 175, G17 91+2s). aday-84-GUI-invariant-testleri dahil ✓; aday-79/82/83-
düzeltmeleri-ikinci-tam-turda-da-yeşil. TAM-HEADLESS 2612P+880S 0-F (koşum-28).
aday-84-paketi: package_final → upload → SHA-teyit → önceki-trash.

## aday-84a (2026-11-15, kullanıcı-görsel-kanıtı): istatistik-kartları ~200px taşboyalıydı → doğal-boyut
KULLANICI: "pdf listesi daraldı (beklenen) AMA sayfa-bilgisi-satırı AŞIRI
genişledi/yükseldi." KÖK (Xvfb-probe-kanıtı: CTkFrame = max(desired, children)):
istatistik-ÇERÇEVESİ-68'e-indirilmişti AMA kartların-KENDİLERİ CTkFrame-desired-
200 idi; 68-slot'ta-dikey-ortalanınca-±66px TAŞARAK-BOYALIYORLARDI (tk-kırpma-
yok) → kullanıcı-~200px-dev-kartlar-görüyordu. YAMA: sf width/height=10
(propagate-kapalı-satırı-KALDIRILDI — doğal-büyüme) + her-kart height=10 →
satır = kart-doğal (1.389-ölçekte 66px; 1.0'da ~42). PROBE: CTkFrame(10x10)+
label → 88x33 (büyür-kanıtı). ÖLÇÜM (maplenmiş, en-kötü-500px-master):
istatistik 557-623 h=66 taşma-YOK; alt-şerit-tam-görünür. Liste-kazancı: 68-
bant+taşma-hayaleti → doğal (dar-pencerede +birkaç-px; asıl-kazanç-görsel-
düzeltme). TESTLER: test_aday84-B2-pin güncel (width/height=10,
propagate-kapalı-satırı-yok, kart-height=10; GUI 25..80-doğal-aralığı) —
headless 3P + Xvfb-hedefli 44P+1S; TAM-HEADLESS 2612P+880S 0-F (koşum-30);
TAM-XVFB arka-plan-koşumu-ayrı-kayıt. NOT: kullanıcı-ayrıca-keyring-oturum-
şifresiyle-çözüldü- bildirdi (aday-63-A5-appimage-yolu-beklendiği-gibi) ve
HiFile.AppImage-OOM- bildirimi (başka-uygulama; pdf-chat-ilişkisi-yok;
makinede-swap-yok → OOM'e-yatkın; öneri-swapfile).

## aday-84 KAYNAK-TEYİDİ (2026-11-15, kullanıcı-önerisi): python-docs-3.15 + grid(3tk)
Kullanıcı tkinter-dokümanını-kaynak-önerdi; aday-84/84a-mekanizmaları-resmî-metinle
birebir-teyit (kod-değişikliği-yok, tam-rapor aday84-dosyasında): -weight-0="row will
not deviate from its requested size" (weight'siz-sabit-bütçe-teyidi); küçültmede
"space taken away according to weights, shrinks-to-minsize→weight=0" (212→1px-büzülme);
taşma-sonu "placed and clipped" (aday-84-öncesi-ekran-dışı-alt-şerit); propagate-
default-ON + "fixed size"-istisnası (84a-doğal-büyüme + sb-sabit-genişlik-meşru);
resmî-örnek rowconfigure-weight1="content take all the extra room" (B1-deseni).
python-docs: grid="rows and columns can be told how to absorb extra space" +
pack/grid-mix-hang-warning (bölge-grid-only). Paket-raporla-güncellendi.

## aday-84a KOŞUM-31 — TAM-XVFB TAM YEŞİL (2026-11-15, "devam et"; 84a-kodlamasıyla)
**3484P + 8S + 0-F** (G1 58, G2 85, G3 95+1s, G4 212, G5 228, G6 180+1s, G7 122,
G8 542, G9 374, G10 372, G11 256, G12 210, G13 216+3s, G14 117, G15 151+1s,
G16 175, G17 91+2s). aday-80/81-dersi-uygulandı: davranış-değiştiren-84a'dan-
sonra-tam-XVFB-de-koşuldu (koşum-29-84a-ÖNCESİydi). Teslim-paketi (5f3409ff…)
birebir-bu-kodu-içeriyor → paket-değişmedi, re-upload-YOK. aday-84 hattı
(84+84a+kaynak-teyidi+koşum-31) KAPANDI.

## DIŞ-ANALİZ-11 DENETİMİ (2026-11-15, kullanıcı-getirilen; "analiz-gerçekleri-mi-yansıtıyor") — KOD+ÇALIŞMA-ZAMANI-KANITLI
Kullanıcı-statik-denetim-raporu (4-bulgu) kod-kanıtı+çalışma-zamanı-repro-ile-sınandı:
- **İDDİA-1 (orta; v44:77-90/18993 finish_reason-global) DOĞRU+KANITLI:** tek-pop
  L18993 on_complete-içinde; hata-yolu-pop-atlar; istek-başı-sıfırlama-yok.
  İzole-repro: bayat-'stop'+33-char-kesik→uyarı-False; temiz-None→uyarı-True
  (bayat değer yarım-yanıt-uyarısını BASTIRIR). Önerilen-çözüm (istek-başı-reset /
  StreamingContext) mekanizma-uyumlu.
- **İDDİA-2 (orta; pdfchat_errors:184 korumasız-hook) DOĞRU+KANITLI:** fırlatan-
  hook → handle() RuntimeError-fırlattı, asıl-APIError-gölgelendi, fallback-
  geçmedi. Pratik-yol: UINotifier yalnız-TclError-yakalar; iscten_after-
  RuntimeError (kapanış-yarışı) korumsuz. Test-boşluğu: hook-raises-testi-yok.
- **İDDİA-3 (düşük; :196-199 sessiz-None) KISMEN:** kod-gerçek (except→None,
  logsuz) AMA mevcut-stratejiler-hepsi-guard'lı (ValueError: `if e.args else ''`
  L115) → bugün-fırlatamıyorlar → derin-defans-dead-path; risk-gelecek-stratejiler.
  fallback=None-semantiği docstring'de-BELİRLİ (aday-81-birebir-koruma) → API-
  değişikliği-gerektirir.
- **İDDİA-4 (düşük/orta; StreamingHealthCheck) DOĞRU ama BİLİNÇLİ-TAKAS:** ≥50-
  char+tam-kelime(≥4-harfli-sesli)→True kesik-'işlenm'-gerçekten-tam-sayıldı
  (kanıt); docstring-"false positive önle" — tasarım-kararı-dokümante (uzun-doğru-
  yanıt-yanlış-uyarısına-çözüm). Değişiklik-önerisi-SINIRLI (takas-bilinçli).
- **Diğer-iddialar DOĞRU:** MRO/faulthandler/aday-83-sıfır+AST-guard tanımları-
  uyumlu; "AST-guard-geniş-yakalama-dogruzlugu-kanıtlamaz" honest-caveat-kabul;
  pytest-Docker-parite-önerisi koşum-25-dersiyle-aynı (ortam-kur-pytest<9-pini
  candidate-aday-85d). "Kritik-çökme-yok" — önceki-4-denetimle-uyumlu.
SONUÇ: analiz-GERÇEKLERİ-YANSITIYOR (0-yanlış-iddia; 2-doğru+kanıt, 1-kısmen,
1-doğru-ama-bilinçli-takas). Yama-katmanları-aday-85-önerisi-onay-bekliyor.

## aday-85 YAMALARI + KOŞUM-32/33 (2026-11-15, ask_user-onayı: 85a+b+c+d; dış-analiz-11 devamı)
**Yamalar (en-küçük-güvenli):**
- **85a** `pdf_chat_app_v44.py`: yeni `_clear_last_finish_reason()` (L86-91-civarı;
  `_set(None)` no-op-guard'lı-olduğundan-ayrı-helper) +
  `_worker_streaming` başında istek-başı temizlik (bayat-taşınma-biter;
  StreamingContext-refactor-BİLİNÇLİ-YAPILMADI — istek-başı-reset-yeterli-kanıt).
- **85b** `pdfchat_errors.py`: `_ui_notify_hook` try/except + log.warning —
  bildirim-kanalı-hatası asıl-hata-işlemeye-gölge-çekemez; fallback'e-sürer.
- **85c** `pdfchat_errors.py`: fallback-stratejisi-hatası `log.exception`
  (ruff-TRY400-uyumu; except-İÇİNDE-güvenli) + None-dönüşü-AYNEN (davranış-korundu).
- **85d** `ortam-kur.sh`: `"pytest>=8,<9"` — Dockerfile-L23-birebir.
**Testler:** `tests/test_aday85.py` (4-test: temizle-davranışı; istek-başı-pin;
hook-gölgelemez+log; strateji-hatası-loglanır). Hedefli: 65P-0F + 42P-0F; ruff-✓.
**85d-canlı-kanıtı:** koşum-30 (venv pytest-9.x) 2612P+880S → koşum-32 (pinli-8.4.2)
2617P+879S: 1-skip-artık-koşuldu → sürüm-farkı-gerçekten-sonuç-farkı-üretiyordu.
**Koşum-32 TAM-HEADLESS: 2617P+879S-0F (212.61s).**
**Koşum-33 TAM-XVFB: 17/17-grup 3488P+8S-0F** (G1 58, G2 75, G3 105+1s, G4 151,
G5 284, G6 176+1s, G7 120, G8 553, G9 339, G10 367, G11 291, G12 165, G13 259+3s,
G14 92, G15 167, G16 176+1s, G17 110+2s; grup-dağılımı-glob-değişti —
test_aday85-alfabetik-araya-girdi; koşum-31'in-3484P'si+4-yeni=tutarlı).

## ZİNCİR-TAM-YEŞİL — aday-85 paketi KULLANICI-CANLI (2026-11-15, ~14:00-14:13; elma@armut)
`INSTALL_OPTIONAL=1 ./pdf-chat.sh --test && --appimage && --run` (cd6f5b01… paketi):
- **--test:** MANIFEST-bütünlüğü OK (yeni-üretim-MANIFEST-sahada-çalıştı) +
  ekransız **2617P+881S-0F** (436.44s) + Xvfb-6-grup/168-dosya **3490P+8S-0F**
  (229+3s, 600+1s, 949+1s, 780, 597+1s, 335+2s).
- **--appimage (Docker):** FastEmbed-model-doğrulama-5/5; headless-import-TclError
  loglanıp-sürüyor (tasarım; display-varken-preload-başarılı); BM25-bm25s+rank_bm25-
  fallback-duman-OK; AppImage-üretim-mksquashfs-498.70MB → dist/pdf-chat-3.12.0-
  x86_64.AppImage; kurulu-AppImage-ayrıca-çıkartılıp-GUI-duman-2x-OK (pencere+yanıt+
  tkinterweb+yıkıcı-kuyruk).
- **--run (Docker-GUI):** Startup-guard-4/4; oturum-geri-yükleme-2-mesaj
  (query/response=6); Document-cache-1032-element; **BM25-HIT-2807.8ms;
  SEMANTİK-HIT-6636.0ms** (aday-84-invariant'ı-85-kodunda-canlı-yine-teyit);
  Argos-tr_en/en_tr/it_en-yüklü-ağsız; ~5dk-gerçek-kullanım; autosave-OK;
  temiz-kapanış "PDF Chat sonlandı".
- Sandbox-karşılaştırma: headless-881S vs 879S (+2-skip-env-bağımlı; P-aynı-2617);
  Xvfb-3490P vs 3488P (+2P-sandbox-skip'leri-o-makinede-koştu). 0-F-HER-YERDE.
aday-85 hattı (denetim+85a-d+koşum-32/33+kullanıcı-zinciri) KAPANDI.

## aday-84b — İSTATİSTİK-KARTI-HÂLÂ-YÜKSEK (2026-11-15, kullanıcı-"devam et ama"; yama+koşum-34/35)
Kullanıcı-görsel-bulgu: 84a-sonrası-istatistik-satırı-hâlâ-fazla-yüksek. Kök-sebep
(Xvfb-probe + CTk-kaynak): **CTkLabel-varsayılanı height=28** (ctk_label.py
`height: int = 28`) — 13/8pt metin ~17/10px-isterken-2-label=56px-dolgu → kart-66px
(alt-yarısı-boş; ekran-görüntüsü-kanıtı probe84b_buyuk.png: A-mevcut-66 vs B-31/C-33,
metin-tam-görünür-kırpma-yok). **Yama (C-varyant):** değer-label-height=15 + başlık-
label-height=10 + pady-3/3 → kart-DOĞAL-**33px** (66→33, %-50).
Ölçüm (gerçek-App, Xvfb 1366x768@100dpi): kart=33px, sf=33px; sabit-bütçe-
635→**600px** (987-öncesi/635-84a/600-84b; invariant-635≤660-iyileşti).
Pin-testi: test_aday84.py-yeni-`test_b2b_84b_kart_etiketleri_kompakt_height`
(4-pin: accent-15/muted-10/pady-3/3) — headless-4P+2S, Xvfb-6P-0F (GUI-invariant-
bütçe-600≤MIN-660 ✓).
**Koşum-34 TAM-HEADLESS: 2618P+879S-0F (199.82s); Koşum-35 TAM-XVFB: 17/17-
3489P+8S-0F.** ruff-✓. Hata-dersleri: (53)-edit_file-noop (aynı-metin-2x);
(54)-pkill-f-self-match-komut-kendini-vurdu → `-x Xvfb`; (55)-WM'siz-geometry-
tuzası-yinelenen (43) — görsel-kanıt-probe-üzerinden (1280x900-geometri-
uygulanmadı; gerçek-Masaüstü-WM'de-geçerli-değil).

## aday-86 — SAYFA-BAŞI-OCR-NETLEŞTİRME + SÜRÜM-2.2-FİLTRE-PORTU (2026-11-15; kullanıcı-"devam et")
Kullanıcı-sorusu: "belli bir sayfada/ilgili tabloyu göstermek için sadece ilgili
sayfayı OCR ile netleştirmek mümkün olur mu?" + Drive "Sürüm 2.2 - OCR Filtresi"
(ocr_filter.py+3-test; başka-uygulama, Haskell/PDFium-girdili) port-talebi.
Haskell-sorusu netleşti: gerek yok — PDFium-Python-bağlamı (pypdfium2) + PyMuPDF
aynı-C-motoru; dar-boğaz-tesseract. **Yamalar:**
- **86a+86b** yeni-yaprak-`src/pdfchat_ocr_filtre.py`: tsv_oku (CLI-TSV-seviye-5;
  px→punto scale=dpi/72; y-başa-doğru-iki-kaynakta-aynı→düz-bölme),
  filter_candidates (Sürüm-2.2-faithful-port: _TextIndex-ızgara-CELL-32/MAX-2048/
  %-25-büyük-skip/±1-±2-expand/2.2-yükseklik-reject/0.30-örü-oran; AUTO-0.50-2-
  eşleşme; sembol/düşük-güven/invalid/manual-show-hide; ham-adaylar-saklanır),
  metin_uret ((block,par,line)-satır-gruplama), sayfa_ocr_netlestir (fitz-render
  + get_text("words")-çapa + tesseract-TSV; compare_page-HATA-SÖZLEŞMESİ-aynen:
  'metin üretedi'/'boyut sınırını'/'Tesseract OCR çalışamadı'/'bulunamadı').
- **pdfchat_ocr_index.py:** `compare_page = sayfa_ocr_netlestir` BAĞLAMASI
  (ad-uyumluluğu-BİLİNÇLİ: tests/test_ocr_index.py setup_fake ix.compare_page'i
  monkeypatch eder → o-sözleşme-korundu; İLK-DENEME-importu-kaldırınca-477-F
  aldı-86P'ye-geri-döndü) + engine_signature'a 'aday86-ocr-filtre-v1|min50|
  otomatik' → **yeni-önbellek-AYRI-sqlite; eski-OCR-önbellekleri-saglam**.
  progress'e filtre-istatistiği (gorunen/aday+effective_scope; getattr-guardlı —
  fake-Comparison'larda-alan-yok). v44'e-DOKUNULMADI. _try_ocr_fallback-DOKUNULMADI
  (bir-sonraki-aday-için-ham-kaldı; 86c-belge-doğrulama-IBAN/TCKN ayarida).
- **Testler:** tests/test_aday86.py (10: Sürüm-2.2'nin-7-port-testi + metin_uret +
  tsv_oku-punto + fitz-ile-üretilmiş-PDF'te-gerçek-tesseract-entegrasyonu
  'FATURA 2026'→2026-yakalandı, native-çapa>=1). Hedefli: 86P+26S.
**Koşum-36 TAM-HEADLESS: 2628P+879S-0F (268.28s). Koşum-37 TAM-XVFB: 17/17-
3499P+8S-0F** (3489+10-tutarlı). ruff-✓.

## aday-86c — BELGE-DOĞRULAMA-KATMANI + FALLBACK-FİLTRE (2026-11-15; kullanıcı-"devam et")
86-zinciri-üçüncü-adım (fatura/dekont/sözleşme-senaryosunun-"ciddiyet"-katmanı):
- **pdfchat_ocr_filtre.py'ye-eklendi:** iban_gecerli (mod-97/ISO-13616; TR-26-
  kuralı; vektör-kanıtlı TR33…/DE89…), tckn_gecerli (10./11.-hane-mod-10;
  10000000146-kanonik-vektör), _tutar_durumu (TR-1.250,00/EN-1,250.00-ok;
  1.250.00/1,250,00/3+-ondalık-şüpheli; tarih-biçimli-PARA-şüphelisi-exclude),
  _tarih_durumu (gün/ay/yıl-mantığı+artık-yıl), belge_dogrula (YALNIZ-bayrak:
  metin-DEĞİŞMEZ; TCKN-yalnız-bağlam-satırında-TC/TCKN/Kimlik/Vergi — sıradan-
  11-hane-gürültü-testi-kanıtlı; kayit-50-sınırı), fallback_filtrele (yükleme-
  zamanı-tarama-OCR'a-İKİNCİ-geçiş-TSV-filtre; %-60-alfanumerik-oran-guard →
  ham-asla-daha-kötü-değil; şüpheliler-loga; pytesseract-OPSİYONEL→import-
  hatası-ham-korur).
- **sayfa_ocr_netlestir:** metin-dogru-katmanı → NetlestirSonuc.supheli+dogrulama
  (yalnız-bayrak; sqlite-şema-DEĞİŞMEDİ → 86-önbellek-dosyaları-saglam;
  engine_signature-değişmedi).
- **pdfchat_ocr_index.py:** progress-satırına "; DOĞRULAMA: N şüpheli alan"
  (getattr-guard-sürüyor — fake-Comparison'lar-alansız).
- **v44._try_ocr_fallback (86'da-ilk-dokunuş, 6-satır):** image_to_string-AYNEN;
  ardından try/except-fallback_filtrele (best-effort; hata→ham-log-debug).
  pytesseract-olmayan-ortamda-erken-return-zaten-var → inert; Docker'da-aktif.
- **Testler (+7):** vektörler; tutar-biçimleri; tarih-mantığı; belge_dogrula-
  raporu (3-şüpheli-türü); TCKN-bağlamsız-gürültü-yok; fallback-mutlu-yol
  (fitz-gerçek-çapa+sys.modules-pytesseract-sahtesi; garbage-çıkar), aşırı-
  gizleme-guard (ham-aynen); entegrasyon-testine-supheli/dogrulama-assert.
  Hedefli: 93P+26S-0F.
**Koşum-38 TAM-HEADLESS: 2635P+879S-0F (243.90s). Koşum-39 TAM-XVFB: 17/17-
3506P+8S-0F** (3499+7-tutarlı). ruff-✓ (4-dosya).
86 hattı (86a+86b+86c) TAMAMLANDI. UI-sarı-bayrak-göstergesi ayrı-aday (v44-
GUI-işi; önbellekteki-metin-değişmediği-için-her-zaman-sonradan-eklenebilir).

## aday-87 — KENAR-ÇUBUĞU-YALNIZ-AKTİF + KÜTÜPHANE-'GÖRÜNTÜLE'→SEÇİM-DİYALOĞU (2026-11-15; ask_user-onayı: 87a+87b)
Kullanıcı-talebi: "pdf dosyaları kısmında aktif olan pdf dosyalarının gözükmesi
yeterli, zaten kütüphane kısmı var" + kütüphane 'Görüntüle'de doğal görünüm
(PDFium-sorusu: doğal-görünümü-raster-render-zaten-sağlıyor; PdfVisualViewer
PyMuPDF-get_pixmap-ile-doğal-görünüm-veriyor — motor-değişimi-kozmetik-kalır,
kapsam-dışı-bırakıldı).
- **87a:** `_add_pdf_widget` guard (`if path != self.active_pdf_path: return`) +
  `_set_active_pdf` ensure-blok (diğer-satırları-yok-eder + aktifin-satırını
  GARANTİLER; pdf-kilidi-DIŞINDA — _add_pdf_widget kendi-pdf-kilidini-alır,
  deadlock-kuralı). Add-akışı/restore-akışı (21130-loop→_set_active_pdf-her-zaman)
  uyumlu; tam-liste-kütüphanede-kalıyor.
- **87b:** kütüphane-'Görüntüle' → `_open_viewer_dialog` (Metin/Görsel/HTML
  seçimi; görsel=PdfVisualViewer-doğal-raster). Eski-doğrudan-HTML-çağrısı-
  kalktı; HTML-seçeneği-dialog'da-yaşıyor. test_kutuphane-sözleşmesi-güncellendi
  (davranış-değişikliği-onaylı).
- **Testler:** tests/test_aday87.py (3-pin + 1-GUI: aktif-yok→satır-yok; aktif→
  1-satır; aktif-değil-eklenmez; ensure-blok-deadlock-kuralı-pini). Hedefli:
  7P+8S-headless / 15P-Xvfb (kütüphane+84-GUI-invariant'ları-dahil).
**Koşum-40 TAM-HEADLESS: 2638P+880S-0F (169.74s). Koşum-41 TAM-XVFB: 17/17-
3510P+8S-0F** (3506+4-tutarlı). ruff-✓. PDFCHAT_VIEWER_ENGINE-kolu-kapsam-dışı
(kullanıcı-87a+87b-seçti; istenirse-ayrı-aday).

## aday-88 — GÖRSEL-ARAMA/SEÇİM + HTML-BAŞLIKLARI (2026-11-15; ask_user-onayı: 88a+b+c)
Kullanıcı-bildirimi: "görsel görünümde kelime seçme ve arama yok; html
görünümünde başlıklar gibi öğeler belirsiz." Teşhis (kod-kanıtı): (1)
PdfVisualViewer PNG-bitharitası çiziyor, seçim/arama-widget'ları hiç yoktu;
(2) pdfchat_pdf_html tüm-metni tek <p class='paragraph'> basıyordu + TkHTML
CSS-altkümesi. **Yamalar:**
- **88a (merged_auxiliary_modules.PdfVisualViewer):** araç-çubuğuna arama
  (Entry+Enter, ‹/› gezinme, n/m-sayacı); sonuçlar fitz search_for
  (≤500-rect) → **sarı-kutular render'e BAKED** (PIL-alpha-composite;
  PIL-yoksa kutusuz-görüntü-asla-bozulmaz) → iki-modda-da-çalışır;
  **cache-anahtarı vurgu-sayısını içerir** (eski-önbellek-döndürmez; gezinme-
  re-render-gerektirmez); sayfa-değişiminde oto-tazeleme; canvas-görünümünde
  eşleşme-yview kaydırması.
- **88b (aynı-sınıf):** "✎ Seçim modu" düğmesi — web↔canvas geçişi (gizli-
  canvas-her-zaman-kurulur); canvas'ta sürükle→kesik-rect→fitz-words-%40-
  kesişim→okuma-sırası→pop (önizleme + 📋 Kopyala; çevir-entegrasyonu ayrı-aday).
- **88c (pdfchat_pdf_html.py):** get_text("dict") span-analizi; gövde-boyutu
  karakter-ağırlıklı-en-sık; **göreli-eşikler** h1≥2.0/h2≥1.6/h3≥1.3/
  h4(kalın≥1.12)/strong(kalın-kısa≤80); h1-h4 CSS-ekleri; eski-invariant'lar
  (çapa/header/boş-sayfa-notu/kaçış) aynen. Base-14-font-glyph-notu: Türkçe-
  karakter-render PDF'e-bağlı (test-ASCII-idi).
- **Guard-uzatmaları (gerekçeli):** aday-66-sessiz-except → iki-yeni-blok
  log-debug-desenine-çevrildi (kaydırma/pop-konum best-effort); aday-79
  text-open-pini → Image-open (PIL-binary-loader) hariç-listesine-eklendi.
- **Testler:** tests/test_aday88.py (2-pin + 3-88c-işlevsel + 2-GUI: arama-
  sayaç/vurgu-PNG-değişir-PNG-geçerli/gezinme; seçim-kelime-kesişimi+boş-bölge).
**Koşum-42 TAM-HEADLESS: 2642P+882S-0F (180.56s). Koşum-43 TAM-XVFB: 18/18-
3516P+8S-0F.** ruff-✓. Dersler: (56)-pkill-sonrası-Xvfb-restart-atlamak;
(57)-test-metinleri-base14-font'ta-ASCII-olmalı; venv-tur-arası-3x-teyit.

## aday-89 — SEÇİM-MODUNDA-SAYFA + ZOOM-OKUNAKLIK (2026-11-16; ask_user-onayı: 89a+89b)
Kullanıcı-bildirimi: "seçim modunda sayfa gösterilmiyor, ayrıca zoom ile
kelimelerin okunaklığı azalıyor." **Teşhis (kod+probe-kanıtı, Xvfb):**
(1) 88b-gizli-canvas dalı canvas/çubukları PACK-ETMİYORDU → mod-geçişi
yalnız boş-konteyneri gösteriyordu (probe: canvas mapped=0, 1×1, item=0);
(2) web-görünümündeki `max-width:100%` tkinterweb'de GERÇEK uygulanıyor →
zoom arttıkça PNG pencereye sıkıştırılıyor, görüntülenen-satır ~%130'da
tavan (probe: zoom2-1190px → xview(0,1) sıkışma; width-attrib-duruluyor).
**Yamalar:** (89a) gizli-dal da canvas+h/v-çubukları konteynerin İÇİNE
kurulur (mod-geçişi konteyner-düzeyi pack_forget/pack; görüntü-unsurları
otomatik-maplanır). (89b) _display_html max-width'siz doğal-boyut: zoom
artışı gerçek-büyüme + yatay-kaydırma (canvas-dalı-zaten-doğal).
**Test-notları:** pytest-mainloop'suz ortamda render-worker'ın after()'ı
"main thread is not in main loop" → GUI-testleri senkron-render yolunu
kullanır (_render_page_to_b64+_display_b64; uygulamada-mainloop-var-sorun-
yok). 420pt-test-PDF'te zoom2-görüntü (~840px) viewport'a-sığar → 89b-
kanıtı zoom2.5 (1050>945) ile. Pin-tuzakları: docstring'deki "max-width:
100%" pinin-kendisini-yakalar; 4/8-boşluk-indenti metodları-sınıf-dışına-
düşürür (page_entry.bind _go_to_page-AttributeError→düzeltildi).
**Koşum-44 HEADLESS: 2643P+884S-0F (194.94s; ilk-denemede-1F-kendim-
exportladığım PDFCHAT_EMBED_ISLEM-env-kirletmesi-test_env_anahtarı- varsayılan-
dalını-bozdu-temiz-tekrar-✓). Koşum-45 TAM-XVFB: 18/18-3519P+8S-0F.** ruff-✓.

## aday-89c — SEÇİM-EŞLEMESİ-KAYMASI (2026-11-16; kullanıcı-bildirimi=yama-onayı)
Kullanıcı-bildirimi: "seçim modunda dikdörtgen bölge seçilebiliyor ama
gerçekten o bölge içindeki ifadeler gösterilmiyor." **Teşhis (probe-
kanıtı):** _display_canvas görüntüyü `anchor="n"` ile (x,20)'nin ÜST-
ORTASINA koyuyordu (gerçek-sol-kenar ≈27) ama _canvas_goruntu=(x,20) bu
noktayı SOL-ÜST sanıyordu → seçim-formülü kullanıcının-bölgesini ~sayfa-
genişliği/2 (~297pt@zoom1.5) sola-kaymış-okuyordu → PDF-dışı-boş-bölge →
seçim-'' ("metin bulunamadı"). aday-88b'den-beri-yatağan (ilk-GUI-testi
_secim_metni'yi-doğrudan-PDF-rect'le-çağırdığı-için-yakalanmamıştı).
**Yama:** anchor="nw" + x = max(cw//2 - iw//2, 20) → görüntü-sol-kenarı ==
_canvas_goruntu[0] birebir. Probe-sonrası: formül-rect kelime-kutusuyla-
birebir → seçim-metni-dönüyor. **Test:** test_89c-INVARIANT
(canvas.bbox(item)[0] == _canvas_goruntu[0]) + uçtan-uca-kelime-eşlemesi;
eski-kodda-FAIL-ediyor. Ders: Tk `coords`-image-item'da-ÇAPA-NOKTASI-
döndürür, bbox-döndürmez; gerçek-kutu-için canvas.bbox. **Koşum-46
HEADLESS: 2643P+885S-0F (165.67s). Koşum-47 TAM-XVFB: 18/18-3520P+8S-0F.**
ruff-✓.

## aday-90 — GÖRÜNTÜLEYİCİ-ARAÇ-ÇUBUĞU DUYARLI-REFLOW (2026-11-16; ask_user-onayı: reflow)
Kullanıcı-bildirimi: "çevir yer imleri gibi butonlar pencere boyutuna göre
konumlanmıyor." **Teşhis:** _open_html_viewer araç-çubuğu ~450px'lik sol-
ipucu-etiketi + 8-sabit-genişlikli-düğmeyi (Kapat, Not-ekle, Notlarım,
Vurgula, Seç-Çevir, [Son-okunan], Yer-İmi, Yer-İmleri, Çevir ≈850-980px)
tek-satıra side="right" diziyordu; 1000×800 pencerede-son-packed-(en-
soldaki: Çevir, Yer-İmleri, Yer-İmi)-kırpılıyordu; minsize-yoktu.
**Yama (90a):** düğmeler spec-listesinde (_tb_ekle ×8); toolbar <Configure>
→ _tb_reflow: önce-ipucu-etiketiyle-hesap — hepsi-sığmıyorsa etiket-
gizlenir (düğmeler-öncelikli), yine-sığmıyorsa taşanlar _tb_row2'ye AKAR
(row2 side="bottom" toolbar'ın-üstünde; reversed+side="left" ile-görsel-
sıra-sürekliliği), genişleyince-geri-döner; Kapat-sağda-sabit; eşik-
değişmediyse-paketleme-yok; TclError-guard (kapanış-yarışı);
win.minsize(680,440). **Uyarı-maddesi (kod-değişikliği-yok):** "PDF widget
bulunamadı, history beklemede" (L21236) = oturum-geri-yükleme PDF-
sekmelerinden-önce-çalışıyor; geçmiş-yol-anahtarıyla-beklemede-tutulup
(L21235) sekme-aktifleşince-alınıyor (L16571) — sabah-logu-tam-çözümü-
gösteriyor (History restored: 4 messages in 2 PDFs; 08:52-autosave 419:1+
423:4) → veri-kaybı-yok, bilgilendirici-uyarı-önerilir-kalır.
**Test:** tests/test_aday90.py — pin + GERÇEK-yüklü-blok-exec-harness
(blok-kaynaktan-çıkarılıp-izole-pencerede-çalıştırılır): 1600px→hepsi-
row1+ipucu-görünür+Kapat-en-sağda; 700px→row2-maplı, Çevir-row2'de-
en-solda-(süreklilik), ipucu-gizli; genişleyince-geri-döner.
**Koşum-48 HEADLESS: 2644P+886S-0F (239.45s). Koşum-49 TAM-XVFB: 18/18-
3522P+8S-0F.** ruff-✓. Ders: rootx-karşılaştırma-yönü (Kapat: rootx ≥
öbürlerinin rootx+width); dedent için-blok-başında-8-boşluk-da-yakalanmalı.

## aday-90b — REFLOW SAĞLAMLAŞTIRMASI (2026-11-16; kullanıcı-bildirimi=yama-onayı)
Kullanıcı-bildirimi (90a-tesliminden-sonra): "buton boyutları pencere
boyutuna göre değişmiyor; butonlar gizleniyor ve ikinci satıra geçmiyor."
**Teşhis:** 90a-tasarımındaki-en-kritik-kusur: düğmeler YALNIZ-reflow-
İÇİNDE-yaratılıyordu → bazı-WM/ölçek-kombinasyonlarında ilk <Configure>
geç/hiç-ateşlenirse araç-çubuğunda-ileti+Kapat-dışında-düğme-HİÇ-yok = 
"gizleniyor-ve-ikinci-satıra-geçmiyor". **Yama (90b):** (1) ilk-yerleşim
hemen — 8-düğme-reflow'i-beklemeden-row1'de-packlenir (reflow-asla-
çalışmasa-bile-eski-görünüm-aynen-var); (2) yedek-tetikleyiciler:
win.<Configure>-bind + win.after(80, _tb_reflow) ilk-ölçüm-güvencesi;
(3) TclError-guard-artık-sessiz-değil → log.debug-exc_info (aday-66-
hijyeni). Eşik-değişmediyse-yan-etki-yok (durum-diktesi). **Test:**
test_aday90 — pinler-(ilk-yerleşim/yedek-tetik/sessiz-pass-yok-blok-
sınırlı) + GUI-exec-harness'ına "exec-sonrası-hemen-8-düğme-var"-iddiası.
**Koşum-50 HEADLESS: 2644P+886S-0F (191.83s). Koşum-51 TAM-XVFB: 18/18-
3522P+8S-0F.** ruff-✓. Ders: pin-negatif-assert dosya-genişliğinde-yanlış-
pozitif-verir → blok-sınırlı-assert; venv-3.-tur-arası-silme.

## aday-90c — ARAÇ-ÇUBUĞU ESNEMESİ (2026-11-16; kullanıcı-bildirimi=yama-onayı)
Kullanıcı-bildirimi (90b-tesliminden-sonra): "yine aynı butonlar pencereye
göre ne konumlanıyor ne boyutları değişiyor." **Teşhis:** reflow-şimdiye-
kadar-yalnız TAŞMA-halinde-görünür-değişim-yapıyordu; normal/geniş-
pencerede-bütün-düğmeler-zaten-sığdığından reflow görünmez-no-op —
kullanıcı-pencereyi-büyütünce-düğmelerin-esnemesini/yayılmasını-bekliyor
("boyutları değişmiyor"+"konumlanmıyor" tam-bu-kullanım). **Yama (90c):**
_tb_reflow'a-genişleme-eklendi — tüm-düğmeler-sığarken fazla-alan
(avail − ipucu − Kapat − toplam) düğmelere-oransal-dağıtılır (b["gen"]/
toplam_gen payı; düğme-başına-90px üst-sınır; 12px-kantlama-debounce —
her-piksel-tekrar-kurulum-yok; durum-diktesi pay_bucket-ile). Taşma-
halinde-esneme-yok (row2-taban-genişlik). Kapat-sabit. **Test:**
test_aday90 — 90c-pinler + GUI: 1600px'te-row1-düğme-toplamı ≥ taban+80
(esneme-kanıtı), 700px-row2-taban-genişlik (≤104+2), tekrar-1600-esneme-
döner. **Koşum-52 HEADLESS: 2644P+886S-0F (228.34s). Koşum-53 TAM-XVFB:
18/18-3522P+8S-0F.** ruff-✓. Ders: venv-4.-tur-arası-silme; "reflow-
no-op"-görünmezliği-kullanıcı-da-görmez — görünürlük-için-davranış-
her-iki-yönde-de-olmalı.

## aday-90d — ÖLÇÜM-POMPASI + TELEMETRİ (2026-11-16; kullanıcı-bildirimi=yama-onayı)
Kullanıcı-bildirimi (90c-tesliminden-sonra): "butonlar ikinci satıra
geçmiyor pencere ölçüleri değiştikçe." **Teşhis:** 90a..90c-mekanizması
TAMAMI <Configure>-olayına-dayanıyordu ve Xvfb-harness'ında-çalışıyordu;
üç-tur-bildirimin-en-tutarlı-açıklaması: kullanıcı-ortamında-olay-
teslimi-güvenilmez (WM/ölçek/uzak-X) → reflow-ordada-hiç-çalışmıyor.
**Yama (90d):** (1) _tb_pompala — 120ms'de-başlar, 250ms-periyotla-ölçer;
eşik-değişmediyse-reflow-erken-döner (ucuz: birkaç-winfo + int-karşılaştırma);
pencere-kapanınca-zincir-susar (winfo_exists-TclError-guard); olay-
yetiştirmeyen-ortamda-da-yerleşim-garantisi. (2) İlk-ölçüm-telemetrisi:
"aday-90d reflow ilk-ölçüm: toolbar=Npx ipucu=Npx dugme-toplam=Npx →
satır1=K dugme, ipucu=gorunur|gizli" (pencere-başına-bir-INFO) —
kullanıcı-logundan-(a) yeni-kod-makinede-mi, (b) reflow-çalışıyor-mu,
(c) gerçek-ölçüler-neler-birebir-okunur → sonraki-teşhis-döngüsü-veriye-
dayalı. **Test:** test_aday90 — 90d-pinler + GUI: telemetri-caplog-
yakalanır; pompa-destroy-güvenli; blok-sonu-_SON-güncellendi
(win.after(120, _tb_pompala)). **Koşum-54 HEADLESS: 2644P+886S-0F
(180.64s). Koşum-55 TAM-XVFB: 18/18-3522P+8S-0F.** ruff-✓.

## aday-90e — KULLANICI-LOGU-TEŞHİSİ + DEĞİŞİM-KAYDI (2026-11-16)
Kullanıcı-logu-(uploads/pdfchat.log)-aday-90d-telemetrisini-getirdi:
"toolbar=1000px ipucu=287px dugme-toplam=878px → satır1=8 dugme,
ipucu=gizli" — **reflow-kullanıcı-makinesinde-DOĞRU-çalışıyor** (pompa-
ölçümü-yapmış, ipucu-doğru-gizlemiş). Kök-gözlem: pencere-varsayılanı
1000px, 8-düğme+Kapat=994px → **varsayılan-genişlikte-hepsi-zaten-sığar**;
2.-satır-yalnız-genişlik-<~995px'te-başlar (680..995-bandı). Kullanıcının
"görmediği"-davranış:-1000px'te-görünür-değişim-olmaması-DOĞRU-dur
(yükseklik-büyütme/maximize'da-düğmeler-esner; daraltma-<995'te-row2).
Line-kimlik-teyidi: kullanıcı-logu-satır-no'ları (23588/23834/24091/
21236)-workspace-90d-kaynağıyla-birebir → çalışan-app=son-kaynak; grep-c
"aday-90d"=3-(benim-"4-bekle"-talimatım-yanlıştı-3-doğru). crash.log-boş.
**Yama (90e):** her-ETKİN-yerleşim-değişimi-INFO-loga: "aday-90e reflow:
toolbar=Npx → satır1=K dugme[, row2=T] (ipucu=gorunur|gizli)" — (k,ipucu,
pay)-üçlüsü-değişince-bir-satır (drag-sırasında-debounce-doğal). Test:
90e-pin + GUI-caplog-daraltmada-değişim-satırı-iddiası. **Koşum-56
HEADLESS: 2644P+886S-0F (169.35s). Koşum-57 TAM-XVFB: 18/18-3522P+8S-0F.**
ruff-✓. Ders: telemetri-tek-ölçüm-yeterli-değil — geçişler-de-loglanmalı;
"kod-çalışıyor-ama-kullanıcı-bandı-görmüyor"-(varsayılan=1000≈eşik=995)-
sık-tekrarlanan-teşhis-tuzası.

## aday-90 KAPANIŞ-KANITI (2026-11-16; kullanıcı-logu pdfchat-2.log)
Kullanıcı-makinesi-logu (~/pdf-chat-data/user/logs/pdfchat.log) tam-geçiş-
zincirini-kanıtladı — satır-kimliği-birebir-(23588/90d-ilk-ölçüm, 23601/90e-
değişim ↔ workspace-90e-kaynağı → çalışan-build=Drive-90e-paketi):
  15:27:12 ilk-ölçüm toolbar=1000px → satır1=8, ipucu=gizli
  15:27:16 toolbar=1366px → satır1=8, ipucu=GORUNUR   (esneme + ipucu-görünür)
  15:27:19 toolbar=1000px  → satır1=8, ipucu=gizli
  15:27:21 986→satır1=7+row2=1 | 848→6+row2=2 | 736→5+row2=3 | 680→4+row2=4
pdfchat-2.log: 0-ERROR/CRITICAL/Traceback; crash.log-0-B; temiz-kapanış.
Önceki-dört-bildirimin-uyumsuzluğu: eski-pakette-test-(90a-öncesi-tekrarlar)
+ yön/band-özgüllüğü (2.-satır-yalnız-<995px-daraltmada; 1000-varsayılan-
sığar-bandı). Görsel-teyit-kullanıcıdan-bekleniyor (son-adım).

## aday-90f — ROW2-PARSEL-KAPANI (GERÇEK-KÖK-NEDEN) (2026-11-16)
Kullanıcı-bildirimi: "2. satıra geçmiyor, seç-çevir butonundan önceki
butonlar gözükmüyor" + pdfchat-3.log-kanıtı: 15:41-daraltmada-reflow
çalışıyor ve log row2=1..4 DİYOR ama kullanıcı-satırı-GÖRMÜYOR → düğmeler
row2'ye taşınıyor, row2 GERÇEK-PENCEREDE-0px. **Kök-neden:** _tb_row2
html_frame'ten-SONRA pack-lanıyordu; tkinterweb-html_frame'in-büyük-
yükseklik-talebi pack-pass-1'de-cavity'yi-yiyip row2-parcel'ini-0'a-
sıkıştırıyordu (satır-maplı-fakat-0px → görünmez; "Seç-Çevir'in-solundaki"
Yer-İmi/Yer-İmleri/Çevir-tam-o-görünmez-satırda). Harness'ta-html_frame-
olmadığından-4-tur-yakalanamadı — DERS: GUI-harness gerçek-pencere-
kompozisyonunu-(içerik-frame'i-dahil)-sağlamalı. **Yama (90f):** _tb_row2
artık toolbar.pack'ın-HEMEN-ARDINDA-(html_frame'ten-önce)-yaratılıp-
packlenir (bottom-sıralaması: toolbar-en-alt, row2-hemen-üstünde; parcel-
rezervi-html_request'ten-önce); pack_propagate(False); doluluk-
YÜKSEKLİKLE-yönetilir (boş=1px görünmez-şerit, dolu=40px) — pack_forget/
pack-YASAK (geri-pack-parcel-sıfırlamasını-yeniden-üretir); 90e-loguna
row2h=px-eklendi (kullanıcı-logundan-görünürlük-birebir-okunur). **Test:**
test_aday90-pinler + harness-row2-blok-dışı-yaratımı + yükseklik-iddiaları
(1→40→1); ilk-koşuda-aday88-GUI-3F=Xvfb-restart-flak'ı, izole-tekrar-✓.
**Koşum-58 HEADLESS: 2644P+886S-0F (153.48s). Koşum-59 TAM-XVFB: 18/18-
3522P+8S-0F.** ruff-✓.

## aday-90g — DRAG-GECİKMESİ (hızlı-yol + pompa-100ms) (2026-11-16)
Kullanıcı-bildirimi: "butonlar aynı hizada 2 satır olmuyor; ayrıca
pencerenin köşesinde tetiklenirken gecikiyor." **Teşhis:** iki-maliyet —
(1) pompa-250ms → köşe-drag'de-en-kötü-~250ms-tetikleme-gecikmesi;
(2) reflow-HER-eşik-değişiminde-8-CTkButton-destroy/create (her-kurulum
~onlarca-ms) — drag'de-en-sık-değişen-esneme-payı-için-bile-tam-rebuild.
**Yama (90g):** (1) hızlı-yol: k/ipucu-SABİT-yken-yalnız-pay-değiştiyse
yalnız-GENİŞLİK-configure (yıkma-kurma-yok; drag'de-çoğu-adım-bu-yoldan);
(2) pompa-250→100ms. **Tuzak:** ilk-yazımda-hızlı-yol-_hedef_gen'i-def'i-
öncesinde-kullandı → ruff-F821-GERÇEK-runtime-NameError-bug'ını-yakaladı
(kapanış-scope-sırası) — def-fonksiyon-başına-taşındı + çifte-def-
temizlendi. Log-notu: 90e-satırı-artık-yalnız-k/ipucu-değişimlerinde-
yazılır (pay-solo-adımları-sessiz — drag-log-spam-önlemi). **Test:**
90g-pinler + GUI-hızlı-yol-iddiaları (1600→1620px'te-row1-genişliği-
artıyor = rebuildsiz-esneme). İlk-koşuda-aday88-GUI-3F-yine-Xvfb-restart-
flak'ı (izole-tekrar-✓ — deseni-kalıcı). **Koşum-60 HEADLESS: 2644P+886S-
0F (210.54s). Koşum-61 TAM-XVFB: 18/18-3522P+8S-0F.** ruff-✓.

## aday-90h — SABİT-İKİ-SATIR HİZALI-DÜZEN (2026-11-16; kullanıcı-yönlendirmesi=onay)
Kullanıcı-bildirimi: "görüntüm penceresi açıldığında tüm butonlar gözükmüyor;
normalde 2. satırda ve hizalı olmaları gerekir; pencere boyutu değiştiğinde
2. sıra oluşuyor ama yine butonlar aynı hizada ve nizami değil." — İstek
ARTIK-kesin: her-durumda-sabit-hizalı-iki-satır. **Yama (90h; 90a-g-akış/
esneme-yerine):** araç-çubuğu-SABİT-iki-satır: Satır1=Kapat(sabit-en-sağ)+
not-kümesi(Seç-Çevir, Vurgula, Notlarım, Not-ekle); Satır2(90f-slotu,
daima-40px-dolu)=okuma/yer-imleri/çevir-kümesi([Son-okunan], Yer-İmi, Yer-
İmleri, Çevir) — iki-satır-da-sağa-hizalı (sağ-kenarlar-Kapat/Çevir-birebir-
üstüste); pencere-boyutundan-bağımsız → açılışta-tüm-düğmeler-görünür,
resize'da-düzen-değişmez, drag'de-yeniden-yerleşim-OLMAZ (gecikme-kaynağı-
tümüyle-bitti; pompa/Configure-artık-yalnız-ipucu-etiketi-görünürlüğü-
için: avail ≥ reqwidth+650→görünür). _tb_ekle/_tb_btns/_tb_durum/_hesap/
_hedef_gen/esneme-tamamen-silindi. **Pin-dersi:** test_translate-
"_viewer_ceviri_penceresi(pdf_path, …)"-tek-satır-pinini-sarma-kırmış →
_cevir_ac-helper ile-bağlantı-tek-satıra-geri-geldi (farklı-adayın-pinini-
kırmama). Blok-splice(marker-assert'li-python)+AST; harness-ctx-return;
log.info-öncelik-dersi: blok-dilimi-_SON-bitişinden-sonraki-kod-exec-
DIŞI kalıyor. **Test:** test_aday90 (3: pinler+ana-hizalama-GUI+Son-
okunan-satır2-GUI). **Koşum-62 HEADLESS: 2644P+887S-0F (154.11s; ilk-
deneme-1F=translate-pin-sarma, düzeltildi). Koşum-63 TAM-XVFB: 18/18-
3523P+8S-0F.** ruff-✓. Hedefli-80P ✓.

## aday-90i — UYUMLU-DÜZEN (üç-mod: tam/orta/cift) (2026-11-16; kullanıcı-yönlendirmesi)
Kullanıcı-bildirimi: "açılışta çift satır var ama tam pencere boyutunda
hâlâ iki satır duruyor, tek satıra düşmüyor." — İstek: geniş→TEK-satır,
dar→hizalı-iki-satır. **Yama (90i; 90h-sabitliğini-uyumla-birleştirir):**
tb-spec-tek-liste (pack-sırası=orijinal); üç-mod: tam=tek-satır+ipucu
(avail ≥ esik_tam), orta=tek-satır-ipucusuz, cift=90h-hizalı-iki-satır
(< esik_dar=116+toplam+8); _tb_kur(mod) — mod-değişiminde-tek-rebuild,
drag-mod-içi-sessiz (gecikme-yok); satır2-slotu-90f (height-1↔40);
hizalama-her-modda-sağa-sabit (cift'te-Çevir-sağ-kenarı==Kapat; satır2-
pack-TERSTEN — side=right'ta-ilk-packlenen-en-sağda). **Dersler:**
(1) esik_tam-LLAZY — ipucu-reqwidth layout-öncesi-yanlış (~10px) ölçülüp
1000px'te-yanlış-mod-üretiyordu → reflow-içinde-ölçülür; (2) row2-pack-
sırası-tuzuğu (iki-yönlü-assert-flip; final: 90h-görseli [Son-okunan,
Yer-İmi, Yer-İmleri, Çevir-En-sağda]); (3) aday88-GUI-üçlüsü-benim-ad-hoc-
komutta-aday90-önce-olunca-flake — resmi-koşum-sırası-(alfabetik, aday88-
önce)-her-zaman-temiz → komut-sırası-aday88-önce-fix. **Test:** test_aday90
(3: pinler + üç-mod-GUI-[1600-tam/1000-orta/700-cift/1366-geri-tam+hizalama]
+ Son-okunan-satır2). **Koşum-64 HEADLESS: 2644P+887S-0F (209.20s).
Koşum-65 TAM-XVFB: 18/18-3523P+8S-0F.** ruff-✓. Hedefli-80P ✓.

## aday-90j — belge-hatırlama zinciri telemetrisi (2026-11-16; kullanıcı-bildirimi=yama-onayı)
Kullanıcı-bildirimi: "kütüphaneden yükle ile yüklenen ve sonra aktif edilen
belge bir daha ki uygulama açılışında hatırlanmıyor." **Teşhis (iki-süreçli
E2E, gerçek-App):** Yükle(`_dosyalari_yuklemeye_basla`)→aktif→`_save_pdf_list`
settings.toml'a pdf_list+active_pdf YAZIYOR (disk-dogrulandı); taze-süreçte
`_startup_load`→`_load_all_pdfs_restore`→`_apply_restored_pdfs` belgeyi
pdfs+widgets+aktif-olarak GERİ-GETİRİYOR → zincir-sandbox'ta-SAGLAM.
Kullanıcı-makinesinde-bir-halka-farklı; o-halkalarda-TELEMETRİ-YOKTU (üstelik
`_load_startup_pdf_histories`-beklenmeyen-hatası-after-callback'te-restore'u
SESSİZ-iptal-edip-yalnız-stderr'a-düşüyordu — pdfchat.log'a-YOK). **Yama
(ölçüm-paketi; davranış-değişikliği-yok):** 4-telemetri-ucu — "aday-90j
pdf-list kaydı: ok=%s n=%d aktif=%r dosya=%s" (kayıt), "aday-90j başlangıç:
settings pdf_list=%d aktif=%r mevcut=%d" (açılış), "aday-90j: settings
pdf_list boş — son-oturum-sorusuna-düşülüyor", "aday-90j geri-yükleme:
loaded=%d target=%r"; +sertleştirme: beklenmeyen-hata-artık log.exception
ile-loglanır-ve-settings-pdf_list'iyle-DEVAM-eder (önceden-ölümcül-sessiz-
iptal). E2E-telemetri-kanıtı: A: "pdf-list kaydı ok=True n=1" → B:
"başlangıç pdf_list=1 → geri-yükleme loaded=1 → belge-aktif". **Test:**
test_aday90j (2-pin + beklenmeyen-hata-GUI-[monkeypatch-load_session_
compressed→RuntimeError→(None,None)+log]); caplog-lever=addHandler/
finally-remove. **Koşum-66 HEADLESS: 2646P+888S-0F (197.68s). Koşum-67
TAM-XVFB: 17/18-GRUP-10-2F-(test_normal_answer_flow-2-GUI-testi; ilk-koşu-
flake) → izole-tekrar-taze-Xvfb-5P-temiz (88-öncedençesi).** ruff-✓.
Hedefli-88P ✓.

## aday-90k — kapanış, kilit-meşgulken-gelirse-temiz-kapanış (2026-11-16; kullanıcı-logu=kanıt)
Kullanıcının-gerçek-Docker-logu (2026-11-16 20:48-20:52) İKİ-şey-gösterdi:
(1) **Hatırlama-ÇALIŞIYOR** — 90j-zinciri-4/4-yeşil: "başlangıç pdf_list=1
aktif=Biat…423.pdf" → "geri-yükleme loaded=1" → "Restored 5 messages" →
"History UI yüklendi: 5 mesaj". (2) **ASIL-bug:** kullanıcı-açılış-sonrası-
2sn-içinde-kapattı; semantic-indeks-iş-parçağı-'pdf'-kilitini-~17s-tuttu
(20:49:01→18); _on_close→_autosave→_prepare_save_data 'Lock timeout: pdf —
olası deadlock' (acquire timeout=5.0) FIRLATTI; eski-except-tuple
(OSError,KeyError,ValueError) yakalamadı → istisna-Tk-callback'ini-ezdi →
destroy() ÇALIŞMADI → pencere-3dk-zombi; kullanıcı-20:52'de-ikinci-kez-
kapatmak-zorunda. Zombi-pencerede-uygulama-öldürülseydi-son-mesajlar-
kayıt-dışı-kalacaktı → 'hatırlanmıyor' yaşantısının-muhtemel-kaynağı.
**Yama (aday-90k):** _on_close'da-RuntimeError-özel-dalı: log.warning
"kapanış-kaydı kilidi-meşgul" → thread_tracker.join_all(20s) → kayıt-
bir-kez-yeniden-dene ("kayıt-yeniden-deniyor" / başarıda "kapanış-kaydı
kilit-açılınca-tamamlandı") → yine-başarısızsa log.exception +
KAPANIŞ-DEVAM (destroy-her-koşulda; pencere-asla-zombi-kalmaz).
**Test:** test_aday90k (3: pinler; kilit-meşgul→Timer-6s→temiz-kapanış+
session-dosyası-yazılır; KALICI-kilit→yeniden-deneme-başarısız-yine-de-
destroy). Test-dersleri: _prepare_save_data self.history'yi-ezerek-sync-
eder→harness'ta-İKİ-alan-tohumlanmalı; helper-kilidi-5s-timeout'tan-uzun-
tutulmalı-yoksa-hata-dalı-ateşlemez; log-string pinleri-%d-formatlı-gerçek-
mesajla-birebir-olmalı. **Koşum-68 HEADLESS: 2647P+890S-0F (153.73s).
Koşum-69 TAM-XVFB: 18/18-0F (GRUP-10-dahil-hepsi-temiz).** ruff-✓.
Hedefli-90P ✓ (90j+90k-11-test).

## DIŞ-ANALİZ-12 — iki-turlu-harici-kod-incelemesinin-doğrulaması (2026-11-16; YAMA-YOK, yalnız-kanıt)
Kullanıcı-harici-analiz-sundu ("analiz gerçek mi?"). Kod-kanıtı-ile-tek-tek
doğrulandı (grep+satır-oku; web: Groq/Cohere-deprecations). **YANLIŞ-2:**
(1) qwen-çözüm-yönü-TERS — Groq 14-Eyl-2026'da qwen3.6-27b'yi-KAPATTI,
yerine qwen3.8-27b getirdi → kod-listesi-(2875/2929/3012 → 3.8, 131_072)
DOĞRU; ÖNERİ-mesajları-(3009/4782 → 3.6) BAYAT → yama=öneri-mesajları-3.8'e.
(2) _on_retry "ölü" değil — 19535/19570 on_retry=self._on_retry ile
kullanılıyor. **GERÇEK-önemli:** Ollama-num_ctx (P2-1 TAMAMEN-doğrulandı:
openai_ep-5854-5864-num_ctx-YOK; 5868-endpoints=[openai_ep]; akışsız-5793-
[:1]-native'i-budar; native-ep-5713/5720-num_ctx'li-ama-kullanım-dışı;
_parse_ollama_native_stream_line-5990-çağrısız; econ-6320-6322-num_ctx'li;
19157-parametre-alınıp-düşüyor); Cohere-listesi-(2913/2914/2916/2917 ölü-ID;
web: 15-Eyl-2025-removed); _parse_groq_stream_line-4882-sessiz-None;
kilit-1214-5s+UI-13385; _update_token_label-15310/16698; RepetitionDetector
üretimsiz-(5294; is_repeating-2); merged-worker-after-(8133/8137);
_check_ollama_cloud_key-4253-hardcoded; birim-karışıklığı-(6302-bayt-vs-
6322-token; 6017/6023-çift-default; 4465/4479-çift-tahmin); _tr_lower_
onbellekli-İKİ-kopya-(m81/v9949); FuzzyKeywordMatcherFast-DEF-SADECE-
(count=1→kullanılmıyor; canlı-olan-merged-kopyası); tema-modül-seviyesi-
(3476/3484); .lower()-11376/11402/11430-(tr_lower-34-yerde-var-ama-burada-
yok). **Ölü-adlar-(üretim):** np_array_to_list, _parse_ollama_native_,
exponential_backoff, get_all_sessions_for_pdf, extract_pdf_tables,
tables_to_context_text, epub_to_document, _simple_toml_parse,
_document_to_toml_manual, _ui_font, check_available_ram_gb, is_table_line,
is_separator_line, _table_preference_from_messages, get_cache_stats,
_check_gguf_model_exists, get_multi_format_processor,
update_file_dialog_compatibility, SemanticSearchEngine, _VectorDiskCache,
RerankerManager, overlap_pages/max_chunks/early_exit-(yalnız-config).
**DİKKAT:** load_pdf_session-tests=3, _groq_server_size_limit-tests=1,
SemanticSearchEngine-tests=2 → silme-testleri-KIRAR. **Bilinçli-(yama-
değil):** TPM-8000-default-(2950; env+model-override'lı); keyring-yok→
settings-(aday-63); test_font-(noqa-F841-bilinçli-varlık-sondesi);
map_reduce-toggle-kapalı-(13384). **Kısmen:** stream-peek-dili-(5529-5532
try-dışı→ağ-istisnası-ham-fırlar; ANCAK non-SSE-JSON-dalı-zaten-close+
RetryableAPIError-(5546-5560)→analizin-JSON-iddiası-bu-sürüümde-yanlış);
Unpickler-numpy.*-(1412; ampirik-envanter-belgeli); block_bbox/_orig_draw_
rounded-ölü-atama; RICH_RENDER_CHAR_LIMIT=0-(docstring-iddiası-okunmadı);
kırpma-sırası-okunmadı. **Doğrulanamadı:** muse-spark-open; Ollama-Cloud
varsayılan-ctx; BM25-canlı; merged-9766-docstring.

### DIŞ-ANALİZ-12 DÜZELTME NOTU (kullanıcı-2.tur-doğrulaması; 2026-11-16)
- **qwen-önerisi GERİ ÇEKİLDİ (kullanıcı-kabulü):** Groq 14.09.2026'da
  qwen3.6-27b'yi-kapattı→3.8 geldi; liste-DOĞRU, öneri-metinleri-bayattı.
- **"on_retry kullanılıyor" iddiam YANLIŞTI:** callback 19535/19570'te
  call_api'ye TAŞINIYOR ama call_api-gövdesi (6280-6285) on_retry'i üç
  provider-çağrısına da GEÇİRMİYOR; proje-genelinde `on_retry(` ÇAĞRISI 0 →
  taşınan-ama-tetiklenmeyen-ölü-parametre (analiz-doğru). Yaması-ayrı-iş.
- **Cohere-dili:** "API'den-kaldırdı"→"deprecated" (15.09.2025; yeni-
  müşterilere-kapalı; kapanış-tarihi-"atanacak"; "retired"-üçüncü-taraf).
- **tr_lower-sayım-yöntemi:** benim-34 = `"tr_lower("` substring-count
  yalnız-v44'te; kullanıcının 44+15 = satır-bazlı-iki-dosya (tanım+import
  dahil). Intent-uyarı: .lower()-(11376/11402/11430)-hâlâ-düz.
- **Kanıt-eylemi (aday-90l):** yama-1+2-uygulandı — öneri-metinleri-3.8'e
  (qwen3.6-referansı-0; 3.8-referansı-5); Cohere-"models"-yalnız-canlı-ID
  (command-a-03-2025+c4ai-aya-expanse-32b); COHERE_MODEL_LIMITS-AYNEN
  (eski-kayıt-koruma). test_aday90l-(2-pin). **Koşum-70 HEADLESS:
  2649P+890S-0F (204.01s). Koşum-71 TAM-XVFB: 18/18-0F.** Canlı-API-
  provaları (Groq-curl, Cohere-örnek-istek) bizde-anahtar-yok → yapılamadı;
  kullanıcı-makinesinde-yapması-önerilir.

## aday-90m — Ollama num_ctx ana-yollarda GÖNDERİLİR (2026-11-16; DIŞ-ANALİZ-12 #P2-1; kullanıcı-"devam et"=onay)
Doğrulanmış-eski-durum: akış-/v1/chat/completions-payload'ında-num_ctx-YOK;
num_ctx-parametresi-çağrı-yerinden-(19157)-geliyordu-ama-DÜŞÜYORDU; akışsız-
call_ollama-[:1]-İLK-uçtu=(num_ctx'siz-OpenAI) → native-(num_ctx'li)-HİÇ
kullanılmıyor; _parse_ollama_native_stream_line-çağrısız-(A14-ölü);
uzun-PDF-bağlamı-sunucu-varsayılanında-(yerelde-2048)-kırılıyordu.
**Yama:** (1) call_ollama_streaming-ANA-uç=native-/api/chat-(stream=True +
options.num_ctx/num_predict; parser-canlı; prompt_eval_count/eval_count-
done-chunk'ında-LOG → kırılma-görünürlüğü); (2) TEK-uç — OpenAI-yedek-
FİKİRİ-GERİ-ÇEKİLDİ: 15-test-fail-etince-tespit-edildi ki-DURAN-KARAR-var
("hata-sonrası-ikinci-endpointe-ASLA-geçilmez"; test_runtime_log_fixes::
test_ollama_failure_never_uses_second_endpoint_or_redirect-12-parametrik
pin) → endpoints=[native_ep], openai_ep-bloğu-SİLİNDİ; (3) _ollama_
endpoints-native-ÖNCE → call_ollama-[:1]-num_ctx'li; (4) _ollama_num_ctx_
etkili-helper: env PDFCHAT_OLLAMA_NUM_CTX > param; kelepçe-2048..131072;
(5) çağrı-yeri-chars→token-~4:1-(max(2048,min(32768,max_ctx//4))).
**Ders:** pin-testleri-duran-kararları-taşır — yama-onları-çiğnememeli;
URL/mock-format-pingüncellemesi-mevzu-değişikliğin-kendisiyken-KARAR-pini
(len(calls)==1, no-replay, header-sırası)-KORUNDU. Güncellenen-4-test-
dosyası-(mock-native-format+URL-/api/chat; kararsayıları-değişmedi).
**Test:** test_aday90m-(6: pinler; num_ctx-helper; ana-yol-native-payload;
env-override; 404→ikinci-endpoint-YASAK; akışsız-native). **Koşum-72-73-
hatalı-ara-koşular-(15F=duran-karar-çatışması, 1F=offline-pin) → düzeltme-
sonrası Koşum-76-HEADLESS: 2655P+890S-0F (195.20s). Koşum-77-TAM-XVFB:
18/18-0F.** ruff-✓. Canlı-doğrulama-(sizin-makinenizde): uzun-PDF'te-belge-
sonuna-yakın-soru + log'da "Ollama (native) stream bitti: … prompt_eval=N"
— N-yerel-tahminden-belirgin-küçükse-sunucu-hâlâ-kırpıyor-demektir.

## aday-90n — UI-kilit-bloklaması + TPM-görünürlük + on_retry-kararı (2026-11-16; DIŞ-ANALİZ-12 #5/#6; kullanıcı-"devam et"=onay)
**Yama:** (1) _on_map_reduce_toggle: eski acquire("pdf")-UI-callback'te-
meşgul-kilitte-5s-donduruyordu → try_acquire; False-setlemesi-(safe-default)
kilitsiz-güvenli-her-durumda-setlenir; meşgulde-ayrı-durum-metni
"(arkaplan işlemi sürüyor)". (2) _update_token_label: acquire→try_acquire_ctx
×2 — UI-5s-DONMAZ (history-meşgul→etiketi-koru; pdf-meşgul→1500ms-sessiz-
yeniden-dene; pdf_text-property-DOKUNULMADI-diğer-arayanlar-beklemeye-devam);
token-önbelleği-(aynı-metin-uzunluğu→estimate_tokens-TEK-sefer; attrs-__dict__
üzerinden — custom-__setattr__-Tk-yönlendirmesi-skeleton'da-RecursionError
üretiyordu; ders); TPM-GÖRÜNÜRLÜĞÜ-(analiz-#5): Groq'ta-etikette-
"TPM bütçesi: N/dk" (env PDFCHAT_GROQ_TPM_LIMIT[_MODEL] ile-değişir). (3)
call_api-docstring: on_retry-taşınır-AMA-tetiklenmez (duran-karar: otomatik-
retry-yok, maliyet-özdeş) — önerilen-"kaldırın ya da belgeleyin"den-
BELGELEME-seçildi; kaldırma-ölü-kod-temizliği-adayına.
**Uyum-dosyaları:** test_token_label_lock_guard-sahte-yöneticiye-
try_acquire_ctx (+release); test_document_qa_coverage-skeleton'a-
active_pdf_path+pdfs-(eski-SimpleNamespace-pdf_text-gölgesi-yeter-değildi).
**Test:** test_aday90n-(4: pinler; toggle-meşgul→<1s+durum+False; token-
label-history-meşgul→etiketi-koru+TPM-metni+önbellek-2.çağrı-tokenize-
yok; pdf-meşgul→1500ms-plan). **Koşum-79-HEADLESS: 2656P+893S-0F
(173.50s). Koşum-80-TAM-XVFB: 18/18-0F.** ruff-✓.

## aday-90o — SSE-düşen-satır-telemetrisi + intent tr_lower (2026-11-16; DIŞ-ANALİZ-12 #4+#12; kullanıcı-"devam et"=onay)
**Yama-1 (#4):** _parse_groq_stream_line bozuk-JSON/şema-satırını-sessiz-
yutuyordu → _GROQ_STREAM_DUSUK-sayacı-(holder=finish_reason-kalıbı) +
_log_groq_dusuk-helper; consume-normal-bitişte-log.info "aday-90o: Groq
stream'de N bozuk satır düşürüldü (parser)"; iptal-dalında-da-pop
(bayat-sayaç-bir-sonrakine-taşınmaz — aday-85a-dersi). Normal-keep-alive/
boş/non-data-satırları-SAYILMAZ (yalnız-JSONDecodeError/KeyError/Index-
Error-dalı). **Yama-2 (#12):** üç-intent-parser-(kütüphane/quiz/yedek)-düz
.lower() — "HAZIRLA"→İng-lower-"hazirla"-kütüphane-RED-deseni-
("hazırla")-KAÇIRIYORDU → yanlış-panel-açılışı; "KARŞILAŞTIR"-quiz-RED
aynı. Artık tr_lower(sorgu)-(modül-adı; merged-import/yedek-kardeş).
**Dersler:** (a) tr_lower-v44'te-tek-modül-AD-ıdır-(_tr_lower_onbellekli-
ise-CLASS-İÇİ-nested — ilk-deneme-NameError; import-sonrası-adın-mutlak-
kaynağı-kontrol-edilmeli); (b) test_regression_stream_tr uygulamayı-
IMPORT-ETMİYOR: _consume_groq_stream-AST-ile-izole-ns'de-exec-ediliyor →
consume-yeeni-global-çağrısı-izole-ns'ye-ENJEKTE-edilmeli-(holder+helper-
kopyası). **Test:** test_aday90o-(4: pinler; parser-sayaç-[geçerli/keep-
alive-sayılmaz]+log-reset; consume-bitişte-loglu+reset; intent-[HAZIRLA-
RED; KÜTÜPHANE-True; quiz-KARŞILAŞTIR-None; GERİ YÜKLE-True; ç[ıi]kar-iki-
form]). **Koşum-81-fail-(regression-AST-izole-ns)-→ düzelt; Koşum-82-
HEADLESS: 2660P+893S-0F (192.19s). Koşum-83-TAM-XVFB: 18/18-0F.** ruff-✓.

## aday-90p — render-worker→ana-thread köprüsü: SimpleQueue+poll (2026-11-17; DIŞ-ANALİZ-12 #P2-4; kullanıcı-"devam et"=onay)
**Yama:** PdfVisualViewer._render_async'in worker'i arka thread'den
``self.after(0, …)`` çağırıyordu — Tk.after thread-güvenli DEĞİL (Tkinter
tek-thread varsayımı; çoğu-ortamda-çalışır-kırılgan). Uygulamanın-kendi-
doğru-deseni (_start_provider_key_check) uygulandı: ``self._render_sonuc:
queue.SimpleQueue`` (__init__); worker ``put(("ok"/"hata", …))`` yazar
(after-ÇAĞRISI-YOK); ``_render_sonuc_pompala`` (60ms after-zinciri,
__init__'ten-başlar) YALNIZ ana-thread'de drenajlar: ok→_display_b64,
hata→_set_status(f"✕ Hata: …"). Guardlar: winfo_exists-(widget-ölü→zincir-
susar); öğe-başı-dağıtım-guard-(RuntimeError/TclError/ValueError→log.debug
— dağıtım-istisnası zinciri-ÖLDÜRMESİN); shutting_down→replan-yok.
Senkron-render-yolları-dokunulmadı. **Test:** test_aday90p (4: pinler
[kuyruk-attr; worker-bölgesinde-put×2+after-YOK; pompala-def-tek;
after(60)-literal-2x] + 3-GUI [başarı-dağıtımı; hata→durum-dağıtımı;
kapanış-shutting_down-simülasyonu+patlayan-display→raise-ETMEMELİ]).
**89b-flake-kök-nedeni-(probe-kanıtı 2026-11-17):** test_aday88::test_89b
yapısal-yarıştaydı: __init__ render'ı after(50)-ile PLANLAR — ilk
update()'e kadar worker BAŞLAMAZ (_render_thread None); testin-manuel-2.5x-
display'inden SONRA döngü-içindeki ilk update() init-sonucunu kuyruktan
dağıtıp İÇERİĞİ EZİYOR (probe: +16ms'de 12976-baytlık-1.5x-b64; tkhtml-
bekleyen-2.5x-load'u-iptal; 630×900-sığar→xv=(0,1)-9s→FAIL). Eski-
after(0)-yolunda artifact pytest'te-sık-kayboluyordu → test-tesadüfen-
geçiyordu (flake-kökü; 90p teslimatı-GÜVENİLİR-olunca-yarış-baskınlaştı).
Uygulama-davranışı-DOĞRU (init-sonucunun-teslimatı-istenen-davranış);
yalnız-TEST-sabitlesti: init-zinciri display'den-ÖNCE tetikle+tüket
(pump→join→pompala→update) — 5×izole-PASS (~2s; eski-FAIL-9s-yakıyordu)
+tam-dosya-10/10. **Koşum-86-GRUP-3-dersi:** 90p'nin-kendi-başarı-testinde-
aynı-yarış: fixture'ın kok.update()'inde init-worker başlıyor, tam-suit-
yükünde thread-boot yarışında monkeypatch-öncesi GERÇEK-render kuyruğa-
yazılıyordu (all(==FAKEB64)-assert kırılıyor) → viewer_gui fixture'ında-
yield-ÖNCESİ init-zinciri-tüketimi (pump→join→drenaj) — 5×4/4-PASS.
**@GUI-dersi-2.kez:** @GUI-dekoratörleri-3-fix-turunda-KAYBOLMUŞTU →
Koşum-84-HEADLESS-2661P+893S-3E-(viewer_gui→app-importu-v44:L1926-modül-
düzeyi tk.Tk()-headless-ölür) → @GUI-3×-eklendi. **Koşum-85-HEADLESS:
2661P+896S-0F-0E-(152.48s). Koşum-86-TAM-XVFB: 17/18-(GRUP-3=90p-yarışı;
sabitlendi). Koşum-87-TAM-XVFB: 18/18-0F-(GRUP-3-dahil-90p-62/62).** ruff-✓.

## aday-90q — birim-normalizasyon (#P2-6) + ollama-key taban-URL (2026-11-17; kullanıcı-"devam et"=onay)
Dış-analizin "birim karışıklığı" üç-yeri-kanıtlandı-(isimle-arama; satırlar-
90m/o/p-ile-kaymıştı): **(1) bayt-vs-token:** _call_economic_summary_once-
guard'ı UTF-8 BAYT-(len((system+message).encode('utf-8')))-sayıp TOKEN-
limitiyle-(num_ctx, "context_limit or 32768")-karşılaştırıyordu → Türkçe-
UTF-8'de-bayt ≥ token-olduğundan-SAHTE-"Güvenlikli token bütçesi aşılıyor"-
reddi-mümkündü-(örn.-96000-baytlık-'ğışçöü'*8000-40960-token-num_ctx'te-eski-
kodda-RED'di;-token-gerçekliği-~32K→sığardı). Artık _groq_estimate_without_
loading(system, messages, strict_tokenizer)-(strict_tokenizer-varsa-birebir;
yoksa-hibrit-blend; bytes//3-tavanı-KORUNUR-konservatif-yönde). Uyum-kanıtı:
test_economic_summary-'ş'*2000/2048-reddi-estimatörle-2385>2048-→-RAISE-
yerinde; tam-suitte-17+_call_economic_summary_once-testi-0F. **(2) çift-
default:** _check_cohere_token_budget-aynı-.get'i-İKİ-default'la-(üst-4096/
alt-8192)-çağırıyordu → tek-lookup-(8192); bilinmeyen-modelde-SAYISAL-davranış-
birebir-korunur-(eski-min(4096,4096)=4096; yeni-min(8192,4096)=4096-testle-
pinli). **(3) çift-tahmin:** _groq_estimate-ve _groq_estimate_without_loading-
aynı-headroom-formülünü-(max(×1.35, bytes//3)+20(n+1))-İKİ-kopya-tutuyordu →
_groq_headroom-tek-tanım; iki-estimatör-delege; eşitlik-eski-formülle-pinli.
**(4) ollama-key:** _check_ollama_cloud_key-URL'si-hardcoded-
("https://ollama.com/api/usage?range=24h")-idi → _ollama_base_url()+"/api/
usage?range=24h"-(chat-trafiğiyle-AYNI-hedef; env>ayar>ollama.com). Default-
yapılandırmada-URL-birebir-aynı-(test-ortamı-kanıtı:_ollama_base_url()=
ollama.com). **Karar-pini-güncelleme-(ŞEFFAF):** test_offline_fallback::
test_entegrasyon_noktalari_kaynak_duzeyinde-eski-pini-"Kullanım-sayfası-
kasıtlı-sabit-kalır"-count('https://ollama.com/api/usage')==1-İDİ → yeni-
değişmezle-güncellendi-(count(_ollama_base_url()+"/api/usage…")==1+hardcoded-
count==0)-gerekçe:-kullanıcı-onaylı-DIŞ-ANALİZ-12-maddesi-eski-notun-üstesine-
gelir;-default-davranış-değişmedi. VETO-edilebilir-(kullanıcıya-bildirildi).
**Test:** test_aday90q-(9: 4-pin+5-davranış-[sahte-red-kalktı+HTTP-yok-istek-
kanıtı-ConnectionError→RetryableAPIError; gerçek-red-yerinde; cohere-3-durum;
headroom-esitlik-eski-formülle-2-örnek; key-check-aynı-taban+default-ollama.com]).
**Koşum-88-HEADLESS: 2670P+896S-0F-(158.89s; ilk-denemede-offline_fallback-
eski-pini-1F-yakalandı→pin-güncellendi). Koşum-89-TAM-XVFB: 18/18-0F.**
ruff-✓.

## aday-90r — tema-main'e (2026-11-17; DIŞ-ANALİZ-12 "tema-modül-seviyesi" 3476/3484; kullanıcı-"devam et"=onay)
**Kanıt:** modül-import'unda: load_settings()-okuma + 4-satırlık-"THEME
DEBUG"-log.spam (debug-kalıntısı) + ctk.set_appearance_mode() — her-import
(testler dahil)-global-customtkinter-durumunu-değiştiriyordu. **Yama:**
palet-(C)-modül-düzeyinde-KALDI (sınıflar/testler-global-C-kullanıyor;
C'siz-import-imkânsız — buna-dokunulmadı); ctk.set_appearance_mode →
_tema_uygula()-fonksiyonuna-taşındı, main() İLK-iş-olarak-çağırıyor;
spam → tek-"Tema: %s"-log'una-sadeleştirildi. Import-teyidi: artık-tek-
satır-"Tema: dark"-(THEME-DEBUG-satırları-gitti). Test-bağlantı-scan:
hiçbir-test-set_appearance_mode/_saved_theme/set_default_color_theme-
dokunmuyor → taşıma-güvenli. **Ders-TEKRAR-(90p-ile-aynı):** pin-testi-
SRC-yorumundaki-kendi-"THEME DEBUG"-literalini-yakaladı-+ main-son-fonksiyon
(\ndef-yok)-→ yorum-arındırıldı + index-fallback. **Test:** test_aday90r
(4: AST-modül-düzeyi-appearance-çağrısı-YOK [fonksiyon-gövdesi-hariç-tarama];
main-çağırıyor; spam-gitti; _tema_uygula-canlı-çağrı). ruff-✓.

## aday-90s — ölü-kod temizliği (2026-11-17; DIŞ-ANALİZ-12 "Ölü-adlar-(üretim)"; kullanıcı-"devam et"=onay)
**Kural-zinciri:** (1) her-ad-için-tests-araması-ŞART-(kullanıcı-kuralı),
(2) def-silme-öncesi-kullanım-ağacı-(aday-61), (3) end_lineno-çapası
(aday-62a), (4) AST-src/*.py-geneli-NameRef+StrMention-taraması.
**SİLİNDİ-(16-def; hepsi-SIFIR-NameRef+SIFIR-test):** v44-8: np_array_to_list,
get_cache_stats, _check_gguf_model_exists, is_table_line, is_separator_line,
_table_preference_from_messages, exponential_backoff, get_all_sessions_for_pdf.
merged-8: get_multi_format_processor, update_file_dialog_compatibility,
check_available_ram_gb, epub_to_document-(190-satır), _document_to_toml_manual,
_simple_toml_parse, extract_pdf_tables, tables_to_context_text. Art-sıkım:
`random`-importu-yalnız-exponential_backoff-kullanıyordu → gitti (F401).
**SAKLANANLAR-(analiz-iddiası-AST-ile-BAYAT-kanıtlandı):** RerankerManager-
(get_reranker_manager→L2108-canlı-A9-reranking-zinciri); _VectorDiskCache-
(SemanticSearchEngine-L1866-canlı-atama; transitif-canlı); _parse_ollama_
native_stream_line+_parse_ollama_native_response-(aday-90m ana-uç-native
kararıyla-CANLI; eski-"çağrısız"-iddiası-90m-öncesi-kalıntısı).
**Hâlâ-yama-YOK:** SemanticSearchEngine/load_pdf_session/_groq_server_size_
limit-(test-kırıcı-üç-isim; kullanıcı-kuralı); overlap_pages/max_chunks/
early_exit-(yalnız-config-alanı). **ŞEFFAF-pin-güncellemesi-2.-(90q-
precedent):** test_aday79::test_encoding_siz_text_open_kalmadi-/proc/meminfo-
pini-silinen-check_available_ram_gb'nin-GÖVDESİNDEYDİ → pin-yeni-değişmezle-
güncellendi-(json_path-pini-yerinde; "/proc/meminfo not in MASRC"-absens-
kanıtı + gerekçe). Encoding-düzeltmesi-kendisi-geri-alınmadı — taşıyıcı-gitti.
**Test:** test_aday90s (5: 16-yokluk-pin; random-import-gitti; 4+SemanticSearch
Engine-varlık-pini + canlılık-zincir-assertleri; hasattr-katı-kanıtı-3+3).
**Koşum-90-HEADLESS: 2679P+896S-0F-(143.89s; ilk-denemede-aday79-pini-1F
yakalandı→güncellendi). Koşum-91-TAM-XVFB: 18/18-0F.** ruff-✓.

## aday-90t — anahtar-saklama güvenlik-anahtarı (2026-11-17; ticari-hazirlik-P1; kullanıcı-"devam et"=onay)
**Kanıt:** _save_api_key keyring-düşünce settings.toml'a-DÜZ-METİN-yazıyor
(aday-55 A5-uyarısı-görünürlük-sağlıyor; kurumsal-imajda-kayıt-İSTENMEZ).
**Yama-(opt-out; varsayılan-davranış-KORUNUR):** PDFCHAT_ALLOW_PLAINTEXT_
KEYS=0 → (1) yeni-anahtar-dosyaya-YAZILMAZ: _OTURUM_ANAHTARLARI-(bellek-
global)+key_source="session"; eski-düz-metin-değer-DÜŞER-(kullanıcı-bilinçli-
yeni-anahtar-girdi; pop); (2) _load_api_key_secure-"session"-dalı: bellek-
dolu→bellekten; yeni-süreçte-bellek-boş→keyring/env-akışına-MEŞRU-geri-dönüş
(sessiz-geçiş-yok-—-aday-63-ilkeleriyle-uyumlu); (3) kullanıcı-görünür-uyarısı:
"● Anahtar yalnız bu oturumda saklanıyor (kalıcı kayıt kapalı...)". Varsayılan
"1"=mevcut-davranış-(A5-uyarısı-yerinde). Silme-yolu-_duz_metin_anahtarlari_
tasi-(aday-63 taşıma)-DOKUNULMADI. **Uyumluluk:** test_api_key_replacement-
mevcut-pinleri-(izin-default)-Koşum-92'de-0F. **Test:** test_aday90t-(7: 4-
headless-[pinler; izin-env-parse; load-session+yeni-süreç-geri-dönüş; session-
dalı-diğerleri-bozmaz]+3-GUI-[izin-yok→dosyada-anahtar-YOK+oturum-içi-
çalışır+_set_status-uyarısı; eski-düz-metin-düşer; izin-varsa-mevcut-davranış-
pini]). **Ders-(küçük):** pin-fonksiyon-adı-yanlış-ANIMSANDI
(_duz_metin_anahtararlari_tasi-3-denfemede-doğru-yazıldı; isim-grep'i-HER-ZAMAN
 kaynak-dan-teyit). Xvfb-tur-arası-ölüm-(3-TclError)→yeniden-başlatma.
**Belgeler:** dogrulama/ticari-hazirlik-20261117.md + dogrulama/agpl-pypdfium2-
yol-haritasi-20261117.md (plan; YAMA-DEĞİL). **Koşum-92-HEADLESS: 2683P+899S-
0F-(153.33s). Koşum-93-TAM-XVFB: 18/18-0F.** ruff-✓.

## aday-91 F0+F1 — AGPL-göçü kapısı: fitz-yüzey-pini + pypdfium2 open-parite (2026-11-17; kullanıcı-LICENSE-kararı: "AGPL-göçünü-başlat (F1→F6)")
**Karar-girişi:** ticari-hazirlik-E1-(PyMuPDF=AGPL); kullanıcı "AGPL-göçünü-
başlat" seçti-(kapalı-lisans-kararı-göç-sonrasına-ertelendi). **F0-yüzey-
pini-(test_aday91):** src-geneli-(22-modül)-``fitz.*``-envanteri-KİLİTLİ:
open×32-(2'si-_fitz-alias'ı-merged:6620/6691), Rect×7, TEXT_PRESERVE_
WHITESPACE×5, TEXT_DEHYPHENATE×5, LINK_NAMED×5, TEXTFLAGS_TEXT×4,
LINK_GOTO×4, Matrix×3, csRGB×2, FileDataError×2, EmptyFileError×1 + gövde-
yüzeyi-(get_text≥20, get_pixmap==3, search_for≥1, page_count≥3, is_
encrypted≥2). Yeni-fitz-kullanımı-pini-kırar → shim+bilinçli-güncelleme.
**F1-yama-(kapı+shim):** (1) pdfchat_fitz_compat.uygula() artık PDFCHAT_PDF_
ENGINE=pypdfium2 iken ``sys.modules['fitz']``=pdfchat_pdfium_compat-bağlar
(VARSAYILAN-pymupdf=duran-davranış; motor-yoksa-meşru-düşüş; ESKİ-idempotent-
anlamlar-birebir-korundu — test_fitz_compat-pinleri-Koşum-94'te-0F; ilk-
tasarımda-"atlandı"-döndürmüştü→eski-pin-"bağlı"-istiyordu→kapı-yapılandı).
(2) YENİ src/pdfchat_pdfium_compat.py-(F1-sınır): open-(yol/bytes/akış;
with-blok; eager-oku-notu), _Belge-(len/page_count/[i]/close/__enter__/__exit__/
is_closed/is_encrypted=False/needs_pass=False), _Sayfa-(number/rect),
Matrix-(2-veya-6-arg; pymupdf-parite-tuple), Rect-(4-sayı/dizi/Rect-kopya/
dict{x0..y1}; __and__; normalize; is_empty; width/height), sabitler
(pymupdf-kurulu-libten-okundu: DEHYPHENATE=16, TEXTFLAGS_TEXT=195,
LINK_NAMED=4, LINK_GOTO=1), istisna-hiyerarşisi-birebir
(EmptyFileError→FileDataError→RuntimeError), şifreli→_Kilitli
(is_encrypted=True; sayfa-ValueError — pdfium-parolasız-AÇMAZ farkı-
belgeli). **Açık-sınır:** get_text/search_for→NotImplementedError-"aday-91
F2"; get_pixmap→F3. **Parite-kanıtları-(subprocess; sys.modules-binding-
süreç-genel):** 2-sayfa-fixtürü-(pypdf-üretilir-göç-kanıtlı): len/page_count/
number/rect/is_encrypted/with-close İKİ-motorla-birebir; istisna-paritesi
(boş→EmptyFileError; bozuk→FileDataError; yok→FileNotFoundError — iki-
motorda-aynı-ad); şifreli-(pypdf-encrypt): is_encrypted=True-iki-motorda +
shim-sayfa-KİLİTLİ-ValueError; kapı-idempotent. **pypdfium2-API-dersleri:**
PdfDocument.get_page_count-YOK→len(); (sayfa-get_size-stabil). **Koşum-94-
HEADLESS: 2690P+899S-0F-(164.15s; ilk-koşuda-kapı-eski-pin-1F→kapı-eski-
anlamlara-döndürüldü). Koşum-95-TAM-XVFB: 19/19-grup-0F.** ruff-✓.
**Sonraki-fazlar:** F2-metin-(get_text/search_for; DEHYPHENATE-karşılığı-yok)→
F3-render-(82-deseni)→F4-geometri-(y-flip)→F5-parite-süit→F6-requirements.

## aday-91 F2 — metin-çekirdeği göçü: get_text('text'/'dict'/'words') + search_for (2026-11-17; kullanıcı-"devam et"=onay; yol-haritası-F2)
**Kapsam-kanıtı-(F0-pini-gerçek-yüzey):** 'text'×(v44-3157/22596/24408+merged-
1455/7209/7232+crossrefs-122+extraction_audit-201+navigation_audit-156),
'dict'×(merged-6627/6695+layout_repair-25+note_context-189+page_numbering-81
+pdf_html-135/152), 'words'×(merged-8159+navigation_audit-173+ocr_filtre-8/
468), search_for×1-(viewer-8026; 88a-vurgu-kutuları). Tüketici-anahtarları
okundu: dict→blocks[].type==0/lines[]/spans[]/bbox/(text,size,flags&16);
words→(x0,y0,x1,y1,metin,blok,satır,kelime).
**Yama-(pdfchat_pdfium_compat):** (1) get_text('text'): pdfium get_text_range
+\r\n→\n-normalizasyonu (pdfium-\r\n-iki-char-üretilir). (2) get_text('words'):
karakter-başına GetCharBox/GetCharOrigin/GetFontSize/GetFontInfo → baseline-
gruplama-(2pt-tolerans; okuma-sırası-y-büyük-önce) → kelime-rünleri;
y-down-koordinat. (3) get_text('dict'): aynı-çıkarım → satır → span-rünleri
(font/size/flags-key; y-down); satır/s-span-bbox'ı count_rects-ascender-
tabanlı-rect'ten (fitz-parite-yakın); blok-birleştirme: tepe-gap > 1.6×boy;
sayısal-anahtarlar pymupdf-biçiminde-(type/number/flags/bbox/lines+wmode/dir/
color/origin). (4) search_for(metin): case-insensitive-(fitz-default) →
textpage.search → match→count_rects→get_rect→y-down-Rect-listesi.
(5) _Belge.load_page(i)≡doc[i]-(pdf_html/v44/extraction_audit-parite).
**Bilinçli-sapmalar-(belgeli):** TEXT_DEHYPHENATE-karşılığı-yok-(pdfium-ham-
metin; debug-log-bir-kez); span/word-bbox-y-ekstremi charbox/line-rect-
tabanlı-(fitz ascender-extent'ten-1-3pt-dar); rotasyon-F2'de-işlenmez.
**Dersler-(2-tur):** (a) FPDFText_GetFontInfo '\r\n'-üretilmiş-karakterlerinde
''-ad-döndürür → BLIND-RUN-CACHE bir-sonraki-gerçek-karakteri boş-fonta-
düşürüp span'i-'A'/'lt Bolum'-bölüyordu → cache-KALDIRILDI-(karakter-başına-
sorgu; üretilmişler-gruplamada-atiyor). (b) F2-fikstüründe-'Dunya'-yoktu
(probe-kalıntısı) → arama-pin'i-'Bolum'-(2-esleşme). (c) pypdfium2-API:
GetCharBox/GetCharOrigin-c_double-out-pointer'lı; searcher.get_next()
(get_next_match-DEĞİL). **Parite-kanıtları-(test_aday91→10-test; F2=+3):**
(1) text/words-metin + dict-span-(text/size/font/flags)-İKİ-MOTorda-BİREBİR;
(2) GERÇEK-88c-pipeline: convert_pdf_to_html İKİ-motorda → aynı-başlık-
etiket-dizisi-(h1..strong; gövde-göreli-eşik-çalışıyor); (3) search_for-merkez
-farkı<6pt; (4) get_pixmap-sınırı-F3'te-kalıyor. **Koşum-96-HEADLESS: 2693P+
899S-0F-(199.81s). Koşum-97-TAM-XVFB: 19/19-grup-0F.** ruff-✓.

## aday-91 F3 — render göçü: get_pixmap + _Pixmap (set_dpi→PNG-pHYs) (2026-11-17; kullanıcı-"devam et"=onay; yol-haritası-F3)
**Kapsam-kanıtı:** get_pixmap×3-(merged-7910-viewer-render; ocr_compare-51;
ocr_filtre-471) — hepsi `matrix=Matrix(scale,scale)+colorspace=csRGB+alpha=
False→set_dpi(DPI)→tobytes('png')`-(tesseract-DPI-yolu-pHYs-metadata-gerekli).
**Yama-(pdfchat_pdfium_compat):** _Sayfa.get_pixmap(matrix, alpha, colorspace,
...): scale=matrix.a; REND_KILIDI-(aday-82-deseni: PDFium-global-thread-
güvenli-DEĞİL) altında `_sayfa.render(scale)`→PIL→RGB/RGBA; _Pixmap-(width/
height/n/alpha/set_dpi/tobytes['png'/'jpg'/'ppm']; pHYs-set_dpi'den). Ayrıca
page.rotation-property-(page_numbering/note_context-okur). **82-kararı-ve-
pini-DOKUNULMADI:** v44-`_PDFIUM_REND_KILIDI = threading.Lock()`-literal-yerinde
(test_aday82-pini-0F); shim-kendi-RLock'unu-(REND_KILIDI)-kullanır — dict-yolu
_karakterler→_line_rect_top-NESTED-edinme-için-RLock; kesişim-farkı-(v44-lock-
vs-shim-lock)-yol-haritası-F5'te-birleştirme-kararıyla-notlu. colorspace-
kabul-edilir-ama-RGB-shim-(tüketiciler-csRGB-geçiriyor); alpha-True-toleransı
(RGBA; tüketici-yok — belgeli). **PARİTE-KANITI-(test_aday91-F3; probe):
420×600-metin-sayfası-zoom-2 → İKİ-MOTorda 840×1200-PIKSEL-BİREBİR
(mean-abs-diff=0.0; rasterizer-uyumu-bu-fikstürde-tam)+PNG-pHYs-DPI-(150±%1)-İKİ
motorda + rotation=0-parite + boş-değil-(std>1). Tolerans-15-(fark<15)-testte.
**Koşum-98-HEADLESS: 2696P+899S-0F-(154.81s). Koşum-99-TAM-XVFB: 19/19-grup-0F.** ruff-✓.

## aday-91 F4 — get_links + Rect-'from' + __iter__/is_infinite + 89c-seçim-paritesi (2026-11-17; kullanıcı-"devam et"=onay; yol-haritası-F4)
**Kapsam-kanıtı:** navigation_audit-170-canlı-(get_links); _vurgula_png-8065
-(Rect-'from'-kurucu); merged-8168-kesişim; layout_repair-39; note_context-193
-(Rect-ops); _adli_hedef_cöz-25-dest-anahtarları. **Yama-(pdfchat_
pdfium_compat):** (1) Rect-'from'-dict-kurucu-(pymupdf-'from'-sarmalı; Rect-
değeri-doğrudan)-(vurgula_png-yolu); (2) Rect.__iter__-(all(isfinite)-yolu)+
is_infinite-(pymupdf-semantiği); (3) _Sayfa.get_links-PDFium-annot-yolu:
FPDFPage_GetAnnotCount/GetAnnot→FPDFAnnot_GetLink→FPDFAnnot_GetRect-(pypdfium2
.raw'nın-KENDİ-FS_RECTF'i-ŞART; özel-ctypes-FS_RECTF-reddedildi)-y-flip
-(y0=h−t; y1=h−b)→GOTO-dest→LINK_GOTO-1+page+to:(0,yuk); URI-action→LINK_URI-2
-(latin-1); REMOTEGOTO/LAUNCH/dest'siz-GOTO→bilinçli-DÜŞÜRME-(audit-yalnız-
GOTO/NAMED-izler; belgeli-sapma). **Parite-kanıtı-(test_aday91-F4; probe):
GOTO-'from'-(40,80,200,100)-İKİ-MOTorda-BİREBİR-(y-flip-doğrulandı); kind-1/
page-1; URI-kind-2-'https://ornek.example'-birebir; Rect-iter-(40,80,200,100)+
is_infinite-False; 89c-seçim-(Rect-&-Rect+kelime-merkezi)-İKİ-MOTorda-aynı-
kelime-seti-(3-kelime: Bir/Sayfa/baslik). **Dersler:** (a) FPDFAction_
GetURIPath-arg-deseni-(doc-İLK-arg; buf=c_void_p; ulen=c_ulong; uzunluk-RETURN
-değeri; out-pointer-YOK)-3-yanlış-dene-sonrası-çözüldü; (b) _Sayfa-_belge-
referansı-(FPDFLink_GetDest/FPDFDest_GetDestPageIndex/GetURIPath-pdf.raw-
gerektirir; _Belge-__init__-zinciriyle-geçildi); (c) fitz-insert_link-
new_page-sonrası-eski-page-objesi-stale-"page is None"→doc[i]-yeniden-al;
(d) test-fikstürü-'baslik'-kelimesi-seçim-dikdörtgeni-(30,50,180,70)-içinde
-(merkez-x=152.26)→beklenen-seçim-3-kelime-(2-değil). **Koşum-100-HEADLESS:
2698P+899S-0F-(215.57s). Koşum-101-TAM-XVFB: 19/19-grup-0F-(hata=0).** ruff-✓.

## aday-91 F5 — geniş-parite süiti + kilit-birleştirme-kararı (2026-11-17; kullanıcı-"devam et"=onay; yol-haritası-F5)
**KİLİT-KARARI (yol-haritası-F3'te-ertelenen):** tek-global-kilit-BİRLEŞTİRİLDİ
-(iki-ayrı-kilit-DEĞİL). Kanıt-temeli: PDFium global-de-thread-güvenli-DEĞİL;
aday-82-EVRE-B-sadece-OCR-yolunu-kilitliyordu-(_PDFIUM_REND_KILIDI; v44-L15718)
şim-motoru-etken-iken-ana-thread'in-shim-çağrıları-(text/render/links)-KORUNMASIZ
-PDFium'a-giriyordu → OCR-thread↔ana-thread-eşzamanlı-PDFium-kesiti-MÜMKÜN.
**Yama-(pdfchat_pdfium_compat):** @_kilitli-decorator-(functools.wraps;
REND_KILIDI-RLock)-8-kesite-uygulandı: open/__getitem__/close/_karakterler/
_line_rect_top/get_text/get_links/search_for + property-bedenleri-elle
-(rect/rotation/page_count). RLock: iç-çağrılar-nested-(get_text→_karakterler;
[i]→load_page). **Yama-(v44-OCR-yolu):** `from pdfchat_pdfium_compat import
REND_KILIDI as _shim_kilit` + nested-with-(sıra: v44→shim; tek-sıra→kilitlenmez
-kanıtlandı: shim-render-kilit-bekleme-probesu-0.388s). **82-pini-DOKUNULMADI:**
`_PDFIUM_REND_KILIDI = threading.Lock()`-ve-`with _PDFIUM_REND_KILIDI:`
-literal-yerinde-(test_aday82-12/12-tümü-0F). **Kapalı-belge-paritesi
-(pymupdf-probe-kanıtı):** len/page_count/d[i]/→ValueError('document closed');
load_page→ValueError('document closed or encrypted'-pymupdf-quirk-birebir);
sayfa-yolu-(text/rect/search)→AssertionError('page is None')-birebir;
links/pixmap-pymupdf-sürüm-özel-TYPEError('invalid null reference...')
→shim-AssertionError-TİP-düzeyi-dürüst-sapma-(her-ikisi-de-raise; mesaj
-pymupdf-iç-fz_*-adına-bağlı-sabitlenmez). **GENİŞ-SÜİT-(test_aday91-F5):
aday-82-EVRE-B-hash-altyapısının-jenerik-şekli — F2-metin-+F4-linkli-fikstürü
-İKİ-motorda-TAM-JSON-parite: page_count/is_encrypted/rect/rotation/text
-.strip()/words-dizisi/dict-spans-(text/size/font/flags)/links-(kind/page/
from/uri)-BİREBİR + search-merkezleri-<6pt + render-zoom-2-piksel-farkı-<15
-(boş-değil-std>1). **Koşum-102-HEADLESS: 2701P+899S-0F-(163.54s).
Koşum-103-TAM-XVFB: 19/19-grup-0F-(hata=0).** aday91-18/18×3-(HEADLESS);
aday82+fitz_compat-12/12. ruff-✓. F1-lazy-açma-notu: EAGER-okuma-KALIR
-(open-parite-kanıtlı; dosya-değişimi-senaryosu-tüketicide-yok — karar).

## aday-91 F6 — paket-kararı: PyMuPDF requirements'tan ÇIKARMA + otomatik-geri-düşme (2026-11-17; kullanıcı-"devam et"=onay + motor-sorusu-"Otomatik-geri-düşme"=SEÇİLDİ)
**Paket-kararı (kullanıcı-kararı; ask_user-2026-11-17):** requirements.txt'den
`PyMuPDF>=1.24,<2` ÇIKARTILDI → `pypdfium2>=4.30,<8` GİRDİ (aday-82-notuyla).
**Motor-stratejisi-SEÇİLDİ: otomatik-geri-düşme** — pymupdf-kuruluysa aynen
pymupdf (mevcut-kurulumlarda-sıfır-davranış-değişikliği); kurulu-DEĞİLSE
(temiz-kurulum) kapı-shim'e-DÜŞER; açık-PDFCHAT_PDF_ENGINE=pymupdf-istisnasız.
**Yama-(pdfchat_fitz_compat-kapı):** pymupdf-import-BAŞARISIZ→pypdfium2-shim
-fallback-yeni-şerit; YENİ-dönüş-değeri-'fitz → pypdfium2 düşüldü (aday-91
F6: pymupdf yok)'; pymupdf-şeridi-_pymupdf_bagla-yardımcısına-(eski-davranış
-değerleri-birebir-korunur). **Yama-(v44):** motor-seçimi-kimlik-kontrolü
-(kapı-bağladıysa-'pdfchat_pdfium_compat'→PDF_ENGINE='pypdfium2'; aksi
'pymupdf'-literal-yerinde-aday82-pini)+missing-listesi-'pymupdf'→'pypdfium2'.
**Yama-(pdfchat_saglik):** _denetle_pdf_motoru-tek-başına-denetimde-uygula()
-idempotent-çağrı+shim-ayrıntısı-'pypdfium2-uyum-katmanı (aday-91 F6;
AGPL-bağımlılığı-yok)'-(etiket-'PDF motoru (PyMuPDF)'-sabittir-test-paritesi).
**Yeni-dosya-requirements-dev.txt:** PyMuPDF-YALNIZ-burada-(test-fikstürü-
üretimi+parite-karşılaştırma; LİSANS-NOTU-yorumunda)+pytest; ortam-kur.sh
-dev-kurulumuna-güncellendi. requirements-optional-pymupdf4llm-bilinçli-
kurulum-notu-eklendi. **GERÇEK-temiz-kurulum-kanıtı (venvden-pymupdf-sİLİNDİ):
KAPI-'fitz → pypdfium2 düşüldü (aday-91 F6: pymupdf yok)'+TEXT-çıkarma-+
convert_pdf_to_html-(True; 1)-+saglik-'ok'-pypdfium2-ayrıntısı; explicit-
pypdfium2→'bağlandı (F1)' — SONRA-pymupdf-1.28.2-GERİ-KURULDU. Simülasyon-
testi-AYNI-kanıtı-pinliyor (tuzak-dizini-pymupdf.py+fitz.py-ImportError;
subprocess→KAPI/ENGINE/FITZ-ADI-birebir). **Başarı-ölçütü-RAPORU:**
`grep "import fitz|from fitz" src/`=36-nokta-LİTERAL-KALIYOR — ANLAMSEL-
hedef-TAMAM: 'doğrudan-pymupdf-import'=0-(F6-testi-pini; istisna-kapı-nın
-kendisi-ertişi-İÇİN); 36-nokta-hepsi-kapı-aracılığıyla-(sys.modules-binding
-→pymupdf-YOKSA-shim). 36-import-yeniden-yazma-AYRI-faz-(kullanıcı-isterse);
kapı-tek-kaplama-noktası-mimarisi-bunun-ÖNÜNDE-KURULDU. **LICENSE: DOSYA
HÂLÂ-YOK** (kullanıcı-kararı-bekliyor; requirements-dev-LİSANS-NOTU-AGPL-
yükümlülüğünü-dev-ortamla-sınırlar; dağıtım-paketi-AGPL-sız). **Koşum-104
-HEADLESS: 2704P+899S-0F-(173.38s). Koşum-105-TAM-XVFB: 19/19-grup-hata=0
-(Grup-8-log-artifact: 'Logging error'-Zeyrek-handler-uyarı-2×; grup-127P
-0F-RC=0-benign).** aday91-21/21×3; saglik+dağıtım-16P+4S. ruff-✓.

## aday-91 F7 — lisans-katmanı: EULA + THIRD_PARTY_NOTICES + EbookLib-isteğe-bağlı (2026-11-17; kullanıcı-kararları ask_user: "Özel-ticari (EULA)" + "İsteğe-bağlıya taşı")
**Kullanıcı-kararları:** LICENSE=özel-ticari-EULA-taslağı; EbookLib-taşıması
=isteğe-bağlıya. **BULGU-(THIRD_PARTY_NOTICES-üretimi; kanıt-yöntemi):
EbookLib-(zorunlu-listede; EPUB-okuma)-lisansı AGPLv3+** — kurulu-kopyanın
(ebooklib-0.21.dist-info/licenses/LICENSE.txt) birebir-okunmasıyla kanıtlandı;
meta-verisi-de-AGPLv3+. Bu; özel-ticari-EULA-ile-dağıtım-çelişkisi-yaratır
-(AGPL-kaynak-sunma-koşulları). EPUB-yolları-zaten-ImportError-guard'lı
-(aday-68) → taşıma-davranış-güvenli. **Yamalar:** (1) requirements.txt'den
`EbookLib>=0.18,<1` ÇIKTI → requirements-optional.txt'ye-AGPL-notuyla-GİRDİ;
(2) v44-check_required_packages: ebooklib-bloğu-missing-listesinden-silindi
-(yorum: EPUB-isteğe-bağlı; guard'lı); (3) THIRD_PARTY_NOTICES.md-YENİ
-(28-zorunlu-+6-isteğe-bağlı-satır; paket-meta-verilerinden-üretim;
tarih-sabit; zorunlu-tablo-AGPL-sız-kanıtlı; AGPL-NOTU: pymupdf4llm
-(PyMuPDF-AGPL-3.0)-+EbookLib-(AGPLv3+)-isteğe-bağlı); (4) LICENSE-YENİ
-(9-maddelik-EULA-taslağı; yer-tutucular-[HAK SAHİBİ]/[İLETİŞİM]/[HUKUK]/
[YARGI YERİ]; garanti-red-"OLDUĞU GİBİ"; üçüncü-taraf-atfı; taslak-
uyarısı-yasal-danışmanlık-değildir). **Koşum-106-dersi (pymupdf-kaçağı):**
venve-pymupdf4llm-kurulumu-(TPN-üretimi-için)-PyMuPDF'i-2.1'e-YÜKSELTTİ
-(transitif-pip; ortam-kur-un-<2-sınırı-o-komutta-yoktu; uninstall-geri-
alMADI) → test_table_evidence-1F-(find_tables-davranışı-sürüme-bağlı).
Düzeltme: PyMuPDF==1.28.2-geri; ortam-kur.sh-+requirements-dev.txt-ÇAPA
`PyMuPDF==1.28.2`-(parite-fikstürü-sürüm-sabiti; yorumla). table_evidence
-14/14-geri. **Pin-(aday91-F7):** LICENSE/TPN/req/opt/v44-çapaları-
+ZORUNLU-TABLO-AGPL-SIZ-kanıtı. **Koşum-106-HEADLESS: 2705P+899S-0F
-(199.18s; PyMuPDF-2.1-döneminde-1-sürüm-guard-testi-farklı-davrandı
—-898S-anomalisi-1.28.2-dönüşünde-899S). Koşum-107-TAM-XVFB: 19/19-hata=0.**
aday91-22/22×3; saglik/dağıtım/dockerfile/sürükle/bellek56-22P+9S-(ebooklib
-siz-ortamda-guardlar-kanıtlandı). ruff-✓. **Dağıtım-paketi-artık: AGPL-sız
-(zorunlu-ağaç)-+LICENSE-(EULA-taslağı-yer-tutuculu)+THIRD_PARTY_NOTICES.**

## aday-91 F8 — modül-seviyesi kapı-kapsama: 19-modül-yaması (standalone motor-seçimi) (2026-11-17; kullanıcı-"devam et"=onay)
**Kapsam:** fitz-importlu-21-src-modülü-taranmış; v44-(L156-158)-ve-pdf_html
-(L20-22)-zaten-modül-seviyesi-kapı-kapsamdaydı; KALAN-19-modüle-(merged_
auxiliary_modules + 17-pdfchat_*-+saglik)-AST-yöntemiyle-(leading-import-
bloku-sonuna; docstring-atlanır)-şu-4-satır-EKLENDİ: `import pdfchat_
fitz_compat as _fitz_compat` + `_fitz_compat.uygula()`-(aday-91-F8-yorum-
satırıyla). **Davranış:** modül-tek-başına-import-edildiğinde-bile
PDFCHAT_PDF_ENGINE-geçerli — probe-kanıtı: standalone-import-(navigation_
audit+table_evidence)-engine=pypdfium2→fitz.__name__='pdfchat_pdfium_compat';
varsayılan→'pymupdf'-(İKİ-subprocess). v44-akışı-DEĞİŞMEDİ: v44'ün-L156'dan
-ÖNCE-pdfchat-modülü-importu-YOK-('ön-import-taraması:-boş') → L158-log-
satırı-'fitz → pypdfium2 bağlandı (aday-91 F1)'-aynen-korunur; idempotent-
ikinci-çağrı-dönüş-'bağlı'-(F1-pini-L233-yerinde). uygula()-maliyeti:
fitz-bağlıyken-cached-import+dict-karşılaştırması-(ys-ölçüsüz-ancak-early-
return-yolları-kanıtlı). **Ders-(koşum-hijyen):** F8-probe-oturumunda
pytest-ortamına-PDFCHAT_PDF_ENGINE=pypdfium2-leak-edildi → 9F-(default-
motor-bekleyen-testler); TEMİZ-koşumda-26/26 — export-setine-engine-
değişkeni-HİÇBİR-zaman-eklenmez-(koşum-SIRASINDA-env-değişikliği-yasak-
dersinin-uzantısı). **Pin-(aday91-F8):** 21-modül-kapsama-(modül-listesi-
uzunluğu-pinned-21)-+iki-standalone-subprocess-probe. **Koşum-108-HEADLESS:
2706P+899S-0F-(167.02s). Koşum-109-TAM-XVFB: 19/19-grup-hata=0.**
aday91+fitz_compat-27/27×3. ruff-src-tamami-✓. AST-tamami-✓.

## aday-91 ek-belge — KVKK veri-akış değerlendirmesi (2026-11-17; kullanıcı-"devam et"=onay)
YENİ-BELGE: dogrulama/kvkk-veri-akis-degerlendirme-20261117.md — kod-kanıtlı
ağ-çıkış-envanteri (8-uç; kullanıcı-verisi-GÖNDEREN: Groq/Cohere/Ollama
-telefonları; İNDİRME: nltk/tiktoken/argos/Drive-aynaları), yerelde-tutulan
veriler (data-kökü/keyring-Y1Y2/log-metaller-0-içerik-dökümü), KVKK-değer-
lendirme (masaüstü-tek-kullanıcı; varsayılan-anahtarsız-çıkış-yok; m.9-yurt
-dışı-aktarım-önerileri) ve 5-bulgu-önerisi-(D1..D5; yamalar-onaysız-yapılmaz
). KOD-DEĞİŞİKLİĞİ-YOK → koşum-yapılmadı (sadece-belge-teslimi).

## aday-92 — KVKK-bulguları D1+Cohere-uyarısı & D2+dış-aktarım-onay-kapısı (2026-11-17; kullanıcı-"devam et"=onay; kaynak: kvkk-veri-akis-degerlendirme-20261117.md)
**D1:** _call_economic_summary_once-cohere-şeridi-başında-işlem-başına-BİR
log.warning-(aday-92-D1-ön-ekli; "resmî olarak deprecated (15.09.2025); yeni
müşteri kabulü kapalı, kapanış tarihi açıklanacak — alternatif: Groq veya
yerel Ollama"); _COHERE_UYARILDI-modül-bayrağı. **D2:** TEK-chokepoint
-(4-çağrı-yeri→tek-requests.post)-öncesi-kapı `_dis_aktarim_onayi_iste`:
yerel-ollama-(localhost/127.0.0.1/::1/.localhost; _ollama_yerel_mi)-ve-mevcut
-bayrak-(kvkk_dis_aktarim_onayi; save_settings-kalıcı)-diyalogsuz; onay
→bayrak-YAZILIR-(bir-daha-sorulmaz); red →RuntimeError("KVKK dış-aktarım
onayı verilmedi; istek gönderilmedi.")-AĞ-ÖNCESİ; bayrak-yazılmaz. Diyalog:
App._kvkk_dis_aktarim_onayi-(işçi→_iscten_after-marshalling; ana-evrede-modal
askyesno; 600s-zaman-aşımı→red; mesaj: gönderilen-veri+sağlayıcı+yerel-
alternatif-http://localhost:11434); installer-App.__init__. Anahtar-doğrulama
GET'leri-KAPILI-DEĞİL-(belge-içeriği-taşımaz — KVKK-doc-A1-uyumlu).
**Koşum-111-dersi-(2-bulgu; rapor-dürüstlüğü):** (1) GUI-testlerinden-sızan
App-hook + ana-thread'de-after()-mainloop-suz→Event-hiç-set-olmaz → grup-1
31-noktada-durdu-(-v-ile-test-tespiti: test_ozet_post_ag_cevirisi_fonksiyonel)
→ İKİ-düzeltme: ana-thread'de-DOĞRUDAN-diyalog-(current_thread kontrolü)+
test-ortamı-kaçışı-_test_ortami()-(PYTEST_CURRENT_TEST; pytest-env'i-her-faz
de-yeniden-set-ettiği-İÇİN monkeypatch.delenv-DEĞİL-modül-fonksiyonu-
indirection-ŞART — test_aday92-fixture'ı-v44._test_ortami-monkeypatch);
(2) koşum-MÜDAHALE-aleyhtarı: stop_process-Yetim-pytest-(600s-kendini-ölçer)
+paralel-koşum→OOM-SIGKILL(137)+ölü-Xvfb-TclError-kaskadı → Koşum-111-attempt
'leri-GEÇERSİZ-kılındı-(void; loglar-dürüstçe-notlandı); DERS-GENİŞLETME:
koşum-SIRASINDA-edit+kill+PARALEL-KOŞUM-yasak. (3) aday66-hijyen-pini-yeni
sessiz-except-yakaladı→gerekçe-yorumu-(bozuk-ayar-dosyası→bayrak-okunamaz-say).
**Koşum-112-HEADLESS: 2712P+899S-0F-(179.67s). Koşum-113-TAM-XVFB: 19/19
-grup-hata=0.** aday92-6-test×3-(D1-bir-kez-uyarı+2-çağrı; yerel-karar-4-URL;
gate-5-karar; red-öncesi-kesinlik-post-YASAK-AssertionError; onay-kalıcı-
2.-sorusuz; kaynak-pinleri); aday78-(çakışma-alanı)-6/6; aday66-9+aday83-5.
ruff-✓.

## aday-93 — KVKK-bulguları D3+D4+D5 kapanışı (belge/ölçüm-turu; davranış-değişikliği-YOK) (2026-11-17; kullanıcı-"devam et"=onay)
**D3 ✓ (README-bölümü):** "Ollama: yerel vs cloud" — varsayılan-ollama.com
-(cloud)-şeffaflığı + yerel-talimat (config-ollama_base_url / env
PDFCHAT_OLLAMA_BASE_URL = http://localhost:11434) + aday-92-D2-onay-istisnası
bağlantısı. **D4 ✓ (ÖLÇÜM-KARARI: yama-GEREKMEZ):** pytesseract-0.3.13
save()-kaynağı: NamedTemporaryFile(prefix='tess_', delete=False; OS-TMPDIR)
+ '_input'-kompaniyon-dosyası; finally: cleanup(f.name) → iglob('{name}*')
İKİSİNİ-de-siler. Fonksiyonel-ölçüm-(kontrollü-TMPDIR; tek-iş-parçacığı;
ORTAM-gerçek-tesseract): OCR-çağrı-sonrası **KALINTI-YOK**. env-TMPDIR-sarma
-yaması-REDDEDİLDİ (iş-parçacığı-ölçeğinde-geçersiz-kılma-gerçek-riski
-(save_settings-tempfile-race)-kanıtlanan-kalıntı-yok-karşısında-orantısız);
artık-kalan-tek-senaryo OCR-anında-SIGKILL — bounded/tek-kullanıcı/OS-reboot
-temizliği-(belgeli-kabul). **D5 ✓ (kod-yok):** KVKK-doc-F-takibinde-log-meta
-ilkesi-notu (gelecek-log-yamalarında-belge-içeriği/kişisel-veri-loglanmaz). 
**Testler-(test_aday93; 4):** README-pin; KVKK-doc-pin; pytesseract-save/
cleanup-kaynak-pinleri; fonksiyonel-kalıntı-ölçümü-(skipif-pytesseract/
tesseract-yok — aday-82-guard-deseni). **NOT:** dev-venve-D4-probesu-için
pytesseract-kuruldu → önceden-SKIP-olan-pytesseract-bağımlı-testler-bu-
koşumdan-itibaren-AKTİF (sayaç-değişimi-beklenen; sonuçlar-aşağıda). 
**Koşum-114-HEADLESS: 2718P+897S-0F-(183.53s; +6-pytesseract-aktif-test-tümü-0F). Koşum-115-TAM-XVFB: (aşağıda).**

## aday-94 — Docker-yolu env-forwarding: PDFCHAT_PDF_ENGINE (2026-11-17; kullanıcı-log-kanıtı + ask_user-"Yalnız PDF_ENGINE (minimal)"=SEÇİLDİ)
**Bulgu (kullanıcı-log; 2026-11-17):** `PDFCHAT_PDF_ENGINE=pypdfium2 ./
pdf-chat.sh --run` → log 'fitz uyum katmanı: fitz → pymupdf bağlandı' +
'PDF Engine: pymupdf' — engine-değişkeni konteynere-ulaşmıyordu. **Kök-neden
-(kod-kanıtı):** run_gui-docker-run-sabit-env-listesi-(L320-322; DISPLAY/
XAUTHORITY/PDFCHAT_AUTO_DOWNLOAD/TPM_LIMIT/HF_HUB_DISABLE_XET/OLLAMA_API_KEY
/PDFCHAT_OLLAMA_BASE_URL/GROQ_API_KEY/COHERE_API_KEY)-PDFCHAT_PDF_ENGINE
-İÇERMİYOR → kapı-(F8-modül-kapısı-dahil)-varsayılan-pymupdf'e-bağlıyor
-(shim-test-edilmemiş-oldu; shim-hatası-DEĞİL). **Yama-(minimal; kullanıcı-
kararı):** run_gui-blokuna `    -e PDFCHAT_PDF_ENGINE \`-(bare-pass-through;
docker-semantiği: host'ta-unset→konteynerde-yok→varsayılan-korunur; set→
değer-geçer; kapı-env'i-cache-yok-her-çağrıda-okur→tek-satır-yeterli).
shell_dev/test-blokları-dokunulmadı. **Pin-(test_aday94; 2):** pass-through
-satırı-tam-bir-(konum: run_gui-bölgesi; GROQ_API_KEY/DISPLAY-blok-kanıtı;
shell_dev-sızma-yok)+kapı-uncached-env-okuma-string-pini. **Ortam-dersi
-(Koşum-116-attempt-1):** fresh-venv-pytesseract-siz-(geçen-tur-manual-kur;
ortam-kur.sh-içermiyordu)→aday93-D4+OCR-testleri-skip-(2716P+901S-0F-RC=0;
skip-fluktuasyonu-sürümden-değil-ortamdan). Düzeltme: ortam-kur.sh-+pytesseract
-(dev-ortam; aday93-ölçüm-testi-desteği)→**Koşum-116b-HEADLESS: 2720P+897S-0F
-(211.60s; simetrik-baz). Koşum-117-TAM-XVFB: 19/19-grup-hata=0.** Komşu-shell
-pinleri-(aday77/82/baked_nltk/bellek45/50/download_data+saglik)-42P+8S.
ruff-✓. bash -n-✓. **FONKSİYONEL-SINIR (dürüst):** sandbox'ta-docker-yok →
çalışma-zamanı-docker-kanıtı-KULLANICI-TARAFINDA-alınacak: yeniden
`PDFCHAT_PDF_ENGINE=pypdfium2 ./pdf-chat.sh --run` → BEKLENEN-artık:
'fitz → pypdfium2 bağlandı (aday-91 F1)'+'PDF Engine: pypdfium2'.

## aday-95 — B2 (shim is_pdf) + B3 (D2-kapsam-tamamlama) + B1-ERTELEME (2026-11-17; kullanıcı-log-kanıtı + ask_user-"B2+B3 şimdi, B1 ertele (önerim)"=SEÇİLDİ)
**aday-94-kanıtı-TAM (kullanıcı-log):** `PDFCHAT_PDF_ENGINE=pypdfium2
./pdf-chat.sh --run` → 'fitz uyum katmanı: fitz → pypdfium2 bağlandı (aday-91
F1)' + 'PDF Engine: pypdfium2' — Docker-env-forwarding-çalışıyor; şim-motoru
142+145-sayfalık-gerçek-tezlerde açma/parse/BM25/embed/Groq-akışında-koştu.
**B1 (sınıflandırıldı → ERTELENDİ; kullanıcı-kararı):** "HTML-görüntüleyicide
kelimeler-bitişik" (kullanıcı-log; 142-sayfa-tez). Teşhis-kanıtı (sentetik-
fikstürler; kod-kanıtı): shim-dict-üretiminde (1) baseline-jitter'da satır-
gruplaması bozuk — `_satir_gruplari` round(oy/2)-anahtarı ±1.4pt-jitter'ı
yanlış-satıra-bölüyor; (2) x-sort okuma-sırasını-karıştırıyor (runs-first-i
olsaydı-doğru-olurdu). SENTETİK-repro (insert_text-5-parça ±1.4pt; pymupdf-
span-sırası-doğru): şim 'vurgulu kelime Bu cumlede sonunda nokta.  daha bold
kisim  normal akis ve' — pymupdf-düzeni-korunur; HTML-producer-çıktısında
şim-sıra-karışması-kanıtlandı. **Dürüst-sınır:** kelime-BİTİŞİKLİĞİ-kendisi
sentetik-fikstürde-repro-EDİLEMEDİ (basit-fikstürde-İKİ-motor-birebir);
kesin-kanıt+yama İÇİN gerçek-426-PDF-ataçması-BEKLENİYOR (yama-adayları
kopya-modülde-denendi: satır-grup-toleransı+x-index-sort — deneme-fikstürde
birleşme-artifacts→fragile; ölçümsüz-yama-yok-kuralı). Yama-adayları-notlandı.
**B2 ✓:** kullanıcı-log 20:54:05/20:57:29: `AttributeError: '_Belge' object
has no attribute 'is_pdf'` (pdfchat_table_evidence L213+L346) → tablo-kanıtı
atlanıyordu (fallback-düzgündü). Yama: `_Belge.is_pdf = True` (shim yalnız-
PDF-açar; sınıf-özniteliği; is_encrypted/needs_pass-yanına). Test: kaynak-
pini + FONKSİYONEL-subprocess-(aday-91-deseni): shim-motorunda fitz.open→
is_pdf-True + add_table_candidates→AttributeError-YOK (F95B2:OK).
**B3 ✓ (D2-kapsam-tamamlama; KVKK):** aday-92-D2-kapısı yalnız
_call_economic_summary_once'daydı; KOD-KANITI: call_groq (L4786) /
call_groq_streaming (L5577) / call_ollama (L5773) / call_ollama_streaming
(L5840) kapı-DIŞI — kullanıcı-log-kanıtı: Ollama-HTTP-402-belge-istegi
DİYALOGSUZ-gitti (20:54:30; RetryableAPIError-traceback) + İLK-logda-Groq-
akışı-diyalogsuz. Yama: 4-çağrı-yerinde-aynı-kapı-deseni
(_dis_aktarim_onayi_iste("groq"/"ollama"); ağ-ÖNCESİ; red → RuntimeError
"KVKK dış-aktarım onayı verilmedi; istek gönderilmedi."; rate-limit'ten-ÖNCE
→ red-bütçe-harcamaz). Yerel-ollama-istisnası-kapı-içinde-korunur; anahtar-
doğrulama-GET'leri-kapı-DIŞI-kalır (A2-uyumlu-duran-karar). Testler
(test_aday95; 6): groq-red×2-yol-istek-yok; ollama-red×2-yol; yerel-ollama-
diyalogsuz-geçer-(hook=False-bile); kaynak-düzeni-pinleri-(kapı<raise<ağ
4-yerde); is_pdf-pinleri; subprocess-fonksiyonel-B2.
**Yazım-dersi-(impl):** kapı-template `{p}`-format'ı TEKLİFSİZ-bırakıldı →
F821×4-(ruff-yakaladı; NameError-kaçmış-olurdu-testlerden-DE) → düzeltildi.
**Koşum-118-HEADLESS: 2726P+897S-0F-(223.38s). Koşum-119-TAM-XVFB: 19/19-
grup-hata=0.** ruff-(src+tests)-✓. AST-✓. bash -n-(pdf-chat.sh-dokunulmadı).
**Kullanıcı-log-kanıtı-aday-95:** yeni-pakette-İLK-bulut-Groq/ollama-sohbet-
isteğinde "KVKK bilgilendirmesi (bir kez sorulur)"-diyaloğu-(aday-92-D2-deseni
artık-sohbet-yolunda-da); onay→config.toml-bayrağı-kalıcı.

## aday-96 — B1: shim-dict kelime-boşluğu paritesi (gerçek-PDF ölçümlü; 2026-11-17; kullanıcı-PDF-ataçması = ölçüm-kanıtı)
**Kullanıcı-raporu:** "HTML görüntüleyicide açılan sayfalarda kelimeler bitişik
yazılıyor" (gerçek-145-sayfa-tez; 'Biat Ayrımı İşlenmiş Tez 426.pdf', sha256
7bc7272b1f3979b2…; kullanıcı ataçması /home/user/uploads — depoya-GİRMEZ).
**Gerçek-PDF-deseni (kod+data-kanıtı):** boşluklar saklı-space-glyph DEĞİL
konum-gap'i; pdfium GetText bunlar için font='' size=1.0 ÜRETİLMİŞ boşluk-
char'ları verir; shim-run-key (font,size,flags) üretilmiş-boşluğu metin-run'ı
-dan AYIRIYORDU → harfler span-içinde BİTİŞİK ('6.1.KronolojikAkılYürütmeve…'
+pymupdf-span'la-birebir-karşılaştırma-kanıtı), boşluklar ayrı-boş-span'lara
düşüyordu. **Yama (pdfchat_pdfium_compat._karakterler):**
B1-a: whitespace-ve-font'suz charlar önceki-gerçek-charın font/size/flags'ını
alır (pymupdf-run-davranışı) → boşluklar span-metnine-katıldı.
B1: pdfium'un-üretmediği kelime-gap'leri için ÖLÇÜMLÜ sentez: pymupdf-stext
boşluk-kararları yer-kanıtı (gerçek-tez 4-sayfa; 10.748-etiketli-çift);
esik=max(0.5, 0.18×size) → FP=7/FN=6 (%0.121 hata; 0.12→FP=128; 0.20→FN=199);
gerçek/üretilmiş-boşluk-ch'si-VARKEN-sentez-YOK; satır-geçişi-dışı; sentez-char
index'siz (_sentez) → dict-rect-sayımı yalnız-gerçek-charlarla.
**Ölçüm (gerçek-tez 145-sayfa; HTML-kelime-düzeyi):** yama-öncesi shim=7.195
kelime vs pymupdf=60.929, parity=0.0027; yama-sonrası shim=60.676 (%0.4-fark),
parity=0.8809; '6.1. Kronolojik Akıl…' ✓; sayfa-paritesi (145): ham medyan
0.9985 / dict medyan 0.9700. **Bilinçli-sapma (dürüst):** Arapça-RTL-sayfalar
(örn. sayfa-71): blok/sıra-paritesi-limited (ham 0.578 / dict 0.130) — bidi/
RTL-sıralama ayrı-proje; Latin-metin-etkilenmez. Kalan-bütün-fark (~%12):
ZWSP-\u200b-(pymupdf-özeli)+span-bölünme-erkenleri (metin-düzeyi-ekvivalent).
**Testler (test_aday96; 5×3):** gap-fikstürü-span-boşluklu+çift-boşluk-yok;
E2E-HTML-'KelimeBir KelimeIki'-pini; kaynak-pinleri-(B1-a+esik+gerçek-rect);
pymupdf-motoru-etkilenmez-regresyonu. aday91/92/94/95-37P-regresyon-✓.
**Koşum-120-HEADLESS: 2731P+897S-0F-(238.64s). Koşum-121-TAM-XVFB: 19/19-
grup-hata=0.** ruff-✓. AST-✓.
**Kullanıcı-log-kanıtı-aday-96:** `PDFCHAT_PDF_ENGINE=pypdfium2 ./pdf-chat.sh
--run` + 426-tez → HTML-görüntüleyicide kelimeler boşluklu; logda aday-95
KVKK-diyaloğu-ilk-bulut-isteğinde.

## aday-97 — Nuitka-derleme altyapısı (2026-11-17; kullanıcı-kararı: "nuitka ile derlem için çalışmaya başla")
**Hukuki/teknik-çerçeve-(dürüst):** Windows-exe SADECE hedef-platformda
üretilebilir (cross-compile-yok; Nuitka-resmî-pozisyonu; aday-97-öncesi-web-
kanıtları). Teslim: (1) `scripts/nuitka_derle.sh` — Linux-standalone
(--enable-plugin=tk-inter; --include-package-data=customtkinter+tkinterweb;
--onefile-opsiyonu; bash -n ✓); (2) `scripts/nuitka_derle_windows.ps1` —
Windows-PC (--windows-console-mode=disable; pdf-chat.exe); (3)
`.github/workflows/nuitka-windows-exe.yml` — CI-yolu (windows-latest;
workflow_dispatch + exe-* etiketi; upload-artifact); (4) requirements-dev
+= nuitka>=2.5,<3. **Araç-zinciri-sigara-testi (sandbox-kanıtı):** nuitka
2.8.10 + gcc-14 backend; hello.py --standalone derlendi (patchelf-pip-0.19.3
gerekti — nota) → `NK-SMOKE-OK` binary-çalıştı (5.6MB). **Gerçek-exe-kanıtı
-kullanıcı/CI-tarafında:** workflow-yml-repo'ya-push→Actions→artefakt; veya
Windows-PC'de-PS1. **Pin-(test_aday97; 4):** üç-script-pinleri + req-dev.

## aday-98 — finansal-doğrulama modülü (dekont/fatura senaryosu; tamamen-yerel; 2026-11-17; kullanıcı-senaryo-istemi)
**Modül:** `src/pdfchat_finans_dogrulama.py` (pure-stdlib; Decimal; ağ-YOK).
Çıkarma: TR/EN-sayı-biçimleri ('1.234,56'/'2.500'/'1,234.56') + kur-envanteri
(₺/TL/TRY/$/USD/€/EUR/£/¥/₹/₽/CHF) + %-oranlar. **5-kural:** KDV
(ara+oran→genel; tolerans 0.02+0.2%), Satır-toplamı (ara-toplam-ve-toplam-
segment-kalemleri), İskonto (brüt×(1−%)≈net), Taksit (per×adet≈toplam),
İşlem-doğrulama (satır-içi 'a + b = c'). Durumlar: geçti/saptandı/belirsiz;
rapor-metni ('▾ Yerel finansal doğrulama raporu (ağ-isteği yok)' + 'hiçbir
sunucuya gönderilmedi'). **Gate-hijyeni:** BELGE-profili (kur≥3 VEYA kur≥1+kw
≥2 VEYA kw≥4) VE SORU-anahtarı ŞART → 'Konuları özetle' hijack-YOK.
**Dersler-(impl):** (1) SUFFIX-kur-dilimi [-4:] '0 TL' veriyordu → gruplu-
regex; (2) ara-toplam-segment-kontrolü ilk-yamada-etkisizdi → eklendi;
(3) Türkçe-'İ'-tuzası: 'İSKONTO'.lower()='i̇skonto'-(nokta-ekli)→eşleşmez →
_kucuk-normalizasyonu (İ→i) 4-noktada. **Pin-(test_aday98; 12):** biçimler,
kur-envanteri, KDV-geçti/saptandı, satır-toplamı, iskonto, taksit, inline,
gate-hijyeni×2, rapor-metni, dekont-çeşitliliği.

## aday-99 — formül-atölyesi modülü + yerel-öncelik entegrasyonu (sınav-kitapçığı senaryosu; 2026-11-17; kullanıcı-senaryo-istemi + "yerel işlemleri öncelikleyerek")
**Modül:** `src/pdfchat_formul_atolyesi.py` (pure-stdlib; AST-izin-listesi;
ağ-YOK). Normalle: ×·÷→*/ −→- ²³^→** ; TR-binlik; %20→(20/100); √sayı→**0.5.
**Türler:** doğrulama (iki-taraf-hesaplı-eşitlik), hesap (adım-adım-
yeniden-yazım: parantez→**→×÷→+−; her-adım-'→'satırı), sembolik (değişkenli;
değişken-listesi + öncelik-açıklaması), reddedildi (izin-dışı). **Güvenlik:**
AST-walk-izin-listesi (Add/Sub/Mult/Div/Pow/Mod/FloorDiv+Unary±+Constant);
Name→sembolik; Call/Attribute/Subscribe→RED (eval-enjeksiyonu-kapalı);
**-üs-sınırı |operand|≤1e6; ifade≤160-karakter. **Dersler-(impl):** (1)
ast.walk-operatör-nodları-(Add/Div/Load/Store)-ziyaret-edilir → izin-listede
açıkça-geçirilmeli ('izin-dışı-öğe: Div'-sahte-reddi); (2) değişken-önceliği:
herhangi-tarafta-Name→sembolik ('x × y = 12'-hesap-kaçışı-düzeltildi);
(3) etiket-tasfiyesi ('Soru 1:'-çekirdek-ayrımı). **Entegrasyon-(yerel-
öncelik):** v44 `_yerel_senaryo_yaniti(soru, pdf_txt)` — finans-gate→rapor,
formül-gate→rapor; `_worker_streaming`-engine-öncesi-hook: eşleşirse
`_deliver_offline_answer(..., metin=yerel[0])` → asistan-balonu, history,
autosave — **ağ-isteği-GÖNDERİLMEZ**; lever PDFCHAT_YEREL_SENARYO=0 (fonk-
düzeyinde-gate + worker-gate). KVKK-notu: her-iki-modül tamamen-yerel;
yeni-ağ-uç-YOK; D2-kapısı-değişmedi (bulut-isteği-yine-önce-onaylı).
**Pin-(test_aday99; 11):** normalle, hesap-adımları, doğrulama×3, sembolik×2,
güvenlik×4-attack, gate-hijyeni, rapor-metni, v44-fonksiyon×3, kaynak-pini.
**Koşum-122-HEADLESS: 2758P+897S-0F-(231.65s). Koşum-123-TAM-XVFB: 20/20-
grup-hata=0.** ruff-(src+tests)-✓.
**Kullanıcı-log-kanıtı-aday-98/99:** dekont/fatura-PDF'i-açıp
'toplamları doğrula' → '▾ Yerel finansal doğrulama raporu (ağ-isteği yok)'
asistan-balonu + durum-cubuğu '◉ Yerel senaryo yanıtı verildi' + log
'Yerel-senaryo yanıtı (finansal-doğrulama)'; sınav-kitapçığı-PDF + 'sınav
sorularındaki formülleri çöz' → '▾ Yerel formül atölyesi' balonu.

## aday-100 — Windows-EXE Docker-yolu (AppImage-gibi; 2026-11-17; kullanıcı-kararı: "Actions/PS1 yok, Docker ile oluşturulacak")
**Yöntem-değişimi-(dürüst):** Nuitka→**PyInstaller** (wine-altında Windows-C-
derleyicisi-kırılgan; PyInstaller-wine-pipeline-tam-kanıtlı). Cross-compile-
yok-gerçeği **wine-içinde-Windows-Python** ile-aşılır (aday-100-KANITLI).
**EXE-SMOKE-zinciri-(sandbox-gerçek-kanıtları; adım-adım):**
1. wine 10.0~repack-6 (wine64+wine32:i386-multiarch; XDG_RUNTIME_DIR-gerekti).
2. python-3.12.8-amd64.exe **burn-kapsayıcı-carve** → 11-MSI (scripts/
   msi_cikar.py: MSCF-karver+7z+file-Subject-dedup; DERS: 7z-burn-kapsayıcıda
   yalnız-İLK-cab-i-görür; KOPYA-tempdir-yaşam-döngüsü-içinde-olmalı).
3. wine msiexec /i ×6-(core/exe/dev/lib/tcltk/pip)-rc=0 → C:\Python312;
   `python.exe -V` = 3.12.8; **tkinter-IMPORT-OK**; pip 24.3.1.
4. pip(win-wheels): PyInstaller 6.x + numpy + pypdfium2 + customtkinter +
   fpdf2. **ÖLÇÜMLÜ-EŞİK-DERSİ:** numpy>=2 → wine-builtin-ucrtbase
   'crealf'-eşiğinde-çöküyor (native-DLL-override rc=53 → BUILTIN-ŞART) →
   **numpy==1.26.4** C-ABI-OK ('NUMPY-126-OK 15').
5. PyInstaller --onedir --windowed --collect-data customtkinter →
   hello_aday100.exe (5.3MB) **Xvfb+:95 + wine → EXE-RUN-OK rc=0**
   (customtkinter-GUI + numpy + pdfium-import'larıyla).
**Teslim:** `Dockerfile.exe`-(deb-slim+wine-multiarch+carve+msiexec+pip+
spec-CMD; Test-Suite/Doc/Launcher-atlaması), `scripts/msi_cikar.py`-(
fonksiyonel-carve-testi dahil), `scripts/pdfchat_exe.spec`-(console=False;
pathex=src; collect-data customtkinter+tkinterweb; aday-98/99-modülleri
hidden; **PyMuPDF-exclude = F6/F7-duran-karar**, exe-ana-ağacı-AGPL-sız),
`requirements-exe.txt`-(numpy==1.26.4-sabiti+pyinstaller), `pdf-chat.sh
--exe`-(exe_derle; imaj pdf-chat-exe-builder:dev; mount=proje; çıktı
dist/pdfchat_exe/pdf-chat.exe).
**Sınırlar-(dürüst):** tam-requirements-(spacy/blis, onnxruntime, ctranslate2,
tkdnd)-wine-altında-paket-başına-TEST-EDİLMEMİŞTİR → İLK-gerçek-build
kullanıcı-tarafında `./pdf-chat.sh --exe` ile; sorun-paketi-olursa Dockerfile
-log-dizisi-başına-teşhis (pipeline-bileşenleri-her-biri-kanıtlı). OCR-exe
-içi-tesseract-Windows-kurulumu-ayrı-(pytesseract-PATH). NK-SMOKE-(aday-97)
+EXE-SMOKE-(aday-100)-birlikte: araç-zinciri-kanıt-seti-tamamlandı.
**Pin-(test_aday100; 5×3):** Dockerfile/spec/req-exe/sh-pinleri + carve-
fonksiyonel. ruff-✓; bash -n-✓.
**Kullanıcı-log-kanıtı-aday-100:** `./pdf-chat.sh --exe` → imaj-derlemesi-
(ilk-kez ~10-20dk; wine+Python-kurulumu-logları) → '══ EXE hazır:
dist/pdfchat_exe/pdf-chat.exe' satırı.
**Koşum-124-attempt-1 (dürüst-not):** 1F-(test_97_ci_workflow_pini:
.github/workflows-dosyası sandbox-snapshot'ından-DÜŞMÜŞ — nokta-dizin-tuzası;
kaynak=ortam-değil-snapshot) → düzeltme: snapshot-güvenli-İKİ-yer-(scripts/
nuitka-windows-exe.yml + .github yeniden-oluştur; test-artık-scripts-kopyayı-
okur). **Koşum-124b-HEADLESS: 2763P+897S-0F-(226.46s). Koşum-125-TAM-XVFB:
20/20-grup-hata=0.**

## aday-101 — Linux çalıştırılabilir: Nuitka Docker-yolu (--nuitka) (2026-11-17; kullanıcı-sorusu: "linux konteynerde sanal windows makinede exe ve linux makinede çalıştırılabilir dosya oluşturulabilir mi" + ask_user-"--nuitka Docker-yolu (önerilen)"=SEÇİLDİ)
**Cevap-özet-(dürüst):** (a) EXE-Linux-konteynerde-✓-(aday-100-wine-pipeline;
KVM-sız-sandbox'ta QEMU-Windows-VM-yolu-ölçüldü-/dev/kvm-yok+2vCPU+1GB →
TCG-emülasyon-pratik-değil + Windows-lisansı; wine-VM-değil-yeterli-kanıtlı).
(b) Linux-binary-✓-(aday-97-NK-SMOKE) — eksik-tek-halka Docker-sarmalı-bu-
aday-101'de-tamamlandı. **Teslim:** `Dockerfile.nuitka`-(python:3.12-slim + gcc
+patchelf+ccache+tk-libs; yalnız-requirements.txt → **binary-AGPL-sız**
-(F6/F7); nuitka>=2.5,<3; CMD=aynı-NK-SMOKE-flag-seti) + `pdf-chat.sh
--nuitka`-(nuitka_derle; imaj pdf-chat-nuitka-builder:dev; proje-mount;
çıktı dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka; menü 5c) +
scripts/nuitka_derle.sh-(yerel-venv-yolu)-DOKUNULMADI-(iki-giriş-ayrı).
**Sınırlar-(dürüst):** sandbox'ta-docker-yok → birleşik-derleme-İLK-kullanıcı-
tarafında; bileşen-kanıtları: NK-SMOKE-(aday-97: derleme+çalıştırma)+main-
Dockerfile-deseni-(kullanıcı-loglarında-kanıtlı-build-almış). --onefile-
ihtiyacı-olursa Dockerfile-CMD'ye-ek-satır-(aday-97-scripti-deseni).
**Pin-(test_aday101; 3×3):** Dockerfile-pinleri-(gcc/patchelf/tk/AGPL-sız-
kanıt-CMD-flags); shell-yolu-(imaj-adi+çıktı+yol+bash -n); kapsam-ayrımı
(aday-97-yerel-scripti-yanı-duran).
**Kullanıcı-log-kanıtı-aday-101:** `./pdf-chat.sh --nuitka` → imaj-derlemesi
-(ilk-kez ~5-10dk) → '══ Hazır: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-
nuitka ══' satırı; çalıştırma: ./dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-
nuitka (PDFCHAT_DATA_ROOT-ile-veri-dizini).

## aday-102 — pdf-chat.sh tanımsız-fonksiyon yaması (2026-11-18)

**Bulgu (kullanıcı-logu):** `./pdf-chat.sh --nuitka` → `satır 274: ensure_docker: komut yok` (rc=127).
`nuitka_derle` (274) ve `exe_derle` (292) gerçek-yardımcı `check_docker` (satır 56, DOCKER-dizisini-ayarlar)
yerine tanımsız `ensure_docker` çağırıyordu. `bash -n` bu sınıfı YAKALAMAZ (ayrıştırma-hatası değil,
çalışma-zamanı-tanımsız-ad). Kullanıcı-logunda `prepare` zaten geçilmişti → kullanıcıda Docker-daemon
ÇALIŞIYOR (local-teyit).

**Yama:** 2-satır (274+292): `ensure_docker` → `check_docker`. Yeni-regresyon-pini:
`tests/test_aday101.py::test_102_tanimsiz_bare_call_yasagi` — bare-call-tarayıcı (tanımlı-fonksiyon ∪
shell-anahtar ∪ yerleşik-beyaz-listesi; heredoc-atlama `<<'HELP'`; `ensure_docker` yasak; iki-gövdede
`check_docker`-pini). Negatif-teyit: böceğin-geri-yazıldığı-kopyada-tarayıcı `satir 274+292 ensure_docker`
yakaladı ✓.

**Kanıt (sandbox-shim-docker — gerçek-docker-sandbox'ta-YOK; çağrı-zinciri-kanıtı):**
- `--nuitka`: `══ Nuitka-derleme imajı (gcc + nuitka + tk) kuruluyor ══` → `══ Linux çalıştırılabilir
  derleniyor (Nuitka standalone) ══` → SHIM-BUILD: `build -f Dockerfile.nuitka -t pdf-chat-nuitka-builder:dev .`
  → SHIM-RUN: `run --rm -u 1000:1000 -v /home/user/pdf-chat:/proje -w /proje -e HOME=/tmp pdf-chat-nuitka-builder:dev`
  → shim-çıktı-üretmediği-için-dürüst-hata `Nuitka-derlemesi-üretilemedi` rc=1 (beklenen; 127-YOK).
- `--exe`: `══ EXE-derleme imajı (wine + Windows Python) kuruluyor ══` → SHIM-BUILD `-f Dockerfile.exe
  -t pdf-chat-exe-builder:dev .` → SHIM-RUN `... wine C:\Python312\python.exe -m PyInstaller ... scripts/pdfchat_exe.spec`
  → `EXE-üretilemedi` rc=1 (beklenen; 127-YOK).

**Test:** ruff ✓; test_aday101+test_aday100 → **9 passed ×3** (/tmp/q102-1..3).
**.github-tuzak-tekrarı:** `.github/workflows/nuitka-windows-exe.yml` snapshot'tan-YİNE-düştü →
`scripts/nuitka-windows-exe.yml`-kopyasından-recreate (aday-100-dersi; zip-ikisini-de-alır).

**Kullanıcı-sonrası:** zip-yeniden-INDIR (sil+zip-aç-ritüeli) → `./pdf-chat.sh --nuitka`. İlk-koşu:
imaj-build (~gcc+nuitka pip) + derleme-dakikalar-surar; beklenen-son-log
`══ Hazır: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka ══`.

## aday-103 — MANIFEST.sha256 proje-göreli-yol yaması (2026-11-18)

**Bulgu (aday-102-devamı; kullanıcı-kararı (A)):** MANIFEST.sha256 zip-göreli
(`pdf-chat/`-önekli) yollarla yazılıyor ama doğrulayıcı proje-köküyle
çağrılıyor (`paket_dogrula.py "$ROOT"` — test_all ilk-adım; --dogrula).
Eski-zip-çıkarımında empirik: `PAKET BAYAT/EKSİK … +654 sorun daha` (rc=1) —
kullanıcıda --test/--dogrula bütünlük-adımı eskiden beri HEP başarısız
(sessiz-bulgu; aday-102'ye kadar koşulmadı).

**Yama (A):** MANIFEST ÇIPLAK proje-göreli yollarla yeniden üretildi (357
gövde + öz-satırı = 358 satır; alfabetik). Öz-satır kuralı:
`sha256(357-gövde-satırı + '\n')`; doğrulayıcı öz-satırını ATLAR
(`if yol == "MANIFEST.sha256": continue`) — değeri işlevsel-doğrulanmaz,
gövde-hash olarak kayıtlı. **Ritüel-dersi:** manifest, docs/test-dosyaları
FINALLEŞTİKTEN sonra üretilir — ilk koşumda pin bunu canlı yakaladı:
`FAZLA: tests/test_aday103.py` (aday-50-guard'ı beklendiği gibi çalıştı).

**Kanıt:** Workspace'te `Paket-bütünlüğü OK: MANIFEST.sha256` ✓; zip-çıkarımı
üzerinde uçtan-uca ✓ (aşağıda SHA-başlığıyla). Test: ruff ✓;
tests/test_aday103.py (2-pin: çıplak-yol+hash-uyumu; paket_dogrula rc=0)
+ aday-100/101/102-pinleri = **11 passed ×3** (/tmp/q103-1..3).

## aday-104 — --help tüm girişleri listeler (2026-11-18)

**Bulgu (kullanıcı-logu):** `./pdf-chat.sh --help` çıktısında `--exe` ve
`--nuitka` satırları yoktu. aday-100/101'de case-girişleri + etkileşimli
menü (5b/5c) eklenmiş ama yardım-heredoc'una eklenmemişti (aday-102 ile
aynı sınıf: parçalı-ekleme).

**Yama:** help-heredoc'a iki satır (kolon-30 hizalı):
`./pdf-chat.sh --exe    Yalnızca Windows EXE (Docker+wine) derle`
`./pdf-chat.sh --nuitka Yalnızca Linux çalıştırılabilir (Docker+Nuitka) derle`
Regresyon-pini: `tests/test_aday103.py::test_104_help_tum_girisleri_listeler`
— --help'i subprocess ile çalıştırır; 11 case-girişi + menü-5b/5c satırları
parite-pini. ruff ✓; **12 passed ×3** (/tmp/q104-1..3).

## aday-105 — man-sayfaları (2026-11-18)

**Kapsam (kullanıcı-kararı A):** İki gerçek troff sayfası:
`man/pdf-chat.1` (yönetici-betik: 12 komut, menü, betik-ENV'leri,
dosyalar, ritüel-örnekleri) + `man/pdf-chat-nuitka.1` (uygulama: veri
düzeni, uygulama-ENV'leri, örnekler). Her ikisi düz .1 + deterministik
`.1.gz` (`gzip -n -9`) olarak pakete girdi; ikili tutarlılık pini:
`gzip -dcn .1.gz == .1` (kopya-sapması-imkansız).

**Gerçek-temsili-disiplin:** ENV-gerçekleri kaynaktan doğrulandı:
uygulama-veri-leveri `PDFCHAT_DATA_DIR` (~/.config/pdf-chat/data/user),
betik-leveri `PDFCHAT_DATA_ROOT` (~/pdf-chat-data) — İKİSİ AYRI ve
sayfalarda doğru eşlenikleriyle; OCR-DPI-varsayılan 300,
EMBEDDING_IDLE_MINUTES-varsayılan 10, GROQ_TPM_LIMIT 8000, YEREL_SENARYO
varsayılan 1 (aday-99 levi), EMBED_ISLEM varsayılan 'surec'/'yerel'.

**Pinler (tests/test_aday105.py):** yapı (.TH/.SH AD/ÖZET/AÇIKLAMA) +
gzip -t + gz==düz eşliği; **--help↔man paritesi** (aday-104-dersi:
--help'teki her komut man'da; sapma-guard); ENV-gerçekleri-pini (2×12
anahtar + çapraz-bağlar); groff-render koşulda (sandbox'ta groff YOK →
skip; kullanıcıda `man man/pdf-chat.1`). ruff ✓; **15 passed +1 skipped
×3** (/tmp/q105-1..3; skip=groff; parite-pini troff-kaçış-farkında: man.replace("\\-","-"); ilk-denemede-pin-ayrıştırıcısı açıklama-satırını bayrak sanmış → continue-guard).

**Kurulum (kullanıcı):**
cp man/pdf-chat.1.gz man/pdf-chat-nuitka.1.gz ~/.local/share/man/man1/
man pdf-chat ; man pdf-chat-nuitka

## aday-106 — kullanıcı --test bulgularının üç-kök-neden yaması (2026-11-18)

**Kullanıcı-kanıtı (elma@armut, INSTALL_OPTIONAL=1 --test):** 13 failed,
2755 passed, 901 skipped (943s). İlk-gerçek-docker-test-koşumu (sandbox'ta
Docker yok → test_all-docker-yolu asla koşulamadı; --test kullanıcıda İLK
kez çalıştı; MANIFEST-adımı ilk kez OK — aday-103 ✓).

**Kök-neden-1 (9×FileNotFound):** test_mounts yalnız src/tests/scripts/
pdf-chat.sh/Dockerfile/requirements.txt/requirements-optional.txt bağlıyordu;
testlerin okuduğu MANIFEST.sha256, Dockerfile.exe/.nuitka, requirements-exe/
dev.txt, LICENSE, THIRD_PARTY_NOTICES.md, README.md, dogrulama/, man/ imajda
COPY edilmediğinden /app'te YOKTU. Yama: 10 mount eklendi (hepsi ro).
Guard: tests/*.py'deki KOK-okumalarını toplayıp mount-kapsamını sorgulayan
pin (aday-104-parite-dersi genişletmesi).

**Kök-neden-2 (fitz):** test_aday86 sabit dir="/home/user/pytest-tmp"
konteynerde yok → FzErrorSystem. Yama: pytest tmp_path (taşınabilir).
Guard: tests/'te sabit /home/user yasağı (docstring/yorum-farkında;
istisnalar: uploads-dize-fikstürü, TIKTOKEN_CACHE_DIR-değeri — kullanıcı
koşumunda da geçen zararsız dize-kullanımları).

**Kök-neden-3 (2×glif):** src'ye sonradan giren 📋(×2) ve ⌕(×5) —
sandbox'ta DejaVu font YOK → test_ui_glyphs HEP SKIP'ti (kör-nokta; koşum
0F sayaçları bu testleri hiç KAPSAMAMIŞ). Yama: 📋→metin/"Kopyala", ⌕→»
(U+00BB, Latin-1; RISKY-range dışı). Guard aktifleşti: ortam-kur artık
fonts-dejavu-core+fontTools kurar; sandbox'ta GERÇEK koşum: 3 passed +
kapsam-dışı-glif taraması = YOK (gerçek cmap ile doğrulandı).

**Dürüst-notlar:** (a) Koşum-sayacı (2766P+897S) sandbox-skip'leriyle
yanıltıcıydı — glyph-testleri hiç koşmuyordu; kullanıcı-koşumu gerçek-baskı.
(b) && zinciri nedeniyle --appimage/--run kullanıcıda koşmadı (test-fail
sonrası). (c) İlk-yamada-denemelerde pin-ayrıştırıcısı kendi-docstring'ini
ve kendi-istisna-listesini yakaladı → docstring-farkındalık + pin-kendisi-
hariç (2 düzeltme, kanıtla).

**Test:** ruff ✓; aday-106+glyph+86+105+103+101+100 → **38 passed+1
skipped ×3** (manifest-ritüel-sırasıyla; /tmp/q106-1..3).

## aday-107 — Codespaces-bulut-derleme kiti (2026-11-18)

**Tetik (kullanıcı):** "Actions limitli; kota-dolunca-artifact-hata;
codespaces — kendin erişimin varsa tüm-işlemleri-sormadan-yap".
**Erişim-gerçeği:** Arena'da GitHub-connector YOK (list_connector_tools:
unsupported) → repo-push+Codespace-start kullanıcı-tarafında (git push +
2 tık); geri-kalan-her-şey tek-komut. **Teknik-gerçek:** Codespaces Linux
devcontainer → Nuitka+MSVC-Windows hâlâ imkânsız (cross-compile-yok);
BUT aday-100-imajı (debian:bookworm-slim; wine+Win-Python) dind-feature'lu
codespace'te birebir koşar → EXE bulutta, yerel-makine-sıfır-yük. Kota:
personal 120 core-hour+15GB (2026-kaynaklar; [1][2] search-teyitli) —
derleme ≈ 0.7-1 core-hour → kota-gerçekçi (~60-150 derleme/ay), Actions-
kotasından-ileri-değil.

**Kit:** .devcontainer/devcontainer.json (+ scripts/devcontainer.json-parite
kopyası — .github-tuzası-dersi) = ubuntu-24.04-base + docker-in-docker:2 +
postCreate-apt + hostRequirements 8GB/32GB. Test-pinleri: JSON-parse +
dind-feature + kopya-eşliği + README-akış + **dürüstlük-guard**
("Nuitka+MSVC Codespaces'te yok" satırı zorunlu). ruff ✓; hedefli:
aday-107+106+105+103+101+100+glyph → 3×3 (aşağıda).

**aday-107-devam:** aday-106-KOK-scan-guard'ı is-başında: yeni
test_aday107'ın `.devcontainer` okumasını yakaladı → pdf-chat.sh'e
KOŞULLU-mount eklendi (`[[ -d "$ROOT/.devcontainer" ]] && test_mounts+=…
; dizin-yoksa-runtime-güvenli; parite-string'i-guard-uyumlu). Nihai:
aday-107-seti **24 passed+1 skipped ×3** + aday-77/98/99 **28 passed ×3**.
Manifest 368-satır (367-gövde); zip-367-girdi.

## aday-108 — mingw-w64 C/C++ çapraz-derleme adımı (2026-11-18)

**Kullanıcı-kararı:** "mingw-w64 yolunu kullanalım" (aday-107 mesajındaki
teklifin onayı). Kapsam: yalnız YARDIMCI C/C++ araçlar/native-lib'ler
(native/ ağacı); ana-GUI yolları yerinde (--exe aday-100, --nuitka aday-101;
Nuitka/PyInstaller çapraz-derlemediği için mingw onların YERİNE GEÇMEZ).

**Teslim:** Dockerfile.mingw (bookworm-slim + gcc/g++-mingw-w64-x86-64),
scripts/mingw_derle_ic.sh (native/*.c|*.cpp → dist/mingw/<ad>.exe),
pdf-chat.sh --mingw + menü-5d + --help satırı, native/merhaba.c (şablon).

**GERÇEK-kanıtlar (sandbox):** merhaba.c → PE32+ (MZ-imza) → wine-koşumu
RC=0 ('pdf-chat yerel yardimci v1' çıktısı); --mingw shim-docker zinciri
(build -f Dockerfile.mingw -t pdf-chat-mingw-builder:dev; run -u -v /proje).

**GİZLİ-BULGU (menü-case):** menüde 5b/5c echo'ları vardı ama case-dalları
YOKTU (seçim 'Geçersiz seçim' verirdi — aday-102/104 parçalı-ekleme sınıfı).
Yama: 5b/5c/5d case-dalları eklendi; KALICI-PİN: menü-echo↔case-parite
(test_108_menu_case_paritesi — bu sınıf artık gemiden geçemez).

## aday-109 — OpenRouter sağlayıcı (2026-11-18)

**Kullanıcı-istemi:** "ollama artık kullanılamıyorsa onun yerine openrouter
deneyelim". Dürüst-çerçeve: yerel-Ollama hâlâ geçerli yol; OpenRouter EKLENDİ
(kaldırılmadı). OpenRouter = OpenAI-uyumlu ağ geçidi (base_url
https://openrouter.ai/api/v1; ':free' sonekli modeller ücretsiz katman;
'openrouter/free' yönlendiricisi — 2026-11 kaynaklı arama-teyidi).

**Entegrasyon-yüzeyi (14-nokta):** PROVIDERS["openrouter"] (label/model/
placeholder/OPENROUTER_API_KEY-default), CONFIG.OPENROUTER_TIMEOUT_SEC=90,
rate-limit locks+times, call_openrouter (tek-POST; KVKK-kapısı
_dis_aktarim_onayi_iste; _run_qa_request_guard; OpenAI-şekli parse; hata-
gövdesi-mesajı), call_api-dispatch, _call_economic_summary_once-branch
(url/payload/timeout+usage+answer-parse "groq"-şekli ortak), OCR-sayfa/parça
cap-gate'leri (openrouter=varsayılan-8192-cap), _check_models_cloud_key
endpoint (OpenAI-liste-şekli), _check_openrouter_cloud_key + GUI-checkers.

**Kanıtlar:** py_compile ✓; offline-fake-session unit: 200→"TAMAM" parse +
(max_tokens 4096-kelepçe, stream:False, system-msg, Bearer, HTTP-Referer/
X-Title); 401→gövde-mesajı RuntimeError; KVKK-red→istek-GÖNDERİLMEDİ.
Realistic-sınır: gerçek-ağ çağrısı sandbox'ta yapılmadı (anahtar-yok) —
ilk-gerçek-çağrı kullanıcıda; hata-şekilleri OpenAI-uyumlu-gövdeden okunur.

**Test:** ruff ✓; aday-108+109+105+107+106+103 seti (manifest-ritüeli
sonrası) — aşağıda 3×3. man-pdf-chat.1(+gz) --mingw; man-pdf-chat-nuitka.1
OPENROUTER_API_KEY (aday-105-parite-pinleri güncel).

## aday-110 — test_mounts kök-mount'a geçiş (2026-11-18)

**Kullanıcı-kanıtı (2. tam --test koşumu):** 2 failed, 2784 passed, 903
skipped (806s). aday-106 yamaları DOĞRULANDI (13→2; 9×FileNotFound+fitz+
glyph sınıfları yok). Kalan-2 fail = aynı-soyagaci: kalemi-kalem-mount
yetmiyor — bu-sefer manifest'te-olup-hibrit-/app'te-olmayan 9 öge:
legacy/appdir_builder.sh, legacy/build_appimage.sh, legacy/requirements.txt,
legacy/patch_appimage.sh, legacy/pre_build_check.sh, legacy/temiz_oda_proje.sh,
.dockerignore, ruff.toml, .gitignore (paket_dogrula manifest'i TÜM-/app'e
karşılaştırıyor; mount-listesi kapatmadığı-öğeleri EKSİK sayıyor).

**Yama (yapısal):** test_mounts → tek kök-mount `-v "$ROOT:/app:ro" -v
"$DATA_ROOT:/data"`. /app birebir workspace → manifest↔/app-paritesi
tanımsal; kalemi-kalem-whack-a-mole sınıfı KALICI kapandı (aday-106'daki
9+10-mount yamaları bu-yapıya-evrimleşti). Pins güncellendi:
test_106 → kök-mount-parite + eski-kalemsel-mount-yasağı; test_108 native
mount-satırı yerine kök-mount-teyidi. Kullanıcı-dürüst-notu: && zinciri
bu-koşumda da --test'te-kesti → --appimage/--run hâlâ koşulmadı.

**Test:** ruff ✓; aday-106(güncel)+108+109+105+107+103+101+100+glyph →
3×3 (aşağıda); py_compile+py_compile-zip-içi; bash -n ✓.

## aday-111 — test_manager mount-pini kök-mount'a evrim (2026-11-18)

**Kullanıcı-kanıtı (3. tam --test koşumu):** 1 failed, **2785 passed**, 903
skipped (683s). aday-110 yapısal-mount TAM DOĞRULANDI (EKSİK-sınıfı-yok;
tek-fail eski-pin). Kalan-fail:
test_manager::test_docker_test_mounts_all_live_project_files_not_stale_image
— İNTENT'i ("canlı-proje-dosyaları container'a bağlanmalı; bayat-imaj-dosyası
değil") aday-110 kök-mount'la DAHA GÜÇLÜ sağlanıyor; ama ASSERTION eski
kalemsel-listeyi (`src:/app/src:ro`...) sancağlıyordu → kök-mount ile
çelişti. Yama: pin kök-pariteye evrildi (`{project}:/app:ro` cmd'de + eski
listelenen-öğeler kökün-İÇİNDE-exists-teyidi). ruff ✓; 3×3 (aşağıda).

**aday-111-devam (dürüst):** İlk 3× denemede test_manager'da 31-fail
görüldü — KÖK-NEDEN sandbox-artifaktı (kod-değil): _mock_project copytree
her-test-kopyasına scripts/prebuilt/appimagetool-x86_64.AppImage (~19MB)
da kopyalıyor → 33-mock-test ≈ 630M → sandbox-/tmp(tmpfs 992M) ENOSPC
kaskadı. Kullanıcı-makinesinde /tmp disk olduğundan bu HİÇ görünmedi
(kullanıcı-logu: yalnız 1 fail=pin; birebir-tutarlı). Ders kaydı:
tmpfs-sınırlı-sandbox'ta mock-suite'ler disk-basetemp ile koşulmalı
(basetemp=/home/user/…). Temiz-koşum: **test_manager 33 passed ×3**
(disk-basetemp; /home/user/tmpq111-*, koşum-sonrası silindi).

## MILESTONE (2026-11-18, kullanıcı-logu): TAM ZİNCİR YEŞİL — sıfır-hata

**Kullanıcı-Koşumu-4 (elma@armut, INSTALL_OPTIONAL=1; aday-111-zip'i):**
1. `--test` headless: **2786 passed, 903 skipped, 0 FAILED** (719.7s).
2. Xvfb-fazı: **7/7 grup HEP YEŞİL** (156+216+588+777+995+541+406 = 3679
   passed, 11 skipped toplam) — 200-dosya-GUI-suiti birebir koştu.
3. `--appimage`: **İLK GERÇEK ÜRETİM BAŞARILI** — squashfs 498.75MB,
   `dist/pdf-chat-3.12.0-x86_64.AppImage`; paket-içi appimagetool+runtime
   SHA-doğrulamalı; AppImage-import/Zeyrek/BM25-id/başlangıç-kontrolleri OK;
   "Uygulama penceresi, normal yanıt, tkinterweb ve Tk yıkıcı kuyruğu
   testleri OK"; "Oluşturuldu ve duman testleri geçti".
4. Çeviri-paketleri (Argos) data/system/translate'te ağ-KULLANMADAN hazır.
5. `--run` (Docker GUI): uygulama AÇILDI — oturum-geri-yükleme (aday-90j:
   2-PDF/6-mesaj), Tez-426 yüklendi (1273 element/145 sayfa; font-aware
   heading), BM25 build 229.3s, **GERÇEK SORU-CEVAP** ("Önemli noktaları
   listele" → cascade/extract conf=1.00 → Groq-stream finish_reason=stop,
   2882-char render), HTML-viewer (aday-90i mod=cift), temiz-kapanış
   ("PDF Chat sonlandı").

**Yama-zinciri-nihai-teyidi:** aday-102(127)→103(MANIFEST)→104(help)→
106(3-kök)→110(kök-mount)→111(pin-evrim) sınıfları KULLANICI-TARAFINDA
sıfır-artık ile kapandı (2755P→2784P→2785P→**2786P-0F**).

**Bilgi-notları (aksiyon-gerektirmez):**
- AppImage-build başı-ve-sonu-taramasındaki `TclError: no display` traceback'leri
  KÖRÜ-KÖRÜNE tasarım: headless-probe bilerek DISPLAY'siz koşar; Xvfb-probe'da
  "font preload başarılı" + tüm-duman-OK. Kozmetik-gürültü (gelecek-adayda
  probe-çıkışı-sessizleştirilebilir — ölçümsüz-yama-yok).
- Kapanışta "semantic=1 arka-plan-işi-tamamlanamadı": kullanıcı GUI'yi semantic
  indeks (dilim 2/18, 4388-segment) sürerken kapattı → uyarı-doğru; sonraki
  açılışta indeks sürdürülür/yeniden-hazırlanır. Veri-zararı-yok (oturum
  kaydedildi: session=20261118_110544).
- Embedding temposu: 256-vektör/dilim ~100s → 4388-segment ≈ 18 dilim ≈ 30dk
  (tek-yüzde-sezgisel; bir-kerelik-build; cache-sonrası-düşer).

## aday-112 — GUI'ye 4. provider-butonu: "Open" (2026-11-18)

**Kullanıcı-istemi:** "groq ollama ve cohere butonlarının yanına open diye
oluşturabilir misin" (+geçici-OpenRouter-anahtarı-sohbetle-paylaşıldı).

**Yama:** (1) provider-buton-satırı 4-kolonlu (grid_columnconfigure
(0,1,2,3)); (2) `self.btn_open` ("Open"; _switch("openrouter"); pasif-stil
surface2/border — diğer-butonlarla-aynı-dil); (3) `_switch` vurgu-bloğu
3-if-dallarından 4-butonlu-döngüye evrim: aktif=PROVIDERS[p].color/color_h,
pasif=surface2-dim. **Renk-eşdeğerliği ölçüldü:** groq #7C6AF7==C[accent] ✓,
ollama #38D9A9==C[green] ✓, cohere #6366f1==hardcoded ✓, openrouter #f59e0b
(aday-109) ✓ → görsel-davranış-korunur.

**Güvenlik (dürüst-uyarı):** kullanıcı-anahtarı KAYNAĞA YAZILMADI
(test_112_anahtar_hard_code_yasak — placeholder-dışı 'sk-or-v1-2952…'
taraması boş). Anahtar sohbet-loglarına-düştü → openrouter.ai'de REVOKE
edilmesi-önerilir; GUI: Open-butonu → anahtar-alanı (keyring/aday-90t)
veya OPENROUTER_API_KEY-env.

**Test:** ruff ✓; pinler: buton/komut/grid + switch-döngüsü + eski-dalların-
kaldırılması + hard-code-yasağı. py_compile ✓. Gerçek-GUI-instantiation
kullanıcının Xvfb-suiti'nde (200-dosya) otomatik-koşar.

## aday-113 — Dockerfile.nuitka libc6-dev yaması (2026-11-18)

**Kullanıcı-logu (ilk-gerçek --nuitka koşumu):** imaj-build OK (592.6s) →
Nuitka Python-level-compile OK → C-backend (Scons, gcc 12) BAŞARISIZ:
`limits.h:203: fatal error: limits.h: No such file or directory`
(`#include_next <limits.h>`) → scons Error 1/-15-kaskad → rc=1.

**Kök-neden (ölçülmüş):** gcc'nin limits.h'i `#include_next` ile sistemin
gerçek header'ine iner — o header `/usr/include/limits.h` = **libc6-dev**
paketi. Kanıt: sağlıklı-sandbox-ortamında `dpkg -S /usr/include/limits.h →
libc6-dev:amd64` (aday-97 NK-SMOKE bu-yüzden-çalıştı). Bizim imajda eksik:
python:3.12-slim-bookworm getiriyor-DEĞİL + `--no-install-recommends`
gcc'nin libc6-dev-Recommends'ini atlıyor.

**Yama:** Dockerfile.nuitka apt-satırına `libc6-dev` eklendi (+açıklayıcı
yorum); kalan-WARNING'ler (dill-compat/spacy-model/PIL.ImageQt/_bisect/_json
anti-bloat) benign — anti-bloat düşüşleri yalnız hafif-yavaşlama demektir.
Etki-sınırı: Dockerfile.exe (wine/PyInstaller) etkilenmez (0 gcc-referansı;
bootloader-hazır-geliyor); Dockerfile.mingw kendi-header'larıyla tam.

**Pin:** test_aday101 dockerfile-pini 'libc6-dev' assertion'ı eklendi.
ruff ✓; 3×3 (aşağıda). Kullanıcı-sonrası: ritüel → --nuitka (imaj-rebuild
~10dk: apt+pip-katmanları-cache-dışı) → derleme (gcc artık header'lı) →
`══ Hazır: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka ══`.

## aday-113-ek — "kendi yerelinde derleyemiyor musun" → CANLI-ÖLÇÜM (2026-11-18)

**Soru:** sandbox'ta tam-uygulama Nuitka derlemesi mümkün mü? **Cevap-ölçümle: HAYIR.**
Deneme: gerçek-kaynak (src/ kopyası) + nuitka 2.8.10 + --jobs=1 (2vCPU/2GB-sandbox).
Kanıt-zaman-dizisi: Python-level-faz başladı → **t+7dk nuitka RSS=1339MB, available=23MB
(OOM-eşiği)** → sandbox-thrash (loadavg 10.4; echo-komutları-bile-timeout; pkill-komutları
çalışamadı) → OOM-killer müdahalesi → kurtarma (available 1317MB). C-fazına (Scons)
ASLA ulaşılamadı; *.build dizini hiç oluşmadı. İlk-yanlış-başlangıç da kayıtlı: pip-patchelf
PATH'te-değil → 'standalone requires patchelf' (çözüm: export PATH=venv/bin — NK-SMOKE
dersi tekrar-kanıtlandı).
**Sonuç:** Nuitka Python-fazı bile 2GB-RAM'i tüketiyor (C-fazı 4-8GB-ister); tam-derleme
yalnız Docker-pinned-kullanıcı-makinesinde veya CI'da. Tur-sıfırlaması (venv/ccache) ve
30dk-komut-sınırı ayrı-engel. Ölçüm-dersi: mock'ta-değil-gerçek-yükte-RAM-profilinin-ölçülmesi.

## aday-114 — builder-imaj-stampı (kullanıcı-logu-1 kanıt zinciri, 2026-11-18)
**Belirti:** aday-113 yamasından sonra kullanıcının kendi makinesinde `--nuitka`
yine `limits.h:203 fatal error` üretti (gcc 12; `/usr/local/lib/python3.12/
site-packages` = konteyner-içi-yol; `--jobs=4` = `$(nproc)` = imaj CMD).
**Kök-neden (yapısal):** pdf-chat.sh satır 281/299/318 — builder imajı SADECE
`image inspect`-yoksa kuruluyordu. Eski `pdf-chat-nuitka-builder:dev` etiketi
durduğu için aday-113'ün yamalı Dockerfile.nuitka'sı HİÇ imaja girmedi.
Teslim-mesajındaki "Dockerfile değiştiği için imaj rebuild yapacak" varsayımı
YANLIŞTI — script rebuild-ETMİYORDU (dürüst-kayıt).
**Yama:** `builder_imaji <image> <dockerfile> <stamp> <ad>` helper'ı:
Dockerfile-sha256 ile `dist/.builder-stamp/<ad>.sha256` karşılaştırılır;
uyuşmazlık/stamp-yokluk/imaj-yokluk → rebuild; stamp SADECE başarılı
build'den sonra yazılır (yarım-build-tekrar-dener). Üç builder (nuitka,
exe, mingw) tek yapıya alındı — kalem-kalem değil kök-çözüm (aday-110 ruhu).
Ana imaj pdf-chat:dev kapsam-dışı: rebuild'i explicit `--build`/`--all`
ritüelidir; prepare-guardına dokunulmadı (karar-dokümante).
**Ek-ölçüm-dersleri (bu-tur):** (1) `/tmp` tmpfs = RAM (992MB): pytest
basetemp'i /tmp'ye alınca GUI-grup verisiyle tmpfs doldu → OOM-kill (RC=137)
+ Errno-28 diske-yazma-hataları — 3F'nin tamamı bu artefakt, pin-değil.
Basetemp diskte (/home/user/pytest-tmp) ritüele-geri-döndü. (2) bm25-entrypoint
testi subprocess-PYTHONPATH=src şartı — env'siz-koşumda-yalnız-o-fail
(teyit: tekil-koşum PYTHONPATH=src'siz-fail, ritüel-env'si-ile-beklenen-OK).
**Pinler:** tests/test_aday114.py — 3 pin: helper-kosem-stamp-sırası; üç-
builder-helper-kullanır+çıplak-guard-gitti; stamp-dist-altında-3-çağrı.

## aday-115 — Varlık-politikası: derleme-zamanı hazırlığı + çalışma-zamanı kontrolü (2026-11-18)
**Kullanıcı-direktifi:** "Yerelde çalışırken eksikliği fark edilen şeyler derleme
zamanında hazır olmalı; çalışma zamanında ise varlığı kontrol edilebilmeli."
**İlkenin iki katmanı ve mevcut-kanıt:**
- Katman-A (statik/varietà-vendor): zeyrek_combined (src/zeyrek_combined.py; 7.3k
satır) + src/resources/tr + ZEYREK_LICENSE.txt → derlemeye girer. Kanıt: backend-
zinciri pdf_chat_app_v44.py:623-634 (vendor→pip→fallback); #7287 "avoids
downloading NLTK punkt_tab" — vendor bilinçli-offline. Zeyrek indirme-YOK.
- Katman-B (ağ-teminli model-verisi): NLTK punkt_tab/stopwords (#2579-2580),
spacy xx_sent_ud_sm (#2587), fastembed-ONNX (#2608) → _run_model_check (#2569)
ile ilk-kullanımda varlık-kontrolü; AUTO_DOWNLOAD=1 → ~/pdf-chat-data indirimi;
değilse açık-uyarı + YEREL_SENARYO. pdfchat_models.py NLTK_DATA yönetimi.
- Katman-C (bulgu-akışı): binary-eksik bulguları = hazırlık-hatası; çözüm
vendor/include — çalışma-zamanı-ağ-düşürme değil.
**Kural-kararı:** model-verileri bilinçli-olarak binary'ye GÖMÜLMEZ (aday-77
data-klasörü mimarisi; dist'i şişirmemek) — kullanıcı-cümlesindeki "derleme
zamanında hazır olmalı" statik-varlıklar için; model-verisi için "çalışma
zamanında varlığı kontrol edilebilmeli" yarımı uygulanır. İhtilaf halinde
kullanıcı-revizyonu beklenir.
**Pinler:** tests/test_aday115.py — 3 pin: README-kural-kayıdı; statik-varlık
(vendor+resources+backend-zinciri); model-check akışı (spacy+models+AUTO_DOWNLOAD
+YEREL_SENARYO).

## aday-116 — Nuitka dist-adı gerçeği + rename-dansı (2026-11-19)
**Olay:** Codespace-derlemesi BAŞARILI → release linux-nuitka-2026-11-19
 yayınlendi (dist ~tam: tk/tcl/numpy/scipy/PIL/spacy/onnxruntime/ctranslate2/
customtkinter/tkinterweb/pypdfium2/tokenizers/libpython3.12.so.1.0). Ancak
scriptin beklediği pdf-chat-nuitka.dist yolu oluşmuyordu: Nuitka dist-
klasörünü ana-modül-adından üretir (pdf_chat_app_v44.dist) — aday-101
kontrolü latent-hata (ilk başarıda ilk kez vurdu). Codespace-seansında
(Copilot) iki düzeltme repoya girdi: CMD rename-dansı + script -x kontrolü.
**Fold:** workspace birebir uyarlandı (Dockerfile.nuitka:30 CMD; pdf-chat.sh
nuitka_derle: local exe + [[ -x "$exe" ]]); test_aday101 yol-string pini
geçerli-kaldı. "İkinci derleme" = Dockerfile-değişikliği → aday-114 stamp-
uyuşmazlığı → tek-rebuild (normal; hesapta ikinci-ürün yok — tek dist).
**Pinler:** tests/test_aday116.py — 3 pin (CMD-rename+aday113-apt; script
-x+eski-f-gitti+aday114-stamp-duruyor; aday101-yol-string-uyumu).
**Sürüyorum-bulgu:** binary kullanıcı-makinesinde SIGABRT ("İptal edildi,
çekirdek döküldü") — diagnostik-blok (nk.log RC dmesg ldd ls-resources)
kullanıcıdan bekleniyor; resources/ klasörünün dist'te-YOK-oluşu hipotez-1
(aday-115 Katman-A tarzı include-data-dirsı --include-data-dir adayı).

## aday-117 — binary başlangıç-bulgu yaması (log-kanıt zinciri, 2026-11-19)
**Kanıt-P3 (docker python:3.12-slim-bookworm, kullanıcı koşumu):** binary
init-kuşağını AŞTI: yerel-ocr-dizini, fitz-uyum (aday-91 F6), 5+5 processor,
diskcache/bm25s patch, CTk-polygon ✓; sonra #629'da zeyrek-eksiği:
FileNotFoundError '/d/zeyrek/resources/tr/phonetics/turkish-letter-names.txt'
(zeyrek_combined import-edilemedi → pip-zeyrek yüklendi ama resources dist'te
YOK). Hipotez-1 düzeltmesi: host-simetomdan erken-DÜŞÜRÜLMÜŞTÜ; kanıtla
DOĞRULANDI. **Kanıt-P3-strip:** mistune/pygments/huggingface_hub 'yok'
uyarıları — pip'li-yerde-vardi-binary-de-yok (aday-115 Madde-3); hub-eksikliği
FastEmbed/semantic-search devre-dışı bırakıyordu.
**Yama (CMD):** --include-module=zeyrek_combined + --include-data-dir=
src/resources=resources + --include-package-data=zeyrek + --include-package=
mistune,pygments,huggingface_hub. Regresyon-guardları: aday-113 apt + aday-116
rename + aday-114 stamp pinleri duruyor (test_aday117.py 3 pin).
**AÇIK-BULGU (host Debian 13/trixie SIGABRT):** pre-Python, sessiz (gdb:
libpython-framesiz bt; strace: locale-sonrası tgkill, stderr-mesaj-yok);
bookworm'da YOK → glibc-2.41-yönü. Problar (kullanıcıya): ldd --version;
GLIBC_TUNABLES=glibc.pthread.rseq=0 ./pdf-chat-nuitka; P4: debian:trixie
konteynerinde repro-koşumu. Bu bulgu aday-117 KAPSAMINDA DEĞİL — ayrı
soruşturma; ölçümsüz-yama-yasak kuralı işler.

## aday-118 — host-SIGABRT hükmü: non-ASCII exe-yolu (A/B kanıtı, 2026-11-19)
**Hüküm (P5 kesin-A/B):** binary SAĞLIKLI; pre-Python SIGABRT yalnız
non-ASCII-yolda. Kanıt-matrisi: /tmp/nkdist (ASCII) → bootstrap-GEÇTİ, init
tamam, beklenen eski-dist zeyrek-hatası RC=1; İndirilenler-yolu (İ) → abort
RC=134; env -i (P6) → abort (env-elendi); LC_ALL=C (P7) → abort (locale-elendi);
rseq-tunable → abort (elendi); trixie-konteyner → HAYATTA (kernel-elendi);
P9: konteyner glibc = 2.41-12+deb13u4 = host BİREBİR (glibc-elendi).
**Kök-neden:** Nuitka 2.8.10 standalone pre-Python bootstrap × non-ASCII
exe-yolu → mesajsız SIGABRT. Mekanizma-satırı bilinmiyor (upstream-rapor-
adayı); bizim hüküm A/B ile kesin. Ders: simptom-sıralaması tuzağı —
host-simetomu (SIGABRT) ilk bakışta zeyrek-bulgunun üstünü örterek yanlış
hipotez-döngüsü üretti; P3 konteyner-traceback ikisini AYIRDI.
**Kural (kullanıcı-çözümü):** Nuitka dist YALNIZ ASCII yolda çalıştırılmalı
(örn. ~/pdfchat-bin/). İndirilenler/masaüstü TR-klasör-adları tuzak.
**Kapanmayan-track:** aday-117 rebuild (6-flag) Codespace'te bekliyor —
zeyrek/mistune/pygments/huggingface_hub eksiği yeni dist'te bitecek.

## aday-118-ek — harici "Hata Analizi Raporu" deneği (2026-11-19)
**Girdi:** kullanıcı harici-AI-raporu (17 madde) sundu; soru: "gerçek mi sahte mi".
**Metod:** her-iddia gerçek-kaynakta satır-kanıtıyla yoklandı.
**Verdict:** Kritik-tez SAHTE: (1) ExceptionManager "tanımsız" — GERÇEĞİ:
pdfchat_errors.py:88'de class; v44:4985'te from-import (aday-81 taşınma).
(10) BM25PageIndex/SemanticIndex/TURKISH_SUFFIXES/MIN_*/ZEYREK_RETRY hepsi
tanımlı (3026/3511-3513/9830/10129/10426). (11) ensure_data_structure çağrısı
2688 > _SYSTEM_CONFIG_DIR 1973 → forward-ref-yok. Raporun kendisi "dosya
truncate" itirafı — bu-üç-sahte = truncation-artifact.
**GERÇEK-latent bulgular (satır-kanitli):** (2) _get_app_data_dir env-dalı
try'sız makedirs (471-475; PDFCHAT_DATA_DIR-yazılamaz → import-crash);
(6) except PermissionError dar (489; FileExistsError-kaçar); (7) APPDATA/XDG
boş-string (477/481; get-default-örüntüsü); (8) ConfigManager.get `default or
""` (2178; falsy-default tip-yıkımı); (9) _to_absolute_path resolve try'sız
(546/554); (13) PDFCHAT_AUTO_DOWNLOAD `!= "0"` ×3 (2578/2611/2622) vs
ConfigManager zengin-boole-parse (2184) — tutarsızlık; (5) ConfigManager.save
tmp-leak (mkstemp+replace, finally-yok; save_index_to_disk finally'li-karşıt);
(4) _serialize_index semantic-dalı SEMANTIC-guard'sız np-kullanımı (~1480;
deserialize 1583-guard'lı-karşıt); (14) faulthandler'da logging.warning
(1887; log:72 mevcutken); (15) _SYSTEM_FASTEMBED_DIR yorum-satırı bayat
(~1144→gerçek 1972-1978); (16) bm25-serialize double-dumps (1472-1476).
**KISMEN:** (1-alt) set_index_cache_dir çağrısı 1403, ExceptionManager-import
4981'den ÖNCE + except-dalı handle-çağırıyor (1397) → index_cache-makedirs-
OSError yolunda import-time NameError GERÇEK-latent (dar); (3) _ensure_lock
korumasız-mutasyon kod-birebir (1202-1206) ama tüm acquire-çağrıları statik-
literal (history×27/pdf×63/send×5) → pratik-tetiklenmez; (12) get_stem
kilitsiz-cache-okuma (901) — CPython-atomik, yalnız-fazla-recompute.
**Dolaylı-güçlü-kanıt:** 2807P+899S+GUI-grup-koşuları+gerçek-oturumlar →
"her-hata-yolunda-NameError/açılış-çökmesi" tezi pratikte-meydana-gelmiyor.
**Ders:** uzun-dosya-analizinde-truncate = sahte-kritik-bulguların-başlıca-
kaynağı; "Doğrulayın" diyen-rapor kendi-şüphesini-doğru-işaretlemiş.
**Karar:** aday-119-adayları = gerçek-latent-listesi (öncelik: 2→6→7→9→8→5→
13→4→1-alt); kullanıcı-onayı-bekliyor (bulgu-onaysız-yamalanmaz).

## aday-119 — 9 gerçek-latent savunma-derinliği yaması (kullanıcı-onayı "devam et", 2026-11-19)
Kaynak: aday-118-ek verdicti (harici raporun satır-kanitlı maddeleri). Uygulama:
[2] _get_app_data_dir env-dalı try/except OSError + log-warning + platform-dalına
düş; [6] except PermissionError → except OSError (FileExistsError dahil);
[7] APPDATA/XDG boş-string → or-default; [9] _guvenli_resolve helper —
resolve OSError/RuntimeError'da fail-closed ValueError (iki-denetim-sitesi);
[8] ConfigManager.get tip-inferansı `default if default is not None else ""`;
[5] ConfigManager.save finally-tmp-temizliği (UnboundLocalError-güvenli;
save_index_to_disk paritesi); [13] PDFCHAT_AUTO_DOWNLOAD ×3 → _env_bool
(ConfigManager-uzlaşımlı boole-kümesi; helper log'dan-hemen-sonra modül-başı);
[4] _serialize_index semantic-dalı SEMANTIC_SEARCH_AVAILABLE guard
(ValueError; deserialize-paritesi); [1-alt] set_index_cache_dir except-dalı
local-import (import-time NameError biter; log.error düşüşü). Kapsam-kararı:
pdfchat_models.py:190 aynı-`== '0'`-örüntüsü BU-yamada-değil (farklı-modül/
farklı-semantik; ayrı-aday-gerektirirse-onay-alınır).
Pinler: tests/test_aday119.py — 6 pin (env-dalı+genis-OSError+boş-string;
fail-closed-resolve; config-tipi+save-finally; AUTO_DOWNLOAD×3+uzlaşım-kümesi;
semantic-guard-np-öncesi; set_index_cache_dir-local-import). Pin-dersi (yeni):
blok()-regex imza-tipine-kırılgan (`) -> str:`); çözüm satır-yürüyüşü +
`def `-önekli-çağrı — bundan-sonra blok-pini hep-böyle.
py_compile ✓. Koşum: ×3-TAM bekleniyor (ayrı-log).

## aday-119-final + aday-118-upstream-doğrulama (2026-11-19)
**aday-119 koşum-sonucu (final):** 2813P+899S+0F ×3 (206/213/200s); py_compile ✓;
zip 379 girdi 17.201.300B SHA c4a6e541…2a420 → Drive 13q_HHLr5pfPOns-mV2wGg4n1n-
VMwViq5 (public; curl-SHA ✓). Meç-duvar-dersleri: aday66/83 hijye-guard'ı yeni
except-pass'a gerekçe-yorumu dayattı (haklı) + aday-54 pini _guvenli_resolve
dizilimiyle evrildi (pin-yamayla-BİRLİKTE kuralının 2. örneği — 1.: aday-113).
**aday-118 upstream-DOĞRULAMA:** web-taraması → Nuitka/Nuitka issue #3825
("Locale issues with paths containing surrogates / Aborted caused by
--standalone"): non-ASCII-yol pre-Python SIGABRT, ASCII-yol sağlıklı, onefile
etkilenmiyor — bizim A/B-matrisiyle BİREBİR. Yeni-rapor-YOK; bağımsız-
doğrulama-yorumu-taslağı: dogrulama/nuitka-3825-yorum-taslagi.md (İngilizce;
gönderim-kararı kullanıcıda; hiçbir hesap-anahtar-yol-bilgisi yok).
**Ek-kanıt-taslağa:** LC_ALL=C kurtarmıyor (locale-forcing-workaround-şüphesi),
rseq-tunablesiz, glibc-patch-aynı-konteyner-sağ → runtime-context teyidi.

## aday-120a — bellek-baskısı izleyicisi + GGUF dosya-guardları (2026-11-19)
Kaynak: harici bellek-analiz raporu (aday-118-ek-metodunda birebir-doğrulandı:
"olanlar" 6/6 ✓ — semantic idle-unload 18858/18881+10dk/3360, float16 1667+
10069 nokta-atışı, widget-tavan 30×3, zeyrek-cache 2000, diskcache 2**30,
EMBEDDING-env 3359-3361; "tüketenler" 4/4 kod-uyumlu; diff-anchorları gerçek;
memory_watch/malloc_trim önceden-YOK → duplikat-değil). Kullanıcı-onayı:
"GGUF modeli dosya konumunda yoksa ısıtmaya gerek kalmaz" → 120a-uygulandı.
**Yama:** [imports] gc; [helper×3] _memory_watch_settings
(PDFCHAT_MEMORY_LOW_MB=512/0=kapalı; PDFCHAT_MEMORY_WATCH_SEC=30; 5..600
clamp) + _available_memory_mb (psutil→/proc/meminfo→cgroup-v2 min) +
_release_native_memory (gc.collect+malloc_trim; RSS görünür-düşüşü);
[pompa-site] _start_memory_watch bağlandı; [_unload] if-released→native-iade;
[_start/_tick] eşik-altında unload+trim, reschedule, _shutting_down+TclError
guard; [GGUF-guard ×2] spawn-öncesi is_file (kullanıcı-kuralı) +
_warmup_preprocessor iç-guard (log.info) + merged warmup is_file (log.debug).
**Kapsam-dışı (120b):** pasif-belge-indeks-bırakma (self.pdfs lifecycle) —
en-büyük-kazanç ama tasarım+ölçüm-turunda; .npy-mmap, GGUF-idle-unload,
mem_limit-docker — ayrı-adaylar. Ölçüm-notu (analist-önerisi): VmRSS-log
açılış/build/boşaltma-sonrası — sonraki-koşumda-dikkat.
**Pinler:** tests/test_aday120.py — 5 pin (helper'lar+clamp+cgroup-v2;
watch-metotları+pompa-bağlantı; unload-native-iade; GGUF-guard×2 [kullanıcı-
kuralı]; gc-import+üç-gerekçe-yorumu). Pin-dersleri (yeni): blok()-regex
`^\s*` satırlar-arası-geçer → `^[ \t]*` ŞART; isim-içi-boşluk
SyntaxError-yakalanmaz-collect-no-tests-rtable.
py_compile ✓ (iki-dosya). Koşum: ×3 bekleniyor.
**aday-120a koşum-sonucu (final):** KO1 2818P+899S ✓, KO2 İLK-DENEME 1F
(test_manager::run_gui_cleans_xauth — load-flake; my-yama --run-yoluna
dokunmuyor; skip-sayıları 899/900/901 çevre-bağımlı zaten-oynuyor; tekilde
SKIP) → KO2b 2816P+901S ✓, KO3 2816P+901S ✓ → ×3-sıfır-hata sağlandı.
MANIFEST 381; validator çift-rc=0.

## aday-117-kısıt — Codespace-rebuild KAPANDI (kullanıcı-bildirimi, 2026-11-19)
"Codespace-rebuild MALESEF OLMUYOR, KISIT VAR" (neden-kullanıcı-tarafında;
kotu/erişim-detayı-paylaşılmadı — sorgulanmadı). Sonuç: yeni-Nuitka-binary
track'inde canlı-yol = **kullanıcı-Docker-native** (aday-113 libc6-dev +
aday-114 stamp + aday-116 rename + aday-117 6-flag ile Dockerfile.nuitka
tam-durumda; senin-makine ritüeli: rm -rf ~/pdf-chat + zip-aç +
./pdf-chat.sh --nuitka → imaj otomatik-rebuild ~10dk → C-fazı). Codespaces
önerisi yerine geçmez; public-repo Actions-yolu (16GB-runner) İSTENİRSE
ayrı-onay (mevcut "Actions-limitli" kararı-duran). ASCII-yol-kuralı
(~/pdfchat-bin) Docker-yolunda da-geçerli.

## aday-120b-Aşama-1 — ölçüm-SONUÇ (2026-11-19)
Bench (scripts/bm25_bench.py; gerçek-tez-PDF 130 sayfa/499.389-karakter/1795-
paragraf; bm25s; lemma-süre-dışı=1769ms): 19434/20071/20007 ms → **ort=19837
ms, med=20007, min-max=19434-20071 (n=3; %3-spread=stabil).** Harici-raporun
"rebuild ~50 ms" iddiası ~400×-yanlış (belge-bağımlı). Tasarım-katılaşma:
bırakma-SADECE-disk-imzası-doğrulanmışsa; restore-ASLA-senkron-rebuild
(asenkron+progress); YENİ-adım: disk-load-ms-bench (round-trip). Detay:
aday-120b-pasif-indeks-tasarimi.md Aşama-1-SONUÇ bölümü. VmRSS-hattı:
_vmrss_mb + PDFCHAT_MEMORY_DEBUG=1 ×3-gate (tick/release/unload) eklendi;
py_compile ✓.

## aday-120b-Aşama-1-FINAL — disk-load bench → B-yolu kilitlendi (2026-11-19)
save 538.5 ms (1.84 MB pkl) → load ×3: 587.5/585.6/614.1 → **ort=595.7 ms
(HIT×3, ready=True)**; rebuild 19.876 ms → **restore/rebuild=33×**.
120b-kararı: pasif-BM25-bırakma (disk-imzası-KATI + asenkron-restore)
kabul-büyüklükte; mismatch-yolu-yama-ile-LOUD-loglanacak (bench-artifact
dersi: lazy-global-lemma + sessiz-None→miss). Detay: aday-120b tasarım-
belgesi FINAL bölümü.
**aday-120b-FINAL koşum:** KO1 2821P+899S ✓, KO2 2821P+899S ✓, KO3-ilk
1F (aynı-bilinen-load-flake: test_manager::run_gui_cleans_xauth; KO1/KO2-
geçti, tekilde-skip) → KO3b 2819P+901S ✓ → ×3-sıfır-hata. MANIFEST 384.

## aday-120b-Aşama-2 — yama-B uygulandı (2026-11-19)
7-siteli-patch: cache-gate-func + `_release_passive_indexes` (erteley-kuralı,
in-flight-guard, bound-4'lü-pop, loglu) + switch-hook (hedef=old_active;
pasif-geri-aktifleşme `not newly_loaded`-korulu) + tick-LRU ('dusuk-ram') +
guard-yaşam-döngüsü (True@start; False@cache-arm+finally) + LOUD-rebuild-log
+ 2×docstring-50ms→0.6s. py_compile ✓. Detay: aday-120b tasarım-belgesi
Aşama-2 bölümü.
**aday-120b-Aşama-2 koşum:** KO1/KO2/KO3 = 2822P+901S+0F ×3 (koşum
154-156). Pin-dersleri: (5) edit_file-ek-test-fonksiyon-sarkması → eski-
asserts-yeni-fonksiyona-bulaştı (duz-bleed; ayrı-düzeltildi); (6) aday-87a
ensure-pini rindex-kilit-ardı-kırıldı → pin-evrimi-4 (kayıttan-geriye
rindex + hook-kilidi-ensure'den-önce-kapanır-sıra-pini).

## aday-120b-Aşama-3 — harici-analist-düzeltmeleri uygulandı (2026-11-19)
Harici-inceleme: 9-GERÇEK/2-YANLIŞ/1-karışık (sha-yaş-kanıtıyla). Uygulanan:
imza-kapısı (`_bm25_disk_identity_ok`; ölü-glob-silindi) + TOCTOU-güvenli-
bırakıcı + LOUD-7-log-site + bench `--disk`-rejimi (+tp.close+yol-adayları) +
doc-durum-satırı + GUI-grup-xvfb-koşumu. Bench-`--disk`-smoke (tez-PDF, n=2): kaydetme 543.7 ms, yükleme 589.3/625.0 → ort=607.1 ms (inline-A1-ölçümü 595.7 ile-tutarlı — kanıt-artık-betikten-tekrar-üretilebilir). Atlandı (zaten-var): merged-warmup-
guard (5189; 120a'dan-beri — inceleyici-bayat-kopyaya-baktı). Yanlış-hükümler:
get_text_bounded-TypeError (tüm-argümanlar-default) + "test-kanıtı-yok"
(ağaçta-6-pin + dis-rapor-2822P-×3 kayıtlı). Açık-aday: genel-guard +
semantik-bırakma (bayrak-envanteri-önce).
**aday-120b-Aşama-3 koşum:** KO1/KO2/KO3 headless = 2823P+901S+0F ×3 (koşum
160-162). **GUI-grup-xvfb (xvfb_tum.sh, Xvfb :99, 10'arlık): 21-grup-TAM,
3717P+7S, hata=0** (koşum-163; Aşama-2'nin-eksik-kabulü-tamamlandı).
Bench-`--disk`-smoke: 543.7 ms-kaydetme; 589.3/625.0 → ort=607.1 ms (A1-
inline-595.7-ile-tutarlı). Pin-durumu: test_aday120b=7-fonksiyon (evrimi-5:
bench-yapısı; evrimi-6: yardımcılar-imza-kapısı+TOCTOU; yeni-aşama3-pin).

## aday-120b-Aşama-4 — in-flight envanteri: genel-guard kapatıldı (2026-11-19)
Harici-inceleyici-envanteri-doğrulandı (sayı-düzeltmesi): gerçek-alan-erişimli
**15**-fonksiyon (AST; inceleyici-14-demişti — `_build_semantic_index`-okuma-
hit'i-atlanmış; topoloji-aynı). Okuyucular-kilit-altı-snapshot + refcount-
güvenli; degrade-şeffaf (7887); kurucu-tek (16704/16746, token+flag);
silici-tek (bırakıcı, çifte-doğrulama); çeviri/embedding-işçileri-dokunmaz →
**ek-guard-GEREKMEZ — aday-KAPATILDI.** Bench-kanıt: --disk-smoke Aşama-3'te
koşuldu (543.7/589.3/625.0 → ort 607.1; inline-595.7'ye-+%1.9 → ±%20-kriteri-
KARŞI); güncel-bench-kullanıcıya-sunuldu. Kalan-tek-aday: semantik-bırakma
(plan Aşama-4-bölümünde).

## aday-120b-Aşama-5 — semantik-bırakma ölçümü: aday-DÜŞÜK-DEĞERLİ (2026-11-19)
Envanter: 8-fonksiyon (tek-yazıcı _build_semantic_index/nested-install;
keepalive+scheduler entegre). Mimari: embedding-AYRI-PROSES (embed_islem pid) —
model-RAM-çocukta (120a-idiyor), vektörler-parent'ta. Ölçüm: gerçek-build
3×OOM-Kill (1982MB-cgroup; çocuk-arena-spike); inference-siz-sentetik-restore
HIT×3 = 3075/392/374 ms (soğuk-ilk-çocuk-spawn ~3s / sıcak ~0.4s);
tam-tez-matematik ≈ 4-5 MB/belge-marginal (fp16+FAISS; chunks-paylaşımlı).
HÜKÜM: kazanç-4-5MB vs restore-çocuk-spawn-düşük-RAM-ÇELİŞKİSİ → kapatma-
önerisi; istisna: kullanıcı-makinesi-tam-ölçüm-turu-istenirse (ölçümsüz-yama-
yok geçerli).

## aday-120b kanıt-paketi — harici-doğrulama-talebi karşılandı (2026-11-19)
İnceleyici: kod-7-madde-✓; istekler (koşum-logları + güncel-bench + Drive-zip)
KARŞILANDI: dogrulama/loglar/ 33-dosya (a3R×3 + A2×3 + xvfb-21 + sem-4 +
envanter + bench-smoke). Sayı-eleştirisi (15-vs-13/8/16): METODOLOJİ-FARKI —
scripts/envanter_tara.py (metodoloji-A: 15/8/birleşim-17; kesişim-6) +
etiketli-belge; sonuç-tüm-metodolojilerde-aynı (ek-guard-gereksiz). Atıf:
pdfchat_embed_islem.py:114 (logger-adı pdfchat.embed_islem:37). Bench-yeni-
smoke 593.2 ms (bant 593-607, ±%2.4). src-dokunulmadı → koşum-ritüeli-
atlandı (son-kanıt-duran); araç-py_compile+koşum-rc=0.

## aday-121 — DIŞ-ANALİZ-13 yamaları (2026-11-19; statik-tarama-düzeltmeleri)
Harici-inceleyici-taraması hükümü: 25.686-satır/1.228MB ✓; bulgular-dogrulandi:
**#1** finish_reason-korumasız-global = GERÇEK-risk (frekans-kanıtsız → düşük-
orta) → **Yama-1 thread-local** (pivotal-varsayım-kanıtlandı: encloser-haritası —
8×set parser/stream-func'larda; clear-19491+pop-19690-ikisi-_worker_streaming
(api_worker); provider-calls-19769/19782/19794-senkron; gizli-okuma-thread-yok
[2-Thread-site: ThreadTracker+key-check]) → 85a-temizlik-güçlenir; **#2**
SemanticIndex-çift-tanım = yanlış-alarm (9998-if/else); **#3** "pypdfium2-
yanlış-paket-adı" = SAHTE-POZİTİF → Yama-2-RED (aday-91 F1/F6: fitz→pypdfium2-
shim-tasarımı; PyMuPDF-AGPL-çıkışı; test_aday91:779-pini) — negatif-pin;
**#4** handler-sabit-INFO = GERÇEK → Yama-3 (_log_level-senkron);
**#5** sessiz-fallback = GERÇEK → Yama-4 (log.warning; aday-66-ruhu);
**#6-8** düşük-kozmetik-dogrulandi (pathsep-36; is-True-12647; Thread-daemon ✓);
**#7** 78-sessiz-except = bilinçli-prob-örüntüsü. Yama-5-uygulanmadı (iki-taraf-
katılı). test_aday121.py-4-pin; 90o-sayaç-pini-sağ; py_compile ✓.
**aday-121 pin-dersleri (7-8):** (7) hedefli-koşumda var-olmayan dosya adı
(test_aday85a.py) → "no tests ran" sessiz; gerçek ad = test_aday85.py —
pin-evrimi-ÖNCE-dosya-adı-teyit; (8) aday-85a holder-pinleri (2) +
aday-119 'except OSError:'-pin-evrimi (as-e) — 6.-örnek.
**aday-121 koşum:** KO1-ilk 1F (bilinen-load-flake: test_manager-xauth; hedefli
41-pin-koşumu-temiz) → KO1/KO2/KO3 = 2827P+901S+0F ×3 (koşum 168-170; sayaç
eski-turn-64'ü-de-içerir). Pin-dosyası: test_aday121.py-4-fonksiyon.

## aday-121 kullanıcı-makinesi doğrulaması (2026-11-24; KULLANICI-KOŞUMU K-1)
Ortam: elma@armut, INSTALL_OPTIONAL=1 ./pdf-chat.sh --test --appimage --run
(zincir-koşumu). Zip = aday-121 paketi (MANIFEST-doğrulama kullanıcı-dizininde
OK → birebir-senkron). **SONUÇ: SIFIR-HATA tüm-kanallarda.**
- Headless: 2825P+903S+0F (531.30 s) — sandbox-2827P+901S'e-göre -2P/+2S =
  çevre-bağımlı-skip-deltası (bilinen; hata-yok).
- Xvfb-TAM: 8-grup (29'ar; 210-dosya): 133+184+467+452+1315+635+438+94 =
  **3718P+10S+0F** (sandbox-3717P+7S'e-göre ±çevre-deltası); 1-warning
  (fastembed mean-pooling-deprecation — upstream-bilinen, benign).
- AppImage: build-7 (pdf-chat-3.12.0-7.AppImage) → duman-testleri-GEÇTİ
  (import+Zeyrek+BM25-önbellek-kimliği+yedek-motor-idf; GUI-pencere+tkinterweb
  +Tk-yıkıcı-kuyruk OK ×2: build-dir + extracted). Argos-paketleri-offline-hazır.
- Docker --run: Startup-regression-guard **4/4**; oturum-geri-yükleme 3-PDF +
  12-mesaj; 3-gerçek-sorgu (OpenRouter; non-stream-yolu) tam-döngü.
- Bilinen-sessiz-izler yalnız: llama-cpp-optional + headless-tk-probe-traceback
  (harness-beklenen-boundary; app-devam-ediyor).
**aday-120b CANLI-kanıtı (kullanıcı-makinesi, Docker-oturumu):**
- 17083: "pasif belge yeniden aktif — indeks arka planda geri yüklenecek:
  Biat Ayrımı İşlenmiş Tez 426.pdf" → **switch-geri-aktifleşme-kanıtı**
- 1865: "bm25 indeks cache HIT (2680.4 ms)" (2456-paragraf) → **disk-restore-
  canlı** (sandbox-0.6 s/1795-parça; kullanıcı-diski+daha-büyük-belge → 2.7 s
  — hâlâ-20 s-rebuild'in-~%13'ü); 2.-belge (Tez428): HIT 2421.1 ms
- 19186: "pasif BM25 indeksi bırakıldı (gecis): Biat Ayrımı İşlenmiş Tez
  426.pdf — disk-restore ~0.6 s" → **switch-bırakma-kanıtı** (0-ERTELENDİ —
  cache'ler-mevcuttu; kural-uyumlu)
- embed_islem:**114** + "Embedding süreci hazır (pid=36)" → **AYRI-PROSES-
  mimarisi-CANLI-teyit** (Aşama-5-atıf-satır-numarası-da-canlı-doğrulandı);
  semantic-HIT 7594.1 ms (soğuk-ilk=çocuk-spawn; Aşama-5-ölçümüyle-tutarlı)
→ aday-120b-Aşama-2/3-yaması + aday-121-yamaları **canlı-doğrulandı**;
  Aşama-5-mimari-bulgusu-kullanıcı-makinesinde-teyitli.

## aday-122 — birleşim-senkronu: DIŞ-ANALİZ-14 düzeltmeleri (2026-11-25)
Harici-analizin-bulguları-DOĞRULANDI (hash-üretim-testi: analist-sha'ları
BİZİM-agaçtan-birebir-üretildi: pre-121-base + exc_info = 2123611a…d83b091 ✓;
+numpy+dummy = d2254782…c334b683f ✓ → analist-tabanı = aday-121-ÖNCESİ kopya;
kullanıcı-makinesi-121-sonrası-kopyadan-çalışıyor → birleşim-senkronu-şart).
Uygulanan-6-düzeltme (kanonik-agaçta): [1] exc_info=True-1443 (TRY400-repo-
ruff-koşumunda-canlıyordu → şimdi "All checks passed"); [2] man \&-×3 (102/103/
nuitka-93; .gz-yeniden-gzip -9 -n); [3] test_aday105-hardening (stderr +
whitespace-normalize); [4] merged-2230-ölü-return-silindi; [5] numpy-koşulsuz
import (import-blok; fastembed-try-içi-import-kalktı); [6] dummy-SemanticIndex
._pages-property (gerçek-arayüz-paritesi). Ders: nuitka.1 ./dist-satırı-2-sitede
suffix-eşleşti (94-prefix'li-satır-.nf'te-'P'-ile-başlıyor-sorunsuz) → ft B-anchor.
Yama-2-RED-mirası: 'pypdfium2'-mesajı-yine-dokunulmadı.
**aday-122-ritüel-dersi (9):** man/.gz değişince MANIFEST-yenilemeden-koşan
hedefli-pin-koşumu validator-(aday-103)-piniyle-DOĞRU-şekilde-RED ("PAKET
BAYAT/EKSİK") → sıra: patch→gz→MANIFEST→validator→koşum (ritüel-sırası-ASLA
değişmez; bu-red-sistem-tasarımın-kanıtı).
**aday-122-ritüel-dersi (10):** doc-append-MANIFEST-sonrası-gelirse validator
KO'da-103-pini-doğru-RED'ler (bayat-dis-rapor-hash'i) → son-üstveri-edit
ASLA-koşum-öncesi-kilitle; koşum-notları-append→MANIFEST-re→zip (önceki-120b-
FINAL-örüntüsü).
**aday-122 koşum:** KO1/KO2/KO3 headless = 2829P+899S+0F ×3; **Xvfb-TAM
21-grup hata=0** (dummy-SemanticIndex-._pages-paritesi-GUI-yolunda-kanıt).
ruff: "All checks passed" (TRY400-kapandı). Pin-dersleri: (9)-validator-RED
bayat-man/.gz-(tasarım-kanıtı); (10)-doc-append-koşum-öncesi-kilitle.
Kullanıcı-notu: harici-analist-sha'ları-bizim-agaçtan-birebir-üretildi
(2123611a…/d2254782…) → analist-tabanı=aday-121-ÖNCESİ; bu-zip-senle-birleşim
(121+122-tek-başlıkta).

## aday-122 kullanıcı-teyidi K-2 — ~/pdfchat kısmi-kopya (2026-11-25)
Kullanıcı-koşumu ~/pdfchat'te validator-RED: EKSİK .dockerignore/.gitignore +
FAZLA src/README.md. Kanıt: aday-122-zip (386-dosya) dotfiles-İÇERİyor
(unzip -l: pdf-chat/.dockerignore 76B + .gitignore 64B), src/README.md
YOK → ~/pdfchat = ritüel-ağacı-DEĞİL (elle-kopya: gizliler-kayıp + eski-
kalıntı-fazla). Validator-tasarım-gibi: bayat/eksik-paketi-RED (aday-103-
pini-canlı). Çözüm-verildi: temiz-çıkarım — `unzip -o <zip> -d ~` →
~/pdf-chat (zip-kökü pdf-chat/); ya-da ~/pdfchat-adı-istense
/tmp-extract+mv (kök-bileşeni-atla). src-dokunulmadı → koşum-ritüeli-atlandı.

## aday-122 kullanıcı-makinesi doğrulaması K-3 (2026-11-25; TAM-ZİNCİR YEŞİL)
K-2'deki-temiz-çıkarım-ritüeli-uygulandı → validator OK (~/pdf-chat; dotfiles-
dahil). **SONUÇ: SIFIR-HATA tüm-kanallarda.**
- Headless: 2825P+903S+0F (503.87 s) — K-1-pattern-(çevre-skip-deltası).
- Xvfb-TAM: 8-grup: 133+184+467+452+1315+635+438+94 = **3718P+10S+0F**
  (1-warning = fastembed mean-pooling upstream-benign).
- AppImage: 3.12.0-7 → duman-OK ×2 (build-dir + extracted); Argos-offline.
- Docker --run: guard-4/4; oturum-geri-yükleme (3-PDF/16-mesaj).
- **Resilience-canlı (İLK-zincir-kanıtı):** OpenRouter-zaman-aşımı →
  [RETRYABLE] sınıflama → çevrimdışı-ekstraktif-yedek → SpaCy-yükleme →
  render+autosave-tam-döngü (ağ-transient; app-bug-değil; tasarım-çalıştı).
- **aday-121-canlı:** Groq-streaming "finish_reason=stop" (5071) — thread-
  local-taşıma-canlı; bütçe-kelepçe-uyarısı-canlı (limit-8000).
- **aday-120b-canlı (2.-belge-setiyle):** pasif-yeniden-aktif-17086 (Tez428) →
  BM25-HIT-3533.4 ms (2705-paragraf) → semantic-HIT-8194.4 ms; embed_islem:114
  pid=36 (AYRI-PROSES).
- **Satır-aritmetiği = build-teyidi:** K-1→K-3-kayması: 154→155 (+1) ve
  17083→17086 (+3) = numpy-import(+1@s66) + dummy-property(+2@s10315) ✓
  birebir-aday-122-diff'i — kullanıcı-makinesi-122-build'de-kanıtlanmış.

## aday-123-ön — Nuitka-binary ön-uçuş + reçete (2026-11-25; doc-only)
Sandbox'ta-Nuitka-YASAK (Sandbox-2GB-kuralı) → kullanıcı-Docker-native-reçetesi
güncellendi: dogrulama/nuitka-binary-recete-122.md. Ön-uçuş: 115/116/117-pinler
9/9-yeşil (122-agaçta); Dockerfile.nuitka-6-flag+libc6-dev+rename-tam; sh-stamp
akışı-sağlam. Kabul: zeyrek-FNE-yok + resources-görünür + 3-paket-uyarısı-yok +
smoke. ASCII-kuralları (~/pdfchat-bin + PDFCHAT_DATA_DIR) ve AGPL-dağıtım-kuralı
belgeye-gömülü. src-dokunulmadı → koşum-ritüeli-atlandı (son-kanıt: 2829P×3 +
xvfb-hata=0 + K-3-kullanıcı-yeşili).

## aday-123 — #3825 yorum-taslağı FİNAL v2 (2026-11-25; doc-only)
nuitka-3825-yorum-taslagi.md son-forma: İngilizce-gövde (kopyala-yapıştır-hazır;
matris + 5-bulgulu-data-points + onefile-notu "consistent-with-issue") +
Türkçe-gönderim-protokolü (yorum-olarak-katıl/yeni-rapor-DEĞİL; özel-yol-yasak;
isteğe-bağlı-makine-teyidi: ASCII-OK vs İ-SIGABRT-3-satır-çoşumu +
"Reconfirmed"-tek-satır-kalıbı) + kanıt-zinciri-notu (kanıt-aday-118-Docker-
build'inden; yorum-senin-Nuitka-derlemesine-BAĞLI-değil). src-dokunulmadı.

## aday-123-ek — ci_yerel.sh duman İLK-end-to-end (2026-11-25; doc-only)
`PDFCHAT_PYTHON=/home/user/.venv/bin/python bash scripts/ci_yerel.sh duman` →
**[1/4] ruff "All checks passed" (TRY400-fix-projenin-kendi-kapısında) →
[2/4] collect 3728-tests → [3/4] duman-batch 94-passed (10.07 s) →
[4/4] atlandı (duman-modu-tasarımı) → CI-YEREL: YEŞİL.** Not (sandbox-düzeni):
repo-İÇİ-.venv-yok → PDFCHAT_PYTHON-override-şart (script-tasarımı-bu; kullanıcı-
makinesinde-.venv/python3-fallback-yeterli — K-3-zinciri-bu-komutu-çalıştıran-
betiğin-aynısı). src-dokunulmadı; son-koşum-kanıtları-duran (2829P×3 + xvfb-0 +
K-3-kullanıcı-yeşili).

## aday-123-ek2 — ci_yerel.sh TAM: kapı-4 sandbox-tmpfs tespiti + eşdeğer-yeşil (2026-11-25; doc-only)
Script-içi: [1/4]-ruff-✓ [2/4]-collect-3728-✓ [3/4]-duman-94P-✓ → [4/4]-tam-
suite **OOM-Kill** — kök-YOK-kod: basetemp-sabit-`/tmp` = **992M-tmpfs**
(tam-suite ~5GB; dis-rapor-çevre-tablosunun-sandbox-yansıması). Eşdeğer-kapı-4
(kod-dokunmadan, disk-basetemp): **2829P+899S rc=0 (222.67 s)** → kompozit-
mantıksal-4/4-yeşil. Kullanıcı-makinesinde-/tmp-disk-üzerinde → script-orada-
sorunsuz (K-3-zinciri-dokunulmamış). **ÖNERİ (kural-uyumlu: UYGULANMADI —
onay-bekler):** ci_yerel.sh-basetemp-`PDFCHAT_CI_BASETEMP`-env-override
(tek-satır; sandbox/küçük-tmpfs-durumları-için). src-dokunulmadı → koşum-
ritüeli-atlandı (kanıt-bu-koşumun-kendisi).

## DIŞ-ANALİZ-13-MADDE hüküm (2026-11-26; doc-only) — kullanıcı-sunanı "Hata Tasnif Raporu" (HATA 1-13)
Taban-kanıtı: analist satırları fix-ÖNCESİ (H1: 1433-analist vs 1443-güncel-exc_info'lu; H9 siteleri güncel aralıkta yok) → DIŞ-ANALİZ-14 ile AYNI taban (hash-kanıtlı); bu rapor aynı analizin 7-13 genişletilmiş sunumu. Rapor-DIŞ-analiz-GERÇEK.
- H1-H6: GERÇEK + ZATEN-aday-122'DE-DÜZELTİLMİŞ. Kanıt: exc_info=True@1443; merged-ölü-return-silindi (return list(onbellek)@~2230 tek-return); numpy@66-koşulsuz; dummy-_pages-@property@10316; man-\&×3 (2+1); test_aday105-stderr+normalize@78-79.
- H7 (tests/test_runtime_log_fixes.py:244 importorskip): GERÇEK-LATENT, bizim-env'de UYKUDA. Kanıt: skip="could not import 'pymupdf4llm': No module named 'pymupdf4llm'" (pymupdf4llm KURULU-DEĞİL; pytest 8.4.2). Pytest-9 + kırık-kurulu pymupdf4llm'de failure-a-döner (analist senaryosu). exc_type parametresi pytest-8.4.2'de VAR (True). ÖNERİ: exc_type=ImportError (1 satır) — UYGULANMADI, onay-bekler (yama-öncesi-pin-taraması-şart).
- H8 (kütüphane "Aktif Et" anında tazeleme): SEMPTOM-GERÇEK ama ÖNERİLEN-FİX-UYUMSUZ. _pdf_ready@16595/_document_ready@16628 gövdelerinde kutuphane-kanca-YOK (otomatik-tazeleme-işi-yok); ANCAK self._kutuphane_yenile diye METOT-YOK — yalnız yerel bağlama "win._kutuphane_yenile = _doldur"@15092 → analistin tek-satır fix'i bizim ağaçta AttributeError-üretir. Doğru-çözüm: pencereye-update-hook tasarımlı aday (tasarım+ölçüm-önce) → AYRI-aday-önerisi, UYGULANMADI.
- H9 (aday66 bare-pass ~16638/16679): GÜNCEL-AĞAÇTA-GEÇERLİ-DEĞİL. Kanıt: test_except_hijyeni_aday66 YEŞİL; izinli-json v44=0; v44'te toplam 2 "pass"-satırı (5142,10324 — guard-justifiye); "tkinterweb opsiyonel"-yorumu bizde-YOK → analist-tabanı-başka.
- H10/H11 (pymupdf 2.1 / pymupdf4llm): ENV-IHLALİ-ANALİST-TARAFI. Bizim-env: PyMuPDF==1.28.2-pin-yerinde (requirements-dev.txt:8, koşum-106-dersi) + pymupdf4llm-kurulu-değil → test_table_evidence YEŞİL. Kod-ameliyatı-yok.
- H12 (tesseract timeout): ENV-analist-tarafı. Bizde tesseract-kurulu (/usr/bin) + OCR-node YEŞİL (1-passed). 
- H13 (manager Docker/X11/5GB): ENV-analist-tarafı. test_manager bizde YEŞİL (mock/guard'lı — 2829P-törününa dahil); "5 GB"-guard-metni bizde-YOK; bizim-tek-disk-guard: appdir_builder.sh:244 (2,5 GB, AppImage-duman).
HÜKÜM: 6=gerçek+zaten-düzeltilmiş(122) · 1=latent-açık(H7, 1-satır-öneri-onaysız) · 1=semtom-gerçek+fix-uyumsuz(H8, tasarım-adayı-gerekli) · 5=bizim-ortamda-geçerli-değil(H9,10,11,12,13). Kod-dokunulmadı → koşum-ritüeli-atlandı (kanıt: bu-turn'deki-yeşil-tekil-koşumlar: 57P+1S ve 1P+1S).

## aday-123-fin — H7 yaması UYGULANDI + aday-124 tasarım-adayı AÇILDI (2026-11-26)
"Onay"=kullanıcı-"devam et"-(86c-kuralı). **H7:** tests/test_runtime_log_fixes.py:244
`pytest.importorskip('pymupdf4llm', exc_type=ImportError)` (+2-satır-gerekçe-
yorumu). Pin-taraması-ÖNCE: pymupdf4llm-importorskip-tek-site; komşu-referanslar
(test_aday106.py:43-upload-listesi, test_aday90m.py:145-yorum) pin-DEĞİL;
diğer-importorskip-siteleri-(app/customtkinter/pypdfium2/pytesseract/aux)-kapsam-
dışı-(kurulu-çekirdek-bağımlılıkları; pytest-9-notu-bitek-altına-alındı).
**aday-124:** dogrulama/aday-124-kutuphane-tazeleme-tasarimi.md — H8-tasarım
(Seçenek-A-sınıf-düzeyi-zayıf-hook: _kutuphane_tazele=None→_doldur-bağla@15092-
bölgesi→destroy'da-ayr@14949-bölgesi→_pdf_ready/_document_ready-başarı-kolunda
callable-tetik; Seçenek-B-polling-RED) + ölçüm-şartı-2-kalem-(doldur-<150ms,
çift-tetik-sayımı)+kabul-4+pin-planı → yama-AYRI-onay-bekliyor.
Not (pytest-9-genel): diğer importorskip-siteleri de pytest-9'da aynı-riski
taşır; kapsam-disiplini gereği SADECE rapor-H7-sitesi-yamalandı — genel-
dönüşüm-ayrı-bulgu-olarak-onay-istenir.

## aday-124-fin — H8 yaması + importorskip-politikası + CI-basetemp (2026-11-27)
**H8-yama UYGULANDI** (onay="devam et"): src×3 + test_aday124.py-(4+3-pin);
detay dogrulama/aday-124-kutuphane-tazeleme-tasarimi.md §7. Koşum: ×3
2833P+902S rc=0 · Xvfb 22-grup hata=0 · CI-YEREL 4/4-İLK-KEZ.
**importorskip-genel:** 26-site-taraması → 8-optional-site (pytesseract×3,
nltk, lz4×2, fontTools, spacy) exc_type=ImportError; 16-core/app-site DEFAULT
bırakıldı (bilinçli-loud-failure). Kanıt: pytest-docs — 9.1'de default
ModuleNotFoundError; docs-idiomu resmi koruma ([deprecations]).
**ci_yerel BASETEMP UYGULANDI:** PDFCHAT_CI_BASETEMP-override + mkdir-p
(pytest-8.4 --basetemp parents=False-ENOENT-dersi). Script-içi-4/4-İLK-KEZ:
ruff ✓ collect-3735 ✓ duman-94P ✓ tam-2833P+902S ✓.
**Ortam-dersi:** öldürülen-koşum tempfile-sızıntısı (/tmp %100 → global-OOM;
kurban-RSS-normal ~650MB) → koşum-öncesi /tmp-sağlık + pdfchat-tests-temizlik.
src-dokunuldu (H8-hook) → tam-ritüel: ×3+Xvfb+tam-koşumlar-yukarıda.

## Hata-tasnif-raporu — oturumun-kendi-bulguları (2026-11-26..28; doc-only)
dogrulama/hata-tasnif-bulgulari-20261128.md: 11-madde-(A-K) 3-bölmeli-şablonla
(1-tanım / 2-beklenen / 3-gözlenen + Düzelme): yt-1-üçlüsü-(const-çökmesi,
resize-fırtınası, activate-UX; uploads-yamalı) + pdf-chat-(importorskip-9.1×9,
panel-tazeleme/aday-124, ci_yerel-basetemp+ENOENT, tempfile-sızıntı-OOM,
object.__new__-Recursion, worker-sızıntı-flake, MANIFEST-staleness-2.teyit).
H1-H13-dış-analizi-DAHİL-DEĞİL-(ref: dis-rapor-2026-11-26). src/tests-dokunulmadı
→ koşum-yok (kanıt: önceki-turn-zinciri + validator-çift).

## K-4 — kullanıcı-Docker --test koşumu (2026-11-28; elma@armut; İLK-KEZ)
`INSTALL_OPTIONAL=1 ./pdf-chat.sh --test` → **1F + 2828P + 906S (874.64 s)**
→ aritmetik-kapanış: 2828+906+1 = **3735 = collect-3735 birebir** (sandbox
2833P+902S ile aynı-evren; dağılım-env-farkı — INSTALL_OPTIONAL skip→test
açılımı). MANIFEST-validator kullanıcıda "Paket-bütünlüğü OK". **aday-123/124
yamaları kullanıcı-Docker'ında İLK-KEZ koşuldu — F-üretmedi.** Tek-F:
test_retrieval_layer_integration::test_optional_real_ocr_from_image_only_pdf
— kök: `RuntimeError: Tesseract process timeout` (30 s) → _try_ocr_fallback
sessiz-''-döndü (degradation-TASARIMI-DOĞRU çalıştı; log pdfchat:16206) →
testin gerçek-OCR-asserti RED. **H12-REVİZE:** "yalnız-analist-env" DEĞİL —
testin YAPISAL-flakiness (gerçek-tesseract-bağımlı; sandbox-x86_64-yeşil-kalır,
yavaş-ortamda-RED). &&-zinciri F'te kırıldı → --appimage/--run koşmadı
(bağımsız-adımlarla-koşulabilir). **aday-125-önerisi (ONAYSIZ-BEKLEMEDE):**
OCR-testine tesseract-hız-probesi (2-s-ilk-koşum; başarısızsa pytest.skip
'OCR-ortamı-yavaş') — yama-onaysız-uygulanmaz. KOD-DOKUNULMADI → koşum-yok
(sandbox-OCR-node-yeşil-kanıtı-duran: önceki-turn-1P).

## K-5 — analist-2 "test_manager disk-guard 3F" hükümü (2026-11-28; doc-only)
Rapor: test_all_invokes_expected_steps / test_appimage_docker_run_has_init /
test_appimage_uses_live_scripts_directory 3F ("5 GB boş alan... mevcut ~2 GB";
test:443/:480). **HÜKÜM: 3F GERÇEK (kullanıcı-makinesi) — sandbox'ta
birebir-reprodükte.** Mekanizma: appimage() guard'ı (pdf-chat.sh:341-360)
`df -Pk "$ROOT/dist" | awk NR==2 $4` → mock-projenin dist'i = pytest
tmp_path → **/tmp-dosya-sistemi** (tmpfs; kullanıcıda ~2 GB, sandbox'ta 736M
→ "~0 GB"). **DENEY-A** (basetemp=/home/user/pytest-tmp/diskgenis; 19G):
**3P** · **DENEY-B** (basetemp=/tmp/ptkucuk; 736M): **3F** — analist-metni
birebir ("boş alan... ~0 GB"; "tamamlanamadı (satır 426)" — --all-yolunda
418; trap $LINENO çağrı-sitesi-farkı). Satır-referansları AĞAÇLA-BİREBİR
(443/480). **Analist-2-teşhisi KISMEN-YANLIŞ:** guard /home'u OKUMAZ →
"/home-%89-dolu" + dist-temizliği bu-3-TESTİ-DÜZELTMEZ (yalnız gerçek
--appimage'a-yarar — gerçek-üretimde dist=~/pdf-chat/dist=/home 13GB→geçer).
**Kod-bug-DEĞİL** (üretim-guardı-makul); **test-yapısal-kusuru**: testler
docker'ı-mock'luyor, `df`'i-MOCK'LAMIYOR → ortam-bağımlı-flaky (OCR-sınıfı-2.
örnek). **aday-126 (ONAYSIZ):** fakebin'e-sahte-df (tek-satır; guard
deterministik-yeşil). **Skip-deltası çözümü:** test_all:X82 X11-socket-skip
→ K-4-Docker'ında-skip (906S); analist-2-GUI-koşumunda-koştu (903S+3F).
**DÜRÜST-DÜZELTME (kayıt):** 2026-11-26-H13-hükmümdeki-grep-kapsam-hatam —
"5 GB"-metni src/scripts-taramasında-yoktu AMA repo-kökü-pdf-chat.sh
taranmamıştı → "bizde-yok"-yanlış; sandbox-yeşili = disk-bolluğu. Analist-2
temiz-tablosu-tutarlı (2829P+903S+3F=3735 ✓). KOD-DOKUNULMADI → koşum-yok
(kanıt: DENEY-A/B).

## K-6 — kullanıcı-Docker İKİNCİ zincir koşumu (2026-11-28; doc-only)
**Faz-1 (--test, headless): 2829P+906S+0F (810.41s) — İLK-KEZ-TAM-YEŞİL.**
K-4'ün OCR-1F TEKRAR-ETMEDİ → HATA-L flaky-sınıflandırması 2.-koşumla
kesinleşti (aynı-makine: 1F→0F). aday-123/124 yamaları-yeşil-kalıyor.
906S-vs-sandbox-902S deltası: container-headless'ta X11-socket-guard'lı
testler (test_all 3 + 1) skip — env-deltası; evren 2829+906=3735 ✓ (birebir).
**Faz-2 (Xvfb tekrar; grup 1–29/211-dosya): 1F = test_aday124_doldur_suresi_
bandi — 526.5ms > 500ms-bandı** (133P+2S; ERR-trap satır-244 → --appimage/
--run yine-koşmadı). Mekanizma: kullanıcı-DPI-ölçeği **1.389** (log
pdfchat:12523; sandbox ~1.0) + donanım → _doldur-render-%30-yüksek. HÜKÜM:
kod-REGRESYONU-DEĞİL (526ms tek-atış-UX-kabul-bandında); **HATA-N = benim
band-testimin ortam-duyarlılığı** (HATA-M/L ile aynı sınıf — env-bağımlı
assert; bu-kez-yazan-ben). 211-dosya-sayısı bizim-ağaçla-birebir (sayım-
sağlaması ✓). **aday-127 (ONAYSIZ-BEKLEMEDE):** band 500→800ms (gross-
regression-tripwire; kayıt: sandbox-test-bağlamı ~400ms / kullanıcı 526.5ms /
bant 800ms) + ölçüm-referansları-yorumda. KOD-DOKUNULMADI → koşum-yok.

## K-7 — kullanıcı-Docker ÜÇÜNCÜ zincir koşumu (2026-11-28; doc-only)
**Faz-1: 2829P+906S+0F (706.84s) — ÜST-ÜSTE-2.-TAM-YEŞİL** (K-4-OCR-flake'i
3-koşumda-1-kez; aday-125-probe-önceliği-DÜŞÜRÜLDÜ — opsiyonel). **Faz-2:
AYNI-tek-F test_aday124_doldur_suresi_bandi = 505.7ms>500** (K-6: 526.5;
133P+2S; ERR-trap-244 → zincir-yine---appimage'ın-önünde-kesti).
**HÜKÜM-GÜNCELLENDİ:** F-deterministik-(2/2-koşum,-500-527ms-aralığı-sıkı) —
kullanıcı-donanımında-(DPI-1.389)-_doldur-sistematik-band-üstü; bant-revizyonu
(aday-127: 500→800ms)-TEK-KALAN-BLOKER. Sandbox-veri-noktası-~400ms; band-
formülü: max(makine-ölçümleri)×~1.5 → 800ms-gross-tripwire. Kod-regresyonu-
HÂLÂ-ELDE-YOK (faz-1-aynı-ağaç-2×-yeşil). **KULLANICI-HAMLESİ-SEÇENEKLERİ:**
(1) aday-127-onayı → ben-uygular+sandbox-zinciri+taze-zip → 4.-zincir-temiz;
(2) bağımsız-adım: `INSTALL_OPTIONAL=1 ./pdf-chat.sh --appimage` (test-
kapısını-geçmez; gerçek-dist-13GB→guard-geçer) — zincir-beklemeden-AppImage-
üretimi-mümkün. KOD-DOKUNULMADI → koşum-yok.

## aday-127-uygulama (2026-11-28; onay="Devam et")
tests/test_aday124.py bant-tripwire **500→800ms** (docstring-kaydı-da-uyumlu);
gerekçe-kaydı: ≥2-makine-ölçümü (sandbox ~400 / kullanıcı 526.5+505.7,
DPI-1.389, 2/2-deterministik) → max×~1.5. HATA-N-düzeltildi (tripwire-artık
gross-regression-yakalayıcı). Teks: py_compile+4P-headless+ruff-✓.
Kod-regresyonu-yok; tam-ritüel-koşumları-aşağıda.

## aday-125-uygulama (2026-11-28; onay="Devam et")
test_retrieval_layer_integration::test_optional_real_ocr_from_image_only_pdf
başına **tesseract-hız-probesi**: boş-200×60-görüntü + image_to_string(
timeout=2) — sağlıklı-ortamda <0.3s; aşılırsa SKIP('OCR ortamı yavaş/
yanıt-vermiyor (aday-125)'). HATA-L-düzeltildi (K-4-flake'i-yapısal-skip'e-
döndü). Teks: py_compile+tekil-1P-(probe-sağlıklı-yolu)+dosya-25P+ruff-✓.
Tam-ritüel-×3-aşağıda. **4.-zincir-koşumu-BU-zip'le** (aday-127+125 birlikte;
önceki-6de49a7f-zip-ÜSTÜNE-YENİLENMİŞTİR).

## K-8 — TAM-ZİNCİR YEŞİL (2026-11-29; elma@armut; zip 415bb7e8): --test → --appimage → --run İLK KEZ kesintisiz
Faz-1 **2829P+906S+0F** (678.66s; 3.-yeşil) · Faz-2 Xvfb 8/8-grup **3725P+10S+0F**
(evren-3735 ✓; Δ3S-container-X11-guard) · **--appimage İLK-KEZ-zincirde:**
dist/pdf-chat-3.12.0-x86_64.AppImage-(498.76MB-squashfs-Success)+duman-×2-OK ·
**--run:** guard-4/4 + oturum-4-PDF/20-mesaj + aday-120b-BM25-HIT-4079.4ms/
semantic-HIT-7984.8ms-(embed pid=34) + **OpenRouter-canlı-OK**-(7199-token;
12.07s)-+autosave-4-PDF. **HATA-N-(aday-127-bant-800)-kullanıcıda-dogrulandı**
(grup-1-134P; 1F-YOK) · **HATA-L-(aday-125-probe)-doğrulandı** (faz-1-0F) ·
**HATA-M-(K-5)-doğrulandı** (5GB-guard-gerçek-dist'ten-GEÇTİ). K-4/K-6/K-7
kopmaları-K-8'de-SIFIR. Benign-(belgeli): AppDir-probe-TclError-no-display
(builder-tasarımı; 2007); llama_cpp-opsiyonel; appstreamcli/gpg-missing.
Detay-koşum-logu: dogrulama-loglari/K-8-20261129-tam-zincir-yesil.md
(ağaç-DIŞI + Drive). src/tests-DOKUNULMADI (doc-only) → MANIFEST/zip-yenilendi
(yeni-SHA; aday-127/125-sandbox-zinciri-duran-kanıt).

## K-9 — analist-3 hükmü: yayın/dağıtım-öncelikli 6-madde (2026-11-29; doc-only)
Kaynak: kullanıcı-sunanı (GitHub sevinsaygi3080-tech/pdf-chat bağlamında
öncelik-sıralı öneriler). **Repo-durumu harici-teyit-EDİLEMEDİ** (fetch ×2
hata + arama-söküğünde-repo-görünmüyor → private/çok-yeni; analist-erişiminden
biliyorsa-geçerli — agaç-kanitları-aşağıda-bağımsız).
- **M1 lisans: GERÇEK + ÖNCELİK-HAKLI.** LICENSE=EULA v1.0 placeholder'lı
  (`[HAK SAHİBİ / ŞİRKET ÜNVANI]`, `[İLETİŞİM...]` satır-4-5). ANCAK
  düzeltme-yasal-KULLANICI-kararı (duran-kural 2026-11-17 "EULA-boş";
  ben-placeholder-dolduramam). Varsayılan-paket-AGPL-İÇERMİYOR zaten-kanıtlı:
  F6/F7 (PyMuPDF+EbookLib yalnız-opsiyonel-kurulum) + requirements.txt
  pypdfium2-(BSD/Apache) + THIRD_PARTY_NOTICES.md → analistin "varsayılan
  paketi doğrulama" maddesi büyük-ölçüde-TAMAM. EULA-özel-yazılım vs AGPL-
  binary→kaynak-public kuralı: repo-public-gerçekse NETLEŞTİRİLMELİ (tek
  karar: lisans-modeli + doldurma) → binary-(Nuitka)-dağıtım-ÖN-ŞARTI.
- **M2 CI: GERÇEK (.github/workflows-YOK) + referansı-bizim-kayıtlar**
  (HATA-M/L/N disk/ortam-bağımlı test-sınıfı). aday-128-önerisi (ONAYSIZ):
  ci.yml = ruff+collect+duman+tam-headless+paket_dogrula+zip-SHA256-artifact;
  AppImage/Nuitka-derlemesi-Actions'a-YOK (aday-107-runner-limit-dersi;
  ubuntu-latest-public-4vCPU/16GB-duran-araştırma).
- **M3 gizlilik: KISMEN-GERÇEK.** İfade-GERÇEK (kvkk-veri-akis-degerlendirme-
  20261117.md; KVKK-D1..D5). "Kalıcı-yalnız-yerel" KISMEN-MEVÇUT:
  PDFCHAT_YEREL_SENARYO-lever (default-1=yerel-koruma; 6648/19584: eşleşirse
  ağ-isteği-GÖNDERİLMEZ) env-seviyesinde-VAR; UI-kalıcı-düğme + gönderim-
  öncesi-açık-ifade-YOK → aday-130-tasarım-adayı (120b-önce).
- **M4 README: GERÇEK.** 1070-satır; head=aday-log-blokları; kurulum-924'te →
  aday-129-önerisi (hızlı-başlangıç-önde; loglar-arsiv-bölümü).
- **M5 kalite-ölçümü / M6 rapor-ihracı:** fikir-KALİTELİ; yol-haritası-adayı
  (5: 120b-ölçüm-disipliniyle-birebir-uyumlu; 6: tasarım-önce; mevcut-zemin
  oturum-TOML+rich-render-alıntı/ref-taşıyor → orta-efort). Sıra-kullanıcıda.
KOD-DOKUNULMADI → koşum-yok (kanıt: bu-turn-grep/ls'leri).

## aday-128/129/130-uygulama (2026-11-29; onay="devam et")
- **aday-128 UYGULANDI:** .github/workflows/ci.yml (YENİ; 10-step; push/
  workflow_dispatch): ruff→collect→duman→tam-headless→validator-ÇİFT→
  kaynak-zip+SHA-256-artifact. Runner-limit-dersi-belgeli: AppImage/Nuitka-
  DERLEMESİ-Actions'a-YOK. Teks: yaml-parse-OK (10-steps). Not: .github
  MANIFEST-ve-zip-kapsamı-DIŞI (mevcut-politika) → CI-dosyası-hash-çiftine
  girmiyor (bilinçli); GitHub'da-yeşil-çapa-ilk-push'ta-üretilir.
- **aday-129 UYGULANDI:** README.md baş-restructure (MINIMAL-güvenli-adım):
  yeni-# PDF-CHAT-başlığı + Hızlı-başlangıç-(4-adım-komut; temiz-çıkarım-
  ritüeli-içinde)+ortam/gizlilik-özetleri (38-satır-insert) + mevcut-aday-
  logları-"Aday-geliştirme-kayıtları (arşiv)"-başlığıyla-sarmalandı
  (taşıma-YOK → link-tutarlılığı-korunur). 1070→1108-satır. Analist-3-M4.
- **aday-130 TASARIM-ACILDI:** dogrulama/aday-130-yerel-kilit-ui-tasarimi.md
  (Seçenek-A: config-[gizlilik] yalniz_yerel default-TRUE + env-lever-EZME
  önceliği + UI-toggle + tek-sefer-şeffaf-onay-diyaloğu + rozet; Seçenek-B
  kaba-kalıcı-izin-RED; ölçüm-2-kalem+kabul-4+pin-planı) → yama-AYRI-onay.
- M5/M6: K-9-hükümünde-yol-haritası-olarak-kayıtlı (sıra-kullanıcıda).
KOD-DOKUNULMADI (yalnız-config-ekleme+README-head) → koşum-ISRAR-yok;
MANIFEST-yenilendi (README-hash'i-değişti; ci.yml-.github-DIŞI).
