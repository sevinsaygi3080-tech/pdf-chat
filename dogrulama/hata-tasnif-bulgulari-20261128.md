# Hata Tasnif Raporu — BU-OTURUMUN-KENDİ-BULGULARI (2026-11-28)

Kapsam: 2026-11-25..28 turlerinde bu-ajanın tespit-ettiği GERÇEK hatalar
(pdf-chat zinciri + uploads/youtube-app). Şablon: (1) tanım, (2) hata-
olmasaydı kullanıcının beklediği sonuç, (3) hata-oluştuğunda gözlenen sonuç,
+ Düzelme-durumu. DIŞ-ANALİZ-13/14 bulguları (H1-H13) bu-rapora DAHİL DEĞİL —
onların hükmü: dis-rapor-8 (2026-11-26). Kanıt: her-maddede dosya/satır/log.

---

## HATA A — yt-1/FIX-1: `createTray()`'de const-yeniden-atama (uploads/main.js:198-201)

**1. Tanım:** `const iconPath = path.join(__dirname, 'assets', 'icon.png')`
bildiriminden hemen sonra `if (process.platform === 'darwin') { iconPath =
path.join(__dirname, 'assets', 'icon-mac.png'); }` ile const değişkene
yeniden-atama yapılıyor. ECMAScript'te const-yeniden-atama çalışma-zamanında
TypeError üretir; darwin-dalı bu-atamayı KOŞAR.

**2. Hata-olmasaydı:** macOS'ta tray başarılı kurulur (ikon icon-mac.png);
uygulama tray-dan yönetilir; Linux/Windows'ta davranış-değişmez (dal-koşmaz).

**3. Gözlenen:** macOS'ta `TypeError: Assignment to constant variable.` →
initialize()-zinciri kırılır → tray-kurulumunda başlangıç-ÇÖKMESİ.
Linux/Windows'ta hata SESSİZ (dal-koşmadığından) — platform-spesifik-gizli-
çökme sınıfı; sadece-okuyan-incelemecinin gözünden kaçan tip.

**Düzelme:** `const`→`let` (uygulandı; node --check ✓; Electron-runtime-smoke
kullanıcı-makinesi-kalemi: `npm start`).

---

## HATA B — yt-1/FIX-2: `resize` fırtınası + sıra-dışı settings-yazısı (uploads/main.js:128-145)

**1. Tanım:** `mainWindow.on('resize', async () => { ...; await
saveSettings(...) })` — resize olayı sürükleme sırasında piksel-başına
ateşlenir; her-ateşleme YENİ async fs.writeFile başlatır; önceki-yazının
bitmesini beklemez ve iptal-etmez (arka-sıra-birikimi).

**2. Beklenen:** pencere boyutu, kullanıcının BIRAKTIĞI nihai-boyutla
settings.json'a TEK-tutarlı-yazı; diske I/Y yükü önemsiz; bir-sonraki
başlangıçta nihai-boyut geri-gelir.

**3. Gözlenen:** sürükleme-başına-yüzlerce-fs.writeFile (I/O-fırtınası;
disk-kuyruğu-şişer; düşük-IOPS disklerde yanıt-gecikmesi) + await'lerin
bitiş-SIRASI-belirsiz → dosyada son-yazılanın-kazanmama riski: settings.json
ara-boyut-taşıyabilir; bir-sonraki-açılışta yanlış-boyut.

**Düzelme:** 400ms-trailing-debounce + `isDestroyed()`-guard +
constructor'da `resizeTimer`-alanı (uygulandı; önceden-onaylı-kalem).

---

## HATA C — yt-1/FIX-3: darwin `activate` gizli-pencereyi-geri-göstermiyor (uploads/main.js:81-88)

**1. Tanım:** `app.on('activate')` yalnız `!this.mainWindow` dalına-bakıyor;
tray/'Kapat' ile hide() edilmiş (hâlâ-yaşayan) pencere için-eylem-yok.

**2. Beklenen:** macOS platform-konvansiyonu: dock-tıklaması (activate)
gizli-pencereyi-geri-gösterir.

**3. Gözlenen:** pencere tray'e-gizlendikten-sonra dock-tıklaması pencereyi-
açmıyor; tek-yol tray-ikonu — pencere-kayboldu-sanılan-UX-tuzak.

**Düzelme:** `else { this.mainWindow.show(); }` (uygulandı).

