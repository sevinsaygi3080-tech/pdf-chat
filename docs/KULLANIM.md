# PDF Chat kullanım kılavuzu

Bu kılavuz, PDF Chat'i Linux masaüstünde çalıştırma ve temel iş akışları içindir. Derleme komutlarının tamamı için [README](../README.md) ve [`pdf-chat(1)` man sayfası](../man/pdf-chat.1) kullanılabilir.

## Gereksinimler ve kurulum

`pdf-chat.sh` yönetim betiği Linux x86_64 ve Docker Engine gerektirir; Debian 13 hedeflenen ortamdır. GUI'yi `--run` ile açarken X11 veya XWayland masaüstü oturumu, `DISPLAY`, `xauth` ve `/tmp/.X11-unix` gerekir. Betik Docker imajını gerektiğinde oluşturur veya günceller.

```bash
git clone https://github.com/sevinsaygi3080-tech/pdf-chat.git
cd pdf-chat
./pdf-chat.sh --run
```

AppImage'i bu makinede oluşturmak için `./pdf-chat.sh --appimage` çalıştırın. Varsayılan çıktı `dist/pdf-chat-<sürüm>-x86_64.AppImage` dosyasıdır. AppImage oluşturulması da Docker kullanır. Depoda yayımlanmış AppImage indirme bağlantısı olduğu varsayılmamalıdır.

## Çevrimdışı veri paketi

Sürüm sayfasında AppImage ve Windows EXE yanında `pdf-chat-<sürüm>-offline-data.tar.xz` ve `.zip` dosyaları bulunur. Paket FastEmbed MiniLM ONNX modelini ve dört Argos çeviri paketini (`tr_en`, `en_tr`, `it_en`, `en_it`) içerir; API anahtarı, kullanıcı verisi, GGUF modeli veya OCR verisi içermez. Paket isteğe bağlıdır; çevrimiçi indirme akışı çalışmaya devam eder.

AppImage kullanıyorsanız paketi doğrudan içe aktarabilirsiniz:

```bash
./pdf-chat-<sürüm>-x86_64.AppImage \
  --offline-data-yukle pdf-chat-<sürüm>-offline-data.tar.xz
./pdf-chat-<sürüm>-x86_64.AppImage --offline-data-durum
```

İçe aktarma önce arşivi geçici dizine açar, yol güvenliğini ve `SHA256SUMS` özetlerini doğrular, sonra yalnızca `system/` içeriğini uygulamanın veri dizinine birleştirir. Elle kurulum için Linux'ta arşivi `~/.local/share/pdf-chat/data` altına çıkarın:

```bash
mkdir -p ~/.local/share/pdf-chat/data
tar -xJf pdf-chat-<sürüm>-offline-data.tar.xz -C ~/.local/share/pdf-chat/data
```

Zip arşivi aynı `system/` düzenini taşır; içeriği uygulamanın sistem veri köküne çıkarın. Paket yalnızca çevrimdışı dil modeli ve çeviri verisi sağlar; sohbet için seçilen sağlayıcı ayrıca çevrimiçi hesap gerektirebilir.

İsteğe bağlı paketler, `INSTALL_OPTIONAL=1 ./pdf-chat.sh --run` veya `INSTALL_OPTIONAL=1 ./pdf-chat.sh --all` ile istenebilir. Bu bağımlılıkların bazıları farklı lisanslara, AGPL bileşenleri de isteğe bağlı listeye dahildir. Kurmadan önce [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) ve [`LICENSE`](../LICENSE) dosyalarını inceleyin.

## İlk açılış

1. **Ayarlar → Sağlayıcılar** sekmesinden sağlayıcıyı seçin.
2. Sağlayıcıya ait API anahtarını girin ve sağlayıcı arayüzünden kullanılabilen bir model seçin.
3. `+ Ekle` ile bir PDF açın. Belge işlendiğinde PDF listesinde görünür; etkin belge sohbetin bağlamını belirler.
4. Sohbet alanına sorunuz yazıp gönderin.

