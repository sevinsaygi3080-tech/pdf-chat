# aday-193 — AppImage bayatlığı onarıldı; ci_yerel panosu tazelendi (2026-12-17)

## Durum
ci_yerel'deki tek kırmızı `appimage-dumani` idi: `dist/pdf-chat-3.12.0-x86_64.AppImage`
gömülü kodu `de59f2c`'te kalmış, src o zamandan beri 36 commit ilerlemişti
(`appimage_duman.py` bayatlık-denetimi doğru çalışıyordu — kapı bir sorunu ilk kez
yakalamıştı).

## Kanıt-zinciri (loglar: `/home/elma/e5_indir/`)
1. **Koşum 1 — disk-dolu**: `HATA: dist diskinde en az 5 GB boş alan gerekli
   (mevcut ~0 GB)` (`appimage_yeniden.log`). Disk %100 doluydu (863 MB boş).
2. **Temizlik**: `docker builder prune -f` → 5,94 GB geri-kazanıldı (imajlara
   dokunmaz; pdfchat-exe/pdfchat-exe-builder korundu). 6,5 GB boşaldi.
3. **Koşum 2 — derlem yeşil**: "Uygulama penceresi, normal yanıt, tkinterweb ve
   Tk yıkıcı kuyruğu testleri OK", "Oluşturuldu ve duman testleri geçti", SONUC=0
   (`appimage_yeniden2.log`); yeni AppImage Ara 17 23:01 tarihli.
4. **Kapı yeşil**: `appimage_duman.py --skip-if-missing --gui auto` → self-test OK,
   gui-self-test OK, DUMAN: GECTİ, RC=0.
5. **ci_yerel duman bölümü**: RC=0, "CI-YEREL: YEŞİL", tabloda `appimage-dumani OK
   1dk01s (23:10:36)`.
6. **Bayat gizli-dosya kaydı**: tablodaki `gizli-dosya KIRMIZI (1)` dünün kaydıydı;
   kökte `settings.toml` / `.pdfchat-settings-*` YOK (elle doğrulandı — olay
   `dogrulama/gizli-anahtar-dokumu-20261216.md`'de çözülmüştü). Panoyu tazelemek
   için tam `ci_yerel.sh tam` koşuldu (sonuç aşağıda).

## Değişiklik
- Repo-kodu değişmedi (dist/ gitignored; AppImage izlenmez). Bu kayıt + WORKLOG.
- Disk-bakım notu: build-cache periyodik `docker builder prune` ile
  yönetilmeli; dist-dolu hatası artık net Türkçe mesaj veriyor (betik kendi
  önerisini yazıyor).

## Etki
- ci_yerel panosunun tüm kapıları güncel-koşumla yeşil (aday-191/192 sonrası ilk
  tam-yeşil pano). AppImage artık 8c7da3c kodunu gömüyor.
