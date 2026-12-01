# Zeyrek kaynakları

`../zeyrek_combined.py` kullanıcı tarafından sağlanan birleştirilmiş Zeyrek 0.1.2 kodudur. Bu projede sabit mutlak kaynak yolu dosyanın yanındaki `resources/` dizinine çevrildi; tokenizasyonun yerel çalışması ve ayrıntılı log seviyesi düzenlendi. Ana uygulama bu modülü öncelikle yükler; yoksa harici Zeyrek paketini deneyebilir.

`tr/*.dict` dosyaları PyPI üzerindeki `zeyrek==0.1.2` wheel paketinden alınmıştır (https://pypi.org/project/zeyrek/0.1.2/). Paket lisans metni `ZEYREK_LICENSE.txt` dosyasındadır. Zeyrek projesi Zemberek-NLP kökenli sözlükler kullandığını belirtir; upstream lisans bildirimi `ZEMBEREK_LICENSE.txt` içindedir (https://github.com/ahmetaa/zemberek-nlp). Sözlüklerin ayrıca uygulanabilecek kaynak/dağıtım koşulları konusunda dağıtımdan önce upstream belgeleri gözden geçirilmelidir.