---

## HATA D — pdf-chat/tests: importorskip pytest-9 uyumsuzluğu (9-opsiyonel-site; H7+genel)

**1. Tanım:** `pytest.importorskip(mod)` default'ta ImportError'ı-yakalayıp
skip-üretir (8.x). pytest 9.1'de default YALNIZ ModuleNotFoundError
(docs-deprecations: "Removed in 9.1"); import-SIRASINDA-ImportError atan
(kırık-kurulu) modülde exception YÜKSELİR → skip-kontratı-bozulur.

**2. Beklenen:** opsiyonel-modül (pymupdf4llm, pytesseract, nltk, lz4,
fontTools, spacy) yoksa-VEYA-kurulu-ama-kırıksa test SKIP — opsionellik-
sözleşmesi pytest-major-geçişlerinde-korunur.

**3. Gözlenen:** bizim-env'de-ŞU-AN-LATENT (SKIP: "could not import
'pymupdf4llm': No module named 'pymupdf4llm'"; pytest 8.4.2). pytest-9-
ortamında FAILURE (dış-analistin-gözlemi; docs ile-kanıtlandı).

**Düzelme:** 9-opsiyonel-site `exc_type=ImportError` (resmi-idiom) — 8-site
bu-oturumda-uygulandı+H7 → toplam-9; 16-core/app-site BİLİNÇLİ-default
(loud-failure istenen-yer).

---

## HATA E — pdf-chat/src: kütüphane-paneli canlı-tazeleme-kanca-yok (H8; src:14949-15092, 16595+, 16628+)

**1. Tanım:** `_pdf_ready`/`_document_ready` yeni-belgeyi `self.pdfs`'e-ekler
ve widget'ları-günceller; AMA açık-kütüphane-panelini-yeniden-dolduran-kanca
yok — `_kutuphane_yenile` yalnız-PANEL-YEREL bağlama (`win._kutuphane_yenile
= _doldur`); sınıf-düzeyi-kanca-TANIMSIZ.

**2. Beklenen:** panel-açıkken-belge-yüklenince "Aktif Et"/satır-listesi
ANINDA-güncellenir; kapat-aç-farkı-olmaz.

**3. Gözlenen:** panel-açıkken-yüklenen-belge-panelde-GÖRÜNMEZ; pencere-
kapatılıp-açılınca-belirir. (Ek-hüküm: dış-analistin-önerdiği
`self._kutuphane_yenile()`-tek-satır-fix'i BİZİM-ağaçta-AttributeError-
üretirdi — metot-sınıf-düzeyinde-yok; "fix-uyumsuz" bulgusu.)

**Düzelme:** aday-124 — `_kutuphane_tazele`-zayıf-kanca + `_tazele_koruyucu`
(winfo_exists-liveness; mevcut-ölü-pencere-idiomu) + her-iki-ready-metot-
kapanışında-getattr-default-tetik (uygulandı). Ölçüm-önce: _doldur(20-belge)
ORT 213.1ms/MAX 225.3ms → senkron-tek-atış-kabul; debounce-gereksiz
(ölçüm-2: tek-deferred-çağrı). Pin'ler 4-headless+3-GUI.

---

## HATA F — scripts/ci_yerel.sh: sabit-/tmp-basetemp → küçük-tmpfs'te OOM-Kill (kapı-4)

**1. Tanım:** script basetemp'i `mktemp -d /tmp/...` ile TMPFS'e-sabitler;
tam-suite ~5GB geçici-işgal-ister; sandbox /tmp=992M-tmpfs — yer-yok.

**2. Beklenen:** 4/4-kapı-her-uygun-hostta-koşar; disk-kısıtlı-ortamda
basetemp-yapılandırılabilir.

