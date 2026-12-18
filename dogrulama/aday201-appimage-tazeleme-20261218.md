# aday-201 — AppImage güncel kodla yeniden derlendi (2026-12-18)

## Durum

`dist/pdf-chat-3.12.0-x86_64.AppImage` 19 Ara 01:55 (178ba8b) kalmıştı;
aday-201 ölçüm aracı/testleri ve k1/b disk önbellek imzası düzeltmesi
(`b886a18`, ardından `871f273`, `6fd9d80`) AppImage'de yoktu.

## Derleme

- `./pdf-chat.sh --appimage` → rc=0 (`/tmp/aday201_appimage.log`).
- Çıktı: `dist/pdf-chat-3.12.0-x86_64.AppImage` 433 MB
  (2026-12-19 02:44), sha256 `3801ce48…3459b5d`; `.sha256` dosyasıyla eşleşiyor.

## Duman testi

Derleme içi duman geçti: "Uygulama penceresi, normal yanıt, tkinterweb ve
Tk yıkıcı kuyruğu testleri OK", "Oluşturuldu ve duman testleri geçti".

## Etki

- AppImage güncel kodu (`6fd9d80`) içeriyor; EXE de aynı kodla derlenmişti.
