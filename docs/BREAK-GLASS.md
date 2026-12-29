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
- GitHub API'si kısmen çalışıyor ancak normal PR akışı ilerlemiyor.

Normal bir PR'ın kontrolleri yavaşsa veya başarısızsa break-glass uygulanmaz;
ilgili hata giderilir ya da PR bekletilir. Tam GitHub kesintisinde bu prosedür
uygulanmaz; aşağıdaki "GitHub kesintisi" bölümüne bakın.

## Yetki, onay ve tek aktif kayıt

- Talebi herhangi bir yazma yetkili geliştirici açabilir.
- Uygulamayı yalnızca depo sahibi veya depo yöneticisi yapar.
- Aynı anda en fazla bir açık `break-glass` issue'su ve tek bir uygulayıcı
  bulunur. Açık bir kayıt varken ikinci bir break-glass başlatılmaz.
- Onay, açılan acil durum issue'sunda yazılı olarak verilir. İkinci bir yönetici
  varsa onay ondan alınır; tek yönetici varsa gerekçe ve kapsam kendi kaydında
  açıkça belirtilir.
- Onay metni en az şunları içerir: etkilenen PR veya etiket, geçici olarak
  devre dışı bırakılacak kontrol, süre, geri alma sorumlusu ve onaylanan tam
  commit SHA'sı (`<ONAYLI_COMMIT_SHA>`).
- PR'ın başlığı onaydan sonra değişirse onay geçersizdir; yeni head SHA'sı için
  yeniden onay alınır. Merge daima onaylanan SHA ile `--match-head-commit`
  kullanılarak yapılır.

## GitHub kesintisi

GitHub API'si veya issue takibi tamamen erişilemezse merge, issue onayı ve
etiket push'u yapılamaz. Bu durumda break-glass uygulanmaz:

- Depo sahibi ikincil iletişim kanalından bilgilendirilir ve olay yerel olarak
  kayda alınır.
- Acil yama yerel git dalında hazırlanabilir; ancak GitHub erişimi dönmeden
  birleştirilmez veya yayımlanmaz.
- Erişim geri geldiğinde normal PR akışı veya bu prosedür baştan uygulanır.

## 1. Kayıt aç ve durumu doğrula

Acil durum issue'su açılır ve mümkünse `break-glass` etiketi eklenir. Issue'da
şunlar bulunur:

- Tetikleyen olay ve zaman damgası
- Etkilenen PR, dal veya sürüm etiketi
- Zorunlu kontrolün son durumu
- Onay ve uygulayıcı
- Onaylanan tam commit SHA'sı

Önce açık break-glass kaydı olmadığını doğrula:

```bash
gh issue list --repo sevinsaygi3080-tech/pdf-chat \
  --state open --label break-glass
```

Runner durumunu ve kuyrukta bekleyen işleri doğrula:

```bash
gh api repos/sevinsaygi3080-tech/pdf-chat/actions/runners \
  --jq '.runners[] | {name, status, busy}'
gh run list --repo sevinsaygi3080-tech/pdf-chat --status queued
gh run list --repo sevinsaygi3080-tech/pdf-chat \
  --json databaseId,status --jq '.[] | select(.status == "in_progress") | .databaseId' \
  | while read -r id; do
      gh run view "$id" --repo sevinsaygi3080-tech/pdf-chat --json jobs \
        --jq '.jobs[] | select(.status == "queued") | "\(.name)\t\(.status)"'
    done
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

Değişiklikten önce `main` dalı korumasının tamamını kaydet ve kaydı kalıcı
olarak acil durum issue'suna ekle:

```bash
gh api repos/sevinsaygi3080-tech/pdf-chat/branches/main/protection \
  > /tmp/pdf-chat-main-protection.json
gh issue comment <ISSUE_NUMARASI> \
  --repo sevinsaygi3080-tech/pdf-chat \
  --body "$(printf '```json\n%s\n```' "$(cat /tmp/pdf-chat-main-protection.json)")"