**3. Gözlenen:** [4/4]-pytest-süreç-OOM-Kill (rc=137, "Killed"); KOD-DEĞİL:
eşdeğer-disk-basetemp-koşumu rc=0 2829P+899S. (Ek: duman-batch-AYRI-/tmp-
değerleriyken-yeşildi → kompozit-yalnız-tam-suite'te-yanıyor.)

**Düzelme:** `PDFCHAT_CI_BASETEMP`-override (uygulandı; önceki-turde-onay).

---

## HATA G — ci_yerel-override + pytest-8.4 `--basetemp`: parents=False ENOENT

**1. Tanım:** pytest-8.4.2 basetemp'i `Path.mkdir(parents=False)` ile-
yaratıyor → override-değeri çok-seviyeliyken-(/home/user/pytest-tmp/ci124/
duman) EBEVEYN-yoksa-tüm-tmp_path-fikstürleri-ENOENT.

**2. Beklenen:** override-İLK-seferde-temiz-hostta-da-çalışır (ebeveyn-
yaratma-script-sorumluluğu).

**3. Gözlenen:** `FileNotFoundError: '.../ci124/duman'` → duman-batch 94-
yerine-57P+37-ERRORS (aynı-dosyalar ×3-koşumda-yeşildi → koşullu-sır-
BULGUSU; fresh-dizin-tekrarında-birebir-reprodüksiyon).

**Düzelme:** script'e `mkdir -p "$BASTEMP"` (tek-satır; uygulandı) → duman-
94P; script-içi-4/4-TAM-İLK-KEZ-yeşil.

---

## HATA H — koşum-altyapısı: öldürülen-pytest-süreçlerinin tempfile-sızıntısı → zincirleme-global-OOM

**1. Tanım:** SIGKILL (OOM-137) alan-pytest-süreçleri tempfile/tempdir-
temizliğini-YAPAMAZ (finally/atexit-koşmaz); sızıntı-birikir
(pdfchat-tests-* 241MB×3); /tmp-TMPFS=RAM %100-dolunca-alloc/page-cache-
baskısı-sonraki-koşumları-da-OOM'la-öldürür — KURBAN-RSS-NORMALKEN (~650MB).

**2. Beklenen:** koşum-çökse-bile-geçici-dizinler-sınırlı-birikir; sonraki-
koşumlar-temiz-ortamda-koşar.

**3. Gözlenen:** 4-ardışık-koşum-137 (62-228s-arası-ölümler; dmesg:
"global_oom task=python"; kurban-anon-RSS-644-663MB-normal) → gerçek-kök
/tmp-%100 (986/992M; suçlu-pdfchat-tests-*) → seçici-temizlik-sonrası-AYNI-
agaç-2833P+902S-rc=0. Yanlış-kök-hipotezler (Xvfb-SHM, cache) kanıtla-ELENDİ.

**Düzelme:** koşum-öncesi-/tmp-sağlık-kontrolü + `rm -rf /tmp/pdfchat-tests-*`
disiplini (duranlara-işlendi).

---

## HATA I — test-deseni: `object.__new__(ctk.CTk)` kısmi-yumurtlama → RecursionError (aday-124-ilk-pin-taslağı; BU-AJANIN-HATASI)

**1. Tanım:** stub-olarak `object.__new__(app.App)` (App ctk.CTk'den-türüyor)
— widget-INIT'SİZ-instance; eksik-attribute-erişimi ctk/tk-öznitelik-
zincirinde-kendi-kendine-döner → RecursionError.

**2. Beklenen:** stub-unbound-metot-deseni (lifecycle-Window-gibi-DÜZ-sınıf)
hatasız-çalışır.

**3. Gözlenen:** test_kanca_yok_noop-RecursionError (ilk-pin-koşumu-1F/3P).

**Düzelme:** düz-`_Stub`-sınıfı (desen=lifecycle-Window; uygulandı);
ders-kaydı: ctk-türünü-init'siz-yumurtlama-YASAK.

---

## HATA J — GUI-pin-izolasyonu: gerçek-indeks-worker'ı sonraki-GUI-testine-sızıntı

**1. Tanım:** GUI-pin'de-gerçek-`_pdf_ready`-gerçek-`_start_document_indexes`'i-
çağırır → embed-çalışan-prosesi-TEST-SONRASI-yaşar → sıradaki-BAĞIMSIZ-GUI-
testi el-sıkışması-elçisiyle-düşer (bağlam-duyarlı-sır-flake).

**2. Beklenen:** her-GUI-testi-izole; pin-yolunda-HEDEF-DIŞI-yan-etkiler-
(worker-prosesleri)-stub.

**3. Gözlenen:** test_kutuphane-4.-test-TEKİL-yeşil; a124+kutuphane-
BİRLİKTE-2F; log: `SurecMusteriHatasi('embedding süreci el sıkışması
başarısız')` → stub-sonrası-12/12×2-yeşil.

**Düzelme:** pin'lere `monkeypatch.setattr(w, '_start_document_indexes',
lambda path, text: None)` (hedef-dışı-worker-stub; uygulandı).

---

## HATA K — ritüel-sırası: MANIFEST-koşumdan-sonra-bırakılırsa aday103-2F (BU-AJANIN-SÜREÇ-HATASI; 2.-teyit)

**1. Tanım:** doc-append-SONRASI-koşum-koşuldu (MANIFEST-BAYAT) →
test_aday103 (MANIFEST-ağaç-hash-uyumu-guardı)-2-failure-üretir.

**2. Beklenen:** her-koşum-TAZE-MANIFEST'lı-ağaçta (ritüel: edit→gz→
MANIFEST→validator→koşum).

**3. Gözlenen:** `2 failed, 2831 passed` (2829+4-pin-beklenirken) —
aritmetik-TAM (bayat-kanıt-yorumu-net); MANIFEST→validator-sonrası-×3
2833P+902S-rc=0. İKİNCİ-teyit (1.: önceki-turn).

**Düzelme:** ritüel-sırası-kuralı-duranlarda-mevcut; bu-turn'de-2.-kez-
kanıtlandı.

---

## Özet-tablosu

| Hata | Yüzey | Ciddiyet | Durum |
|---|---|---|---|
| A const-atama-çökmesi | yt-1 (mac) | KRİTİK-çökme | düzeltildi |
| B resize-fırtınası | yt-1 | yüksek (I/O+yarış) | düzeltildi |
| C activate-UX | yt-1 (mac) | düşük | düzeltildi |
| D importorskip-9.1 | pdf-chat/tests | latent (9.1'de-F) | düzeltildi (9-site) |
| E panel-tazeleme-yok | pdf-chat/src | orta (UX) | düzeltildi (aday-124) |
| F sabit-/tmp-basetemp | pdf-chat/CI | yüksek (sandbox) | düzeltildi |
| G basetemp-ENOENT | pdf-chat/CI | yüksek (override-tuzak) | düzeltildi |
| H tempfile-sızıntı-OOM | koşum-altyapısı | yüksek (zincirleme) | disiplin+ders |
| I object.__new__-Recursion | test-deseni | düşük (pin-taslağı) | düzeltildi |
| J worker-sızıntı-flake | test-deseni | orta (sır-flake) | düzeltildi |
| K MANIFEST-staleness | ritüel | düşük (2F-false-alarm) | kural-teyitli |

Düzeltme-koşumları: ×3-2833P+902S-rc=0 · Xvfb-22-grup-hata=0-(3728P+7S) ·
CI-YEREL-script-içi-4/4-İLK-KEZ-yeşil (aday-124-bitek-§7; dis-rapor-124-fin).
yt-1: node --check-✓; Electron-smoke-kullanıcı-makinesi.

---

## HATA L (2026-11-28-ek; K-4) — "optional-real-OCR"-testinin yapısal-flakiness (H12-revize)

**1. Tanım:** `test_optional_real_ocr_from_image_only_pdf` gerçek-tesseract-
subprocess'ini 30-s-penceresiyle-koşturur ve metin-assert eder; yavaş-
ortamda (kullanıcı-Docker; INSTALL_OPTIONAL=1) tesseract-30s'te-bitmez.

**2. Hata-olmasaydı:** OCR-skip-mantığı ortam-hızından-bağımsız olurdu:
tesseract-gerçekten-çalışamıyorsa test SKIP-FALSE-ALARM-YOK; opsiyonel-test
sadece-gerçekten-kanıt-verebildiğinde koşardı.

**3. Gözlenen:** kullanıcı-Docker: `RuntimeError: Tesseract process timeout`
→ _try_ocr_fallback-''-döndü (sessiz-degradation-DOĞRU) → assert-RED →
1F (2828P+906S). Sandbox-x86_64: AYNI-test-yeşil (1P). → hata-KOD-DEĞİL,
test-tasarımı: ortam-hızına-bağlı-bileşen-assert'e-bağlanmış.

**Düzelme:** aday-125-önerisi (tesseract-hız-probesi→skip) — ONAYSIZ-
BEKLEMEDE (yama-onaysız-uygulanmaz-kuralı).

---

## HATA M (2026-11-28-ek; K-5) — test_manager appimage-testleri gerçek-`df`'i mock'lamıyor (yapısal-env-bağımlılık; +H13-kayıt-düzeltmesi)

**1. Tanım:** appimage-yolu-testleri (test_manager:43/:438/:475) docker'ı
fakebin ile mock'luyor; appimage()'ın 5GB-disk-guard'ı (pdf-chat.sh:341-360)
gerçek `df -Pk "$ROOT/dist"` okuyor — $ROOT/dist = pytest tmp_path →
/tmp-dosya-sistemi; küçük-tmpfs hostlarda <5GB → guard-RED → 3F.

**2. Hata-olmasaydı:** mock-testler host-disk-durumundan-bağımsız
deterministik koşardı (docker-gibi df-de-mock'lanmalıydı).

**3. Gözlenen:** kullanıcı-Docker: 3F ("mevcut ~2 GB", satır-418); sandbox
DENEY-B: 3F birebir-metin ("~0 GB", satır-426 --appimage / 418 --all);
DENEY-A (geniş-disk): 3P. Analist-2-teşhisi (/home-dolu+temizlik) bu-3-testi-
düzeltmez — guard /home'u-okumaz.

**Düzelme:** aday-126-önerisi (fakebin'e-sahte-df) — ONAYSIZ-BEKLEMEDE.
KAYIT-DÜZELTME: H13-önceki-hükmüm "5GB-metni-bizde-yok" = grep-kapsam-hatası
(repo-kökü-pdf-chat.sh-taranmamış); guard-ağaçta-VAR; sandbox-yeşili=disk-
bolluğu.

---

## HATA N (2026-11-28-ek; K-6) — aday-124 bant-tripwire'ının ortam-duyarlılığı (BU-AJANIN-HATASI; M/L-sınıfı)

**1. Tanım:** test_aday124_doldur_suresi_bandi `ms < 500` assert'i — 500ms
bandı yalnız sandbox-ölçümünden (test-bağlamı ~400ms) türetildi; kullanıcı-
makinesi (DPI-ölçeği 1.389 + donanım) _doldur-render'i %30-yüksekte-koşturur
→ 526.5ms → band-aşımı. Ortam-bağımlı-assert = HATA-M (df) ve HATA-L
(OCR-timeout) ile AYNI-yapısal-sınıf; bu-kez-kaynağı-benim-pin-tasarımım.

**2. Hata-olmasaydı:** bant-tripwire yalnız GROSS-regresyonu-yakalardı
(çok-saniyelik-donma); makul-ortam-farklılıkları (DPI/CPU) false-alarm-
üretmezdi.

**3. Gözlenen:** kullanıcı-Xvfb-grup-1: 1F+133P+2S; ERR-trap zinciri
--appimage/--run'dan-önce-kesti (ikinci-kez; K-4-OCR-ilk-kez). Faz-1
headless AYNI-ağaç-TAM-YEŞİL (2829P+906S) → regresyon-DEĞİL.

**Düzelme:** aday-127-önerisi (band-800ms + cross-machine-ölçüm-kayıtı) —
ONAYSIZ-BEKLEMEDE. Ders-duranlara: tripwire-bandı ≥2-makine-ölçümüyle
belirlenir (tek-makine-bandı = flaky-tohumu).

**K-7-2.-teyit (2026-11-28):** F-deterministik-kesinleşti (kullanıcıda-2/2:
526.5ms/505.7ms; hep-500-band-hemen-üstü; DPI-1.389-sabit). Flaky-DEĞİL —
ortam-sistematik-farkı. aday-127-(band-800ms)-tek-kalan-bloker; ONAYSIZ.
aday-125-(OCR-probe)-öncelik-DÜŞTÜ: 3-koşumda-1-flake-(2-üst-üste-yeşil).

**HATA-N-DÜZELTİLDİ (2026-11-28, aday-127):** band 500→800ms-uygulandı
(onay="Devam et"); K-7'deki-tek-bloker-örtüldü → 4.-zincir-koşumu-için-yol-
açık. Ders-duranlarda: tripwire-bandı ≥2-makine-ölçümüyle.

**HATA-L-DÜZELTİLDİ (2026-11-28, aday-125):** tesseract-hız-probesi-skip
(2s) uygulandı (onay="Devam et"); K-4-tipi-flaky-F-artık-yapısal-SKIP.
