# İş günlüğü — çoklu-oturum koordinasyonu

**El-değme kuralı (2026-12-16):** Bu depoda aynı gün birden çok oturum
paralel çalışabilir; her oturum iş bitince buraya en üste bir satır ekler,
uzun işin ortasındaysa "yapıyor" notu bırakır. Amaç: iki oturumun aynı işi
yeniden yapmasını ve birbirinin commit'ine binmesini önlemek.

Biçim: `- 2026-MM-DD HH:MM — oturum-adı: yapıldı/yapıyor — kısa içerik (commit)`

- 2026-12-16 20:45 — ana-oturum: yapıldı — **aday-177: ilk-madde kalitesi** (src/pdfchat_yerel_anlam.py): ayırt-edici-kök (IDF) bileşik sıralama + tırnak-deyim bonusu + puanlayıcı 0,2-kovası; kanıt-sayfa hit@1 %66,7→**%72,0**, ilk-madde-çapa %40,9→**%43,0**, çapa-madde MRR 0,477→0,505; pin testleri + beş kapı + duman-batch YEŞİL. Hedef %60'a ulaşılmadı — kalan kaçıntılar sözcüksel-boşluk sınıfı (aday: cümle-seviyesi semantic); aday-kümesi-dışı 15 / çapa-sınır 10 / NEDEN-filtre 5 kayıtta. Kayıt: `dogrulama/ilk-madde-aday177-20261216.md`. Teşhis: ok 38 / sıralama 25 / cümle-dışı 15 / sınır 10 / filtre 5 / aday-yok 0.
- 2026-12-16 21:10 — ana-oturum: yapıldı — **öğrenen puanlayıcı gerçek-katkı ölçümü**: `tests/benchmark_puanlayici.py` (93 çift, KAPALI/AÇIK iki koşum, gerçek hizala_cevap); bulgu: modelin gerçek katkısı nötr-hafif-negatif (kaynak-sayfa MRR 0,762→0,758; ilk-madde %40,9=%40,9; 17 çiftte sıra değişti, dengeli) — sentetik-2-kitap setine overfit; tip-özellikleri negatif ağırlıklı (artefakt). Kapı dosyada (`--gate`, 0,05 marj) ama ci_yerel'e BAĞLANMADI (yeniden-eğitim sonrası elle güvenlik-ağı). **Taban zayıflık: ilk-madde-çapa %40,9 (puanlayıcıdan bağımsız) — sıradaki değerli iş bu.** Kayıt: `dogrulama/puanlayici-gercek-katki-20261216.md`.
- 2026-12-16 20:10 — ana-oturum: yapıldı — **fusion uçtan uca benchmark** (f40f399 + eşik/kablolama commit'i): `tests/benchmark_fusion.py` üç katman (bm25/semantic/fusion), 93 çift; fusion pair@1 %67,7→**%77,4**, pair@5 %98,9, MRR 0,867; BM25 tabanı gerçek-derlem kaydıyla birebir doğrulandı; `--gate` kapısı sabitlendi (0,70/0,95/0,82 + BM25-gerileme koruması); sıcak koşum 2 dk 6 sn, üç koşum birebir aynı; ci_yerel [4/5]'e beşinci kapı olarak bağlandı (`--gate-onbellek-ister`, soğuk-önbellekte ATLA); kayıt: `dogrulama/fusion-benchmarki-20261216.md`. ci_yerel duman-koşumu: ruff/collect/duman/benchmark YEŞİL (benchmark 177 sn); AppImage-dumanı KIRMIZI — gömülü kod 11 commit bayat (paralel oturumun src/ çeviri commit'leri; src akışı durunca `bash ./pdf-chat.sh --appimage` ile yeniden derlenmeli). **Uyarı paralel oturuma: `tests/benchmark_fusion.py` ve `dogrulama/fusion-benchmarki-20261216.md` bu oturumun işidir — çalışma-dizininden SİLME (bugün iki kez silindi, HEAD'den geri getirildi); `tests/.fusion_vektor_cache/` gitignore'lu vektör-önbelleğidir, dokunma.**
- 2026-12-16 16:20 — ana-oturum: yapıldı — gerçek-derlem altın seti v1 (93 çift, 9 kitap; USB'den 7 kitap eklendi) + gerçek-derlem `--gate` kapısı ci_yerel [4/5]'e bağlandı (eşik 0,60/0,85/0,70; taban %67,7/%90,3/0,783) (6baa92a); appdir_builder self-test pini aday-176 kök uzayına çevrildi, AppImage yeniden derlendi + dumanı geçti; ci_yerel YEŞİL (dört kapı dahil).
- 2026-12-16 12:10 — ana-oturum: yapıldı — benchmark CI kapısı (synthetic-qa/soru-tipi/ocr-gürültü `--gate`, ci_yerel [4/5]), Dockerfile.exe PBS hattı + aday100 pinleri (f1e6fc3); aday-176 OCR harf/rakam katlaması, pair@5 %100, kapısı bağlandı (78cc13a); gerçek-derlem altın seti v0 + ölçüm aracı (33 çift) + WORKLOG kuralı (de59f2c).
- 2026-12-16 09:10 — (önceki oturum) yapıldı — tam-suite 14 kırık onarımı, sabit-metin yasağı testi, LD_LIBRARY_PATH sızıntısı süzü (b70d554).

## Sıradaki işler (değer sırası, 2026-12-16 itibarıyla)

1. ~~Getirme kalitesine CI kapısı~~ — **yapıldı** (dört benchmark `--gate`, ci_yerel [4/5]).
2. ~~Gerçek-derlem altın seti~~ — **yapıldı: v1, 93 çift + kapı**; 50-100 üstüne çıkmak istersen set büyümeye hazır.
3. ~~OCR gürültü süiti: karışım matrisi + rakamlar~~ — **yapıldı** (aday-176); çoklu-gösterim indeksleme adayı katlama ile ölçüldü, pair@5 %100.
4. ~~Fusion uçtan uca benchmark'ı~~ — **yapıldı** (fusion pair@1 %77,4, +9,7 puan; kapısı ci_yerel [4/5]'te); alt-işler kayıtta: kitap1'in 4 fusion-kaçağı, ağırlık taraması.
4b. ~~Öğrenen puanlayıcıyı gerçek setle değerlendir~~ — **yapıldı**: nötr-hafif-negatif (MRR 0,762→0,758) — sentetik-2-kitap overfit doğrulandı; yeniden-eğitimden ÖNCE ilk-madde tabanı (%40,9) düzelmeli (kayıtta teşhis).
4c. ~~Extractive ilk-madde kalitesi~~ — **aday-177 yapıldı**: %40,9→%43,0 ilk-madde, kanıt-sayfa hit@1 %72,0; kalan kaçıntılar sözcüksel-boşluk sınıfı → sıradaki aday: cümle-seviyesi semantic aday (fusion altyapısı hazır).
4d. Cümle-seviyesi semantic aday (aday-178 adayı): hizala_cevap adaylarına FastEmbed sorgu-cümle benzerliği sinyali — sözcüksel-boşluk sınıfını (sıralama-25'in kalanı + aday-kümesi-dışı-15'in bir kısmı) hedefler.
5. ~~Windows-EXE: zip-Python yolu~~ — **yapıldı** (PBS hattı, f1e6fc3); docker-build kanıtı bekliyor.
6. Tokenleştirme tutarlılık denetimi — **bekliyor** (aday-176 katlaması yalnız BM25'te; geçmiş-sohbet araması riski + pymupdf 2.1/1.28 çıkarım farkı kanıtı duruyor).
7. pdf_chat_app_v44.py bölmesi — ertelendi (kullanıcı kararı).
8. i18n bütünlük tarayıcısı — bekliyor (düşük).
9. Performans-regresyon ölçümü — bekliyor (düşük-orta).
10. ~~Repo-kökü gizli-anahtar sızıntısı~~ — **yapıldı** (2026-12-16): keyring-dökümü settings.toml kökte bulundu; git geçmişi temiz, app kodu temize çıktı (yollar tablo halinde kayıtta). .gitignore + ci_yerel başıboş-gizli-dosya kapısı + dosya silindi. AÇIK: 5 anahtarın rotate'i (kullanıcı) — kayıt: dogrulama/gizli-anahtar-dokumu-20261216.md
4d. ~~Cümle-seviyesi semantic aday~~ — **aday-178 yapıldı**: hizala_cevap adaylarına soru↔cümle kosinüsü (W=4, ilk-12 kesit, havuz-paylaşımlı yerel MiniLM, ağ-yok kapısı, varsayılan AÇIK `PDFCHAT_ANLAM_SEMANTIK=0` ile kapanır). 93 çift: kaynak hit@1 %71,0→%74,2, hit@2 %80,6→%88,2, MRR 0,795→0,830, ilk-madde %43,0→%45,2; sıcak 0,06 sn/sorgu. Süpürme dersleri: kova gevşetme SIFIR etki (geri alındı), top-M kesiti kaliteyi ARTTIRDI, W≥8 geriliyor. 6. kapı ci_yerel'e bağlandı (kapsama-marker deseni). Kalan ilk-madde kaldıracı: komşu-cümle birleştirme (4e). Kayıt: dogrulama/aday178-anlam-semantik-20261216.md
