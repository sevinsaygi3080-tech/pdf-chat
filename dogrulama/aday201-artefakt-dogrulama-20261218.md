# aday-201 — Artefakt–HEAD doğrulaması (2026-12-18)

**HEAD:** `3f6c3dfd365301bb548387df4917354634a986f9` (`3f6c3df`)

## Sonuç tablosu

| Artefakt | Dosya zamanı | Gömülü commit | HEAD ile kaynak farkı | Karar |
|----------|--------------|---------------|------------------------|-------|
| `dist/pdf-chat-3.12.0-x86_64.AppImage` | 2026-12-19 02:44 | **`6fd9d80`** (`usr/src/BUILD-COMMIT`) | `git diff 6fd9d80..HEAD -- src/ scripts/appdir_builder.sh` boş | Güncel |
| `dist/pdfchat_exe/pdf-chat.exe` | 2026-12-19 02:27 | **yok** (gömülü hash bulunmuyor) | `git diff b886a18..HEAD -- src/ scripts/pdfchat_exe.spec` boş | Güncel (derleme kaynağı `b886a18`) |

## Kanıt

- **AppImage gömülü hash:** `scripts/appimage_duman._build_commit_pakette`
  paketten `6fd9d80` okudu; `python3 scripts/appimage_duman.py --freshness-only`
  → `OK: paket taze (BUILD-COMMIT/mtime)`, RC=0.
- **EXE gömülü hash:** `dist/pdfchat_exe/` içinde `BUILD-COMMIT` dosyası yok.
  `pdf-chat.exe --version` (wine): `PDF Chat 3.12.0` — sürümün yanında
  `(commit)` görünmüyor, yani `_build_commit()` `bilinmiyor` dalında.
  Neden: `pdf-chat.sh --exe` `PDFCHAT_BUILD_COMMIT` geçirmiyor ve
  `scripts/pdfchat_exe.spec` `datas`'a `BUILD-COMMIT` eklemiyor.
- **EXE derleme kaynağı:** 19 Ara 02:27 tarihli derleme, o günkü HEAD
  `b886a18` (02:18) temiz ağaçla yapıldı; `WORKLOG` kaydı ve `b886a18..HEAD`
  `src/` farkının boş olması bunu doğrular.
- **HEAD farkı:** `b886a18` sonrası commit'ler (`871f273`, `6fd9d80`,
  `9f32986`, `65d565e`, `4a7f2ad`, `3f6c3df`) yalnız ölçüm betikleri, testler,
  doküman/worklog ve manifest değiştirdi; `src/` değişmedi.

## Not / takip

- AppImage gömülü kısa hash `6fd9d80` HEAD'in atası; `src/` aynı olduğu için
  tazelik kapısı yeşil. İleride tam eşitlik istenirse iki artefakt da HEAD'de
  yeniden derlenebilir (AppImage ~4 dk, EXE ~8,5 dk + duman).
- EXE'ye commit damgası eklemek ayrı iş: `pdf-chat.sh --exe` ortamını spec'e
  taşıyıp `BUILD-COMMIT` dosyasını pakete koymak gerekir.
