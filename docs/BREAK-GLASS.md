# Break-glass prosedürü

Bu prosedür, korumalı `main` dalındaki zorunlu bir kontrolün hiç raporlanmadığı
veya self-hosted runner'ın tamamen kullanılamadığı acil durumlarda kontrollü ve
denetlenebilir bir müdahale yolunu tanımlar. Amaç güvenlik kontrollerini
kaldırmak değil, kısa süreli ve kayıt altına alınmış bir istisna oluşturmaktır.

## Kullanım koşulları

Break-glass yalnızca aşağıdaki durumlardan biri varsa uygulanır:

- Zorunlu kontrol 30 dakikadır raporlanmıyor ve runner kuyruğu ilerlemiyor.
- Runner çevrimdışı veya kuyruğu tıkayan bir iş kaldırılamıyor.
- Güvenlik düzeltmesi veya kritik hata için sürüm/merge beklemesi kabul edilemez.
- GitHub erişim kesintisi nedeniyle normal PR akışı tamamlanamıyor.

Normal bir PR'ın kontrolleri yavaşsa veya başarısızsa break-glass uygulanmaz;
ilgili hata giderilir ya da PR bekletilir.

## Yetki ve onay

- Talebi herhangi bir yazma yetkili geliştirici açabilir.
- Uygulamayı yalnızca depo sahibi veya depo yöneticisi yapar.
- Onay, açılan acil durum issue'sunda yazılı olarak verilir. İkinci bir yönetici
  varsa onay ondan alınır; tek yönetici varsa gerekçe ve kapsam kendi kaydında
  açıkça belirtilir.
- Onay metni en az şunları içerir: etkilenen PR veya etiket, geçici olarak
  devre dışı bırakılacak kontrol, süre ve geri alma sorumlusu.

## 1. Kayıt aç ve durumu doğrula

Acil durum issue'su açılır ve mümkünse `break-glass` etiketi eklenir. Issue'da
şunlar bulunur:

- Tetikleyen olay ve zaman damgası
- Etkilenen PR, dal veya sürüm etiketi
- Zorunlu kontrolün son durumu
- Onay ve uygulayıcı

Runner durumunu doğrula:

```bash
gh api repos/sevinsaygi3080-tech/pdf-chat/actions/runners \
  --jq '.runners[] | {name, status, busy}'
gh run list --repo sevinsaygi3080-tech/pdf-chat --status queued
```

Runner makinesine erişim varsa önce normal kurtarma denenir:

```bash
systemctl --user status actions.runner.sevinsaygi3080-tech-pdf-chat.armut-pdfchat.service
journalctl --user -u actions.runner.sevinsaygi3080-tech-pdf-chat.armut-pdfchat.service -n 50 --no-pager
systemctl --user restart actions.runner.sevinsaygi3080-tech-pdf-chat.armut-pdfchat.service
```

Servis adı runner kurulumuna göre değişebilir. Runner yeniden çevrimiçi olur ve
iş alırsa break-glass uygulanmaz.

## 2. Koruma ayarlarını yedekle

Değişiklikten önce `main` dalı korumasını kaydet:

```bash
gh api repos/sevinsaygi3080-tech/pdf-chat/branches/main/protection \
  > /tmp/pdf-chat-main-protection.json
```

Bu dosya gizli bilgi içermez; issue'ya eklenebilir. Yedek alınmadan koruma
ayarı değiştirilmez.

## 3. En küçük geçici istisnayı uygula

Zorunlu kontrolleri toplu olarak kapatma. Yalnızca engellenen kontrolü geçici
olarak devre dışı bırak veya korumayı en kısa süreyle askıya al. Secret
scanning, push protection, etiket ruleset'i ve diğer zorunlu kontroller
yerinde kalır.

PR birleştirilirken hedef commit açıkça sabitlenir:

```bash
gh pr merge <PR_NUMARASI> \
  --repo sevinsaygi3080-tech/pdf-chat \
  --squash \
  --match-head-commit <COMMIT_SHA>
```

Sürüm yayınında etiket yalnızca onaylı commit için push edilir:

```bash
git push origin vX.Y.Z
```

Etiketin `main` geçmişinden geldiğini doğrulayan release adımı başarısız olursa
yayın zorlanmaz; önce düzeltme `main`e girilir.

## 4. Korumayı hemen geri yükle

İşlem tamamlanır tamamlanmaz:

- `main` dalı koruması ve zorunlu kontroller geri açılır.
- Etiket ruleset'i ve secret scanning ayarlarının açık olduğu doğrulanır.
- Aşağıdaki komutla korumanın geri geldiği kontrol edilir:

```bash
gh api repos/sevinsaygi3080-tech/pdf-chat/branches/main/protection \
  --jq '.required_status_checks.contexts'
```

Koruma geri yüklenmeden issue kapatılmaz ve başka bir merge yapılmaz.

## 5. Kaydı tamamla

Issue'ya şunlar eklenir:

- Onay metni ve uygulayıcı
- Uygulanan komutlar ve birleştirilen commit SHA'sı
- Geçici istisnanın başlangıç ve bitiş zamanı
- Korumanın geri yüklendiğine dair doğrulama çıktısı
- Varsa sürüm etiketi ve release bağlantısı

Birleştirme veya yayın kontrolleri atlanarak yapıldıysa 24 saat içinde kısa bir
olay sonrası inceleme eklenir: kök neden, tekrarını önleyecek düzeltme ve
sorumlu kişi.

## Yasaklar

- Secret scanning veya push protection'ı kapatmak.
- Etiket ruleset'ini kaldırmak.
- Testleri veya zorunlu kontrolleri kayıt dışı bırakmak.
- Token, parola veya gizli değerleri issue'ya, commit'e ya da komut çıktısına
  yazmak.
- Korumayı geri yüklemeden işlemi tamamlanmış saymak.