Model ve hesap erişimi sağlayıcı tarafından belirlenir ve zamanla değişebilir. Sağlayıcı anahtarı doğrulaması, model seçimi ve hata mesajları uygulama içindeki kontrollerle yapılır.

## PDF'ler ve Kütüphane

- `+ Ekle` yerel bir PDF seçer; `∞ URL` çevrimiçi PDF adresi ekleme akışını açar.
- Kenar çubuğu etkin belgeyi gösterir. Birden fazla PDF eklediğinizde başka bir belgeyi etkinleştirebilir veya `Kütüphane` panelinden yönetebilirsiniz.
- Kütüphane, bu oturumdaki belgeleri ve kalıcı kopyaları ayrı listeler. Oturumdaki bir PDF için `Aktif yap`, `Görüntüle` ve `Kaldır` eylemleri bulunur. Görüntüleme seçeneği metin, görsel veya HTML görünümü sunabilir.
- `Kaldır`, belgeyi o anki oturum listesinden çıkarır; kalıcı kopyayı ve notları silmez. Kalıcı kopya listesindeki `Yükle` eylemi belgeyi yeniden oturuma alır.
- PDF listesi kaydırılabilir; dar pencere veya yüksek arayüz ölçeklendirmesinde listenin tamamını görmek için liste içinde kaydırın ya da pencereyi büyütün.

PDF dosyaları varsayılan olarak kullanıcı ana dizininden salt okunur bağlanır. Farklı bir klasör kullanmak için bu klasör önceden var olmalı ve mutlak yol olmalıdır:

```bash
PDFCHAT_DOCUMENTS_DIR="$HOME/PDFler" ./pdf-chat.sh --run
```

Yalnızca uygulamanın bu klasöre yazması gerekiyorsa:

```bash
PDFCHAT_DOCUMENTS_DIR="$HOME/PDFler" \
PDFCHAT_DOCUMENTS_MODE=rw ./pdf-chat.sh --run
```

`rw` izni uygulamaya bağlanan klasöre yazma yetkisi verir. Uygulamanın erişebileceği dosyaları buna göre seçin. Dışa aktarımlar için proje içindeki `documents/` klasörü Docker içinde `/exports` olarak bağlanır.

## Oturumlar ve sohbet geçmişi

PDF sohbet geçmişi oturumlarla ilişkilendirilerek otomatik kaydedilir. `Geçmiş` düğmesi kayıtlı oturumları açar; `Ctrl+H` aynı pencereyi açar. Bir oturumu seçerek görüntüleyebilir veya yükleyebilirsiniz. `Temizle` yeni bir sohbet oturumu başlatır; kayıtlı geçmişi silmekle aynı işlem değildir. Geçmiş penceresindeki silme eylemleri kalıcıdır.

Aynı mesaj iki ayrı örnekte farklı içerikle değiştirilirse çakışan sürümlerden biri kaybolmaz: önceki sürüm oturum dosyasındaki `_conflicts` kaydında kurtarılabilir biçimde saklanır ve durum çubuğunda uyarı gösterilir. Silme mezar taşları her oturumda en yeni 500 kayıtla sınırlandırılarak dosya büyümesi kontrol altında tutulur; sınırı aşan kayıtların kimlik özetleri eski yedeklerden geri dirilmeyi önlemek için ayrıca saklanır.

Oturum dosyalarını şema ve tutarlılık açısından denetlemek için:

```bash
./pdf-chat.sh --oturum-dogrula
```

Bozuk TOML, eksik/yinelenen mesaj kimliği, geçersiz revizyon ve yetim mezar taşı kayıtlarını raporlar. Güvenli düzeltmeleri uygulamak ve her dosyanın `.onarim-yedek` kopyasını saklamak için:

```bash
./pdf-chat.sh --oturum-onar
```

Daha yeni şema sürümüne sahip dosyalara onarım sırasında dokunulmaz.

Uygulama verileri varsayılan olarak ana makinede `~/pdf-chat-data` altında tutulur. Başka bir kalıcı konum için:

```bash
PDFCHAT_DATA_ROOT="/mutlak/veri/yolu" ./pdf-chat.sh --run
```

Bu klasör ayarları, oturumları, önbellekleri ve günlükleri içerir; yedekleme veya silme öncesinde içeriğini inceleyin.

Uygulama açılışta hiç yedek yoksa ya da son yedek 7 günden eskiyse `data/backups/` altına otomatik yedek alır; en yeni 5 otomatik yedek saklanır. Elle yedek almak veya bir yedeği geri yüklemek için **Ayarlar → Araçlar → Yedekleme ve Geri Yükleme** kullanılır. Yedekler `user/` klasörünün dışında tutulur; sonraki yedekler önceki yedekleri arşive katmaz.

## Çeviri geçmişi

Kenar çubuğundaki `Çeviri Geçmişi` düğmesi kayıtlı belge ve not çevirisi HTML çıktılarını listeler. `Aç` çıktıyı uygulama içi pencerede açar; `Sil` onaydan sonra dosyayı kaldırır.

## Sağlayıcılar ve gizlilik

Uygulama arayüzünde şu sohbet sağlayıcıları desteklenir: **Groq**, **Ollama**, **Cohere**, **OpenRouter** ve **NVIDIA**. NVIDIA sağlayıcısı NVIDIA NIM API anahtarı ister ve akışsız sohbet dalıyla çalışır. Hesap, model ve API anahtarı gereksinimleri sağlayıcıya göre değişir. Ollama varsayılan olarak `https://ollama.com` bulut servisini kullanır. Kendi yerel Ollama sunucunuzu kullanmak için `PDFCHAT_OLLAMA_BASE_URL` veya uygulama ayarındaki `ollama_base_url` değerini, uygulamanın çalıştığı ortamdan erişilebilen sunucu adresine ayarlayın. Docker içindeki `localhost`, ana makineniz değil uygulama konteyneridir.

Bulut sağlayıcısına PDF içeriği gönderilmeden önce uygulama açık onay ister; onay verilmezse ilgili istek gönderilmez. Yerel Ollama adresi kullanıldığında belge metni bu cihazdan çıkmaz. Sağlayıcıya gönderilen içerikler ilgili hizmetin gizlilik koşullarına tabidir.

**Ayarlar → Sağlayıcılar** sekmesindeki **Yalnız-yerel modu** ayarı, belirli finansal belge/formül sorularının yerel olarak işlenmesini etkinleştirir; bu ayar tek başına tüm sohbeti çevrimdışı yapmaz ve genel sorular seçili sohbet sağlayıcısına gidebilir. Tamamen yerel sohbet için, uygulamanın erişebildiği bir yerel Ollama sunucusunu seçin. İndirme ve çevrim içi sağlayıcı kullanımı ayrıca ağ erişimi gerektirebilir.

## Dil seçimi (Türkçe / English)

**Ayarlar → Genel** sekmesindeki `Dil` menüsünden arayüz dili seçilir: **Türkçe** (varsayılan), **English** veya **Deutsch**.

- Seçim anında görünür metinlere yansır ve kalıcı olarak kaydedilir; uygulama yeniden başlatıldığında seçili dil korunur.
- Kaydetme başarısız olursa önceki değer korunur ve durum çubuğunda bir uyarı gösterilir.
- Arayüz metinleri tek bir sözlükten (`pdfchat_ui_text`) verilir; sohbet yanıtları, PDF içeriği ve belge çevirisi bu ayardan etkilenmez — bu yalnızca arayüz dilidir.

## Tema, sistem promptu ve tanılama (Ayarlar)

