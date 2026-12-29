# PDF Chat

PDF Chat, PDF belgelerini masaüstü arayüzünde açıp içerikleri hakkında sohbet etmeye, belge kütüphanesini ve oturum geçmişini yönetmeye yarayan bir Linux uygulamasıdır. Kullanıcı arayüzü Türkçedir.

## Hızlı başlangıç

Desteklenen yönetim ve derleme yolu Linux x86_64 üzerinde Docker Engine kullanır. Debian 13 hedeflenen ortamdır. Docker Engine ve çalışır bir X11/XWayland masaüstü oturumu gerekir.

```bash
git clone https://github.com/sevinsaygi3080-tech/pdf-chat.git
cd pdf-chat
./pdf-chat.sh --run
```

İlk çalıştırmada betik gerekli Docker imajını hazırlar. Uygulama penceresinde desteklenen bir sağlayıcıyı seçin, API anahtarınızı girin ve kullanılabilir bir model seçin. Sağlayıcı hesabı ve internet erişimi gerekir. Yerel kurulum adımları, belge iş akışları ve gizlilik açıklaması için [Türkçe kullanım kılavuzuna](docs/KULLANIM.md) bakın.

## AppImage oluşturma

AppImage'i bu makinede üretmek için:

```bash
./pdf-chat.sh --appimage
```

Varsayılan çıktı `dist/pdf-chat-<sürüm>-x86_64.AppImage` olur. `APP_VERSION` ayarlanırsa dosya adı bu sürüm değerini kullanır. AppImage boyutunu küçük tutmak için FastEmbed ONNX modeli pakete gömülmez; ilk kullanımda mevcut model indirme akışıyla (veya `--models` ile) kullanıcı verisine indirilir. Üretilen dosyayı çalıştırılabilir yapıp başlatabilirsiniz:

```bash
chmod +x dist/pdf-chat-<sürüm>-x86_64.AppImage
./dist/pdf-chat-<sürüm>-x86_64.AppImage
```

Depoda sabit bir indirme bağlantısı yoktur; yukarıdaki komut yerel derleme içindir.

## Sürüm paketleri (GitHub Release)

`v<APP_VERSION>` gibi bir sürüm etiketi push edilince `.github/workflows/release.yml` iş akışı çalışır. Önce `.github/workflows/tam-test.yml` tam test setini koşar; bu kapı yeşil olmadan paketleme başlamaz. Aynı tam test iş akışı haftalık olarak (Pazartesi 03:00 UTC) otomatik çalışır ve `Actions → Tam Test Seti → Run workflow` ile elle de başlatılabilir. İş akışı ayrıca runner ortamını (Docker, disk, Wine/EXE builder, uv, model önbelleği ve GitHub upload erişimi) `scripts/release_preflight.py` ile denetler; bu kontrol etiketten önce elle de `python3 scripts/release_preflight.py` olarak çalıştırılabilir. Ardından etiket sürümünün `APP_VERSION` değeriyle aynı olduğunu ve `dogrulama/derleme-meta.toml` kaydının etikete kaynak farkı olmadan dahil olduğunu denetler. Sonra AppImage ve Windows EXE paketlerini Docker ile derler. İki paketi GitHub Release sayfasına yükler:

- `pdf-chat-<sürüm>-x86_64.AppImage` ve `.sha256` dosyası
- `pdf-chat-<sürüm>-windows-x86_64.zip` (içinde `pdf-chat.exe` ve `_internal/` klasörü) ve `.sha256` dosyası

İş akışı elle de başlatılabilir (`workflow_dispatch`, girdi `etiket`). Manuel başlatmada `taslak` seçeneği açık release yerine taslak release oluşturur. Etiket push'unda taslak istenirse depo değişkeni `TASLAK_RELEASE=true` ayarlanır.

`.github/workflows/surum-butunlugu.yml` her pazartesi 05:00 UTC’de en son yayımlanmış sürümü indirir; `SHA256SUMS` ve zorunlu asset’leri doğrular, AppImage `--self-test` çalıştırır. Elle çalıştırmak için:

```bash
gh workflow run "Sürüm Bütünlüğü" -f etiket=v<APP_VERSION>
```

Yarım kalan bir yayını onarmak için iş akışını `onarim=true` ile çalıştırın:

```bash
gh workflow run "Sürüm Paketleri" -f etiket=v<APP_VERSION> -f onarim=true
```

Onarım modunda mevcut AppImage/EXE asset'leri korunur, yalnız eksik paketler derlenip yüklenir; ardından release belgeleri ve API doğrulaması yeniden çalıştırılır.

Derlemeden sonra `scripts/appimage_denetle.py` AppImage içinde zorunlu dosyaları, `__pycache__`/`.pyc` bulunmamasını ve 256 MiB üst boyut sınırını denetler. Yükleme, `scripts/release_yukle.py` üzerinden yeniden denemeli yapılır; her dosyanın yükleme öncesi ve sonrası boyutu ile SHA-256 özeti GitHub API'den doğrulanır. İş akışı `scripts/release_dogrula.py` ile release durumunu ve tüm asset'leri son kez denetler; eksik veya yarım kalan yükleme işi kırmızıya çevirir. Release’e ayrıca toplu `SHA256SUMS`, CycloneDX SBOM (`pdf-chat-<sürüm>-sbom.cdx.json`) ve provenance kaydı (`pdf-chat-<sürüm>-provenance.json`) eklenir.

EXE yüklenmeden önce duman testi koşar: `scripts/exe_duman.sh` imaj içinde xvfb + wine ile EXE'yi açar. Günlükte "Zeyrek hazır" ve "Sistem veri preloader tamamlandı" satırları yoksa iş akışı durur ve release oluşmaz.

EXE'yi elle derlemeden önce `bash scripts/exe_site_hazirla.sh` çalıştırın. Bu betik `build/py-site` klasörünü hazırlar; `Dockerfile.exe` bu klasörü kullanır. GitHub Actions bu adımı kendisi yapar.

`main` dalı korumalı olduğu için sürüm hazırlığı `--pr` ile ayrı bir daldan
PR olarak açılır. Komut `origin/main` tabanlı `surum/v...` dalını oluşturur,
sürüm ve meta commit'lerini hazırlar, yalnız dalı push eder:

```bash
python3 scripts/surum_yayinla.py v<YENI_SURUM> --pr
gh pr create --fill --base main
```

Release PR'ını squash veya rebase değil **merge commit** ile birleştirin;
aksi halde etiketin gösterdiği commit `main` geçmişinde kalmaz. PR zorunlu
kontrollerle yeşile gelip birleştikten sonra etiketi push ederek release iş
akışını tetikleyin:

```bash
git switch main
git pull --ff-only origin main
git push origin v<YENI_SURUM>
```

`--pr` yalnızca temiz `main` dalından çalışır ve uzak sürüm dalı varsa
durdurur. `--no-push`, dal ve etiketi hazırlayıp push etmeden bırakır. Dal ve
etiketi elle hazırlamak için `python3 scripts/surum_etiketle.py v<APP_VERSION>`
kullanılabilir.

Meta commit'i etiketten önce geldiği için etiket ağacı yayımlanan
artefaktların BUILD-COMMIT kaydını birebir taşır; release iş akışı da derleme
sırasında paketlere bu kayıtlı commit'i damgalar. Hiçbir şeyi değiştirmeden
planı görmek için `--dry-run` ekleyin.

Actions kotası veya kesintisi nedeniyle iş akışı çalışmazsa aynı sürümü yerelden yayımlayın:

```bash
GITHUB_TOKEN=... python3 scripts/yerel_release.py v<APP_VERSION>
```

Betik etiketi doğrular, AppImage ve Windows EXE paketlerini gerekirse paralel olarak Docker ile derler, `.sha256` dosyalarını üretir ve GitHub Release'ini REST API üzerinden oluşturup tüm paketleri yükler. Derleme önbellekleri varsayılan olarak `~/.cache/pdfchat` altında kalıcı tutulur; `PDFCHAT_CACHE_DIR` ve `PDFCHAT_MODEL_CACHE` ile paylaşılan bir konuma yönlendirilebilir. Windows EXE derlemesi için konakta Python/pip/uv ve Wine derleme imajı gerekir. `--dry-run` yalnız doğrulayıp planı yazar.

## CI ve doğrulama

Depo iki CI katmanı kullanır:

- **GitHub Actions — `CI`**: Her push ve PR'da secret scan, `MANIFEST.sha256` doğrulaması, sürüm etiketi doğrulaması (`Release dry-run` işi), `actionlint` workflow doğrulaması ve duman testlerini koşar.
- **CircleCI — `checks`**: Hızlı geri bildirim için ruff, manifest/secret scan ve odaklı release testlerini çalıştırır.

Uzun doğrulamalar self-hosted `armut-pdfchat` runner'ında zamanlanır:

- **Tam Test Seti**: Haftalık (Pazartesi 03:00 UTC) ve her sürüm öncesi zorunlu kapı olarak tüm test setini koşar; `Actions → Tam Test Seti → Run workflow` ile elle başlatılabilir.
- **Sürüm Bütünlüğü**: Pazartesi 05:00 UTC'de en son yayımlanmış sürümün asset'lerini, `SHA256SUMS` dosyasını, API SHA-256 özetlerini ve AppImage `--self-test` sonucunu doğrular.
- **Runner Sağlık Kontrolü**: Her 10 dakikada bir kuyruğu denetler; 10 dakikadan uzun bekleyen iş varsa `Runner sağlık uyarısı` issue'su açar.

`main` dalına doğrudan push kapalıdır; değişiklikler PR ve zorunlu kontrollerle birleştirilir. Güncel eksiksiz sürüm `v3.18.0`'dir; `v3.16.0` ve `v3.17.0` için eksik release kayıtları kaldırılmıştır, Git etiketleri korunur. Ayrıntılar için [Sürüm Yayını Runbook'u](docs/SURUM-YAYIN-RUNBOOK.md).

## Belgeler

