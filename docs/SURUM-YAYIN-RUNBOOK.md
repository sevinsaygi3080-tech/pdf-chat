# Sürüm Yayını Runbook'u

Bu belge PDF Chat sürümlerinin hazırlanması, yayımlanması ve yayın sonrası
doğrulanması için tek kaynaktır. Sürümleri ekip üyeleri tek başına
çıkarabilmelidir; komutlar `sevinsaygi3080-tech/pdf-chat` deposu ve
`main` dalı için verilmiştir.

## Ön koşullar

- Çalışma ağacı temiz olmalı. `main` korumalı olduğundan sürüm hazırlığı
  ayrı bir dalda yapılır ve PR ile birleştirilir; `main`'e doğrudan push
  edilemez. Detached HEAD ile `--no-push` dışında komut çalıştırılmaz.
- Docker çalışıyor olmalı. Windows EXE derlemesi için konakta Python, pip,
  uv ve Wine derleme imajı gerekir.
- GitHub Actions self-hosted runner'ı `[self-hosted, Linux, X64, pdfchat]`
  etiketleriyle çevrimiçi olmalı.
- Yerel yedek yayın için `GITHUB_TOKEN` veya `GH_TOKEN` (Contents: write)
  gerekir; token asla komut geçmişine, dosyaya veya commit'e yazılmaz.
- Sürüm numarası `src/pdfchat_version.py` içindeki `APP_VERSION` ile
  eşleşmelidir. Etiket biçimi `vX.Y.Z` olmalıdır.

## CI ve otomasyon

- `.github/workflows/ci.yml`: secret scan, manifest doğrulama, sürüm etiketi doğrulaması (`Release dry-run` işi), `actionlint` ve duman testleri.
- `.github/workflows/tam-test.yml`: tam test seti; haftalık Pazartesi 03:00 UTC ve sürüm öncesi kapı. Elle: `gh workflow run "Tam Test Seti" -f isci=4`.
- `.github/workflows/surum-butunlugu.yml`: haftalık yayın bütünlüğü; elle: `gh workflow run "Sürüm Bütünlüğü" -f etiket=vX.Y.Z`.
- `.github/workflows/runner_saglik.yml`: 10 dakikalık kuyruk denetimi; 10 dakikayı aşan işlerde `Runner sağlık uyarısı` issue'su açar.
- `.github/workflows/runner_kurtarma.yml`: runner bağlantısı kopan başarısız koşuları bir kez yeniden dener.
- CircleCI: `.circleci/config.yml` içindeki `checks` işi hızlı PR kontrollerini yapar; uzun derleme ve tam test self-hosted runner'da kalır.

`main` için zorunlu kontroller: `Secret scan`, `Manifest check`, `Release dry-run`, `validate` ve `ci/circleci: checks`. Güncel sürüm `v3.20.0`'dir; `v3.16.0` ve `v3.17.0` release kayıtları sahip onayıyla kaldırılmış, Git etiketleri korunmuştur.

## Yayın akışı özeti

`.github/workflows/release.yml` etiket push'unda veya
`workflow_dispatch` ile çalışır:

0. `tam_test`: `.github/workflows/tam-test.yml` çağrılır ve tam test seti
   koşar (~32 dk). Bu kapı yeşil olmadan sonraki işler başlamaz. Aynı iş
   akışı haftalık olarak (Pazartesi 03:00 UTC) ve `Actions → Tam Test Seti`
   üzerinden elle de çalıştırılabilir.
1. `hazirla`: `preflight` ve `tam_test` sonrasında etiketi doğrular,
   `APP_VERSION` ile karşılaştırır ve release sayfasını (gerekirse taslak
   olarak) oluşturur.
2. `appimage`, `exe` ve `offline_pack`: `hazirla` sonrasında **paralel**
   çalışır. AppImage içerik/boyut kapısından, EXE xvfb + Wine duman testinden
   geçer. `offline_pack` FastEmbed modelini ve dört Argos çeviri paketini
   SHA-256 doğrulamalı `.tar.xz` ve `.zip` arşivlerine paketler.
3. `release`: tüm asset'leri indirir; `SHA256SUMS`, CycloneDX SBOM ve provenance
   belgelerini üretir, yükler, release'i yayımlar ve API doğrulamasını yapar.

