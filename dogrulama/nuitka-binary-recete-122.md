# aday-122 — Nuitka-binary derleme reçetesi (kullanıcı-makinesi; Docker-native)

Durum: HAZIR — ön-uçuş-statik-kontrolü bu-agaçta-GEÇTİ (2026-11-25): kalıntı-
pinler 9/9 (test_aday115/116/117), Dockerfile.nuitka tam-durumda (113 libc6-dev
+ 114 stamp + 116 rename + 117 6-flag), `pdf-chat.sh --nuitka` akışı sağlam.
**Codespace-kısıt** (2026-11-19) → tek-canlı-yol = **senin-makinede-Docker**.

## 1. Ön-şartlar
- Docker kurulu ve çalışıyor (`docker info`).
- Ağaç: **aday-122 zip'i** temiz-çıkarılmış (`~/pdf-chat`; K-3'teki gibi
  validator "Paket-bütünlüğü OK" görmelisin). Dotfiles dahil — elle-kopya DEĞİL.
- **ASCII-yol kuralı (Bulgu-B):** ağaç ve hedef-kurulum yolu ASCII olmalı
  (`~/pdf-chat`, `~/pdfchat-bin`) — Türkçe/emoji dizin EXE'yi SIGABRT'lar.
- Disk: ~6-8 GB boş; ilk-imaj-derlemesi ~10-15 dk + C-fazı (nproc'e göre).

## 2. Derleme (tek-komut)
```bash
cd ~/pdf-chat
./pdf-chat.sh --nuitka
```
- İmaj-stamp'ı (aday-114) Dockerfile/requirements değişimini otomatik-görür;
  gerekirse imaj yeniden-derlenir.
- Beklenen: builder-imaj → C-fazı → rename (116) → `Hazır:
  dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka`.

## 3. Kabul-kriterleri (aday-117 zinciri — dördü-ŞART)
1. Çalıştırınca **zeyrek FileNotFoundError YOK**:
   `dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka` (ilk-açılış-logu temiz).
2. **resources/ GÖRÜNÜYOR**: `ls dist/nuitka/pdf-chat-nuitka.dist/resources`
   dolu (data-dir-flag kanıtı).
3. **mistune/pygments/huggingface_hub uyarıları YOK** (başlangıç-logu).
4. Smoke: uygulama-penceresi açılır → bir-PDF-yükle → "Bu belge ne hakkında?"
   (ağ-yoksa çevrimdışı-ekstraktif-yeterli — K-3-resilience-yolu).

## 4. Kurulum (ASCII-hedef)
```bash
mkdir -p ~/pdfchat-bin
cp -r dist/nuitka/pdf-chat-nuitka.dist ~/pdfchat-bin/
PDFCHAT_DATA_DIR=$HOME/pdf-chat-data/user ~/pdfchat-bin/pdf-chat-nuitka.dist/pdf-chat-nuitka
```
- `PDFCHAT_DATA_DIR` değeri de ASCII (aday-77 veri-kuralıyla uyumlu).

## 5. Bilinen-notlar
- **AGPL dağıtım kuralı (2026-11-18):** binary paylaşılacaksa kaynak da public
  (GitHub-Release + repo-public → eski-release'ler-public; zip/Drive-zinciri
  kaynak-yayınını karşılıyor).
- Nuitka-#3825 (non-ASCII-yol) standaloneyi-etkiler — bu-reçete ASCII-şartıyla
  uyumlu; onefile-değil-standalone (tmp-extract-ASCII-güvencesi-YOK-tarafımızda).
- Sorun-olursa: `./pdf-chat.sh --nuitka` tam-çıktısını (Docker-log dahil) ve
  `dist/`-durumunu gönder — teşhis için yeterli.
- AppImage (3.12.0-7) zaten-dumanlı — Nuitka-ikilisi-ayrı-dağıtım-şekli
  (performans/bağımsızlık tercihi; ikisi-birbirinin-yerine-GEÇMEZ).

## 6. Ön-uçuş-kanıt (bu-agaç, 2026-11-25)
- `pytest tests/test_aday115.py tests/test_aday116.py tests/test_aday117.py`
  → 9 passed.
- Dockerfile.nuitka CMD: 6-flag seti-tam
  (`--include-package-data=zeyrek --include-module=zeyrek_combined
  --include-data-dir=src/resources=resources --include-package=mistune
  --include-package=pygments --include-package=huggingface_hub`) + customtkinter
  + tkinterweb package-data + rename + libc6-dev-comment-kanıtı (satır 13/17-20).
- `pdf-chat.sh` nuitka_derle: builder-imajı `<image> <dockerfile> <stamp> <ad>`
  (113/114-duranı) + exe-varlık-guard'ı (satır 295-311).
