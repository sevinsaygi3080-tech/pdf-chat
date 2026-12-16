# İş günlüğü — çoklu-oturum koordinasyonu

**El-değme kuralı (2026-12-16):** Bu depoda aynı gün birden çok oturum
paralel çalışabilir; her oturum iş bitince buraya en üste bir satır ekler,
uzun işin ortasındaysa "yapıyor" notu bırakır. Amaç: iki oturumun aynı işi
yeniden yapmasını ve birbirinin commit'ine binmesini önlemek.

Biçim: `- 2026-MM-DD HH:MM — oturum-adı: yapıldı/yapıyor — kısa içerik (commit)`

- 2026-12-16 16:20 — ana-oturum: yapıldı — gerçek-derlem altın seti v1 (93 çift, 9 kitap; USB'den 7 kitap eklendi) + gerçek-derlem `--gate` kapısı ci_yerel [4/5]'e bağlandı (eşik 0,60/0,85/0,70; taban %67,7/%90,3/0,783) (6baa92a); appdir_builder self-test pini aday-176 kök uzayına çevrildi, AppImage yeniden derlendi + dumanı geçti; ci_yerel YEŞİL (dört kapı dahil).
- 2026-12-16 12:10 — ana-oturum: yapıldı — benchmark CI kapısı (synthetic-qa/soru-tipi/ocr-gürültü `--gate`, ci_yerel [4/5]), Dockerfile.exe PBS hattı + aday100 pinleri (f1e6fc3); aday-176 OCR harf/rakam katlaması, pair@5 %100, kapısı bağlandı (78cc13a); gerçek-derlem altın seti v0 + ölçüm aracı (33 çift) + WORKLOG kuralı (de59f2c).
- 2026-12-16 09:10 — (önceki oturum) yapıldı — tam-suite 14 kırık onarımı, sabit-metin yasağı testi, LD_LIBRARY_PATH sızıntısı süzü (b70d554).

## Sıradaki işler (değer sırası, 2026-12-16 itibarıyla)

1. ~~Getirme kalitesine CI kapısı~~ — **yapıldı** (dört benchmark `--gate`, ci_yerel [4/5]).
2. ~~Gerçek-derlem altın seti~~ — **yapıldı: v1, 93 çift + kapı**; 50-100 üstüne çıkmak istersen set büyümeye hazır.
3. ~~OCR gürültü süiti: karışım matrisi + rakamlar~~ — **yapıldı** (aday-176); çoklu-gösterim indeksleme adayı katlama ile ölçüldü, pair@5 %100.
4. Fusion uçtan uca benchmark'ı — **bekliyor** (artık gerçek-derlem tabanı var; en değerli açık iş).
5. ~~Windows-EXE: zip-Python yolu~~ — **yapıldı** (PBS hattı, f1e6fc3); docker-build kanıtı bekliyor.
6. Tokenleştirme tutarlılık denetimi — **bekliyor** (aday-176 katlaması yalnız BM25'te; geçmiş-sohbet araması riski + pymupdf 2.1/1.28 çıkarım farkı kanıtı duruyor).
7. pdf_chat_app_v44.py bölmesi — ertelendi (kullanıcı kararı).
8. i18n bütünlük tarayıcısı — bekliyor (düşük).
9. Performans-regresyon ölçümü — bekliyor (düşük-orta).