Derleme önbellekleri self-hosted runner'da checkout dışındaki paylaşılan
klasörde tutulur (`PDFCHAT_CACHE_DIR` / `PDFCHAT_MODEL_CACHE`). Yerel
derlemelerde varsayılan kök `~/.cache/pdfchat` altındadır.

## v3.16.0 sürüm notları

- Etiket: `v3.16.0` (kaynak commit `2852051`). Sürüm, `cbf9a87` ve
  `2852051` meta commit'ini içerir.
- AppImage içeriği budandı: gereksiz katmanlar ve `__pycache__` ayıklanır;
  paket boyutu ve zorunlu dosyalar `scripts/appimage_denetle.py` ile
  denetlenir.
- Etiketten önce meta commit'i oluşturulur ve etiket bu commit'e konur;
  paketlere yazılan `BUILD-COMMIT` yayın kaynağıyla birebir eşleşir.
- Yükleme sonrası GitHub API doğrulaması (`release_dogrula.py`) release
  durumunu, asset boyutlarını ve SHA-256 özetlerini denetler.
- v3.16.0 etiketinden sonra `main`'e gelen ve bir sonraki sürüme dahil
  olacak işler: FastEmbed modelinin AppImage dışına alınması, tek komutluk
  sürüm yayını, AppImage kapısı, runner kopma otomatik yeniden denemesi,
  tedarik zinciri pinleri/SBOM-provenance, yerel yedek yayında Windows EXE
  desteği ve paylaşılan derleme önbellekleri/paralel derleme.

### Eski kısmi yayın kayıtlarının temizliği (2026-12-29)

Güncel ve eksiksiz sürüm `v3.20.0`'dir; AppImage, Windows EXE, iki `.sha256`,
`SHA256SUMS`, SBOM ve provenance asset'lerinin tamamı yüklenmiştir. Yayın
için `onarim=true` akışı, gerçek asset indirme kontrolü ve AppImage
`--self-test` doğrulaması geçmiştir.

`v3.16.0` için eksik yayımlanmış kayıt ve aynı etiketin taslağı ile `v3.17.0`
taslağı depo sahibinin onayıyla GitHub Releases sayfasından silinmiştir. Git
etiketleri `v3.16.0` ve `v3.17.0` geriye dönük izlenebilirlik için korunur;
bu etiketlerin artık bir release kaydı yoktur.

Bu iki etiketi eski araçlarla yeniden yayımlamayın; `v3.16.0` dönemindeki
betikler Windows EXE paketlemesini içermediği için eksik release üretir.
Bunun yerine güncel ve eksiksiz `v3.20.0` veya sonraki sürümü kullanın;
bakım gerekirse yeni bir yama sürümü çıkarın.

## Adım adım yayın kontrol listesi

### 1. Depoyu, runner ortamını ve sürümü hazırla

- [ ] Etiket atmadan önce release runner'ında ortam ön kontrolünü çalıştır:

```bash
python3 scripts/release_preflight.py
```

Docker, disk alanı, Wine/EXE builder, uv, model önbelleği ve GitHub upload
erişimi bu adımda denetlenir. `HATA` satırı varsa etiket atmadan önce giderin.

- [ ] `main` dalına geç ve temiz çalışma ağacı elde et:

```bash
git fetch origin
git switch main
git pull --ff-only origin main
git status --short
```

- [ ] Mevcut sürümü ve meta kaydını doğrula:

```bash
grep -m1 'APP_VERSION' src/pdfchat_version.py
python3 scripts/artefakt_tazelik.py --strict
python3 scripts/paket_dogrula.py
```

- [ ] Sürüm hazırlığı planını önce gör:

```bash
python3 scripts/surum_yayinla.py vX.Y.Z --pr --dry-run
```

### 2. Sürümü etiketle ve yayını tetikle

- [ ] Sürümü yükselt, MANIFEST'i tazele, sürüm/meta commit'lerini oluştur ve
  `origin/main` tabanlı sürüm dalını push et; PR'ı aç:

```bash
python3 scripts/surum_yayinla.py vX.Y.Z --pr
gh pr create --fill --base main
```

- [ ] PR'ı **merge commit** ile birleştir; squash veya rebase etiketin
  gösterdiği commit'i `main` geçmişinden koparır. PR zorunlu kontrollerden
  yeşil geçip birleştikten sonra etiketi push et; release iş akışı etiket
  push'uyla kendiliğinden başlar:

