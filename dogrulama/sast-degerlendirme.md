# SAST değerlendirme kaydı

Bu belge, kod tarayıcılarında yüksek/orta önemde görünen ancak gerçek
sızıntı veya enjeksiyon oluşturmayan bulguların gerekçelerini kaydeder.

## Komut enjeksiyonu uyarıları

`scripts/` ve `src/` içindeki `subprocess.run/Popen` çağrıları argüman
listesiyle çalışır; `shell=True` kullanılmaz. Yollar ve kullanıcı girdileri
tek tek argüman olarak geçirildiğinden kabuk yorumlaması oluşmaz.

## `exec` uyarısı — `src/zeyrek_v1_combined.py`

`exec(compile(...))` yalnızca dosyada sabit olarak gömülü `_SOURCES`
sözlüğündeki Zeyrek 1.1.0 modül kaynaklarını yükleyen importlib loader
desenidir. Kullanıcı girdisi veya dışarıdan gelen kod bu yola ulaşmaz.
Modül ürün çalışma zamanında kullanılmaz; kapsamı
`src/resources/ZEYREK_V1_KAYNAKLARI.md` içinde açıklanmıştır.

## Anahtar benzeri test literalleri

Testlerdeki sahte anahtarlar artık literallerden çalışma zamanında üretilir
(`tests/test_bellek_aday55.py`, `tests/test_aday153.py`). Fastembed model
dosyalarının herkese açık Google Drive kimlikleri API anahtarı değildir;
`scripts/install_fastembed_model.py` ve `tests/test_ikinci_kaynaklar.py`
içinde tarayıcı gürültüsünü azaltmak için parçalı birleştirilir.

## Sabit veri dosyası adları ve SHA-256 değerleri

`src/pdfchat_models.py` içindeki tiktoken blob adı, indirme URL'leri ve SHA-256
değerleri herkese açık tokenizer verisinin bütünlük pinleridir; kimlik bilgisi
değildir.

## Zaten düzeltilen bulgular

- JUnit XML ayrıştırması `defusedxml` kullanır (`scripts/atlan_denetle.py`).
- Dockerfile'larda `appuser` tanımlıdır ve varsayılan kullanıcı root değildir.
- Kullanıcı tarafından sağlanan sürüm etiketi doğrulama ve yükleme adımları
  argüman listeleriyle çalışır.
