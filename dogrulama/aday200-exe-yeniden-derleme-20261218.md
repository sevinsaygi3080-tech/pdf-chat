# aday-200 — EXE yeniden-derleme (aday-192 sonrası ilk tazeleme) + duman-kanıtı (2026-12-18)

## Durum-tespiti (önce yanlış-işi önlemek)
Değer-listesindeki "Windows-EXE engeline iki yeni yol (msiexec /a / zip-Python)" maddesi
**zaten uygulanmış** çıktı:
- `Dockerfile.exe` başlığı: "2026-12-16: python-build-standalone (PBS) zip hattı —
  MSI kaldırıldı. Eski hattın wine→msiexec kurulumu iki wine sürümünde de çöküyordu."
  → zip-Python yolu üretimde; msiexec /a gereksizleşti (MSI hiç yok).
- aday-191 (2026-12-17): "Eski 'trixie'de msiexec rc=1' kaydı MSI-hattına aitti, geçersiz."
Ders: iş-listesi güncel-koda karşı doğrulanmadan işe başlanmamalı.

## Gerçek-kalan iş: EXE bayattı
`dist/pdfchat_exe/pdf-chat.exe` 17 Ara 22:41 (aday-192 döneminden) — aday-193..199
kodları (Katlama-Geniş, rakam-kapısı, i18n, altın-set genişletmesi...) EXE'de yok.

## Yeniden-derleme
- `bash ./pdf-chat.sh --exe` (detached): imaj-stamp farkı → wine10+PBS imajı yeniden
  (apt + PBS-zip + wine-prefix + SITE-OK ~15dk), PyInstaller hook-taraması ~13dk,
  **Build complete! / ══ EXE hazır ══ , rc=0** (`/tmp/aday200_exe.log`).
- Çıktı: `dist/pdfchat_exe/pdf-chat.exe` 30,4 MB + `_internal/89` (17:27, elma-sahipli).
- Not: sarmalayıcı son-katman chown+tmp-silmesi (aday-192 pinleri) sorunsuz.

## EXE-ÇALIŞMA dumani (aday-191 standardı)
aday-191'in barı: kapsayıcıda xvfb+wine, ConfigManager → preloader → "Zeyrek hazır" →
preloader-tamamlandı. İki koşumda da (timeout 300 ve 600) **tamamı görüldü**:
`Zeyrek hazır: zeyrek` ve `Sistem veri preloader tamamlandı: {'NLTK punkt_tab':
'indirildi', ...}` — 53+ INFO satırı (`/tmp/exe_duman.log`, bugün-tarihli ×2; günlük `dist/` dışına yazılır).
- Komut (betik: `/tmp/.exe_duman.sh` — geçici): imajda xvfb YOK → koşum-içinde
  `apt-get install xvfb` (root) + dumanı `setpriv --reuid=1000` ile çalıştır
  (wine-prefix 1000-sahipliği korunur; aday-192 dersi).
- **Sınır (dürüst kayıt):** `--gui-self-test` rc'si wine-altında alınamadı —
  self-test preloader-sonrası GUI-mainloop'ta bekliyor (600sn'de DUMAN-RC=124;
  aday-191'in dumani da rc'sizdi, aynı barı kullanmıştı). Windows-gerçek-koşumda
  self-test doğrulaması kullanıcı-testine kalır.
- Kapsayıcıda HF-indirme gecikmesi FastEmbed modelini ~4dk bekletti (isteğe-bağlı
  paket; ağ varken bekliyor) — timeout'u 600'e çıkarmak buna binaen.

## Tuzaklar
- `wine Z:\proje\...` yolu iç-içe tırnak-kaçışında kolay bozuluyor → duman-betiği
  dosya-olarak yazmak (içinde tek-tırnak) en temizi.
- İmaj-adı `pdf-chat-exe-builder:dev` (sarmalayıcının stamp'iyle yeniden-kuruldu).

## Etki
- Dağıtım-EXE'si artık aday-199 kodunu taşıyor (OCR katlama + rakam-kapısı + 152-sorgu
  altın-set + i18n tamamlanmaları).
- Gelecek-iş fikri: EXE-bayatlık-bekçisi (AppImage-bekçisi emsali) — ama EXE-derlemesi
  ~30dk olduğundan ci'ye değil, isteğe-bağlı ayrı kapı olmalı.

## Ci-kırmızısı (bu adayın ilk ci tam'ı, 18:30): scripts/prebuilt dış-silme
`test_paket_ici_kopyalar_pinlerle_eslesir` KIRMIZI: git-izli
`scripts/prebuilt/appimagetool-x86_64.AppImage` (b7cb99f, ağsız 2. kaynak-katman)
tam-suite SIRASINDA (18:04) çalışma-dizininden silinmiş — depo-içi hiçbir test/skript
silmıyor (grep temiz); paralel-dokunuş şüphesi. `git checkout --` ile geri-yüklendi;
SHA-256 piniyle (`ed4ce84f…`, appdir_builder.sh:7) birebir doğrulandı; test 4/4
yerelde yeşil. ci tam yeniden koşuldu → **CI-YEREL: YEŞİL (rc=0, 19:1x)**.
Ders: git-izli-ama-ağ-kaynaklı dosyaların (prebuilt) silinmesi tek-test-kırmızısı
yapar; geri-yükleme `git checkout` + pin-SHA doğrulamasıyla iki-komutluk işlem.