- [Kullanım kılavuzu (Türkçe)](docs/KULLANIM.md) — ilk açılış, PDF ve oturumlar, gizlilik, dışa aktarma, sorun giderme.
- [Sürüm yayın runbook'u](docs/SURUM-YAYIN-RUNBOOK.md) — sürüm çıkarma, yedek yayın ve yayın sonrası doğrulama adımları.
- [Komut satırı man sayfası](man/pdf-chat.1) — `pdf-chat.sh` yönetim komutları.
- [Tarihsel geliştirme günlüğü](dogrulama/README-gelistirme-arsivi.md) — önceki README'deki dahili geliştirme notları.

## Lisans ve üçüncü taraf bildirimleri

Yazılımın lisans koşulları [`LICENSE`](LICENSE) dosyasındadır; lütfen kullanmadan önce okuyun. Üçüncü taraf bileşenler kendi lisanslarına tabidir; paket ve lisans ayrıntıları [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) dosyasında yer alır. Bu bildirimler ve lisans dosyaları yazılımla birlikte korunmalıdır.

## Proje

Kaynak kodu ve proje geçmişi: [sevinsaygi3080-tech/pdf-chat](https://github.com/sevinsaygi3080-tech/pdf-chat).

<details>
<summary>Bakım ve taşınabilirlik notları</summary>

### Ollama: yerel vs cloud

Varsayılan Ollama tabanı `https://ollama.com` bulut servisidir. Yerel bir Ollama
kurulumuna geçerken `ollama_base_url` ayarını veya
`PDFCHAT_OLLAMA_BASE_URL` ortam değişkenini kullanın; örnek adres
`http://localhost:11434`'tür. Docker içinde çalışan uygulamada `localhost`
konteyneri belirtir; ana makineden erişim için konteynerden erişilebilir bir
adres gerekir. Bu davranışın gizlilik/onay istisnası için aday-92 D2 notuna
bakın.

## aday-115 — paket bakımı

Çalışma zamanı için gereken varlıklar derleme zamanında hazır olmalı ve
varlığı kontrol edilebilmeli; Sessiz-çökme yasaktır. Nuitka ikilileri için
bu varlık kuralı geçerlidir.

## aday-118 — ikili dosya yolu

Nuitka ikililerini yalnız ASCII yolda çalıştır; `pdfchat-bin` bu kuralı
test etmekte kullanılan örnek addır.

### Codespaces

Codespaces derlemesi için `docker-in-docker` ortamı gerekir ve depo önce
GitHub'a `git push` edilmelidir; desteklenen örnek komut `./pdf-chat.sh --exe`
olup Nuitka+MSVC Codespaces'te yoktur.

</details>

## Aday-geliştirme kayıtları (arşiv; en yeni ilk)

## aday-140 (2026-12-12): birlikte-koşum aday-92 kırmızıları + aday-91 pypdf toplama hatası
Kök neden: App penceresinin destroy() yolu, global _DIS_AKTARIM_ONAYI ve _YALNIZ_YEREL_ONAYI köprülerini bırakmıyordu; yıkılan kökün bound-method kalıntıları sonraki testlerin aday-92 kapısında ölü pencereye gitti. destroy() artık yalnız kendi köprüsünü bırakır. aday-91 için pypdf ve pypdfium2 bu makinede eksikti; requirements.txt pinleriyle kuruldu, kod kusursuzdu.

## aday-139 (2026-12-12): uzak kopyayla uzlaşma
Uzak 4 commit birleştirildi. Uzak özet: belgeli KVKK onayı (sohbet/belge), markdown dışa aktarım, gizlilik durumu etiketi, açılışta PDF listesi düzeltmesi, CI ve sade README + docs/KULLANIM.md. Yerel zincir işleri korundu: sağlayıcı zinciri belgeli gizlilik bağlamını her halkada taşır; akış düşüşü belge bağlamı içinde çalışır. LICENSE yerel imzayla kaldı. MIN_SIZE 680: uzak gizlilik kontrolleri alt-şeridi büyüttü.

## aday-122 — senkron-paket: man/TRY400/ölü-kod + np-parite (DIŞ-ANALİZ-14, 2026-11-25)
ruff-kapısı-yeşil (TRY400: `exc_info=True`); man sayfalarında `.nf` içinde
'.'-ile-başlayan örnek komutlar `\&` önekiyle korunur (troff-artık-yutmuyor;
.gz yenilendi); `test_aday105` stderr + boşluk-normalizasyonuyla-sertleşti;
merged'da-ölü-return-kalktı; `numpy` artık-koşulsuz (fastembed-yok-yolda
NameError-yok); dummy `SemanticIndex._pages` property-(arayüz-paritesi).
Harici-analizin-hash-kanıtıyla-birebir-uyumlu; kullanıcı-makinesiyle-birleşim.

## aday-121 — stream-yanıt-bütünlüğü + log-gerçekleri (DIŞ-ANALİZ-13, 2026-11-19)
`finish_reason` taşıyıcı artık **thread-local** (çapraz-istek sızıntısı kökten
kapandı; parser→tüketici aynı-worker zinciri kanıtlandı) — aday-85a temizlik
ruhu korunur. Log-handler seviyesi `PDFCHAT_LOG_LEVEL` ile senkron (DEBUG
artık görünür). Kullanıcı-veri-dizini oluşturulamazsa geçici-dizine-düşüş
artık **loglu** (sessiz-veri-kaybı-yok). Harici-öneri "pypdfium2→PyMuPDF"
REDDEDİLDİ: aday-91 F6 shim-kararı (negatif-pin). **Kullanıcı-makinesi-doğrulaması (2026-11-24):** 2825P+903S headless + 3718P+10S Xvfb + AppImage-3.12.0-7-duman-OK + canlı-aday-120b-döngüsü (bırakma→HIT→geri-aktifleşme) — dis-rapor K-1.

## aday-120b Aşama-3 — imza-kapısı + LOUD + tekrarlanabilir-bench (2026-11-19)
Bırakma artık disk-cache'in pipeline-imzasını bellekteki-indeksle-karşılaştırır
(bozuk/eski-cache → ERTELE; ~20 s-rebuild-koruması); `_deserialize_index`
tüm-None-nedenlerini loglar; `bm25_bench.py --disk` restore-kanıtını betikten
üretir; GUI-grup xvfb-koşumu kabul-listesinde. Genel-in-flight-guard
kapatıldı (Aşama-4 envanteri: yarış-yok). Semantik-bırakma adayı Aşama-5
ölçümüyle DÜŞÜK-DEĞERLİ bulundu ve KAPATILDI (kod değişikliği yok; bkz.
aday-120b belgesi Aşama-5).

## aday-120b — pasif-indeks-bırakma (Aşama-1 ölçüm + Aşama-2 yama-B, 2026-11-19)

**Ölçüm-kanıt:** gerçek-tez-PDF (130 sayfa/499k-karakter): BM25-rebuild
**19.837 ms** — harici-analist'in "~50 ms" iddiası ~400× yanlış.
Disk-restore **595.7 ms** (HIT×3) → **33×-kazanç** → bırakma-kararı kilitli.
**Aşama-2 yama-B:** `_release_passive_indexes` (aktif-asla-bırakılmaz;
disk-cache-yoksa-ERTELE; in-flight-guard; metalar-kalır; loglu) + switch-hook
(geçişte-eski-aktif-bırakılır; pasif-belgeye-dönüşte standart-boru-hattı-
geri-yükleme) + düşük-RAM-tick-LRU + LOUD-rebuild-log (sessiz-20s-yasak) +
2×docstring-50ms→0.6s. `scripts/bm25_bench.py` ile ölçülebilir;
`PDFCHAT_MEMORY_DEBUG=1` → VmRSS-eğrisi-logu.

# PDF Chat — Debian 13 için tek yönetim betiği

`pdf-chat.sh` Docker imajını oluşturur, testleri çalıştırır, Docker içinde AppImage üretir ve istenirse Docker uygulama penceresini açar. Betik proje klasöründeki Dockerfile, `src/`, `scripts/` ve `tests/` dosyalarını kullanır; tek başına taşınmaz. Eski betikler sadece referans için `legacy/` içindedir.

## Dış-rapor-9 doğrulandı (2026-11-12): istisna-işleme taraması GERÇEK — yama-seti onay-bekler

53-dosya-AST-analizi-doğrulandı: sayısal-çekirdek-birebir (sessiz-pass
**105/105-EXACT**, geniş 348/349, çıplak-0), S1'in-10-satır-adresi-DOĞRU
(öneri-snipet-bizim-kodla-harfiyen), ExceptionManager-tip-miss **CANLI-
kanıtlandı** (VerifiedPlanPreflightError→ERROR-miss; ValueError→WARNING),
S4-donma-yolu-GERÇEK (blocking-readline + doğrulanmamış-reshape), assert/
main-try/ruff-iddiaları-EXACT. Düzeltmeler: S3-satır-örneklerinin-yarısı-
yanlış-adres; ocr-chmod-tehdidi-büyütülmüş (umask-eklemez); kimlik-iddiası-
kısmen-bayat (hardening-zaten-var); "24.693-satır"→gerçek-55.738. **aday-66
öneri-seti onay-bekler** (S1-log'ları+yedek-key-leak-kapatma,
ExceptionManager-isinstance, assert→raise, embed-timeout+validate,
exc_info-kapısı). Detay: dogrulama/dis-rapor-9-dogrulamasi-20261112.md.

## aday-80/81-test-düzeltmesi (2026-11-14): Docker --test 2F — pytest-8/9 caplog farkı

Kullanıcının Docker-içi `--test` koşumu 2F verdi (caplog.text boş ama kayıtlar
stderr'de). Empirik-kanıt: aynı testler sandbox-pytest-9.2.0'da yeşil, Docker'ın
requirements'tan kurduğu pytest-8.4.2'de kırmızı — pytest-9 caplog'u `propagate=False`
olan "pdfchat" logger'ına da bağlanıyor; pytest-8 yalnız root'a bağlanır (v44 L106
`log.propagate = False`). Çözüm, aday-67'nin zaten yazılı kuralına döndü:
**caplog yerine logger'a doğrudan geçici handler** (kod-değişikliği yok, yalnız test).
pytest-8.4.2'de 24P ✓, pytest-9.2.0'da 28P ✓. Yeni ders: sandbox-pytest-9 ≠ Docker-
pytest-8; log-assertlerinde aday-67 kuralı zorunlu, yeni suite Docker `--test` ile de
koşulmalı. Aynı kullanıcı oturumu semantik-cache HIT kanıtını da getirdi:
`semantic indeks cache HIT (7038.0 ms)` — 940s rebuild → ~7s yükleme.

## aday-82a (2026-11-14): Dockerfile devam-satırı-yorum hatası (kullanıcı-build-kanıtı)

Kullanıcı `INSTALL_OPTIONAL=1 ./pdf-chat.sh --run` çıktısı: `dockerfile parse error
on line 16: unknown instruction: &&`. Kök: aday-82 Dockerfile düzenlemesinde
`fi \  # aday-82: …` biçiminde devam-satırı sonrasına yorum eklenmişti — Dockerfile'da
satır-ortası `#` yorum değildir ve `\` sonrası metin satır-devamını bozar. Yorum
kendi satırına taşındı; `tests/test_aday82.py`'ye kalıcı lint-testi eklendi
(`\`-sonlu satırda yorum-yasak + açık-devam yokken `&&/||` yasak). Dockerfile'da
artık her devam-satırı lint'li; TAM-HEADLESS 2609P+878S 0-F. Not: Dockerfile'da
satır-ortası `#` yalnız RUN-blokunun SON satırında (shell'e gider) güvenlidir.

## aday-84 (2026-11-14): ana-pencere alt-şeridi ekran-dışı sorunu (A+B yaması)

Kullanıcı bildirimi üzerine ölçüm-kanıtıyla çözüldü (Xvfb 1366×768 @100dpi):
pencere 1280×820 ekrandan yüksekken kenar-çubuğu istenen-toplamı 987px'ti —
PDF-listesi altındaki ayırıcı çizgi, bilgi/token satırı ve Sayfa/Kelime/Karakter/
Mesaj kartları ekran-dışına düşüyordu. Yama (onaylı A+B): pencere açılışta
ekrana sığdırılır (min(config, ekran−40)); PDF-listesi tek esnek (weight'li)
satır oldu; işlevsiz 200px filler kaldırıldı; istatistik kartları doğal
boyutuna indirildi (aday-84a: sabit-68 bantta kart-desired-200 taşması ~200px
dev-kart boyuyordu → çerçeve+kartlar min-desired, satır = kart-doğal ~42-66px).
Sonuç (ölçüm): alt-şerit her pencere-boyutunda
görünür; liste dar-pencerede scroll'lu. Testler: tests/test_aday84.py (5).
Kanıt: dogrulama/aday84-alt-serit-ekran-disi-20261114.md.

## aday-84b (2026-11-15): istatistik kartı hâlâ fazlaydı — kart 66→33 px

Kullanıcı-görsel-bulgu: 84a-sonrası kartlar hâlâ fazla yüksek. Kök-sebep
(Xvfb-probe + ekran-görüntüsü): CTkLabel-varsayılanı height=28 — 13/8 pt metin
~17/10 px isterken iki etiket kartı 66 px'e dolduruyordu (alt-yarı boş dolgu).
Yama: değer/başlık etiketlerine height=15/10 + pady-3 → kart doğal 33 px
(%-50 küçülme; metin tam görünür, kırpma-yok). Sabit-bütçe 635→600 px
(84-öncesi 987 idi). Pin: tests/test_aday84.py test_b2b (toplam 6 test).

## aday-86 (2026-11-15): sayfa-başı OCR netleştirme + Sürüm-2.2 filtre portu

"Belli bir sayfayı/ilgili tabloyu OCR ile netleştirme" artık OCR dizin
akışında standart: her hedef sayfa tesseract TSV (kelime+kutu+güven)
ile okunup, Drive "Sürüm 2.2 - OCR Filtresi" mantığının saf-Python portuna
(pdfchat_ocr_filtre.py) girer — adaylar PDF'in yerel metin kutularıyla
mekânsal eşleştirilir; grafik yanılgıları, yalnız-sembol satırları ve
düşük güvenli çöpler filtrelenir; ham adaylar saklanır, "Otomatik" kapsam
yeterli eşleşme yoksa tüm sayfaya döner. Önbellek imzası filtre sürümünü
içerir (eski OCR önbellek dosyaları aynen kalır). v44'e kod-dokunuşu yok;
tek-sayfa netleştirme = "OCR dizini oluştur" akışının target_range yolu.
Testler: tests/test_aday86.py (10; gerçek-tesseract entegrasyonu dahil).

## aday-86c (2026-11-15): belge-doğrulama katmanı + tarama-OCR filtresi

Fatura/dekont/sözleşme hattı için: OCR-metni artık IBAN (mod-97), TCKN
(iki mod-10 kontrolü), tutar-biçimi (TR/EN ayraç düzenleri) ve tarih-mantığı
açısından denetlenir — **yalnız-bayrak, sessiz-düzeltme-yok**: metin değişmez,
şüpheliler raporda + ilerleme satırında ("N şüpheli alan") ve logda. TCKN
yalnız bağlam-satırında (TC/Kimlik/Vergi) yakalanır; sıradan 11-haneli
numaralar gürültü yapmaz. Yükleme-zamanı tarama-OCR yedeği de filtre
katmanından geçer: ikinci geçiş TSV ile; %-60 alfanumerik-oran guard'ı
filtre aşırı gizlerse ham metni korur (asla-daha-kötü-değil). OCR-önbellek
şeması değişmedi — mevcut önbellek dosyaları geçerli. UI'da sarı-bayrak
göstergesi ayrı adaydır. Testler: test_aday86.py toplam 17.

## aday-87 (2026-11-15): kenar-çubuğu yalnız-aktif-PDF + kütüphane görüntüleme seçimi

Kenar-çubuğundaki PDF listesi artık yalnız AKTİF dosyanın satırını gösterir
(tam liste kütüphane panelinde); dosya değiştirmede yeni aktifin satırı
garantiye alınır. Kütüphane panelindeki "Görüntüle" artık seçim-diyaloğu
açar: Metin Görünümü / Görsel Görünüm (doğal raster — zoom, 64 MB önbellek,
arka-plan render) / HTML Görünüm. Görüntüleyici motoru PyMuPDF; PDFium kolu
istenirse ayrı aday. Testler: test_aday87.py (3 pin + 1 GUI).

## aday-88 (2026-11-15): görsel-arama/seçim + HTML başlıkları

Görsel Görünüm'e arama geldi: araç çubuğunda arama kutusu (Enter), ‹/›
gezinme ve eşleşme sayacı — eşleşmeler sarı kutularla görüntünün üzerine
baked edilir (iki görüntü modunda da çalışır; PIL yoksa kutusuz görüntü
asla bozulmaz; sayfa değişiminde arama otomatik tazelenir). "✎ Seçim modu"
düğmesi görüntüyü canvas'a alır: sayfa üzerinde sürükleyerek metin seçilir
(kelime-kesişimi, okuma sırası) ve kopyalanır. HTML Görünüm'de başlıklar
artık gerçek h1-h4/strong etiketleri: font-boyutu/kalınlık analiziyle
gövde-boyutuna göreli eşikler (sezgisel). Testler: test_aday88.py (7).

## aday-85 (2026-11-15): dış-analiz-11 hata-yönetimi bulguları (85a+b+c+d)

Kullanıcı-getirilen statik-denetimin 4 bulgusu kod+çalışma-zamanı-kanıtıyla
sınandı (2 kanıtlı, 1 kısmen, 1 bilinçli-takas; ayrıntı:
dis-rapor-8 DIŞ-ANALİZ-11 §). Onaylı yamalar: **85a** finish_reason artık
istek-başında temizleniyor (`_clear_last_finish_reason` +
`_worker_streaming` tepesi) — akış pop'suz kesilirse bayat değer bir
sonraki yanıta taşınıp yarım-yanıt uyarısını bastıramaz (çalışma-zamanı
kanıtıyla: bayat-'stop' uyarıyı False'a düşürüyordu); **85b** UI-bildirim
hook'u korumalı — fırlatan hook asıl hatayı gölgelmez, fallback'e
ulaşılır ve bildirim-hatası loglanır; **85c** fallback-stratejisi hatası
loglanır (`log.exception`, davranış aynı); **85d** ortam-kur.sh pytest
pini `>=8,<9` = Dockerfile ile birebir (sürüm-paritesi; canlı kanıt:
pytest-9 venv'de 1 test skip, pinli-8.4.2'de koşuldu). Testler:
tests/test_aday85.py (4). Koşum: headless 2617P+879S-0F; Xvfb 3488P+8S-0F.

## aday-83 (2026-11-14): v44 sessiz-except tam-temizliği (T1+T2+T3)

aday-81'de "sonraki-oturum-adayı" olarak işaretlenen v44-33-aday taraması açıldı;
guard-yöntemiyle gerçek-sayım **v44=55 / toplam=79** (aday-81'deki "33" tanımsız-
ölçümdü — düzeltme-kaydı raporda). Kullanıcı onayıyla üç-katman:

- **T1 (50 site):** Tk/UI yaşam-döngüsü (35), temizlik-yarışı (12), tkinterweb iç-API
  (3) — her sessiz `pass`'e tek-satır gerekçe-yorumu; davranış değişmez.
- **T2 (4 site):** geniş `except Exception` daraltıldı — after_cancel / lift+focus_set /
  dialog.destroy → `(RuntimeError, tk.TclError)`; buton-configure → `tk.TclError`.
- **T3 (1 site):** `_stop_streaming`'deki `except AttributeError` attr-set çevresinde
  fiilen ölüydü (msg_area yalnız `__init__`'te atanıyor) → `msg_area` None-guard'ı.

`tests/aday66_sessiz_except_izinli.json`: v44 55→0, toplam 79→24 — aday-66 guard-hattı
artık v44'te sıfır-üstünü reddeder. Yeni `tests/test_aday83.py` 5 test. TAM-HEADLESS
2608P+878S 0-F; hedefli Xvfb 46P+1S. Kanıt: `dogrulama/aday83-v44-sessiz-except-
taramasi-20261114.md` (55-satırlık site-tablosu + uygulama-kaydı).

## aday-82 (2026-11-14): PyPDF2→pypdf geçişi + Poppler→pypdfium2 raster-göcü

Dış-analiz (kullanıcı-getirilen) kod-kanıtı + web-doğrulamasıyla uygulandı:

- **EVRE-A — PyPDF2→pypdf:** Motor-zincirindeki ölü PyPDF2 fallback'i (fitz→PyPDF2→None;
  PyPDF2 hiçbir requirements'ta yoktu → import-crash garantili ölü dal) pypdf'e geçirildi
  (`from pypdf import PdfReader as _PypdfReader`). pypdf zaten requirements'taydı; yeni
  bağımlılık yok. PyPDF2 resmî olarak 2022'den beri deprecated, bakımı 2024'te bitti;
  halefi pypdf API-uyumlu.
- **EVRE-B — Poppler(pdf2image)→pypdfium2:** OCR-rasterization artık pypdfium2 ile
  (`PdfDocument → render(scale=dpi/72.0) → to_pil()`); thread-güvenliği için
  `_PDFIUM_REND_KILIDI` (threading.Lock). DPI-lever (PDFCHAT_OCR_DPI) korundu.
  pypdfium2: PDFium=Chrome'un PDF-renderer'ı, Apache-2.0/BSD, wheel-içinde — poppler-utils
  sistem-bağımlılığı kalktı (Dockerfile güncel).
- **Dağıtım-katmanı dolduruldu:** requirements-optional'a `pypdfium2>=4.30,<8`
  (pdf2image kaldırıldı); pdf-chat.sh 3-guard'ı pypdfium2+get_languages assert'li.
- **Kanıt:** Türkçe-gömülü-font (DejaVu) PDF ile pypdf-okuma + pypdfium2-render
  fonksiyonel testleri; tests/test_aday82.py 7 test. TAM-HEADLESS 2603P+878S 0-F.

## aday-81 (2026-11-14): hata-yönetimi çekirdeği pdfchat_errors'e taşındı

ExceptionManager ve yedi uygulama-hata-tipi artık bağımsız pdfchat_errors
modülünde (v44'ten birebir taşındı; adlar v44 üzerinden eskisi gibi
kullanılır). UI-bildirim kanalı hook ile bağlanır — davranış değişmez;
ileride yardımcı-modüller de aynı hata-yönetimini kullanabilir. Dış-analizin
on maddesi bu turda tamamen kapanmıştır. Tam test-turu 2596P 0-F.

## aday-80 (2026-11-14): bozuk-yanıt-kalkanı + başlangıç-sağlık uyarıları UI'da

Sağlayıcı 200 dönüp biçimi bozuk yanıt gönderirse artık ham KeyError yerine
temiz "geçersiz/boş yanıt" hatası üretiliyor (graceful-fallback'ler doğru
çalışır). Başlangıç sağlık-kontrolünde uyarı varsa pencerede durum-satırı
ile bildiriliyor (eskiden yalnız log'daydı). Getirilen dış-analizin test-
fikirleri davranışsal testlere dönüştürüldü: çıkış-kodu (çöküşte 1),
işçi-hatasının çağırana ulaşması, retry_after/neden-zinciri pinleri. Tam
test-turu 2590P 0-F.

## aday-79 (2026-11-14): Groq ölü-modelleri + PDF hata-sınıfları + UTF-8 hijyeni

Web-doğrulaması: Groq, llama-3.1-8b-instant ve llama-3.3-70b-versatile'ı
16.08.2026'da kaldırdı — bu iki model seçim-listesinden çıkarıldı; çağrıda
404 gelirse artık kesin nedeni ve güncel model-önerilerini söyleyen mesaj
gösteriliyor (eski yanıltıcı "Enterprise gerekir" notu düzeltildi). PDF
hatalarında PyMuPDF sınıflarıyla kesin eşleme: boş dosya "PDF boş",
bozuk dosya "PDF bozuk" mesajı verir (string-eşlemesi de korunur). Kod
tarafında encoding-siz metin-açma kalmadı. Tam test-turu 2572P 0-F.

## aday-78 (2026-11-14): hata-yakalama kümesi-1 — çökme-izi, çıkış-kodu, işçi-maskelemesi, ağ-çevirisi

Kullanıcının getirdiği dış-analiz kod-kanıtına göre doğrulandı ve onaylı
kısım uygulandı: (1) native çökmeler artık data/logs/crash.log'a ham yığın
izini yazar (faulthandler); (2) uygulama bir istisnayla kapanırsa çıkış
kodu 1 döner (eskiden her koşulda 0'dı); (3) LLM-önişlem işçisi dar-istisna
listesinin dışındaki hatalarda artık sessizce ölmez — gerçek neden çağıran
tarafda görünür; (5) özet-isteğinde ağ/zaman-aşımı hataları sınıflandırılmış
RetryableAPIError'a çevrilir (Groq-yoluyla tutarlı). Kod-dogrulamada dış-
analizin üç eksisi saptandı ve kayıtlara yazıldı; işlemci-olmayan iki dar-
tuple sitesi bilinçli olarak genişletilmedi. Tam test-turu 2565P 0-F.

## Xvfb-GUI turu (sandbox): 3429P, 0 hata (2026-11-14)

Son koşumlardaki tüm değişikliklerle (aday-75/76/77) GUI-tarafı testleri
tamamı yeşil: 16 grup × 10 dosya — üstelik kullanıcının docker-Xvfb aşamaları
(13. ve 14. koşum) da zaten 0-hata kayıtlıydı; locale-onarım adayı bu nedenle
gereksiz bulunup iptal edildi (ölçümsüz yama yok). Ders: uzun pytest-turlarında
--basetemp her zaman verilmeli (/tmp, RAM-tabanlı tmpfs; dolumu sqlite
"disk is full" yanılgısı yaratır).

## 17. koşum (2026-11-14): indirmeler bitti + üçüncü build + ilk sohbete kadar uçtan uca

aday-77 sonrası ikinci koşumda çeviri-paketleri "yüklü (atlandı, ağ
kullanılmadı)" — 315 MB'lık indirme bir-kerelikti ve yeni kalıcı-yerde
yaşadı. Semantik dizin üçüncü kez (en hızlı: 880 sn) kuruldu ve önbellek
artık ~/pdf-chat-data içinde: bundan sonraki her açılışta (klasör-silme
ritüelinde bile) cache'den yüklenecek. Koşumda ilk gerçek sohbete kadar
zincir uçtan uca çalıştı: niyet-çözümleme → bağlam-seçimi → Groq akışı →
oturum-kaydı (2 mesaj). Beklenen bir sonraki kanıt: aynı tez açılışında
"Semantic indeks cache'den yüklendi" + "cache HIT".

## aday-77 (2026-11-13): kalıcı data artık ~/pdf-chat-data'da — güncelleme-ritüeli güvende

Teşhis kesinleşti: paket güncellenirken klasör silinip taze açılıyordu ve
data (önbellek, oturumlar, anahtarlar, çeviri-paketleri) altı kez yok oldu.
Betik artık veriyi proje-DIŞINDA tutar (~/pdf-chat-data; PDFCHAT_DATA_ROOT
ile değiştirilebilir): klasörü silip taze zip açmak artık ZARARSIZ. İlk
koşumda eski proje-içi data (varsa) mv ile yeni yere taşınır — hiçbir şey
silinmez. Uygulama-davranışı değişmez; Dockerfile/AppImage aynen.

## 16. koşum: ikinci tam-build (çıplak) + aday-76 kanıtları üretimde (2026-11-13)

Aynı belge bu kez timeout-değişkeni olmadan açıldı: 1800-sn kurban gelmedi,
build 1355,5 saniyede tamamlandı — aday-75, env-desteksiz koşumda da stabil.
aday-76'nın yeni INFO-kanıtları log'da: bm25 önbelleği 2,9 MB, semantic
önbellek 4,5 MB diske yazıldı (dosya-adları iki koşumda birebir aynı →
anahtar deterministik). Gürültü-polish de göründü (batch kayıtları 64'te
bir). Tek sorun: data altıncı kez sıfırdan başladı ve 15. koşumun
önbelleği bu yüzden bulunamadı — betik data'yı kalıcı bağlıyor; silme
kullanıcı-tarafındaki güncelleme-ritüelinden. Güncelleme ritüeli
'unzip -o pdf-chat-debian13-ikinci-kaynak.zip -d ~' olursa önbellek
kalıcı olacak ve aynı belge saniyeler içinde açılacak.

## 15. koşum: SEMANTİK BUILD İLK KEZ TAMAMLANDI (2026-11-13) + aday-76

aday-75 paketiyle semantik dizin kullanıcı makinesinde ilk kez baştan sona
kuruldu: 18 dilim, 4373 segment, 23 dakika 11 saniye — iki düzeltmenin
(aday-73 boş-son, aday-75 boru-desync) üretim-kanıtıyla. Bu belge için
artık build bir daha YAPILMAYACAK: aynı dosyanın bir sonraki açılışında
"Semantic indeks cache'den yüklendi" bekleniyor (saniyeler içinde). aday-76:
önbellek-yazımının görünür kanıtı ("indeks cache diske yazıldı: ...") +
telemetri-gürültüsünün azaltılması. Veri klasörü bu turda da sıfırdan
kuruldu; güncelleme için yalnız 'unzip -o' yeterli (data korunur).

## aday-75 UYGULANDI (2026-11-13): semantik donmaların ANA KÖKÜ — boru-tampon desync

aday-74 markörleri teşhisi kesinleştirdi: çocuk boş-sonu boruya YAZMIŞtı ama
ana-taraf "boş-son alındı" kaydını HİÇ görmüyordu; kurban her koşumda grup-2
okumasından TAM 1800 saniye sonra geliyordu. Kök: eski select + BufferedReader
okuma-yolunda, ~260 KB'lik grup-satırını okurken sonraki satır da Python'un
kullanıcı-alanı tamponuna çekiliyor; sonraki select çekirdek-borusunu BOŞ
görüp 1800 sn falso-bekleyip kurban ediyordu. Fix: ham-fd satır-okuyucu
(select + os.read + kendi tamponumuz) — desync kökten yok. Gerileme-testi
üretim-senaryosunu deterministik taklit eder; gerçek-çocuk+havuz zinciri 300
metinde tüm markörlerle doğru çalıştı; tam headless 2552P 0-F. Paket yenilendi.
Beklenti: build ~18-20 dakikada tamamlanır ve önbellek kalıcı olur.

## 13. koşum: aday-73 fix üretime doğrulandı + aday-74 teşhis-markörleri (2026-11-13)

Tarihî ölüm-sınırı aşıldı: 256'lık ilk dilim "biçimi geçersiz" OLMADAN
tamamlandı (aday-73 kanıtlandı). Yeni bulgu: dilim-2 isteği hiç gitmedi —
donma havuz/SharedEmbedding katmanında (çocuk sağlıklı; resolver sorunsuz).
aday-74: dört teşhis-markörü eklendi (havuz-kilidi bekleme, havuz-milestone,
boş-son-alındı, dilim-tamamlandı); gerçek zincir sınavında hepsi doğru
sırayla tetiklendi. Sonraki koşumda eksik-markör donma-katmanını kesin
gösterecek. Veri: yine sıfırdan kuruldu — güncelleme için yalnız
'unzip -o' yeterli (data korunur).

## aday-73 UYGULANDI (2026-11-13): semantik build'in tüm koşumlardaki ölüm-köğü

aday-71 telemetrisi suçluyu gösterdi: 256'lık ilk dilim tamamen gömülüp
"Semantik build: 256/4373" yazıldıktan hemen sonra "embedding yanıtı biçimi
geçersiz". Kök: dilim boyu yanıt-grubunun (128) katına denk gelince çocuğun
gönderdiği MEŞRU boş-son mesajı ({adet:0, son:True}) eski sıkı doğrulamada
reddediliyordu — her büyük belgede build daima ilk dilimin sonunda ölüyordu.
Fix: boş-son grubu geçerli sayıldı; bozuk-yanıt reddi aynen korundu. Kanıt:
gerçek çocukla 300 metin (256+44) artık tamamlanıyor; tam headless 2547P 0-F.
Beklenti: kullanıcı makinesinde build ~19-20 dakikada bitecek ve önbelleğe
yazılacak.

## aday-72 UYGULANDI (2026-11-13): kaynak-sayfa (S.N) düğmesi yarışı düzeltildi

Kullanıcı bildirimi: yanıt altındaki S.N düğmesiyle sayfaya gidip yer imi
ekledikten sonra başka bir S.N'e basınca görüntüleyici im-koyulan (son okunan)
sayfaya dönüyordu. Kök: kapalı görüntüleyici S.N ile açıldığında "son okunan
sayfaya geri yükleme" ile atlama yarışıyordu (canlı kanıt: 3 denemede 1 ezilme).
Düzeltme: atlama-son-tarihi + pencere-başı durum-sıfırlama + restore'un
kesin-vazgeç kuralları. S.N artık daima istenen sayfayı açar; geri-yükleme
yalnız normal açılışta çalışır. Tam headless 2541P 0-F; yarış-E2E testleri
Xvfb'de yeşil. Paket yenilendi (aşağıda).

## Semantik önbellek kanıtlandı (2026-11-13)

Build → önbelleğe yazma → yeni açılışta "cache'den yükleme" zinciri gerçek
gömmeyle doğrulandı: 36 parça 3.5 sn'de gömüldü, önbellek dosyası yazıldı;
yeni süreç aynı önbelleği 1.7 sn'de yükledi. Yani bir kez (~20-25 dakika,
belge büyüklüğüne göre) bekleyip dizini tamamlattıktan sonra önbellek kalıcı
olur; sonraki tüm açılışlar saniyeler içinde yükler ve data-koruyucu paket
güncellemeleri bu önbelleği korur.

## Paket yenileme — data klasörü korunur (2026-11-13)

Her katmanda yoklama vardır: var olan çeviri paketi ("yüklü, atlandı, ağ
kullanılmadı"), modeller, config/anahtarlar, BM25 ve semantik önbellek yeniden
indirilmez/yeniden kurulmaz. Paket zip'i data klasörünü içermez (pakete data
açıkça hariçtir) — bu yüzden kod güncellemesi için rm -rf GEREKMEZ:

    unzip -o pdf-chat-debian13-ikinci-kaynak.zip -d ~

yalnız değişen kod dosyalarını ezer; data (anahtarlar, oturumlar, yer imleri,
okuma konumları, önbellekler) aynen kalır. rm -rf yalnız kaynak dosyası SİLEN
turlarda gerekir; o zaman da data'yı önce kenara taşıyıp geri koyun.

## aday-70 UYGULANDI (2026-11-13): görüntüleyici anlık sayfa izleme + yer imi düzeltme

Kullanıcı bildirimi ("yer imi listede gösterip sonra göstermiyor" + "butonda
son yazıyor") köklenip düzeltildi: (1) görüntüleyici artık açılışta son okunan
sayfaya kendisi atlar; (2) kaydırma sırasında anlık sayfa 500 ms'lik izleyiciyle
takip edilir (atlamalar hassas-pinle kesin kalır); (3) yer imi listesinde sayfa
düzenlenebilir — "Git" kaydedip gider; (4) kapanış konumu izlenen sayfadan
yazılır; (5) kısayol butonu "⌂ Son okunan: s.N" olarak netleşti. Tam headless
2540P 0-F; Xvfb tüm gruplar 0-F (ağır grupta 4'lük parça). Paket yenilendi
(aşağıda). Yer imleri hiç diskte kaybolmuyordu; sorun bayat konum okumasıydı.

## 10. KOŞUM sandbox fazı (2026-11-13): aday-68+69 paketi doğrulandı + kritik pin yakalandı

Tam headless 2537P + 875S, 0-F (137.5 sn). İlk koşumdaki tek hata: test_pdf_viewer
eski tek desen kaynak pinini sabitliyordu; aday-69 arayüzüne güncellendi. Kritik
yakalama: bu düzeltme yüklenen pakette yoktu; kullanıcı Docker testi tam bu hatayı
alacaktı. Paket yeniden kuruldu (yeni sha, aşağıda). Xvfb tüm gruplar 0-F (ağır
grupta 4'lük parça deseni). appimage/run kullanıcı tarafında.

## aday-69 UYGULANDI (2026-11-13): HTML-görüntüleyici sayfa-jump düzeltildi

Kullanıcı-bildirimi (sayfa-2 seçiminde görüntüleyici sayfa-23'te kalıyordu)
kökü: dönüştürücü-CSS'teki text-transform:uppercase başlığı 'SAYFA 2 / 61'
yapıyor, find_text 'Sayfa 2 / 61' arayıp bulamıyordu (vurgu-alıntısı normal-
case'te olduğu için çalışıyordu). Fix: CSS'ten text-transform kaldırıldı +
iki-jump-sitesine çift-desen fallback (eski-HTML'lerde-de-çalışır) + yönlendirmeli
status-mesajları. Testler: aday69 2P; kompozisyon 84P; collect 3411; ruff yeşil.

## aday-68 (2026-11-13): dr9-kalanı — raise-from 18→0 (kapı-kuruldu); debug-only-RET

(7) **raise-from-UYGULANDI:** 18-site → 13× `from e` + 9-import-guard×`from None`
(mesaj-self-contained); AST-recheck-0; kalıcı-AST-kapısı test_raise_from_tam.
(6) **debug-only-broad-catch-RET:** 44-site-ölçüldü, 12-öz-jüri: TÜMÜ-bilinçli
(import-guard/cancel/keyring-gizlilik/fallback) → blanket-promote=spam+gizlilik-
aykırılık (dr9-sayısı-doğru-bağlam-yanlış-kalibi). 66a-pin-düzeltmesi: Dockerfile
pytest>=8,<9 VARmış; kök=propagate (aynen). Gates: ruff/collect-3408/91P.

## 9.-KOŞUM sandbox-fazı (2026-11-13): aday-67 paketi doğrulandı — 0-F

TAM-HEADLESS **2534P+875S/0-F** (132s); Xvfb-tüm-gruplar-0-F (≈3400P; viewer-
grubunda-8.-koşum-4'lük-deseni-uygulandı). Ders-tekrarları-kayda (basetemp-
parent, bracket-pkill-ayrı-call, tmpfs-hijyeni). **--appimage/--run kullanıcı-
tarafı** (paket-aynı: 8db1af62…e30f6); beklenen-yeşil.

## aday-67 UYGULANDI (2026-11-13): embedding-dayanıklılık — 8.-koşum-kanıtı üzerine

(1) timeout→çocuk-kurban (stale-yanıt-tahliyesi; EPIPE-kanıtlı — kimlik-
zehirlenmesi-fiziksel-imkânsız); (2) idle-unload in-flight-guard (havada-
istek-varken-kurban-etmez; erteler); (3) varsayılan-timeout 1800s (ENV-levier
aynen). **66a-teşhis-düzeltmesi:** 4F-kökü = v44:106 log.propagate=False
(caplog-her-ortamda-kırar; pdfchat-log-assert'lerinde-direct-handler-STANDART).
Testler: aday67 4P; batch 39P+1S; collect 3408; ruff yeşil.

## 8.-KOŞUM TAMAMLANDI (2026-11-13): zincir-yeşil; semantik-build-teşhisi kayda

--test **2531P+876S/0-F**; Xvfb **3399P+8S/0-F**; AppImage **build+duman ×2 ✓**
(520.6 MB) + Argos-3-paket-pinli; --run: guard 4/4, preloader 4/4, 2-PDF-BM25
(1182+2310-parça), Embedding-süreci-canlı (pid=31/48), Groq+Cohere-stream ✓,
autosave+temiz-kapanış. **Tek-konu:** semantik-build ×2 900s-timeout (aday-66-
kapısı-sonsuz-asılmayı-loglu-graceful-fail'e-çevirdi; sohbet-hiç-bozulmadı).
Kanıt: geç-yetişen-stale-embed-yanıtı-kimlik-doğrulamasını-zehirledi → çocuk-
YAVAŞ (ölü-değil). aday-67-önerileri onay-bekler; **kod-yok-deneme:
PDFCHAT_EMBED_OKUMA_TIMEOUT=2400 ./pdf-chat.sh --run**. Detay: dis-rapor-8.

## aday-66a (2026-11-13): 8.-koşum-kullanıcı-4F'si düzeltildi — caplog-bağımsız-testler

Kullanıcı-Docker-koşumu: 4F (hepsi-aday-66-caplog; uyarılar-emis-✓ ama records-boş
→ pytest-sürüm-farkı; pytest-pinli-değil). Ürün-doğru; 4-test-artık-caplog'suz —
kaynak-logger'a-doğrudan-handler (_pdfchat_log_yakala). Gates: 18P+7P+8P+115P,
collect 3404, ruff yeşil. Kullanıcı --test-→ --appimage/--run-zinciri-beklenir.

## 8.-KOŞUM sandbox-fazı (2026-11-12): aday-66 paketi doğrulandı — headless + Xvfb 0-F

TAM-HEADLESS **2530P+875S/0-F** (157s). Xvfb-grup-yöntemi (7.-koşum-precedenti):
tüm-gruplar **0-F** (G1-aday60-yalnız 10P; G3 672P; G4 1264P; G5 905P+3S;
G6 parçalı 494P+2S). Yeni-tanı-dersleri kayda: tmpfs-/tmp-dolması
(asma/F/Killed-kökeni; TMPDIR=disk-çözümü), 4-dosya-triple-çapraz-etkileşim
(Errno-39; 6/6-çift-✓; koşum-2+2), venv-3.13-sandbox-notu. **--appimage/--run
Docker-gated → kullanıcı-tarafı** (paket: aday-66-teslimi, kod-UNdeğişik).
Detay: dogrulama/dis-rapor-8-…md (8.-koşum-bölümü).

## aday-66 UYGULANDI (2026-11-12): dış-rapor-9 istisna-hijyeni — onaylı-set tamam

(1) S1-on-nokta-log + **okunamayan-ayar-dosyası-yedeğe-ALINMAZ** (key-leak-
kökü; manifest gerçek-yazılan-sayacı; yedek_bilgi 'hata' alanı — "arşiv
bozuk"≠"manifest eksik"); (2) ExceptionManager-MRO-stratejisi (alt-tipler
artık üst-tip stratejisini alır — canlı-kanıt-fix); (3) assert→ValueError
(-O-güvenli); (4) embed_islem: select-zaman-aşımı (900s, PDFCHAT_EMBED_OKUMA_TIMEOUT)
+ yanıt-doğrulama → restart-mantığı-tutarlı; (5) **107-sitede exc_info=True**
+ ruff **TRY400** kapısı; (6) yeni-gerekçesiz-sessiz-except AST-guard'ı
(allowance-79). Testler: aday66 8P; gates: ruff-yeşil, collect 3404,
dokunulan-batch'ler 310P/259P+2S, **ci_yerel.sh ilk-gerçek-koşum YEŞİL**.
Detay: dogrulama/dis-rapor-9-…md (aday-66-bölümü).

## Hijyen-üçlüsü kapanışı (2026-11-12): README-bölme + yerel-CI + _send-kararı

- **README-bölme (dr7-O3):** eski-144-aday-bölümü `dogrulama/README-arsiv.md`'ye
  birebir-taşındı (2509→~95-satır); yeni-bölümler-yine-topa-gelir, birikince-
  arşive-taşınır. Arşiv-içerik-birebir (wc/grep-teyitli).
- **Yerel-CI (dr7-O1):** `.github`-YOK bilinçli-süreç-kararı (ZIP/Drive-
  dağıtımı; GitHub-host-yok) → yerine `scripts/ci_yerel.sh`: tüm-kapı-zinciri
  tek-komutta (ortam→ruff→collect→duman-testleri→paket+MANIFEST-dogrula).
- **CI kısa özeti:** `python3 scripts/ci_ozet.py ci-sonuclari` test sayısı, kapsam ve kapı sonuçlarını yazar; kısa görünüm için `python3 scripts/ci_ozet.py --kisa ci-sonuclari`.
- **_send-refactor (dr7-Y1):** YAPILMAMA-kararı — gözlem-gerçek-ama-defect-değil;
  942-satırlık-GUI-metodunda-partial-test-örtüsüyle-cerrahi-risk >> okunabilirlik-
  kazancı (aday-65-decision-deseni). Ters-karar-için-açık-kullanıcı-işi gerekli.

## aday-65 (2026-11-12): partili-üretim ölçüm-turu — madde KAPANDI (geri-alma-kararı)

dr4-madde-5 (segments/owners/weights partili üretim) uygulandı + gerçek-model
RSS-ölçümü: kazanç-NÖTR (ön 1209.8 MB / son 1225.4 MB; liste-fazı ~%1 — model+
ONNX-baskın) → sürüm-imzası-değişiminin-yaratacağı gereksiz-rebuild-maliyeti
alınmadı: GERİ-AL + v44-byte-birebir-dogrulandı (cache-imzası-sağlam). Madde
ölçümle-kapandı; kalıcı-artefakt: tests/benchmark_embed_window.py. Test-
dersleri kayıtlı (dis-rapor-4).

## aday-64 UYGULANDI (2026-11-12): A1-kökü KAPANDI — pickle-çıkar + 0700

_pdf_cache → JSON-string-kayıtlar ("pdf-pages-v4:json:" kimliği; eski-pickle-
girdileri-anahtar-düzeyinde-askeri); _VectorDiskCache → yalnız-meta.json
(diskcache/pickle-yolu-kalktı; bozuk-JSON-güvenli-rebuild); cache-dizinleri
0700 (var-olanlar-da-düzelir). Testler: aday64 5P + lifecycle/inceleme-pinleri
güncel + aynı-process 251P+2S; collect 3396/0-error; ruff yeşil. Docker-notu:
eski-cache-yeniden-build-edilir (tek-maliyet; güvenli).

## A1-diskcache pin-taraması (2026-11-12, salt-okuma) — aday-64-önerisi-hazır

2-nesne-pickle'lıyor: _pdf_cache ({text,pages}) + _VectorDiskCache.meta
({chunks,path}) → cache-dosyasına-yazabilen = kod-exec (A1). Tehdit-dar
(aynı-kullanıcı-yazması) ama-kapanabilir: iki-değer-de-JSON-able → pickle
tamamen-çıkarılabilir + cache-dizinleri-0700 (şu-an-umask-644 → çok-kullanıcılı
okunabilirlik). Test-pini-yalnız-1 (patch-cache); VectorDiskCache-corrupt-yolu
KAPALI. Öneri (onay-bekler): (b)-pickle-çıkar + (a)-0700 + kapsama-testleri.
Detay: dogrulama/dis-rapor-5-…md (A1-bölümü).

## Keyring-log-teşhisi (2026-11-12): Docker'da "Keyring kullanılamıyor" NEDEN normal

keyring-kütüphanesi-Docker'a-KURULU (aday-63 ✓); uyarı-nedeni ANAHTARLIK-
HİZMETİ-yokluğu: konteynerde gnome-keyring/KWallet-daemon + D-Bus-oturumu-
olmaz (headless) → keyring fail-backend'e-düşer → NoKeyringError (sandbox'ta-
birebir-üretilmiş-kanıt) → A5-uyarısı + düz-metin (tasarım-böyle; 0600-atomik-
dosya). Host-AppImage'ta (masaüstü-oturumunda) GNOME-keyring-varsa-gerçek-
keyring + migrasyon-log'u-görünür. Docker-özgür-çözüm: anahtarları `docker -e
GROQ_API_KEY=...` ENV ile-geçirin → settings'e-hiç-yazılmaz. Detay:
dogrulama/dis-rapor-5-…md (aday-63-takip).

## aday-61x (2026-11-12): follow-up kapandı — kirliğin-kökü zaten-62a'daydı

G2'nin-"Tcl-edge"-şüphesi YANLIŞ (düzeltme-kaydı): okuma-GUI-testleri _send()
ile gerçek-'send'-kilidini alır; Y2-testinin singleton-bıraktığı kirli-kilit
onları-blokluyordu (aynı-kök-iki-belirti). Nedensel-kanıt: 62a-fix sonrası
orijinal-reprolar-yeşil ([60+xss+okuma] 20P; [60+okuma+gecmis_goster] 21P).
Rezerve-ad-guard Y2-testlerine-eklendi; Tcl-guard-işi-gereksiz. collect
3391/0-error; ruff yeşil.

## 7. KOŞUM TAM YEŞİL (2026-11-12) — zincir-6'nın-en-büyük-yeşili

--test: **2518P/876S F=0** + Xvfb-5-grup-3390-yeşil; --appimage: build+duman ×2
OK → dist/pdf-chat-3.12.0-x86_64.AppImage; --run: guard-4/4, 61-sayfa-PDF
(BM25-177.8s, **Embedding-hazır-pid=34**, Semantic-644.7s, **idle-unload ×2**),
ollama-402→çevrimdışı-yedek ✓, **Groq-stream ✓**, autosave ✓; keyring-Docker-
beklentisi-teyit (A5-uyarısı ×3; migrasyon-log'suz-beklenen). Kalan-izleme:
F1-çeviri (denemedi), tarayıcı-eski-oturum-bölümü (açılmadı), host-keyring-
migrasyonu. 0-beklenmedik-hata.

## aday-62a (2026-11-12): 7.-koşum-2F'si düzeltildi — ikisi-de-benim

F1 (üretim): G4 off-by-one — _sayfalari_birlestir _sayfa_metni_cek'in içine
girdi, `return ""` yuttu (sınır-dışı-None; sözleşme-testi yakaladı ✓) → restore.
F2 (test): LockManager SINGLETON — aday-60 Y2-testleri gerçek 'send' kilidini
kirletiyordu (bisect+DIAG ile-bulundu) → özel-ad+release. Gates: Docker-mirror
a→o+lifecycle **1893P/620S 0-F**; collect 3391/0-error; ruff yeşil. Dersler:
singleton-test-özel-adı; xvfb-kanıtı≠Docker-popülasyonu.

## aday-63 (2026-11-12): #10 keyring TAM-ÇÖZÜM

Kök: keyring requirements'ta-yoktu → anahtarlar hep-düz-metne-düşüyordu.
Çözüm: requirements'a keyring>=24,<27 + _duz_metin_anahtarlari_tasi() (settings
dolu *_key → keyring; settings'ten-SİL — Y1/Y2-ilkesi; kullanılamazsa-yerinde-
kalır-A5-değişmeden) + App-init-migrasyonu (ilk-açılışta-otomatik; log-anahtar-
değer-içermez). Load-tarafı-dokunulmadı. Testler: aday63 5P + aynı-process
36P+18S; collect 3386/0-error; ruff yeşil. 7.-koşumda-venv-yenilenince-
etkili; Docker'da-backend-yoksa-davranış-bugünkü (bilinçli-fark).

## aday-62 (2026-11-12): Oturum-yönetimi özelliği GERİ GELDİ (kullanıcı-kararı)

Tarayıcı penceresine "Eski oturum dosyaları" bölümü: satır-başına [Yükle]/
[Sil] + "Eski oturumların tümünü sil" — _load_session_file/_delete_session/
_delete_all_sessions üçlüsü yeniden-bağlandı (G1'de-bilinçli-hariçti). Yeni
_legacy_session_dosyalari() (mtime-desc, .toml/.toml.gz); legacy-varsa-pencere-
açılır. Testler: aday62 5P (2-GUI-xvfb) + aynı-process 39P; collect 3386/0-
error; ruff yeşil. İki-test-dersi kayıtlı (.corrupt-karantina; makedirs).


## aday-89 (2026-11-16): seçim modunda sayfa + zoom okunaklığı

Seçim modu artık sayfayı gerçekten gösterir (aday-88b'de gizli-canvas
kurulumu canvas/çubukları pack-etmiyordu). Görsel-görünümün web-dalı
`max-width:100%` sıkıştırmasını kaldırdı: tkinterweb bu-stili gerçekten
uygulayıp zoom-artışını pencereye-sıkıştararak-yutuyordu — görüntü artık
doğal-boyutta; zoom gerçek-büyütme + yatay-kaydırma (canvas-dalı-zaten-
böyleydi). Testler: test_aday88.py (9; pytest'te-render-senkron-yol).

## aday-89c (2026-11-16): seçim-eşlemesi-düzeltmesi

Seçim-dikdörtgeni artık görüntüdeki-gerçek-bölgeyi-okuyor: canvas-görüntüsü
nw-çapasıyla-yerleştiriliyor (eski n-çapası görüntüyü yarım-sayfa-kaydırıp
seçim-formülünü-bozuyordu → "metin bulunamadı"). Test: test_89c
(sol-kenar-INVARIANT + uçtan-uca-kelime-eşlemesi).

## aday-90 (2026-11-16): görüntüleyici araç-çubuğu duyarlı-reflow

HTML/Metin-görüntüleyicinin araç-çubuğu pencere-genişliğine-uyum sağlar:
daraldıkça sığmayan-düğmeler (Çevir, Yer-İmleri…) ikinci-satıra-akar,
genişleyince-geri-döner; ipucu-etiketi yalnız-her-şey-sığarken-görünür;
Kapat-sağda-sabit; pencere 680×440 altına-küçültülemez. Not: "PDF widget
bulunamadı, history beklemede" uyarısı zararsızdır (oturum-geri-yükleme
sekmelerden-önce-çalışır; geçmiş beklemede-tutulup-sekme-gelince-bağlanır).
Testler: test_aday90.py (pin + gerçek-blok-exec-GUI).

## aday-90b (2026-11-16): reflow sağlamlaştırması

Görüntüleyici-araç-çubuğunda düğmeler artık pencere-açıldığı-anda-yerinde
(reflow-tetiklenmese-bile-eski-düğme-dizilimi-asla-kaybolmaz); pencere-
genişliği-değişimi hem-araç-çubuğu-hem-pencere-seviyesinden-izlenir +
80ms-içinde-ilk-düzenleme. Daralma-davranışı-90a'daki-gibi: sığmayanlar
2.-satıra-akar. Testler: test_aday90.py.

## aday-90c (2026-11-16): araç-çubuğu esnemesi

Görüntüleyici-araç-çubuğu artık pencereyle-İKİ-yönlü-uyum sağlar: daralınca
sığmayan-düğmeler-2.-satıra-iner (90a), genişleyince tüm-düğmeler-fazla-
alanı-oransal-esneyerek-satırı-doldurur (90c; düğme-başına-90px üst-sınır).
Kapat-sabit; ipucu-etiketi-yalnız-her-şey-sığarken-görünür.
Testler: test_aday90.py.

## aday-90d (2026-11-16): ölçüm-pompası + telemetri

Araç-çubuğu-düzeni artık pencere-olaylarına-dayanmaz: 250ms-periyotlu-ölçüm-
pompası-değişimi-yakalar (olay-yetmeyen-ortamlarda-bile). Açılışta-log'a
bir-telemetri-satırı-yazar (aday-90d reflow ilk-ölçüm) — sorun-teşhisinde
gerçek-ölçüleri-verir. Davranış-aynı: daralınca-2.-satır, genişleyince-
esneme (90c), Kapat-sabit.
Testler: test_aday90.py.

## aday-90e (2026-11-16): araç-çubuğu yerleşim-değişim-kaydı

Görüntüleyici-araç-çubuğunda HER-etkin-yerleşim-değişimi (2.-satıra-iniş,
esneme-basamağı, ipucu-gizleme) loga-bir-satır-yazar ("aday-90e reflow")
— davranış-makinede-görünmezse-log-ölçümleri-birebir-teşhis-verir.
Davranış-özeti: varsayılan-1000px'te-8-düğme-tek-satıra-sığar; ~995px-
altında-daraltınca-sığmayanlar-2.-satıra-iner; genişleyince-esner.
Testler: test_aday90.py.

## aday-90f (2026-11-16): 2.-satır-parcel-düzeltmesi (görünmez-satır)

Kullanıcı-logu-gösterdi-ki reflow-çalışıyor-ama-2.-satır-gerçek-pencerede
0px-görünmezdi: tkinterweb'in-büyük-içerik-talebi-sonradan-packlenen-satırın
yerini-yiyordu. 2.-satır-sloti-artık-html-çerçevesinden-ÖNCE-rezerve edilir;
doluluk-yükseklikle-yönetilir (boş-1px/dolu-40px). Log-artık-row2h=px-de
yazar. Testler: test_aday90.py.

## aday-90g (2026-11-16): akıcı boyutlandırma

Köşeden-çekiş-daha-akıcı: pencere-ölçüm-pompası-100ms'e-indirildi ve
esneme-payı-değişimleri-artık-düğmeleri-yıkıp-kurmadan-yalnız-genişlik-
güncellemesiyle-yapılıyor (satır-sayısı/ipucu-değişiminde-hâlâ-tam-
yeniden-yerleşim). Log: "aday-90e" satırları artık yalnız-yerleşim-
biçimi-değişince-yazar. Testler: test_aday90.py.

## aday-90h (2026-11-16): sabit-iki-satır hizalı araç-çubuğu

Görüntüleyici-araç-çubuğu-ARTIK-her-durumda-sabit-iki-satır: Üst-satır
Kapat + Not-ekle/Notlarım/Vurgula/Seç-Çevir; alt-satır (daima-görünür)
Son-okunan/Yer-İmi/Yer-İmleri/Çevir — iki-satır-da-sağa-hizalı. Düzen
pencere-boyutundan-bağımsız (akış/esneme-kaldırıldı → drag-tamamen-akıcı);
ipucu-etiketi-geniş-pencerede-görünür. Testler: test_aday90.py.

## aday-90i (2026-11-16): uyumlu-düzen — genişte-tek-satır, daralda-iki-satır

Görüntüleyici-araç-çubuğu-üç-modlu: TAM-pencerede-tüm-düğmeler-tek-satıra-
düşer (ipucu-etiketiyle), daralınca-ipucu-gizlenir, daha-daralınca-90h'nin-
hizalı-İKİ-satırı-açılır (alt-satır: Son-okunan/Yer-İmi/Yer-İmleri/Çevir;
Çevir-Kapat'ın-hizasında). Mod-değişimlerinde-tek-yerleşim; drag-sessiz.
Log: "aday-90i reflow: toolbar=Npx → mod=tam|orta|cift". Testler:
test_aday90.py.

## aday-90j (2026-11-16): belge-hatırlama zinciri telemetrisi

Kütüphane-Yükle→aktif→kapat→yeniden-açılış zincirinin-dört-ucu-artık
pdfchat.log'da: "aday-90j pdf-list kaydı / başlangıç / geri-yükleme / boş".
Beklenmeyen-oturum-geçmişi-hatası-artık-sessizce-geri-yüklemeyi-iptal-
ETMEZ; loglanır-ve settings pdf_list'iyle-devam eder. Sorun-sürüyorsa-log
satırları-kırık-halkayı-birebir-gösterir. Testler: test_aday90j.py.

## aday-90k (2026-11-16): kilit-meşgulken-kapanış → temiz-kapanış

Açılış-indeksleri-henüz-çalışırken-kapatınca-kayıt-kilidi-bekler (≤20s),
kaydı-yeniden-dener ve-pencere-İLK-tıklamayla-kapanır (eski: 'Lock timeout:
pdf' + zombi-pencere + ikinci-kapatma-gereği). Log: "aday-90k kapanış-
kaydı …". Testler: test_aday90k.py.

## aday-90l (2026-11-16): model-kimlik-hijyeni

Groq-öneri-metinleri-qwen3.8-27b'ye-güncellendi (3.6-14.09.2026'da-kapatıldı);
Cohere-model-listesinden-deprecated-ID'ler-(command-r-plus/command-r/command/
command-light)-çıkarıldı — limit-tablosu-eski-kayıtlar-için-korundu. Canlı
listeler: command-a-03-2025, c4ai-aya-expanse-32b. Testler: test_aday90l.py.

## aday-90m (2026-11-16): Ollama bağlam-penceresi (num_ctx) ana-yolda

Akış-ve-akışsız-ana-yollar-artık-native /api/chat ucuyla options.num_ctx/
num_predict GÖNDERİR (eski-yolda parametre düşüyor, yerelde 2048-default
uzun PDF'i kırpiyordu). Donanıma-göre: PDFCHAT_OLLAMA_NUM_CTX=8192 gibi
(env param'i ezer; kelepçe 2048..131072). Kırılma-görünürlüğü: her yanıt-
sonunda logda "prompt_eval=N eval=M". İstek-başına-tek-uç kararı korundu.
Testler: test_aday90m.py.

## aday-90n (2026-11-16): UI-donma-önlemi + TPM-görünürlük

Arka-plan-indeksi-kilit-tutarken-map-reduce-tıkı ve token-etiketi-ARTIK-5-sn
BEKLEMEZ (etiketi-koru/1500ms-sonra-yeniden-dene). Groq-token-etiketi-aktif
TPM-bütçesini-gösterir: "TPM bütçesi: N/dk" — değiştirmek için
PDFCHAT_GROQ_TPM_LIMIT (ya da model-başına PDFCHAT_GROQ_TPM_LIMIT_<MODEL>).
call_api(on_retry) tetiklenmez-belgelendi (otomatik-retry-duran-kararı).
Testler: test_aday90n.py.

## aday-90o (2026-11-16): stream-telemetrisi + Türkçe-istek-eşleme

Bozuk-stream-satırları-artık-sessiz-yutulmuyor: sayılıyor-ve-yanıt-
bitiminde log'a yazılıyor ("aday-90o: … N bozuk satır düşürüldü"). Intent-
parserları-(kütüphane/quiz/yedek)-Türkçe-safe küçültme-kullanıyor —
"BELGELERİMİ HAZIRLA" gibi-büyük-harf-istekler-artık-yanlış-panel-açmaz.
Testler: test_aday90o.py.

## aday-90p (2026-11-17): PDF görüntüleyici render köprüsü kuyruk+poll

PdfVisualViewer'ın arka-plan render worker'ı artık Tk.after'a thread'ler
arasından SICRAMIYOR (thread-güvensiz); sonucu kuyruğa yazıyor, ana thread
60ms-poll-zinciriyle dağıtıyor (uygulamanın-var-olan-deseni). Kapanış-
yarışlarında zincir sessizce susar; render/dağıtım istisnaları birbirini-
düşürmez. Testler: test_aday90p.py.

## aday-90q (2026-11-17): birim-normalizasyon + anahtar-kontrolü taban-URL

Ekonomik-özet ön-guard'ı bayt sayıp token limitiyle karşılaştırdığı için
Türkçe metinde sahte "bütçe aşılıyor" reddi mümkündü — artık token-
estimatörü kullanılır (gerçek taşmalar yine engellenir). Cohere bütçe-
kontrolündeki çift-default tek indirme indirildi; iki Groq tahmincisinin
ortak formülü tek yere alındı (sayısal davranış değişmez). Ollama anahtar-
kontrolü artık sohbetle aynı taban URL'yi hedefler (varsayılan hâlâ
ollama.com). Testler: test_aday90q.py.

## aday-90r (2026-11-17): tema uygulaması main'de

Görünüm-modu (appearance) artık modül-import'unda DEĞİL, program başlarken
uygulanıyor; import artık global UI durumu değiştirmiyor ve tema-seçimi tek
satır logla görünüyor. Renk paleti (C) eskisi gibi import'ta hazır (değişmedi).

## aday-90s (2026-11-17): ölü-kod temizliği

Kullanım-ağacı + test-taraması ile kanıtlanmış 16 ulaşılmaz tanım kaldırıldı
(8 uygulama + 8 yardımcı modül; ~270 satır). Analizde ölü denenen
RerankerManager/_VectorDiskCache/_parse_ollama_native_* KANITLA saklandı
(canlı çağrı zincirleri; aday-90m ana-uç kararı). Test-kırıcı üç isim
(SemanticSearchEngine/load_pdf_session/_groq_server_size_limit) bilinçli
korunuyor. Testler: test_aday90s.py.

## aday-90t (2026-11-17): anahtar-saklama güvenlik-anahtarı

Kurumsal/imaj yüklemelerinde API anahtarının ayar dosyasına düz metin
yazılmasını kapatmak mümkün: PDFCHAT_ALLOW_PLAINTEXT_KEYS=0 → anahtar yalnız
oturum içinde bellekte kullanılır, dosyaya ASLA yazılmaz; eski düz-metin
değer düşer. Varsayılan davranış değişmedi (keyring yoksa düz-metin + görünür
uyarı). Testler: test_aday90t.py.

## aday-91 F0+F1 (2026-11-17): AGPL-göçü kapısı açıldı (pypdfium2)

PyMuPDF bağımlılığından bağımsızlaşma yol-haritasının ilk fazı: PDFCHAT_
PDF_ENGINE=pypdfium2 verildiğinde uygulama artık deneysel pypdfium2-uyum-
katmanını kullanır (doküman-açma/istisna-paritesi kanıtlı; metin/render
fazları F2-F3'te). Varsayılan motor değişmedi (pymupdf). Ayrıca tüm fitz
API-yüzeyi testle kilitlendi (göç-kapsam-kontrolü). Testler: test_aday91.py.
Plan: dogrulama/agpl-pypdfium2-yol-haritasi-20261117.md.

## aday-91 F2 (2026-11-17): pypdfium2 motorda metin-çekirdeği

Deneysel pypdfium2 motora (PDFCHAT_PDF_ENGINE=pypdfium2) metin-çıkarımı
geldi: get_text('text'/'dict'/'words') + search_for — başlık-analizi (88c)
İKİ-motorda aynı etiketleri üretiyor. Bilinçli sapma: tire-birleştirme
(DEHYPHENATE) henüz yok. Varsayılan motor değişmedi. Testler: test_aday91.py.

## aday-91 F3 (2026-11-17): pypdfium2 motorda render

Deneysel pypdfium2 motora sayfa-render geldi: get_pixmap(Matrix/alpha/
colorspace) + set_dpi→PNG pHYs (tesseract-DPI-yolu korunur); piksel-çıktısı
aynı test sayfasında PyMuPDF ile birebir. Varsayılan motor değişmedi
(pymupdf). Testler: test_aday91.py.

## aday-91 F4 (2026-11-17): pypdfium2 motorda bağlantılar

Deneysel pypdfium2 motora (PDFCHAT_PDF_ENGINE=pypdfium2) sayfa-bağlantıları
geldi: get_links (LINK_GOTO/LINK_URI; PDFium-annot-yolu) + Rect-'from'-dict
-kurucu + __iter__/is_infinite — navigation-audit ve vurgu/seçim-yolları
İKİ-motorda aynı sonuçları üretiyor. Bilinçli sapma: REMOTEGOTO/LAUNCH/
dest'siz-GOTO bağlantıları düşürülür (denetim yalnız GOTO/NAMED izler).
Varsayılan motor değişmedi (pymupdf). Testler: test_aday91.py.

## aday-91 F5 (2026-11-17): pypdfium2 motorda kilit-orkestrasyonu + geniş-parite

Deneysel pypdfium2 motorun tüm PDFium-çağrı-kesitleri tek-global-kilide
bağlandı (aday-82 OCR-yolu da aynı kilidi iç içe alır — PDFium thread-
güvenliği tüm motor-geçişlerinde korunur). Ayrıca kapalı-belge-semantiği ve
iki-motorlu geniş-parite süiti (metin/kelimeler/spanlar/bağlantılar/render)
testlendi. Varsayılan motor değişmedi (pymupdf). Testler: test_aday91.py.

## aday-91 F6 (2026-11-17): AGPL bağımlılığı requirements'tan çıkartıldı

PyMuPDF requirements.txt'den çıkarıldı; PDF-çekirdeği pypdfium2 (BSD/Apache-
Apache-PDFium tekerlekli) oldu. Motor stratejisi: pymupdf kuruluysa aynen
kullanılır; kurulu değilse fitz-uyum-kapısı otomatik olarak pypdfium2-uyum-
katmanına düşer (aday-91 F1–F5 parite kanıtlı). PyMuPDF artık yalnız
requirements-dev.txt'de (test-fikstürü-üretimi). Dağıtım paketi AGPL-sız;
LICENSE dosyası ayrı kullanıcı kararıdır. Testler: test_aday91.py.

## aday-91 F7 (2026-11-17): lisans-katmanı — EULA taslağı + üçüncü-taraf bildirimi

Özel-ticari EULA (LICENSE; yer-tutucular 2026-12-12'de dolduruldu: hak sahibi
VEDAT ŞAHBAZ; iletişim VSAHBAZ@gmail.com; hukuk Türkiye Cumhuriyeti; yargı
yeri İzmir iş mahkemeleri) ve
THIRD_PARTY_NOTICES.md (paket-meta-verilerinden üretilmiş) eklendi.
Bulgu: EbookLib (EPUB) AGPLv3+ → isteğe-bağlı bağımlılıklara taşındı;
zorunlu bağımlılık ağacı AGPL-sız. EPUB kodu zaten ImportError-guard'lı.
Testler: test_aday91.py.

## aday-91 F8 (2026-11-17): modül-seviyesi motor-kapısı kapsaması

fitz kullanan tüm kaynak modülleri (21) modül-seviyesinde fitz-uyum-kapısını
çağırır: herhangi bir modül tek başına import edildiğinde bile
PDFCHAT_PDF_ENGINE seçimi geçerlidir (pymupdf yoksa pypdfium2-uyum-katmanı).
Uygulama açılış davranışı değişmedi. Testler: test_aday91.py.

## aday-92 (2026-11-17): KVKK — Cohere deprecation uyarısı + dış-aktarım onayı

Çevrimiçi-sağlayıcıya (Groq/Cohere/Ollama-cloud) ilk sohbet-isteğinden önce
uygulama tek seferlik KVKK bilgilendirmesi gösterir: belge-içeriğinin
seçilen servise gideceği belirtilir, yerel-Ollama alternatifi hatırlatılır;
onay ayarlara kalıcı yazılır, red istek göndermeden keser. Yerel
Ollama (localhost) hiç sorulmaz. Ayrıca Cohere seçilirse deprecated (15.09.2025)
uyarısı bir kez loglanır. Kaynak: dogrulama/kvkk-veri-akis-degerlendirme-
20261117.md. Testler: test_aday92.py.

## Ollama: yerel vs cloud (aday-92 D3; 2026-11-17)

Varsayılan Ollama tabanı `https://ollama.com`'dur (bulut servisi): sohbet
isteğinde belge-içeriği Ollama sunucularına gider. Tam-yerel çalışmak için
Ollama'yı yerelde çalıştırıp tabanı değiştirin:

- Ayar dosyası: config.toml → `ollama_base_url = "http://localhost:11434"`
- Ortam değişkeni: `PDFCHAT_OLLAMA_BASE_URL=http://localhost:11434`

Yerel tabanda belge-içeriği makineden çıkmaz (aday-92 D2: KVKK dış-aktarım
onayı yerel-Ollama için sorulmaz).

## aday-95 (2026-11-17): onay-kapısı tüm sohbet yollarında + shim is_pdf

- aday-92 D2 KVKK onay-kapısı artık TÜM LLM çağrı yollarını kapsar
  (call_groq, call_groq_streaming, call_ollama, call_ollama_streaming):
  bulut-taban ilk sohbette de "KVKK bilgilendirmesi (bir kez sorulur)"
  diyaloğu çıkar; onay bir kez verilirse kalıcıdır. Yerel Ollama hâlâ
  diyalogsuzdur.
- pypdfium2 motorunda (aday-91 F1) Document.is_pdf paritesi tamamlandı;
  tablo-kanıtı modülü artık shim motorunda da çalışır (önceden
  AttributeError ile atlanıyordu; sonuç değişmez, yalnız uyarı kalktı).

## aday-96 (2026-11-17): pypdfium2 motorunda kelime-boşluğu paritesi

- pypdfium2 motoru (aday-91 F1) artık gap'le-ayrılmış kelimeleri doğru
  boşluklar üretir: pdfium'un üretilmiş boşluk karakterleri metin-
  akışına katılır; pdfium'un boşluk üretmediği kelime araları, pymupdf'in
  boşluk kararlarıyla kalibre edilmiş eşikle (0.18×font-boyutu) sentezlenir.
- Etki: HTML görüntüleyicide (aday-89) pypdfium2 motorunda kelimeler artık
  bitişik çıkmaz; gerçek-145-sayfa-tez ölçümünde motor-paritesi %88→
  (kelime-düzeyi), sayfa-ölçeğinde medyan %97.
- Bilinen-sapma: Arapça/RTL ağırlıklı sayfalarda blok/sıra paritesi sınırlı
  (bidi ayrı-proje); Latin metin etkilenmez.

## aday-97/98/99 (2026-11-17): Nuitka altyapısı + yerel senaryolar (dekont/fatura + sınav kitapçığı)

**Nuitka (aday-97):** Windows-exe yalnız hedef-platformda derlenir
(cross-compile-yok). Hazır-yollar: `scripts/nuitka_derle.sh` (Linux),
`scripts/nuitka_derle_windows.ps1` (Windows-PC) ve
`.github/workflows/nuitka-windows-exe.yml` (CI; yalnız workflow_dispatch,
alternatif/elle yol; sürüm yayını release.yml Docker+wine `--exe`
yoluyla yapılır). Araç-zinciri-smoke-kanıtı: nuitka 2.8.10 +
gcc-14, hello-standalone derlendi ve çalıştı (NK-SMOKE-OK).

**Yerel senaryolar (aday-98/99) — yerel-öncelik:** Belge + soru eşleşirse
yanıt TAMAMEN YERELDE üretilir ve ağ-isteği gönderilmez:
- **Dekont/fatura:** rakam-ifadeleri (₺/$/€/TL/USD/EUR…, TR/EN-biçimler) ve
  matematik-doğrulama: KDV, satır-toplamı, iskonto, taksit, satır-içi işlem.
  Soru-örneği: "toplamları ve KDV'yi doğrula".
- **Sınav kitapçığı:** formüller adım-adım yeniden yazılır, hesaplanır ve
  açıklanır (parantez > üs > ×÷ > +−); değişkenliler sembolik-açıklanır;
  AST-izin-listeli-güvenli-değerlendirme. Soru-örneği: "sınav sorularındaki
  formülleri çöz".
- Gate: belge-profili + soru-anahtarı İKİSİ-de-şart; genel-sorular normal
  LLM-akışına-gider. Kapatma-lever: `PDFCHAT_YEREL_SENARYO=0`.
- Finansal/formül-verisi hiçbir sunucuya gönderilmez; KVKK-dış-aktarım-onay
  kapısı (aday-92/95) bulut-yollarında aynen-yürürlükte.

## aday-100 (2026-11-17): Windows EXE — Docker-yolu (AppImage gibi)

Windows-exe **Docker ile** üretilir (GitHub-Actions/PS1 gerekmez):

```
./pdf-chat.sh --exe
# ilk çalıştırmada imaj derlenir (wine + Windows Python 3.12.8; ~10-20 dk)
# çıktı: dist/pdfchat_exe/pdf-chat.exe (+ _internal)
```

- Pipeline kanıtlıdır (aday-100 EXE-SMOKE): wine içine Windows-Python MSI'lerle
  kurulur (burn-kapsayıcı carve → wine msiexec), win-wheels pip ile kurulur,
  PyInstaller exe üretir; üretilen exe wine+Xvfb altında çalıştırıldı.
- numpy 1.26.4'e sabitlenmiştir (numpy>=2 wine-builtin-ucrtbase'de çöker —
  ölçümlü-bulgu; requirements aralığı korunur).
- Exe ana-ağacı AGPL-sızdır (PyMuPDF excluded — F6/F7 kararları).
- Sınırlar: spacy/onnxruntime/ctranslate2 win-wheels wine-altında paket-başına
  test edilmemiştir; ilk derleme sorunlarında Dockerfile.exe logu teşhis verir.
  tesseract (OCR) exe dışında ayrı Windows kurulumudur.
- Nuitka-yolu (aday-97) alternatif olarak durur: scripts/nuitka_derle.sh
  (Linux), .github/workflows/nuitka-windows-exe.yml, Windows-PS1.

## aday-101 (2026-11-17): Linux çalıştırılabilir — Docker-yolu (--nuitka)

```
./pdf-chat.sh --nuitka
# çıktı: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka
```

- Nuitka-standalone, Docker içinde gcc ile derlenir (NK-SMOKE-kanıtlı
  pipeline; aday-97). Binary ana-ağacı AGPL-sızdır (PyMuPDF yok — F6/F7;
  çalışma-zamanında pypdfium2-shim bağlanır).
- Veri-dizini: PDFCHAT_DATA_ROOT ile verilir (Docker-/data mantığı yoktur).
- Windows-exe-yolu: ./pdf-chat.sh --exe (aday-100); CI-Nuitka-alternatifi:
  .github/workflows/nuitka-windows-exe.yml (aday-97).

## aday-102 (2026-11-18): --nuitka/--exe 127-yaması
`nuitka_derle`+`exe_derle` içindeki tanımsız `ensure_docker` çağrısı gerçek-yardımcı `check_docker`
ile değiştirildi (kullanıcı-logu: satır 274, rc=127). Regresyon pini:
`tests/test_aday101.py::test_102_tanimsiz_bare_call_yasagi` (tanımsız-bare-call-tarayıcı; negatif-teyitli).
Shim-smoke-kanıtı: iki-yolda-da-doğru `docker build/run` zinciri + dürüst-hata-ileti, 127-yok.
Zip-sonrası `./pdf-chat.sh --nuitka`: ilk-koşu-imaj-build+derleme → `══ Hazır: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka ══`.

## aday-103 (2026-11-18): MANIFEST.sha256 proje-göreli-yol yaması (kullanıcı-kararı (A))
MANIFEST zip-göreli yollarla yazıldığından `--dogrula`/`--test` bütünlük-adımı kullanıcı-tarafında hep
EKSİK+FAZLA üretiyordu (aday-101-zip'te empirik: +654 sorun). MANIFEST artık çıplak yollarla (358 satır);
öz-satır = gövde-hash. Regresyon pini: `tests/test_aday103.py` (paket_dogrula rc=0 garantisi).
Ritüel-dersi: manifest, docs/test-dosyaları finalleştikten SONRA üretilir.

## aday-104 (2026-11-18): --help'e --exe/--nuitka satırları
`--help` çıktısı aday-100/101 girişlerini (--exe, --nuitka) artık listeler
(kullanıcı-logu ile bulundu; parite-pini: test_104_help_tum_girisleri_listeler).

## aday-105 (2026-11-18): man-sayfaları
`man/pdf-chat.1` + `man/pdf-chat-nuitka.1` (troff, düz+gzip -n eşlikleri).
Kurulum: `cp man/*.1.gz ~/.local/share/man/man1/` → `man pdf-chat`.
Pinler: --help↔man paritesi, gz==düz, ENV-gerçekleri (kaynak-doğrulamalı).

## aday-106 (2026-11-18): kullanıcı --test bulguları — 3 yama
1) test_mounts'a 10 kök-ögesi eklendi (MANIFEST/Dockerfile.exe/.nuitka/
   requirements-exe+dev/LICENSE/THIRD_PARTY_NOTICES/README/dogrulama/man) —
   konteynerde 9×FileNotFound sınıfı kapandı + KOK-okuma-guard'ı.
2) test_aday86 fitz → tmp_path (sabit /home/user yolu yasak-guard'ıyla).
3) 📋/⌕ glifleri temizlendi (📋→metin, ⌕→») + glyph-testleri sandbox'ta
   gerçek koşar hale geldi (fonts-dejavu-core+fontTools ortam-kur'da).

## aday-107 (2026-11-18): Codespaces-bulut-derleme kiti (.devcontainer)
Actions-kotası-aşılırsa bulut-alternatifi — repo'yu GitHub'a push edin
(`git init -b main && git add -A && git commit -m aday-107 && git remote add
origin https://github.com/KULLANICI/pdf-chat.git && git push -u origin main`)
→ Code → Codespaces → Create codespace on main (devcontainer otomatik
docker-in-docker kurar; hostRequirements: 8GB/32GB) → terminalde
`./pdf-chat.sh --exe` → dist/pdfchat_exe/pdf-chat.exe (+ _internal) klasörünü
VS Code Explorer'dan indirin. Free-tier: personal 120 core-hour + 15GB
(2-core ≈ 60 saat/ay; her-derleme ≈ 0.7-1 core-hour). **İş-bitince Codespace'ı
SİLİN** — duran boşluk storage-kotasını yer. Dürüst-sınır: Nuitka+MSVC Codespaces'te yok (Linux; çapraz-derleme-yok) — bu-kit yalnız --exe
(Docker+wine) yolunu bulutlaştırır. scripts/devcontainer.json = .devcontainer
kopyası (snapshot-ders; test-pariteli).

## aday-108 (2026-11-18): mingw-w64 C/C++ derleme (--mingw)
native/*.c|*.cpp → dist/mingw/*.exe (Docker+mingw-w64; şablon: native/merhaba.c,
gerçek-kanıt PE32+wine-rc=0). Menü-5d. GİZLİ-BULGU: menü-5b/5c case-dalları
eksikti → eklendi + menü↔case-parite-pini.

## aday-109 (2026-11-18): OpenRouter sağlayıcı (aday-109)
PROVIDERS'a "openrouter" eklendi (OPENROUTER_API_KEY; 'openrouter/free' +
':free' modeller; OpenAI-uyumlu https://openrouter.ai/api/v1). Ollama
kaldırılmadı. KVKK-kapısı + rate-limit + anahtar-doğrulama dahil;
offline-fake-session unit-kanıtlı (200-parse/401-mesaj/KVKK-red).

## aday-110 (2026-11-18): test_mounts → tek-kök-mount
`-v "$ROOT:/app:ro"`: /app birebir workspace; manifest↔/app-paritesi yapısal
(kullanıcı 2. --test koşumu kalemi-kalem-mount sınıfını yine gösterdi:
legacy/*, .dockerignore, .gitignore, ruff.toml EKSİK). aday-106/108
kalemsel-mount pinleri kök-pariteye evrildi.

## aday-111 (2026-11-18): test_manager mount-pini kök-mount'a evrim
aday-110 kök-mount doğrulandı (2785 passed); tek-fail eski-kalemsel-mount-
piniydi → kök-parite pinine evrildi (intent korunur: canlı-dosyalar/bayat-
imaj-yok).

## MILESTONE (2026-11-18): tam-zincir yeşil — 2786P+Xvfb 7/7+AppImage-üretim+GUI-gerçek-soru-cevap
`--test` 0-fail → `--appimage` dist/pdf-chat-3.12.0-x86_64.AppImage (duman-OK)
→ `--run` GUI oturum-geri-yükleme+BM25+Groq-stream-yanıt+temiz-kapanış.
aday-102/103/104/106/110/111 sınıfları kullanıcı-tarafında sıfır-artık kapandı.

## aday-112 (2026-11-18): AI SAĞLAYICI satırına 4. buton — "Open" (OpenRouter)
Groq/Ollama/Cohere yanında Open-butonu (_switch openrouter; aktif-renk
#f59e0b); _switch vurgu-döngüye evrildi (renk-eşdeğerliği kanıtlı). Anahtar
koda yazılmaz: Open sekmesine yapıştırın (keyring) veya OPENROUTER_API_KEY.

## aday-113 (2026-11-18): Dockerfile.nuitka +libc6-dev
Nuitka C-backend 'limits.h: No such file' hatası = libc6-dev-eksiği
(slim-imaj + --no-install-recommends Recommends-atlıyor). apt-satırına
libc6-dev eklendi; --nuitka imajı yeniden derlenince çözülür.

## aday-120a (2026-11-19): Bellek-baskısı izleyicisi + GGUF dosya-guardları
Harici bellek-analizi (satır-kanitlı doğrulandı) + kullanıcı-kuralı ("GGUF
dosyası konumda yoksa ısıtma gereksiz") ile: PDFCHAT_MEMORY_LOW_MB (512;
0=kapalı) eşiğinde semantik model otomatik bırakılır (mevcut idle-unload'ın
yanına _start/_memory_watch_tick + _release_native_memory = gc+malloc_trim →
RSS gerçekten düşer); GGUF-warmup spawn ve çağrı is_file-guard'lı;
cgroup-v2 (Docker mem_limit) doğru ölçülür. Pasif-indeks bırakma (120b)
tasarım-turunda. 5-pin test_aday120.py.

## aday-119 (2026-11-19): Savunma-derinliği 9'lu yaması (aday-118-ek verdictten)
Harici analiz-raporunun satır-kanitlı bulguları (kritik-tezi sahte; savunma-
maddeleri gerçek) kullanıcı-onayıyla yamalandı: env-data-dalı korumalı,
geniş-OSError, boş-string-APPDATA/XDG, fail-closed-resolve (_guvenli_resolve),
falsy-default-tipi, save-finally-tmp, AUTO_DOWNLOAD bool-hizalaması (_env_bool),
semantic-serialize-guard, set_index_cache_dir import-sırası local-import.
Davranış-değişikliği yalnız önceden-çöken/yanlış-yollarda; 6-pin
test_aday119.py. pdfchat_models.py:190 aynı-örüntü kapsam-dışı (not).

## aday-118 (2026-11-19): Nuitka dist kuralı — yalnız ASCII yolda çalıştır
A/B kanıtı (P5-P9): binary sağlıklı; pre-Python SIGABRT yalnız non-ASCII
exe-yolunda (İndirilenler'deki İ). ASCII yol (~/pdfchat-bin) → bootstrap geçer.
Eleme: env ✗ locale ✗ rseq ✗ kernel ✗ glibc (konteyner 2.41-12+deb13u4 = host)
✗. Çözüm: dist'i ~/pdfchat-bin/ gibi ASCII yola koyup çalıştır.
Upstream-rapor-adayı: Nuitka 2.8.10 non-ASCII install-path abort.

## PDFium görüntüleyici kolu (2026-12-12)

PdfVisualViewer artık iki motorda da çalışır: pymupdf kuruluysa o,
yalnız pypdfium2 kuruluysa PDFium katmanı (aday-91 shim). Görüntüleyici
zaten ortak `fitz` katmanını kullanıyordu; eksik tek parça
`Rect.get_area` idi (seçim testi kullanır) — shim'e eklendi. Motor yoksa
mesaj artık motor-nötr: "PDF motoru bulunamadı. pip install pypdfium2".
Canlı koşum: venv'de pypdfium2 ile open/get_pixmap/search/get_text(words)
+ get_area doğrulandı. Testler: tests/test_pdfium_viewer_branch.py.
GUI uçtan uca: PdfVisualViewer GUI testleri (aday88/90p/tkinterweb,
16 passed) `PDFCHAT_PDF_ENGINE=pypdfium2` altında pencerede geçti.
Fikstürler PDF'i yazmak için gerçek pymupdf ister (shim yazamaz);
yoksa temiz skip — yalnız yazımı değil, görüntüleyici yolunu sınar.

## aday-86c sarı bayrak — UI göstergesi (2026-12-12)

OCR dizini oluşturma koşumu bitince rapor artık sarı bayrak satırını taşır:
şüpheli alan varsa "⚠ Sarı bayrak: bu koşumda N şüpheli alan bulundu;
görüntüden doğrulayın", yoksa "Sarı bayrak: şüpheli alan yok." Durum
satırı da şüpheli alan varken sarı (warn) renkte aynı uyarıyı gösterir.
Sayı yalnız bu koşumdaki yeni OCR sayfalarından toplanır; eski kayıtlar
sayıya girmez. Test: tests/test_aday86.py::test_sari_bayrak_toplam_ve_rapor.

## aday-117 bayrakları 3 derleme yoluna da (2026-12-12)

Eskiden aday-117'nin 6 bayrağı yalnız `./pdf-chat.sh --nuitka` (Docker)
yolundaydı; `scripts/nuitka_derle.sh`, `scripts/nuitka_derle_windows.ps1`
ve `.github/workflows/nuitka-windows-exe.yml` bayraksız derleniyordu (zeyrek/
resources/mistune/pygments/huggingface_hub binary'e giremezdi). Üç yerel
yola aynı 6 bayrak eklendi; `tests/test_aday97.py` içinde pinleniyor.
#3825 yorumu: taslak hâlâ hazır, gönderim kullanıcıda — başlığına durum
notu eklendi.

## aday-117 (2026-11-19): Binary başlangıç-bulguları — zeyrek kaynakları + anti-bloat strip
Kanıt (kullanıcı P3-docker-bookworm koşumu): binary yüzlerce init-satırı aştı
(fitz-uyum, 10-format, diskcache/bm25s patch, spaCy, CTk-polygon ✓) ve
zeyrek-eksinde çöktü: FileNotFoundError zeyrek/resources/tr/phonetics/
turkish-letter-names.txt (backend-zinciri #629'a düştü: combined import-
edilemedi → pip-zeyrek → resources dist'te yok). Yama (her bayrak log-kanıtlı):
--include-module=zeyrek_combined (backend-1 garanti), --include-data-dir=
src/resources=resources (vendor kaynaklar dist'e), --include-package-data=
zeyrek (pip-backend verisi); anti-bloat strip kanıtına karşı
--include-package=mistune,pygments,huggingface_hub (log 'yok' dedi;
pip'li-yerde-vardi-binary-de-yok = aday-115 Madde-3; hub-eksikliği semantic-
search'i kapatıyordu). AÇIK-BULGU: host (Debian 13/trixie) SIGABRT —
pre-Python, sessiz (gdb: libpython-framesiz; strace: tgkill mesajsız);
bookworm'da YOK. Problar: ldd --version; GLIBC_TUNABLES=glibc.pthread.rseq=0;
debian:trixie konteynerinde repro (P4). Hipotez-1 hükmü düzeltildi: kanıtla
DOĞRULANDI (host-simetomdan erken-düşürülmüştü).

## aday-116 (2026-11-19): Nuitka dist-adı gerçeği — rename-dansı (repo-foldu)
Kök-görüş (ilk gerçek başarılı derleme açığa çıkardı): Nuitka standalone
dist-klasörünü ana-modül-adından üretir (pdf_chat_app_v44.dist);
--output-filename yalnız binary-adı. aday-101'in 'pdf-chat-nuitka.dist'
beklenen-yol kontrolü LATENT hata idi — derleme hiç bitmediği için hiç
vurmadı; Codespace-derlemesinde yanlış-fail vurdu. Codespace-seansında
(Copilot) düzeltme yapıldı ve repoya girdi: (1) Dockerfile.nuitka CMD
rename-dansı (rm -rf eski + mv pdf_chat_app_v44.dist → pdf-chat-nuitka.dist),
(2) pdf-chat.sh kontrolü [[ -f ]] → local exe + [[ -x ]]. İkisi workspace'e
birebir fold edildi; test_aday101'in yol-string pini değişmeden geçer
(string hâlâ scriptte). "İkinci derleme" görüntüsü = Dockerfile-değişikliği
→ aday-114 stamp-uyuşmazlığı → tek-rebuild (tasarlanan davranış).
Not: bu yama çökme-diagnostiği DEĞİL — binary SIGABRT bulgusu ayrı soruşturma
(log bekleniyor; resources/ hipotezi duruyor).

## aday-115 (2026-11-18): Varlık-politikası — derleme-zamanı hazırlığı + çalışma-zamanı kontrolü
Kural (kullanıcı-direktifi): "Yerelde çalışırken eksikliği fark edilen şeyler
derleme zamanında hazır olmalı; çalışma zamanında ise varlığı kontrol
edilebilmeli."
Madde-1 (statik varlık → derleme-zamanı): kaynakta vendor edilebilen her varlık
(kural-tabloları, vendor-modüller, lisans-metinleri) derlemeye girer; binary'de
hazır olur. Örn: zeyrek_combined + src/resources/tr (+ZEYREK_LICENSE) — zeyrek
çalışma-zamanında ASLA indirme yapmaz; vendor→pip→suffix-fallback zinciri
(#623-634) kademeli degradasyon sağlar.
Madde-2 (model-verisi → çalışma-zamanı kontrolü): NLTK punkt/stopwords,
spacy-modeli, fastembed-ONNX gibi ağ-teminli varlıklar binary'ye gömülmez;
uygulama ilk-kullanımda varlığı _run_model_check akışıyla kontrol eder
(#2569-2608); AUTO_DOWNLOAD=1 → ~/pdf-chat-data'ya indirir, değilse açık-
uyarı + YEREL_SENARYO akışı. Sessiz-çökme yasaktır.
Madde-3 (bulgu-akışı): "pip'li yerelde çalışıyordu ama binary'de eksik" tipi
her bulgu = derleme-zamanı hazırlık hatası; çözüm vendor/include-package-data —
çalışma-zamanında ağ-düşürme DEĞİL.
Not: kural yeni kod getirmez; mevcut tasarımı (aday-96 model-check + vendor-
zeyrek + data-klasörü) ilkeleştirir ve gelecek bağımlılıklara pin olur.

## aday-138 (2026-12-12): aday-137 düşüş dalı sadeleştirme (inceleme)
İç `try/finally` ve QA yerellerinin tekrar kurulumu kaldırıldı; dış
`finally` temizliği sürdürüyor. Davranış aynı.

## aday-137 (2026-12-12): Akışta ilk kelime öncesi geçici hatada akışsız zincire düşüş
`_worker_streaming`: `_do_streaming` hiç token akıtmadan geçici hata verirse
(`_gecici_saglayici_hatasi`) cevap akışsız zincirden (`_call_api_chained`)
gelir, `on_complete` ile gösterilir. Token akmışsa, akış bitmişse, iptal
edilmişse ya da hata kalıcıysa (KVKK, HTTP 401) düşüş olmaz. Pinler:
`tests/test_aday137.py` (sahte işçi; ağ yok).

## aday-135 (2026-12-12): Akışsız normal sohbete ücretsiz-önce zincir
`_call_api_chained` (akışsız `call_api` üstünde): `send_message` +
`send_message_multi` zincirden geçer — yalnız geçici hata
(`RetryableAPIError`, HTTP 429/500/502/503/504) sıradakine geçirir; kalıcı
hata, KVKK-reddi ve iptal zinciri durdurur. Akışlı yol (token akışı)
değişmez; geçiş kuralı `_gecici_saglayici_hatasi` tek yardımcısında toplandı
(adayı-131 zinciri de bunu kullanır). Bağlam bütçesi yedeğe geçince yeniden
hesaplanmaz (aday-131 ile aynı sadelik). Pinler: `tests/test_aday135.py`.
İnceleme tutumu (aday-136): halka kurma `_zincir_halkalari` tek üreticisinde
toplandı (aday-131/135 aynı iskeleti paylaşır); iptal parametresi akışsız
sohbetten kaldırıldı (kullanılmıyordu); log kodu `status_code` yerine
sağlayıcı adını taşır. Davranış birebir.

## zincir-bozuk-model (2026-12-15): Bozuk model zincir geçişi

Zincir yalnız geçici hatada sıradaki sağlayıcıya geçiyordu. Model
kaldırılmış, erişime kapalı, koşul onayı eksik, kredi yok veya işlevi
bozuksa zincir duruyordu. Artık bu beş durum sıradakine geçer.
Kimlik hatası, KVKK reddi ve iptal zinciri durdurur.
Kod ayrımı: `MODEL_NOT_FOUND`, `MODEL_TERMS_REQUIRED` ve
`CREDIT_REQUIRED`. Pinler: `tests/test_aday135.py`,
`tests/test_aday132.py`, `tests/test_aday109.py`.

## aday-132 (2026-12-12): NVIDIA NIM sağlayıcı
Kullanıcı anahtarı canlı sınandı: `GET /v1/models` 200 (33 model);
sohbet modelleri yanıt verir (`thinkingmachines/inkling-2-small`,
`poolside/laguna-xs-2.1`, `moonshotai/kimi-k3.1-pro`,
`nvidia/nemotron-3.5-lightning-30b-a3b`).
Sağlayıcı en sade hâliyle eklendi: `PROVIDERS["nvidia"]`, anahtar kontrolü
(`/v1/models`), hız sınırı, `call_nvidia` (akışsız sohbet dalı),
`_call_economic_summary_once` NVIDIA dalı (OpenRouter ile aynı
OpenAI-uyumlu `choices` biçimi), `NVIDIA_TIMEOUT_SEC`, zincir sırası
son halka (`groq > ollama > openrouter > nvidia`), NV düğmesi ve KVKK
etiketi. Akışlı sohbet değişmez (NVIDIA akışsız çalışır). Pinler:
`tests/test_aday132.py` (offline fake-session). Anahtar yalnız yerel
ayar dosyalarında durur; Git'e girmez.

## aday-131 (2026-12-12): Akışsız yollarda ücretsiz-önce sağlayıcı zinciri
`_call_economic_summary_chained`: ilk sağlayıcı kullanıcının seçimi; sonra
ayar `provider_chain` ya da `PDFCHAT_PROVIDER_CHAIN` (virgüllü), varsayılan
`groq > ollama > openrouter`. Yedek kendi ilk modelini ve kendi anahtarını
kullanır; anahtarsız atlanır. Yalnız geçici hatada (zaman aşımı, 429, 5xx)
sıradakine geçilir; kalıcı hata, KVKK-reddi ve iptal zinciri durdurur.
`strict_exact` (doğrulanmış plan) zincire girmez. Tam metin özeti ve OCR
soruları zincirle çalışır; normal akışlı sohbet değişmez. Zincir de geçici
hatayla biterse son hata çağırana gider — ağ yoksa mevcut çevrimdışı yedek
devrededir (bkz. should_fall_offline).

## aday-130 (2026-12-12): Yalnız-yerel kalıcı kilit + gönderim-öncesi şeffaflık
Tasarım: dogrulama/aday-130-yerel-kilit-ui-tasarimi.md (Seçenek-A). Öncelik: env (PDFCHAT_YEREL_SENARYO) > config.toml [gizlilik] yalniz_yerel > varsayılan true. Sağlayıcı satırı altına "Yalnız-yerel modu (belge-içerik ağa-gönderilmez)" düğmesi (anında-kalıcı yazım); chat-başlığında rozet: 🛡 yalnız-yerel / ☁ {sağlayıcı}. Kilit-açık + yerel-yetersiz + anahtar-kurulu ise üç-seçenekli açık onay: bu-sohbet-için-izin / bu-belge-için-hatırla / iptal; iptalde ağ-çağrısı YOK, çevrimdışı ekstraktif yanıt. Ağ-katmanı (aday-92 KVKK kapısı) yedek-kapı olarak aynı akışı uygular. Pinler: tests/test_aday130.py (9 test; üç-dal + env-ezmesi + <50ms toggle + iptalde post-yok + rozet + tek-pencere üç-düğme). MANIFEST.sha256 yenilendi (391 satır; paket_dogrula OK).

## B1 (2026-12-12): HTML kelime sırası — shim satır-gruplama + span üretimi
Kök: `_satir_gruplari` `round(oy/2)` anahtarı ±1.4pt baseline-jitter'ı yanlış satırlara bölüyordu + dict span'ları tek-run altında toplayıp bbox-x ile sıralamak karışık fontlu satırda kelimeleri taşıyordu (shim: 'cumlede vurgulu ... Bu'; pymupdf doğru). Düzeltme (`src/pdfchat_pdfium_compat.py`): oy-farkı toleransı (`max(2.0, 0.25×size)`) zincirleme satır gruplama + ardışık-run span'ları (bbox-x sıralama kaldırıldı). Pinler: `tests/test_b1_sira.py` (3 test: jitter'li fikstürde sıra + kaynak pinleri + HTML E2E). Regresyon: aday92/94/95/96/99/130 ile 42 passed; ruff temiz; MANIFEST yenilendi.


## aday-126 (2026-12-12): test_manager sahte df — ortam-bağımlı 5GB-guard flaky'si kapandı
Kök: appimage() 5GB-disk-guard'ı gerçek `df -Pk $ROOT/dist` okuyordu; testler tmp_path → küçük-tmpfs'de (`/tmp` ~2GB boş) guard-RED → 3 test düşüyordu (test_all + 2 appimage testi). Kod-bug değil, test-kusuru. Düzeltme: `_mock_project` + `test_all_invokes_expected_steps` fakebin'ine sahte `df` (27GB boş bildirir; eşiğin üstünde) — guard yapısı aynen sınanır, yalnız ölçüm yapaydır. Üretim betiği aynen kaldı. Pinler: test_manager içinde 2 aday-126 testi (sahte-df çıktısı + awk $4 okuması; kaynak pinleri). Doğrulama: test_manager 35 passed; ruff temiz; MANIFEST yenilendi.

## aday-114 (2026-11-18): builder-imaj-stampı — eski-imaj-tuzası kapandı
Kullanıcı-logu-1: libc6-dev-yamasına RAĞMEN --nuitka aynı limits.h-FATAL'i
üretti. Kök: pdf-chat.sh builder imajlarını SADECE etiket-yoksa kuruyordu
(eski pdf-chat-nuitka-builder:dev yerinde durdu; yamalı Dockerfile hiç
baking edilmedi). Yeni builder_imaji() helper'ı: Dockerfile-sha256'sı
dist/.builder-stamp/<ad>.sha256 stampıyla uyuşmazsa (veya imaj/stamp yoksa)
rebuild; stamp yalnız başarılı build'den sonra yazılır. Üç builder (nuitka/
exe/mingw) aynı yapıya geçirildi. Ana imaj (pdf-chat:dev) bilinçli kapsam-
dışı: onun rebuild'i explicit --build/--all ritüelidir.
