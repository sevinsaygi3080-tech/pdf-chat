# İş günlüğü — çoklu-oturum koordinasyonu

**El-değme kuralı (2026-12-16):** Bu depoda aynı gün birden çok oturum
paralel çalışabilir; her oturum iş bitince buraya en üste bir satır ekler,
uzun işin ortasındaysa "yapıyor" notu bırakır. Amaç: iki oturumun aynı işi
yeniden yapmasını ve birbirinin commit'ine binmesini önlemek.

Biçim: `- 2026-MM-DD HH:MM — oturum-adı: yapıldı/yapıyor — kısa içerik (commit)`

- 2026-12-16 15:20 — ana-oturum: yapıldı — benchmark CI kapısı (synthetic-qa/soru-tipi/ocr-gürültü `--gate`, ci_yerel [4/5]), Dockerfile.exe PBS hattı + aday100 pinleri (f1e6fc3); aday-176 OCR harf/rakam katlaması, pair@5 %100, kapısı bağlandı (78cc13a); gerçek-derlem altın seti v0 + ölçüm aracı (33 çift, taban %69,7/%97,0/0,814) + WORKLOG kuralı.
- 2026-12-16 09:10 — (önceki oturum) yapıldı — tam-suite 14 kırık onarımı, sabit-metin yasağı testi, LD_LIBRARY_PATH sızıntısı süzü (b70d554).

## Sıradaki işler (değer sırası, 2026-12-16 itibarıyla)

1. ~~Getirme kalitesine CI kapısı~~ — **yapıldı** (üç benchmark `--gate`, ci_yerel [4/5]).
2. Gerçek-derlem altın seti — **v0 yapıldı** (33 çift + ölçüm aracı); 50-100 çifte uzatma ve `--gate` eşiği bekliyor.
3. ~~OCR gürültü süiti: karışım matrisi + rakamlar~~ — **yapıldı** (aday-176); çoklu-gösterim indeksleme adayı katlama ile ölçüldü, pair@5 %100.
4. Fusion uçtan uca benchmark'ı — **bekliyor**.
5. ~~Windows-EXE: zip-Python yolu~~ — **yapıldı** (PBS hattı, f1e6fc3); docker-build kanıtı bekliyor.
6. Tokenleştirme tutarlılık denetimi — **bekliyor** (aday-176 katlaması yalnız BM25'te; geçmiş-sohbet araması riski duruyor).
7. pdf_chat_app_v44.py bölmesi — ertelendi (kullanıcı kararı).
8. i18n bütünlük tarayıcısı — bekliyor (düşük).
9. Performans-regresyon ölçümü — bekliyor (düşük-orta).
