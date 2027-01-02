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

Varsayılan çıktı `dist/pdf-chat-<sürüm>-x86_64.AppImage` olur. `APP_VERSION` ayarlanırsa dosya adı bu sürüm değerini kullanır. AppImage boyutunu küçük tutmak için FastEmbed ONNX modeli ve Argos çeviri paketleri gömülmez; ilk kullanımda indirilir veya release sayfasındaki isteğe bağlı çevrimdışı veri paketiyle içe aktarılır. Üretilen dosyayı çalıştırılabilir yapıp başlatabilirsiniz:

```bash
chmod +x dist/pdf-chat-<sürüm>-x86_64.AppImage
./dist/pdf-chat-<sürüm>-x86_64.AppImage
```

Depoda sabit bir indirme bağlantısı yoktur; yukarıdaki komut yerel derleme içindir.

## Sürüm paketleri (GitHub Release)

`v<APP_VERSION>` gibi bir sürüm etiketi push edilince `.github/workflows/release.yml` iş akışı çalışır. İş akışı önce runner ortamını (Docker, disk, Wine/EXE builder, uv, model önbelleği ve GitHub upload erişimi) `scripts/release_preflight.py` ile denetler; bu kontrol etiketten önce elle de `python3 scripts/release_preflight.py` olarak çalıştırılabilir. Ardından etiket sürümünün `APP_VERSION` değeriyle aynı olduğunu ve `dogrulama/derleme-meta.toml` kaydının etikete kaynak farkı olmadan dahil olduğunu denetler. Sonra AppImage ve Windows EXE paketlerini Docker ile derler ve isteğe bağlı çevrimdışı veri paketini üretir. Üç paketi GitHub Release sayfasına yükler:

- `pdf-chat-<sürüm>-x86_64.AppImage` ve `.sha256` dosyası
- `pdf-chat-<sürüm>-windows-x86_64.zip` (içinde `pdf-chat.exe` ve `_internal/` klasörü) ve `.sha256` dosyası
- `pdf-chat-<sürüm>-offline-data.tar.xz` ve `pdf-chat-<sürüm>-offline-data.zip` (FastEmbed MiniLM ONNX modeli, dört Argos çeviri paketi, `SHA256SUMS` ve kullanım notları)

Çevrimdışı veri paketini AppImage içine aktarmak için:

```bash
./pdf-chat-<sürüm>-x86_64.AppImage \
  --offline-data-yukle pdf-chat-<sürüm>-offline-data.tar.xz
./pdf-chat-<sürüm>-x86_64.AppImage --offline-data-durum
```

Paket Linux'ta elle de açılabilir: `tar -xJf pdf-chat-<sürüm>-offline-data.tar.xz -C ~/.local/share/pdf-chat/data`. Zip biçimi aynı `system/` düzenini taşır. Arşiv yalnızca model ve çeviri verisi içerir; API anahtarı, kullanıcı verisi, GGUF modeli veya OCR verisi içermez.

İş akışı elle de başlatılabilir (`workflow_dispatch`, girdi `etiket`). Manuel başlatmada `taslak` seçeneği açık release yerine taslak release oluşturur. Etiket push'unda taslak istenirse depo değişkeni `TASLAK_RELEASE=true` ayarlanır.

Yarım kalan bir yayını onarmak için iş akışını `onarim=true` ile çalıştırın:

```bash
gh workflow run "Sürüm Paketleri" -f etiket=v<APP_VERSION> -f onarim=true
```

Onarım modunda mevcut AppImage/EXE asset'leri korunur, yalnız eksik paketler derlenip yüklenir; çevrimdışı veri paketi her koşuda yeniden üretilir. Ardından release belgeleri ve API doğrulaması yeniden çalıştırılır.

Derlemeden sonra `scripts/appimage_denetle.py` AppImage içinde zorunlu dosyaları, `__pycache__`/`.pyc` bulunmamasını ve 256 MiB üst boyut sınırını denetler. Yükleme, `scripts/release_yukle.py` üzerinden yeniden denemeli yapılır; her dosyanın yükleme öncesi ve sonrası boyutu ile SHA-256 özeti GitHub API'den doğrulanır. İş akışı `scripts/release_dogrula.py` ile release durumunu ve tüm asset'leri son kez denetler; eksik veya yarım kalan yükleme işi kırmızıya çevirir. Release’e ayrıca toplu `SHA256SUMS`, CycloneDX SBOM (`pdf-chat-<sürüm>-sbom.cdx.json`) ve provenance kaydı (`pdf-chat-<sürüm>-provenance.json`) eklenir.

EXE yüklenmeden önce duman testi koşar: `scripts/exe_duman.sh` imaj içinde xvfb + wine ile EXE'yi açar. Günlükte "Zeyrek hazır" ve "Sistem veri preloader tamamlandı" satırları yoksa iş akışı durur ve release oluşmaz.

EXE'yi elle derlemeden önce `bash scripts/exe_site_hazirla.sh` çalıştırın. Bu betik `build/py-site` klasörünü hazırlar; `Dockerfile.exe` bu klasörü kullanır. GitHub Actions bu adımı kendisi yapar.

Tek komutla sürümü yükseltmek, MANIFEST'i tazelemek, sürüm ve meta
commit'lerini oluşturmak, etiketi bu commit'e koymak ve dal + etiketi push
edip release iş akışını tetiklemek için:

```bash
python3 scripts/surum_yayinla.py v<YENI_SURUM>
```

Yalnızca sürümün mevcut kaynak commit'ine sabitlenmiş meta commit'ini ve
etiketi oluşturmak için `python3 scripts/surum_etiketle.py v<APP_VERSION> --push`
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

## Belgeler

- [Kullanım kılavuzu (Türkçe)](docs/KULLANIM.md) — ilk açılış, PDF ve oturumlar, gizlilik, dışa aktarma, sorun giderme.
- [Sürüm yayın runbook'u](docs/SURUM-YAYIN-RUNBOOK.md) — sürüm çıkarma, yedek yayın ve yayın sonrası doğrulama adımları.
- [Komut satırı man sayfası](man/pdf-chat.1) — `pdf-chat.sh` yönetim komutları.
- [Tarihsel geliştirme günlüğü](dogrulama/README-gelistirme-arsivi.md) — önceki README'deki dahili geliştirme notları.

## Lisans ve üçüncü taraf bildirimleri

Yazılım [`MIT Lisansı`](LICENSE) ile lisanslanmıştır. Üçüncü taraf bileşenler kendi lisanslarına tabidir; paket ve lisans ayrıntıları [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) dosyasında yer alır. Bu bildirimler ve lisans dosyaları yazılımla birlikte korunmalıdır.

## Proje

Kaynak kodu ve proje geçmişi: [sevinsaygi3080-tech/pdf-chat](https://github.com/sevinsaygi3080-tech/pdf-chat).

- Katkı rehberi: [CONTRIBUTING.md](CONTRIBUTING.md)
- Güvenlik açığı bildirimi: [SECURITY.md](SECURITY.md)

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
