# aday-192 — pdf-chat.sh --exe sarmalayıcı-hattı uçtan-uca onarıldı (2026-12-17)

## Hedef
aday-191 elle-koşumla kanıtlanan EXE hattının kullanıcı-yüzü (`bash ./pdf-chat.sh --exe`)
hiç koşmamıştı; bu aday onu da uçtan-uca yeşile çıkardı.

## Kanıt-zinciri (loglar: `/home/elma/e5_indir/exe_sarmalayici[1-5].log`)

1. **Koşum 1 — wine prefix-sahipliği**: `wine: '/opt/wineprefix' is not owned by you`.
   Sarmalayıcı kapsayıcıyı `-u $(id -u):$(id -g)` (elma=1000) ile koşturur; imajdaki
   prefix root-sahipli. Elle-koşumlar root olduğu için görünmüyordu.
2. **Koşum 2 — sıra hatası**: chown'u SITE-OK'den ÖNE koydum; SITE-OK root olarak
   koştuğundan bu kez root "not owned" düştü → chown SON katmana alındı.
3. **Koşum 3 — /tmp kalıntısı**: `wine: chdir to /tmp/wine-I4shg6/server-3e-8befc :
   Permission denied`. Kök-neden: SITE-OK'nin build-sırasındaki root-wine'ı imaja
   `/tmp/wine-I4shg6` (0700, root) bırakmış; wine sunucu-dizini adını deterministik
   türetip kullanıcı olarak giremiyor. (İlk `ls /tmp/wine-*` boş çıkmıştı: glob
   eşleşmezse stderr `2>/dev/null` ile yutuluyor — tanı-tuzak kaydı.)
4. **Koşum 4 — eski çalışma-dizini**: PyInstaller `--clean`, `WinError 145
   (Directory is not empty)` — elle-koşumların root-bıraktığı `build/pdfchat_exe`
   kullanıcı-uid'ine silinemiyor. Docker ile bir-kerelik `rm -rf` (host-tarafı,
   kod-değişikliği değil).
5. **Koşum 5 — SONUC=0**: `Building COLLECT completed successfully`, `Build complete!`,
   `══ EXE hazır: dist/pdfchat_exe/pdf-chat.exe (+ _internal) ══`; `dist/pdfchat_exe`
   elma-sahipli (artık root-artığı yok).

## Değişiklik
- `Dockerfile.exe`: son katman `RUN chown -R 1000:1000 /opt/wineprefix && rm -rf
  /tmp/wine-* /tmp/.wine-*` (aday-192 yorumuyla). SITE-OK root'ta kalır (cache dostu).
- `tests/test_aday192.py`: 3 pin (chown, tmp-silme+katman-sırası, sarmalayıcı -u).
- Pin-toplamı: aday100+187+188+189+190+191+192 = **33 passed**; ruff temiz.

## Etki
- EXE artık tek komutla: `bash ./pdf-chat.sh --exe` (imaj-stamp'li, kullanıcı-uid'i,
  dist kullanıcı-sahipli). aday-100'ün "PS1-yok, Docker-ile" vaadi tamamlanmış oldu.
- Yeni-bağımlılık akışı: konakta `uv pip install --target build/py-site ...` → imaj
  yeniden-derlem (sarmalayıcı stamp'le otomatik yakalar).

## Not
- Koşum-4'teki host-artığı (root-owned `build/pdfchat_exe`) yalnız elle-root-koşumdan
  gelir; sarmalayıcı-döngüsünde tekrar-üretilemez. Tekrarlarsa: `docker run --rm -v
  "$PWD":/proje pdf-chat-exe-builder:dev rm -rf /proje/build/pdfchat_exe`.
