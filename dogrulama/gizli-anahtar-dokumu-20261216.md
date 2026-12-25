# Olay: repo köküne keyring-dökümü settings.toml (2026-12-16)

## Tespit
- Kullanıcı sohbete `settings.toml` ekledi; içinde 5 sağlayıcının (groq, ollama,
  cohere, openrouter, nvidia) **canlı düz-metin API anahtarı** vardı.
- Kaynak dosya: repo kökü `/home/elma/pdf-chat/settings.toml` — izlenmeyen
  (`??`), 382 bayt, **0755 izinli**, doğum 2026-12-16 **20:40:36** (+03).

## Kanıtlar
- `git log --all -- settings.toml` → **0 commit**; MANIFEST'te yok → git
  geçmişine sızmamış (tek iyi haber).
- İçerik salt 5 `*_key` alanı; `*_key_source`/`provider`/`pdf_list` YOK →
  uygulamanın bilinen ayar-yazımlarının hiçbirine uymuyor.
- **Beş anahtarın SHA-256'sı keyring'deki (`pdfchat` servisi) değerlerle
  birebir eşleşti** → yazan süreç OS anahtar-deposunu okuyup döktü.

## Kök-neden analizi (app kodu temize çıktı)
Tüm yazma yolları tek tek elendi:
| Yol | Hedef | Sonuç |
|---|---|---|
| `save_settings` (app 3966) | `CONFIG.SETTINGS_FILE` = DATA_DIR/settings.toml (XDG) | kök olamaz |
| aday-153 göçü (620-725) | aktif = DATA_DIR; düz anahtar dosyaya ASLA yazılmaz | temiz |
| aday-63 taşıma (13955) | dosya→keyring yönü; `save_settings` XDG'ye | temiz |
| `pdfchat_yedek` | zip içi `user/settings.toml`, anahtar söker | temiz |
| conftest / benchmark'lar | HOME-izolasyonlu / settings'e dokunmuyor | temiz |

Kalàn: CWD=repo-kökü olan, keyring'e erişen **app-dışı bir süreç**. Zamanlama
(20:40:36, ci_yerel benchmark adımı bitiminden ~4 sn sonra) ve paralel AI
oturumunun aynı anda çalışıyor olması en güçlü şüpheli; kesin faili diskten
ispatlanamaz. Ayrıca 0755 izni mkstemp+replace (0600) ile çelişir → dosya
`open()`/kopyalama/zip-çıkarımıyla üretilmiş.

## Yapılanlar
1. `.gitignore`: `/settings.toml` + `/.pdfchat-settings-*` (MANIFEST dahil).
2. `scripts/ci_yerel.sh`: **başıboş-gizli-dosya kapısı** — [1/5] ruff'tan önce
   kökte `settings.toml`/`.pdfchat-settings-*` varsa KIRMIZI (test edildi:
   dosya varken exit 1 + olay-kaydı; silinince temiz geçer).
3. `settings.toml` silindi — 5/5 değer keyring'de birebir doğrulandığından
   bilgi kaybı yok.

## AÇIK: anahtar-rotate (kullanıcı kararı)
Dosya sohbete eklendi (makine-dışı kopya oluştu) → **5 anahtar da riskli
sayılmalı; sağlayıcı panellerinden yenilenmeli**. Git geçmişi temiz olduğundan
depo-taraflı işlem gerekmiyor. Yerel keyring'de 5 eski anahtar hâlâ kayıtlı
(değer okunmadan 2026-12-25'te VAR doğrulandı); panelde iptal+yeni anahtar
sonrası `scripts/anahtar_rotasyonu.py` ile güncellenmeli. Adım adım kontrol
listesi: `docs/ANAHTAR-ROTASYONU.md`.
