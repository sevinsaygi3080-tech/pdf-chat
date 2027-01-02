# Katkı Rehberi

PDF Chat'e katkıda bulunmak istediğiniz için teşekkürler. Proje Linux x86_64
üzerinde Docker Engine ile geliştirilir ve test edilir. GUI testleri ve AppImage
duman testleri için `python3-tk` ve `xvfb` sistem paketleri gerekir.

## Geliştirme ortamı

Depoyu klonlayıp geliştirme bağımlılıklarını kurun:

```bash
git clone https://github.com/sevinsaygi3080-tech/pdf-chat.git
cd pdf-chat
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt
```

## Test ve kontroller

Hızlı CI kapılarını çalıştırmak için:

```bash
bash scripts/ci_yerel.sh duman
```

Tam test paketini çalıştırmak için:

```bash
bash scripts/test_yerel.sh
```

Değiştirdiğiniz dosyalara göre odaklı test ve lint çalıştırmak için:

```bash
.venv/bin/python -m pytest tests/test_ilgili_dosya.py -q
.venv/bin/python -m ruff check ilgili_dosya.py
```

`MANIFEST.sha256` izlenen dosyalardaki değişikliklerle birlikte güncellenmelidir:

```bash
python3 scripts/manifest_guncelle.py --degisenler
python3 scripts/paket_dogrula.py
```

Lisans bildirimlerinin kurulu paket meta verisiyle uyumlu olduğunu doğrulayın:

```bash
.venv/bin/python scripts/lisans_bildirimi_uret.py --kontrol
```

## Katkı kuralları

- Değişiklikleri küçük ve odaklı pull request'ler halinde gönderin.
- Hata düzeltmelerine ve yeni davranışlara ilgili testleri ekleyin.
- Kullanıcı davranışını, kurulumu veya komutları etkileyen değişikliklerde
  ilgili belgeleri güncelleyin.
- Gerçek API anahtarı, parola veya kişisel veri commit etmeyin.
- Üçüncü taraf bağımlılık veya lisans değişikliklerinde `LICENSE` ve
  `THIRD_PARTY_NOTICES.md` dosyalarını güncel tutun.
- Bir güvenlik açığı bulduysanız lütfen [SECURITY.md](SECURITY.md) adımlarını
  izleyin.

Bu depoya gönderilen katkılar projenin [MIT lisansı](LICENSE) altında
lisanslanır.