- **Tema**: **Ayarlar → Genel** sekmesindeki `Açık tema` onay kutusu ya da sohbet araç çubuğundaki ☾/☀ düğmesi; seçim kalıcıdır.
- **Sistem promptu**: **Ayarlar → Genel**'deki `Sistem promptu` kutusuna tüm belgeler için geçerli talimat yazılır ve `Kaydet` ile saklanır (en fazla 500 karakter). Belgeye özel prompt için belge listesindeki satırdaki `⚙` düğmesi kullanılır; belgeye özel prompt varsa global promptun yerine geçer.
- **Tanılama araçları**: **Ayarlar → Araçlar** sekmesinde `Sistem sağlığı`, `Anahtar durumu`, `Yedekleme ve Geri Yükleme` ve `Veri klasörünü aç` bulunur.
- **Kısayol**: `Ctrl+,` Ayarlar penceresini açar.

## Sohbeti dışa aktarma

Sohbet araç çubuğundaki `Kaydet` düğmesi veya `Ctrl+S`, mevcut sohbeti şu biçimlerden biriyle dışa aktarır:

- `.txt` — mesajların düz metni.
- `.toml` — oturum kimliği, zaman ve sağlayıcı/model bilgisiyle yapılandırılmış mesajlar.
- `.md` — oturum ve etkin PDF metaverisi ile sohbet mesajları.
- `.html` — tarayıcıda görüntülenebilen sohbet kopyası.

Dışa aktarılan dosya sohbet içeriği ve biçime göre oturum/sağlayıcı metaverisi içerebilir. Yüklü tüm PDF'lerin notları ve vurguları dışa aktarılan sohbete bir bölüm olarak eklenir; birden çok belge varsa her notta belge adı da yazar. Paylaşmadan önce içeriği gözden geçirin. Dışa aktarma, PDF'in kendisini sohbet dosyasına eklemez.

## Sorun giderme

| Durum | Kontrol |
|---|---|
| Docker hatası veya imaj başlamıyor | Docker Engine'in çalıştığını ve hesabınızın Docker daemon'a erişebildiğini doğrulayın. Gerekirse `./pdf-chat.sh --build` çalıştırın. |
| GUI açılamıyor | X11/XWayland oturumunu, `DISPLAY`, `xauth` ve `/tmp/.X11-unix` yolunu kontrol edin. `--run`, geçerli bir X11/XWayland ekranı gerektirir. |
| PDF listede görünmüyor | Dosyanın seçilen klasörde ve okunabilir olduğunu doğrulayın. PDF eklendikten sonra liste alanında kaydırın ve Kütüphane panelini kontrol edin. |
| Sağlayıcı isteği başarısız | API anahtarını, ağ bağlantısını, hesap/model erişimini ve seçili Ollama URL'sini doğrulayın. Sağlayıcı tarafındaki model listeleri değişebilir. |
| Tarama PDF'inde metin bulunamıyor | Sonuç tarama kalitesine ve OCR bileşenlerinin mevcut olmasına bağlıdır. İsteğe bağlı OCR kurulumu ve Tesseract gereksinimleri için paketleme yönergelerini ve `THIRD_PARTY_NOTICES.md` dosyasını inceleyin. |
| Nereden teşhis başlamalı? | `./pdf-chat.sh --help`, `./pdf-chat.sh --dogrula` ve `./pdf-chat.sh --test` komutlarını kullanın. Uygulama günlükleri varsayılan veri kökündeki `user/logs/` altında tutulur. |

## Bilinen sınırlar

- `pdf-chat.sh` yönetim ve GUI çalıştırma yolu Linux x86_64 ve Docker içindir; GUI için X11/XWayland gerekir.
- Sağlayıcıların API anahtarı, ücretlendirme, model erişimi ve veri saklama koşulları PDF Chat tarafından belirlenmez.
- PDF metin çıkarımı, tarama kalitesi ve OCR kurulumu sonucun doğruluğunu etkileyebilir. Üretilen yanıtları kaynak belgeyle karşılaştırın.
- Yerel finansal/formül senaryoları sınırlı eşleşme kurallarıyla çalışır; genel amaçlı çevrimdışı LLM değildir.
- İsteğe bağlı bağımlılıkların lisans koşulları zorunlu bağımlılıklardan farklı olabilir. Ayrıntılar için üçüncü taraf bildirimlerini okuyun.