```bash
git switch main
git pull --ff-only origin main
git push origin vX.Y.Z
```

Elle tetiklemek gerekiyorsa:

```bash
gh workflow run "Sürüm Paketleri" -f etiket=vX.Y.Z
```

### 3. İş akışını izle

- [ ] Çalışmayı bul ve bitişini bekle:

```bash
gh run list --workflow "Sürüm Paketleri" --limit 5
gh run watch <RUN_ID> --exit-status
```

- [ ] `tam_test`, `preflight`, `hazirla`, `appimage`, `exe` ve `release`
  işlerinin yeşil olduğunu doğrula. Tam test seti yaklaşık 32 dakika sürer.
  `runner_saglik.yml` her 10 dakikada bir kuyruğu denetler; 10 dakikadan uzun
  bekleyen iş varsa `Runner sağlık uyarısı` issue'su açar.
  Runner bağlantısı koparsa `runner_kurtarma.yml` ikinci denemeyi
  kendiliğinden başlatır; bir kez daha yeniden denemek için:

```bash
gh run rerun <RUN_ID> --failed
```

- [ ] Hata varsa ilgili işin günlüğünü oku:

```bash
gh run view <RUN_ID> --log-failed
```

### 4. Yerel yedek yayın (iş akışı çalışmazsa)

Yerel doğrulama için `squashfs-tools` (`unsquashfs`) ve
`defusedxml==0.7.1` kurulu olmalıdır.

- [ ] Yerel derleme planını doğrula:

```bash
GITHUB_TOKEN=... python3 scripts/yerel_release.py vX.Y.Z --dry-run
```

- [ ] AppImage ve Windows EXE'yi paralel derleyip GitHub Release'e yükle:

```bash
GITHUB_TOKEN=... python3 scripts/yerel_release.py vX.Y.Z
```

Betik önce mevcut AppImage/EXE dosyalarını kullanır; eksik olanları
paylaşılan önbelleklerden yararlanarak derler, `.sha256` dosyalarını üretir
ve API doğrulamasını yapar.

- [ ] Çevrimdışı veri paketi eksikse üret ve yükle:

```bash
export PDFCHAT_TRANSLATE_CACHE="${PDFCHAT_TRANSLATE_CACHE:-../.pdfchat-cache/translate}"
python3 scripts/offline_paket_uret.py --cikti-dizini dist/offline \
  --fastembed-kaynak "$PDFCHAT_MODEL_CACHE" \
  --ceviri-kaynak "$PDFCHAT_TRANSLATE_CACHE"
GH_TOKEN=... python3 scripts/release_yukle.py vX.Y.Z dist/offline/*
```

- [ ] Release belgelerini tamamla (iş akışındaki `release` işi çalışmadıysa):

```bash
mkdir -p release-dosyalari
gh release download vX.Y.Z --dir release-dosyalari --clobber
python3 scripts/release_belgeleri_uret.py X.Y.Z vX.Y.Z release-dosyalari
GITHUB_TOKEN=... gh release upload vX.Y.Z \
  release-dosyalari/SHA256SUMS \
  "release-dosyalari/pdf-chat-X.Y.Z-sbom.cdx.json" \
  "release-dosyalari/pdf-chat-X.Y.Z-provenance.json" --clobber
```

- [ ] Release taslak kaldıysa yayımla:

```bash
gh release edit vX.Y.Z --draft=false
```

### 5. Upload kurtarma senaryosu (HTTP 408 / zaman aşımı)

Büyük AppImage veya EXE ZIP yüklemesi 408, bağlantı kopması veya zaman aşımıyla
kesilirse sırayla aşağıdaki adımları uygulayın. Önce mevcut durumu kanıtlayın;
mevcut bir asset'i doğrulamadan silmeyin.

#### 5.1 Tespit

```bash
gh release view vX.Y.Z -R sevinsaygi3080-tech/pdf-chat \
  --json isDraft,tagName,url,assets
gh run view <RUN_ID> --log-failed
```

Asset listesinde beklenen paket yoksa veya `state` değeri `uploaded` değilse
yükleme yarım kalmıştır. Önce yerel dosyaları indirip doğrulayın:

```bash
rm -rf release-dosyalari && mkdir release-dosyalari
gh release download vX.Y.Z -R sevinsaygi3080-tech/pdf-chat \
  --dir release-dosyalari --clobber
python3 scripts/release_dogrula.py vX.Y.Z \
  --dosya-dizini release-dosyalari \
  --repo sevinsaygi3080-tech/pdf-chat
```

