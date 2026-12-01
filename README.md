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

Varsayılan çıktı `dist/pdf-chat-3.12.0-x86_64.AppImage` olur. `APP_VERSION` ayarlanırsa dosya adı bu sürüm değerini kullanır. Üretilen dosyayı çalıştırılabilir yapıp başlatabilirsiniz:

```bash
chmod +x dist/pdf-chat-3.12.0-x86_64.AppImage
./dist/pdf-chat-3.12.0-x86_64.AppImage
```

Depoda sabit bir indirme veya GitHub Release bağlantısı yoktur; yukarıdaki komut yerel derleme içindir.

## Belgeler

- [Kullanım kılavuzu (Türkçe)](docs/KULLANIM.md) — ilk açılış, PDF ve oturumlar, gizlilik, dışa aktarma, sorun giderme.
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