```

Bu dosya gizli bilgi içermez. Yedek issue'ya eklenmeden koruma ayarı
değiştirilmez; böylece uygulayıcının makinesi veya geçici dosyaları kaybolsa
bile geri alma ayarları kayıt altında kalır.

## 3. En küçük geçici istisnayı uygula

Zorunlu kontrolleri toplu olarak kapatma. Yalnızca engellenen kontrolü geçici
olarak devre dışı bırak veya korumayı en kısa süreyle askıya al. Secret
scanning, push protection, etiket ruleset'i ve diğer zorunlu kontroller
yerinde kalır.

PR birleştirilirken onaylanan commit açıkça sabitlenir:

```bash
gh pr merge <PR_NUMARASI> \
  --repo sevinsaygi3080-tech/pdf-chat \
  --squash \
  --match-head-commit <ONAYLI_COMMIT_SHA>
```

Sürüm yayınında etiket yalnızca onaylı commit için push edilir. Önce yerel
etiketin onaylanan commit'e ve `main` geçmişine ait olduğunu doğrula:

```bash
test "$(git rev-parse "vX.Y.Z^{commit}")" = "<ONAYLI_COMMIT_SHA>"
git fetch origin main
python3 scripts/etiket_kaynak_dogrula.py vX.Y.Z --ana-dal origin/main
git push origin vX.Y.Z
```

`release.yml` bu doğrulamayı `scripts/etiket_kaynak_dogrula.py` ile etiket
push'unda ve release öncesinde çalıştırır. Etiket `main` geçmişinde değilse
yayın başarısız olur; yayın zorlanmaz, önce düzeltme `main`e girilir.

Self-hosted runner çevrimdışı olduğu için release iş akışı ilerleyemiyorsa
etiket akışını zorlamak yerine yerel yayın yedeğini kullan:

```bash
GITHUB_TOKEN=... python3 scripts/yerel_release.py vX.Y.Z
```

## 4. Korumayı hemen geri yükle

İşlem tamamlanır tamamlanmaz:

- `main` dalı koruması ve zorunlu kontroller geri açılır.
- Etiket ruleset'i ve secret scanning ayarlarının açık olduğu doğrulanır.
- Aşağıdaki komutla korumanın tamamı yeniden kaydedilir ve yedekle
  karşılaştırılır:

```bash
gh api -X PUT repos/sevinsaygi3080-tech/pdf-chat/branches/main/protection \
  --input /tmp/pdf-chat-main-protection.json
gh api repos/sevinsaygi3080-tech/pdf-chat/branches/main/protection \
  > /tmp/pdf-chat-main-protection-after.json
diff -u /tmp/pdf-chat-main-protection.json /tmp/pdf-chat-main-protection-after.json
```

PUT isteği API alan adlarında farklılık gösterirse aynı ayarları GitHub
arayüzünden geri yükle: **Settings → Branches → main → Edit protection**.
Yedek JSON'daki `required_status_checks.contexts`, `strict`,
`enforce_admins.enabled`, `required_conversation_resolution.enabled` ve varsa
`required_pull_request_reviews`, `restrictions`, `required_linear_history`,
`allow_force_pushes`, `allow_deletions` değerlerini birebir gir. Yalnızca
`required_status_checks.contexts` alanını kontrol etmek geri yüklemenin
tamamlandığını kanıtlamaz.

Koruma geri yüklenmeden issue kapatılmaz ve başka bir merge yapılmaz.

## 5. Kaydı tamamla

Issue'ya şunlar eklenir:

- Onay metni, onaylanan commit SHA'sı ve uygulayıcı
- Uygulanan komutlar ve birleştirilen commit SHA'sı
- Geçici istisnanın başlangıç ve bitiş zamanı
- Korumanın geri yüklendiğine dair tam doğrulama çıktısı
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