`release_dogrula.py` eksik asset, yanlış boyut veya SHA-256 uyuşmazlığını
raporlar. GitHub'da `state: starter` kalan asset yükleme tamamlanmadan oluşmuş
bir kalıntıdır; yeniden yükleme öncesinde kaldırılması gerekir.

#### 5.2 Karar yetkisi

| Durum | İlk uygulama | Karar mercii |
|---|---|---|
| Asset eksik veya `starter`; runner çalışıyor | `onarim=true` iş akışı | Sürüm sahibi |
| Mevcut asset bozuk/boyut veya SHA-256 uyuşmuyor | Yerel dosyayı doğrula, `release_yukle.py` ile yenile | Sürüm sahibi |
| Runner çevrimdışı veya iş kuyruğa takılmış | Runner'ı kontrol et; gerekirse yeniden başlat | Runner yöneticisi |
| Token/izin hatası veya tekrarlanan 408 | Token/erişim ve ağ bağlantısını kontrol et; gerekliyse yeni sürümle ilerle | Depo yöneticisi |
| Release'i silmek veya taslağa almak gerekiyor | Değişiklikten önce onay al | Depo yöneticisi |

Kural: yalnızca yerel boyut ve SHA-256 doğrulaması geçmiş bir dosyayı
yükleyin. Eski asset'i ezmek için `--clobber` veya `release_yukle.py`
kullanılacaksa, önce aynı dosyanın yerel doğrulamasını tamamlayın.

#### 5.3 Otomatik onarım

Eksik asset varsa iş akışını idempotent onarım modunda çalıştırın; mevcut
paketler korunur, eksikler yeniden derlenip yüklenir ve doğrulama tekrarlanır:

```bash
gh workflow run "Sürüm Paketleri" \
  -f etiket=vX.Y.Z -f onarim=true
gh run list --workflow "Sürüm Paketleri" --limit 3
gh run watch <RUN_ID> --exit-status
```

Onarım modu `hazirla`, `appimage`, `exe` ve `release` adımlarını yeniden koşar.
`onarim=true` iken release üzerinde zaten bulunan AppImage/EXE asset'leri
yeniden derlenmez; eksik olanlar derlenir. Yükleme adımı
`scripts/release_yukle.py` üzerinden yeniden denenir, yükleme öncesi/sonrası
boyut ve SHA-256 doğrular.

#### 5.4 Elle yükleme ve `--clobber`

İş akışını çalıştıramıyorsanız önce yerel dosyayı doğrulayın, ancak ondan
sonra eski asset'i ezin:

```bash
# Yerel dosya gerçekten tamamlanmış mı?
ls -lh "dist/pdf-chat-X.Y.Z-x86_64.AppImage"
sha256sum "dist/pdf-chat-X.Y.Z-x86_64.AppImage"

# Tercih edilen güvenli yol: yeniden deneme + digest doğrulaması
GITHUB_TOKEN=... python3 scripts/release_yukle.py vX.Y.Z \
  "dist/pdf-chat-X.Y.Z-x86_64.AppImage" \
  "dist/pdf-chat-X.Y.Z-x86_64.AppImage.sha256"

# Alternatif: gh CLI ile açıkça üzerine yaz
gh release upload vX.Y.Z \
  "dist/pdf-chat-X.Y.Z-x86_64.AppImage" \
  "dist/pdf-chat-X.Y.Z-x86_64.AppImage.sha256" --clobber
```

Aynı işlemi EXE ZIP ve `.sha256` dosyası için tekrarlayın. Eski bir etiketi
kurtarırken çalışma ağacını etiket commit'ine sabitleyin; aksi hâlde yükleme
güncel `main` derlemesini eski sürümün altına koyabilirsiniz.

#### 5.5 Belgeleri yeniden üret ve doğrula

Paketler tamamlandıktan sonra eksik `SHA256SUMS`, SBOM ve provenance
dosyalarını yeniden üretin:

```bash
rm -rf release-dosyalari && mkdir release-dosyalari
gh release download vX.Y.Z -R sevinsaygi3080-tech/pdf-chat \
  --dir release-dosyalari --clobber
python3 scripts/release_belgeleri_uret.py X.Y.Z vX.Y.Z release-dosyalari
GITHUB_TOKEN=... python3 scripts/release_yukle.py vX.Y.Z \
  release-dosyalari/SHA256SUMS \
  "release-dosyalari/pdf-chat-X.Y.Z-sbom.cdx.json" \
  "release-dosyalari/pdf-chat-X.Y.Z-provenance.json"
```

