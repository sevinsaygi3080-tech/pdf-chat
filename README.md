# PDF Chat

PDF Chat, PDF belgelerini masaüstü arayüzünde açıp içerikleri hakkında sohbet etmeye, belge kütüphanesini ve oturum geçmişini yönetmeye yarayan bir Linux uygulamasıdır. Kullanıcı arayüzü Türkçedir.

**English:** PDF Chat is a Linux desktop application for opening PDF documents, chatting about their contents, and managing a document library and conversation history. The user interface is Turkish. Prebuilt packages are published on the [Releases](https://github.com/sevinsaygi3080-tech/pdf-chat/releases) page.

## Destek matrisi / Support matrix

| Platform | Paket / Package | Durum / Status |
| --- | --- | --- |
| Linux x86_64 (glibc ≥ 2.36) | AppImage (GitHub Release) | Desteklenen / Supported |
| Linux x86_64 | `./pdf-chat.sh --run` (Docker + X11/XWayland) | Geliştirme / Development |
| Windows x86_64 | `pdf-chat-<sürüm>-windows-x86_64.zip` | Deneysel / Experimental |

Windows EXE paketi Release ile dağıtılır ve Wine duman testinden geçer; birincil desteklenen dağıtım Linux AppImage'dir.

## Hızlı başlangıç

Desteklenen yönetim ve derleme yolu Linux x86_64 üzerinde Docker Engine kullanır. Debian 13 hedeflenen ortamdır. Docker Engine ve çalışır bir X11/XWayland masaüstü oturumu gerekir.

```bash
git clone https://github.com/sevinsaygi3080-tech/pdf-chat.git
cd pdf-chat
./pdf-chat.sh --run
```

İlk çalıştırmada betik gerekli Docker imajını hazırlar. Uygulama penceresinde desteklenen bir sağlayıcıyı seçin, API anahtarınızı girin ve kullanılabilir bir model seçin. Sağlayıcı hesabı ve internet erişimi gerekir. Yerel kurulum adımları, belge iş akışları ve gizlilik açıklaması için [Türkçe kullanım kılavuzuna](docs/KULLANIM.md) bakın.

### Temel komutlar

| Komut | Amaç |
| --- | --- |
| `./pdf-chat.sh --run` | Docker imajını hazırlar ve uygulamayı açar. |
| `./pdf-chat.sh --appimage` | Linux AppImage üretir. |
| `./pdf-chat.sh --exe` | Windows EXE paketini üretir (önce `bash scripts/exe_site_hazirla.sh`; Docker + Wine). |
| `./pdf-chat.sh --test` | Test paketini çalıştırır. |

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

Yayımlanan sürümlerde Linux AppImage, Windows EXE zip, isteğe bağlı çevrimdışı veri paketi, `SHA256SUMS`, CycloneDX SBOM ve provenance kaydı bulunur. Sürüm yayınlama, doğrulama ve onarım adımları için [Sürüm yayın runbook'u](docs/SURUM-YAYIN-RUNBOOK.md) sayfasına bakın.

Eksik kalan bir sürümü onarmak için:

```bash
gh workflow run "Sürüm Paketleri" -f etiket=v<APP_VERSION> -f onarim=true
```

Çevrimdışı veri paketini AppImage içine aktarmak için:

```bash
./pdf-chat-<sürüm>-x86_64.AppImage \
  --offline-data-yukle pdf-chat-<sürüm>-offline-data.tar.xz
./pdf-chat-<sürüm>-x86_64.AppImage --offline-data-durum
```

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