Son olarak "Yayın sonrası doğrulama komutları" bölümünü baştan çalıştırın.
Kurtarma tamamlandıysa sürüm kaydına/PR'ye hangi asset'in yeniden yüklendiğini
ve doğrulama sonucunu not edin.

## Yayın sonrası doğrulama komutları

`.github/workflows/surum-butunlugu.yml` her pazartesi 05:00 UTC’de en son
yayımlanmış sürümü indirir; zorunlu asset’leri, `SHA256SUMS`, API SHA-256
özetlerini ve AppImage `--self-test` sonucunu doğrular. Belirli bir sürümü
elle doğrulamak için:

```bash
gh workflow run "Sürüm Bütünlüğü" -f etiket=vX.Y.Z
```

Aşağıdaki komutları yayın tamamlandıktan sonra çalıştırın; çıktıları
release kaydına eklemek bilgi kaybını önler.

### 1. Release durumu ve asset listesi

```bash
gh release view vX.Y.Z \
  -R sevinsaygi3080-tech/pdf-chat \
  --json isDraft,tagName,url,assets
```

Beklenen asset'ler:

- `pdf-chat-X.Y.Z-x86_64.AppImage`
- `pdf-chat-X.Y.Z-x86_64.AppImage.sha256`
- `pdf-chat-X.Y.Z-windows-x86_64.zip`
- `pdf-chat-X.Y.Z-windows-x86_64.zip.sha256`
- `pdf-chat-X.Y.Z-offline-data.tar.xz`
- `pdf-chat-X.Y.Z-offline-data.zip`
- `SHA256SUMS`
- `pdf-chat-X.Y.Z-sbom.cdx.json`
- `pdf-chat-X.Y.Z-provenance.json`

Tüm asset'lerin `state: uploaded` ve `isDraft: false` olduğundan emin olun.

### 2. API üzerinden boyut, SHA-256, indirme ve AppImage smoke doğrulaması

`release_dogrula.py` asset'lerin boyut ve SHA-256 özetlerini doğrulamanın yanında
indirme bağlantılarını 1 baytlık aralık isteğiyle dener ve indirilen AppImage
üzerinde geçici veriyle `--self-test` çalıştırır.

```bash
export GH_TOKEN=...
rm -rf release-dosyalari
gh release download vX.Y.Z \
  -R sevinsaygi3080-tech/pdf-chat \
  --dir release-dosyalari --clobber
python3 scripts/release_dogrula.py vX.Y.Z \
  --dosya-dizini release-dosyalari \
  --repo sevinsaygi3080-tech/pdf-chat
```

### 3. İndirilen dosyaların toplu SHA-256 kontrolü

```bash
(cd release-dosyalari && sha256sum -c SHA256SUMS)
```

### 4. Etiket, sürüm ve iş akışı doğrulaması

```bash
git ls-remote --tags origin "vX.Y.Z*"
python3 scripts/surum_etiketi_dogrula.py vX.Y.Z
gh run list --workflow "Sürüm Paketleri" --limit 3
```

- Tag commit'inin sürüm/meta commit'lerini içerdiğini kontrol edin:
  `git log --oneline -2 vX.Y.Z`.
- Workflow'un en son `success` sonucuyla bittiğini doğrulayın.
- Yerelde AppImage varsa içerik/boyut kapısını yeniden çalıştırın:

```bash
python3 scripts/appimage_denetle.py "dist/pdf-chat-X.Y.Z-x86_64.AppImage"
```

### 5. Yayın sonrası son kontrol

- [ ] Release sayfası yayımlanmış ve tüm asset'ler yüklenmiş.
- [ ] `SHA256SUMS` indirilen tüm dosyalarla doğrulanmış.
- [ ] Tag, workflow ve `main` üzerindeki sürüm commit'i birbiriyle uyumlu.
- [ ] SBOM ve provenance dosyaları release'te mevcut.
- [ ] Varsa eksik/kırık asset'ler `gh release upload ... --clobber` ile
  yeniden yüklenmiş ve doğrulama tekrar çalıştırılmış.
