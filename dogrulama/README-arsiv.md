# README-arşiv (aday-log L91-2509; 2026-11-12 bölme — dr7-O3 kapanışı)

Bu-dosya README.md'deki-ESKİ-aday-bölümlerinin-TAM kopyasıdır (birebir-taşındı; içerik-değişmedi). Yeni-bölümler yine README.md'nin-TOPUNA-eklenir; birikince-burada-taşınır (aday-log-deseni-kullanıcı-onaylı).

> **Tarihi-not (2026-12-14 işaretlemesi):** Bu dosyada "Sıradaki:" ve "Kalan:"
> satırları o tarihteki planı yazar; dosya sırası ters kronolojiktir, yani plan
> satırının kendisi önceki bölümlerde İŞLENMİŞ demektir. Plan satırları görev
> sayılmaz. Satır-içi `[tamamlandı]`/`[bitti]` işaretleri 2026-12-14'te eklendi.
> "sıradaki iki maddesi işlendi" gibi geçmiş-zaman ifadeleri işaret gerektirmez.

## aday-61 G4 (2026-11-12) — aday-61 TAMAMLANDI

_pages-ikizi (SemanticIndex+BM25PageIndex, hash-eşit) ortak
_sayfalari_birlestir-yardımcısına-indirgendi (aday-41-önbellek+taze-kopya-
sözleşmesi-korundu; canlı-kanıt). _guvenli_ad-birleştirme RET: disk-anahtarlı-
farklı-kurallar; tekilleştirme-veri-yetimlendirir → çapraz-uyarı-docstring.
Gates: collect 3381/0-error + aynı-process 227P+2S + aday60 10P + ruff yeşil.
aday-61-toplam: −1.042 satır (v44 25.037→24.599, merged→10.284, vnlp→377).

## aday-61 G3+G5 (2026-11-12): etkisiz-atamalar + ölü-sabitler/vnlp (−175 satır)

v44 −23 (worker-param+geçiş hizalı, best_chunk→_, hedef_yolu yalın-çağrı [yan-
etki-korunur], ölü-lambda, __slots__-girdi, arama-artıkları ×4, pass-gövde,
sabitler ×9 + BM25ChunkIndex-alias + v44-FASTEMBED×2 [merged-flag-KALIR]);
vnlp −148 (6-fonksiyon: rapor-5 + cascade; _CJK_RANGES/_count_diff CANLI-KALIR);
local −4 (_page_known). İKİ-RAPOR-DÜZELTMESİ: _hepsini_kapat @atexit-süslü
KORUNDU (silinse-çocuk-süreç-sızıntısı!); map_reduce_mode-attr CANLI (yalnız-
param+geçiş-silindi). Gates: collect 3381/0-error + aynı-process 227P+2S +
aday60 10P + ruff yeşil. TOPLAM-G1+G2+G3+G5: −1.042 satır. Kalan: G4 (_pages-
ikiz + _guvenli_ad-birleştirme) — onayla. [tamamlandı: sonraki bölüm aday-61 G4]

## aday-61 G2 (2026-11-12): merged 5-ölü-sınıf + __all__ 107→40 (−455 satır)

ThreadedLocalPreprocessor/VNLPPatch/RuntimeProtectionLinux/TableSupport/
MACDetector silindi; __all__ gerçek-kullanım-unionuna-indirgendi
(TurkishNormalizer "merged."-alias-CANLI → korundu). merged 10.739→10.284.
Gates: collect 3381/0-error + aynı-process 204P+2S + aday60-yalnız 10P + ruff
yeşil. Kirlik-kaydı: Y2-thread-testi + okuma-GUI same-process çakışması
(eski-borç; follow-up-önerisi-kayıtlı). Sıradaki: G3 (etkisiz-atamalar) + G5
(ölü-sabitler/vnlp) — onayla. [tamamlandı: sonraki bölüm aday-61 G3+G5]

## aday-61 G1 (2026-11-12): kesin-ölü 4-tanım + 2-sabit silindi (−415 satır)

send_message_map_reduce, call_local, librarian_mode_query, _retry_call,
MAP_REDUCE_CHUNK/OVERLAP. Oturum-UI-üçlüsü bilinçli-hariç (özellik-kararı-
kullanıcıda). test_page_scope pinleri raising=False (anlam-korunur). Gates:
collect-only 3381/0-error + aynı-process 203P+2S (page_scope-xvfb dahil) +
ruff yeşil + tam-pin-taraması-temiz. Sıradaki: G2 (merged-5-sınıf+__all__),
G3 (etkisiz-atamalar), G5 (sabitler) — onayla. [tamamlandı: sonraki bölümler aday-61 G2 ve G3+G5]

## Dış-rapor-8 doğrulandı (2026-11-12): ölü-kod taraması GERÇEK — 2 yanlış-girdi

md5-eşleşti (güncel-ağaç). ~80-tanım-iddiasının-TAMAMI AST+tam-atıf-taramasıyla
denetlendi: v44/merged/vnlp ölü-kitleleri + 11-ölü-sabit + 7-etkisiz-atama +
_pages-ikizi (hash-eşit) + sessiz-except-105 (5/5-EXACT) + __all__-107 DOĞRU.
YANLIŞ 2: split_document_chunks (CANLI — 16-atıf; silinirse-kırılır) ve
build_slot (dinamik-getattr-atıfı-var). Temizlik = aday-61-kademeli-onaylı-plan
(uygulama-YOK). Detay: dogrulama/dis-rapor-8-dogrulamasi-20261112.md.

## aday-60a düzeltme (2026-11-12): Y3 çıkarması 5-test-pinini kırdı — döküman-dersti

İlk-7.-koşum collect'de-2-AttributeError-düştü (kullanıcı-bildirdi): benim
aday-60-pin-taramam head-14 ile-kestiği-için 5-module-level-test-pini-görmedim.
Fix: 3-test-dosyası split_document_chunks'a-güncellendi (üretim-kodu-dokunulmadı).
Kanıt: TÜM-tests collect-only **3381/0-error** + aynı-process **144P+6S** + ruff
yeşil. Yeni-SERT-kural: pin-taraması-tam-çıktı + çoklu-desen + def-silen-tur
kapanışında --collect-only-zorunlu.

## aday-60 (2026-11-12, dış-rapor-7'den): O7+O8+O9+Y2+Y3

Dış-rapor-7 doğrulandı: K1/O6/O11/O12 BAYAT; Y2/Y3 başta-yarı-bayat-sanıldı →
head-kesen-grep-düzeltmesiyle TAMAMEN-GERÇEK çıktı (dürüst-düzeltme kayıtlı).
Uygulanan: (1) embed _oku bozuk-JSON → None+süreç-kurban (ana-süreç çökmez);
(2) geçici-dizin guard is_relative_to; (3) okuma-yolu mkdir'siz (RO-dizin-OK);
(4) LockManager._sahip defteri (çapraz-thread salımda _held/is_held doğru);
(5) ölü _split_pdf_into_chunks + CHUNK-sabitleri iki-dosyadan + __all__-girdisi
kaldırıldı (__all__-tutarlılık True). Testler: aday-60 10P + aynı-process
21P+4S; ruff yeşil. Detay: dogrulama/dis-rapor-7-dogrulamasi-20261112.md.

## Markdown→HTML sertleştirmesi — aday-59 (2026-11-12, dış-rapor-6'dan)

Dış-paket doğrulandı (20-test bizim-ağaçta: 13P/7F): 4-grup BAYAT (alınmadı),
2-grup gerek-yok (kilit-defteri repro'da davranış-farkı-yok; _gecici-html
bizde-inline-var). ALINAN tek-parça: _markdown_to_html_content sertleştirmesi
— giriş NUL/C0-strip + her-parça-kaçış (satir_isle) + _MD_STASH_RE-doğrulaması
(canlı-repro: NUL-stash-sahteciliği GERÇEK'ti; XSS-değildi — içerik-bütünlüğü)
+ semantik-unload log.debug. Testler: onların xss ×4 + test_bellek_aday59
(RA1/2/3 + pini) aynı-process 11P+3S; ruff yeşil. Karar-dosyası:
dogrulama/dis-rapor-6-dogrulamasi-20261112.md.

## PDFCHAT_OCR_DPI kapısı uygulandı — aday-58R-uygulama (2026-11-12)

"devam et" = onay. _ocr_dpi(): env PDFCHAT_OCR_DPI, varsayılan 300 (=bugünkü
davranış), 72-600 kilitli, geçersiz→300; _try_ocr_fallback çağrı-yeri
dpi=_ocr_dpi() (dpi=300 sabiti 0'a indi). Kullanım: PDFCHAT_OCR_DPI=150 →
OCR-sayfa-pixmap'i ~25→~12 MB (zirve-yarısı; kalite-dengesi kullanıcıda;
aday-33 tek-sayfa-anda + finally-close zaten var). Testler: aday-58R 8P
(kapı-birimleri + kaynak-pini + canlı-akış dpi-kwarg'ı 150/300 + aday-33
tek-sayfa-kanıtı); regresyon belge-qa + iscten-pin aynı-process 60P; ruff
yeşil. Swap-kararı (B1-kapalı) kayıtlı: dogrulama/b1-swap-kurulumu.md.

## Sorgu-anı bellek: aday-58/59 BAYAT-kararı — aday-58R (2026-11-12)

Ölçüm (sentetik-61-sayfa, sandbox): BM25-build +14 MB, corpus 0,23 MB,
sorgu×20 RSS-düz → metin-önbellekleri küçük. aday-58 (OCR-pixmap) BAYAT:
aday-33 zaten tek-sayfa-anda + finally-close (v44:15983/16003). aday-59
(_pages-bütçesi) zayıf: belge-orantılı ~0,3 MB. Gerçek-lever: (1) env
PDFCHAT_EMBEDDING_IDLE_MINUTES=3 → boşta-embedding-çocuğu kapanır (kod-yok);
(2) ÖNERİ-onay-bekler: PDFCHAT_OCR_DPI (default-300-aynı; opt-in-düşük-dpi =
OCR-RAM-yarıya, kalite-dengesi-kullanıcıda). Detay:
dogrulama/bellek-senaryolari-20261111.md.

## Zincir-6 (6. koşum) 14F = 3 kök, tamamı test-tarafı — aday-57 (2026-11-12)

Kullanıcı koşumu: 2472P/874S/14F. KÖK-1 (10F, benim-hata): aday-54'ün A12
streaming-testi app.iscten_after'ı finally'siz bırakıyordu → tek-process tam-
koşumda (alfabetik: aday-54 < inceleme/iscten/pdf/retrieval) sonraki TÜM
iscten_after no-op: inceleme_duzeltmeleri ×3, uinotifier, pdf_page_index ×4
(pdf-yükleme hata/ready-yolları iscten_after'lı), retrieval ×1. Sandbox'ım
dosya-batch koşumları çapraz-kirliliği ASLA göremiyordu → ders: yeni-test-
dosyası + pin-canary'leri AYNI process'te koşulmalı. Fix: iki A12-testi
tam-monkeypatch (auto-restore). KÖK-2 (2F): aday-53 G9 vs inceleme_duzeltmeleri
_yedek_zip_yaz ('{"v":1}' manifest) → yardımcı geçerli-manifest'e. KÖK-3 (2F):
aday-53 G1 pickle.load→_KisitliUnpickler.load — test_index_cache_read_failure
pin-hedefi güncellendi. Üretim-kodu DEĞİŞMEDİ. Kanıt (aynı-process, 54-önce):
54+inceleme+iscten 45P; index+pdf_page+retrieval 87P+2S; 54+pdf_page+retrieval
100P+2S; 53+55+56 30P; ruff yeşil.

## A10 uygulandı — aday-56 (2026-11-12)

Analist-onayıyla: 2 site `.stem + '.pdf'` → `str(Path(...).with_suffix('.pdf'))`
(_convert_file_to_pdf_background v44:16276 + _set_active_pdf v44:16811) —
CWD-göreli arama/yazım bitti (aynı-adlı-PDF yanlış-belge + CWD'ye dönüşüm +
_to_absolute_path iki-katmanlı yanlışlık). merged:969 bilinçli-dokunulmadı
(output_dir-default güvenli; pin-testte). A3-uyumu: with_suffix-çıktısı
mutlak-.pdf → serbest-geçiş (aday-54 ile çelişki-yok). Testler: aday-56 4P
(pin + CWD-senaryosu + stem-semantiği + A3-uyumu); regresyon 53+54+55 48P,
core+yedek 13P+2S; ruff yeşil. Dış-rapor-5: 18/18 GERÇEK bulgu işlendi.

## A10 DÜZELTMESİ: SAHTE-değil GERÇEK — analist-haklı (2026-11-12)

Benim aday-52 aramam yanlış-desenliydi (with_suffix/getcwd); asıl desen
`.stem + '.pdf'`: v44:16276 + v44:16811 — CWD-göreli PDF-arama/yazım (aynı-
adlı-PDF varsa yanlış-belge; dönüşüm CWD'ye düşer; _to_absolute_path
görüneliyi DATA_DIR'e bağlar → iki-katmanlı yanlışlık). merged:969 güvenli
(output_dir-default). Aday-56 adayı (2-site with_suffix + test) ONAY
BEKLİYOR. Kanıt-paylaşımı analist için hazırlandı:
dogrulama/dis-rapor-5-kanit-paylasimi-20261112.md +
dis-rapor-5-reprolar-r1-r7.py (pin alıntıları + self-contained R1–R7).

## Dış-rapor-5 SON maddeler: Y1+Y2+(a) ve A5 — aday-55 (2026-11-11)

"devam et" = kalan iki özel-kararın bana devri. Y1+Y2 rapor-tasarımı (a)
uygulandı: Y2 — yedekteki settings.toml'dan yalnız *_key satırları çıkar
(key_source ve diğer ayarlar korunur; okunamayan dosya ham kopyalanır); Y1 —
geri-yükleme settings.toml / index_cache/ / *.pkl yol-atlar (kullanıcının
güncel anahtarları EZİLMEZ; göçte anahtar-yeniden-giriş = bilinçli bedel).
G9-manifest arşiv-integriteti ölçtüğünden skip-listeyle çelişmez (_YEDEK_SURUMU
1 kaldı: eski yedekler restore-edilebilir, skip onları da korur). A5: keyring
düşünce anahtar settings'e düz-metin yazılırken log.warning + status-warn
("● Anahtar kaydedildi (keyring yok — ayar dosyasında düz metin)") — dialog
yok. Smoke: arc-konvansiyonu (data_dir=kullanıcı-klasörünün kendisi) doğrulandı.
Testler: aday-55 7P; regresyon yedek+53+54 44P+2S, api_key+inceleme 19P+18S;
ruff yeşil. Dış-rapor-5 KAPANDI: 18 gerçek bulgunun tamamı işlendi (17 yama +
A15 ölü-kod bırakıldı), A10 sahte-red.

## Dış-rapor-5 KARARLI-SET (önerisi-netler) — aday-54 (2026-11-11)

"devam et" = önerilen default'larla: A3 _to_absolute_path ÇÖZÜLMÜŞ-denetim
(is_relative_to; string-startswith '..' kaçırmıştı), mutlak yollar yalnız .pdf
(/documents akışı korunur), PDFCHAT_STRICT_PATHS=1 opsiyonu (default-kapalı);
A7 _yerel_ag_url_mu + uzak-host http→https (loopback/özel-ağ/.local korunur —
offline_fallback pinine uyumlu); A9 _url_host_guvenli_mi + _guvenli_url_akisi
(yönlendirme-TAKİP + HER sekmede SSRF-denetimi, cap-5; arXiv/CDN kırmaz;
DNS-rebinding penceresi bilinçli-kalan); A12 iki worker'da pre-try savunma-
sarması (istisna send-kilidi sızdırmaz: normal→_release_normal_worker,
streaming→lock_mgr.release+showerror); Y4 yedekte dosya-başı atomik yerleştirme
(.geri.tmp + os.replace) + BadZipFile-CRC zarif-yakalama. Testler: aday-54
22P; regresyon offline_fallback+url+yedek 19P+2S, oturum+history+aday-53 45P,
inceleme+48+core 35P; ruff yeşil. Y1+Y2 (yedek-settings/anahtar kararı) ve A5
(keyring-uyarısı) ÖZEL kullanıcı-kararı beklemede.

## Dış-rapor-5 GÜVENLİ-SET uygulandı — aday-53 (2026-11-11)

Kullanıcı "devam et" = güvenli-set onayı (kararlı-set A3/A7/A9/A12/Y1/Y2/Y4/A5
ONAYSIZ bekliyor). Uygulanan (count-assert'li, canlı-smoke'lu): G1 indeks-
önbelleği _KisitliUnpickler (ampirik izin-envanteri: builtins-kapsayıcı +
collections + numpy* + bm25s*; ekili-eval→cache-miss; aday-41-43 pinleri
etkilenmez); G2 7 sabit-.tmp sitesi mkstemp+0600 (+ top-level import tempfile —
ConfigManager import-zamanı save tuzağı); G3 oturum-decompress 200 MB tavan
(lz4 LZ4FrameFile + gzip capped; ValueError→aday-9 corrupt-akışı korunur);
G4 veri-dizinlerine 0700 (uid-farklıysa atla); G5 file://→as_uri; G6 görüntüleyici
doc-lock + _on_close render-join (5 s); G7 PDFProcessor finally-close; G8 yedek
symlink-atla; G9 manifest İÇERİK-doğrulaması (uygulama/sürüm/geçerli-üye-sayısı).
Testler: aday-53 19P; regresyon yedek+inceleme+bm25-identity 29P+2S (pin
güncellemesi: elle-yapılmış '{}' manifest'i artık reddedilir — kasıtlı
sertleştirme), history+aday41+48 43P, tkinterweb+43+50 15P (xvfb), aday42+44
15P+1S; ruff yeşil.

## Dış-rapor-5 kararı: güvenlik-iddiaları GERÇEK mi? — aday-52 (2026-11-11)

Kullanıcı "güvenlik açıkları gerçek mi sahte mi" → aday-47 yöntemi (canlı-repro
+ kod-kanıtı, yama-YOK). 21 bulgudan 18 GERÇEK (canlı-repro: A3 traversal GEÇTİ,
A4 199KB-gz→400MB-tepe, A1 yabancı-sınıf unpickle KABUL, A9 loopback+302-takip,
Y1 güncel-anahtar→eski-anahtar, Y2 anahtar-yedekte, Y3 symlink-hedefi-sızıntı,
Y5 yabancı-manifest kabul, A14 len(doc)-istisnası doc-sızıntısı; R1-R7), 1
YAPISAL (A12 tetik-yok), 1 SAHTE (A10: with_suffix/CWD bizim kodda yok —
reddedildi), 1 zararsız-ölü-kod (A15). Dış-rapor DÜRÜST (limit-itanleri doğru);
ama 3 yama-kapsamı kırıcı: A9 yönlendirme-reddi (arXiv/CDN kırılır), Y1/Y2
(yedekten settings/anahtar çıkarmak göç-akışını değiştirir), A3 STRICT-default.
Karar-tablosu + kullanıcı-kararı listesi: dogrulama/
dis-rapor-5-dogrulamasi-20261111.md. Yama UYGULANMADI — onay bekliyor
(güvenli-set hazır); paket/Drive değişmedi (aday-51 canlı).

## Guard'ın mock-test uyumu — aday-51 (2026-11-11)

Kullanıcının 4. koşumu: guard GERÇEK ağaçta ilk denemede çalıştı ('Paket-
bütünlüğü OK: /home/elma/pdf-chat' — bayat-dosya dönemi kapandı) ve delta
birebir rekonile edildi (2429+6P−5F=2430, 872+1S=873). 5F'nin tamamı benim
test_manager.py: sentetik mock-projeler MANIFEST'siz kuruluyor, aday-50
guard'ı --test/--all başındaki 5 akışı düşürüyordu. Çözüm: _manifest_yaz
helper'ı — subprocess'ten HEMEN önce tüm mock-ağacını (önbellek/symlink-sız)
hash'leyip MANIFEST.sha256 yazar; 20 çağrı-site'sine eklendi (stub/fake
dosyaları _mock_project'ten SONRA eklendiğinden üretim son-an). Sandbox:
test_manager 33P (guard'lı tüm --test/--all varyantları dahil); ruff yeşil.
Üretim-kodu DEĞİŞMEDİ — yalnız test dosyası.

## Paket-bütünlüğü guard'ı (MANIFEST.sha256) — aday-50 (2026-11-11)

Zincir-6 (3. koşum) dersinin kalıcı çözümü. Kullanıcının tests/ ağacında eski
sürümden kalma test_embedding_tuning.py (aday-44-öncesi varyant: 264 satır/12
test, sabit 5*60_000 zamanlayıcı-API'si; kullanıcı dosyayı yükleyerek kanıtladı)
Xvfb fazında tek-test fail üretti — test pakette yaşamıyordu. Yeni: (1)
package_final.py MANIFEST.sha256 üretir (repogöreli yol + sha256); (2)
scripts/paket_dogrula.py: MANIFEST vs disk — EKSİK/UYUŞMUYOR + src/tests/
scripts altındaki MANIFEST-dışı FAZLA dosyalar (bayat-yeniden-adlandırma
dahil); data/ ve önbellekler yok-sayılır; (3) pdf-chat.sh --test guard'ı imaj-
derlemesinden ÖNCE çalıştırır (fail-fast + temiz-çıkarım talimatı); ayrı
--dogrula komutu var. Testler: test_bellek_aday50 7P + tuning 7P+1S; ruff
yeşil; uçtan-uca kanıt: temiz-çıkarım→OK, tek-satır-mutasyon→'UYUŞMUYOR'
yakalandı. Paket: 271 dosya (268+MANIFEST+guard+test).

## Zincir-6 (2. koşum): 7F+3E'nin tamamı test-ortamı-uyumu — aday-49 (2026-11-11)

Kullanıcı koşumu (Docker --test): 2424P/867S/7F+3E. Dört grup, dördü de kod-
değil TEST-ortamı-sorunu: (1) aday-45 GUI-testleri DISPLAY-skip'sizdi → dosya-
düzeyi skipif (ekran-sızda 5×SKIP; ekran-lı 5P korundu); (2) 5 semantic-test
app.TextEmbedding sahtesiyle çalışıyordu — aday-44 sürec-yoluna geçince sahte
ölü kalıp gerçek-model-aramasına düşüyordu (Docker'da /data/system/fastembed
boş) → beş teste PDFCHAT_EMBED_ISLEM=yerel (süreç-içi dal → patch canlı;
ekran-sız 5P); (3) aday-41 iptal-mesajındaki literal-'⏹' DejaVu-glf pinini
kırmıştı → \u23f9 escape'e (kaynakta literal-0); (4) kayıtsız slow/gui-mark
uyarıları → kaldırıldı. Üretim-kodu yalnız 1-satır escape; test dosyaları
desen-içi. Koşum: ekran-sız 121P+20S + 28P+1S + 5P-skip; ekran-lı 5P; ruff
yeşil. Detay: README-aday-46/47/48 + dogrulama notları.

## Dış-rapor-4 onaylı yama-seti — aday-48 (2026-11-11)

"DEVAM ET" ile aday-47'nin üç yaması uygulandı. (Y7) terim-eşlemede
kaynak-tarafı da sözcük-sınırlı: 'Gestellen' kaynağı artık hedefteki
bağımsız 'GESTELL'i değiştirmiyor (canlı-repro 1→0); bağımsız ve Türkçe-
duyarsız kaynak-geçişleri aynen çalışır. (Y8) tr_lower/_normalize_turkish:
>1024 kr belge-parçaları 4096-girişli lru'yu doldurmaz (önbelleksiz ham
yol); çıktı birebir; app.tr_lower is aux.tr_lower kimlik-pini korundu —
bayat-pin taraması yamadan ÖNCE yapıldı (aday-46 dersi). (Y9) FAISS
cache-yüklemesi tek-geçici bağımsız kopyayla normalize eder (eski
iki-geçici kaldırıldı; bit-eşdeğerlik testli); build-yerindeki aday-43
yerin-alımı bilinçli olarak korundu. Reddedilenler (build-geri-alma,
tokens-bırakma) uygulanmadı. Testler: test_bellek_aday48 10P; regresyon
29P+2S + 26P + 35P+1S + 13P+1S + 10P; ruff/py_compile yeşil. Detay:
dogrulama/dis-rapor-4-dogrulamasi-20261111.md (uygulama kaydı).

## Dördüncü dış-analiz doğrulaması — aday-47 (2026-11-11, yama-yok)

Analizcinin "önceden uygulanmışlar" listesi doğru; dört bulgu kod-kanıtı +
canlı-yeniden-üretimle tek-tek test edildi. **GERÇEK:** (1) terim-eşlemede
kaynak-tarafı sözcük-sınırı eksik — canlı-repro: `terim_uygula("Gestellen",
"GESTELL", {"gestell":"SAHA"})` → `"SAHA", 1` (yanlış-tetik; hedef-tarafı
sınırlı, kaynak alt-dizge); (2) tr_lower lru(4096) uzun-metinde birikir
(aday-35 bulgusu; >1024 baypas önerisi makul; EK: v44 _normalize_turkish da
cache'li). **KISMEN-BAYAT:** (3) FAISS normalizasyon önerisi — build-yeri
aday-43'te yerin-alındı (öneriyi uygulamak GERİYE-GİDİŞ olurdu); cache-load-yeri
hâlâ çift-geçici (reader 1-kopya yardımcısı gerçek kazanç). **SAHTE/TEHLİKELİ:**
(4) BM25 _corpus_tokens'i cache-yazımından sonra bırakmak — tokenlar
geri-yükleme (1484→_rebuild_engine) ve serialize'da (1391) zorunlu. **BAYAT:**
fp16 "ölçümsüz önermem" — aday-43 ölçümü var (100/100, 5.4e-5). Onay-bekleyen
yama-seti: terim-sınırı + tr_lower-baypas + reader-tek-geçici. Detay:
dogrulama/dis-rapor-4-dogrulamasi-20261111.md.

## Zincir-6 faz-1: tam-katı tek bayat pini yakaladı — aday-46 (2026-11-11)

Kullanıcı tam-koşumu (INSTALL_OPTIONAL=1 --test): **2383P / 866S / 1F (907 sn)**.
Tek başarısızlık kod-değil TEST-pini: test_isici_send_kilidi_tek_sahiplik
işçi-gövdesinde eski `self.after(0, finish)` dizesini arıyordu; aday-39/40
after-göçü bu çağrıları bilinçli olarak `iscten_after(self, 0, finish)`
köprüsüne taşımıştı (aday-39/40'ta seçili-katı bu dosyayı kapsamamıştı).
Pin yeni kanonik biçime güncellendi (davranış-iddiası aynı: salım tek-sahip
finish'te, köprü ana-thread'e zamanlar); başka bayat-pin taraması: YOK.
test_ikinci_kaynaklar 20P + test_iscten_migration 6P; ruff yeşil. OCR-flake
(zincir-5) bu koşumda tekrarlamadı. Zincirin && zinciri tek F yüzünden
--appimage/--run'a geçemedi → pin-düzeltmesiyle yeniden koşum bekleniyor.

## Canlı sohbette widget-tavanı — aday-45 (2026-11-11)

Dış-raporun son kod-maddesi (#4) kod-kanıtı + ölçümle işlendi: pencere-
sanallaştırması yalnız geçmiş-yüklemesinde çalışıyordu; canlı sohbette her
ileti grid'de birikiyordu (ölçüm: 150 ileti = +35 MB RSS; 500 ileti ≈ +115 MB).
`ScrollableChatFrame._canli_tavan_kirp` artık canlı yolda 3×sayfa (90)
widget-tavanı uygular: tavan aşılınca baştan bir sayfa kırpılır, kalanlar
yeniden satırlanır; sanal yola dokunulmaz. DAVRANIŞ-DEĞİŞİKLİĞİ (onaylı):
canlı oturumda ~90 eski ileti ekrandan kaybolur — tam geçmiş 'Geçmişi göster'
HTML'i ve oturum-yüklemesinde (zaten son-sayfa sanal pencere) yaşar; canlı
oturum böylece oturum-yükleme düzeniyle tutarlı hale gelir. Sonuç: 500-ileti
senaryosu +24 MB'ta sabit (~4,8× kazanç); uzun-oturum Tk/X-render yükü de
tavana sabitlenir. Testler: test_bellek_aday45 5P; regresyon GUI 14P +
bellek-ailesi 35P+1S + core 10P; ruff/py_compile yeşil. Detay:
dogrulama/bellek-senaryolari-20261111.md (aday-45 kaydı).

## Embedding modeli ayrı süreçte — aday-44 (2026-11-11)

Dış-rapor §2 (süreç-izolasyonu) uygulandı: FastEmbed ONNX oturumu artık
`pdfchat_embed_islem.py`'nin ÇOCUK SÜRECİNDE yaşıyor; ana uygulama süreci
model yüklemez (ölçüm: ana süreç 353 MB sabit — model 679 MB ile çocuğun
RSS'inde; eski yolda ~980 MB tek sürecin içindeydi). `SurecEmbedding`
TextEmbedding ördek-türüdür ve mevcut `acquire_embedding` havuzuna
SharedEmbedding sarımıyla girer — tüm belgeler TEK çocuğu paylaşır; kimlik
çocuktaki gerçek modelle hesaplanır ve yerel yolla BİREBİR eş çıkar
(1f1e8a29ebe6) → mevcut semantik önbellekler geçerli kalır. Çocuk çökse bile
ana süreç etkilenmez; boşta-unload çocuğu deterministik sonlandırır (ONNX
yıkım-çökmesi sınıfı kalktı); süreç hiç açılamazsa şeffaf yerel motora düşer.
`PDFCHAT_EMBED_ISLEM=yerel` eski yola döndürür. Protokol testleri sahte-çocukla
hermetik (8P); gerçek-çocuk kimlik-eşlik testi çevrimdışı model yoksa atlanır.
Regresyon 27P + 35P + 10P; ruff/py_compile yeşil. Detay:
dogrulama/bellek-senaryolari-20261111.md (aday-44 kaydı).

## fp16 yerleşik vektörler + span-depo kararı — aday-43 (2026-11-11)

Kalış-listesinin sıradaki iki maddesi işlendi. **(1) Span-deposu (chunks→offset)
redesign'ine YAMA YOK** — AST-envanteri 59 doğrudan `_chunks` erişimi, v5
önbelleğinin dizgi-listesi biçimi, table-candidate parçalarının yeniden-
kurulmuş metin olması (saf span imkânsız) ve aday-42 sonrası kazancın zaten
yalnız 1× parça-metni olması kararı gerekçelendirdi; 4-kopya hedefi 2-kopyaya
indi (#1 kapandı). **(2) fp16 yerleşik-depolama ölçüm-girvisiyle UYGULANDI:**
gerçek modelle recall@10 100/100, maks-skor-delta 5.4e-5 (eşik 1e-3). Build
FAISS dalında normalizasyon artık yerinde ('normed' 2× geçici-kopyası yok);
yerleşik vektörler fp16 (NumPy-fallback üretim yolunda yerleşik bellek yarıya
iner); sorgu-yolu fp32'ye birebir yükseltir; disk anlık-görüntüsü fp32 kalır
(önbellek-biçimi değişmedi, eski/yeni karşılıklı okunur). Testler:
test_bellek_aday43 6P; regresyon 38P + 32P + 19P; ruff/py_compile yeşil.
Ölçüm betiği: tests/benchmark_fp16_recall.py. Detay:
dogrulama/bellek-senaryolari-20261111.md (aday-43 kaydı).

## BM25/semantik parça-dizgileri artık tek kopya — aday-42 (2026-11-11)

Kalış-listesinin #1'i ("4-kopya metin") onaylandı; kod-kanıtı aday-35 iddiasını
düzeltti: metadata parça-metni taşımaz — gerçek çift kopya, iki motorun aynı
metni ayrı ayrı bölmesinden çıkan içerik-eş/nesne-ayrı parça dizgileriydi.
Yeni `_dizgi_paylas` yardımcısı eş-icerikli dizgileri nesne-düzeyinde paylaşır;
iki hook da KENDİ yayımlanmamış listesini değiştirir (semantik biterse BM25'ten,
BM25 biterse semantikten paylaşır) — install-öncesi konumları sıra-kanitlı
pin-testlidir. Dizgiler değişmez olduğundan arama/serileştirme davranışı
birebir korunur; kaynak-içi tekrarlar da tekilleşir. Ölçüm (S10): 540/540
paylaşım, helper-tepesi ~0 MB. Span-deposu redesign'i (chunks→offset) ayrı
onay turunda; iki-motor-da-cache'ten yolu hook'suz (belgelenmiş). Testler:
test_bellek_aday42 7P; regresyon 32P + 38P; ruff/py_compile yeşil. Detay:
dogrulama/bellek-senaryolari-20261111.md (aday-42 kaydı).

## Bellek senaryoları ölçüldü; iki tepe-yamayı aday-41 (2026-11-11)

"Bellek kullanım senaryolarını belirle, tepe noktalarına çözüm üret" isteğiyle
tepe-adayları kod-kanıtı + tracemalloc/RSS ölçümüyle tarandı (S0–S9; betik
`tests/benchmark_bellek_senaryolari.py`, tablo ve kalan-maddeler:
`dogrulama/bellek-senaryolari-20261111.md`). İki yama uygulandı, ikisi de
davranış-görünümünü değiştirmez:

(1) **`_pages` birleşim-önbelleği:** Paragrafları sayfa metnine birleştiren
geriye-uyumlu özellik, her erişimde TÜM belge metnini yeniden kuruyordu;
"tamamını yaz" sorguları, sayfa-haritası ve belge-çeviri her seferinde bu
maliyeti ödüyordu (300 sayfada erişim-başı ~1,7 MB tepe / 10 ms). Birleşim
artık önbellekte: `build()` başında düşürülür, dönüş taze liste kopyasıdır
(çağıran mutasyonu önbelleği bozamaz), eski-pickle örnekleri getattr-koruma ile
çalışır. Üç sınıfta da: canlı `BM25PageIndexFast` (bm25s), fastembed-yolu
`SemanticIndex`, yedek `BM25PageIndex`. İçerik eski algoritmayla birebir
(table_candidate atlaması dahil) — pin-testli.

(2) **Belge-çeviri akış-yazıcısı:** Tüm belge çevirisinde sayfa satırları
RAM'de birikiyor, HTML tek seferde kuruluyordu — tepe ~4× belge-metni
(ölçüm: 8,6× kazanç). Yeni `BelgeCeviriAkisYazici` her sayfayı diske akış-yazar;
`bitir()` başlık+çipler+satırlar+altbilgiyi birleştirir; iptal/istisna
yollarında `.part` temizlenir. Çıktı eski `belge_ceviri_html_yaz` ile
BAYT-birebir aynı (satır/başlık/kuyruk üretimi tekdefalı yardımcılarda;
normal/boş/200+ sayfa grup-çipli yollar pin-testli). `motor.kapat()` ve
zaman-damgası davranışı korundu.

Kalan tepe-noktaları onay/ölçüm-şartlı listeye alındı: 4-kopya metin (yapısal),
`normed` 2× geçici (float16 recall-ölçümü şart), FastEmbed model-RAM (idle-
unload mevcut; süreç-izolasyonu orta-riskli), tesseract tepe-RSS (B1 swap),
chat-widget birikimi (davranış-değiştirir). Testler: test_bellek_aday41 14P;
regresyon 28P (belge-çeviri e2e + bellek + bm25-kimlik) + test_core 10P; ruff
ve py_compile yeşil.

## rank_bm25 yedek motorunda sık terimler kaybolmaz

bm25s kullanılamadığında uygulama `rank_bm25` yedek motoruyla çalışır. Bu motorun Okapi idf'si, bir terim paragrafların yarısından fazlasında geçtiğinde 0'ın altına düşer; eşleşen paragraf böylece 0 veya negatif puan alır ve `score > 0` süzgeci **gerçek eşleşmeyi gizler**. Yedek motorun idf'si artık Lucene varyantındaki gibi `log(1 + (N-n+0.5)/(n+0.5))` tabanına çekilir: taban her zaman pozitiftir, terim içermeyen paragraf yine 0 alır. bm25s zaten bu varyantı kullandığından iki motor karşılaştırılabilir kalır. Ayrıca sorgudaki indekslenmemiş bir kök daha önce tüm `get_scores` çağrısını düşürüp aramayı boş döndürebiliyordu; bilinmeyen kökler artık puanlamadan önce ayıklanır, diğer köklerle arama sürer. Değişiklik yalnız yedek motoru ve puanlamayı ilgilendirir; tokenleştirme, kökleme ve parçalama aynıdır.

Bu davranış düzeltmesi BM25 önbellek kimliğine `rank_idf_floor: 2` olarak işlenir; **önceki sürümün v5 önbellekleri bir kez yeniden kurulur** ve yeni kimlikle kaydedilir. Test ortamında 61 sayfalık belge için yeniden kurulum 17,0 sn sürdü; ayrı süreçte önbellek 0,91 sn'de açıldı ve sekiz örnek sorgunun sonuçları birebir eşleşti. Ayrı bir doğrulamada gerçek önbellek tokenlarından kurulan yedek motor, bm25s motorunun döndürdüğü tüm örnek sorgu paragraf kümelerini pozitif skorla aynı biçimde döndürdü; ağ engellendi, orijinal PDF değişmedi. Farklı motorların puan varyantları farklı olduğu için iki motorun skoru bit düzeyi eşit değildir; paragraf kümesi ve sıra uyumu hedeflenir. Bu denemeler her sorgunun doğruluğunu kanıtlamaz.

## Tk yıkıcıları işçi evresinden Tcl'e dokunmaz

Kullanıcının gerçek Docker Xvfb koşusu ekransız aşamayı ilk kez geçti; sanal ekran grubunda üç GUI testi zaman aşımına düştü. Döküm işçi evresinin `pdf` kilidini alırken çöp toplayıcının aynı evrede bir `tkinter.font.Font` yıkıcısı çalıştırdığını, yıkıcının Tcl çağrısının ana evrenin çöp toplama duraklamasıyla karşılıklı bekleye girdiğini gösterdi; işçi kilidi bırakamadı ve aynı süreçteki sonraki adımlar da zaman aşımına düştü. Ana evrede testler arası çöp toplama bu yarışın olasılığını azaltıyordu ama işçi içinde tetiklenen çöp toplamayı engelleyemiyordu.

Kök çözüm olarak `tkinter.font.Font.__del__` ve `tkinter.Image.__del__` (sayfa görselleri) artık ana evre dışında Tcl'e hiç dokunmaz: silme isteği kuyruğa alınır, uygulama ana evrede her 1,5 saniyede bir ve kapanışta, test altyapısı da GUI testleri arasında kuyruğu boşaltır. Ana evredeki davranış değişmez; yıkıcıların ertelenmesi en fazla yaklaşık 1,5 saniyelik ad taşıması demektir. Bu, işçi evrelerinde çöpe düşen Tk nesnelerinin neden olabileceği karşılıklı beklemeleri sınıfında ortadan kaldırır; Tcl'in kendi iç kilitleri veya üçüncü parti yıkıcılar için garanti değildir. Yerel Xvfb'de dört yeni sözleşme testi (işçi/ana evre, font/görsel ve 200 fontluk tekrar) ve düşen dosyanın üç tekrar koşusu yeşildir. Düzeltme sonrası kullanıcının gerçek Docker koşusunda bu grup ilk denemede hatasız geçti; ancak bu tek koşu tüm olası zamanlamaları kanıtlamaz.

## Ekransız ve sanal ekran testleri


`--test` önce tüm testleri ekransız çalıştırır; pencere gerektiren testlerin bu aşamada atlanması normaldir. Ardından **tüm test dosyaları** Docker içinde Xvfb sanal ekranıyla, en fazla 29 dosyalı ayrı süreç gruplarında yeniden çalıştırılır. Bu ikinci aşama ekransız atlanan GUI testlerini de kapsar; masaüstünde pencere açılmaz. Diğer testler de ikinci kez çalıştığı için işlem daha uzun sürer ve iki aşamanın sayıları toplanarak benzersiz test sayısı diye sunulmamalıdır. Herhangi bir hata zinciri durdurur; test klasörü eksikse sessiz başarı verilmez.

## AppImage paketleme indirmesi dört katmanlıdır

AppImage derlemesi, appimagetool ve type2 runtime'ı dört katmanlı zincirle elde eder; **her katman aynı SHA-256 piniyle doğrular** (kaynak değişse içerik değişemez): (1) `dist/.pdf-chat-cache/` önbelleği, (2) **paket içi kopya** `scripts/prebuilt/` (projede taşınır; `scripts/` host'tan mount edildiğinden imaj yeniden kurulumu gerektirmez — derleme ilk koşumda bile ağsız çalışabilir), (3) GitHub (6 deneme, artan bekleme ~44 sn, `--continue-at -`), (4) **Drive aynası** (3 deneme; GitHub uzun kesintilerde — 2026-11-09 504 serisinde her iki katman da tükendi — kurtarır). Tüm katmanlar tükenirse betik, testlerin zaten yeşil olduğunu ve yalnız `--appimage` komutunun yeniden koşulması gerektiğini, ayrıca doğrulanmış bir kopyanın önbelleğe elle nasıl konacağını yazar. `tests/test_paketleme_indirme.py` katman sırasını, paket içi kopyaların pinlerle birebir eşliğini ve ayna URL'lerini kaynak düzeyinde çapalar; ayna dosyaları Drive'da herkese açık yedeklenmiştir (appimagetool-x86_64.AppImage, runtime-x86_64).

## Pinli indirmelerin hepsinin Drive ikinci kaynağı var

Dockerfile build varlıkları (spaCy wheel, tiktoken blob, NLTK zip'leri), FastEmbed modelinin 5 pinli dosyası, Argos çeviri paketleri ve çalışma-anı NLTK/tiktoken yedeklemeleri **iki kaynaklıdır**: birincil URL + herkese açık Drive kopyası. **İki kaynak da aynı SHA-256 piniyle doğrulanır** — kaynak değişimi içerik değişimi olamaz; bozuk/kesik dosya hiçbir koşulda kurulmaz. Çalışma anı indirmeleri tek ağ noktasından geçer: `src/pdfchat_ayna.py` → `pinli_indir` (akış + HTTP Range ile kaldığı yerden devam + HTML onay-sayfası atlaması + kaynak başına deneme + ayna düşüşü). Dockerfile'da her pinli `curl` birincil düşerse aynaya düşer (`|| curl … "https://drive.usercontent.google.com/download?id=…"` — URL tırnaklıdır, `&` kabukta arka plan işlecidir); `scripts/install_fastembed_model.py` HF denemeleri tükenince dosya başına aynaya döner; `pdfchat_translate.paket_indir` birincil argos-net düşerse aynadan kurar. 2026-11-09 ölçümü bu tasarımı dayatır: 235 MB'lık ONNX sandbox çıkışında tam 220 MiB'de kesildi ve Drive'ın geçici kotası ardışık istekleri kısıtladı — Range (206) ve kaynak sırası olmadan büyük dosya indirilemezdi. Ayna yalnız **yedek** kaynaktır: Drive'da herkese açık dosyanın günlük indirme kotası olduğundan uygulama daima önce birincili dener. 13 ayna dosyası (4 Argos paketi, 5 FastEmbed dosyası, spaCy wheel, tiktoken blob, 2 NLTK zip) yüklenmeden önce kaynaktan SHA-256 pinleriyle doğrulanmıştır; `tests/test_ikinci_kaynaklar.py` pin eşliğini, fallback sırasını, HTML atlamasını ve Range resume'u çapraz denetler. Sohbet yolu aynı zinciri kullanır: onaylanan eksik paketler `_start_local_translation_worker(indirilecek=…)` içinde çeviriden ÖNCE iner (2026-11-09 bug düzeltmesi — onay alınıp indirme atlanıyordu). Aynı koşumun iki pürüzü de giderildi: (1) çeviri işçilerinin `run()` finally'si `finish()`'in salımıyla çakışıp `release unlocked lock` günlüklüyordu — `send` kilidinin tek sahibi `finish()`; işçi yalnız `after()` zamanlaması başarısızsa (uygulama kapanıyor) salım yapar. (2) İmajda ctranslate2/sentencepiece eksik/bozuksa hata ilk çeviri isteğine kadar gizli kalıyordu — Dockerfile pip katmanına `python -c "import ctranslate2, sentencepiece"` duman-kapısı eklendi (eksik kurulum derlemeyi düşürür), AppImage self-test import zinciri bu ikisini de içerir ve motor hata mesajı gerçek ImportError detayını + imaj/AppImage yeniden üretim ipucunu gösterir. Aynı kullanıcı koşumunda ikinci sohbet-yolu bug'ı da giderildi: numaralı-sayfa çevirisi (`7. sayfayı ingilizceye çevir`) `self.extract_specific_page` çağrısında çöküyordu — metod yalnız `ChatEngine`'de olduğu için App'ten erişim tkinter `tkapp`'a düşüyordu; sayfa çekimi artık modül düzeyi `_sayfa_metni_cek`'te, ChatEngine metodu oraya delege olur.

## fitz deprecation uyarısı tek noktadan kapatıldı

Her açılışta bir kez görünen `warning: The `fitz` API is deprecated… Use `import pymupdf` instead.` mesajı, PyMuPDF 1.24'ün ad değişikliğinden gelir: kod tabanındaki 90+ `import fitz` çağrısı eski takma adı kullanır ve her Python process'i (açılış, self-test, her test süreci) bu uyarıyı bir kez basar. İşlevsel etkisi yoktur; yalnız gürültüdür. 94 noktayı tek tek değiştirmek yerine `src/pdfchat_fitz_compat.py` katmanı, fitz kullanan ilk import'tan ÖNCE `sys.modules['fitz']` doğrudan `pymupdf` modülüne bağlar: uyarı hiç oluşmaz, tüm `fitz.*` çağrıları aynı modüle gider (istisna sınıfları dahil kimlik aynıdır). Katman `pdf_chat_app_v44.py` (günlük satırı: "fitz uyum katmanı: fitz → pymupdf bağlandı"), `pdfchat_pdf_html.py` ve test `conftest.py` başında çağrılır; AppImage derleme self-test'i de zincirin en başında uygular (`--self-test` → `import pdfchat_fitz_compat; pdfchat_fitz_compat.uygula(); import …, fitz, …` — 2026-11-09: derleme loglarında uyarı hâlâ görünüyordu çünkü self-test ham `import fitz` ile başlıyordu); pymupdf bulunamazsa no-op'tur. `tests/test_fitz_compat.py` bağlamayı, istisna kimliği eşliğini ve subprocess'ta uyarının gerçekten bastığını sınar.

## "Sayfa N metnini yaz" tam sayfa aktarımıdır, arama değil

`sayfa 55 metnini yaz/göster/ver/kopyala` ve `sayfa 55-57 metnini yaz` ifadeleri artık `parse_local_action` tarafından yakalanır ve sayfanın **birebir metnini** yerelde aktarır (BM25'e düşmez). 2026-11-09 bildirimi: bu doğal ifadeler tanınmıyor, çevrimdışı ekstraktif yanıt tüm belgede arama yapıp başka sayfalardan cümleler seçiyordu. Aynı koşumda çeviri yönü şeffaflığı da giderildi: sayfa metni hedef dildeyse (ör. Türkçe sayfaya "türkçeye çevir") artık sessiz aynen-döndürme yerine "Sayfa N metni zaten hedef dilde görünüyor (tr→tr); çeviri yapılmadı" bilgisi verilir. Çeviri paketleri ilk indirmeden sonra `data/system/translate/<cift>/` altında kalıcıdır: preloader bunları "Çeviri paketleri (Argos): yüklü (tr_en)" olarak gösterir, yeniden başlatmada ve data klasörü taşındığında yeniden indirilmez.

## Çevrimdışı mini anlama motoru (Zeyrek + spaCy, v1 tam zincir)

`src/pdfchat_yerel_anlam.py`: soru-tipi (tanım/kişi/zaman/yer/miktar/neden/yöntem/liste/özet) + slot çıkarma (tarih/yıl/yüzde/sayı/tırnaklı) + Zeyrek kökleriyle hizalama. `build_offline_answer` artık ÖNCE bu motoru dener (yalnız soru-imzalı sorgularda; tek-terim aramalar eski sayfa-dengeli seçkide kalır), hizalama boşsa klasik yola döner — davranış değişmez, akıllanır. Ölçümler (2026-11-09): Zeyrek ~4 ms/kelime (yalnız sorgu için, önbellekli; belge cümleleri ucuz önek-eşleşmesiyle puanlanır), spaCy `xx_sent_ud_sm` yalnız `senter` verir ve kısaltmada hata yapar (`Dr.`i böler) → kısaltma noktaları bölmeden önce silinip sonra geri eklenir (yabancı maske karakteri senter'da sınır sanılıyordu). Zeyrek/spaCy yoksa ek-soyma/regex yedeğiyle çalışır; ağ erişimi ve indirme yoktur. Sınır: seçki üretmez — "teknik iyi, edebi değil"; üretken anlama için GGUF yolu (isteğe bağlı) aynen durur. `tests/test_yerel_anlam.py` 17 testle matris+hizalama+entegrasyonu pinler.

## "Sayfa N metnini <dil> yaz" çeviri isteğidir

`sayfa 55 metnini ingilizce yaz` biçimi (çeviri fiili olmadan dil adı + yazım fiili) `_parse_translation_request`'te çözümlenir ve çeviri akışına gider (anahtarsızda yerel Argos motora — tr_en paketi zaten kuruluysa indirme yok). 2026-11-09 bildirimi: bu ifade tanınmıyor, API anahtarı yoksa ekstraktif BM25 seçkisine düşüyordu. Desen dar fullmatch ile sınırlandırılır: `sayfa 5'teki ingilizce kelimeleri yaz` gibi arama-benzeri istekler çeviri sanılmaz; dilsiz `sayfa 55 metnini yaz` ise tam-sayfa yerel aktarımda kalır. Türkçe İ bileşik noktası (`İngilizce`.lower()) her iki çözümleyicide de düzeltilir.

**Çeviri paketi onayı — data klasörü tek doğruluktur (2026-11-09 kullanıcı kararı):** `sayfa 55 metnini ingilizce yaz` yazınca uygulama dil paketi için **sorgu penceresi açmaz, önce diske bakar**: paket `data/system/translate/<cift>/` altında `model/model.bin` + `sentencepiece.model` ile kuruluysa çeviri doğrudan başlar, ağa çıkılmaz. Docker yolunda bu klasör baştan doldurulur: `./pdf-chat.sh --run` ve `--models`, GUI açılmadan **önce** uygulama imajı içinde `scripts/install_translate_paketleri.py`'yi çalıştırır; **varsayılan üç pinli paket** (tr_en, en_tr, it_en) birincil kaynak + Drive aynası zinciriyle SHA-256 doğrulamalı iner ve **host tarafındaki `data/system/translate/` altına kaydedilir**. Varsayılan küme it→tr köprüsünü içerir: Argos'ta doğrudan it_tr paketi yoktur (endekste Türkçe yalnız en↔tr), it→tr çevirisi it_en + en_tr pivotuyla çalışır; bu yüzden it_en gereklidir. en_it (yalnız en→it için) 2026-11-09 kullanıcı kararıyla varsayılan küme dışındadır: o yönde ilk istekte uygulama tek onay penceresiyle indirir veya betiğe `en_it` argümanı verilerek kurulur. Kurulu paket atlanır (ağ kullanılmaz), bozuk eski kuruluş sağlam paketle onarılır (doğrulama staging'de yapılır; hedefteki kırıntı sağlam indirmeyi reddettirmez), indirme düşerse adım ölümcül değildir: GUI yine açılır ve eksik pakette uygulama eski politikasıyla **tek kez** "İndirilsin mi?" sorar (otomatik indirme yok). AppImage kullanıcıları da aynı kuraldan yararlanır: Docker tarafında dolan `data/system/translate` klasörünü `~/.local/share/pdf-chat/data/system/translate` altına kopyalayan kullanıcı hiçbir zaman sorgu penceresi görmez. GUI akışı üç yeni uç-uç testle sabitlenmiştir: paket varken onay/indirme çağrılmaz, paket yokken tam olarak bir kez sorulur ve reddedilirse indirme+çeviri başlamaz, onayda tek çift indirilip çeviri aynı istekte tamamlanır.

**Serbest cümle çevirisi (2026-11-09):** Sohbete yazılan tek cümlenin çevirisi artık belgeye bakmadan yapılır. Biçimler: `"The experiment was completed in March 2019." türkçeye çevir`, `The result is clear. türkçesini yaz`, `ingilizce cümleyi türkçeye çevir: The test passed.` Bu istekler önceden sayfa-çeviri çözümleyicisine veya çevrimdışı ekstraktif seçkiye düşüyordu; kullanıcı "yanıtta yine Türkçe cümleler" görüyordu. Şimdi çözümleyici (`_parse_serbest_ceviri_istegi`) sayfa çözümleyicilerinden ÖNCE çalışır, cümle verilmemişse ("verilen ingilizce cümleyi türkçeye çevir") ekstraktif yanıta düşmek yerine cümlenin nasıl yazılacağını söyler. Kaynak dili metinden tanır; paket durumu diskten bakılır (paket varsa onaysız, yoksa tek onay — yukarıdaki kural), sonuç `◉ Çeviri (yerel motor, en→tr):` başlığıyla sohbete düşer; bu istekler PDF gerektirmez.

## "Belgeyi çevir" — tüm belgenin yerel çevirisi

`belgeyi türkçeye çevir` / `belgeyi ingilizceye çevir` / `tüm belgeyi çevir` (2026-11-09, ask_user B seçimi): belgenin tamamı **arka planda** yerel Argos motoruyla sayfa sayfa çevrilir; ilerleme durum çubuğunda görünür ("Belge çeviriliyor: sayfa 5/61..."), sayfalar arasında **`belge çevirisini iptal et`** yazılarak durdurulabilir (kısmi çıktı kaydedilir). Çıktı, **iki sütunlu (Özgün | Çeviri)** bağımsız bir HTML sayfasıdır: `data/user/belge_cevirileri/` altına yazılır (taşınabilir veri kuralı), üstünde sohbet HTML'indekilerle aynı arama çubuğu vardır ve **uygulama içi pencerede** otomatik açılır — sistem tarayıcısı gerektirmez (Docker/AppImage içinde de çalışır); penceredeki **"☰ Tarayıcıda aç (HTML)"** düğmesi yedek yoldur, penceredeki **Bul** çubuğu tüm eşleşmeleri sayacıyla vurgular. Kaynak dili ilk sayfadan tanır; belge zaten hedef dildeyse çevirilmez; eksik pakette tek onay penceresi açılır (paket data klasöründeyse sormaz — mevcut kural). Sayfa numaralı istekler (`sayfa 3'ü çevir`) ve parça istekleri (`tabloya çevir`) bu yola düşmez; onlar mevcut sayfa/serbest yollarla çalışır. İşçi parçacığı Tk'ye dokunmaz: ilerleme ve sonuç bir kuyruktan ana iş parçacığındaki pompa ile tüketilir (koşum bulgusu: işçiden `after` çağrısı ana döngü yokken "main thread is not in main loop" üretir).

**Senkron iki dilli görünüm (2026-11-09, aday 7):** belge çevirisi çıktısında her sayfa satırı `id="sayfa-N"` çapasıyla işaretlidir; başlığın altındaki çip şeridi ve her satırdaki sayfa numarası JS'siz `<a href="#sayfa-N">` bağlantısıyla doğrudan o sayfaya atlar — JavaScript gerektirmediği için hem uygulama içi tkinterweb penceresinde hem tarayıcıda çalışır. 150 sayfaya kadar her sayfanın tek çipi vardır; daha uzun belgelerde çipler 10'lu gruplara ("41–50") küçülür ki şerit tek satırda kalsın. Özgün ve çeviri sütunları tablo satırı başına hizalıdır; sayfalar birlikte kayar. Testler: `tests/test_belge_ceviri.py` (9 test — çapalar, çip şeridi, 150+ sayfa grup çipleri, uçtan uca onay→pencere).

## Çeviri terim sözlüğü (2026-11-09, aday 8)

Kullanıcı çeviri kararları artık kalıcı bir sözlükte: sohbetten **`terim ekle: Gestell = konumlandırma`** (eşittir zorunlu; `terim: X = Y` ve `terim ekle X = Y` biçimleri de çalışır), **`terimlerim` / `terimleri göster`**, **`terim sil: X`**, **`terimleri temizle`** (tek onay). Sözlük `data/user/terimler.json` altında saklanır (`src/pdfchat_terimler.py`; ☁ Yedek kapsamı, terim/karşılık ≤60 karakter, en fazla 500 kayıt — fazlasında en eski silinir; yazım atomik, bozuk dosya boş sayılır). Kayıt sohbette "✓ Terim kaydedildi: X = Y (sözlükte N terim…)" ile onaylanır; liste orijinal yazımıyla gösterilir.

Sözlük **üç yerel çeviri yolunun çıktısına uygulanır**: belge çevirisi (iki sütunlu HTML), not çevirisi ve seç-çevir penceresi. Kural iki koşulludur ve yanlış pozitifi önler: terim **kaynak metinde** de geçmeli ve çeviri çıktısında (yerel motor onu çoğunlukla çevirmeden kopyaladığı için) sözcük sınırıyla geçmeli — o zaman çıktıdaki geçişler kullanıcının karşılığıyla değiştirilir. Eşleme Türkçe büyük/küçük harf duyarsızdır (İ/i, I/ı; noktasız-I'lı "KITAP" kasıtlı olarak "kitap" ile eşleşmez). Belge/not çevirisi özeti kaç terim değiştiğini bildirir ("Sözlük: N terim uygulandı"); kaynak sütun hiç değişmez. Sınırlar: motor terimi hedef dile özgün biçimde çevirmişse çıktıda terim geçmez ve değişiklik yapılmaz. Testler: `tests/test_terimler.py` (5 test — CRUD/limit/bozuk-JSON, uygulama koşulları, çözümleyici envanteri 6E+6G+5S pozitif / 27 negatif, sohbet komutları, belge çevirisi uçtan uca).

## Tıklanabilir kaynak sayfaları (sohbet → görüntüleyici geçişi)

Yanıtların altındaki `▤ Aday sayfa:` satırı 2026-11-09'a kadar düz yazıydı; kullanıcı sayfa numarasını okuyup görüntüleyicide elle "Git" diyordu. Artık her kaynak **`S.3` biçiminde bir düğmedir** (hem canlı mesaj hem oturum-yükleme render yolunda): tıklandığında görüntüleyicide `Sayfa 3 / N` başlığı bulunup seçilir, pencere öne getirilir ve durum çubuğu "✓ Kaynak sayfa 3 görüntüleyicide açıldı" der. Görüntüleyici kapalıysa etkin PDF ile **otomatik açılır** ve HTML yüklenene kadar kısa aralıklarla denenir (toplam ~4,5 sn; bulunamazsa hata bildirilir); sayfa numarası toplam sayfayı aşıyorsa arama hiç başlamaz. Atama tamamen yereldir (`find_text`), sayfa sayısı `_last_html_page_count` ile doğrulanır; görüntüleyici penceresi kapanınca referanslar `<Destroy>` ile temizlenir, bir sonraki tık yeniden açar. Geçmiş "Göster" penceresindeki sayfa bilgileri bilgilendirmeye yönelik kalır; gerçek geçiş sohbet balonlarındadır.

## Sistem sağlığı paneli — tek tabloda bileşen durumları + "Onar"

`sistem sağlığını göster` / `sistem sağlığı` / `sistem durumunu göster` / `sağlık paneli` (2026-11-09 C): **PDF gerekmeden** çalışan bir uygulama içi pencere açar (Docker/AppImage dahil; tarayıcı yoktur) ve tüm bileşenleri **tek tabloda** listeler: Data klasörü, PDF motoru (PyMuPDF), Çeviri paketleri (Argos), NLTK verileri, SpaCy modeli, FastEmbed ONNX, tiktoken blob, GGUF modeli, OCR (Tesseract), Groq API anahtarı, Sürükle-bırak (tkdnd). Durum sütunu ✓/⚠/✗ ile renklidir; ayrıntı sütunu somut yol/sürüm/eksik listesi verir (API anahtarının kendisi ASLA gösterilmez). Onarılabilen bileşenlerde (data klasörü, çeviri paketleri, NLTK, SpaCy, FastEmbed, tiktoken) satırda **"Onar" düğmesi** vardır: tıklamak açık onaydır — onarım iş parçacığında çalışır, ilerleme pencerenin alt çubuğunda görünür, bitince tablo **kendiliğinden yeniden denetlenir** ("✓ Onarım tamamlandı; tablo yenilendi" / hata ise "✗ Onarım başarısız: …"); onarım sürerken tüm düğmeler kilitlenir. Penceredeki **"↻ Yenile"** her an taze denetim yapar. Denetim **tamamen disktir**: ağa çıkmaz, indirme yapmaz, oturum açmaz — eksik bileşen yalnız bildirilir; indirmeli onarımlar mevcut pinli zincirleri (birincil kaynak + Drive aynası, SHA-256) yeniden kullanır, yeni URL yazılmaz. Çeviri satırı kullanıcı kararıyla **varsayılan üçlüyü** (tr_en, en_tr, it_en) denetler; katalogdaki en_it rapora girmez. Onarım sürerken pencere kapanırsa kilit kalıcı olmaz (`<Destroy>` serbest bırakır; iş parçacığı kendi sonlanır). Ayrıntılar `pdfchat_saglik.py`'dedir; sohbet yanıtı: "✓ Sistem sağlığı penceresi açıldı…".

## Pencereye belge sürükle-bırak

Dosya yöneticisinden bir veya birden çok belge **uygulama penceresinin herhangi bir yerine sürüklenip bırakılabilir** (2026-11-09 D): bırakılan dosyalar iletişim kutusuyla **aynı doğrulama+yükleme yolundan** (`_dosyalari_yuklemeye_basla` → `_load_documents_sequential`) geçer; uzantı filtresi uygulamanın kendi iletişim kutusu listesinden türetilir (PDF, DOCX, EPUB, ODT, RTF, TXT, MD, HTML… — `*.*` asla kabul listesine çevrilmez), desteklenmeyenler durum çubuğunda adıyla bildirilir ("⚠ Desteklenmeyen dosya: …"), yüklenenler "⇓ N dosya yükleniyor…" ile. tkinterdnd2 **isteğe bağlıdır** (requirements.txt'te ama kodda korunaklı): paket/tkdnd ikilisi yoksa uygulama aynen açılır, yalnız özellik kapalı kalır — açılış ASLA engellenmez (bağımlılık riski = 0); durum sağlık panelindeki "Sürükle-bırak (tkdnd)" satırında görünür. **Docker imajı** libtkdnd ikilisinin X bağımlılıkları için `libxcursor1` + `libxfixes3` kurar (wheel'in libtkdnd2.10.3.so'su NEEDED: Xcursor, Xfixes, Xrender, X11, xcb; glibc ≤ 2.4 — bookworm yeter); eksiklikte `_surukle_birak_etkinlestir` kök nedeni (dlopen iletisi) günlüğe yazar; `pdf-chat.sh` ise Dockerfile+requirements içerik hash'ini imaj label'ına (`org.pdfchat.content-hash`) işler — içerik değişince (veya eski imaj etiketsizse) imaj kendiliğinden yeniden derlenir (2026-11-09: tarama importlanabilir paketi görüp apt katmanı eksiğini göremediği için libXcursor düzeltmesi ilk koşumda uygulanmamıştı, label karşılaştırması bu boşluğu kapatır) — ve tkinterdnd2'yi import taramasında ayrıca denetler. Teknik: tkdnd `_require` ile mevcut Tk yorumlayıcısına yüklenir; kök `Tk` BaseWidget olmadığından köprü metotlar örnek düzeyinde `DnDWrapper`'dan eklenir; kayıt **yalnız köke** yapılır — tkd'nin `generic::FindWindowWithCommonTypes` işlevi fare altındaki widget'tan üst düzeye dek ebeveyn yürüyüşü yapar (SF Bug #30), böylece sonradan eklenen sohbet baloncukları dahil tüm pencere tek kayıtla hedef olur ve olay bindtags üzerinden kök `<<Drop>>` bağına düşer. 229 widget'lık özyinelemeli kayıt denendi, gereksiz bellek yükü nedeniyle atıldı.

## Vurgulama ve notlar (2026-11-09 E)

Görüntüleyicide (⊕ Çevir yanındaki üç yeni düğme: **✎ Not ekle / ▣ Notlarım / ◆ Vurgula**) seçilen metin sarı vurgulanır ve isteğe bağlı notla kaydedilir; "◆ Vurgula" yalnız vurgu alır, not boş bırakılabilir. Notlar `data/user/notlar/<belge-adı>.json` altında belge+sayfa bağlı tutulur (kayıt: 8 haneli id, sayfa ≥ 1, metin/not ≤ 500 karakter, renk #FFE066, zaman damgası; yazım tmp+`os.replace` ile atomiktir) — **data klasörü kopyalanınca notlar da taşınır** (taşınabilir veri kuralı). Sohbet komutları: `notlarımı göster` (aktif belge), `3. sayfadaki notlarım` (sayfa süzgeci), `tüm notlarım` (tüm belgeler), `not ekle: <metin>` (aktif belgenin son görüntülenen sayfasına), `notlarımı temizle` (belge başına tek onayla), `notlarımı <dil>e çevir` (çevrimdışı yerel motor; tr/en/it paketleri tek onayla indirilir, çıktı notlar klasörüne `notlar-<belge>-<kaynak>-<hedef>.html` olarak yazılıp çeviri penceresinde açılır). Vurgular tkinterweb `find_text`'in **birleşik deseni**yle yeniden kurulur; kullanıcı kendi aramasını yaptığında desen not parçacıklarını da kapsar, böylece arama **not vurgularını silmez**. Çözümleyiciler kelime çekimini tanır (notu/notum/notumu/notları/notlarım/notlarınızı…) ve "noter/nota/anahtar kelimeleri çıkar" gibi yanlış pozitifleri reddeder. Testler: `tests/test_notlar.py` (depo, vurgu deseni, çözümleyiciler, sohbet yolları, çeviri uçtan uca, görüntüleyici vurgulama).

## Yedekleme / geri yükleme (2026-11-09)

Kenar çubuğundaki **☁ Yedek** düğmesi (veya sohbetten `yedek oluştur` / `yedekle` / `geri yükle`) **☁ Yedek Oluştur… / ⇱ Geri Yükle…** pencerisini açar. Yedek kapsamı `data/user`'ın tamamıdır (notlar, sohbet oturumları, belge kopyaları, belge çevirileri; modeller/çeviri paketleri kapsam dışıdır — onlar `data/system`'dedir ve yeniden indirilebilir). Arşiv yapısı (`src/pdfchat_yedek.py`): tüm dosyalar `user/` önekiyle + kökte `pdf-chat-yedek-manifest.json` (sürüm/zaman/dosya sayısı); yazım `.tmp` + `os.replace` ile atomiktir ve `.son-yedek.json` işaret dosyası yedeklemeye girmez. Geri yükleme manifestsiz arşivi reddeder (yanlış dosya koruması), `../` veya veri klasörü dışına çıkan girdileri ATALAR (yol güvenliği), mevcut aynı adlı dosyaların üzerine TEK onayla yazar ve fazlalık dosyalara dokunmaz; sonrasında not vurguları yenilenir, oturumlar için yeniden başlatma önerilir. Panel her yedekten sonra "N dosya · X MB · son yedek" özetini günceller. Testler: `tests/test_yedek.py` (modül: oluştur/bilgi/geri-yükle/üzerine-yazma + manifestsiz red + yol kaçışı + işaret dosyası; çözümleyici envanteri; panel uçtan uca + onay-hayır + geçersiz dosya + sohbet komutu).

## #1 kalanı: pompa-ailesi + UINotifier (2026-11-11, aday 40)

after-migration'ın bilinçli-bırakılan parçası tamamlandı:
- Pompa-ailesi 6 ilk-planlama sitesi (_start_document_summary/ocr_index/
  ocr_index_question: after(75); ocr_question/two_pdf_comparison/local_action:
  after(50)) iscten_after'a geçti — 'sadece ana thread'inden çağrılır' varsayımı
  dayanaksızdı (yorum güncellendi). finish-içi 6 yeniden-planlama BİLİNÇLİ
  doğal self.after kaldı: finish ana-thread POMPASI'dır (kuyruğu main'de
  boşaltır, kendini main'de yeniden planlar); worker yalnız results.put yapar.
- UINotifier.notify: UIExceptionHandler.safe_after'ın app.after'ı DOĞRUDAN
  (kanıt: 'return app.after(delay_ms, wrapper)') — ExceptionManager işçi-
  parçacığından notify çağırdığında (thread-excepthook yolu) çapraz-thread Tk
  riski. iscten_after(cls._app, 0, safe_callback(lambda ...)) — hata-sağlamlığı
  korunur. Fonksiyonel pin: sahte-app ile plan→callback→status zinciri.
Pinler: 3×'iscten_after(self, 75, finish)' + 3×'(50)' + pompa-koruma sayıları
(1+2+3 doğal after). Ders (tekrar): eklenen test dosyasına yeni import gerekli
— F821 kapı yakaladı. 36P/1S; gate yeşil. #1 BÖYLECE TAMAMLANDI.

## #1 after-migration (2026-11-11, aday 39)

Dış-rapor #1'in sistematik düzeltmesi tamamlandı: işçi-parçacığında UI'a
dokunan 26 self.after sitesi iscten_after köprüsüne geçirildi (aday-21
mekanizması: ana-thread'de doğrudan after, işçide kuyruk+pompa) —
_convert_file_to_pdf_background ×6, boyut/uyarı/OCR boru hattı ×10
(_check_document/pdf_size/pdf_pages_or_warn, _warn_if_scanned_pdf,
_try_ocr_fallback; _process_single_pdf işçisinden çağrılıyor), _on_retry ×1
(API on_retry callback'i), _autosave_async ×1, çeviri-işçisi run gövdeleri
×5, görüntüleyici çeviri ×2 (_ilerle_async + run_wrap), _load_all_pdfs_restore
×1 (3 yerde thread-target). Yöntem: AST-envanter (93 site → iç-en-def
ayrımı) + çağıran-kanıtı (thread-target/on_retry/işçi-gövdesi) + satır-
numaralı ters-sıralı doğrulamalı düzenleme. Bilinçli DOKUNULMAYANLAR:
finish iç-def'leri (karışık-yollu: after-ile-ana + işçiden-doğrudan — ayrı
oturum), ana-thread UI fonksiyonları (ScrollableChatFrame, zamanlayıcılar),
_release_normal_worker (kendisi ana-thread'de planlanıyor). AST-pinleri:
migrasyonlu 14 fonksiyonda doğrudan self.after = 0 + beklenen iscten_after
adetleri + ana-thread fonksiyonları dokunulmadı-pinleri. 21P+koşumlar; gate
yeşil. UINotifier.notify ayrı oturum (ExceptionManager zinciri).

## URL-indirme güvenliği + B1 rehberi (2026-11-11, aday 38)

İkinci-rapor #4 (GERÇEK) uygulandı — _open_url_dialog'ın do_load'u yeniden
yazıldı: (1) indirme ANA THREAD'DEN işçiye taşındı (thread_tracker,
name='url_indirici'; UI 30 sn donmuyordu) — UI dokunuşları iscten_after
köprüsünden (aday-21 mekanizması); (2) gövde BAYT-SAYAÇLI sınır
(CONFIG.MAX_PDF_SIZE_MB×2²⁰=200 MB; content-length başlığı yoksa bile
sınırlıydı-eski); (3) content-type denetimi: 'pdf' içermeli YA DA URL yolu
.pdf bitmeli (octet-stream sunucularına tolerans; html sayfa-indirme
reddedilir) — _url_indirme_hedefi() saf modül-fonksiyonu (urlparse ile:
host'u ad sanan Path hatası test-yakalı düzeltildi; dosya-adı
sanitize'lı); (4) üzerine-yazma YOK: temp-file + App._copy_file_to_user_dir
(hash-uzun-ad + O_EXCL, mevcut çözüm) — eskiden data/pdf/<ad> sessiz
eziliyordu; buton başarısızlıkta yeniden-aktifleşir, temp-file
hata-temizliği. B1 swap kurulum rehberi yazıldı (dogrulama/b1-swap-
kurulumu.md; OOM+OCR-flake kökü; kabul ölçütleri zincir-6'ya bağlı).
7 yeni pin; 24P (url+oturum+core); gate yeşil.

## İkinci-rapor gerçekleri yamalandı (2026-11-11, aday 37)

Doğrulaması kesin-gerçek çıkan dört bulgu uygulandı:
- #2+#3 oturum-anahtarı: _session_key() normalizatörü (idempotent) eklendi;
  save/load/load_all/delete/purge (6 site) tek yardımcıya bağlandı —
  tarayıcı-Yükle ham id ile artık geçmişi BULUR; purge 'aktif oturumu koru'
  sözünü GERÇEKTEN tutar (k != _session_key(base)). Yuvarlama-seferi
  pin-testleri kullanıcı etkisini birebir pinler (eskiden None dönen yol).
- #5 sayfa-regex: karakter sınıfındaki 'tove' harfleri kaldırıldı (yalnız
  çizgi/tire + bosluklu 'ile|to' aralık); 've' bağlacı iki AYRI sayfa olarak
  eklendi (raporun düzeltmesi '3'ü kaybediyordu; '3 ve 5 sayfa' → [3,5],
  eskiden [3,4,5]).
- #13 join_all: tek son-tarihi (time.monotonic deadline) — kapanış beklemesi
  iş-parçacığı sayısıyla çarpılmaz (2 asılı thread + 0.5 sn → ~0.5 sn,
  eskiden ≥1.0 sn; zaman-pini).
Kalan: #4 URL-indirme (refactor — ayrı karar), #1 after-migration (orta-scope).
[bitti: bu dosyanın sonraki bölümleri aday-36 sonrası A/#1 after-migration ve URL işlerini kapatır]
7 yeni pin; 25P (oturum+core+message_pair); gate yeşil.

## Bellek paketi aday-36 (2026-11-11, onaylı 1+2+3)

Onaylanan üç düşük-riskli yama uygulandı; davranış-görünümü değişmez:
(1) Render önbelleği: sınıf-düzeyi sayı-sınırlı dict (30 giriş, base64,
kapanışta taşınıyor) → PdfVisualViewer örneğinde 64 MB BaytLRU
(modül-düzeyi, OrderedDict LRU; bayt-bütçesi aşımında en eski kullanılmayan
düşer; tek bütçe-aşan giriş kendini tutar — test-yakalı düzeltme);
_on_close temizler. (2) RepetitionDetector _text_buffer: +=token tüm yanıtı
biriktiriyordu (O(n²)); tüketicilerin TAMAMI kuyruk okur ([-200:]/[-300:])
→ tampon son 300 kr ile sınırli; tespit davranışı birebir (pin'li).
(3) Ölü WidgetPool TAM KALDIRILDI: get() ve return_widget() hiç çağrılmıyor
ve havuz hep boştu; sınıf+örnek+_periodic_cleanup mekanizması (zamanlayıcı,
iptal, CONFIG sabitleri) sıfır artık-referansla silindi. SAPMA: §10 kirli-
PDF kaydı BU TURDA İPTAL — kopya sığ (referans-kopyası, ucuz), gerçek maliyet
serileştirmede; ✎-düzenle yerinde-mutasyonu kirli-izlemeyi veri-kayıp riskli
yapıyor → ayrı oturumda tasarlanacak. Pin-testleri: test_bellek_aday36 ×8
(LRU eviction/yenilik/tek-giriş, RD sınır+tespit+negatif, kaynak-pinleri).
26P (bellek+core+message_pair); gate yeşil.

## Üçüncü dış-rapor doğrulaması: bellek-analizi (2026-11-11, aday 35)

Bellek-optimizasyonu raporu kod-kanıtıyla test edildi; genel kalite YÜKSEK.
GERÇEK: _unload_semantic_model+idle-config, GGUF opt-in+n_batch 512, metnin
4 kopyası, _pages her-erişimde-birleştirir, _corpus_tokens liste-içi-liste,
normed ikinci-kopya (1544/9983), FAISS IndexFlatIP opsiyonel (1545),
_serialize_index np.array-copy (1417), _render_cache sınıf-düzeyi+base64+30
giriş+kapanış-temizliği-yok (merged 8023-26 — rapordan da kötü: sınıf-düzeyi),
widget_pool.get çağrılır return_widget ASLA (havuz hep boş), VIRTUAL_SCROLL_
PAGE=30, RepetitionDetector +=token O(n²) (5365), tr_lower lru(4096) sınırsız
anahtar, zeyrek formatter.format (7413), DocumentElement pydantic (merged
6562-6649), _prepare_save_data tüm-geçmiş-kopyası (20460). SAHTE: streaming-
widgets-temizliği-yok (TEKRAR sahte; remove 19154), UTF-8-bytes önerisi
Türkçe'de kazanç-yoksuz. Önce-ölç (§1/§12) B4 önerisiyle birebir. Uygulama-
sırası önerildi (render-cache LRU + kirli-kayıt + deque-tampon önce; süreç-
izolasyonu ve yapısal span-depo ayrı oturum). Yama yok — onay bekliyor.
Detay: dogrulama/bellek-raporu-dogrulamasi-20261111.md.

## İkinci dış-rapor doğrulaması (2026-11-11, aday 34)

13 maddelik dış inceleme kod-kanıtıyla doğrulandı (yama yok). Kesin-gerçek:
#2 session anahtar asimetrisi (yazıcı 'session_' önekli YAZAR, üç okuyucu HAM
id ile arar → tarayıcı-Yükle per-PDF geçmişi bulamaz), #3 purge aktif oturumu
da siliyor (startswith ham-base eşleşmez), #4 URL indirme ana-thread +
bayt-sayacı-yok + üzerine-yazma, #5 sayfa-regex 'tove' harfleri (merged:1438),
#13 join_all thread-başına timeout. Kısmen: #1/#6/#8/#9. SAHTE: #7 (module-
level importlar), #11 zip-slip (_gvenli_hedef tam korumalı), düşük-1/2.
#12 mtime-cache = aday-25 6b RET ile reddedilen tasarım. Örüntü: incelicinin
okuyabildiği dosyalar gerçek bulgular, sahip olmadığı dosyalar sahte üretmiş.
Detay: dogrulama/dis-rapor-dogrulamasi-20261111.md.

## OCR test-flake teşhisi + log-mesaj açma (2026-11-11, aday 33)

Kullanıcı zincir-5 faz-1'inde opsiyonel gerçek-OCR testi kırmızı
(test_optional_real_ocr_from_image_only_pdf; zincir-4'te yeşildi). Kod-kanıtı:
_try_ocr_fallback log'u yalnız type(exc).__name__ basıyordu; try-bloğunda
RuntimeError'un bilinen kaynağı pytesseract timeout=30
('Tesseract process timeout'). Koşum 645 sn idi (zincir-4: 468 sn) → sistem
o an belirgin yavaş; swap'sız makinede bellek-baskısı (bulgu-B) tesseract
alt-sürecini aşırdı — büyük olasılıkla aynı kök-neden. aday-31/32 diff'i OCR'a
dokunmaz. Yama (teşhis, davranış-yoksunu): OCR sayfa-hatası log'u artık
str(exc)'i de içerir (mesaj görünür → kesin kanıt). 53P (translate ×2 +
ocr_compare); gate yeşil. Beklenen: yeniden koşumda test ya YEŞİL (flake
doğrulandı) ya kırmızı-log 'Tesseract process timeout' gösterir (kanıtla
swap/B1 kararı).

## Serbest-çeviri yönlendirme deliği kapatıldı (2026-11-11, aday 32)

Kullanıcı vakası birebir kanıtlandı: 'ingilizce cümle buraya\" ingilizceye
çevir' → serbest-çözücü nesne-sözünü (cümle) metin içinde bırakınca
SON_DESEN kaçırıyor → yerel literal-yol (1,1,İngilizce) → BELGE/sayfa-1
çevirisi başlıyordu ('yanıtta cümle çevirisi yok' şikâyetinin kökü). F1
(onaylı kapsam): (1) yerel-yol iki red kuralı — çekimli fiil belge-nesnesi
olmadan sayfa-çevirisi olamaz; cümle-nesneli (cümle/bunu/şunu/onu) +
sayfasız + numarasız istekler sayfa-çevirisi değildir. (2) serbest-
çözücüye Zeyrek-kök biçimleri: kuyruk ('... bunu ingilizceye çevirir
misin') ve colon ('verilen cümleyi ... çevirmek istiyorum: <metin>');
yer-tutucu-metin içerik şartı, colon-formunda sayfa-numarası reddi.
(?P<ara>...)* sıfır-tekrar None tuzağı düzeltildi. Çekimli+nesnesiz
aday-31 pini F1 ile sıkılaştırıldı (AI-yolu). F2/F3 onaylanmadı — cümle-
içi rakam + literal 'çevir' ele-geçirmesi (deli-3) ve 'ingilizcesini yaz'
tetiği bilinçli açık. 36P (translation_request+translate); gate yeşil.

## Çevrimdışı sorguda Zeyrek kök-eşdeğerliği (2026-11-11, aday 31)

Kullanıcı isteği: 'ingilizce sonrası çevir/yaz kelime kökleri AYNI işlem' —
'ingilizceye çevir' ile 'sayfayı ingilizce yaz' iki FARKLI işleme düşüyordu
(literal \b(çevir|translate)\b kapısı çekimli fiilleri ve yaz-fiilini
kaçırıyordu; numarasız yaz-formu hiçbir çözücüye düşmüyordu). Yama:
_ceviri_fiili_koku() — son dil adından sonraki ≤6 token Zeyrek kökler
(_lemmatizer.get_stem; suffix-fallback'li); kök ∈ {çevir,yaz,tercüme,aktar}
ise üç sayfa-çeviri çözücüsü aynı işleme düşer. 'yaz' kökü NESNE-KORUMALI:
belge-artifact nesne-hâli (metnini/sayfayı/belgeyi/tamamını...) şart —
'ingilizce kelimeleri yaz' ve bare 'ingilizce yaz' çeviri SANILMAZ (mevcut
pinler korundu). İlk desen denemesi 'sayfa 5'teki' KONUM-sözünü nesne sandı
(regresyon: arama-isteği çeviriye düşüyordu) → nesne-hâl biçimlerine
sıkılaştırıldı, kanıtla düzeltildi. Dil adı yoksa get_stem çağrılmaz
(maliyet-sıfır; mock-pin'li). Yeni pin-testleri ×4 (eşdeğerlik, korumalar,
numaralı-çekimli, maliyet) — test_translation_request+translate 32P.

## Zincir-4 doğrulandı + çift-çizim ve bellek teşhisi (2026-11-10, aday 30)

Kullanıcı makinesinde aday-29 paketi TAM YEŞİL: ruff kapısı, faz-1 2348P/866S,
faz-2 Xvfb 3209P/6S (baseline+2 pin-testi), AppImage üretildi+duman OK,
--run'da 61 sayfalık PDF; sorgu-1 ollama 402→çevrimdışı ekstraktif yedek
doğru, sorgu-2 Groq finish_reason=stop. Aday-25→29 zinciri kapandı.

İki kullanıcı bulgusu KOD-KANITLI teşhis edildi (yama onay bekliyor):
(A) tema-değişimi tüm sohbet balonlarını palet için yeniden çiziyor
(v44 ~22918-22925, bilinçli; streaming-guard var) — bug değil; seçenek
A1 scroll-koru / A3 dokunma. (B) sorgu-anı OOM: semantic+BM25 build'leri
bilinçli paralel (v44 16112 docstring) ve sorguyla çakışıyor (log-saatleri);
pool sağlam, threads/batch env-kapısı mevcut; ölçüm eksik — seçenekler
B1 swap dosyası (7.7G RAM swap'sız) / B2 env-düşürme / B3 build-freni /
B4 ölçüm önce. Detay: dogrulama/aday-30-cift-cizim-ve-bellek-teshis.md.

## Paket-çıkarım doğrulaması + doğrulama rehberi (2026-11-10, aday 29)

aday-28 zip'i çıkarıldı ve iç tutarlılığı denetlendi: 246 dosya, tüm src
py_compile OK, *.sh 755, kök varlıkları yerinde. --test'in sandbox'ta
koşulamadığı kanıtlandı (docker komutu yok; root değil, 25G disk, 1G RAM) —
konteyner-içi faz-1/faz-2 doğrulaması kullanıcıda. Kullanıcının tek-geiş
doğrulaması için dogrulama/aday-25-28-dogrulama-rehberi.md yazıldı (teslim
ID/sha, beklenen çıktılar, 2 bilinçli davranış farkı, geri-dönüş, sandbox
sınırları). Kod değişikliği YOK.

## Test düzeneği sağlamlaştırma: cwd-bağımsızlık (2026-11-10, aday 28)

İki ayrı turda iş çıkaran cwd-kırılma sınıfı kökenden temizlendi:
test_ikinci_kaynaklar.py (11 göreli okuma: Dockerfile ×3, src/v44 ×4,
scripts/install_fastembed_model.py, scripts/appdir_builder.sh ×2,
pdf-chat.sh) ve test_yerel_anlam.py (1 okuma) REPO_KOK =
Path(__file__).resolve().parents[1] çapasına bağlandı — dosyalar artık her
iki cwd'den (repo kökü ve src/) birebir aynı sonucu verir: 54P/2S == 54P/2S.
tests/conftest.py zaten kök-çapalıydı (sys.path parents[1]), dokunulmadı.
tiktoken-offline testi dürüst atlamaya bağlandı: TIKTOKEN_CACHE_DIR
paketli önbelleğe işaretlemiyorsa skip (çıplak geliştirme ortamı); paketli
ortamda env uygulamadan geldiği için guard aynen geçerli. Ders: envanter
grep'i ilk görünen desene (src/, Dockerfile) değil, dosyadaki TÜM göreli
okumalara (scripts/, pdf-chat.sh) yapılmalı — ilk tarama 4 site kaçırdı,
src-cwd matris koşumu yakaladı.

## 22B kalan havuzu: B904/B905/B007 kapısı (2026-11-10, aday 27)

Ertelenen 22B kosmetik turu tamamlandı (UP-63 bilinçli kapsam dışı: saf
sözdizimi modernizasyonu, geniş diff/düşük değer). İlk-parti 48 site düzeltildi:
- B904 ×11: raise ... from e/from None — şifreli/bozuk PDF APIError'ları (from e),
  yerel-model RuntimeError (from e), RetryableAPIError (from None), kopya-hedef
  OSError (from None), üç OCR-hat guard-raise çifti (from None: iptal/bütünlük
  override'ı, özgün sayfa-hatası zincir-gürültüsü).
- B905 ×16 strict kararı: paralel-listeler (quiz, semantic-probe, table
  evidence, triage, full_summary, corpus-token/metaveri, local-actions
  tahsisatı, document_compare:600 üstte len-guard'lı) → strict=True;
  kasıtlı-kısaltma siteleri (belge-farkı satır-zip'i, ardışık-çift tarama,
  rakam-konum kıyası, pürüzlü tablo satırı, vnlp diff abs-terimli) →
  strict=False açıklamalı.
- B007 ×13: kullanılmayan döngü değişkenleri _önekli (idx, entries-unpack ×2,
  rank, count/offset ×2, number, kaynak, skor, entity_type).
- G004 ×23 yalnız merged_auxiliary'de → per-file tolerans (birleştirme dosyası).
ruff.toml kapısı genişletildi: select += B904,B905,B007,G004; merged/zeyrek/
tests toleransları aynı kurallara genişletildi. merged_auxiliary + zeyrek_combined
kod dokunulmadı (vendor/birleştirme dosyaları).

Koşumlar: 86P/35S (audit+quote+coverage), 233P/157S (document+local+table),
60P/8S (triage+extraction+full_summary), 50P/6S (core+standart+ocr_index),
53P+27P/1S (history+saglik+yerel_anlam src ve kök), gate 'All checks passed!'.
İki sandbox-artığı: yerel_anlam bir test kök-cwd ister (kökten 27P/1S);
tiktoken-offline testi sandbox'ta cache'siz kırmızı — düzenleme geri-al-kanıtı
ile bağımsızlığı gösterildi; kullanıcı makinesinde cache paketli (zincir-3 yeşil).

## #4 'sil' kararı + OCR-index taze incelemesi (2026-11-10, aday 26)

#4 kütüphaneci request_type 'SİL' dalıyla kapandı: build_librarian_prompt
artık request_type/context_needed alanlarını VE extract/translate/summarize/
search teklif satırını içermiyor (kod yalnız page-fetch yaptığı için prompt
modele yapmadığı işleri öneriyordu; merged_auxiliary'deki gerçek plan yapısı
zaten yalnız page_fetch). Ölü okuma satırı da kalktı. Pin-testleri: prompt
şekli (ölü ad yok) + request_type'sız TOML parse'ı
(test_standart_uyumu.py, 7P).

6c/1h eşdeğer arama: OCR-index hattının (ocr_index 676 + rank 192 +
page_windows 99 + search 139 satır) taze hedefli incelemesi — hash-pinli DB
adları, meta-şema doğrulaması, ro-URI açılış, commit-belirsizlik semantiği,
stat-sandviçi kimlik kontrolleri, finally'de flock-unlock, kısmi-silmede
'belirsiz olabilir' dürüst raporu — MUST-FIX bulunamadı; modül suitin en
sağlam bölgesi. Kayıp 6c/1h eşdeğerleri bu incelemeyle tükendi.

Koşumlar: 17P (standart+core), 103P/30S (ocr_index+compare+search+rank),
ruff gate 'All checks passed!'.

## aday-10 kalıntısı kararı + hijyen alt kümesi + ruff kapısı (2026-11-10, aday 25)

aday-10 kalıntısı 6b KOD KANITIYLA REDDEDİLDİ: OCR/kanıt akışlarındaki
ikinci identify_pdf (tam dosya SHA-256) performans israfı değil, bütünlük
garantisi — stat alanları os.utime ile geri yazılabilir (suitin kendi tekniği
bunu kanıtlar) ve test_ocr_compare:172-222 iptal-pin'i tam bu ikinci çağrıya
bağlı. Stat kıyası akışta zaten ara kontrol olarak var. 6c/1h tanımları
oturum özetlemesinde kayboldu; yeniden türetme için kullanıcının özgün
inceleme notu gerekli.

aday-22B güvenli alt kümesi işlendi (9 ölü src import: scope_text,
_QUIZ_SORU_SINIRI, merged tablo-adları ×4, time, STOP_STEMS, re, tempfile;
AynaHata fonksiyon-içi alias'ı; worker_start ölü ataması; exc yeniden-bağı
→ çıplak except; tests'te ölü import sys). F811×6 SAHTE ÇIKTI:
test_bm25_*'daki fallback_class import'u pytest fixture ad-uzayını besliyor
(noqa ile niyet belgelendi) — önceki "ölü stub" okuması düzeltildi.
request_type (9238) ve test_font (19968) bilinçli-bekleyen olarak
nokta-noqa'landı. YENİ: ruff.toml kapısı (E9,F,W605,B033,S324,S607;
merged/zeyrek/tests için belgeli per-file toleranslar) —
"python3 -m ruff check ." → All checks passed! Koşumlar: 116P (bm25×2 +
ikinci_kaynaklar, kökten), 35P (normal_answer_flow), 56P/27S
(ocr_compare+quiz+economic).

## Pompa zinciri yaşam-döngüsü (2026-11-10, aday 24)

Kullanıcının Xvfb fazında 136 kırmızı: test_normal_answer_flow'ta işçi API'yi
çağırıyordu (sent==[1]) ama yanıtlar UI'ya ulaşmıyordu (answers()==[]).
Kök neden: pompa zinciri yalnız main()'de başlatılıyordu; GUI testleri
App'i doğrudan kurup mainloop çalıştırdığından kuyruk hiç boşalmıyordu.
(aday-20/21 kırılımının son halkası; sandbox'ta GUI dosyası DISPLAY'siz
skip ettiği için iki tur görünmezdi.)

Düzeltme: pompayı App.__init__ başlatır (tek zincir; main()'deki ikinci
başlatma kaldırıldı — çift-drenaj/çift-mesaj riski); _ui_pompa_dongusu
drenaj hatasında zinciri sürdürür, yalnız yeniden-planlama TclError'ında
sona erer. Yapısal testler: pompa __init__'te başlar + main ikinci kez
başlatmaz (AST) + mini-olay-döngüsüyle işçi→kuyruk→drenaj uçtan uca
(test_inceleme_duzeltmeleri.py, toplam 17P). Sandbox'ta Xvfb kurulamadığı
(root değil) GUI dosyası burada koşulamadı — doğrulama kullanıcı zincirine
aittir.

## S607 pin uyumu (2026-11-10, aday 23)

Kullanıcının zincirinde tek kırmızı: test_ocr_compare argv pin'i
['tesseract', …] sabitine bakıyordu; aday-22'nin S607 düzeltmesi ilk
öğeyi shutil.which ile çözümlü tam yola (/usr/bin/tesseract) çevirmişti.
Testin asıl amacı (kabuk yasağı + argüman dizisi) ayrı satırlarda
pinlenmeye devam ettiğinden ilk-öğe pin'i Path(...).name == 'tesseract'
olarak gevşetildi. Koşum: test_ocr_compare + test_standart_uyumu 22P yeşil.

## Kod-standartları uyum denetimi + 4 düzeltme (2026-11-10, aday 22)

ruff 0.17.4 denetimi (E9,F,W605,B,S,LOG,G; rapor:
dogrulama/kod-standartlari-denetimi-20261110.md): doğruluk sınıfı temiz
(F821/F811/W605 = 0), must-fix yok; src'de 183 duyarlılık/kozmetik bulgunun
4'ü küçük düzeltme olarak işlendi: (F402) IntentTOMLParser.extract_field
döngü değişkeni dataclasses 'field' gölgesi → 'adim'; (B033)
TurkishNormalizer._STOP_STEMS'te çift "mi" silindi (23 ham → 22 tekil);
(S607) ocr_compare tesseract'ı shutil.which ile tam yoldan çalıştırır;
(S324) üç md5 önbellek-kimliği çağrısına usedforsecurity=False; kozmetik
v44 EOF-yeni-satır. Kalan havuz (31 zip-strict, 29 raise-from, 27 F401,
23 log-f-string, UP 63) bilinçli olarak ertelendi (aday-22B, davranış
değiştirebilecek otomatik fix'ler). Kabul-edilenler: pickle önbelleği,
retry-jitter random, assert guard'ları. Sabit test:
tests/test_standart_uyumu.py (5P: extract_field davranışı, küme sayımı,
which-pin, md5 niyet-pin, EOF). Koşumlar: 20P (standart+inceleme) ve 35P
(normal_answer_flow) yeşil.

## Köprü uyum düzeltmesi (2026-11-10, aday 21)

Kullanıcının tam zinciri aday-20'de 8 testi kırdı: (a) lifecycle/retrieval
testleri işçileri App'siz sahte Window'larla koşturur; _iscten_after metod
olarak App'e bağlanmıştı → AttributeError. (b) aday-10 saglik sabit-tanının
sahte run() sonucunda returncode yoktu. (c) FakeApp'te after yoktu; main()
pompa başlatması korumasızdı.

Düzeltme (tasarım da iyileşti): köprü tamamen modül düzeyine alındı —
işçiler iscten_after(self, ms, fn, *args) çağırır; ana parçacıkta
after(ms, fn, *args) SARMAILAYICISIZ doğal geçer (Tk ve sahte pencereler fn
kimliğini görür), işçi parçacığında kuyruk (ms>0 → kuyruğa after planı,
ms=0 → fn/args). main() pompayı getattr korumasıyla başlatır (dubleler
güvenli). saglik test dubleğine returncode: 0 eklendi (pin amacı korunur).
Guard testi yeni sözleşmeye güncellendi. Düştüğü 8 testin tamamı yeşil
(lifecycle+retrieval 78P, saglik+shutdown+inceleme 25P).

## Dış inceleme düzeltmeleri: işçi→UI köprüsü + 6 hızlı kazanım (2026-11-10, aday 20)

Kullanıcının bağımsız kod-inceleme raporu satır satır doğrulandı (AST + ruff
+ okuma): 12 maddenin tamamı gerçek; sayısal iddialar (7/9/2/8+2/5 after
çağrısı, 27 F401, 6 F841, ~24 k satır, _send 942) birebir tuttu — tek
abartı, "_send UI-thread sayfa çıkarımı pencereyi dondurur" iddiasıydı
(_sayfa_metni_cek bellek-içi dilimlemedir; donma yok). Madde 1, aday-10
kalıntısının (offline_answer worker self.after) üçüncü bağımsız teyidiydi.

Yama: (#1) modül düzeyi UI_OLAY_KUYRUGU + ui_pompa_adimi() + iscten_after();
App._iscten_after / _ui_pompa_dongusu; pompa mainloop öncesi başlatılır
(50 ms zincir, kapanış-güvenli TclError koruması). 5 işçideki 31 doğrudan
self.after + 2 safe_after çağrısı köprüye bağlandı; testte AST regresyon
guard'ı. (#3) ayna tanı mesajı gerçek parça baytını yazar. (#5) yedek geri
yükleme docstring'i koda uyduruldu (manifest DOĞRULAR), copyfileobj ile
akıtma + üye 512 MB / toplam 2 GB üst sınırı. (#6) ExceptionManager
log.error(exc_info=…). (#7) çeviri paketi yol denetimi is_relative_to
(kardeş-önek kaçışı kapandı). (#8) iki ölü ikinci except tk.TclError dalı
silindi. (#9) saglik --list-langs returncode denetler; başarısızlık sessiz
"ok" yerine açık uyari.

Kararda kalanlar: #4 kütüphaneci request_type (uygula/sil — kullanıcı
kararı), #11 kozmetik temizlik, #12 _send bölünmesi (şimdilik dokunulmadı).
Testler: tests/test_inceleme_duzeltmeleri.py (15P) + aday-17 guard — koşum
18P yeşil.

## Ollama Cloud model listesi canlı tags'e güncellendi (2026-11-10, aday 19)

Kullanıcının paylaştığı Ollama Cloud docs'u kritik kuralı gösteriyor: API
isteklerinde /api/tags'in döndürdüğü ad kullanılır; ":cloud" soneki yalnız
Ollama App/CLI içindir. Canlı tags çekimi (23 model) ile karşılaştırmada
uygulama listesi bayattı: gpt-oss:120b-cloud / gpt-oss:30b-cloud (sonek
hatalı), llama3.3:70b-cloud, llama3.1:70b-cloud, llama3.2:cloud,
mistral:cloud, gemma2:cloud (tümü emekli). Yani kredi sorunu çözülse bile
listedeki her model başarısız olacaktı.

Yama: PROVIDERS["ollama"]["models"] = gpt-oss:120b (ilk/varsayılan),
gpt-oss:20b, gemma4:31b (docs örneği), deepseek-v4.1-flash, glm-5.3-flash,
minimax-m3.1-flash, kimi-k2.6 — kaynak yorumu kodda. Eski kayıtlı model
adı listede yoksa _restore_model_choice zaten ilk modele düşer. Sabit test:
tests/test_ollama_model_list.py (cloud-sonek yasağı + canlı-tags çekirdeği
+ emekli-ad yasağı; 3P, ağsız). 402 teşhisi değişmez: kredi/abonelik hesap
tarafında; aday-18 mesajı + aday-19 listesi birlikte çalışır.

## 402'nin gerçek anlamı + Kontrol düğmesinde kredi ayrımı (2026-11-10, aday 18)

Anonim deney (sandbox): ollama.com anahtarsız POST /v1/chat/completions →
401 Unauthorized; GET /api/tags → 200. Yani 402 "Add usage credits" yalnız
GEÇERLİ anahtarla kredi/abonelik eksikken döner — eski "boş Bearer" teşhisi
düzeltildi; kullanıcının anahtarı geçerliydi, sohbet isteğine ollama kredi
istiyordu ve uygulama cevabı çevrimdışı ekstraktif yedeğe çeviriyordu.
"Kontrol ✓ (online) ama sohbet çevrimdışı" çelişkisinin açıklaması: Kontrol
usage uç noktasına bakar (kredi sormaz), sohbet isteği üretim ister (kredi
sorar).

Yama: _check_ollama_cloud_key ve _check_models_cloud_key (groq/cohere)
402'de artık "anahtar geçerli ancak kullanım kredisi/abonelik gerekli"
(err) döner — 401 "geçersiz"den ayrı. Sabit test:
tests/test_api_key_check_402.py (ollama 402/401 ayrımı + groq 402; 3P).

## Sağlayıcı düğmesi kilit-meşgul çökmesi (2026-11-10, aday 17)

Kullanıcının üçüncü tam zinciri uçtan uca yeşildi; --run'da PDF yüklendikten
hemen sonra ollama sağlayıcı düğmesine basılınca Tk geri-çağrısında
"RuntimeError: Lock timeout: pdf — olası deadlock" (satır 12441 → 15005 →
15116 → 16431) atıldı ve anahtar girişi panel açılmadan koptu. Kök neden:
_update_token_label UI iş parçacığında "history" ve "pdf" kilitlerini 5 sn
timeout'la bekliyor; arka plan FastEmbed semantic dizinlemesi (1182 paragraf)
"pdf" kilidini tutarken bekleme taşmış.

Yama: _update_token_label kilitleri meşgulken artık çökmüyor — "history"
meşgulse sessiz çıkış (etiket korunur), "pdf" meşgulse 1500 ms sonra tek
sessiz yeniden-deneme (self.after). Ayrıca pdf_text çift okuması tek
okumaya indirildi (normal yolda kilit edinimi yarıya iner). Sabit test:
tests/test_token_label_lock_guard.py (pdf-meşgul → yeniden-denenir,
history-meşgul → planlanmaz, boş → etiket normal; 3P).

## AppImage üretiminde disk-önkontrolü (2026-11-10, aday 16)

Kullanıcının zinciri yine testlere kadar tam yeşildi (2315P + 3176P Xvfb);
AppImage paketlendi (Success, 515,52 MB) ama açma-duman testinde çalışma
zamanı "mkdir_p error: No space left on device" ile öldü (betik satır 235,
kod 127). Kök neden kod değil, disk: açma alanı bilinçli olarak çıktı
diskinde (TMPDIR=work/tmp); üretim zirvesinde AppDir (~1,5 GB) + AppImage
(~0,5 GB) + açma alanı (~1,5 GB) aynı diskte yaşamalı. Bu koşumda disk
zirvede doldu; EXIT trap yarım çıktıyı temizledi.

Yama (yalnız betikler): pdf-chat.sh appimage() artık üretim öncesi dist
içindeki bayat .pdf-chat-build.* ve yarım .pdf-chat-<sürüm>-*.AppImage
artıklarını temizler ve dist diskinde en az 5 GB boşluk ister (yoksa net
Türkçe hata + temizlik önerileri); appdir_builder.sh açma-duman testinden
önce /output'ta en az 2,5 GB ister — çalışma zamanının şifreli
"mkdir_p error"ı yerine çözüm yolu gösteren mesaj.

## Docker --run anahtar köprüsü (2026-11-10, aday 15)

Kullanıcının --run oturumunda Ollama Cloud anahtarı HTTP 402 ("Add usage
credits") döndürdü; aynı oturumda Groq/Cohere anahtarları çalışıyordu.
Kök neden anahtar yolunda netleşti: anahtarlar keyring (masaüstü oturumu)
veya data/system/config/config.toml settings kaydından okunur; docker
config'inde Groq/Cohere kayıtlı olduğu için onlar çalıştı, Ollama anahtarı
ise masaüstü tarafında kayıtlı olduğundan konteynere ulaşmadı. Betik
OLLAMA_API_KEY ortam değişkenini de geçirmediği için uygulama BOŞ Bearer
başlığıyla isteği https://ollama.com varsayılanına gönderdi; 402 bu
istek bulutun anonim/ödeme-duvarı cevabıdır (401 "geçersiz anahtar"
değildir). Uygulama mantığı doğru çalıştı: hatayı "erişilemedi" sınıfında
sayıp soruyu çevrimdışı ekstraktif yedekle yanıtladı, oturumu kaydetti.

Yama (yalnız betik; app kodu değişmedi): pdf-chat.sh --run docker
satırına -e OLLAMA_API_KEY -e PDFCHAT_OLLAMA_BASE_URL -e GROQ_API_KEY
-e COHERE_API_KEY passthrough eklendi. Tanımlıysa değer konteynere
geçer; tanımsızsa davranış eskisiyle aynıdır. Not: docker config'inde
"ollama_key_source = "keyring"" kaydı varsa yükleyici tasarım gereği
env'ye düşmez; bu kayıt silinmeli veya anahtar ayarlardan yeniden
kaydedilmelidir.

## Üçüncü tur test dosyası değerlendirmesi (2026-11-10, aday 14)

Dış uygulayıcının tur-3 regresyon dosyası (19 test) aday-13'e karşı koşuldu:
12 GEÇTİ — B1 limit/kırpma (2/2), B2 köşeli-parantez APA + numarasız + çok-
yazar-eşleşmez (3/3), B3 tarihli-cümle-değil + 4 gerçek başlık biçimi (5/5),
Figure~Fig eşleşmesi, tür-farkı ve özet-bütçesi. 6 BAŞARISIZ — hepsi kullanıcı
kararıyla REDDEDİLMİŞ davranışları dayatıyordu: Şekil~Sekil / Çizelge~Cizelge
fold (2; hunk-4 reddi) ve full_summary modül-içi pacing'in DI'sız 4 varyantı
(hunk-5 reddi; sleep/clock parametreleri yok → TypeError). Yeni hata BULUNAMADI:
çok-yazarlı numaralı künyenin eşleşmemesi _APA'nın tek-yazar biçimiyle zaten
garanti altındaydı. Test yapısı gerçek ve iyi kurulmuştu (sahte-saat DI'sız
pacing testleri zarif); ancak harness'ı sys.modules'a küresel stub enjekte
ettiğinden tek-proseslik faz-1 koşumuna OLDUĞU GİBİ alınmadı.

Benimsenenler: 6 yeni pin testi — limit-altı kırpılmaz, köşeli-parantez
numaralı APA eşleşir ([1] … sayfa-3 atıf ↔ sayfa-2 künye), çok-yazarlı
numaralı künye eşleşmez, 1./1/3.2/2) başlık biçimleri korunur. Reddedilen
kararlar (hunk-4/5) değişmedi. Regresyon: geçmiş+alıntı+harita+çapraz-ref
99P/26S.

## Beşinci dış inceleme diff'i — üç hunk benimsendi, iki reddedildi (2026-11-10, aday 13)

Kullanıcının sunduğu 5-hunk'lık diff aday-12 üzerine kuruluydu; her hunk
scratch-kopyada uygulanıp deneylerle doğrulandı:

- **BENİMSENDİ — history_search limit sızıntısı:** geçerli sohbet
  eşleşmeleri `extend` ile limitsiz ekleniyor, `truncated` atlanıyordu
  (kanıt: limit=2 iken 5 eşleşme, truncated=False → 2 + True + erken dönüş).
- **BENİMSENDİ — citation numaralı APA künyesi:** "1. Yılmaz, A. (2020)."
  author'suz adaydı (kanıt: ('',''), 0 eşleşme → ('Yılmaz','2020'), 1
  eşleşme); belirsizlik koruması korunuyor (farklı-yıllı iki künye → tek
  doğru eşleşme).
- **BENİMSENDİ — document_map başlık sınıflaması:** "2024 Ocak ayında…"
  ve "5 Ocak 2024 tarihinde…" cümleleri noktasız-tek-sayı deseniyle yanlış
  bölüm başlığı sanılıyordu; üç biçimli yeni sınıflandırıcı (noktalı-no /
  N. + Büyük / N BÜYÜK) yanlışları kesiyor. Bilinen takas: noktasız "1
  Giriş" biçimi artık başlık sayılmaz (mevcut testlerden hiçbiri
  kullanmıyor).
- **REDDEDİLDİ — crossrefs ASCII-fold (Şekil~Sekil):** gerçek iyileştirme
  ama test_all_kinds_and_turkish_spelling_remain_separate'in sabitlediği
  bilinçli tasarımı (Türkçe/yabancı yazım AYRI tür) bozuyor — 2 test
  kırmızı; kullanıcı kararıyla geri alındı.
- **REDDEDİLDİ — full_summary modül-içi pacing:** kod doğru (DI'lı pace(),
  merge döngüsünü de kapsıyor) ama istek-arası 6 sn bekleme aday-10/11'den
  beri app tarafında zaten üretimde (mükerrer) ve modül-içi bekleme
  test_full_summary'yi 1,6 sn'den 15+ dk'ya çıkarıp --test zincirini
  fiilen kırıyor.

Benimsenen üç davranış için sabitleme testleri yazıldı (tarihli-cümle
başlık-değil, numaralı-APA eşleşir, geçerli-sohbet limitte kırpilir).
Regresyon: belge-haritası+geçmiş 31P, alıntı+inceleme+çapraz-ref 76P,
tam-özet+stream-regresyon 23P — tümü yeşil.

## Dış inceleme dosyası değerlendirmesi + stream regresyon paketi (2026-11-10, aday 12)

Kullanıcı, üçüncü uygulayıcının diff + regresyon test dosyasını benim
aday-11 teslimimle karşılaştırmamı istedi. Sonuç: diff'in kod düzeltmeleri
aday-11 ile işlevsel olarak eşdeğerdi (aynı üç bulguyu çözüyordu); model
listesinden llama-3.1/3.3 çıkarma ise benimsemeyen ürün kararıydı ve
test_groq_budget sözleşmesiyle çelişirdi. Uygulayıcının regresyon test
dosyası SAHTE DEĞİLDİ: AST-ile-işlev-çekme tekniğiyle app'i import etmeden
stream hata yolunu sabitliyordu ve kendi dosyasında 8/8 geçiyordu; yalnız
skorlama testleri stil-bağımlıydı (fonksiyon-içi import biçiminde izole
ortamda ModuleNotFoundError) ve model-liste testi ürün kararını dayatıyordu.

Benimsenenler (aday 12):
- `isinstance(err, dict)` savunması: Groq error alanını düz metin
  gönderdiğinde AttributeError yerine metin RetryableAPIError'a dönüşür.
- `tests/test_regression_stream_tr.py`: 10 test — pretty TPM→Retryable(429),
  HTML→Retryable, JSON-liste→Retryable, düz-metin error alanı→Retryable,
  callback-istisnasında/normal bitişte response kapanışı, tr_lower_saf
  doğruluğu, IRAK/İstanbul chunk skorlaması (uygulama-bağımsız: sahte
  merged modülü sys.modules'a enjekte edilir) ve liste↔limit-tablosu
  senkron değişkeni. Test dosyası app'i import etmez; GUI'siz ortamda da koşar.

Kararlar: llama-3.1/3.3 listede kalır (ℹ Enterprise notu + limit tablosu
senkronu + mevcut sözleşme); diff'in alternatif dosyası kurulmaz.
Regresyon: yeni paket+groq-bütçe+inceleme 47P; normal yanıt akışı (Xvfb) 178P.

## Üçüncü dış inceleme turu — stream hatası, sızıntı ve Türkçe skorlama (2026-11-10, aday 11)

Kullanıcının sunduğu üçüncü inceleme stub-koşumlarıyla doğrulandı: 5 gerçek
bulgu kanıtlandı, 1 öneri sahte çıktı (satır 21827'de iki taraf da ham
`.lower()` ile TUTARLI — tek taraflı tr_lower uyumsuzluk üretirdi), model
listesi "çelişkisi" bilinçli tasarımdı (bilgi notu + senkron limit tablosu).
İnceleyenin dosya kümesi eksikti: "yüklenmeyen 17 modül" pakette mevcut.

- **Non-SSE hata gövdesi (`_consume_groq_stream`):** pretty-printed Groq
  hataları ilk 3 satırda bitmediği için yarım JSON'a `json.loads` deneniyor,
  `JSONDecodeError` kaçıyor ve TPM yeniden denemesi o yolda devre dışı
  kalıyordu; HTML gövdesinde istisna yakalanmıyor, `AttributeError` yolunda
  ise kapalı response tüketilmeye devam edip sessiz boş dönülüyordu. Artık
  gövdenin tamamı (≤200 ek satır) okunur, response OKUMADAN önce kapanır ve
  dal her koşulda `RetryableAPIError` ile biter (JSON olmayan → "Beklenmeyen
  yanıt", dict olmayan → "Beklenmeyen JSON").
- **Bağlantı sızıntısı:** ana stream döngüsü `try/finally resp.close()`
  içine alındı — `on_token`/parse istisnasında ve iptalde kapatma garantidir
  (stub kanıtı: istisnada kapanma 0 → 1).
- **Türkçe skorlama (`_score_chunk_relevance`):** chunk tarafı ham
  `.lower()`'dan `tr_lower_saf`'a bağlandı; sorgu anahtarları zaten
  `tr_lower` ürettiği için IRAK→irak (≠ırak) ve İstanbul→i̇stanbul
  eşleşmeleri artık bozulmaz, map-reduce chunk seçimi Türkçe başlıklarda
  doğru çalışır.

Sağlama matrisi (stub): pretty TPM → Retryable(TPM) ✓; 300 satırlık gövde →
Retryable("Beklenmeyen yanıt") ✓; HTML → Retryable ✓; JSON-liste →
Retryable + tek kapatma ✓; tek-satır TPM ve normal SSE davranışı değişmedi ✓.
Regresyon: groq-bütçe+QA-kapsam+inceleme 84P; offline+döngü+runtime 127P;
normal yanıt akışı (Xvfb) 178P.

## İkinci dış inceleme turu — 7 modülde doğrulanmış düzeltmeler (2026-11-09, aday 10)

Kullanıcının sunduğu 36 maddelik ikinci inceleme tek tek kaynağa ve çalıştırmaya
karşı doğrulandı: 25 gerçek, 8 kısmen, 3 sahte çıktı (Zeyrek `get_stem` iddiası,
pdf_sessions glob uyarısı ve ReDoS iddiası — 200 bin karakterlik kötü girdide
0,10 sn ile çürütüldü). Gerçek ve uygulanabilir maddeler uygulandı:

- **pdfchat_yerel_anlam:** Türkçe küçültme tek kaynağa bağlandı (`NEDİR?` artık
  TANIM, `NASIL…` NASIL bulur); ek-soyma yedeğinden tek harfli ekler ve
  mükerrer `daki/deki` çıkarıldı; ünsüz yumuşaması kardeşleri (kitap↔kitab) ile
  belge tarafı eşleşmesi eklendi — `kitabımızdakilerden → kitap` artık hem
  yumuşama önekiyle (0,6) hem sınırlı belge-önbellekli Zeyrek ile (1,0, ≤400
  çağrı tavanı) bulunur; kısaltma bölümlemesi yer-tutucuya geçti (`Tablo no 5`
  artık `no. 5`e bozulmaz, `NO.`un noktası kaybolmaz); bütçe döngüsünde `break`
  → `continue`; çıplak `say` LISTE tetikleyicisi `say bakalım`a daraltıldı.
- **pdfchat_history_search:** arama ve snippet kesimi aynı normalleştirme
  uzayına oturdu; `i+U+0307` gibi uzunluk-değiştiren dizilerde konum özgün
  metne geri eşlenir (`_esle` tablosu) — snippet artık yanlış yerden kesilmez.
- **pdfchat_saglik:** yazılabilir-değil durumunda yanlış "Onar" düğmesi kaldırıldı
  (elle `chown`/`chmod` talimatı verilir); OCR denetimi `--list-langs` ile
  Türkçe dil paketini (`tur`) arar; `saglik_raporu` varsayılanı gerçek data kökü
  (`system_dir` üstü); NLTK okuma hatası "yok"tan ayrışır; tiktoken sonuç
  önekleri tek sabitte; FastEmbed denetimi tam `rglob` sayımı yerine erken çıkar.
- **pdfchat_citation_inventory:** künye↔atıf eşleşmesi SOYAD anahtarına geçti —
  `Ahmet Yılmaz (2020)` ↔ `Yılmaz, A. (2020)` ve `Bkz Yılmaz` artık eşleşir,
  aynı soyad+yıl belirsizliği yine eşleşmez; `tespit` süzgeci rapor-süsü
  `"Tespit: "` önekine takılmaz; künye taşmasında eşleştirme bilinçli kapalı
  kalır ama gerekçesi raporda açıklanır; kullanılmayan `_LETTERS` silindi.
- **pdfchat_navigation_audit:** adlandırılmış bağlantı hedefleri
  `doc.resolve_names()` ile çözülür (`_adli_hedef_coz`; çözülemeyen yine dürüstçe
  "çözülemedi" der); `İÇİNDEKİLER 1` biçimli başlıklar yakalanır; yer imi hedefi
  ile yazılı sayfa tutuşmazsa sayacı raporda bildirilir (`outline_kayma`).
- **pdfchat_text_ocr_coverage + pdfchat_quote_sources_compare:** iptal iletisi
  tek sabitten taşınır (`IPTAL_ILETISI`); tespit sabit-öneki + yabancı üreticiler
  için `durduruldu/iptal` yedeğiyle yapılır; `pdfchat_ocr_compare._stat` tek
  kaynak oldu (`pdfchat_page_numbering._stat_key` takma adla kullanır).
  Not: PDF'in işlem-sonu yeniden hash'i kasıtlı bozulma denetimidir, önbelleğe
  alınmaz.
- **pdfchat_full_summary (+app):** "en az 6 sn aralık" vaadi gerçek koda
  bağlandı (`ISTEK_ARALIGI_SN = 6.0`; tam özet işçisinde iptal-duyarlı bekleme);
  birleştirme istemi `[Sayfalar …]` etiketlerini koruma talimatı aldı; sağlayıcı
  hata önekleri tek listede.

Testler: yeni Türkçe-girdi testleri (yerel_anlam, history_search, citation,
navigation, saglik, full_summary) yazıldı; dokunulan alanların tüm regresyonu
koşuldu — yerel_anlam+geçmiş 61, citation+saglik+navigation 74, kapsam+özet+
inceleme 71, offline+yerel-eylem 215, yerel PDF araçları (Xvfb) 112, normal
yanıt akışı (Xvfb) 178, OCR/economic/geçmiş 55, alıntı-kaynak+sayfa-no+çapraz
104, not/yapı/çıkarım 98, OCR dizin+arama+triage 64 — tümü geçti.

## İnceleme yamaları — dayanıklılık ve Türkçe doğruluk (2026-11-09, aday 9)

Harici kaynak incelemesinin kaynakta doğrulanan sekiz bulgusu yamalandı. **(1) Oturum okuma:** `load_session_compressed` artık içerik bozukluğunu (`BadGzipFile`, kesik gzip `EOFError`, `zlib.error`, `TOMLDecodeError`, geçersiz şema `ValueError`) `.corrupt`'a taşımakla **erişim/I/O hatasını** (ör. `PermissionError`, dosya yerinde kalır) ayırıyor; aradaki ölü `except (OSError, RequestException, …)` zinciri kaldırıldı. **(2) Türkçe eşleme:** `tr_lower` tek kaynağa (merged_auxiliary_modules) taşındı, önbelleksiz `tr_lower_saf` kardeşi eklendi; anahtar-kelime çıkarımı/sayfa puanlaması, geçmiş araması, `_user_requested_table` ve dokuz sorgu çözümleyicisindeki ham `.lower()` / `i̇`-replace kalıpları `tr_lower`'a bağlandı — "SINIF"→sınıf, "KALDIR"→kaldır eşleşmeleri artık çalışır. **(3) Groq:** `_groq_tpm_limit` model-bazlı override aldı (`PDFCHAT_GROQ_TPM_LIMIT_<MODEL>`); gpt-oss ailesinde `max_completion` tavanı 8192'ye çıktı ve payload'lara `reasoning_effort: "low"` eklendi (düşünme token'ları 2048'lik yanıtı yutuyordu); API logu `content=None`'da artık çökmez. **(4)** hiç çağrılmayan `handle_or_raise` (bare `raise` → RuntimeError) silindi. **(5)** rapidfuzz yokken fuzzy fallback difflib `SequenceMatcher` + tr_lower'a geçti (eskiden "kitap/ikitap"=0.0, "İzmir/izmir"=20.0). **(6)** Config boole çevrimi "evet/on/hayır/off/doğru/yanlış" değerlerini tanır, bilinmeyen değeri uyarıyla loglar. **(7)** 17 adet `"Islem: <kod satırı>"` log bağlamı anlamlı metinlerle değiştirildi. **(8)** hiç örneklenmeyen `PDFChatCache` silindi; `_VectorDiskCache` anahtarına `st_mtime_ns+st_size` eklendi (bayat vektör riski) ve `OSError` yakalanıyor. Testler: `tests/test_inceleme_yamalari.py` (15 test); regresyon: normal_answer_flow 178, belge-çevirisi+geçmiş+notlar 22, okuma+yedek+quiz 17, kütüphane+seç-çevir 10 — tümü yeşil.

## Okuma konumu ve yer imleri (2026-11-09)

Görüntüleyicide bir sayfaya gidildiğinde (Git düğmesi, kaynak tıklaması veya ⌂) son sayfa `data/user/okuma/konum-<belge>.json` dosyasına atomik yazılır. Belge yeniden açıldığında kayıt varsa sohbete kısa bir bildiri düşer ("▤ <ad>: son okuma konumu s.N — görüntüleyicideki '⌂ Son' düğmesiyle oradan devam edin.") ve araç çubuğunda yalnız o belge için koşullu **⌂ Son: s.N** düğmesi belirir; düğme doğrudan kayıtlı sayfaya götürür. Kayıt yoksa bildiri ve düğme görünmez; 1. sayfada kalma hatırlanmaz. Bildiri durum satırını ezmez.

**❖ Yer İmi** düğmesi geçerli görüntüleyici sayfasına etiketli (isteğe bağlı, ≤120 karakter) yer imi ekler. **❖ Yer İmleri** penceresi belgenin imlerini listeler: **Git** ilgili sayfaya gidip pencereyi kapatır, **Kaldır** tek imi siler, **Tümünü sil** tek onayla hepsini temizler. Sınırlar: belge başına en fazla 200 im (eski silinerek yer açılır), bozuk JSON sessizce boş kabul edilir; dosyalar `data/user/okuma/imler-<belge>.json` altındadır ve ☁ Yedek kapsamına (`data/user`) doğal olarak girer. Sohbetten de **`yer imi ekle: <etiket>`** (etiketsiz `yer imi ekle`), **`yer imlerim` / `imlerim`** (kişisiz `yer imleri` / `yer imlerini listele` ise PDF'in gömülü yer imlerini listeleyen mevcut yerel disk aracına aittir ve değişmeden çalışır) ve **`yer imlerimi sil` / `yer imlerini temizle`** (tek onayla) çalışır; `not ekle: …` önekli cümleler ile çeviri/özet/quiz/yedek istekleri bu yola düşmez.

Testler: `tests/test_okuma.py` — modül (konum yaz/oku/sil, im ekle/sil/temizle, bozuk JSON, limit, liste metni), çözümleyici envanteri (6E+6G+5S pozitif / 10E+8G+9S negatif), görüntüleyicide sayfa değişiminin kaydı + ⌂ düğmesi, yer imi diyaloğu + liste penceresi (Git/Kaldır), sohbet komutları (ekle/listele/temizle-onayları) ve belge değişiminde hatırlatma bildirisi (kayıt-yok negatifiyle). Koşum: 6 test yeşil; birleşik okuma+yedek+notlar 19 yeşil; quiz+kütüphane+seç-çevir 16 yeşil; `test_normal_answer_flow.py` 178 yeşil (49,9 sn) — `_send`'e eklenen üç blok mevcut akışları bozmadı.

## Çevrimdışı quiz (2026-11-09)

Kenar çubuğundaki **? Quiz** düğmesi (veya sohbetten `quiz oluştur` / `5 soruluk quiz` / `3. sayfadan quiz`) aktif belgeden TAMAMEN BELİRLEYİCİ çoktan-seçmeli sorular üretir (`src/pdfchat_quiz.py`): cümlelerden en uzun durak-dışı sözcük maskelenir, çeldiriciler aynı belgeden (önce aynı harf, sonra aynı boy; alfabetik), doğru konumu soru sırasına göre döner (i % 4) — **rastgelelik yok**, aynı belge her zaman aynı quiz'i verir; LLM/paket/ağ gerektirmez ve ekstraktif yanıt yoluna dokunmaz. Pencerede kart kart soru (sayfa etiketli), radyo seçenekler, "Cevapları Kontrol Et" kart kenarlarını ✓/✗ renklendirir ve skoru yazar (5/5'te ✓ öneki). Sınır: en çok 20 soru, en az ~300 karakter metin; sayfa süzgeci geçersizse veya metin yetersizse sohbete bildiri düşer. Çözümleyici eylem sözcüklerini (çevir/ekle/sil/özetle/çıkar/temizle/kapat…) içerdiği anda isteği reddeder. Testler: `tests/test_quiz.py` (belirleyici üretim + yapı, sayfa süzme + çeldirici tekilliği, çözümleyici envanteri, pencere+kontrol, sayfa sınırı + düğme, PDF-yok/kısa-metin).

## Kütüphane paneli (2026-11-09)

Kenar çubuğundaki **☰ Kütüphane** düğmesi (veya sohbetten `kütüphane` / `belgelerim` / `belge listesi`) tek pencerede iki bölüm gösterir: **Oturum belgeleri** (ad, sayfa/kelime, not sayısı, sohbet ileti sayısı; aktif belge ✓ yeşil) ve **kalıcı kopyalar** (data/pdf altında oturumda yüklü olmayanlar). Satır eylemleri kanonik yöntemlere delege eder: *Aktif yap* → `_set_active_pdf` (geçmiş değişimiyle), *Görüntüle* → HTML görüntüleyici, *Kaldır* → tek onayla `_remove_pdf` (kalıcı kopya ve notlar durur), *Yükle* → `_dosyalari_yuklemeye_basla`. Panel kendi penceresini yeniden açmaz (varsa odaklar); her eylemden sonra özet satırı ve listeler yeniden dolar. Sohbet çözümleyicisi eylem sözcüklerini (çevir/özetle/sil/temizle/kapat/çıkar…) içerdiği anda isteği reddeder — 'kütüphanedeki belgeyi çevir' çeviri akışına gider. Testler: `tests/test_kutuphane.py` (özet+satırlar, aktif-yap, kaldır-onayı+not-koruma, görüntüle+kalıcı-yükle, sohbet komutu).

## Seç-Çevir popup'ı (2026-11-09)

Görüntüleyici araç çubuğundaki **⚡ Seç-Çevir** (◆ Vurgula ile ⊕ Çevir arasında) seçili metni alıp düzenlenebilir bir popup'a taşır: hedef dil (Türkçe/İngilizce/İtalyanca) durak-sözcük sezgiseliyle öndolur (İngilizce metin → Türkçe, aksi → İngilizce; 20 karakterin altı 'None' → Türkçe), "▶ Çevir" yalnız YEREL Argos motorunu kullanır — bu serbest çeviridir, sohbetin ekstraktif yoluna asla düşmez. Paket eksikse boyutlarıyla TEK onay sorulur; indirme data/system/translate altına kalıcı iner; it→tr pivotu (it_en+en_tr) `gerekli_ciftler`'den gelir. Sonuç "❐ Kopyala" ile panoya alınabilir; seçim 4000 karaktere kırpılır. İşçi Tk'ye dokunmaz (SimpleQueue + kökte planlanan after-pompa); popup çeviri sürerken kapanırsa meşgul bayrağı pompa tarafından temizlenir (kökteki pompa zinciri pencere yok olmasına rağmen yaşar). Kaynak = hedef çıkarsa çeviri reddedilir ("zaten … görünüyor"). Testler: `tests/test_sec_cevir.py` (uçtan uca + pano, paket onayı evet/hayır, aynı dil engeli + sınır, kapanma güvenliği, düğme köprüsü).

## Sorgu düzenleme

İki yol vardır: (1) **Giriş kutusunda ↑/↓** sorgu geçmişinde gezinir (en yeniden geriye; ↓ ileri; Escape taslağa döndürür; çok satırlı metinde imleç ilk/son satırdaysa oklar normal imleç hareketi yapar); (2) kullanıcı mesajının eylem satırındaki (▣ Kopyala · ✕ Sil · **✎ Düzenle** · ✂ Seç) **"✎ Düzenle" düğmesi** o mesajı giriş kutusuna geri çağırır — her iki render yolunda da (canlı `_add_msg` ve oturum-yükleme `_render_msg_widget`) bulunur. Düzenlenen metin gönderildiğinde yeni bir sorgu olarak işlenir; eski sorgu ve yanıtı sohbetten silinmez (döküm bütünlüğü). Geçmiş oturumda kalır (`query_history`, son 50).

## Geçmiş oturumlarını tek HTML sayfasında gösterme ve sayfa-içi arama

Geçmiş tarayıcısı (`▾ Geçmiş`) 2026-11-09'a kadar oturum başına yalnız "Yükle" düğmesi sunuyordu. Artık her oturum satırında iki düğme daha vardır: **"Göster"**, oturumun tamamını **her ortamda çalışan bir uygulama içi pencerede** açar (2026-11-09 düzeltmesi: ilk sürüm yalnız sistem tarayıcısını çağırıyordu; Docker/AppImage içinde tarayıcı bulunmayınca hiçbir pencere açılmıyordu). Pencerede tüm mesajlar tek sayfada başlık satırlarıyla listelenir; üstteki arama çubuğu terimi **sarı vurgu** ile işaretler, **"N sonuç · i/N"** sayacı ve **▲/▼** (Enter/Shift+Enter) ile eşleşmeler arasında gezdirilir. Pencere ayrıca oturumun **HTML kopyasını** `data/user/pdf_sessions/html/` altına yazar (taşınabilir veri kuralı; aynı oturum aynı dosyayı günceller); **"☰ Tarayıcıda aç (HTML)"** düğmesi sistem tarayıcısını dener — konteyner içinde tarayıcı yoksa dosya yolu gösterilir ve HTML, ana makineden herhangi bir tarayıcıyla açılabilir (HTML'de de JS'li arama çubuğu vardır). **"Tüm oturumlarda ara"** düğmesi pencere başlığından tüm kayıtlı oturumların metin aramasını açar. Sayfalar tamamen yereldir: harici kaynak yoktur, ağ kullanılmaz, mesaj içerikleri HTML'e kaçırılarak yazılır (`export_chat_to_html`); mevcut dışa aktarım akışı da aynı aramalı şablonu kullanır.

## Zincir süreleri ve ZIP çıkarma notu

Kullanıcının gerçek koşusunda (Intel i5-2430M) zincir baştan sona yaklaşık **25 dakika** sürdü: ekransız test ~5 dk, Xvfb dört grubu ~17 dk, AppImage üretimi ve duman testleri ~4 dk. İlk koşuda BM25 önbelleği bir kez yeniden kurulur (61 sayfalık belgede 116 sn); kimlik kayıtlı kaldığı sürece sonraki zincirler bunu tekrarlamaz. Süreler makineye, belgeye ve ağ durumuna göre değişir; iki aşamalı test her dosyayı iki kez çalıştırdığı için süre tek koşuyla karşılaştırılmamalıdır.

Pencereyi arka plandaki semantik indeks bitmeden kapatırsanız kapanışta “N arka plan işi tamamlanamadı” bilgi mesajı normaldir: kısmi kayıt yazılmaz, indeks bir sonraki açılışta hazırlanır. Gerçek bir koşuda bu erken kapanış, uygulama kapanmasının ardından yarım ONNX işiyle yorumlayıcı yıkımı yarışıp süreci 139 (SEGFAULT) ile öldürebiliyordu; kayıtlar zaten tamamlandığından tamamlanamayan iş varsa uygulama artık kayıt sonrası çekirdek düzeyinde hızlı çıkar, `--run` betiği 0 döndürür ve /tmp'deki xauth yetki dosyası da sıra dışı çıkışta silinir (trap, `set -u` altındaki "bağlanmamış değişken" hatasını artık üretmez). Yerel Xvfb'de gerçek FastEmbed kurulumu sürerken iki kez pencere kapatıldı: her iki koşuda da çıkış 0, ONNX çökme izi yok, uyarı yolu çalıştı. Bu, tüm olası zamanlamaların çözümü değildir; tamamlanmış kapanışlarda davranış değişmez.

**Mesaj yönetimi:** Her kullanıcı mesajında **🗑 Sil** (o soruyu ve yanıtını geçmişten ve oturum TOML'ından birlikte siler), yalnız son asistan yanıtında **🔄 Yeniden üret** (yanıtı düşürüp aynı soruyu normal gönderim hattıyla yeniden sorar) düğmesi vardır. Silme/yeniden üretme sonrası sohbet geçmişten yeniden çizilir; aradaki yanıtlar yeniden üretilemez (sonraki çiftler anlamsızlaşmasın diye). Geri al yoktur — silinen çift oturum dosyasından da düşer.

**İçerik seçme ve kısmi kopyalama:** Her mesajın altındaki **✂ Seç** düğmesi, mesajın tam içeriğini fare ile seçilebilir bir pencerede açar. Pencere metni **temiz** görünümde gösterir: markdown işaretleri (`**kalın**`, `*italik*`, `kod`, `#` başlıklar, ``` çitleri) sökülür, tablolar "Başlık: hücre • ..." biçiminde okunur düz metne düşürülür — ham markdown gerekirse "≡ Ham kopyala" düğmesi orijinali panoya alır. Parçayı fareyle seçip Ctrl+C ya da "✂ Seçiliyi kopyala" ile yalnız seçili bölümü kopyalayabilirsiniz; seçim yoksa "Tümünü kopyala" davranışına düşer (temiz metni kopyalar). Pencerede yazım engellidir (yalnız seçim/kopyalama), sağ tık menüsü Kopyala/Tümünü seç sunar. Sohbet balonları Tk etiketleriyle çizildiği için doğrudan seçim desteklemez; bu pencere kalıcı çözümdür. Sayfa alıntıları (verbatim) dönüştürülmez — birebir gösterilir.

**Sayfa çevirisi:** "çevir 12", "12. sayfayı türkçeye çevir", "3-5 ingilizce çevir" biçimindeki isteklerde sayfa metni yerelden okunur ve çeviri **tek ekonomik istekle** seçili sağlayıcıya gönderilir (hedef dil belirtilmezse Türkçe; desteklenen diller: İngilizce, Almanca, Fransızca, İtalyanca, İspanyolca, Arapça, Rusça). Sayfa sınırları doğrulanır; anahtar yoksa istek sağlayıcıya gitmez, yerel uyarı sohbete düşer ve sayfa yerelde 'sayfa N' ile görüntülenebilir. Boş/taranmış sayfada çeviri denenmez.

**Tema düğmesi düzeltmesi:** CustomTkinter'ın `cget`'i desteklenmeyen argümanda `TclError` değil `ValueError` fırlattığından (ör. CTkFrame + `text_color`) tema geçişi ilk CTkFrame'de kesiliyor, her tık aynı traceback'i veriyor ve tema hiç değişmiyordu. Yineleyici artık desteklenmeyen özelliği sessizce atlar; tek bozuk widget tüm yeniden boyamayı durduramaz. Gerçek CTk widget'larıyla iki regresyon testi eklendi (`tests/test_theme_rebuild_colors.py`).

**Temada tam kapsam:** Tema geçişi yalnız palet haritasındaki renkleri değil, sabit kodlu tema renklerini de kapsar: kullanıcı balonu kenarlığı ve gönder düğmesinin koyu hover rengi paletin `user_border` / `accent_deep` girişlerine taşındı (14 kullanım noktası paletten besleniyor). Tema değişince sohbet balonları — zengin renderer iç renkleri dahil — yeni paletle yeniden çizilir; yanıt akışı sürerken yeniden çizim atlanır (yazma göstergesi bozulmasın), akış bitince yeni mesajlar zaten yeni paletle çizilir. Hâlâ palet dışı kalan tek renkler: Cohere sağlayıcı düğmesinin marka moru (her iki temada kasıtlı) ve içerik-seçme penceresinin açılış anındaki temadan hesaplanan renkleri (pencereyi yeniden açınca güncellenir).

**Simge glifleri (Docker kutu sorunu):** Tk 8.6 glif başına font yedeklemesi yapmaz; imajdaki DejaVu emojileri (🤖 🗑 🔄 📋 ⏳ ❌ ✅ …) kapsamadığı için simgeler kutu/boş görünüyordu. Tüm arayüz simgeleri DejaVu'nun kapsadığı gliflere eşlendi: robot→AI, kişi→Sen, çöp→✕, yenile→↻, kopya→▣, istatistik→≡, sayfa→▤, kaydet→↧, konuş→❝, saat→◔, durdur→■, gece→☾, gündüz→☀, ara→⊙, görünüm→▢, liste→☰, bağlantı→∞, ağ→⊕, anahtar/şifre uyarıları→⚠; ayrıca VS16 sıfır değişken seçici kaldırıldı. `tests/test_ui_glyphs.py`, kaynakta DejaVu'nun kapsamadığı her glifi ve tüm emoji bloğunu paket öncesi yakalar.

**X kaynak koruması (BadAlloc çökmesi):** Uzun oturumda 500 hücreye kadar CTk grid tabloların tekrar tekrar çizilmesi X sunucusunun pixmap kaynağını tüketip `X_CreatePixmap BadAlloc` ile süreci öldürebiliyor (gerçek makine izi: 2 saatlik oturum, en büyük tablo çizilirken). Grid artık yalnız 150 hücreye kadar kurulur; büyük tablolar kaydırılabilir metin görünümünde gösterilir. Tam sohbet yeniden çizimlerinin ardından font/görsel yıkım kuyruğu 1,5 sn'lik periyodun beklemeden hemen boşaltılır. Çökme X sunucu tarafında olduğundan Tk yakalayamaz; amaç kaynak baskısını sınırlamaktır.

**Semantic cache teşhisi:** Semantik indeks cache'ten yüklenemiyorsa başlangıç kayıtları nedeni açıkça yazar: "cache'de kayıt yok" veya "kayıt hazır değil". Bir sonraki koşuda `Semantic indeks cache'den yüklendi` beklenir; yeniden build ("yeni build") görülürse o satırlar nedeni gösterir.

**İndirme politikası (bir kez indir, kalıcı sakla):** Çalışma anında inen her şey `/data`'ya bir kez iner ve imaj yeniden kurulumlarında korunur: NLTK (punkt_tab+stopwords → `/data/system/nltk_data`), paket-modu FastEmbed (`/data/system/fastembed`), pinli FastEmbed kopyası (`/data/system/models/fastembed-pinned`), spaCy modeli (`/data/system/spacy`), tiktoken blob'u (`/data/system/tiktoken_cache`), BM25+semantic indeks cache'leri, document_maps, oturumlar ve config. `tests/test_download_data_rule.py` bu envanteri kaynak düzeyinde denetler: yeni bir indirme noktası data dışına çıkarsa test uyarır. **Hiç indirmeyenler (uygulamayla gelir):** Zeyrek'in birincil backend'i `src/zeyrek_combined.py` + sözlükleri `src/resources/tr/*.dict` (ZIP/imaj/AppImage içinde; hiç ağa çıkmaz), yedek `zeyrek` pip paketi ve diğer Python paketleri site-packages'ta, vnlp_patch yalnız yazı-sistemi tespiti yapar (vngrs-nlp varsayılan kapalı). `requests.get` yalnız dört noktada: Ollama kullanım sorgusu, API anahtar denetimi, kullanıcı-başlatmalı URL→PDF indirmesi (hedef `data/user/pdf`) ve `src/pdfchat_ayna.py` içindeki tek pinli indirme noktası `pinli_indir` (kullanıcı-onaylı Argos paketleri → `data/system/translate`, NLTK/tiktoken yedekleri; birincil kaynak + Drive aynası zinciri, boyut + SHA-256 doğrulamalı; `tests/test_download_data_rule.py` nokta sayısını pinler). spaCy xx_sent_ud_sm, tiktoken ve Docker/AppImage'deki gömülü FastEmbed ise imajın değişmez parçasıdır: Dockerfile'da sha256 sabitli URL'lerden **build sırasında bir kez** indirilir, çalışma anında asla inmez; Docker katman önbelleğiyle imaj yeniden inşasında da yeniden çekilmesi gerekmez. Zeyrek sözlükleri pakette taşınır, hiç indirilmez. **Gömülü çalışma-anı verisi kuralı:** Docker üzerinden inen çalışma-anı verileri iki yerde bulunur — Docker imajında **ve** AppImage içinde gömülü — ve pdf-chat.sh ile çalıştırıldığında proje `data/` klasörlerine **bir kez kopyalanır**, asla tekrar indirilmez. NLTK punkt_tab + Türkçe stopwords bu kurala uygundur: Dockerfile, sha256 sabitli zip'lerden imaja gömer (`/usr/local/share/pdfchat/nltk-data`), AppImage üretimi aynı klasörü AppImage içine taşır, ilk çalıştırmada `data/system/nltk_data` altına kopyalanır (durum: `kopyalandı`), sonraki çalışmalarda oradan kullanılır (`yüklü`). Gömülü kopya hiç yoksa bir kez indirilir (`indirildi`); kopyalama engellenirse gömülü veri salt-okunur kullanılır (`yerleşik`). Pinlenmiş FastEmbed modeli aynı kuralın mevcut örneğidir: `data/system/models/fastembed-pinned` + imaj + AppImage. Docker'da ilk çalıştırmada model imaj içinden (`/opt/pdfchat/fastembed-model`) bu klasöre **bir kez kopyalanır** (durum: `kopyalandı (data/system/models/fastembed-pinned)`), sonraki koşularda oradan kullanılır (`yüklü`) — imaj silinse de model veri dizininde kalır; kopyalama engellenirse imaj içinden salt-okunur okunur (`yüklü (yerleşik dosyalar; veri dizini yazılamadı)`). Kopya içerikçe özdeş olduğundan embedding kimliği ve semantic disk cache değişmez. Aynı kural spaCy ve tiktoken'a da uygulanır: spaCy modeli ilk çalıştırmada site-packages'tan `data/system/spacy/xx_sent_ud_sm` altına kopyalanır ve sonraki koşularda **oradan** yüklenir; tiktoken'ın sabitli `cl100k_base` blob'u `data/system/tiktoken_cache` altına kopyalanıp önbellek oraya yönlendirilir. **`data` klasörü böylece taşınabilir ve kendi kendine yeterlidir:** `data/system` içeriği (`config/`, `nltk_data/`, `models/fastembed-pinned/`, `spacy/xx_sent_ud_sm/`, `tiktoken_cache/`, `translate/`) ile `data/user` + `data/cache` (oturumlar, BM25/semantic indeks önbellekleri) başka bir pdf-chat kurulumunun `data`'sına kopyalandığında uygulama her şeyi orada doğrular — tüm ön yükleme durumları `yüklü` görünür, hiçbir dosya indirilmez, API anahtarları ve sohbet geçmişi de içinde kalır. Kurulmuş çeviri paketleri de `translate/` ile taşınır; kurulmadıysa preloader'da yalnız "yok (isteğe bağlı…)" görünür, indirme tetiklemez. `data/system/fastembed` klasörü yalnız eski HF-önbellek kurulumlarında model o dizine inince belirir.

**Sohbet geçmişinde anahtar kelime arama (işlik 6):** Ctrl+F araması artık yalnız saymıyor: arama kutusunun yanındaki ▲/▼ düğmeleriyle (veya kutuda Enter) eşleşmeler arasında gezinilir; uygulama sanal mesaj penceresini eşleşmeyi içerecek şekilde kurar, mesaja kaydırır ve kenarını kısa süre vurgular, sonuç etiketi "N sonuç · i/N" biçiminde konum verir. Çapraz PDF modunda gezinme geçerli sohbetle sınırlıdır; diğer PDF'lerin toplamı etikette "(çapraz: X)" olarak gösterilir. **"Geçmişte ara…"** düğmesi kayıtlı tüm oturumları yerelde tarar (`sessions/` ana oturum dosyaları + `pdf_sessions/` PDF başına oturumlar; lz4/gzip/düz TOML okunur): önce geçerli sohbet, sonra dosyalar son kaydetme sırasına göre; rol, tarih, eşleşme sayısı ve alıntı içeren rapor seçilebilir ve tek düğmeyle panoya kopyalanabilir. Tarama tamamen yereldir — ağ kullanılmaz, API çağrısı yapılmaz, oturum dosyaları DEĞİŞTİRİLMEZ (bozuk dosyalar taşınmaz, yalnız raporda "okunamadı" bildirilir; uygulamanın açılış yükleyicisinden farkı budur). Sonuçlar ilk 200 eşleşmeyle sınırlandırılır ("ilk N sonuç gösteriliyor" notu ile). Bilinen sınırlama: eşleşme, mevcut Ctrl+F ile aynı `str.lower` kuralıyla bulunur; "İnceleme"deki noktalı İ, düz yazılmış "inceleme" ile eşleşmez — aranan biçimde yazılmalıdır.

**Embedding ayarları ve boşta bellek bırakma (işlik 5):** Anlam aramasının embedding modeli artık `config.toml` kök düzeyinde üç anahtarla ayarlanabilir (öncelik: ortam değişkeni > config > varsayılan): `embedding_threads` (1–16, varsayılan 2 — mevcut davranış), `embedding_batch_size` (1–512; verilmezse build'te 16 kullanılmaya devam eder) ve `embedding_idle_minutes` (0–120, varsayılan 10). Ortam değişkenleri: `PDFCHAT_EMBEDDING_THREADS`, `PDFCHAT_EMBEDDING_BATCH_SIZE`, `PDFCHAT_EMBEDDING_IDLE_MINUTES`. Batch ve thread ayarları disk cache kimliğine girmez: değerler değişse de var olan semantic indeks önbelleği geçerli kalır, yeniden build gerekmez; ayar verilmediğinde davranış birebir aynıdır. **Boşta bellek bırakma:** `embedding_idle_minutes` dakika boyunca hiçbir gönderim yapılmazsa (varsayılan 10; 0 = kapalı) embedding modelinin ONNX oturumu ve anlam çözümleyicisinin (intent resolver) oturumu belleğe bırakılır (yaklaşık 0,5 GB) — indeks vektörleri ve resolver şablon vektörleri korunur, sonraki soru veya build oturumu modeli otomatik ve sessizce yeniden yükler. Sayaç her gönderimde ve semantic kurulum/build başlangıcında yenilenir; uygulama kapanışında çözümleyici oturumu garantili bırakılır. Düşük bellekli makinelerde (2 çekirdek / 8 GB) uzun turlar arasında RAM boşalır, performans kaybı yalnız ilk sorgudaki model yükleme süresidir.

**Çevrimdışı ekstraktif yanıt ve base-URL (işlik 4):** Sağlayıcıya ulaşılamadığında (bağlantı/zaman aşımı/429/5xx) veya API anahtarı girilmemişken soru sorulduğunda uygulama, üretken model çağrılmadan **çevrimdışı ekstraktif yanıt** verir: seçki BM25 + yerel sorgu yanlılığıyla belgeden cümle cümle seçilir, sayfa numaraları fiziksel sayfadır ve kapsam notu yanıtın içindedir ("◉ Çevrimdışı ekstraktif yanıt…"). Kimlik doğrulama (401/403), TPM aşımı ve koşul hataları gibi kalıcı hatalar çevrimdışı yanıtla **gizlenmez**; gerçek hata gösterilir. Ayarla kapatma: `config.toml` içinde `offline_fallback_enabled = false` veya `PDFCHAT_OFFLINE_FALLBACK=0`. **Ollama base-URL:** Ollama uç noktaları artık `PDFCHAT_OLLAMA_BASE_URL` ortam değişkeninden veya `config.toml` içindeki `ollama_base_url` anahtarından okunur (öncelik: env > ayar > varsayılan `https://ollama.com`); örn. `PDFCHAT_OLLAMA_BASE_URL=http://localhost:11434` ile yerel Ollama sunucusu kullanılabilir. Şemasız adres `http://` ile tamamlanır; sondaki `/` kırpılır. Groq ve Cohere uç noktaları sabittir. Kullanım sayfası bağlantısı (`ollama.com/api/usage`) web bağlantısı olarak sabit kalır.

**Yerel belge haritası (200+ sayfa, işlik 3):** 200 ve üzeri sayfalık belgelerde soru-cevap bağlamı, tamamen yerelde kurulan bölüm→sayfa haritasıyla zenginleştirilir: numaralı başlıklar ("3.2 Deney Düzeneği") ve kısa büyük harfli satırlar bölüm başlangıcı sayılır. Harita bir kez kurulup kullanıcı veri klasöründe `cache/document_maps/` altına içerik parmak iziyle kaydedilir; sonraki koşularda oradan yüklenir — ağ kullanılmaz, ek API isteği yapılmaz. Seçilen sayfaların kapsadığı bölümler bağlamın başına tek satır özet olarak eklenir ("[Yerel belge haritası: … sayfa, … bölüm; seçki … sayfa → …]"); istek sayısı değişmez, tek ekonomik istek korunur, map-reduce kullanılmaz. Harita kurulumu bağlam seçimini asla engellemez: başarısızlık yalnız debug günlüğüne yazılır.

**Salt-okunur proje toleransı:** `--test`, projeyi konteynere salt-okunur bağlar; `check_project` bu durumda data/dist/documents klasörlerini önceden oluşturamadığında artık uyarıp sürdürür (ölümcül değil) — `--run` akışı belge/çıktı klasörlerini ortam değişkenlerinden (`PDFCHAT_DOCUMENTS_DIR`) alır. Betik her çalışma dizininden başlatılabilir; kendi klasörüne `cd` eder.

**Veri klasörü düzeni (data/system ve paket):** İlke: uygulamanın çalışma anında yazdığı/indirdiği her şey `/data` altındadır (HOME=/data/user); dağıtılan değişmez varlıklar paketin kendisinde yaşar.
- `data/system/config` — config.toml ve API anahtarları (uygulama yazar)
- `data/system/nltk_data` — punkt_tab + stopwords (imajda/AppImage'de gömülü; ilk açılışta gömülü kopyadan bir kez kopyalanır, gömülü kopya yoksa bir kez indirilir)
- `data/system/spacy` — **opsiyonel geçersiz kılma dizini** (varsayılan boştur). Cümle bölme modeli xx_sent_ud_sm, Docker/AppImage'de pip tekerleğiyle imaja gömülüdür (Dockerfile sha256 doğrulamalı kurar; site-packages'tan yüklenir — günlükteki "SpaCy xx_sent_ud_sm: yüklü" bunun kanıtıdır). Bu klasöre elle bir model konursa (örn. `pip install --target data/system/spacy xx_sent_ud_sm-...whl`, içinde config.cfg + meta.json olan `xx_sent_ud_sm/` klasörü oluşur) uygulama öncelikle oradan yükler; boşsa site-packages'a düşer.
- `data/system/fastembed` — FastEmbed cache (yedek yol; Docker/AppImage'de model imajla geldiğinden "yerleşik dosyalar" önceliklidir ve bu klasör kullanılmaz)
- `data/system/models` — GGUF modelleri (isteğe bağlı; boşsa regex fallback)
- `src/resources/tr` — Zeyrek/Zemberek sözlükleri, lisanslar (salt-okunur, kod sürümüyle birlikte dağıtılır; `data/system` boş olsa bile ilk açılışta yerel çözümleme bunlarla çalışır)

Zemberek/Zeyrek dosyalarının data/system yerine pakette olması bilinçlidir: sözlükler çözümleyici kodunun sürümüne bağlıdır (birlikte sürümlenmezse sessiz yanlış analiz riski), uygulama yazmaz (değişmez), ve ilk açılışta yazılabilir volume boş olsa da uygulama kendi varlıklarıyla tam çalışır.

AppImage, AppStream üstverisi (`usr/share/metainfo/pdf-chat.appdata.xml`) ile paketlenir; bundan sonraki üretimlerde appimagetool'un “AppStream metadata is missing” uyarısı çıkmaz. Üstverinin iyi biçimliliği yönetici testleriyle denetlenir; masaüstü girişi tek ana kategori bildirir.

ZIP'i **Windows'ta çıkardıysanız** yürütme bitleri kaybolur ve `./pdf-chat.sh` çalışmaz; Linux'ta `unzip pdf-chat-…zip` ile açın.

Bir güncellemeyi mevcut proje klasörüne uygularken `data/` klasörünüzü silmeyin: indirilmiş FastEmbed modeli, önbellekler ve kullanıcı ayarları burada kalır. Sonrasında `INSTALL_OPTIONAL=1 ./pdf-chat.sh --test && INSTALL_OPTIONAL=1 ./pdf-chat.sh --appimage && INSTALL_OPTIONAL=1 ./pdf-chat.sh --run` komutları yeniden denenebilir. Testlerde görüntü gerekmesi normaldir; son `--run` ise gerçek X11/XWayland masaüstü oturumu ister.

**Bu düzeltmenin doğrulaması:** Yerel Debian 13/Python 3.13/pytest 8 testinde ekransız aşamada 2.062 test geçti ve GUI dahil 793 test atlandı; Xvfb altındaki 90 dosya dört bağımsız grupta 2.855 test geçti. Hata veren 16 test ekransız atlanıp Xvfb'de ayrıca geçti. Betiğin aşama sırası, hata halinde durması ve tüm dosyaları kapsaması Docker taklidiyle; küçük ayrı bir örnekte gerçek pytest ve Xvfb ile doğrulandı. Kullanıcının Docker koşusunda zaman aşımına düşen dosya üç ayrı tekrarda da yeşildir.

**Kullanıcının gerçek makinesinde uçtan uca yeşil zincir (3.12.0 satırı, 9 Kasım 2026):** Debian 13 Docker'da `--test` ekransız **2.282 geçti / 866 atlandı**; Xvfb aşaması beş grupta 633 + 1.119 + 807 + 482 + 102 = **3.143 geçti** (4 atlanan). Tek uyarı, `test_local_actions` içindeki bilinen işçi-desenidir (`main thread is not in main loop`); ilgili test yeşildir. AppImage Docker içinde üretildi (`pdf-chat-3.12.0-x86_64.AppImage`, ≈515 MB squashfs); AppDir ve çıkarılmış AppImage duman testleri — import/Zeyrek/BM25 önbellek kimliği/yedek motor idf/başlangıç kontrolleri, OCR araçları ve Tk yıkıcı kuyruğu dahil — geçti; appimagetool ve runtime paket içi pinli kopyadan doğrulandı (indirme yok). `--run` ile Docker GUI penceresi açıldı; iki gerçek PDF yüklendi: 61 sayfalık belge (625 öge) ve 130 sayfalık işlenmiş tez (1.032 öge); BM25 yeni build'ler 1.182 parça (236,1 sn) ve 2.310 parça (249,6 sn) oldu; Arapça-yazılı yanıtlarda Noto Sans Arabic font yedeği çalıştı; oturumlar otomatik kaydedildi ve uygulama tertemiz kapandı. Pinli Argos paketleri (tr_en/en_tr/it_en) `data/system/translate` altına tek geçişte indi. Kapanışta sürmekte olan semantik indeks işi bilinen tasarımla ertelendi (sonraki açılışta sürer). Bu zincir öncesinde 5. koşum tek glif hatası (⧉, düzeltildi), 7. koşum testlerde yeşil ama AppImage aşamasına ulaşmamıştı; bu koşum ilk tam zincirdir. Bu doğrulama o makine, o belgeler ve o sağlayıcı içindir; başka donanım/belge/sağlayıcıya genellenmez.

## BM25 önbelleğinde kökleme ve indeksleme uyumluluğu

BM25 önbelleğinde artık yalnızca “Zeyrek etkin/etkin değil” durumu yeterli sayılmaz. Kayıttaki köklerin hangi işleyiciyle üretildiğini denetlemek için parça oluşturma ve tokenleştirme kodu, Türkçe küçük harf ve ek kuralları, ayarlar, Python/Unicode ve NLTK sürümü, paketli Zeyrek kodu ve sözlük dosyaları ile yüklü sözlük girdileri ve birkaç örnek kökleme sonucu üzerinden ihtiyatlı bir kimlik hesaplanır. Kimlik kurulumun başında ve sonunda karşılaştırılır; bilinen kimlik veya etkin analizci kurulum sırasında değişmişse indeks uygulanmaz. Kaydetme ve yeniden açmada da kimlik eşleşmelidir.

Eski **BM25 v4 iç biçimindeki** kayıtlar bu kimliği taşımadığı için ilk açılışta yeniden kurulur; uygun yeni kayıt yine `bm25_v7` dosya adıyla, **v5 iç biçiminde** yazılır. Bu aşama semantik indeksin tarifini değiştirmez; uyumlu semantik önbellek yeniden kullanılabilir. Kimlik kaynakları okunamıyor veya kullanılan analizci doğrulanamıyorsa BM25 araması bellekte normal çalışabilir, ancak BM25 disk önbelleği kullanılmaz/kaydedilmez. Şu anda etkin analizcilerden yalnız paketli `zeyrek_combined` tanınır; harici Zeyrek devre dışı bırakılmaz, yalnız onun BM25 disk önbelleği doğrulanamaz. Yerleşik ek-soyma yedeği de ayrı kimlikle desteklenir. FastEmbed ve spaCy kısıtlanmaz.

Bu parmak izi, güvenilir kaynaklı önbelleklerde kazara uyumsuzlukları azaltır; pickle güvenliği, atomik model görüntüsü, her sözcükte eşdeğerlik veya değişip tekrar eski durumuna dönen her değişikliğin yakalanması garantisi değildir. Önceden kurulmuş bellek indeksinin daha sonra değişen analizciyle tüm kullanım anları bu denetimle atomik değildir. Sözlüklerin ve kodun kontrolü ek zaman alır; büyük belgelerde ilk BM25 yeniden kurulum maliyeti de olabilir.

**Gerçek denemeler:** Kullanıcının PDF'sinden beş sayfalık geçici kopyada önceki BM25 önbelleği reddedilip gerçek bm25s/Zeyrek ile yeniden oluşturuldu; aynı anda semantik önbellek HIT oldu. Yeni BM25 kaydı ayrı süreçte HIT oldu ve örnek sorgu sonuçları eşleşti. Ayrıca 61 sayfalık kopyada gerçek bm25s/Zeyrek ile 1.182 parçalık indeks kuruldu; ayrı süreçte önbellek açıldı, beş sorgunun sonuç sıra/sayfaları ve kimlik eşleşti. Bu ortamda kurulum yaklaşık 14,1 sn, sonraki cache işçisi yaklaşık 0,72 sn sürdü; bunlar kullanıcının donanımına genellenemez. Ağ engellendi, ilk OCR ve otomatik indeks başlatma taklit edildi, orijinal PDF değişmedi. Testler tüm sorguların doğruluğunu kanıtlamaz; PDF, model ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb'de 84 test dosyası üç bağımsız grupta çalıştırıldı: **2.681 test geçti** (985 + 1.092 + 604); bir FastEmbed mean pooling uyarısı var. AppImage öz testine BM25 kimlikli önbellek denemesi eklendi; ilgili Python bölümü yerelde çalıştırıldı, ancak Docker daemon bulunmadığından yeni Docker testi ve AppImage üretimi yapılmadı. Canlı sağlayıcı denenmedi.

## İndeks önbelleği okunamadığında güvenli davranış

BM25 veya semantik önbellek okunurken hata oluşursa dosya artık **otomatik silinmez**. Okuyucunun açtığı eski dosya, hata işlenene kadar başka bir yazıcı tarafından aynı yolda yenisiyle değiştirilmiş olabilir; dosya yolunu körlemesine silmek yeni, geçerli kaydı da silebilirdi. Okuma hatası önbellek kaçırması olarak değerlendirilir. Geçerli belge işçisi indeksi başarıyla yeniden kurup kaydedebilirse mevcut dosya yeni kayıtla değiştirilir; yeniden kurulum veya kaydetme başarısız olursa eski/bozuk dosya kalır ve sonraki açılışta tekrar hata ve yeniden kurulum denemesi görülebilir. Kapatma/önbellek temizliği önceki sınırlamalarıyla ayrı çalışır.

Bu değişiklik pickle dosyalarının güvenliğini doğrulamaz: yalnız güvenilir önbellek dosyaları kullanılmalıdır. İşlemler arası kilit, dış programların değiştirmelerine karşı güvence, hatanın her zaman bozuk dosyadan kaynaklandığını saptama veya tüm yeniden kurulumların başarı garantisi sağlamaz. FastEmbed, spaCy, Zeyrek ve BM25 normal çalışmaya devam eder; model ya da API çağrısı eklenmez.

**Gerçek denemeler:** Önceki sürümde beş sayfalık geçici PDF kopyası için oluşturulmuş gerçek bm25s/Zeyrek ve FastEmbed önbellekleri açıldı. Kontrollü bir denemede her iki tür için eski okuma bekletilirken geçerli kayıt aynı yola atomik olarak yeniden yazıldı ve eski okumaya hata üretildi; yeni dosyalar yerinde kaldı ve gerçek indeks olarak tekrar açıldı. Ayrı denemede test kopyalarının iki önbelleği bilerek bozuldu; uygulama gerçek indeksleri yeniden kurdu ve kaydedilen ikisini de tekrar açtı. Önceki örnek sorgu sonuçlarıyla eşleşme kontrol edildi; bu genel cevap doğruluğu değildir. Ağ engellendi, ilk OCR ve otomatik indeks başlatma taklit edildi, kullanıcının orijinal PDF'si değiştirilmedi; PDF, test modeli ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb'de 83 test dosyası üç bağımsız grupta çalıştırıldı: **2.666 test geçti** (1.148 + 930 + 588). Docker daemon bulunmadığından bu aşamada Docker testi ve yeni AppImage üretimi yapılmadı; canlı sağlayıcı da denenmedi.

## BM25 ve semantik önbellek yazımında kayıt denetimi

BM25 ve semantik indeks işçileri tamamlanmış kayıtlarını önce kendilerine özel geçici dosyalara yazar. Son dosya adına geçmeden hemen önce, **aynı uygulama sürecinde** belge kaydı, yüklü metin, iş kimliği ve kurulu indeks bağı PDF kilidi altında birlikte denetlenir. Kayıt kapatılmış/değiştirilmişse veya daha yeni bir iş ya da farklı indeks yerini almışsa eski geçici dosya yayımlanmaz. PDF kapatılırken kayıt önce kaldırılır, ardından eşleşen disk indeksleri temizlenir; böylece eski işin bu iki işlem arasında yeni bir sonuç yayımlaması engellenir. Başka bir belge aynı sırada çalışabilir.

İki yazıcı artık aynı `.tmp` dosyasını paylaşmaz; her biri aynı dizinde özel, 0600 izinli geçici dosya kullanır ve hedefe atomik `os.replace` ile geçer. Normal hata veya ret durumunda geçici dosya silinmeye çalışılır; uygulama zorla sonlandırılırsa geçici dosya kalabilir. Üzerinde hassas metin bulunabilen önbellek şifrelenmez ve hâlâ güvenilir kaynaktan okunması gereken pickle içerir.

Bu denetim **süreçler arası kilit değildir**: aynı veri dizinini kullanan ayrı uygulama süreçleri, başka programlar ve doğrudan korumasız önbellek yazımları arasında sıralama veya eski dosyanın yeniden ortaya çıkmaması garanti edilmez. Dosya sistemindeki dış değişikliklere karşı atomik PDF görüntüsü oluşturmaz. Belleğe kurulum ile disk yazımı tek atomik işlem değildir; disk hatasında bellek indeksi kullanılabilir ama önbellek kaydedilemeyebilir. Kapatma temizliği mevcut yol/dosya bilgisine göre eşleşen dosyaları arar; PDF yolda değişmişse önceki sürümlerin tüm önbelleklerinin silindiği garanti edilmez. Aynı yol çok hızlı yeniden açılırsa temizlik yeni önbelleği de kaldırıp sonraki açılışta yeniden kurulum gerektirebilir.

**Gerçek denemeler:** Kullanıcının PDF'sinden alınan iki farklı beş sayfalık geçici kopyada, gerçek FastEmbed ve ayrı bir denemede gerçek bm25s/Zeyrek ile ilk belgenin cache yazımı test amacıyla bekletildi; arayüzden belge kapatılınca eski geçici cache yayımlanmadı, diğer belge tamamlanıp kaydedildi. FastEmbed denemesinde tek oturum paylaşıldı. Ayrı bir denemede önceki teslimin gerçek FastEmbed ve bm25s/Zeyrek ile oluşturduğu iki indeks, yeni sürümde aynı kopyada cache HIT ile açıldı; örnek sorgu sonuçları ve semantik kimlik eşleşti. Ağ engellendi, ilk OCR ve otomatik indeks başlatma taklit edildi, orijinal PDF değişmedi. Bu kontrollü denemeler tüm yarışları, bütün dosya sistemlerini veya arama kalitesini kanıtlamaz; PDF, test modeli ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb'de 82 test dosyası üç bağımsız grupta çalıştırıldı: **2.657 test geçti** (1.193 + 903 + 561); bir FastEmbed mean pooling uyarısı var. Docker daemon bulunmadığından bu aşamada Docker testi ve yeni AppImage üretimi yapılmadı; canlı sağlayıcı da denenmedi.

## Kapatılan veya değişen PDF'nin semantik işini bırakma

Paylaşılan FastEmbed oturumunda bir PDF kaydı kapatılır, metni değiştirilir veya aynı kayıt için yeni bir indeks işi başlatılırsa, sırada bekleyen eski iş belge sırasını beklemeye devam etmez. Aktif iş de embedding üretim adımları arasında kaydı kontrol eder ve eskimişse kalan üretimi bırakır; generator kapatılır, kısmi semantik indeks o kayda kurulmaz veya önbelleğe yazılmaz. İptal kontrolü iş parçacığına özgüdür: başka PDF'lerin geçerli indeksleri ve sorguları normal şekilde çalışmaya devam eder. FastEmbed veya spaCy kapatılmaz.

Bu **işbirlikçi** iptaldir; başlamış bir ONNX batch'i, modelin yüklenmesi ve kimlik dosyalarının taranması, tablo/metin hazırlığı ya da tokenizer/parça hazırlığının içi anında durdurulmaz. Model kilidini veya kurulum sırasını bekleme sırasında geçerlilik periyodik kontrol edilir; kesin bir süre garantisi yoktur. Dosyanın disk üzerindeki tüm değişimlerini yakalayan atomik bir anlık görüntü değildir. Belleğe kurulum ve disk yazımı ayrı adımlardır; işçinin disk yayımı yukarıdaki gibi aynı süreçteki kayıtla denetlenir.

İptal edilen son indeksin referansı bırakılırken başka bir iş başlıyorsa, ONNX belleği hemen geri dönmeyebileceğinden ikinci oturum açılması bellek tepesini artırabilir. Bunu azaltmak için uygulama penceresi **son doğrulanmış bir paylaşılan oturumu** pencerenin ömrü boyunca güçlü referansla tutar; dolayısıyla tüm PDF'ler kapatılsa bile model belleği uygulama kapanana veya referans başka oturumla değiştirilene kadar tutulabilir. Kimliği doğrulanamayan model paylaşılmaz ve bu amaçla elde tutulmaz. Tek oturum veya sabit bellek kullanımı her yarışta/konfigürasyonda garanti edilmez.

**Gerçek iptal denemesi:** Kullanıcının PDF'sinden alınan iki farklı beş sayfalık geçici kopya ve gerçek yerel FastEmbed ile birinci işin ilk embedding sonucu test amacıyla bekletildi; kayıt kaldırıldıktan sonra ilk iş durdu, kısmi indeks/cache kurulmadı ve ikinci belge aynı tek oturumla 119 embedding girdisini tamamladı. İki generator kapandı. Önceki gerçek 61 sayfalık semantik önbellek, aynı kurulum tarifi korunarak yeniden açıldı (cache HIT); 1.182 vektör ve beş sonuç kontrol edildi. Bu testlerde ağ engellendi; ilk OCR ve otomatik indeks başlatma taklit edildi, orijinal PDF değiştirilmedi. Test zamanlaması kontrollüdür; bütün donanımlar ve yarışlar için garanti değildir. PDF, model ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb'de 81 test dosyası üç bağımsız grupta çalıştırıldı: **2.645 test geçti** (1.181 + 876 + 588); bir FastEmbed mean pooling uyarısı var. Docker daemon bulunmadığından bu aşamada Docker testi ve yeni AppImage üretimi yapılmadı; canlı sağlayıcı da denenmedi.

## Birden fazla PDF için paylaşılan FastEmbed oturumu

Birden fazla yüklü PDF, aynı yapılandırma ve doğrulanmış embedding kimliği kullanıyorsa aynı FastEmbed/ONNX oturumunu ve kesmesiz tokenizer kopyasını paylaşır. **Her PDF'nin parçaları, sayfa eşlemesi, vektörleri, kaynak kayıt bağı ve disk önbelleği ayrı kalır.** Yeni bir belge aynı modeli kullanmadan önce model/işleyici kimliği yeniden hesaplanır; farklı veya doğrulanamayan kimlikte mevcut oturum paylaşılmaz. Kimliği doğrulanamayan modelin normal bellek içi araması kapatılmaz, ancak disk önbelleği kullanılmaz.

Aynı oturumun arka plandaki belge indeks kurulumları, aynı anda büyük tokenizer kopyaları oluşturmamak için **sırayla** yapılır. Sırada bekleyen kayıt kapanır veya değişirse, işleme başlamadan önce yeniden kontrol edilip eski kayıt için dizin kurulmaz. Model çıkarımı eşzamanlı kullanıcılar arasında kısa adımlarla korunur; bu nedenle sorgular veya model kimliği kontrolü bekleyebilir. FastEmbed ya da spaCy devre dışı bırakılmaz; hızlanma veya sabit bellek sınırı garanti edilmez. Havuz zayıf referans kullanır; ancak uygulama penceresi son doğrulanmış paylaşılan oturumu yukarıda açıklandığı gibi güçlü referansla da tutar. Bellek serbest bırakılsa bile işletim sistemine hemen dönmeyebilir.

**İlk açılış maliyeti:** Güvenli tokenizer'ın kullanımı dizin kurma kodunu değiştirdiğinden, önceki sürümlerin kayıtlı semantik uyumluluk parmak izleri ihtiyatlı olarak eşleşmez. İlk açılışta eski semantik dizinler güncel modelle arka planda **bir kez yeniden kurulabilir**; büyük PDF'lerde bu yavaş olabilir. BM25 önbelleği bu sebeple değiştirilmez. Model güncellemeleri de yeni oturum veya yeniden kurulum gerektirebilir; bir SHA parmak izi atomik görüntü veya imza değildir.

**Gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinden oluşturulan, birbirinden farklı iki beş sayfalık geçici kopya arayüzde gerçek yerel FastEmbed ile indekslendi. İki işçi bir model oturumu kullandı; iki dizinin içerikleri ayrıldı, eşzamanlı sorgular tamamlandı ve iki önbellek aynı oturumla yeniden açıldı. Bu deneyde süreç en yüksek RSS değeri yaklaşık 1,29 GiB idi. İlk denemelerde tek model paylaşımına rağmen eşzamanlı/ardışık tokenizer kopyaları yaklaşık 2 GB bellek sınırında işlemi sonlandırdı; tokenizer'ı yeniden kullanma ve kurulumları sıraya alma sonrasındaki deneme başarılı oldu. Ayrıca önceki sürümden beş sayfalık v3 önbellek uyumsuz sayılarak yeniden kuruldu ve sorgu sonuçlarının sıra/sayfaları önceki sonuçlarla eşleşti.

Ayrıca 61 sayfalık tek PDF'nin önceki sürüm vektörleri ile yeniden kurulmuş 1.182 parçanın `float32` vektör değerleri birebir karşılaştırıldı; beş sonuçlu sorgunun sırası ve sayfaları da eşleşti. Ağ engellendi, orijinal PDF değişmedi; ilk OCR ve otomatik indeks başlatma taklit edildi. Bu sınırlı deneme her donanımda bellek başarısını, gerçek OCR'ı, tüm sorguların anlamsal doğruluğunu veya birden çok tam boy PDF'nin performansını kanıtlamaz. PDF, model ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 80 test dosyası üç grupta çalıştırıldı: **2.636 test geçti** (1.127 + 914 + 595); FastEmbed mean pooling uyarısı sürüyor. Docker, yeni AppImage ve canlı sağlayıcı bu aşamada denenmedi.

## Semantik önbellekte daha kompakt vektör kaydı

Semantik dizin vektörleri kaydedilirken Python sayı listelerine dönüştürülmek yerine bağımsız, bitişik **float32 NumPy dizisi** olarak yazılır. Kayıt öncesi matris boyutu ve sonlu değerler doğrulanır; kullanılmayan yinelenmiş sayfa metni artık önbelleğe eklenmez. Arama modeli, vektör üretimi, FastEmbed/spaCy ve önceki uyumluluk doğrulamaları değiştirilmez. İşlem kaydedilen vektörlerin kopyasını alır; indeksin daha sonra değişmesi alınmış kopyayı değiştirmez. Bu, kaynak kayıt/metin/dosya değişimlerini atomik olarak engelleyen veya önbelleği kötü niyetli değişikliklere karşı doğrulayan bir mekanizma değildir.

Önceki kimlikli **v3 liste biçimindeki** önbellekler uyumluluk parmak izi eşleşirse okunabilir; önceki kurulum tarifi dahil parmak izi uyuşmazsa veya kimlik yoksa dizin yeniden kurulur. Var olan uyumlu liste biçimli dosya yalnız okununca kendiliğinden küçültülmez; dizin yeniden kaydedildiğinde yeni biçim kullanılır. Önbellek hâlâ pickle içerir ve yalnız güvenilir kaynaklardan kullanılmalıdır.

**Ölçüm ve gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyası, gerçek yerel FastEmbed ve arayüz işçisiyle 1.182 parçaya/1.956 embedding girdisine işlendi; yeni önbellek ayrı süreçte tekrar açıldı. Sorgunun beş sonucunun sıra/sayfaları ve kayıtlı `float32` vektörler birebir eşleşti. Aynı gerçek dizin eski liste biçiminden yeni biçime kaydedildiğinde dosya 5.110.354 bayttan 2.346.704 bayta indi (bu belge için yaklaşık %54 daha küçük). 2.000 × 384'lük ayrı sentetik testte yalnız Python `tracemalloc` ile izlenen kayıt+pickle tepe ayırması 33.937.515'ten 7.836.883 bayta düştü; bu toplam süreç RAM'i değildir. 61 sayfalık yeni kurulumda 5 saniyelik aralıklarla gözlenen süreç RSS tepe değeri yaklaşık 1,24 GiB idi. Değerler makine, belge ve anda yürüyen işlere bağlıdır; genel hız veya toplam bellek garantisi değildir.

Ağ engellendi ve orijinal PDF değişmedi. İlk OCR ve otomatik indeks başlatma taklit edildi; anlamsal doğruluk, her olası sorgu ve gerçek sağlayıcı ölçülmedi. Önceki kimlik uyumsuzluğu denemesi de tam belgede yeniden kurmayı doğruladı. PDF, model ve önbellek ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 79 test dosyası üç grupta çalıştırıldı: **2.626 test geçti** (1.127 + 859 + 640); FastEmbed mean pooling uyarısı devam ediyor. Docker, yeni AppImage ve canlı sağlayıcı bu aşamada denenmedi.

## Semantik dizin ve FastEmbed sürüm uyumluluğu

Semantik disk önbelleği artık yalnız kaydedildiği embedding işleyicisiyle uyumluysa kullanılır. Dizin kurulurken ve tekrar açılırken varsayılan FastEmbed modelinin ONNX ağırlıkları ve tokenizer/yapılandırma dosyaları, yüklenmiş tokenizer ayarları, backend sınıfı, FastEmbed/ONNX Runtime/tokenizers/NumPy sürümleri, parçalayıcı ve dizin kurma algoritması ile üç sabit deneme vektöründen bir uyumluluk parmak izi oluşturulur. Uyuşmayan **veya eski kimliksiz** semantik önbellek kullanılmaz; dizin güncel modelle arka planda yeniden kurulur. Uyumsuzlukta önceden açılmış model oturumu tekrar kullanılır. BM25 ve FastEmbed normal çalışmaya devam eder.

Güncel model kimliği oluşturulamıyorsa veya kurulum sırasında değişirse, o oturumdaki semantik arama kullanılabilir ancak vektörleri disk önbelleğine kaydedilmez. Eski önbelleğin ilk yeniden kurulması özellikle büyük PDF'lerde zaman ve işlem gücü gerektirir. Önbellek kontrolü de modeli açar, model dosyalarını okur ve kısa denemeler çalıştırır; kaynak ve bellek kullanımı önceki, modeli geç yükleyen cache yolundan yüksek olabilir. Küçük sayısal farklar veya paket sürümü değişimi ihtiyatlı biçimde gereksiz yeniden kuruluma yol açabilir.

Bu kontrol, **yanlışlıkla farklı model/işleyiciyle vektörleri karıştırmayı azaltır**; anlamsal arama doğruluğunu, bütün olası girdilerde eşdeğerliği veya değişmez atomik model görüntüsünü kanıtlamaz. Dosya SHA'ları imza değildir. Diskteki Python pickle önbelleği güvenilmeyen dosyalarla değiştirilmemelidir; uyumluluk parmak izi kötü niyetli pickle'a karşı güvenlik sınırı değildir. FastEmbed'in mean pooling kullanımını değiştirmez veya FastEmbed/spaCy'yi kısıtlamaz.

**Gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinden oluşturulan beş sayfalık geçici kopya, gerçek yerel MiniLM/FastEmbed ve arayüz işçisiyle 96 parçaya indekslendi. Ayrı süreçte önbellek yeniden açıldı; beş sonuçlu sorgunun sıra ve sayfaları aynıydı. Önbelleğin kimliği bilerek değiştirilince eski vektörler yerine aynı model oturumuyla yeniden kuruldu ve sonuç sırası eşleşti. Ağ engellendi, orijinal PDF değişmedi; başlangıç OCR ve otomatik indeks başlatma taklit edildi. Bu küçük deney genel anlamsal doğruluğu ölçmez. 61 sayfanın tamamıyla yapılan ilk ayrı deneme yaklaşık 2 GB bellekli bu test ortamında sonlandırıldı; gereksiz tokenizer kopyası kaldırıldıktan sonra yukarıdaki sonraki denemede tam belge yeniden sınandı. PDF/model/önbellek ZIP'e dahil değildir. Debian 13/Python 3.13/Xvfb altında 78 test dosyası üç grupta çalıştırıldı: **2.618 test geçti** (1.127 + 859 + 632); son grup FastEmbed'in mean pooling uyarısını verdi. İlk denemede Poppler eksikliğiyle atlanan iki OCR testi, Poppler kurulduktan sonra son grup tekrarında geçti. Docker, yeni AppImage ve canlı sağlayıcı bu aşamada denenmedi.

## Büyük sayfa penceresindeki fark adayının çevresi

`PDF sayfa pencere farkı: 20 | 120-170 | 125-175` veya onun aday devamı raporunda, ilgilendiğiniz satırın altındaki **`PDF pencere fark bağlamı: ...`** komutunu aynen gönderin. Bu komut seçili adayı yeniden doğrular ve **yalnız adayın bulunduğu belgedeki** aynı fiziksel sayfadan en fazla iki önceki ve iki sonraki yüklü metin satırını gösterir. Sayfa başı ve sonunda gösterim doğal olarak daralır; başka sayfaya geçmez. Çevre, daha önce karşılaştırılan pencerenin **dışına çıkabilir**; fark değerlendirmesi ise hâlâ yalnız seçilen pencerelere aittir.

Satır başına ilk **160 Unicode kod noktası** Python `repr` gösterimindedir. Seçili aday uzunsa önceki özellikteki `PDF pencere fark satırı` komutuyla devamı açılabilir; **uzun komşu satırların devamı bu bağlam raporunda açılamaz.** Komşular fark adayı olmak veya diğer belgede hizalı bir karşılığa sahip olmak zorunda değildir. Sayfa/satır hizalaması otomatik yapılmaz; gerçek değişiklik, anlamsal ya da görsel/OCR doğruluğu kanıtlanmaz.

Aynı pencere raporu parmak izi, aday sırası ve **iki sayfanın tam yüklü metni** (pencere dışı dahil) doğrulanır; arayüzde ayrıca sıralı belge yolu/adı ve bilinen kimliği bağlanır. Programatik `context_window_diff_line` kullanımında belge bağı için `binding` gereklidir. SHA imza veya atomik görüntü değildir; kimliği bilinmeyen dosyanın disk bütünlüğü kanıtlanamaz. Bilinen her PDF başta ve sonda hash'lenir; dosya/kayıt değişimi veya iptalde kısmi rapor gösterilmez. Tek işlemin bitmesini beklerken iptal gecikebilir. Çevrimiçi istek veya yeni OCR yapılmaz; metin sohbet geçmişinde kalıp daha sonraki normal istekte sağlayıcıya gönderilebilir.

**Gerçek belge denemesi:** 61 sayfalık PDF'nin iki geçici kopyasında 403 satırlı 20. sayfalar üzerinde tek satırlı pencereler seçildi. Aday ve pencere dışındaki dört komşusu arayüzde yüklü metne karşı birebir doğrulandı; aynı sayfada pencere dışı metin veya disk kopyası değiştirilince eski komut reddedildi. Orijinal değişmedi ve ağ engellendi; ilk OCR/indeks başlangıcı taklit edildi. Bu deneme bütün farkların veya OCR/görsel doğruluğun kanıtı değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 77 test dosyası üç grupta çalıştırıldı: **2.598 test geçti** (1.127 + 859 + 612). Son grup bir uyarıyla geçti; tekrarında FastEmbed 0.7.4 ilgili modelin eski CLS yerine mean pooling kullandığını bildirdi. Bu sürümde model veya pooling değiştirilmedi; sürüm geçişlerinde vektör/dizin uyumluluğu ayrıca değerlendirilmelidir. Docker, yeni AppImage ve canlı sağlayıcı bu aşamada denenmedi.

## Büyük sayfa penceresindeki uzun fark satırları

İki PDF yükleyip `PDF sayfa pencere farkı: 20 | 120-170 | 125-175` gibi bir komutla rapor alın. Gösterilen bir fark adayı 160 Unicode kod noktasını aşıyorsa satırın altında verilen **`PDF pencere fark satırı: ...`** komutunu aynen gönderin. Aynı pencere ve aday, 161. kod noktasından başlayarak her seferinde en fazla **2.000 Unicode kod noktası** ile açılır. Daha fazla metin varsa bir sonraki parça için yeni komut üretilir. Aday devamıyla önce gösterilmeyen adaylara da ulaşıp uzun satır bağlantılarını kullanabilirsiniz. Sonu satırı aşan aralık satır sonunda kesilir; başlangıcı satır dışındaysa reddedilir.

Parçalar önceki pencere raporunun SHA parmak izini doğrular; aynı fiziksel sayfaların tam yüklü metnini, her iki pencereyi, aday sırasını ve arayüzde sıralı belge yolu/adını/bilinen yükleme kimliğini bağlar. Programatik `slice_window_diff_line` kullanımı belge bağını ancak `binding` verilirse sağlar. SHA gizli anahtarlı imza ya da atomik disk görüntüsü değildir; kimliği bilinmeyen dosyanın disk bütünlüğü kanıtlanamaz. Her parça için bilinen iki dosya başta ve sonda okunarak hash'lenir; iptal veya kayıt/disk değişikliğinde kısmi alıntı gösterilmez. Tek bir işlem sırasında iptal gecikebilir.

Çıktı Python `repr` gösterimidir; kaçışlar ve tırnaklar ham PDF baytı değildir, birleşik Unicode karakterleri bölünebilir. Otomatik sayfa/satır hizalaması, gerçek değişiklik ve OCR/görsel doğruluk garantisi yoktur. Çevrimiçi çağrı veya yeni OCR yapılmaz; alıntı sohbet geçmişinde kalabilir ve sonraki normal istekte sağlayıcıya gönderilebilir.

**Gerçek belge denemesi:** 61 sayfalık PDF'nin iki geçici kopyasında 20. sayfaya test metinleri eklendi; her yüklenmiş sayfa 404 satır, incelenen uzun satır 2.516 kod noktası içerdi. Arayüzde önizleme ve iki parça birleştirilerek yüklü satır birebir doğrulandı; pencere dışındaki aynı sayfa metni ve ayrı olarak disk kopyası değişince eski komut reddedildi. Orijinal değişmedi, ağ engellendi; ilk OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğunu veya tüm farkların saptanmasını kanıtlamaz. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 76 test dosyası üç grupta çalıştırıldı: **2.582 test geçti** (1.127 + 814 + 641). Docker, yeni AppImage ve canlı sağlayıcı bu aşamada denenmedi.

## Büyük sayfa penceresinde doğrulamalı aday devamı

`PDF sayfa pencere farkı: 20 | 120-170 | 125-175` raporunda 20'den fazla fark satırı adayı varsa, rapordaki **`PDF sayfa pencere devamı`** komutunu aynen göndererek sonraki en fazla 20 adayı alın. Her 20'li grupta iki belgede de aday varsa ikisine de yer ayrılmaya çalışılır. Üretilen ardışık komutlarla devam edildiğinde aynı doğrulanmış pencere raporunun adayları tekrar etmeden gösterilir; farklı aralıkları elle girmek veya önceki komutu tekrar kullanmak tekrara yol açabilir.

Devam parmak izi iki belgenin seçili fiziksel sayfalarının **tam yüklü metinlerini** — pencere dışı satırlar dahil —, iki pencere aralığını, sayfa sayılarını, algoritmik blokları ve tüm aday sırasını kapsar. Arayüz ayrıca sıralı belge yollarını, adlarını ve bilinen yükleme SHA kimliklerini bağlar. Bunlardan biri değişirse önceki devam reddedilir; yeni ilk rapor alın. Programatik `compare_page_windows` çağrısında belge yolu/adı/kimliği yalnız `binding` verilirse bağlanır. Parmak izi dijital imza veya atomik dosya görüntüsü değildir; gizli anahtarı yoktur ve tahmin edilebilir kısa metinler sınanabilir. Kimliği bilinmeyen dosyanın disk bütünlüğü kanıtlanamaz ve uyarı verilir. Pencere sınırlarının değişmesi yeni bir karşılaştırmadır, aynı devam değildir.

Bu devam **aday satırları** içindir: satırların ilk 160 kod noktası gösterilir; uzun satırların kalan karakterleri için ayrı satır devam komutu kullanılır. Sayfalar 500.000 kod noktası/30.000 satır, her pencere 30.000 kod noktası/300 satır sınırında kalır. Tekrarlı veya taşınan satırlar algoritmayı yanıltabilir; eşitlik, görsel doğruluk veya gerçek sürüm sırası kanıtlanmaz. Her devamda fark yeniden hesaplanır, bilinen her PDF iki kez tamamen hash'lenir; gecikme ve iptalde tek işlem bitene dek bekleme olabilir. Alıntılar geçmişte kalıp sonraki çevrimiçi isteğe gönderilebilir. İşlem yeni OCR veya üretken model çağrısı yapmaz.

**Gerçek belge denemesi:** 61 sayfalık PDF'nin iki geçici kopyasında 403 satıra ulaşan 20. sayfaların 21'er satırlık pencereleri karşılaştırıldı. Arayüzde 42 aday 20 + 20 + 2 olarak, tekrarsız ve yüklenmiş metindeki satır numaralarıyla alındı. Pencere dışındaki aynı sayfa metni ve ayrı olarak disk kopyası değiştirilince eski devam reddedildi. Orijinal değişmedi; doğrulanmış yerel token önbelleği kullanıldı, ağ engellendi ve ilk OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu veya tüm farkların saptanması testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 75 test dosyası üç grupta çalıştırıldı: **2.563 test geçti** (949 + 937 + 677). Docker komutu bu ortamda bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## İki büyük sayfada seçili satır pencerelerinin farkı

`PDF sayfa farkı: 20`, sayfanın tamamı 300 satırı veya 30.000 karakteri aşarsa güvenlik için reddeder. Böyle durumlarda iki PDF yükleyip **`PDF sayfa pencere farkı: 20 | 120-170 | 125-175`** gibi açık bir komut gönderebilirsiniz. İlk aralık belge 1'in, ikinci aralık belge 2'nin aynı fiziksel sayfasındaki yüklü metin satırlarıdır. Her iki uç dahildir, numaralar 1'den başlar; iki aralık farklı seçilebilir. Bunlar basılı satır numaraları veya görsel koordinatlar değildir. Sayfa ayırma sırasında sayfa başı/sonu boşlukları kaldırılır; pencere içindeki boşluklar ve boş satırlar korunur.

Her seçili pencere en fazla **300 satır ve 30.000 Unicode kod noktası** olabilir; sayfanın tamamı belge başına en fazla 500.000 kod noktası ve 30.000 satırla sınırlıdır. Belgelerin sayısı ve fiziksel sayfa sınırları denetlenir; boş veya OCR hata işaretli sayfa reddedilir. Seçilen aralık gerçek satır sayısını aşarsa işlem kesilir ve iki sayfanın satır sayıları bildirilir; aralık sessizce daraltılmaz.

`SequenceMatcher` yalnız seçili pencereleri karşılaştırır. Eşitlik sonucu **yalnız bu pencerelere** aittir; sayfanın geri kalanını değerlendirmez. Farklar satır adaylarıdır; en fazla 20 satır gösterilir, iki tarafta da varsa yer paylaştırılır. Her satırın ilk 160 kod noktası `repr` gösteriminde sunulur. Fazla aday varsa rapor bunu belirtir ve yukarıda açıklanan doğrulamalı aday devamını verir; daha küçük pencereler de denenebilir, ancak pencere sınırları değişince algoritmanın eşleştirmesi de değişebilir. Gösterilen her aday için çevre komutu, uzun adaylar için ayrıca karakter devam komutu verilir. Farklı pencere raporlarının birleştirilmeleri eksiksiz fark tespiti garanti etmez.

Pencereler elle seçilir; sayfa kaymaları, taşınmış veya tekrarlanan satırlar yanıltıcı sonuçlara yol açabilir. Eşitlik ve fark adayları görsel, anlamsal veya OCR doğruluğu ve gerçek sürüm sırası kanıtı değildir. İşlem yereldir; yeni OCR veya üretken model çağrısı yapmaz. Kimliği bilinen her dosya başta ve sonda tamamen hash'lenir; yükleme kaydı değişimi veya iptalde kısmi alıntı gösterilmez. Bilinmeyen kimlikte disk bütünlüğü kanıtlanamaz; kontroller atomik değildir ve SHA imza değildir. **Alıntılar sohbet geçmişinde kalabilir ve sonraki çevrimiçi isteğe gönderilebilir.** Büyük dosyalarda tam okumalar gecikme yaratabilir.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin iki geçici kopyasının 20. sayfasına farklı test satırları eklendi; her iki yüklü sayfa 403 satır içerdi. Tam sayfa farkı sınır nedeniyle reddedilirken 244–264 penceresi iki test satırını doğru yüklü satır numaralarıyla gösterdi. Sonrasında bir disk kopyası değiştirilince işlem reddedildi. Orijinal değişmedi, doğrulanmış yerel token önbelleği kullanıldı ve ağ engellendi; ilk otomatik OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu veya genel fark başarısı testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 74 test dosyası üç grupta çalıştırıldı: **2.544 test geçti** (949 + 937 + 658). Docker komutu bu ortamda bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Fark çevresindeki uzun komşu satırlar

`PDF sayfa farkı: 20` raporunu aldıktan sonra `PDF fark bağlamı` şablonuna bir fark adayı numarası yazın. Çevre raporunda aynı belgedeki **önceki/sonraki en fazla iki satırdan** biri 160 Unicode kod noktasından uzunsa, altındaki `PDF fark çevresi satırı` komutunu aynen gönderin. Uygulama komşu satırın sonraki en fazla 2.000 kod noktasını gösterir; gerekirse yeni devam komutu verir. Seçili fark adayının kendi uzun satırı içinse mevcut `PDF fark satırı` komutu kullanılır.

Komşunun yüklü metin satırı numarası komuta dahildir; belge tarafı seçili fark adayından belirlenir. Yalnız aynı fiziksel sayfada, seçili adayın en fazla iki öncesi veya iki sonrasındaki komşuya izin verilir. Komşu satırın kendisi fark adayı olmayabilir; bu işlem diğer belgeyle satır hizalaması yapmaz. Sayfa numaraları fiziksel sayfa, satır numaraları yüklü metin konumudur. İlk önizleme ve parçalar `repr` biçimindedir; tırnaklar ve kaçışlar gösterime aittir, kod noktaları birleşik görsel karakterleri bölebilir.

Her istekte seçili aday ve çevresi, iki yüklü sayfanın metni, aday sırası ve belge bağı için parmak izi yeniden doğrulanır. Kimliği bilinen PDF'ler işlem başında ve sonunda tamamen hash'lenir; dosya veya kayıt değişiminde ve iptalde kısmi alıntı gösterilmez. Bu SHA imza veya atomik dosya görüntüsü değildir; kimliği bilinmeyen dosyanın disk içeriği doğrulanamaz ve uyarı gösterilir. Büyük dosyalarda iki tam okuma gecikme yaratabilir. İşlem yeni OCR veya çevrimiçi üretken istek yapmaz. **Alıntı ve komutlar geçmişte kalıp sonraki normal istekte sağlayıcıya gönderilebilir.**

**Gerçek belge denemesi:** 61 sayfalık PDF'nin iki geçici kopyasının 20. sayfasına aynı uzun komşu satır ve farklı kısa satırlar eklendi. Tk arayüzünde fark adayı olmayan, iki metinde eşit 2.569 kod noktalı komşu satırın 160 kod noktalı önizlemesi ve iki devam parçası birebir yeniden birleştirildi. Disk kopyası değişince eski komut reddedildi; orijinal değişmedi. Doğrulanmış yerel token önbelleği kullanıldı, ağ engellendi ve ilk OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu testi değildir; PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 73 test dosyası üç grupta çalıştırıldı: **2.525 test geçti** (949 + 920 + 656). Docker komutu bu ortamda bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Fark bloğundaki uzun satırları açma

Fark bloğunda veya blok devamında görünen **her satırın** küresel fark adayı numarası gösterilir. Bir satır 160 Unicode kod noktasını aşıyorsa, altındaki `PDF fark satırı` komutunu aynen göndererek kalan bölümünü en fazla 2.000 kod noktalı parçalar halinde alabilirsiniz. Bu, başlangıçta seçili olmayan ve diğer belgeye ait uzun fark satırlarında da çalışır. Gösterilmeyen satırlar için önce ilgili blok devamını açın. Aday numarası, belge 1 ve belge 2 fark adaylarının ortak sırasıdır; yüklü metindeki satır numarasıyla karıştırılmamalıdır.

Satırın belge/satır–aday eşlemesi, bağlanmış aday sırası ve algoritmik blok sınırlarıyla yeniden doğrulanır; eşleşme bozuksa bağlantı üretilmez. Satır isteği de iki PDF'nin yüklenmiş kayıtlarını ve bilinen disk kimliklerini denetler; yanlış kimlik veya değişiklikte kısmi metin gösterilmez. SHA gizli imza değildir, kontrol atomik değildir ve bilinmeyen kimlikte disk bütünlüğü doğrulanamaz. Her istekte bilinen PDF'ler ikişer kez okunur; gecikme olabilir. Önceki sürümün V4 parmak izi biçimi değiştirilmedi. Unicode kod noktaları görsel birleşik karakterleri bölebilir; `repr` kaçışları görülebilir. Bu işlem yeni OCR veya çevrimiçi üretken istek yapmaz. Çok sayıda uzun satır ve komut sohbet geçmişini büyütebilir; geçmiş daha sonra çevrimiçi isteğe eklenirse alıntılar ve komutlar da gönderilebilir.

**Gerçek belge denemesi:** 61 sayfalık PDF'nin iki geçici kopyasına fiziksel 20. sayfada uzun test satırları eklendi. Tk arayüzünde belge 2'nin blok devamındaki, başlangıçta seçili olmayan satırın komutu alındı; dönen parça yüklü metinle birebir karşılaştırıldı. Disk kopyası değiştirilince eski komut reddedildi. Orijinal değişmedi, doğrulanmış yerel token önbelleği kullanıldı ve ağ engellendi; ilk OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu veya tüm belge farklarının doğruluğu testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 72 test dosyası üç grupta çalıştırıldı: **2.509 test geçti** (940 + 917 + 652). Docker komutu bu ortamda bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Fark bloğunun gösterilmeyen satırları

`PDF fark bloğu` raporunda bir belgenin blok satırları 10'u aşarsa, gösterilen aralığın altında o belge için **önceki** ve/veya **sonraki blok satırları** komutu verilir. Komutu aynen göndererek aynı algoritmik bloğun yalnız seçilen belge tarafındaki en fazla 10 satırını daha görebilirsiniz. Seçili adayın tarafındaki ilk pencere bloğun ortasında başlayabileceğinden, gerekirse önceki komutunu da izleyin. Aralıklar 1'den başlayan **blok içi sıralardır**; rapordaki `Satır` numaraları ise yüklü sayfa metnindeki satırlardır.

Üretilen komutlar tek yönde izlenirse komşu pencereler arasında atlama veya tekrar olmaz. Yön değiştirmek ya da aralıkları elle değiştirmek daha önce görülen satırları tekrar gösterebilir. Başlangıcı bloğun dışında olan veya o tarafta hiç satır bulunmayan istek reddedilir; sonu bloğu aşan geçerli bir aralık son satırda kesilir. Boş taraf için devam komutu verilmez.

Her satır hâlâ ilk **160 Unicode kod noktası** ile özetlenir ve Python `repr` biçiminde gösterilir. Blok devamı uzun satırları kendi içinde bütünüyle göstermez; bunun yerine her görünen uzun fark satırı için ayrı satır devam komutu verir. Bloklar `SequenceMatcher` adaylarıdır; iki belge satırlarının birebir eşleştiği veya gerçek değişiklik olduğu çıkarılamaz.

Parmak izi seçili sayfa metinlerini, aday sırasını ve blok sınırlarını kapsar; arayüz belge yolu/adı ve bilinen yükleme kimliklerini de bağlar. Fark yeniden hesaplanır ve bilinen her PDF her istekte iki kez tamamen hash'lenir. Uyuşmazlık veya iptalde kısmi alıntı gösterilmez; bilinmeyen kimlikte disk bütünlüğü kanıtlanmaz ve uyarı verilir. SHA imza veya atomik dosya görüntüsü değildir. İptal süren tek dosya bloğu veya eşleştirme boyunca gecikebilir. **Alıntılar ve komutlar sohbet geçmişinde kalıp sonraki normal isteğe eklenebilir.** Devam işlemi yeni OCR veya çevrimiçi üretken istek yapmaz.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin iki geçici kopyasında 20. sayfaya farklı 25'er test satırı eklendi. Tk arayüzündeki belge 2 blok devamının 11–20. satır önizlemeleri yüklenen metinle karşılaştırıldı; önceki aralığın tekrarlanmadığı ve disk kopyası değiştirildiğinde komutun reddedildiği doğrulandı. Orijinal değişmedi; doğrulanmış yerel token önbelleği kullanıldı ve ağ engellendi. İlk otomatik OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu veya gerçek sürüm ilişkisi testi değildir; PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Python 3.13/Xvfb altında 71 test dosyası üç grupta çalıştırıldı: **2.501 test geçti** (940 + 917 + 644). İlk üçüncü grupta iki OCR testi Türkçe Tesseract verisi eksikliğinden atlandı; veri kurulduktan sonra üçüncü grup yeniden çalıştırıldı ve 644 testin tamamı geçti. Docker komutu bu ortamda bulunmadığı için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## İki PDF'de bir fark adayının algoritmik bloğu

İki PDF yüklüyken `PDF sayfa farkı: 20` raporunu alın. Raporun **`PDF fark bloğu`** şablonunda `<aday no>` yerine istediğiniz fark adayı numarasını yazıp komutu gönderin; 64 haneli parmak izini aynen koruyun. Sonuç, `difflib.SequenceMatcher` algoritmasının seçili adayı yerleştirdiği tek fark bloğundaki satırları **belge 1 ve belge 2 başlıkları altında ayrı ayrı** gösterir. Bir tarafta blok satırı yoksa bu açıkça belirtilir. `replace`, `insert`, `delete` etiketleri algoritmanın sıralı iki girdiye uyguladığı işlem adlarıdır; belgelerin eski/yeni sürüm olduğunu göstermez.

Bunlar satırların birebir veya anlamsal eşleştiğini, gerçek belge değişikliği olduğunu ya da görsellerin farklı olduğunu kanıtlamaz. Tekrarlanan veya taşınan satırlar eşleştirmeyi yanıltabilir; sayfalar otomatik hizalanmaz ve OCR doğruluğu denetlenmez. Yalnız algoritmanın fark bloğu gösterilir, eşit komşu satırlar gösterilmez; tek belgedeki çevre için ayrı `PDF fark bağlamı` komutu kullanılabilir.

Her belgeden en fazla **10 satır**, her satırdan en fazla **160 Unicode kod noktası** gösterilir; gösterilmeyen sayılar ve blok içindeki aralık belirtilir. Seçili adayın tarafındaki pencere daima seçili satırı içerir; diğer tarafta **blok başındaki ilk 10 satır** gösterilir, bunların seçili adayla birebir karşılık geldiği varsayılmamalıdır. Görünen her uzun fark satırı için satır devam komutu verilir; gösterilmeyen satırlara ulaşmak için önce blok devamını açın. Python `repr` kaçışları görünebilir, Unicode birleşik karakterleri bölünebilir.

Farkın parmak izi artık seçili yüklü sayfaları, aday sırasını ve **tüm algoritmik blok sınırlarını** içerir; arayüz ayrıca iki belgenin yolunu/adını/bilinen yükleme kimliklerini bağlar. Bu nedenle **önceki sürümün sayfa-farkı, satır-devamı ve bağlam komutları geçersizdir**: yeni `PDF sayfa farkı` raporu alıp yeni komutları kullanın. Bu SHA dijital imza değildir. Kimliği bilinmeyen PDF'de disk içeriği doğrulanamaz ve uyarı verilir; kimliği bilinen iki dosya her işlemde ikişer kez tamamen okunur. Kontroller atomik değildir, iptal sürmekte olan tek işlemde gecikebilir. Alıntılar sohbet geçmişinde kalıp sonraki çevrimiçi isteğe gönderilebilir. İşlem kendisi çevrimdışı ve üretken model kullanılmadan çalışır.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin iki geçici kopyasının 20. sayfasına farklı test satırları eklendi. Tk arayüzünde iki satırın aynı `replace` bloğunda ayrı belge başlıklarıyla gösterilmesi, uzun adayın devam komutu ve disk kopyası değişince eski komutun reddi doğrulandı. Orijinal değişmedi; ağ engellendi ve ilk otomatik OCR/indeks başlangıcı taklit edildi. Bu görsel/OCR doğruluğu veya gerçek sürüm ilişkisi testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Xvfb altında 70 test dosyası üç grupta çalıştırıldı: **2.484 test geçti** (940 + 909 + 635). Docker komutu bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı bu güncellemede denenmedi.

## İki PDF fark adayının çevresini görme

İki PDF yükleyip `PDF sayfa farkı: 20` komutunu gönderin. Rapordaki her fark satırının sonunda **fark adayı numarası** vardır. Aşağıdaki `PDF fark bağlamı` şablonunda `<aday no>` bölümünü görmek istediğiniz numarayla değiştirip komutu gönderin; raporda verilen 64 haneli parmak izini değiştirmeyin. Örneğin şablondaki aday numarasını `1` yapmak için komutun ilgili bölümü `| 1 |` olur. Adayların 20'li devam raporlarında da numara, bütün adayların sırasıdır.

Yanıt, seçili adayın bulunduğu **tek belgedeki aynı fiziksel sayfada**, o satır ile varsa öncesindeki en fazla iki ve sonrasındaki en fazla iki yüklü metin satırını gösterir. Diğer belgedeki bir adayın çevresi için onun numarasıyla ayrı istek gerekir. Bu, iki belgedeki satırları birbirine hizalamaz veya adayın gerçek bir değişiklik olduğunu kanıtlamaz. Sayfa başındaki/sonundaki boşluklar çıkarılır; satır numaraları görsel PDF koordinatı veya basılı satır numarası değildir. Aday hesaplaması her sayfada 30.000 karakter ve 300 satır sınırıyla yapılır.

Her satırın en fazla ilk 160 Unicode kod noktası `repr` gösteriminde verilir; kaçışlar görünebilir ve birleşik görsel karakterler bölünebilir. Seçili aday satırı uzunsa `PDF fark satırı`, uzun komşu satırlar içinse yukarıda açıklanan ayrı `PDF fark çevresi satırı` devam komutu bulunur.

Bağlam isteği sayfa farklarını ve sıralamayı yeniden hesaplar, seçili sayfaların metinlerine ve arayüzdeki sıralı belge yolu/adı/bilinen yükleme kimliklerine bağlı parmak izini doğrular. Kimliği bilinen her PDF önce ve sonra tamamen hash'lenir; büyük dosyalarda gecikme olabilir. Değişiklik veya iptalde kısmi alıntı gösterilmez; kontroller atomik değildir ve süren bir dosya bloğu veya eşleştirme işlemi hemen kesilmeyebilir. SHA dijital imza değildir; kimliği bilinmeyen PDF'de diskin aynı olduğu kanıtlanamaz ve uyarı gösterilir. **Alıntılar ve komutlar sohbet geçmişinde kalıp sonraki normal istekte sağlayıcıya gönderilebilir.** Bağlam işlemi kendisi çevrimiçine çıkmaz, yeni OCR veya üretken istek yapmaz.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasına 20. sayfada test satırı eklendi. Gerçek Tk arayüzünde seçili adayın ve komşularının önizlemeleri yüklenen metinle karşılaştırıldı; uzun adayın satır devam komutu ve diskte değişiklik sonrası ret doğrulandı. Orijinal değişmedi ve ağ engellendi; ilk otomatik OCR/indeks başlangıcı taklit edildi. Bu görsel veya OCR doğruluğu testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Xvfb altında 69 test dosyası üç grupta çalıştırıldı: **2.466 test geçti** (899 + 934 + 633). Docker komutu bu ortamda bulunmadığından Docker, yeni AppImage ve canlı sağlayıcı bu güncellemede denenmedi.

## İki PDF farkındaki uzun satırın devamı

`PDF sayfa farkı: 20` raporunda bir aday satır 160 karakteri aşarsa, o satırın altındaki **`PDF fark satırı: ...`** komutunu aynen gönderin. Uygulama aynı fiziksel sayfa ve aynı fark adayını yeniden hesaplayıp rapordaki parmak izini doğrular; eşleşirse satırın sonraki en fazla **2.000 Unicode kod noktasını** yerelde gösterir. Daha fazla metin varsa yeni devam komutu verir. Fark adayı numarası iki belgenin birlikte oluşturulan sırasıdır; raporda ayrıca belge numarası ve o belgedeki metin satırı yazılır. Bütün adaylara ilişkin önceki 20 satırlık devam ile tek bir uzun satırın karakter devamı farklı komutlardır.

Konumlar 1'den başlar ve uçlar dahildir; bayt veya görsel karakter değil Python Unicode kod noktaları sayılır. Birleştirilmiş harf/emoji dizisi parça sınırında bölünebilir. Parça, Markdown yorumlanmadan Python `repr` gösterimiyle verilir: tırnaklar gösterime aittir, sekme veya kontrol karakterleri `\t`, `\u...` gibi kaçışlarla görünebilir; bu, doğrudan ham dosya baytları değildir. 160 karakterlik ilk önizleme ve ardından gelen parçalar yüklü satır metnini kapsayabilir; çıkarım/OCR veya sayfa hizalama doğruluğunu kanıtlamaz.

Parmak izi seçili sayfa metinlerini, aday sırasını ve arayüzde belge yolları/adları ile bilinen yükleme kimliklerini bağlar; uyuşmazlıkta alıntı gösterilmez. Bu bir dijital imza veya atomik dosya görüntüsü değildir. Kimliği bilinmeyen belgeler için disk içeriği doğrulanamaz ve uyarı gösterilir. Her parça isteğinde fark yeniden hesaplanır ve kimliği bilinen her PDF iki kez tamamen okunur; büyük PDF'lerde gecikme olabilir. İşlem iptal edilebilir, fakat süren tek bir dosya bloğu veya eşleştirme anında kesilemeyebilir. **Alıntılar ve devam komutları sohbet geçmişine kaydedilebilir ve sonraki normal isteğe eklenebilir.** Bu komut çevrimiçi istek, yeni OCR veya üretken model çağrısı yapmaz.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF kopyalarından birine fiziksel 20. sayfada uzun test satırı eklendi. Yüklenmiş 2.563 kod noktalı satır, 160 kod noktalı ilk önizleme ve iki devam parçasından kayıpsız yeniden oluşturuldu; kopyanın disk içeriği sonradan değiştirilince eski komut reddedildi. Orijinal değişmedi ve ağ engellendi; otomatik OCR/indeks başlangıcı testte taklit edildi. Bu, görsel metin yerleşiminin veya OCR doğruluğunun testi değildir. PDF ve geçici veriler ZIP'e eklenmez. Debian 13/Xvfb altında 68 test dosyası üç grupta çalıştırıldı: **2.451 test geçti** (899 + 934 + 618). Bu güncellemede Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Sayfa farkı raporunda doğrulamalı devam

`PDF sayfa farkı: 20` raporunda 20'den fazla fark adayı varsa, metnin sonunda **devam komutu** gösterilir; komutu olduğu gibi sohbete girerek sonraki en fazla 20 adayı alabilirsiniz. Örneğin komut `PDF sayfa farkı: 20 | 21-40 | <parmak izi>` biçimindedir; `<parmak izi>` yerine raporda gerçekten verilen 64 haneli kod kullanılmalıdır. Dizilim her 20'li grupta iki belgede de aday varsa her ikisine pay ayırmaya çalışır; kalan pay diğer belgeye aktarılır. Sıralama yeniden hesaplanır; aynı doğrulanmış rapordaki ardışık aralıklar aday satırlarını tekrar etmeden gösterir. Alıntı yoksa devam üretilmez.

Parmak izi algoritma sürümünü, seçili fiziksel sayfayı, iki sayfa sayısını, iki yüklü sayfanın kenar boşlukları ayrılmış metnini ve hesaplanan aday sırasını kapsar. Arayüz yolu ayrıca belgelerin sırasını, yollarını, adlarını ve varsa yükleme SHA kimliklerini bağlar. Bunlardan biri veya aday sırası değişirse devam reddedilir; yeni ilk rapor alın. Programatik `compare_page_details` çağrısı belge bağını yalnız çağıran `binding` sağlarsa içerir. Kod gizli anahtar veya dijital imza değildir; özellikle bilinen kısa metinler tahmin edilerek sınanabilir, bu nedenle hassas raporlarla aynı dikkatle ele alınmalıdır. Bilinmeyen yükleme kimliğinde uyarı korunur ve dosyanın yüklemeden sonra değişmediği kanıtlanmaz. SHA kontrolleri ve arayüz kayıtları atomik değildir.

**Adayların devamında** her satır özeti hâlâ ilk 160 karakterle sınırlıdır. Uzun bir satırın kalanını almak için özetin altındaki ayrı `PDF fark satırı` komutunu kullanın. Her devam isteği sayfa farklarını ve bilinen her PDF için iki tam dosya kimlik okumasını yeniden yapar; uzun belgelerde gecikme yaratabilir. Rapor alıntıları ve devam komutları sohbette kalabilir, sonraki normal isteğin geçmişiyle sağlayıcıya gidebilir. Eşitlik, hizalama ve görsel doğruluk garantisi yoktur.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının 20. sayfasına 40 test satırı eklendi. Tk arayüzünde 1–20 ve 21–40. adaylar tekrar etmeden alındı. Yüklü sayfa metni değiştirilerek eski parmak izi denendiğinde ve ayrı olarak disk kopyası değiştirildiğinde devam reddedildi; kısmi alıntı gösterilmedi. Ağ engellendi, orijinal PDF değişmedi; otomatik OCR/indeks başlangıcı taklit edildi. Bu deney tam doğruluk, tüm olası yarış durumları, gerçek sağlayıcı veya maliyet testi değildir. Debian 13/Xvfb ortamında 67 test dosyası üç grupta çalıştırıldı: **2.434 test geçti** (899 + 904 + 631). Docker ve yeni AppImage bu güncellemede denenmedi.

## İki PDF'de seçili sayfanın satır farkları

İki PDF yüklü ve biri etkin olduğunda **`PDF sayfa farkı: 20`** komutu, her iki belgenin **20. fiziksel sayfasındaki yüklü metinleri** yerelde satır satır karşılaştırır. Arayüz hem tek-PDF hem çapraz modda çalışır; API anahtarı, yeni OCR veya üretken istek gerektirmez. Belge 1 ve belge 2 yükleme sırasıyla etiketlenir; bunlar otomatik olarak eski/yeni sürüm anlamına gelmez. Bir sayfa belgelerden herhangi birinde yoksa, metin boş/OCR hatalıysa, her bir sayfa için 30.000 karakter veya 300 satır sınırı aşılmışsa işlem reddedilir.

Satır eşleştirmesi `difflib.SequenceMatcher` kullanır; taşınmış, tekrar eden veya farklı biçimlendirilmiş satırlarda fark adayları yanıltıcı olabilir. PDF sayfaları otomatik hizalanmaz. Sayfa kenarındaki boşluklar ayırırken kaldırılır; iç boşluklar ve noktalama karşılaştırmada korunur. Satır numaraları PDF'de basılı numara veya görsel koordinat değil, **yüklü metindeki** konumlardır. Rapor en fazla 20 fark satırı gösterir; her iki belgede fark varsa her ikisine yer ayrılır, boş kalan pay diğerine aktarılır. Satır başına ilk 160 karakter gösterilir ve kesilme belirtilir. Özel kontrol karakterleri Python metin gösteriminde kaçış kodlarıyla gösterilebilir. Bu, eksiksiz görsel veya anlamsal fark tespiti değildir; PDF görsellerinden doğrulayın.

**Gizlilik:** Bu ayrıntılı rapor iki belgeden metin alıntıları içerir. Geçmişte kaydedilebilir ve sonraki normal soru geçmişi sağlayıcıya gönderilirse bu alıntılar da gönderilebilir. Markdown veya tablolar olarak yorumlanmadan düz metin gösterilir. Belge genelindeki `PDF metinlerini karşılaştır` raporu ise alıntı içermez. İki dosyanın bilinen SHA kimlikleri öncesinde ve sonrasında kontrol edilir, her dosya iki kez okunur; bilinmeyen kimlik uyarılır. Tespit edilen dosya/yükleme kaydı değişimi veya iptalde kısmi alıntılar gösterilmez. Bu kontroller atomik değildir; tek `SequenceMatcher`, sayfa ayırma veya dosya bloğu çalışırken iptal hemen gerçekleşmeyebilir ve son kontrolden sonra değişiklik olabilir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin iki geçici kopyasından birinde fiziksel 20. sayfaya metin ve sona 62. sayfa eklendi. Arayüzde 20. sayfa raporu eklenen test metnini, 44. sayfa raporu biçimlendirme farkını gösterdi; 1. sayfada yüklü metinler eşit bulundu ve ilk belgede bulunmayan 62. sayfa reddedildi. İstek ve soket bağlantısı yapılmadı; orijinal ve karşılaştırma sırasındaki kopyalar değişmedi. İlk otomatik OCR/indeks işleri testte taklit edildi; deney kapsamlı doğruluk ölçümü değildir. PDF ve geçici veriler ZIP'e dahil değildir. Debian 13/Xvfb üzerinde 67 test dosyasında üç grupta **2.422 test geçti** (899 + 904 + 619). Bu güncellemede Docker, yeni AppImage veya canlı sağlayıcı denenmedi.

## İki PDF'nin yüklü metnini yerel karşılaştırma

Tam olarak iki PDF yükleyip birini etkin seçin; sohbete **`PDF metinlerini karşılaştır`** yazın. Bu açık komut tek-PDF ve çapraz modda aynı şekilde yerelde çalışır; API anahtarı, üretken model, yeni OCR veya çevrimiçi istek gerekmez. İki belgenin **yüklü metinleri**, aynı fiziksel sayfa numaraları çiftlenerek karşılaştırılır. Rapor birebir aynı, yalnız iç boşlukları farklı, metni farklı veya karşılaştırılamayan çiftlerin ve daha uzun belgedeki fazla sayfaların sayılarını verir; her listenin ilk 50 numarası gösterilir. Sayfaların baş/son boşluğu ayırma sırasında kaldırılır; büyük/küçük harf, aksan, Unicode birleşimi ve noktalama korunur. Boş sayfalar, OCR hata işaretli veya 500.000 karakteri geçen metinler karşılaştırılamaz; her belge en fazla 10.000 sayfadır. Kaynak sayfa etiketleri yanıta eklenmez; numaralar raporda belge 1 ve belge 2 bağlamında gösterilir.

**Başlık işareti adayları:** Farklı sayfaların içinde, satır başında en fazla üç boşluk/sekmeden sonraki 1–6 `#` ve ardından gelen boşluk/sekme ile Unicode boşluk dizileri yok sayılınca eşleşenler ayrıca listelenir. Bunlar **farklı sayfa sayısına dahil kalır**; yalnız biçimlendirme kaynaklı olabilecek bir ipucudur. `#` gerçek belge içeriği de olabileceğinden bu kayıplı işlem gerçek eşitliği kanıtlamaz. Büyük/küçük harf, aksan ve Unicode birleşimi yine değiştirilmez. Listenin ilk 50 adayı gösterilir.

**Önemli sınırlar:** Sayfalar otomatik hizalanmaz; eklenen veya silinen bir sayfa tüm sonraki eşleşmeleri kaydırabilir. Uygulamanın farklı biçimlendirme veya çıkarım tercihleri, içeriği değişmemiş sayfaları da farklı gösterebilir. İki yüklü metnin eşitliği görsellerin, tabloların, PDF dosyalarının veya anlamın eşit olduğunu kanıtlamaz; PDF görüntülerini inceleyin. Rapor metin alıntısı içermez, fakat belge adları ve sayfa numaraları içerir; sohbet geçmişinde kalabilir ve sonraki normal istekte sağlayıcıya gönderilebilir. Bu özellik BM25, FastEmbed veya spaCy çalışma sınırlarını değiştirmez.

İşlem arka planda çalışır ve durdurulabilir; iptalde kısmi rapor gösterilmez. Yükleme kimliği bilinen her PDF başlangıçta ve karşılaştırma sonunda SHA-256 için tamamen okunur; büyük dosyalarda toplam dört dosya okuması gecikme yaratabilir. Dosya veya yüklü kayıt değişmişse rapor reddedilir; yükleme kimliği bilinmeyen belge varsa doğrulamanın yapılamadığı belirtilir. Bu kontroller atomik değildir: kontrol sonrasındaki veya geçici değiştirilip geri alınan dosya değişikliklerini ve tüm olası eşzamanlı değişiklikleri garantiyle saptamaz. Tek bir sayfa ayırma/karşılaştırma veya dosya bloğu işlemi sürerken iptal gecikebilir.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinin iki özdeş geçici kopyası GUI'de karşılaştırıldığında 61 sayfa metni aynı bulundu. Ardından kopyalardan birinin fiziksel 20. sayfasına metin ve sonuna 62. sayfa eklendi: rapor 20, 44 ve 60'ı farklı, 62'yi ek sayfa gösterdi. 44 ve 60'a müdahale edilmemişti; yüklenen metinlerde her biri bir `#` işareti kadar farklıydı. Yeni aday açıklaması 44 ve 60'ı işaret/boşluk göz ardı edildiğinde eşleşen aday olarak gösterirken 20'yi göstermedi; üç sayfa da genel fark listesinde kaldı. Bu küçük deneme gerçek değişikliklerin eksiksiz saptanmasını veya görsel doğruluğu kanıtlamaz. Orijinal PDF ve karşılaştırma sırasındaki kopyalar değişmedi; ağ engellendi, ilk otomatik OCR/indeks işlemleri taklit edildi. PDF ve geçici veriler ZIP'e konmadı. Debian 13/Xvfb ortamında 66 test dosyası üç grupta çalıştırıldı: **2.401 test geçti** (890 + 867 + 644). Bu sürümde gerçek sağlayıcı, Docker veya yeni AppImage denenmedi.

## Arayüz kapanışı ve test güvenilirliği

Uygulama ana penceresini kapatırken o pencerenin Tcl yorumlayıcısındaki bekleyen zamanlayıcıları iptal eder; böylece yok edilmiş widget geri çağrılarının sonradan çalışması önlenir. Başka bir Tk kökünün zamanlayıcıları iptal edilmez. Kapanan pencere, kendisine bağlı genel bildirim kanalından da çıkarılır; başka bir pencere bağlıysa onun bağlantısı korunur. Bu işlem Tk ana iş parçacığında yapılmalıdır; devam eden bir ağ veya OCR işlemini anında durdurma garantisi vermez.

Testlerde çok sayıda Tk kökü art arda oluşturulduğunda, kapanmış pencerelere ait `tkinter.font.Font` nesnelerinin arka plan işçisinde temizlenmesi bazen soru/OCR testlerinde zaman aşımına neden oldu. Test altyapısı X11 olarak işaretlenmiş GUI testleri arasında döngüsel nesneleri ana iş parçacığında toplar; bu yalnız testlere yöneliktir ve test süresini artırabilir. Zaman aşımında iş parçacıklarının yığın bilgisi kaydedilir; belge veya istek metni özellikle yazdırılmaz. Bu yaklaşım tüm olası Tk veya iş parçacığı yarışlarını önlediğini garanti etmez.

**Doğrulama:** 65 test dosyası Debian 13 üzerinde, Docker'dakiyle uyumlu pytest 8.4.2 ve Xvfb altında üç bağımsız süreçte çalıştırıldı: **2.376 test geçti** (874 + 904 + 598). Önceki zaman aşımının görüldüğü 904 testlik grup, düzeltme sonrası pytest 9 ile ayrıca üç kez art arda geçti. 61 sayfalık kullanıcı PDF'sinin geçici kopyası açıldı, yerel 60. sayfa komutu ve normal kapanış denendi; kök/çocuk zamanlayıcıları iptal edildi, ardından yeni pencerenin zamanlayıcısı çalıştı. Ağ engellendi, orijinal PDF değişmedi; otomatik OCR ve indeks başlatması bu deneyde taklit edildi. Gerçek sağlayıcı, Docker ve yeni AppImage bu güncellemede denenmedi. PDF ve deneyde oluşan geçici veriler ZIP'e dahil değildir.

## Şekil ve tablo göndermelerinde yükleme kimliği

`Şekil ve tablo göndermeleri` ve `gönderme ara: Figure 1.2` PDF metin katmanında etiket satırı ve metin geçişi **adaylarını** yerel olarak tarar. Yükleme SHA-256 değeri geçersizse veya disk PDF ile uyuşmuyorsa tarama reddedilir; gönderimde yakalanan yüklenmiş kayıt değişirse aday metinler ve kaynak sayfalar gösterilmez. Belgeyi yeniden açın. Yükleme kimliği bilinmeyen eski oturumlarda başarılı rapor, disk PDF ile yüklenmiş belgenin aynı olduğunun doğrulanamadığını açıkça belirtir.

Tarama arka planda durdurulabilir; iptalde kısmi aday raporu gösterilmez. Sayfa metni çıkarıldıktan sonra satır taramasında da iptal ve kayıt kontrolü yapılır. PDF başta ve sonunda SHA-256 ile tamamen okunur; bu, eski taramaya **iki tam dosya okuması** ekler. Büyük dosyalarda gecikme olabilir. PyMuPDF bir sayfanın metnini çıkarırken veya tek bir metin/desen işlemi sürerken durdurma hemen gerçekleşmeyebilir. PDF ve oturum kaydı atomik bir görüntü değildir; kontroller arasındaki geçici değişiklikler veya son kontrol sonrası değişiklikler tamamen engellenemez. SHA-256 dijital imza değildir.

Etiket satırı, şekil veya tablonun varlığını ve doğruluğunu kanıtlamaz; benzer numaralı geçişlerin ilişkisi, bölüm sınırları ve görsel içerik doğrulanmaz. Boş/taranamayan sayfalar ile OCR gerektiren görseller kaçabilir. Komutlar yeni OCR, üretken model veya API kullanmaz ve PDF'yi değiştirmez. Aday metinler ve sayfa numaraları sohbet geçmişine kaydedilip sonraki normal isteklere eklenebilir. Programatik `scan_pdf` çağrısında yüklenmiş oturum için `loaded_pdf_sha256` ve `snapshot_current` sağlanabilir; bilinmeyen kimlikte biçimlendirilmiş rapor uyarı gösterir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında genel ve etiketle süzülmüş raporlar arayüzden denendi. Bilinmeyen kimlikte uyarı, değiştirilmiş kopyada eski kimlikle ret doğrulandı; ret durumunda kaynak sayfalar gösterilmedi. Orijinal PDF ve yüklenmiş metin değişmedi; ilk yükleme OCR/indeks işçileri devre dışıydı. Adayların görseldeki şekil/tablo ilişkileri bu denemede doğrulanmadı. Xvfb tam testinde **1747 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## İçindekiler ve iç bağlantılarda yükleme kimliği

`İçindekiler adayları` ve `PDF iç bağlantıları` PDF metin katmanındaki başlık/satır adaylarını, yer imlerini ve PDF'de kayıtlı iç bağlantı hedeflerini yerel olarak tarar. Yükleme SHA-256 değeri geçersizse veya disk PDF ile uyuşmuyorsa tarama reddedilir. Gönderimde yakalanan yüklü kayıt işlem sırasında veya rapor gösterilmeden önce değişirse başlıklar, bağlantı hedefleri ve kaynak sayfalar gösterilmez; belgeyi yeniden açın. Kimliği bilinmeyen eski oturumlarda başarılı rapor, disk PDF'nin yüklenmiş belgeyle aynı olduğunun doğrulanamadığını açıkça belirtir. Farklı PDF seçmek özgün yükleme kaydını tek başına değiştirmez.

İki komut arka planda durdurulabilir; iptalde kısmi rapor gösterilmez. PDF başta ve tarama sonrasında SHA-256 ile tamamen okunur; bu, eski taramaya **iki tam dosya okuması** ekler. Büyük PDF'lerde gecikme olabilir. PDF yer imleri, bağlantı listeleri veya bir sayfanın metni PyMuPDF tarafından oluşturulurken durdurma hemen gerçekleşmeyebilir; sınırlar liste/çıkarım oluştuktan sonra uygulanabilir. PDF dosyası ve uygulama kaydı atomik anlık görüntü değildir; kontroller arasında geçici değişiklikler veya son kontrol sonrası değişiklikler tamamen engellenemez. SHA-256 dijital imza değildir.

Metin katmanındaki basılı numaralar fiziksel sayfaya dönüştürülmez. PDF'de kayıtlı iç bağlantı hedefi gösterilmesi hedefin doğru veya ilgili olduğunu kanıtlamaz; harici bağlantılar açılmaz ve hedefe otomatik gidilmez. Komutlar belgeyi değiştirmez, OCR, üretken model veya API kullanmaz. Gösterilen başlıklar, metin çevreleri ve sayfa numaraları sohbet geçmişine kaydedilip sonraki normal isteklere dahil edilebilir. Programatik `scan_navigation` çağrısında yüklü oturum için `loaded_pdf_sha256` ve `snapshot_current` sağlanabilir; bilinmeyen kimlikte biçimlendirilmiş rapor uyarı gösterir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında iki komut arayüzden sınandı. Bilinmeyen yükleme kimliği uyarısı ve değiştirilmiş kopyada eski kimlikle ret doğrulandı; ret durumunda kaynak sayfa gösterilmedi. Orijinal PDF ve yüklenmiş metin değişmedi; ilk yükleme OCR/indeks işçileri devre dışıydı. PDF bağlantı hedeflerinin içeriğe uygunluğu bu denemede bağımsız olarak doğrulanmadı. Xvfb tam testinde **1715 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Sayfa eşleştirmesinde yükleme kimliği

`Sayfa eşleştirmesi`, `basılı sayfa: 207` ve `PDF etiketi: iv` komutları disk PDF'sindeki fiziksel sayfaları, mantıksal etiketleri ve sayfa kenarındaki basılı numara **adaylarını** yerel olarak değerlendirir. Yükleme SHA-256 değeri biliniyor ama geçersizse veya disk PDF ile uyuşmuyorsa tarama reddedilir; yüklenmiş kayıt değişirse rapor ve sayfa kaynakları gösterilmez. Kimliği bilinmeyen eski oturumlarda başarılı rapor, disk PDF ile yüklenmiş belgenin aynı olduğunun doğrulanamadığını belirtir. Gönderim anındaki kayıt yakalanır; başka PDF seçmek özgün kaydı tek başına değiştirmez.

Tarama arka planda durdurulabilir; iptalde kısmi eşleştirme gösterilmez. PDF kimliği başlangıçta ve sonrasında tam SHA-256 ile kontrol edilir; eski taramaya **iki tam PDF okuması** eklenmiştir. Büyük PDF'lerde gecikme olabilir; pypdf etiket ağacını veya bir sayfanın metnini okurken durdurma hemen gerçekleşmeyebilir. PDF, oturum kaydı ve tarama atomik değildir: geçici eşzamanlı değişiklikler veya son kontrolden sonraki değişiklikler tamamen engellenmez. SHA-256 imza değildir.

Etiket ve basılı numara aynı olmak zorunda değildir; sayfa kenarında sayı bulunması onun gerçekten sayfa numarası olduğunun kanıtı değildir. OCR kullanılmaz ve sonuçlar otomatik hedef sayfa yapılmaz; görselden kontrol edin. Komutlar PDF'yi değiştirmez, üretken model veya API kullanmaz. Sayfa adayları sohbet geçmişinde kalabilir ve daha sonraki normal isteklere eklenebilir. Programatik `scan_pdf` çağrısında yüklü oturum için `loaded_pdf_sha256` ve `snapshot_current` verilebilir; bilinmeyen kimlikte biçimlendirilmiş raporda uyarı yer alır.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında üç komut arayüzden sınandı. Bilinmeyen kimlik uyarısı ve kopya değiştirilince eski kimlikle ret doğrulandı; kaynak sayfalar ret durumunda gösterilmedi. Orijinal PDF ve yüklü metin değişmedi; ilk yüklemedeki OCR/indeks işçileri devre dışıydı. Adayların görsel doğruluğu bu denemede doğrulanmadı. Xvfb tam testinde **1681 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Geçici OCR karşılaştırma ve aramada yükleme kimliği

`OCR karşılaştır: 22` ve `OCR ara: 22-24 | ifade`, seçili fiziksel sayfaları geçici olarak Tesseract ile okur; kayıtlı OCR dizini oluşturmaz veya değiştirmez. Bilinen yükleme SHA-256 değeri geçersizse veya disk PDF ile uyuşmuyorsa OCR başlatılmaz. Yüklü kayıt işlem sırasında ya da sunumdan önce değişirse OCR metni, eşleşmeler ve sayfa kaynakları gösterilmez; belgeyi yeniden açın. Kimliği bilinmeyen eski oturumlarda başarılı rapor, disk PDF ile yüklü belgenin aynı olduğunun doğrulanamadığı uyarısını taşır.

İki komut artık arka planda **durdurulabilir**. Durdurma veya tespit edilen kimlik değişikliğinde karşılaştırma veya arama için kısmi sonuç verilmez; ancak başlamış Tesseract işlemi anında sonlandırılmaz, o sayfanın bitmesi veya zaman aşımı beklenebilir. Ayrı bir OCR hatasında ise aramada daha önce başarıyla okunan sayfaların sonuçları, kalan sayfaların eksik olduğu açıkça belirtilerek verilmeye devam eder. Başlangıçta ve sonuç sunulmadan önce tam dosya SHA-256 kontrolü yapılır; bu, eski geçici OCR yoluna **iki tam PDF okuması** ekler ve büyük dosyalarda gecikme yaratabilir.

PDF, yüklenmiş kayıt ve OCR ayrı kaynaklardır; SHA kontrolleri dijital imza, doğruluk garantisi veya atomik anlık görüntü değildir. Dosya kontroller arasında geçici değişebilir veya son kontrolden sonra değiştirilebilir. OCR sayı, tablo, formül ve okuma sırasını bozabilir; PDF görseliyle doğrulayın. Komutlar üretken model veya API isteği yapmaz; metin ve çevre örnekleri sohbet geçmişine kaydedilip sonraki normal isteklere dahil edilebilir. Programatik olarak oturum adına `compare_loaded_page` veya `search_pages` çağrılırken `loaded_pdf_sha256` ve `snapshot_current` sağlanmalıdır. Düşük seviyeli `compare_page` uyumluluk için korunur ve yükleme kimliğini kendi başına doğrulamaz; OCR dizin oluşturma ve tek sayfa OCR sorusu kendi ayrı korumalarını kullanır.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının 60. sayfası gerçek Tesseract ile arayüzde karşılaştırıldı ve arandı. Bilinmeyen kimlik uyarısı ve değiştirilmiş kopya karşısında eski yükleme kimliğiyle OCR başlamadan ret doğrulandı; OCR dizini oluşturulmadı, orijinal PDF değişmedi. İlk yükleme OCR/indeks işçileri devre dışıydı. Bu deneme OCR içeriğinin görsel doğruluğunu ölçmez. Xvfb tam testinde **1646 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Birleşik PDF/OCR kapsamı ve adaylarında yükleme kimliği

`PDF OCR kapsamı`, `PDF OCR kapsamı: 1-50`, `PDF OCR adayları` ve `PDF OCR adayları: 1-50` komutları hem PDF metin katmanını hem mevcut OCR dizin durumunu kullanır. Bilinen yükleme SHA-256 değeri disk PDF ile uyuşmuyorsa, geçersizse veya yüklenmiş kayıt değişirse birleşik rapor ve adaylar gösterilmez; belgeyi yeniden açın. Yükleme kimliği bilinmeyen eski oturumda sonuç gösterilir, ancak disk PDF ile yüklü belgenin aynı olduğu doğrulanamadığı açıkça belirtilir. Gönderimdeki kayıt yakalanır; başka PDF'ye geçilmesi tek başına özgün kaydı değiştirmez.

OCR dizininin gerçekten bulunmaması, kilitli veya bozuk olması gibi durumlarda OCR durumu **bilinmiyor** kalır ve yalnız PDF metnine dayalı görsel inceleme adayları sunulabilir; işlenmemiş OCR varsayılmaz. Buna karşılık yükleme kimliği uyuşmazlığı veya kayıt değişimi **dizin bilinmiyor fallback'ine dönüştürülmez**: rapor reddedilir. Seçilen sayfaların görüntü yerleşimleri incelenirken ve sonuç sunulurken de kimlik/kayıt ve iptal kontrol edilir. İptalde kısmi rapor gösterilmez. Yeni OCR, model veya çevrimiçi istek yapılmaz.

PDF metni, OCR dizini ve olası görüntü ipuçları ayrı okumalardır; dosya, oturum ve SQLite birlikte atomik anlık görüntü değildir. Son kontrolden sonra veya kontroller arasında geçici değişimler ve kilit protokolüne uymayan başka işlemler tamamen engellenemez. Mevcut dosya SHA kontrolleri korunmuştur; bu kimlik koruması başlı başına ek tam PDF okuması gerektirmez. PDF işleme veya dosya okuması sırasında durdurma gecikebilir. SHA-256 imza değildir; boş/kısa metin veya görüntü kutusu bir sayfanın OCR gerektirdiğinin ya da kayıtlı OCR'ın doğru olduğunun kanıtı değildir. Sayfa durumları geçmişe kaydedilebilir ve sonraki normal isteğe dahil edilebilir. Programatik `coverage` ve `triage` çağrılarında yüklü oturum için `loaded_pdf_sha256` ve `snapshot_current` verilmelidir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında fiziksel 60. sayfa gerçek Tesseract ile dizinlendi; iki raporun tüm belge ve tek sayfa sürümleri GUI'de dizinli ve dizinsiz durumlarda sınandı. Bilinmeyen kimlikte uyarı, değiştirilmiş kopyada yeni dizin varken ve dizin yokken eski kimlikle ret doğrulandı. Geçici OCR veritabanları ve orijinal PDF değişmedi. İlk yükleme OCR/indeks işçileri devre dışıydı. Adayların görsel/OCR doğruluğu doğrulanmadı. Xvfb tam testinde **1615 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## OCR dizin durumu ve sayfa haritasında yükleme kimliği

`OCR dizin durumu`, `OCR dizin haritası` ve `OCR dizin haritası: 1-50` mevcut yerel OCR dizinini okur; yeni OCR veya çevrimiçi istek yapmaz ve PDF ile veritabanını değiştirmez. Arayüz, gönderim anındaki yüklü PDF kaydını ve varsa yükleme SHA-256 değerini yakalar. Kimlik geçersizse veya disk PDF ile uyuşmuyorsa ya da yükleme kaydı değişirse durum ve sayfa listesi gösterilmez; belgeyi yeniden açın. Eski oturumda kimlik bilinmiyorsa sonuç gösterilir ama disk PDF'nin yüklenmiş belgeyle aynı olduğunun **doğrulanamadığı** açıkça belirtilir.

Her iki okuma da arka planda durdurulabilir; iptalde kısmi rapor gösterilmez. PDF özeti başlangıçta ve sonuç öncesi denetlenir. Durum komutu artık **bir ek tam PDF okuması** yapar; sayfa haritasında son okuma zaten vardı. Büyük PDF'lerde okuma ve durdurma gecikebilir. SQLite içeriği okuma işleminde ve uygulamalar arası ortak kilitle kontrol edilir; kilit protokolünü kullanmayan işlemler, kaynakların işlem arasında ya da son kontrolden sonra değişmesi ve PDF/oturum/SQLite arasında atomik görüntü olmaması gibi sınırlar devam eder. SHA-256 imza veya OCR doğruluk kanıtı değildir. Raporlar sohbet geçmişine kaydedilebilir ve sonraki normal isteklere dahil edilebilir.

Birleşik `PDF OCR kapsamı` ve `PDF OCR adayları` raporlarının ayrı yükleme kimliği kontrolleri yukarıda açıklanmıştır. Programatik `status_index` ve `coverage` çağrılarında `loaded_pdf_sha256` ve `snapshot_current` verilebilir; bilinmeyen kimlikli sonuçların biçimlendirilmiş raporunda uyarı gösterilir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında 60. sayfa gerçek Tesseract ile dizinlendi ve üç komut arayüzden kontrol edildi. Bilinmeyen kimlikte uyarı, değiştirilmiş kopyaya ait yeni bir geçerli dizin varken eski kimlikle ret doğrulandı. Her iki geçici veritabanı ve orijinal PDF değişmedi. İlk yükleme OCR/indeks işçileri devre dışıydı; bunlar OCR doğruluk testi değildir. Bir odaklı test koşusunda eski GUI testinin yanıt geçmişi güncellenir güncellenmez yeni gönderime geçmesi nedeniyle zaman aşımı görüldü; test gönderme kilidinin bırakılmasını da bekleyecek biçimde düzeltildi. Son odaklı test ve Xvfb tam testinde **1562 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## OCR dizini oluştururken yükleme kimliği

`OCR dizini oluştur` ve `OCR dizini oluştur: 22-24` yerel OCR kayıtları üretir. Arayüzde her iki komut için geçerli ve bilinen **yükleme SHA-256 kimliği zorunludur**. Kimlik bilinmiyorsa veya disk PDF'siyle uyuşmuyorsa belgeyi yeniden açın; OCR işlemi ve dizin oluşturma başlatılmaz. Yüklü kayıt gönderim sırasında yakalanır ve işlem boyunca yeniden kontrol edilir; başka bir PDF seçmek tek başına özgün kaydı değiştirmez. Oturumdaki kayıt değişirse yeni sayfaların kaydı durdurulur ve arayüz, daha önce sayfa kaydedilmiş olabileceğini bildirir.

Her yeni sayfa için PDF ve OCR motor kimliği kontrol edilir. Sayfa veritabanına eklendikten sonra commit öncesinde yükleme kaydı, dosya durumu ve durdurma isteği tekrar denetlenir; kontrol başarısız olursa o sayfanın işlemi geri alınır. Daha önce commit edilmiş sayfalar korunur; durdurma onları geri almaz. Commit veya geri alma başarısızlığında son sayfanın durumu belirsiz olabilir: `OCR dizin haritası` ile kontrol edin. İlk başta üstveri/boş dizin oluşturulmuş olabilir. PDF, OCR motoru, oturum ve SQLite birlikte atomik değildir; son kontrol sonrası veya kontroller arasında geçici değişiklikler tamamen önlenemez. SHA-256 dijital imza değildir.

PDF ve motor denetimleri her yeni sayfada dosyaların tekrar okunmasını gerektirir; özellikle büyük belgelerde zaman alabilir ve durdurma gecikebilir. Bu komutlar kendi başlarına üretken model veya çevrimiçi istek kullanmaz. Programatik `build_index` önceki uyumluluk için bilinmeyen yükleme kimliğini varsayılan olarak kabul eder; yüklü oturum adına kullanırken `loaded_pdf_sha256`, `snapshot_current` ve `require_loaded_identity=True` verilmelidir. Doğrudan yerel eylemle bilinmeyen kimlikte yapılan başarılı işlem uyarı gösterir; arayüz kimliği zorunlu tutar.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında fiziksel 60. sayfa gerçek Tesseract ile arayüzden dizinlendi. Bilinmeyen yükleme kimliği ve değiştirilmiş kopya karşısında hem tüm belge hem aralık komutu reddedildi; önceki kayıt korundu. Orijinal PDF değişmedi. İlk yüklemedeki OCR/indeks işçileri test için devre dışıydı. Commit öncesi kayıt değişimi, iptal, geri alma ve commit belirsizliği otomatik testlerde simüle edildi; bu, bütün dosya sistemi yarışlarının veya OCR doğruluğunun kanıtı değildir. Xvfb tam testinde **1518 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## OCR dizinini silerken dosya kimliği ve kısmi silme

`OCR dizinini sil`, etkin PDF içeriğine ait bütün motor sürümlerinin yerel OCR SQLite dizinlerini **geri alınamaz biçimde** siler. Uygulamada bilinen, geçerli yükleme SHA-256 değeri zorunludur; kimlik bilinmiyorsa, geçersizse veya disk PDF ile eşleşmiyorsa belgeyi yeniden açın. İşlem arka plandadır ve durdurulabilir. Başlangıçtaki kontrolden sonra silme öncesinde PDF bir kez daha tamamen okunarak SHA-256 ile doğrulanır; büyük dosyalarda bu ek okuma ve durdurma gecikmesi yaratabilir. Yüklü PDF kaydı ve dosya durumu dosyalar arasında da kontrol edilir.

Dizinler ve SQLite journal dosyaları ayrı dosya işlemleriyle silinir: **tümü birlikte atomik değildir ve tamamlanan silmeler geri alınmaz**. Silmeye başlanmadan önce durdurulursa veya koruma reddederse hiçbir dizin silinmez. İşlem başladıktan sonra iptal veya hata gerçekleşirse bilinen silinmiş veritabanı sayısı ve olası belirsizlik bildirilir; bir dosya işlemi hata bildirirken dosyayı zaten silmiş olabilir. Kalan dizinleri kontrol edin. Oturum kaydı işlem sırasında/sonrasında değişirse arayüz silmenin gerçekleşmiş olabileceğini bildirir. Kaynak PDF, diğer indeksler ve sohbet geçmişi silinmez; küçük kilit dosyası kalabilir ve güvenli veri silme garantisi yoktur.

PDF dosyası, oturum ve dosya sistemi birlikte atomik bir anlık görüntü oluşturmaz: son kontrolden sonra veya kontroller arasında geçici değişiklikler ve kilit protokolüne uymayan başka uygulamalar tamamen engellenemez. SHA-256 imza değildir. Yalnız bu komut için yeni OCR, üretken model veya API çağrısı yapılmaz. Önceki uyumluluk için programatik `clear_index` varsayılan olarak bilinmeyen yükleme kimliğini kabul eder; bir oturum adına güvenli çağrıda `loaded_pdf_sha256`, `snapshot_current` ve `require_loaded_identity=True` kullanılmalıdır. Arayüz bunu otomatik uygular. Dizin oluşturma için ayrı koruma yukarıda açıklanmıştır.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında fiziksel 60. sayfa gerçek Tesseract ile dizinlendi ve GUI ile silindi. Bilinmeyen yükleme kimliği ve değiştirilmiş kopyaya ait yeni dizin karşısında eski kimlik reddedildi; dizinler korundu. Orijinal PDF değişmedi; ilk PDF yüklemesindeki OCR/indeks işçileri testte devre dışıydı. Çok dosyalı kısmi silme, iptal ve belirsiz hata durumları ayrıca otomatik testlerle simüle edildi. Xvfb tam testinde **1490 test geçti**. Bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## OCR hata kayıtlarını sıfırlarken dosya kimliği

`OCR dizini hatalarını sıfırla` bütün belgedeki, `OCR dizini hatalarını sıfırla: 22-24` ise yalnız seçili fiziksel sayfalardaki boş/hatalı kayıtları sıfırlar; başarılı OCR kayıtları korunur. Bu komutlar yerel veriyi değiştirdiğinden uygulama arayüzünde **bilinen ve geçerli yükleme SHA-256 kimliği zorunludur**. Eski oturumda kimlik bilinmiyorsa veya disk PDF'siyle uyuşmuyorsa belgeyi yeniden açın; sıfırlama başlatılmaz. Kimlik ve ilgili yükleme kaydı işlem sırasında da kontrol edilir. Bu kontrol disk dosyasının OCR diziniyle eşleşmesini değil, ayrıca o dosyanın yüklenen belgeyle eşleşmesini arar.

İki işlem de SQLite işleminde yürütülür. Commit öncesi iptal, kayıt değişimi veya tespit edilen PDF değişimi silmeleri geri alır; dosya başta ve commit öncesinde SHA-256 ile kontrol edilir. Bütün belgeyi sıfırlama için bu, önceki uygulamaya göre **bir ek tam PDF okumasıdır**; seçili aralık sıfırlamasında son okuma zaten vardı. İki işlem de arka planda durdurulabilir. Commit tamamlandıktan sonra durdurma, kaydedilmiş değişiklikleri geri alamaz; arayüz bunu belirtir. Commit hatasında veya kaydın commit sırasında/sonrasında değişmesinde işlem sonucu belirsiz olabilir; OCR dizin durumunu kontrol edin. Token etiketi bu komutlarda tokenleştirici indirmesi başlatmaz; ayrı arka plan etkinlikleri kapsam dışındadır.

PDF, oturum belleği ve SQLite tek atomik işlem değildir; dosya/oturum son kontrolden sonra ya da geçici olarak değişebilir. SHA-256 dijital imza veya OCR doğruluğu kanıtı değildir. OCR yeniden başlatılmaz, çevrimiçi üretken istek yapılmaz. Dizin oluşturma ve tüm dizini silme için ayrı korumalar yukarıda açıklanmıştır. Programatik `reset_failed` ve `reset_range` çağrıları önceki uyumluluk için varsayılan olarak bilinmeyen kimliği kabul eder; yüklenmiş bir oturum adına güvenli kullanımda `loaded_pdf_sha256`, `snapshot_current` ve `require_loaded_identity=True` verilmelidir. Uygulama arayüzü bunu otomatik uygular.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının 60. sayfası gerçek Tesseract ile dizinlendi. Geçici SQLite dizininde hata/boş durumları test amacıyla simüle edildi; iki sıfırlama GUI'de uygulandı. Bilinmeyen kimlikte ve kopya değiştirilip ona ait yeni dizin oluşturulduğunda iki işlem de engellendi; yeni dizinin kayıtları korundu. Orijinal PDF değişmedi, ilk yüklemedeki OCR/indeks işçileri devre dışıydı. Commit sonrası iptal ve belirsiz commit ayrıca otomatik test edildi. Xvfb tam testinde **1468 test geçti**; bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Kayıtlı OCR dizininde kanıt ve sözcük aramasında dosya kimliği

`OCR dizininde kanıt ara: sorunuz` yerel Zeyrek ve sözcüksel BM25 ile adayları sıralar; `OCR dizininde ara: ifade` Türkçe I/İ ayrımlı alt dize araması yapar. İkisi de yalnız disk PDF'sine ait **kayıtlı OCR** metnini kullanır; yeni OCR veya üretken API isteği yapmaz. Bilinen yükleme SHA-256 değeri farklı veya geçersizse ya da ilgili yükleme kaydı değişirse adaylar ve sayfa kaynakları gösterilmez; belgeyi yeniden açmanız istenir. Eski oturumda yükleme kimliği bilinmiyorsa başarılı rapor, dizinin bağlı olduğu PDF'nin yüklenmiş belgeyle aynı olduğunun doğrulanamadığını açıklar.

İki yerel arama da dosya kimliğini aramanın başında ve sonunda denetler. Yeni son kontrol **bir ek tam PDF okuması** gerektirir; büyük dosyalarda gecikme olabilir. Sözcük araması artık diğer kanıt araması gibi arka planda durdurulabilir; iptalde kısmi sonuç gösterilmez. İptal, o sırada çalışan tek sayfalık metin işlemi veya dosya bloğu bitene kadar gecikebilir. Gösterim öncesi kayıt ve iptal durumu yeniden kontrol edilir. Bu yerel komutların token etiketi tokenleştirici indirmesi başlatmaz; diğer arka plan etkinlikleri kapsam dışındadır.

Belge geneli üretken `OCR dizinine sor` komutunun kendi istek öncesi kimlik kontrolü korunur; bu değişiklik o yola üçüncü tam dosya okuması eklemez. İki özetle sınırlı kaldığı ayrıca test edildi. Kontroller atomik anlık görüntü, dijital imza, OCR doğruluğu veya adayların anlamsal doğruluğu değildir; dosya kontrol sonrasında ya da geçici olarak değişebilir. Rapor alıntıları sohbet geçmişine kaydedilip sonraki normal isteğe eklenebilir. Bu arama aşaması dizin yönetimini kapsamaz; boş/hatalı kayıtların sıfırlanması için ayrı koruma yukarıda açıklanmıştır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının fiziksel 60. sayfasına gerçek Tesseract ile OCR dizini oluşturuldu. Gerçek Zeyrek ve yerel BM25 ile kanıt araması ve alt dize araması GUI'de denendi. Kopya değiştirilip aynı sayfa sayılı dosyaya ait yeni geçerli dizin oluşturulduğunda eski yükleme kimliğiyle iki arama reddedildi. Orijinal PDF değişmedi; ilk yüklemedeki OCR/indeks işçileri devre dışıydı. Bu senaryoda model çağrısı ve işlem sonrası tokenleştirici başlatması yoktu. Aynı dosya bilgisi simülasyonunda içerik değişimi ayrıca sınandı. Xvfb tam testinde **1439 test geçti**; bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Tek kaynaklı yerel alıntı aramasında dosya kimliği

`PDF metninde alıntı ara: alıntı` diskteki PDF metin katmanını, `OCR dizininde alıntı ara: alıntı` ise o PDF'nin kayıtlı OCR metinlerini arar; yüklü metni doğrudan aramazlar. Bilinen yükleme SHA-256 değeri disk dosyasıyla uyuşmazsa, değer geçersizse veya ilgili yükleme kaydı değişirse arama adayları, rapor ve sayfa kaynakları gösterilmez; belgeyi yeniden açmanız istenir. OCR dizini bulunmasa ya da aranan alıntı eşleşmese bile bilinen kimlik uyuşmazlığı göz ardı edilmez. Eski oturumda yükleme kimliği bilinmiyorsa başarılı raporda, bu disk PDF'sinin yüklenmiş belgeyle aynı olduğunun doğrulanamadığı belirtilir.

Bu iki arama zaten yapılan ilk ve son PDF SHA-256 okumalarını kullanır; yeni koruma ek tam dosya okuması yapmaz. Yükleme kaydı tarama sırasında sayfalar arasında, biçimlendirme sonrasında ve GUI'de gösterimden önce de kontrol edilir. İşlem iptal edilirse kısmi rapor gösterilmez. Yeni OCR veya üretken API isteği yapılmaz; bu iki yerel komutun token etiketi de tokenleştirici indirmesi başlatmaz. Diğer arka plan işlemlerinin ağ etkinliği bu garantinin dışındadır.

Kontroller atomik anlık görüntü veya dijital imza değildir; dosya kontroller arasında geçici olarak ya da son kontrol sonrasında değişebilir. Eşleşme alıntının, atfın veya OCR'nin doğruluğunun kanıtı değildir. Arama adayları ve sorgu sohbet geçmişinde kalıp sonraki normal isteğe eklenebilir. Kayıtlı OCR dizininde kanıt ve sözcük araması için ayrı koruma yukarıda açıklanmıştır; diğer yerel arama/dizin komutları bu aşamanın kapsamı dışındadır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının fiziksel 60. sayfasına gerçek Tesseract ile OCR dizini oluşturuldu; PDF ve OCR taraflarından alınan sözcüklerle iki arama arayüzde denendi. Kopya değiştirilip aynı sayfa sayısında yeni geçerli OCR dizini oluşturulduğunda, eski yükleme kimliğiyle iki arama da reddedildi. Orijinal PDF değişmedi; ilk yüklemedeki OCR/indeks işçileri devre dışıydı. Bu senaryoda model çağrısı veya işlem sonrası tokenleştirici başlatması yoktu. Aynı dosya bilgisi simülasyonunda içerik değişimi ayrıca sınandı. Xvfb tam testinde **1409 test geçti**; bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## İki kaynaklı yerel alıntı denetiminde dosya kimliği

`OCR alıntısını denetle: 22-24 | alıntı` ve `Alıntı kaynaklarını karşılaştır: alıntı`, yüklü metni doğrudan kullanmaz; diskteki PDF metin katmanı ile o dosyanın kayıtlı OCR dizinini ayrı ayrı arar. Disk dosyasının bilinen yükleme SHA-256 değeriyle uyuşmaması, kimliğin geçersiz olması veya ilgili yükleme kaydının değişmesi durumunda rapor, alıntı ve sayfa kaynakları gösterilmez; belgeyi yeniden açmanız istenir. OCR dizini yokken yalnız PDF metniyle verilen sınırlı raporda da yükleme kimliği denetlenir. Eski oturumda yükleme kimliği bilinmiyorsa işlem sürebilir; başarılı raporda disk PDF'sinin yüklenmiş belgeyle aynı olduğunun doğrulanamadığı belirtilir.

Bu aşama işlemlerin zaten hesapladığı PDF özetlerini yeniden kullanır; ek tam dosya okuması getirmez. İşlem sırasında veya rapor biçimlendirilirken kayıt değişirse ve gösterim öncesi fark edilirse kısmi sonuç bastırılır. İşlem yeni OCR veya üretken API isteği yapmaz; bu iki komutun token etiketi de tokenleştirici indirmesi başlatmaz. Ayrı arka plan işlerinin ağ etkinliği bu kapsamda değildir. Raporlar sohbet geçmişinde kalabilir ve daha sonraki normal bir isteğe eklenebilir.

Kimlik kontrolleri atomik anlık görüntü veya dijital imza değildir; dosya kontrol sonrasında ya da arada geçici olarak değiştirilmiş olabilir. İki kaynaktaki adayların aynı alıntı veya bağlam olduğunu, alıntının atfını veya OCR doğruluğunu kanıtlamaz. Tek kaynaklı PDF/OCR alıntı aramaları için ayrı koruma yukarıda açıklanmıştır; diğer yerel komutlar bu iki-kaynaklı aşamanın kapsamı dışındadır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında gerçek Tesseract ile fiziksel 60. sayfaya ait OCR dizini oluşturuldu. OCR'den alınan bir sözcükle her iki komut arayüzde denendi. Kopya değiştirilip ona ait geçerli yeni dizin oluşturulduğunda eski yükleme kimliğiyle her iki rapor reddedildi. Orijinal PDF değişmedi; ilk yüklemedeki OCR/indeks işçileri devre dışıydı. Bu senaryoda model çağrısı ve işlem sonrası tokenleştirici başlatması yoktu. Xvfb tam testinde **1378 test geçti**; bu sürüm için Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## OCR dizin denetimi ve karşılaştırmasında dosya kimliği

`OCR dizin denetimi` ve `OCR dizin karşılaştır: 22-24`, kayıtlı OCR ile **aynı disk PDF'sinden yeniden çıkarılan** metin katmanını karşılaştırır; doğrudan oturumda yüklü metni karşılaştırmaz. Diskteki PDF değişip aynı sayfa sayılı yeni dosyaya ait geçerli bir OCR dizini olsa bile, bilinen yükleme SHA-256 kimliği farklıysa rapor ve sayfa kaynakları gösterilmez; belgeyi yeniden açmak gerekir. Geçersiz kimlik veya işlem sırasında değişen yükleme kaydı da raporu durdurur. Eski oturumun yükleme kimliği bilinmiyorsa işlem sürebilir; başarılı rapor disk PDF'si ile yüklenmiş belgenin aynı olduğunun doğrulanamadığını söyler.

PDF, karşılaştırmanın başında ve sonunda SHA-256 ve dosya bilgileriyle kontrol edilir; yeni son kontrol **bir ek tam PDF okuması** gerektirir ve büyük dosyalarda zaman alabilir. İşlem arka plandadır ve durdurulabilir. Arayüz raporundan önce kayıt ve iptal durumu tekrar gözden geçirilir. Bu iki yerel komutta token etiketi güncellemesi tokenleştirici yüklemesini başlatmaz; uygulamanın diğer arka plan etkinlikleri bu garantinin dışındadır. İşlem yeni OCR veya üretken API isteği yapmaz.

Kontroller atomik anlık görüntü değildir: dosya kontroller arasında geçici olarak değiştirilip geri alınabilir veya son kontrolden sonra değişebilir. SHA-256 bir dijital imza değildir ve OCR/metin veya sayısal farkların doğruluğunu kanıtlamaz. Ayrıntılı karşılaştırma alıntıları ve raporlar sohbet geçmişine kaydedilebilir, sonradan normal isteğe geçmiş eklenirse sağlayıcıya gönderilebilir. İki kaynaklı alıntı komutları için ayrı koruma yukarıda açıklanmıştır; diğer yerel OCR dizin komutları bu aşamanın kapsamı dışındadır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında gerçek Tesseract ile fiziksel 60. sayfanın dizini oluşturuldu ve iki komut GUI'de çalıştırıldı. Kopya değiştirilip yine 61 sayfalı dosya için geçerli yeni dizin oluşturulduğunda, eski yükleme kimliğiyle her iki rapor reddedildi. Orijinal PDF değişmedi; ilk yüklemedeki OCR ve indeks işçileri devre dışıydı. Bu senaryoda model çağrısı ve işlem sonrası tokenleştirici başlatması yoktu. Aynı dosya bilgisi simülasyonuyla içerik değişikliği ve yükleme kaydı değişikliği ayrıca sınandı. Xvfb tam testinde **1350 test geçti**; bu sürüm için Docker, yeni AppImage ve gerçek sağlayıcı denenmedi.

## Seçili OCR sayfalarında soru, önizleme ve doğrulama kimliği

`OCR dizininden sor`, `OCR dizininden önizle`, `OCR dizininden istemi önizle` ve `OCR dizininden doğrula` komutları için, seçilen kayıtlı OCR sayfalarının ait olduğu disk PDF'sinin SHA-256 değeri bilinen yükleme kimliğiyle karşılaştırılır. Kimlik geçersizse, dosya farklıysa veya yüklü kayıt işlem boyunca değişirse istekten önce işlem durur; OCR alıntısı, plan parmak izi, kaynak ve model yanıtı gösterilmez. Sağlayıcı çağrısı sırasında kayıt değiştiği fark edilirse çağrı yapılmış olabilir, fakat alınan yanıt ve kaynaklar gösterilmez. Önizlemeler çevrimdışıdır; yükleme kimliği bilinmeyen eski oturumlarda önizleme veya başarılı yanıtta bu belirsizlik açıkça belirtilir.

Plan parmak izi hazırlanmış planın ve seçilen disk PDF'sinin kimliğini bağlar; **bilinmeyen bir yükleme kimliğinin aynı dosya olduğunu kanıtlamaz**, dijital imza veya OCR/yanıt doğruluğu değildir. Kimlik kontrolü işlemde zaten hesaplanan iki PDF özetini kullanır; bu özellik için ek tam dosya okuması yapılmaz. Kayıtlı OCR satırları kimlik uyuşmazlığı anlaşılmadan önce yerelde okunabilir; uyuşmazlıkta bunlar kullanıcıya veya sağlayıcıya sunulmaz. Eşleşmede tek ekonomik üretken istek politikası değişmez ve önizleme yeni OCR veya üretken istek yapmaz.

Bu kontroller atomik anlık görüntü değildir: dosya veya kayıt son kontrolden sonra, özellikle sağlayıcı hız sınırı beklemesinde, değişebilir. Başlamış ağ isteği anında iptal edilemez; ayrı anahtar doğrulama gibi işlemler kapsam dışındadır. Tek sayfa `OCR sor` ve belge genelindeki `OCR dizinine sor` için korumalar aşağıda açıklanmıştır. Yerel OCR dizin oluşturma, arama ve denetim bu soru/önizleme aşamasının dışındadır; denetim ve karşılaştırma için ayrı koruma yukarıda açıklanmıştır.

**Sınırlı test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının 60. sayfasına gerçek Tesseract ile dizin oluşturuldu. Arayüzde OCR ve tam istek önizlemelerinin parmak izleri eşleşti; doğrulanmış soru için bir sahte sağlayıcı çağrısı yapıldı. Kopya değiştirilip aynı sayfa sayısına sahip dosya için yeni geçerli dizin oluşturulduğunda, eski yükleme kimliğiyle dört komut da reddedildi; ek sağlayıcı çağrısı ve önizleme parmak izi yoktu. Kökleyici ve sağlayıcı taklit edildi, ilk yükleme OCR/indeks işçileri devre dışıydı. Orijinal PDF değişmedi. OCR doğruluğu veya tüm yarış durumları test edilmedi. Xvfb tam testinde **1324 test geçti**; bu sürüm için Docker ve yeni AppImage denenmedi.

## Belge genelinde OCR dizinine sorarken dosya kimliği

`OCR dizinine sor: sorunuz` komutu, kayıtlı OCR kanıtlarını bütün dizinde yerel olarak sıralar. Yüklenmiş PDF için bilinen SHA-256 kimliği varsa dizinin bağlı olduğu disk dosyasının kimliğiyle karşılaştırır. Bilinen kimlik geçersizse veya kimlikler uyuşmuyorsa, hatta aramada sonuç bulunmasa bile, **üretken istek yapılmaz** ve belgeyi yeniden açmanız istenir. Dosya ayrıca istek öncesinde tekrar kontrol edilir. Soruya ait yüklü kayıt istekten önce değiştirilirse işlem durdurulur. İstek sırasında kaydın değiştiği fark edilirse istek yapılmış olsa da kaynak ve model yanıtı gösterilmez. Bu kontroller OCR doğruluğunu veya yanıtın gerçeğe uygunluğunu kanıtlamaz.

Eski veya geri yüklenmiş bir oturumda yükleme kimliği bilinmiyorsa başarılı yanıtta, yüklenmiş belge ile dizinin aynı PDF'ye ait olduğunun doğrulanamadığı açıkça belirtilir. Bu uyarı sohbet geçmişine kaydedilebilir ve sonraki normal isteğe geçmişle birlikte gönderilebilir. Kanıt arama zaten gerekli olan iki dosya özeti okumasını kullanır; bu özellik için ek bir tam PDF okuması yapılmaz. Sıralama, yükleme kimliği uyuşmazlığı anlaşılmadan önce yerelde gerçekleşebilir; uyuşmazlıkta kanıtlar sağlayıcıya gönderilmez.

Bu bölümde anlatılan koruma belge genelindeki **`OCR dizinine sor`** içindir. Sayfa aralıklı soru, önizleme ve doğrulama yolları için ayrı kimlik koruması yukarıda açıklanmıştır; yerel OCR denetim ve karşılaştırma için ayrı kontrol yukarıda açıklanmıştır; diğer komutlar kendi önceki kontrollerini kullanır. Kontroller atomik anlık görüntü veya PDF imza denetimi değildir: dosya ya da kayıt son kontrolden sonra, sağlayıcı hız sınırı beklemesinde veya geçici olarak değişebilir. Önceden başlamış ağ isteği anında iptal edilemez; anahtar doğrulama gibi ayrı ağ işlemleri kapsam dışındadır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının 60. sayfasına gerçek Tesseract ile kayıtlı OCR dizini oluşturuldu ve gerçek yerel sıralama arayüzden denendi. Sağlayıcı ve sözcük kökleyici taklit edildi; bir sahte sağlayıcı isteği yapıldı. Kopya değiştirilip yine aynı sayfa sayısıyla yeni geçerli OCR dizini oluşturulduğunda, eski yüklü kimlikle yeni istek yapılmadı. Orijinal PDF değişmedi; ilk yüklemedeki OCR/indeks işçileri taklit edildi. OCR doğruluğu, gerçek sağlayıcı maliyeti veya tüm yarış durumları ölçülmedi. Xvfb tam testinde **1283 test geçti**; bu sürüm için Docker ve yeni AppImage denenmedi.

## Tek sayfa OCR sorusunda dosya kimliği

`OCR sor: 60 | sorunuz` komutunda uygulama, sayfayı OCR ile okumadan önce etkin PDF dosyasını SHA-256 ile kontrol eder. Yükleme kimliği biliniyor ve dosyayla uyuşmuyorsa veya kimlik geçersizse **OCR ve üretken istek başlatılmaz**; belgeyi yeniden açmanız istenir. OCR ve bütçe hazırlığından sonra, üretken istekten önce dosya özeti ve dosya bilgileri yeniden kontrol edilir. Dosya veya bu sorunun yüklü belge kaydı değişmişse OCR sonucu ve sayfa kaynağı kullanılmaz; çevrimiçi istek yapılmaz.

Eski veya geri yüklenmiş oturumda yükleme kimliği bilinmiyorsa, dosyanın OCR öncesi ve sonrası aynı kaldığı yine kontrol edilir; ancak OCR yapılan PDF'nin önceden yüklenmiş belgeyle aynı olduğu iddia edilmez. Başarılı yanıtta bu belirsizlik açıkça belirtilir. Uyarı sohbet geçmişine kaydedilebilir ve daha sonraki normal istekte geçmişle birlikte gönderilebilir. Bu komut sadece seçilen **fiziksel** sayfanın OCR adayını kullanır; kullanıcı sayfa etiketini veya basılı sayfa numarasını fiziksel sayfayla karıştırmamalıdır.

Kontrol iki ek tam PDF okuması gerektirir; büyük dosya/yavaş diskte gecikme olabilir ve hash işlemi arka plandadır. Bu komutun mevcut arayüzünde ayrı bir durdurma düğmesi yoktur; uygulama kapanışında veya dahili iptalde o anda çalışan dosya bloğu ya da Tesseract işlemi tamamlanana kadar gecikme olabilir. Dosya kontrol sonrasında veya geçici olarak değiştirilmiş olabilir; bu kontroller atomik anlık görüntü, PDF imza kontrolü, OCR doğruluğu veya model yanıtının doğruluğu değildir. Anahtar doğrulama gibi ayrı ağ işlemleri önceden başlamış olabilir. Bu bölümde anlatılan tek sayfa koruması yalnız **`OCR sor`** içindir; belge genelindeki `OCR dizinine sor` ve seçili sayfalardaki OCR soru/önizleme/doğrulama için ayrı kimlik korumaları yukarıda açıklanmıştır. Diğer yerel OCR yolları kendi önceki kontrollerini kullanır.

**Sınırlı gerçek test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasının fiziksel 60. sayfası arayüzden gerçek Tesseract ile okundu; gerçek sağlayıcı yerine sahte yanıtla bir üretken istek yolu denendi. Kopyaya bayt eklendiğinde ikinci soru yeni OCR veya sağlayıcı çağrısı yapmadan reddedildi; orijinal PDF değişmedi. İlk PDF yüklemesindeki OCR ve indeks işçileri taklit edildi. Bu test OCR veya model yanıtı doğruluğunu, gerçek sağlayıcı maliyetini ya da tüm eşzamanlı değişiklikleri ölçmez. Xvfb tam testinde **1266 test geçti**; Docker ve yeni AppImage bu ortamda denenmedi.

## Çapraz PDF sorusunda dosya kimliği ve kaynak uyarısı

Çapraz PDF normal soru-cevapta, isteğe seçilen **her yüklü belgenin** oturum belleğindeki SHA-256 kimliği arka planda ayrı ayrı denetlenir. Bilinen bir kimlik uyuşmazsa, dosyası okunamazsa veya soru için alınan belge kayıtları değiştirilirse **hiçbir üretken sohbet isteği başlatılmaz**; hata ilgili dosyayı belirtebilir ve belgeleri yeniden açmanızı ister. Bağlam seçimi ve sağlayıcı hız sınırı beklemesi sonrasında, bilinen kimlikli belgeler sırayla tam SHA-256 ile yeniden okunur; her turda dosyaların son stat bilgileri ve bellek kayıtları ayrıca gözden geçirilir. Normal sağlayıcı yolunda bu, bilinen her PDF için toplam iki tam okuma demektir ve büyük belge kümelerinde gecikme yaratabilir. Son stat denetimi ikinci bir tam karma değildir; dosya sisteminin zaman damgası çözünürlüğü veya değişikliklerin geri alınması nedeniyle tüm eşzamanlı müdahaleleri yakalayamaz. Kimliği bilinmeyen bir veya daha fazla eski/geri yüklenmiş belge varsa bunlar disk kimliğiyle karşılaştırılmaz; istek devam edebilir ve yanıtta bilinmeyen belge sayısı açıkça belirtilir. Önceden başlayan anahtar doğrulama gibi diğer ağ işlemleri bu korumanın kapsamı dışındadır.

Çapraz yanıtın modelden gelen kaynak üstverisi, belge adı ve fiziksel sayfa arasında güvenilir bir eşleştirme yapmadığından **sayısal kaynak etiketi olarak gösterilmez**. Örneğin `kitap2024.pdf Sayfa 3` ifadesindeki `2024` artık sayfa numarası olarak sunulmaz. Tek etkin PDF adının yanlışlıkla çok belgeli yanıtın tamamına aitmiş gibi görünmemesi için çapraz yanıtta güven etiketi de gösterilmez. Modelin yanıt gövdesine yazdığı serbest atıflar kalır ve doğrulanmaz; yeni yanıtta bu durum uyarılır. Geçmişte kaydedilmiş çapraz yanıtlar geriye dönük doğrulanmaz veya yeniden etiketlenmez. Çapraz istek, belgelerden seçilen bölümlerle hazırlanır ve sağlayıcı bütçesi için daha da kısaltılabilir; bütün ilgili bölümler veya belgelerin tamamı garanti edilmez. Kullanıcının tek ekonomik üretken istek tercihi değişmez.

Kimliği bilinen her PDF için ek bir tam dosya okuması gerektiğinden çok sayıda veya büyük dosyada gecikme artabilir. Kontrol yalnız uygulamadaki etkin dosya yollarını kapsar; özgün dosyanın başka bir kopyasını izlemez. Dosyalar kontrol sonrasında ya da geçici olarak değiştirilmiş olabilir: bu bir atomik anlık görüntü, PDF imza kontrolü, OCR/metin doğruluğu veya model yanıtı kanıtı değildir. Fiziksel sayfa, PDF etiketi ve basılı sayfa numaraları farklı olabilir; bilgiyi belge görüntüsünden kontrol edin. Önceki sohbet geçmişi, ayrı eski Map-reduce API'si, OCR soru komutları ve diğer yerel işlemler bu çapraz-soru denetiminin kapsamı dışındadır.

**Sınırlı test:** 61 sayfalık kullanıcı PDF'sinin geçici kopyası ve bir sayfalık yapay PDF Tk'de yüklendi. Aynı dosyalarla bir sahte sağlayıcı isteği yapıldı ve sahte sayfa/güven etiketleri gösterilmedi; ikinci kopya değiştirilince başka üretken istek yapılmadı. Orijinal PDF değişmedi, gerçek sağlayıcı kullanılmadı; OCR ve indeks işçileri taklit edildi. Sentetik sınamalarda aynı boyut ve değiştirilme zamanına rağmen dosya değişikliği, bilinmeyen kimlik, kaydın kontrol sırasında değişmesi ve iptal de incelendi. Xvfb tam testinde **1254 test geçti**; Docker ve yeni AppImage bu ortamda denenmedi.

## Normal sorudan önce yükleme kimliği kontrolü

Normal **tek PDF** soru-cevapta, akışlı ve akışsız işçiler üretken isteği başlatmadan önce etkin PDF'nin **yükleme sırasında bellekte kaydedilen SHA-256** kimliğini kontrol eder. Bilinen kimlik farklı veya geçersizse, dosya okunamıyorsa ya da soru için kullanılan yükleme kaydı değişmişse yanıt ve sayfa kaynakları üretilmez; belgeyi yeniden açın. Bu durumda **üretken istek yapılmaz**. Anahtarın kaydı veya doğrulanması daha önce başlamış olabilir; bu koruma tüm ağ etkinliğini engellemez. Aynı normal işçi eski Map-reduce bayrağı zorla açık olsa bile tek istek yolunu ve bu denetimi kullanır. Ayrı eski `send_message_map_reduce` API'si, OCR soru komutları ve diğer yerel işlemler bu tek-PDF kontrolünün kapsamı dışındadır; çapraz soru kontrolü yukarıda ayrıca açıklanmıştır; `metin karşılaştırması` kendi ayrı denetimini korur.

Eski/geri yüklenmiş oturumda yükleme özeti **bilinmiyorsa**, normal soru mevcut davranışla gönderilebilir; cevapta dosyanın yüklemeden sonra değişmediğinin doğrulanamadığı açıkça belirtilir. Bu durumda dosya kimliği karşılaştırılmaz. Gerekirse belgeyi yeniden açın. Uyarı yanıt geçmişinde saklanabilir ve sonraki sorularda geçmişle birlikte sağlayıcıya gönderilebilir. Bilinen kimlik yalnız oturum belleğindedir; hash veya PDF dosyası bu kontrolle sağlayıcıya gönderilmez. Normal isteğin soru, seçilen metin ve sohbet geçmişiyle ilgili mevcut gizlilik ve tek-istek politikaları değişmez.

Bilinen yükleme kimliğinde, normal sağlayıcı yolunda dosya **bağlam seçiminden sonra ve hız sınırı beklemesinden sonra** SHA-256 için iki kez tamamen okunur; önceki tek okumalı kontrole göre bir ek tam okuma vardır. Arayüzde yakalanan kayıt, sayfa sayısı, ad ve yükleme özeti iki kontrol çevresinde de karşılaştırılır. Bilinmeyen kimlikli dosya bu şekilde okunup doğrulanmaz. Büyük PDF ve yavaş depolamada istek başlamadan gecikme olabilir. Akışlı istek kontrol sırasında durdurulabilir; o anki dosya bloğunun okunması bitene kadar gecikebilir. Kontrol **uygulamanın etkin dosya yolunu** inceler; başka konumda bulunan asıl dosyayı otomatik izlemez. Dosya kontrol sonrasında değişebilir veya geçici değiştirilip geri alınabilir; dosya sistemi, yüklenmiş metin ve ağ tek bir atomik işlem değildir. Ayrıca yüklenmiş/OCR metninin doğruluğunu, önceden kalmış sohbet geçmişini, PDF imzasını, gerçek token sayısını veya model yanıtının doğruluğunu kanıtlamaz. Modelin PDF'nin tamamını görmesi garanti değildir; kaynak adaylarını görselden, fiziksel/basılı sayfa farkını gözeterek inceleyin.

Akışsız `_send` yolunda ön işleme parametrelerinin aktarımında eksik olan kaynak alanı da düzeltildi; sonrasındaki bağlam, sayfa sayısı ve boyut artık doğru konumlara aktarılır.

**Sınırlı test:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasıyla Tk'de her iki normal yol denendi. Eşleşen dosyada iki ayrı test sorusu için birer sahte sağlayıcı çağrısı yapıldı; kopyaya bayt eklenince iki yol da ek üretken çağrı yapmadan reddetti. Orijinal değişmedi; OCR ve indeks işçileri taklit edildi, canlı sağlayıcı kullanılmadı. Bilinmeyen kimlik, iptal ve aynı yükleme kaydının değişmesi sentetik testlerle sınandı. Xvfb tam testinde **1245 test geçti**; Docker ve yeni AppImage bu ortamda denenmedi.

**Son istek öncesi ek deneme:** Aynı 61 sayfalık PDF'nin iki geçici özdeş kopyası açıldı. Birinde gerçek `bm25s` ve paketli Zeyrek ile 1.182 parçalık indeks kurularak gerçek yerel bağlam seçimi kullanıldı. Akışlı, akışsız ve çapraz yollarda değişmemiş kopyayla birer taklit sağlayıcı çağrısı başarılı oldu. Aynı üç yolda geçici kopyanın bir baytı bağlam seçimi sırasında veya hız sınırı beklenirken değiştirildi; boyut ve değiştirme zamanı korunmasına rağmen SHA-256 uyuşmazlığında çağrı yapılmadı. Orijinal PDF değişmedi, gerçek soket bağlantısı engellendi. İlk otomatik OCR ve indeks başlatması taklit edildi, BM25 indeksi sonradan gerçek kuruldu; bu denemede semantik indeks kullanılmadı. Anlamsal sıralama, yanıt kalitesi, gerçek sağlayıcı ve kullanıcı donanımındaki süre ölçülmedi. Bu test model veya PDF'yi ZIP'e eklemez.

**Güncel regresyon sonucu:** 65 test dosyası Xvfb altında üç bağımsız grupta çalıştırılarak toplam **2.374 test geçti** (872 + 904 + 598). İlk birleşik GUI/OCR grup denemesinde art arda hatalar görülünce koşu durduruldu; hataların nedeni kesinleşmedi. Aynı grup yeniden çalıştırıldığında 904 test geçti; ayrıca soru-cevap dosyası ve kalan grup ayrı süreçlerde de geçti. `compileall`, betik sözdizimi ve `pip check` başarılıdır. Bu güncelleme Docker daemon'ı, yeni AppImage veya canlı sağlayıcı ile test edilmemiştir.

## Yanıt etiketleri ve kaynak adayları

Yanıtın altında daha önce görünen “Belgeden doğrulandı”, “Belgeden çıkarım” ve “Belgede bulunamadı” ifadeleri, tek başına bağımsız bir doğrulama yapılmadığı için kaldırıldı. Yeni yanıtlar ve geçmişten yeniden çizilen mesajlar varsa değeri nötr biçimde **“Etiket: YÜKSEK/ORTA/DÜŞÜK · doğrulama değil”** olarak gösterir. Etiket çoğu çevrimiçi yanıtta modelin kendi verdiği üstveridir; eski veya yerel bir mesajda farklı kökeni olabilir. Bu nedenle olasılık, doğruluk puanı veya PDF'nin ilgili sayfayı desteklediğinin kanıtı sayılmamalıdır. Doğrudan yerel sayfa gösterme yolu artık kendiliğinden YÜKSEK etiketi üretmez; eski kayıtlardaki mevcut değerler silinmez ve güvenilirlik iddiası olmadan gösterilir.

Sayfa numaraları **“Aday sayfa”** olarak etiketlenir; bunlar tıklanabilir düğme değildir. İlgili tek-PDF normal yanıt için aşağıda açıklanan bağlam ve metin örneği kontrolleri uygulanır; bu kontroller, tüm yanıt türlerinde aynı değildir ve iddiayı veya tam sayfayı doğrulamaz. Çoklu PDF'de sayfa göstergesi tek başına belge kimliğini doğrulamaz. Fiziksel PDF sayfa sırası ile PDF etiketi ve basılı sayfa numarası farklı olabilir; PDF görselini inceleyin. Önceki metin, sohbet geçmişi ve modelden gelmiş yanıt gövdesindeki serbest kaynak iddiaları bu değişiklikle yeniden doğrulanmaz veya silinmez.

HTML sohbet dışa aktarımı aynı nötr etiketleri ve aday sayfa ifadesini kullanır; kaynak alanındaki metin ile rol özniteliği HTML olarak kaçışlanır. Daha önce dışa aktarılmış dosyalar değiştirilmez; yeni görünüm için yeniden dışa aktarın. Bu arayüz değişikliği ek model, ağ isteği veya dosya hash'i çalıştırmaz; seçilen bağlamı ve mevcut yerel kaynak kontrollerini değiştirmez.

**Sınırlı test:** 61 sayfalık PDF'nin geçici kopyası Tk'de açıldı; sahte yanıtlarla üç etiket, yeni ve geçmiş mesaj görünümü ve HTML dışa aktarımı incelendi. API isteği yapılmadı, orijinal PDF değiştirilmedi; OCR ve indeks işçileri taklit edildi. Bu, gerçek bir model yanıtının ya da kaynak doğruluğunun testi değildir. Xvfb tam testinde **1232 test geçti**; Docker, yeni AppImage ve canlı sağlayıcı bu ortamda denenmedi.

## PDF yükleme kimliği ve metin karşılaştırması

Normal PDF yüklemesinde dosya SHA-256 özeti, okuma/OCR/yapısal hazırlık ve kullanıcı dizinine kopyalama öncesi ve sonrasında kontrol edilir; kopya oluşturulmuşsa kopya da kaynak özetiyle karşılaştırılır. Algılanan değişiklikte belge hazır olarak eklenmez ve yeniden açılması istenir. Daha önceki önbellek kontrollerine ek dosya okumaları gerektiğinden, büyük PDF veya yavaş diskte yükleme süresi uzayabilir. Hash ve PDF'ye dönüştürülmüş belgelerin yüklenmesi arka plan işçisinde yürür. Kimlik uyuşmazlığı tespit edildiğinde daha önce oluşturulmuş kopya, kullanıcı dosyasını yanlışlıkla silmemek için bu kontrol tarafından silinmez; kopyalama işleminin kendi başarısızlık temizliği mevcut davranışını korur.

Doğrulanmış yükleme özeti sadece çalışan oturumun belleğinde saklanır; sohbet veya oturum dosyasına yazılmaz. `metin karşılaştırması` başlarken etkin dosya bu özete eşleşmiyorsa karşılaştırma ve sayfa kaynakları gösterilmez; belgeyi yeniden açın. Eşleştiğinde raporda sınır noktalarında yüklenen dosyayla eşleştiği belirtilir. Eski veya geri yüklenmiş bir oturumda kimlik bilinmiyorsa işlem bunu açıkça söyler; eşleşme iddia etmez. Yükleme kimliği ayrıca yukarıda açıklanan normal tek-PDF soru-cevap isteği öncesinde kontrol edilir. Çapraz PDF soru-cevap da yukarıda açıklanan ayrı kontrole sahiptir. `OCR sor` için yukarıda ayrıca açıklanan bir dosya kimliği kontrolü vardır. Diğer yerel komutlar ve kayıtlı OCR dizini soru akışları bu normal-soru kontrolünü kullanmaz.

Bu kontrol atomik bir anlık görüntü değildir; geçici değiştirilip geri alınmış bir dosyayı, kaynağı kötü niyetle değiştirilmiş geçerli önbellek metnini, PDF imzasını veya çıkarılmış/OCR metninin görsel doğruluğunu kanıtlamaz. Fiziksel sayfalar, PDF etiketleri ve basılı numaralar farklı olabilir; şüpheli metin veya alıntıları PDF görüntüsünden kontrol edin. API bağlamı ve kaynak kontrollerinin ayrı sınırlamaları aşağıdadır; yükleme kimliği modelin ilgili metni aldığı veya doğru cevap verdiği anlamına gelmez.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyası Tk arayüzünde açıldı ve `metin karşılaştırması` eşleşme raporu verdi. Kopyaya bayt eklenince karşılaştırma reddedildi; orijinal PDF değişmedi, API çağrısı yapılmadı. Arayüz testinde OCR ve indeks işçileri taklit edildi; gerçek OCR veya tüm olası eşzamanlı değişiklikler sınanmadı. PDF ve özel veri ZIP'e eklenmez. Yerel Xvfb tam testinde **1226 test geçti**; bu ortamda Docker, yeni AppImage ve canlı sağlayıcı denenmedi.

## Seçilen kaynak metnini aynı fiziksel sayfayla karşılaştırma

Normal **tek PDF** soru-cevapta kaynak listesine alınacak her sayfa için, işaretin yanındaki seçilmiş metinde en az bir parçanın yüklü belgenin **aynı fiziksel sayfa metniyle** eşleşmesi de aranır. Böylece başka sayfanın içeriği yanlış bir sayfa etiketiyle seçilmişse bazı yanlış kaynaklar elenebilir. Akışlı ve akışsız yanıtta kontrol arka plandadır; ek model, API çağrısı veya indeks yeniden oluşturma gerektirmez. Bu kontrol çapraz PDF, eski Map-reduce ve ayrı OCR soru komutlarına uygulanmaz.

Karşılaştırma yalnız Unicode boşluk dizilerini tek boşluğa indirger; büyük/küçük harf, aksan ve noktalama değişikliklerini eşitlemez. En az dört harf/rakam içeren kısa bir parçanın tamamı veya uzun parçalardan 16 karakterlik, parça başına en fazla 64 eşit aralıklı örnek aranır. Parçaların kendisine ek olarak her parçanın en fazla 128 satırı ayrı aday olarak denenir; bu, kısa tablo satırlarını da yakalamaya yardımcı olabilir, ancak dönüştürülmüş tablo biçimleri eşleşmeyebilir. Daha kısa/simgesel bir metin, seçilmeyen ara noktada kalan gerçek bir eşleşme, biçimlendirme dönüşümü ya da kısmi metin yüzünden **doğru bir kaynak da reddedilebilir**. Fiziksel sayfa sınırları veya sayfa işaretleri belirsizse önceki ihtiyatlı reddetme korunur. Çalışmayı sınırlamak için 300.000 karakterden büyük bir sayfa karşılaştırılmaz; bir yanıtta örnek aramalarının toplam tahmini tarama bütçesi 32 milyon karakterdir. Bütçe biterse sonraki kaynaklar doğrulanmamış sayılır. Bu sınırlar yalnız bu kontrol içindir; BM25, FastEmbed, spaCy veya Zeyrek indekslemesini kısıtlamaz.

Bu eşleşme **alıntının benzersizliğini, sayfanın tamamının gönderildiğini veya modelin iddiasının desteklendiğini kanıtlamaz**. Ortak başlıklar ve tekrar eden ifadeler farklı sayfalarda da bulunabilir. Denetim model yanıtının gövdesindeki serbest atıfları silmez; PDF sayfa görselini, OCR ve metin çıkarımı hatalarını ve basılı/fiziksel numara farkını kontrol edin. Yalnızca yüklenmiş metin kullanıldığından, disk üzerindeki PDF'nin daha sonra değiştirilmediği de bu kontrolle garanti edilmez.

**Sınırlı deneme:** Kullanıcının 61 sayfalık PDF'sinin çıkarılmış metniyle, gerçek servis yerine sahte sağlayıcı ve indeks verilmeden yerel yedek seçim kullanıldı. İki örnek soruda bağlam işaretleri arasından sırasıyla 40/40 ve 4/4 sayfa eşleşti; ayrıca gerçek bir sayfa parçası kasten başka sayfayla etiketlendiğinde o kaynak elendi. Bunlar küçük ve bağımsız doğruluk ölçütü olmayan denemelerdir; tüm belgelerde başarı oranını, model yanıtını, OCR doğruluğunu veya canlı API ücretini ölçmez. PDF ve kişisel veri ZIP'e eklenmedi. Yerel tam Xvfb testinde **1203 test geçti**; canlı servis, Docker ve yeni AppImage bu ortamda denenmedi.

## Kaynak olarak yalnız sayfa başlığının kalması

Normal tek-PDF sorularında bir sayfa işareti bağlamda kalsa bile, işaretin ardından **metin benzeri içerik kalmamışsa** o sayfa kaynak listesinden çıkarılır. Bu, özellikle Groq son bütçe kısaltmasını tam sayfa başlığından sonra yaptığında önemlidir. Akışlı ve akışsız yanıtlar aynı denetimi kullanır; kesinti işareti (`[...]` veya `[... sayfa metni atlandı ...]`) ve bilinen boş/OCR hatası açıklamaları tek başına metin sayılmaz. Bu yerel kontrol ek model veya ek API isteği gerektirmez. İlgili sayfadan çok kısa veya yalnız simge içeren gerçek metinler de ihtiyatla reddedilebilir.

Bu bir **metin varlığı sezgisidir**, içeriğin gerçekten iddiayı desteklediğinin ya da sayfadan birebir alındığının ispatı değildir. Sözde kaynakların veya iddiaların yanıt gövdesindeki serbest biçimleri ayrıca doğrulanmaz. PDF çıkarımını/OCR'yi ve basılı numarayla fiziksel sayfa farkını dikkate alıp PDF görüntüsüne bakın. Ayrı OCR komutları, güvendikleri kendi uygulama üretimi sayfa işaretlerini ve ayrıca belgelenmiş kaynak filtrelerini kullanmaya devam eder.

**Son kimlik denemesi:** Aynı 61 sayfalık PDF'nin geçici kopyasında arayüzden bilinen ve bilinmeyen kimlikle karşılaştırma ve dosyayı yükledikten sonra değiştirme durumları sınandı. Orijinal PDF ve yüklenmiş metin değişmedi; model, API veya tarama sonrasında tokenleştirici kullanılmadı. İlk yükleme sırasında OCR ve indeks başlatma test için devre dışıydı; karşılaştırma adayları görsel olarak doğrulanmadı.

**Sınırlı deneme:** Kullanıcının 61 sayfalık PDF'sinde yerel seçilen 17.928 karakterlik bağlamdan, test amacıyla ikinci sayfa işaretinin hemen sonrasında kesilmiş 479 karakterlik bir istek hazırlandı. Sahte taşıma ve sahte yanıtla, yalnız başlığı kalan sayfa kaynak listesinden çıkarıldı; bir sahte istek ve kapsam/kaynak uyarısı görüldü. Kısaltma sınırı bu deneyde özellikle taklit edildi; canlı model, ağ, OCR doğruluğu veya ücret test edilmedi. PDF pakete konmadı. Yerel tam Xvfb testinde **1194 test geçti**; Docker ve yeni AppImage bu ortamda denenmedi.

## PDF metin önbelleğinde içerik kimliği

Normal PDF yüklemede kullanılan ham PDF sayfa metni önbelleğinin `v3` anahtarı ve yapısal belge TOML önbelleğinin yeni anahtarı, dosya yoluyla birlikte **PDF baytlarının SHA-256 özetine** dayanır. Yalnız aynı dosya boyutu ve değiştirilme zamanı olduğu için eski metin kullanılmaz. Önbellek isabetinde de dosya yeniden hash edilir; yeni çıkarım sırasında ve yapısal belge hazırlanırken başlangıç/bitiş dosya bilgileri ve hash karşılaştırılır. Algılanan dosya değişikliğinde sonuç veya yeni önbellek kullanılmaz. Bozuk biçimli ham cache kaydı veya okunamayan ham cache durumunda PDF yeniden okunur. Ayrı LRU geri dönüş yolu da içerik kimliği kullanır. Diğer dosya türlerinin ve eski bağımsız genel-belge okuyucusunun kendi önbellek davranışları bu değişiklik kapsamında değildir.

Eski `pdf-pages-v2` ve eski yapısal TOML kayıtları **otomatik silinmez ve yeni kimlik yerine kullanılmaz**. İlk açılışta sayfa metni/yapısal belge yeniden oluşturulabilir; tekrar açılışlarda içerik yine doğrulanır. Bu PDF dosyasının birden fazla kez okunmasını gerektirir, büyük dosya veya yavaş depolamada gecikme yaratabilir. Bu sürüm BM25, FastEmbed, spaCy ve Zeyrek işleyişini ya da model indirme politikasını değiştirmez; aynı işlenmiş metne ait uyumlu indeksler mevcut kurallarınca yeniden kullanılabilir.

SHA-256, PDF'nin güvenilir/imzalı olduğunu, OCR veya çıkarımın doğruluğunu ya da saklanan geçerli biçimli önbellek metninin kötü niyetle değiştirilmediğini kanıtlamaz. Her yükleme aşaması tek bir atomik dosya anlık görüntüsü değildir: özellikle ham metin okuma ve sonraki yapısal/OCR/kopyalama aşamaları arasında, işlemden sonra veya dosya geçici olarak değiştirilip geri alındığında tüm değişikliklerin yakalanması garanti edilmez. Şüphede dosyayı yeniden açın ve görselini kontrol edin. Hash kimliği daha sonra PDF'nin değiştirilmediğini izleyen kalıcı bir yükleme kaydı olarak kullanılmaz.

**Sınırlı testler:** Eşit boyutlu sentetik PDF'lerde değiştirilme zamanı geri alınarak eski ham ve yapısal cache'in kullanılmadığı doğrulandı; okuma sırasında yapay değişiklikler ve bozuk cache kaydı da sınandı. Kullanıcının 61 sayfalık PDF'sinde ham ve yapısal cache'in ikinci açılışta yeniden kullanılması ile Tk yükleme yolu denendi; arayüz denemesinde OCR ve indeks işçileri yalnız test için taklit edildi, ağ kullanılmadı ve PDF değiştirilmedi. Bu denemeler model, OCR, çıkarım veya tüm olası eşzamanlı değişikliklerin doğruluğunu ölçmez; PDF ve özel veri ZIP'e eklenmez. Yerel tam Xvfb testinde **1217 test geçti**; Docker, yeni AppImage ve canlı sağlayıcı bu ortamda denenmedi.

## Normal yanıtta kaynak ve gerçek bağlam kontrolü

Tek PDF ile normal soru-cevapta, Groq isteği yerel token bütçesi için seçilmiş metni son anda daha da kısaltırsa kaynak listesi ve kapsam notu, **isteği oluşturan son yerel PDF bloğuna** göre değerlendirilir. Akışlı ve akışsız yol bu kontrolü arka planda yapar. İstenen fiziksel sayfalardan hiçbirinin işareti ve metin benzeri içeriği son blokta kalmazsa veya yalnız bilinen boş/OCR hatası açıklaması kalırsa Groq sohbet isteği başlatılmaz; kullanıcının soruyu daraltması istenir. Bu basit kontrol metnin doğruluğunu veya tamlığını kanıtlamaz. Yalnız uygulamada hazırlanmış gövde kontrol edilir: ağ aracı, proxy veya sağlayıcının onu aldığı, nasıl işlediği veya faturalandırdığı kanıtlanamaz. Diğer sağlayıcılarda mevcut uygulama tarafından seçilen bağlam kullanılır; dış hizmetin içindeki olası değişiklikler gözlenemez. Çapraz PDF ve eski Map-reduce bu kaynak kontrolünün dışındadır.

Kaynak numaraları, bağlamdaki sayfa işaretlerine ve yüklü belgenin doğrulanabilen fiziksel sayfa sınırlarına göre ihtiyatla süzülür. PDF metninin kendi içinde `[Sayfa 2]` gibi uygulamanın işaretlerine benzeyen ifadeler varsa ilgili numara belirsiz sayılır ve gerçek bir sayfa seçilmiş olsa bile kaynak listesinden çıkarılabilir. Fiziksel sınırlar belirlenemiyorsa kaynak numarası doğrulanmış olarak sunulmaz. Bu nedenle gerçek bir kaynak da gereğinden ihtiyatlı biçimde reddedilebilir. Kaynak listesinde kalması, sayfanın tamamının gönderildiğini, o sayfanın iddiayı desteklediğini veya cevabın doğru olduğunu kanıtlamaz; **yanıt gövdesindeki** serbest metin atıfları kontrol edilmez. PDF'deki numaralar fiziksel sıralamadır; PDF sayfa etiketleri ve kitapta basılı numaralar farklı olabilir.

PDF metin çıkarımı ve OCR okuma sırasını, metni, rakamları ve tabloları bozabilir veya atlayabilir. Yerel arama bütün metni tarasa da ilgili bilginin seçileceği ya da eksik bir bilgiden doğru cevap üretileceği garanti değildir. Doğruluk için ilgili sayfaların PDF görüntüsünü inceleyin. Kapanış sırasında Tk işlemi artık kabul etmiyorsa normal yanıt işçisinin gönderim kilidi yine serbest bırakılır; bu, başlamış ağ isteğinin iptal edildiği veya ücret oluşmadığı anlamına gelmez.

**Sınırlı deneme:** Kullanıcının 61 sayfalık PDF'sinin 299.180 karakterlik çıkarılmış metniyle Groq akışı gerçek ağa çıkmadan sahte taşıma ile denendi. Yerel seçimin 17.928 karakterlik bloğu, testte zorlanan bütçede 4.219 karaktere düştü; tek sahte istek oluşturuldu, çıkarılmış sayfaya ait sahte kaynak listeden silindi ve kapsam/kaynak uyarıları gösterildi. Bu test model yanıtının veya OCR'nin doğruluğunu ve canlı sağlayıcıyı, token sayısını ya da maliyeti ölçmez; PDF ZIP'e dahil değildir. Önceki sürümün yerel tam Xvfb testinde **1189 test geçti**; Docker, yeni AppImage ve canlı sağlayıcı bu ortamda denenmedi.

## Normal soruda tek üretken istek ve maliyet görünürlüğü

Normal tek-belge ve çapraz-belge sorularında, uygulama seçilen sağlayıcıya en fazla **bir üretken sohbet HTTP isteği** başlatır. Groq boyut hatasında veya 429/5xx/ağ/zaman aşımında otomatik yeniden deneme yapmaz; Ollama için yalnız OpenAI uyumlu `/v1/chat/completions` kullanılır ve ikinci uç noktaya geçilmez. Cohere SDK'nın kendi retry ayarı sıfırdır. Üç sağlayıcıda yönlendirmeler izlenmez. Yerel hazırlık, doğrulama veya kullanıcı iptali nedeniyle sıfır istek de olabilir. Hız aralığına uyulması için ilk istekten önce beklenebilir.

Ağ hatası, sağlayıcının isteği almadığını veya ücret/kota oluşmadığını kanıtlamaz. Yeniden gönderme kullanıcının yeni bir isteğidir. Anahtar kontrolü gibi arka plan GET istekleri bu üretken sohbet sayısına dahil değildir. Proxy, sağlayıcı iç işleyişi ve gerçek fiyat uygulama tarafından doğrulanamaz.

Daha önce birden fazla üretken istek yapabilen Map-reduce arayüz seçeneği, mevcut tek istek tercihiyle uyumlu olmak için devre dışıdır; eski fonksiyon kodu geriye dönük teknik kullanım için saklanmıştır. Çapraz-belge soruları tek istekte ortak 20.000 karakterlik seçim bütçesi ve kapsam notuyla çalışır. Etiketler, sistem istemi, sohbet geçmişi, soru ve çıktı bu seçim bütçesine dahil değildir; gerçek token sayısını veya hesap limitini garanti etmez. Ayrı ve açıkça başlatılan özel komutların kendi belgelenmiş davranışları geçerlidir.

Token alanındaki **PDF tamamı** değeri yüklü tüm metnin yaklaşık sayımıdır, gerçek istek veya ücret değildir. Yanında tahmini token değil, normal soru için karakter cinsinden seçim bütçesi gösterilir; Groq model penceresi ile gerçek TPM sınırı aynı değildir. Gerçek token kullanımı ancak sağlayıcı bildirimiyle doğrulanabilir.

**Sınırlı deneme:** Kullanıcının 61 sayfalık PDF'sinden çıkarılan 299.180 karakterle normal Cohere soru-cevap akışı, gerçek Cohere SDK'sı ama ağ yerine sahte HTTP taşımasıyla denendi: bir istek oluşturuldu, işaretlenmiş seçili bağlam 17.999 ve sistem metni 19.843 karakterdi; yanıt kapsam uyarısı içerdi. Bu bir canlı sağlayıcı, ücret, token sayısı veya yanıt doğruluğu testi değildir. Groq/Ollama/Cohere hata, zaman aşımı ve yönlendirme testleri de sahte taşıma kullanır. Önceki sürümün yerel Xvfb tam testinde Türkçe/İngilizce Tesseract ve Poppler dahil **1174 test geçti**. Güncel ZIP Docker veya yeni AppImage olarak kullanıcı makinesinde ayrıca denenmelidir.

## Zeyrek, bağlam bütçesi ve kapanış — 5 Kasım 2026

- BM25'in zaten ayırdığı, en fazla 128 karakterlik yalnızca harf/rakam sözcükler, paket içi Zeyrek ile yeniden NLTK tokenizasyonuna sokulmadan analiz edilir. Diğer girişlerde ve harici Zeyrek'te mevcut yol korunur; NLTK'nın regex güvenlik zaman aşımı **kapatılmaz**. 128 karakteri aşan tek sözcükler olduğu gibi korunur. Nadir bir analiz zaman aşımının geçici sonucu kök önbelleğine yazılmaz; o işte zaman aşımı oluşursa BM25 indeksi tutarsız kaydedilmez veya kullanılmaz. NLTK zaman aşımının gerçek nedeni günlükteki girdi bilinmediğinden kesin olarak belirlenmemiştir.
- Zeyrek sesbilgisi önbelleğindeki değiştirilebilir kümelerin paylaşılması ve kök özelliklerinin analiz sırasında değiştirilmesi düzeltildi. Eski BM25 `v6` cache'i kullanılmaz; `v7` bir defa yeniden oluşturulur. Eski dosyalar otomatik silinmez; FastEmbed/semantic cache sürümü değiştirilmemiştir. Özellikle büyük PDF'lerde ilk hazırlık CPU ve zaman gerektirebilir.
- Normal tek-belge ve çapraz-belge sorularında, sağlayıcı/model bütçesi daha düşük değilse PDF metni seçimi için **20.000 karakterlik bütçe** kullanılır. Seçim etiketleri ekleyebilir; bu bir tam HTTP isteği veya token sınırı değildir. Geçmiş, sistem istemi, soru ve çıktı ayrıca token tüketir; gerçek kota/maliyet sağlayıcının tokenizer ve hesabına bağlıdır. Seçilen bölümler bütün belgeyi temsil etmeyebilir; kısmi kapsam uyarısı gösterilir. Belirtilen sayfa bağlamı bütçeye sığmazsa sayfa kapsam uyarısı korunur. Özel OCR komutlarının kendi ayrı bütçeleri vardır.
- Kapanışta tamamlanmayan işlerin BM25/semantic/diğer sayıları kaydedilir; dosya adı kategori tanısına eklenmez. Bu, işleri zorla durdurmaz veya tamamlanacağını garanti etmez. Ağ ve yerel indeks işleri devam ediyorsa kapanıştan sonra yeniden hazırlık gerekebilir; FastEmbed ve spaCy normal kullanımda kalır.
- NLTK veri güvenliği uyarısı sürerse proje dizininde `id; namei -l data/system/nltk_data` çıktısıyla sahibi, izinleri ve üst dizinleri inceleyin. Kapsayıcıda UID eşlemesi de farklı olabilir. Başka hesaplara ait veriler üzerinde körlemesine `chown -R`/`chmod -R` yapmayın veya NLTK güvenlik denetimini kapatmayın. İlgili `punkt_tab` doğrulamasının başarılı olması, arama yolundaki tüm diğer dizinlerin güvenilir olduğunu kanıtlamaz. Hangi yolun reddedildiği ve kullanıcı/container UID'leri belirlendikten sonra hedefe özel çözüm seçilmelidir.

**Sınırlı yerel gerçek belge denemesi:** Kullanıcının izin verdiği 61 sayfalık PDF'nin çıkarılmış metnindeki 1.000 farklı uygun sözcükte, düzeltilmiş analizcinin normal ve tek-sözcük yolu karşılaştırıldı; gerçek BM25 indeksi oluşturuldu ve denemede zaman aşımı gözlenmedi. Bir genel soru için yerel seçki yaklaşık 17.929 karakterdi. Bu, kullanıcının bilgisayarındaki eski hatanın aynen yeniden üretildiği veya giderildiğinin, gerçek servis payload'ı/maliyeti veya yanıt doğruluğunun kanıtı değildir; özel PDF ZIP'te bulunmaz. Bu sürüm yerel Xvfb testlerinden sonra kullanıcı makinesinde Docker ve yeni AppImage ile ayrıca doğrulanmalıdır.

## Gerekenler

- Debian 13 (veya uyumlu Linux), **x86_64**, internet ve boş disk alanı.
- Docker Engine kurulu, daemon çalışır ve kullanıcınız Docker'a erişebilir durumda olmalı. Yoksa [Debian Docker kurulum belgeleri](https://docs.docker.com/engine/install/debian/) ile kurun. Betik otomatik paket kurmaz, sistem yapılandırmanızı değiştirmez. Docker grubunun root düzeyinde yetki verdiğini unutmayın.
- Gerçek pencere için grafik oturumu, yerel X11 veya XWayland, `DISPLAY` ve `xauth` gerekir. Debian'da gerekiyorsa: `sudo apt install xauth`. Yerel X11 cookie'si sadece bu çalıştırma için geçici dosyaya kopyalanır; `xhost +` kullanılmaz. SSH/uzak veya Docker Desktop ekranları desteklenmeyebilir.
- İlk temel kurulum için birkaç GB boş alan önerilir; isteğe bağlı ML paketleri daha fazla alan ve RAM gerektirebilir.

## Tek betikle kullanım

ZIP'i çıkarıp proje dizinine girin:

```bash
cd pdf-chat
chmod +x pdf-chat.sh
./pdf-chat.sh
```

Menüden tüm adımları, AppImage'ı, testleri veya pencereyi seçin. Doğrudan komutlar:

```bash
./pdf-chat.sh --all       # Docker imajı + testler + AppImage
./pdf-chat.sh --all-run   # Yukarıdakilerden sonra Docker penceresini aç
./pdf-chat.sh --run       # Mevcut imajla pencereyi aç; imaj yoksa oluştur
./pdf-chat.sh --test      # Birim testleri + Xvfb pencere testi
./pdf-chat.sh --models    # Modelleri Docker içinde indir ve doğrula
./pdf-chat.sh --appimage  # Docker'da AppImage üret; imaj yoksa oluştur
./pdf-chat.sh --build     # Docker imajını oluştur/güncelle
./pdf-chat.sh --shell     # Kaynakları yazılabilir bağlı geliştirme kabuğu
./pdf-chat.sh --help
```

`src/` kodunu değiştirince pencereyi yeniden açmanız yeterlidir. Bağımlılıklar veya Dockerfile değiştiğinde `--build` yapın. Betik eski imajda NLTK, Zeyrek, spaCy, FastEmbed, bm25s, tiktoken, tkinterweb, Cohere SDK, mistune veya spaCy modeli eksikse imajı otomatik yeniden derler. `INSTALL_OPTIONAL=1` ile OCR araçları, Python paketleri ve Türkçe/İngilizce dil verileri de kontrol edilir; eksikse imaj yeniden derlenir. Değişken belirtilmemişse, eski imajdaki çalışan OCR kurulumu otomatik imaj onarımında korunmaya çalışılır. `--build` ve `--all` için OCR isteniyorsa değişkeni yine açıkça belirtin. `--all` her seferinde Docker build çalıştırır; değişmeyen katmanlar önbellekten kullanılabilir.

Uygulamanın Docker verileri proje içindeki `data/` altında kalır: kullanıcı dosyaları ve kütüphanelerin kullanıcı önbellekleri `data/user/`, merkezi ayarlar ve modeller `data/system/` içindedir. Ayrı bir `data/home/` oluşturulmaz; Docker içindeki `HOME`, `/data/user` olarak ayarlanır.

Eski sürümde `data/home/` varsa **uygulamanın eski penceresini kapatıp** yeni betiği çalıştırın. Betik içeriği `data/user/` içine taşır; mevcut dosyaların üzerine yazmaz. Ad çakışmaları olursa eski sürümler `data/user/.home-tasima-yedegi.*` klasöründe korunur ve yolu ekranda gösterilir. İçeriği kontrol ettikten sonra gerekmeyen yedeği siz silebilirsiniz. Taşıma hatasında eski konumda kalan dosyalar silinmez; hata giderildikten sonra betik tekrar çalıştırılabilir. Eski Docker imajı `HOME` değeri de kontrol edilerek gerekirse yeniden derlenir.

Varsayılan olarak kullanıcı ev dizini uygulamada `/documents` yoluna **salt okunur** bağlanır; dosya seçici buradan başlar. PDF'leriniz `İndirilenler`, `Belgeler` veya başka bir ev alt klasöründeyse bu klasörlere buradan erişebilirsiniz. Container, bu dizinde kullanıcı tarafından okunabilen özel dosyaları da okuyabilir; yalnızca ihtiyaç duyulan bir alt klasörü paylaşmak daha güvenlidir:

```bash
PDFCHAT_DOCUMENTS_DIR="$HOME/Belgeler" ./pdf-chat.sh --run
```

Ev dizini dışındaki diskler ve mutlak sembolik bağlantılar otomatik görünmez. Onları seçmek için ilgili mevcut dizini aynı şekilde belirtin. Varsayılan salt okunur erişimle o dizine kaydedemezsiniz; yazılabilir `/exports` klasörü proje içindeki `documents/` klasörüne bağlıdır. Kaydetme penceresinde `/exports` yolunu seçin. Gerekirse ve sonuçlarını kabul ediyorsanız `PDFCHAT_DOCUMENTS_MODE=rw` kullanarak seçilen dizine yazma izni verebilirsiniz; uygulama o dizindeki dosyaları değiştirebilir veya silebilir.

Klasörün mevcut olması gerekir. API anahtarları Docker'a otomatik aktarılmaz; arayüze girilebilir. **Keyring yoksa kaydedilen API anahtarı düz metin ayar dosyasında bulunabilir**; veri ve günlükleri paylaşmadan önce gizli bilgileri temizleyin. Anahtar alanına girilen son değer, alan terk edildiğinde, sağlayıcı değiştirilirken, soru gönderilirken veya pencere kapatılırken kaydedilir. Alanı silmek eski anahtarın veya ortam değişkeninin geri gelmesini engeller. Kayıt ve doğrulama farklı durumlardır. Sağlayıcı seçildiğinde kayıtlı anahtar, anahtar değiştirildikten sonra alan terk edildiğinde yeni değer arka planda denetlenir; **Kontrol** düğmesiyle yeniden denenebilir. Ollama Cloud için kimlik doğrulamalı `/api/usage?range=24h`, Groq için `/openai/v1/models`, Cohere için `/v1/models` GET uç noktası kullanılır. Kontrolde anahtar ilgili sağlayıcıya gönderilir; PDF veya sohbet gönderilmez ve Ollama kullanım verileri kaydedilmez. 401 geçersiz veya süresi dolmuş anahtar olarak, ağ hatası/403 yetki/429 hız sınırı ve beklenmedik yanıt ise doğrulama yapılamadı olarak gösterilir. Doğrulanmış anahtar belirli bir modele erişimi garanti etmez. Ayar dosyası yazılamazsa uyarı gösterilir. Keyring geçici olarak kullanılamadıysa, kaydedilen anahtar daha sonra da ayar dosyasında kalabilir; alanı silip başka bir alana geçtikten sonra anahtarı yeniden girmek kullanılabilir keyring üzerinden kaydetmeyi tekrar dener.


## Günlüklerdeki önbellek ve sağlayıcı sorunları

- Belge TOML önbelleği standart `tomli-w` yazıcısıyla hazırlanır; geçerli biçim ve içerik karşılaştırması yapıldıktan sonra aynı dizindeki geçici dosyadan atomik olarak değiştirilir. Önceki bozuk cache okunamazsa PDF yeniden ayrıştırılır; yazma başarısızsa eski dosya korunur. Geçerli ama önceden sessizce içeriği değişmiş eski cache'ler otomatik saptanamaz. Önbellek uygulama verisidir; PDF dosyası değiştirilmez.
- Cohere SDK ve `mistune` temel Docker/AppImage bağımlılıklarıdır. Yeni `--run` eksik imajı algılayıp derlemeyi dener. Yeniden derlenmiş AppImage gerekir; mevcut eski AppImage kendiliğinden güncellenmez. Tesseract OCR için `INSTALL_OPTIONAL=1 ./pdf-chat.sh --all-run` kullanın.
- **Groq model listesi (5 Kasım 2026):** Sohbet menüsü GPT-OSS 20B ve 120B, Qwen3.8-27B (önizleme), Llama 3.1/3.3 (Enterprise), MiniMax M2.7 ve Muse Spark Open'ı (önizleme/Enterprise) içerir. Erişim ve fiyat hesap/plan bazındadır; menü bunları doğrulamaz. Yeni ayarda ekonomik varsayılan GPT-OSS 20B'dir; eski kayıtlı model sessizce değiştirilmez ve güncel listede yoksa yanında gösterilerek durumu bildirilir. Groq'un yayınladığı listeler ve [kullanımdan kaldırma tarihleri](https://console.groq.com/docs/deprecations) değişebilir; liste canlı olarak yenilenmez. Ses, konuşma üretimi ve güvenlik sınıflandırma modelleri PDF sohbet menüsüne eklenmedi. Qwen'in görsel özelliği bu değişiklikle etkinleştirilmedi; uygulama bu sohbet yolunda PDF metni gönderir.
- Groq'un yayımladığı model **bağlam penceresi**, tek isteğin hesap hız limitiyle aynı değildir. Yerel varsayılan tahmini TPM bütçesi 8.000'dir; bu değer her hesabın gerçek limiti veya limitin aşılmayacağı garantisi değildir. [Groq hesap limitlerinizi](https://console.groq.com/settings/limits) kontrol edin; RPM, günlük, ayrı giriş/çıkış ve diğer sınırlar da etkili olabilir. İsteğe bağlı olarak hesabınızdaki **seçili modelin** gerçek sınırına göre `PDFCHAT_GROQ_TPM_LIMIT=2000 ./pdf-chat.sh --run` gibi yerel bütçeyi ayarlayabilirsiniz; değişken Docker GUI'ye aktarılır. Büyük bir değer daha fazla metin, token ve ücret anlamına gelebilir; Developer plandaki 250.000 TPM varsayılan yapılmaz. Modelin context penceresi ve güvenlik payı ayrıca uygulanır. Sağlayıcı tokenizer'ı ve anlık kullanım farklı olabileceğinden sunucu isteği yine reddedebilir.
- Groq chat isteklerinden API referansında desteklenmediği belirtilen `frequency_penalty` ve `presence_penalty` alanları çıkarıldı. Gerçek model/anahtar denenmedi; akışlı ve akışsız HTTP gövdeleri taklit testlerle kontrol edildi.
- Groq “model terms acceptance” yanıtı verirse uygulama ilgili modelin güvenilir `console.groq.com` Playground adresini ve koşulları kuruluş yöneticisinin incelemesi gerektiğini gösterir. Koşullar uygulama tarafından otomatik kabul edilmez; kabul, model erişimini veya fiyatını garanti etmez. Bilinmeyen/kapatılmış/hesaba kapalı model hatasında istekten alınan model kimliği gösterilir; neden kesin bilinmiyorsa olasılıklar belirtilir. Bu hatalarda otomatik model değişikliği veya ek üretim isteği yapılmaz. Sunucunun hata metnindeki URL doğrudan açılmaz veya güvenilir adres olarak kullanılmaz.
- Groq bir modele erişim hatası verdiğinde artık varsayılan başka bir modele sessiz geçilmez; hesapta erişilebilir bir modeli kendiniz seçebilirsiniz. Başarılı anahtar kontrolü belirli bir modelin kullanılabileceğini garanti etmez. 403 yetki, 401 anahtar ve genel 404 uç nokta hataları ayrılır. Sürüm/hesap/yetki/kota durumları değişebileceğinden sağlayıcı modellerini ve limitlerini kendi panelinizde doğrulayın. Normal soru-cevap ve doğrulanmış OCR planında otomatik üretken tekrar yapılmaz; bir işlem en fazla bir üretken istek başlatır.
- Yapısal metin günlüğünde "ham metin korundu" sayısı **toplam sayfa değil**, yapısal metin yerine ham metni tercih edilen sayfaların sayısıdır. Bunlar OCR doğruluğu veya tüm içeriğin eksiksizliği kanıtı değildir. İndeksler hazır değilken daha büyük anahtar sözcük bağlamı seçilebilir; tamamlanmaları zaman alabilir.

## AppImage

Çıktı: `dist/pdf-chat-3.12.0-x86_64.AppImage` ve yanında `.sha256`. Sürüm `APP_VERSION` ile değiştirilebilir. Derleme sırasında imzalı değil, SHA-256 sabitlenmiş resmi appimagetool 1.9.1 ve type2-runtime 20251108 indirilir ve doğrulanır. AppDir ve nihai AppImage, import ve Xvfb uygulama penceresi duman testlerinden geçmeden sonuç dosyası değiştirilmez. Araç ve runtime URL/hash değerleri `scripts/appdir_builder.sh` içindedir.

```bash
chmod +x dist/pdf-chat-3.12.0-x86_64.AppImage
./dist/pdf-chat-3.12.0-x86_64.AppImage
```

FUSE bağlantısı engellenirse ayıklayıp çalıştırma denenebilir:

```bash
APPIMAGE_EXTRACT_AND_RUN=1 ./dist/pdf-chat-3.12.0-x86_64.AppImage
```

AppImage verileri varsayılan olarak `~/.local/share/pdf-chat/data/{user,system}` altında tutulur; böylece Docker'ın `data/user` + `data/system` düzeniyle aynı biçimi paylaşır. Eski `~/.local/share/pdf-chat/{user,system}` düzeninden geçiş ilk açılışta otomatik ve tek yönlüdür: klasörler olduğu gibi taşınır, hiçbir veri silinmez; yeni dizin doluysa eski veri `data/` altında `*.eski-duzen-yedegi-*` yedek klasörüne konur. Docker `data/` diziniyle otomatik ortak değildir. AppImage, Debian Bookworm tabanında hazırlanır; Debian 13 üzerinde çalışması hedeflenir ancak her Linux dağıtımında veya görüntü sunucusunda uyumluluk garanti edilmez.

## Dil ve arama modelleri

NLTK, spaCy 3.8, FastEmbed, bm25s ve tiktoken Docker imajında varsayılan bağımlılıktır. `xx_sent_ud_sm` 3.8.0 spaCy modeli de resmi GitHub yayımından SHA-256 doğrulanarak imaja kurulur. Kurulum için internet gerekir. Mevcut eski imaj kullanılıyorsa `./pdf-chat.sh --build` ile güncelleyebilirsiniz; diğer komutlar da gereken paketleri ve tiktoken verisini kontrol eder.

### Sabit FastEmbed modelini yerleştirme

Çok dilli FastEmbed modeli bir kez indirilir ve `data/system/models/fastembed-pinned/` altında kalır. Tek yönetim betiği bu klasörü doğrulayıp modeli Docker imajına yerleştirir; `--appimage` aynı dosyaları AppImage içine de kopyalar. **Kaynak ZIP'inde model dosyaları yoktur**; ilk kurulumda internet gerekir. Sonraki açılışlarda yerleşik FastEmbed için indirme gerekmez:

```bash
./pdf-chat.sh --build       # İlk seferde modeli hazırlar, Docker imajına yerleştirir
./pdf-chat.sh --models      # NLTK verilerini hazırlar ve gerçek model çıkarımını sınar
./pdf-chat.sh --run
./pdf-chat.sh --appimage    # İstenirse FastEmbed dahil AppImage üretir
```

`--run`, eski imajda model yoksa otomatik derleme başlatır. Model ve dört tokenizer/konfigürasyon dosyası Hugging Face `qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q` deposunun `faf4aa4225822f3bc6376869cb1164e8e3feedd0` revizyonuna sabitlenmiştir. ONNX dosyası **235.052.644 bayt**; SHA-256: `634d0f66c29dc934c8fa72b8a4fe91dd4d420a22f1d82a241058d4316e659a99`. Bütün dosyalar boyut ve SHA-256 ile doğrulanır; Docker derlemesinde ayrıca gerçek 384 boyutlu vektör üretilir. AppImage self-test'i de modeli çevrimdışı çalıştırır. Uygulama açılırken yerleşik dosyaların boyutları kontrol edilir; her açılışta tüm dosyalar tekrar hash'lenmez.

Bağlantı kesilirse `.part` dosyaları bu kalıcı dizinde bırakılır, yeniden çalıştırılan komut sunucu Range isteğini destekliyorsa kaldığı yerden devam eder; desteklenmiyorsa dosya baştan indirilir. Doğrulanmamış dosya tamamlanmış gibi kullanılmaz. Eski `data/system/fastembed/` önbelleği ve önceki kısmi indirmeler otomatik silinmez. Aynı dosyaya ait tanınabilir Hugging Face LFS blob veya `.incomplete` önbelleği varsa, kaynak değiştirilmeden yeni indirme alanına kopyalanıp devam ettirilir; adlandırma farklıysa yeniden başlar. Bu model GGUF üretken sohbet modeli değildir; yerel anlamsal aramada kullanılır.

Modelin kalıcı indirme klasörü, Docker imajı ve üretilirse AppImage ayrı disk alanı kullanır; model dosyaları toplamı yaklaşık 252 MB'dır. Derleme için ayrıca birkaç GB boş alan gerekebilir. Kullanıcı `data/` ve `documents/` dizinleri Docker derleme bağlamına alınmaz. Sadece tek betik derleme sırasında doğrulanan model dosyalarını geçici derleme alanına koyar; doğrudan `docker build` yerine `./pdf-chat.sh --build` kullanın.

NLTK `punkt_tab` ve `stopwords` verileri `data/system/nltk_data` altında saklanır; eksikse önce imaj/AppImage içindeki gömülü kopyadan buraya kopyalanır, gömülü kopya yoksa arka planda veya `--models` ile bir kez indirilir. NLTK 3.10+ grup veya herkes tarafından yazılabilir verileri güvenlik nedeniyle reddeder. Uygulama yalnız kendi `nltk_data` kökünde ve kullanılan `punkt_tab`/`stopwords` verilerinde, geçerli kullanıcıya ait dosya/klasörlerin grup ve diğer kullanıcı yazma bitlerini kaldırır; veriyi silmez ve `chown` yapmaz. Farklı UID'ye ait veya izinleri değiştirilemeyen veriler için uyarı verir; özel `NLTK_DATA` veya sembolik bağlantılı üst yolların izinlerini otomatik değiştirmez. İzinleri daraltmak önceden değiştirilmiş dosyaların bütünlüğünü doğrulamaz. AppImage'da bunlar AppImage içinde de gömülüdür ve ilk açılışta `~/.local/share/pdf-chat/data/system` altına kopyalanır; ağ indirmesi gerekmez. `PDFCHAT_AUTO_DOWNLOAD=0` eksik NLTK/model verisi indirmelerini kapatır; diğer tüm ağ trafiğini kapatmaz. Eski kurulumlarda FastEmbed'in geleneksel Hugging Face önbelleği de desteklenir.

## PDF HTML görüntüleyici

`tkinterweb` Docker ve AppImage bağımlılıklarına dahildir; PyMuPDF ile PDF'in HTML/görsel penceresinde kullanılır, sohbet yanıtlarını biçimlendirmez. Tkhtml başlatılamazsa görsel PDF penceresi Canvas yedeğine geçer. Kullanıcının bilgisayarına ayrı pip kurulumu gerekmez. Docker bağımlılıkları güncellendiğinde `./pdf-chat.sh --build`, AppImage için `./pdf-chat.sh --appimage` çalıştırın.

**Görüntüleyici araç çubuğu (arama/gezinme):** HTML görüntüleyicide **Bul** çubuğu vardır: yazılan kelime regex'e kaçırılmış olarak `find_text` ile tüm eşleşmeleri vurgular, "N eşleşme · i/N" sayacı verir; ▲/▼ (veya kutuda Enter) eşleşmeler arasında döngüyle kaydırır, kutuyu boşaltmak vurguları temizler, pencerede Ctrl+F çubuğa odaklanır. **Sayfaya git:** sayfa numarası girilip "Git" denince ilgili sayfanın "Sayfa N / M" başlığına kaydırılır (sınır dışı girişte uyarı). Dönüştürücü her fiziksel sayfayı `id='sayfa-N'` bloğuna çevirir; **metin katmanı olmayan (taranmış) sayfalar artık sessizce düşürülmez** — yer tutucu notla ("Bu sayfada metin katmanı yok… OCR dizini oluşturulursa aramaya katılır") görüntülenir, böylece HTML'deki sayfa sayısı PDF'in fiziksel sayfa sayısıyla aynıdır. Bozuk/şifreli PDF açık ve çevrilebilir hata mesajıyla reddedilir (`FileDataError` dahil). Bilinen sınırlar: başlıkta fiziksel sayfa numarası kullanılır (basılı etiket farklı olabilir); görüntüleyici yakınlaştırma tkinterweb/tkhtml motorunun yeteneklerine tabidir.

## İsteğe bağlı özellikler

Ek dönüşüm/arama paketleri için `INSTALL_OPTIONAL=1 ./pdf-chat.sh --all` kullanılabilir. Bu kurulum `pymupdf4llm` paketini layout modeli gerektirmeyen 0.2.x aralığında tutar. Daha yeni bir sürüm dışarıdan kurulup PyMuPDF varsayılan tablo davranışını değiştirse bile uygulamanın tablo adayları çizgi tabanlı yöntemi ister; bu, tespitlerin doğruluğunu garanti etmez. `llama-cpp-python` ve GGUF modeli isteğe bağlıdır. Uygulama `data/system/models/` ve yapılandırılmış yolları kontrol eder; model yoksa bilgilendirir, otomatik GGUF indirmez ve regex yedeğiyle devam eder. Model dosyasının bulunması tek başına çıkarım yapılacağını garanti etmez; uyumlu `llama-cpp-python` ve uygulama yapılandırması da gereklidir.

Granite gibi `embedding`/`rerank` adını taşıyan GGUF dosyaları algılanabilir ama yazı üreten ön işlemci olarak seçilmez. Bu uygulama şu anda bir `llama-server /v1/embeddings` uç noktasına bağlı değildir; klasöre embedding GGUF koymak veya sunucu açmak belge indeksine otomatik entegrasyon sağlamaz. Mevcut semantik belge indeksi FastEmbed kullanır. GGUF çalıştırılması için ayrıca uyumlu çalışma zamanı ve uygun model gerekir; otomatik indirme yoktur.

Kullanıcının verdiği `src/vnlp_patch.py` uygulamaya dahil edilmiştir ve yanıtların yazı sistemi (Latin/Arap/CJK) tespiti için kullanılır. Bu dosyanın isteğe bağlı VNLP normalizasyonu/NER işlevleri uygulamanın belge ve sorgu akışına otomatik uygulanmaz. Bunlar ayrı `vngrs-nlp` kütüphanesi gerektirir; 0.2.4 sürümünün TensorFlow `<2.16` gereksinimi Python 3.12 için uygun resmi wheel sunmadığından bu kütüphane varsayılan imaja kurulmaz. `vngrs-nlp` AGPL-3.0 lisanslıdır. Sürüm aralıkları kullanılır; bağımlılık kilit dosyası yoktur. Bütün isteğe bağlı kombinasyonlar, API çağrıları ve belge biçimleri sınanmış değildir.

## Test kapsamı

`--test` otomatik model/veri indirmelerini kapatarak birim ve Xvfb GUI testlerini çalıştırır. Her iki test aşamasında kaynak, test, yönetim betiği, Dockerfile, bağımlılık listeleri ve `scripts/` klasörü güncel proje klasöründen salt okunur bağlanır; eski imajdaki yönetim betiğiyle yeni testler karıştırılmaz. Bağımlılık veya Dockerfile içeriği değişmişse yine de `--build` ile imajı güncelleyin. Xvfb sanal ekran testlerinde gerçek masaüstünde pencere açılmaz; Docker `--init`, `xvfb-run` aracının container PID 1 olmasıyla görülebilen hazır-sinyali beklemesine karşı kullanılır ve her GUI testi ayrı raporlanır. AppImage derleme container'ında da `--init` kullanılır. Önceki sürümde bu iki Docker aşaması kullanıcının gerçek ortamında başarıyla tamamlandı. Kullanıcının 61 sayfalık gerçek PDF'siyle belge önbelleği tekrar okuma testi ve yerel sentetik PDF ile bozuk önbellekten kurtarma denendi. Cohere'un gerçek ClientV2 SDK'sı ağa çıkmayan HTTP taklidiyle; Groq model hatası ve yeniden deneme GUI'si taklit sağlayıcıyla denendi. Asistanın test ortamında geçerli sağlayıcı anahtarı ve canlı model denenmedi. Kullanıcının kendi denemesinde Groq yanıtları da alındı; kayıtta başarılı yanıtların model kimlikleri yer almıyor. Kullanıcının 5 Kasım 2026 tarihli bir önceki sürüm denemesinde Docker genel testleri 945 geçti/169 atlandı, Xvfb aşaması 215 geçti; AppImage oluşturuldu ve duman testleri geçti. Yeni Groq hata mesajı düzeltmesinden sonra Docker/AppImage yeniden test edilmelidir. OCR dahil kendi makinenizde `INSTALL_OPTIONAL=1 ./pdf-chat.sh --all` ile yeniden oluşturabilirsiniz.

### Gerçek belgeyle sınırlı yerel deneme

Kullanıcının paylaştığı 61 sayfalık, metin çıkarılabilen PDF ile çevrimdışı deneme yapıldı; PDF kaynak ZIP'ine dahil değildir. 39 sayfada metin kaybı riskine karşı ham metin yedeği kullanıldı, bu sayfalarda 23 benzersiz tam satır başlık adayı geri işaretlendi. BM25/Zeyrek ve gerçek FastEmbed, 1.182 parça üzerinde çalıştı. Test ortamında BM25 kurulumu yaklaşık 14–16 saniye, FastEmbed indeksi yaklaşık 81 saniye sürdü; bunlar kullanıcının bilgisayarında hız tahmini değildir.

6.000 karakterlik örnek bağlamda, elle seçilmiş 10 doğrudan isim/kavram sorusunun tümünde aranan kelime seçkide bulundu. İsim verilmeden sorulan altı ek sorunun beşinde beklenen anahtar kelime bulundu; bir teknik kavram sorusunda ilgili sayfa ve kavram seçilmedi. Düzeltmeden önce gerçek belgede tek sözcüklü `Gestell` sorgusunun BM25 ilk beş adayı 60. sayfadandı ve terimi içermiyordu; düzeltmeden sonra terimi içeren 40. sayfa bulundu. `Seinsgeschichte` sorgusunda da önce ortak bilinmeyen kökü nedeniyle 60. sayfa dönüyorken sonrasında 40. sayfadaki eşleşme bulundu. İsmi vermeden sorulan dolaylı teknik kavram sorusu bu Zeyrek düzeltmesinden hemen sonra da bulunamadı; sonraki sözcük ipucu deneyi aşağıda açıklanmıştır. Bu küçük, elle hazırlanmış deney genel başarı oranı değildir ve kelime bulunması doğru yanıt garantisi değildir. Genel soru için son örnek bağlam 14 farklı sayfadan yaklaşık 5.371 karakter içerdi; bu 61 sayfanın tamamı veya tam özet değildir. Gerçek sağlayıcı çağrısı yapılmadı: tek çağrı ve kapsam/kaynak uyarıları taklit sağlayıcıyla denendi.

### Tekrarlanan başlıkların bağlam maliyeti

Aynı gerçek belgede ve aynı 6.000 karakter bağlam bütçesinde elle seçilmiş 16 soru, önceki ve güncel seçimle karşılaştırıldı. Sayfa/başlık etiketleri çıkarıldığında kalan toplam bağlam yaklaşık **51.471 → 62.368 karakter** oldu (satır ayraçları da dahildir); başlık etiketi sayısı **594 → 420** düştü. `cl100k_base` ile 16 bağlamın toplam sayımı **37.126 → 36.839 token** oldu; 5 soruda token sayısı yükseldi, 11 soruda düştü. Bu sayaç sağlayıcının kendi tokenizer'ı veya gerçek faturalama değildir. Daha çok seçilmiş metin, daha iyi yanıt veya belgenin tamamının kullanılması garantisi değildir. Aynı kontrol anahtar kelimeleri önce ve sonra 15/16 soruda bulundu; dolaylı teknik kavram sorusu hâlâ başarısızdır. Gerçek API çağrısı yerine taklit yanıtla tek çağrı ve kaynak filtresi kontrol edildi.

## Yerel işlemler ve otomatik çevrimiçi yönlendirme

Bu mod üretken bir yerel model değildir. PDF açıkken, API anahtarı olmadan şu **açık komutlar** tek etkin PDF'de çalışır. Tam liste için sohbet kutusuna `yerel yardım` yazın:

- `12. sayfayı göster`; `2-4. sayfaları göster`: Fiziksel PDF sayfaları; çok uzun sayfa/aralık sonuçları görünüm sınırında kesilir ve belirtilir. Aralık en fazla 10 sayfadır. PDF üzerindeki basılı numaralandırma fiziksel sayfadan farklı olabilir.
- `Sayfa 380–382 arasında yer alan metnin tamamını metin olarak buraya aktar` veya `380-382. sayfaların tamamını yaz`: Tek etkin PDF için fiziksel sayfalardaki **yüklü çıkarılmış metni** çevrimiçi modele göndermeden sayfa sırasıyla gösterir. Aynı anda en fazla 10 sayfa; sayfa başına 24.000 karakter gösterilir ve aşım, boş metin veya OCR hatası açıkça belirtilir. Normal aralık görünümündeki 6.000 karakter sınırı bu komutta uygulanmaz. Çıkarım baş/son boşluklarını normalize edebilir; belge üzerindeki düzen, metin sırası veya OCR doğruluğu garanti değildir. Sonuç kaydırılabilir düz metin olarak gösterilir ve sohbet geçmişinde saklanabilir. Basılı sayfa numaraları farklı olabilir. Çapraz PDF modunda komut çevrimiçine yönlenmez, tek PDF moduna dönmeniz istenir. Özet veya yorum içeren karma istekler bu doğrudan aktarım komutu değildir.
- `sayfa 380 metni: 24001-48000`: Tek etkin PDF'nin **yüklü** fiziksel sayfa metninden belirli bir karakter aralığını yerel olarak getirir. Konumlar 1’den başlar, iki uç dahildir; her istek en fazla 24.000 Unicode kod noktasıdır (bayt veya görünür harf sayısı değildir). Sayfa metni çıkarımı baş/son boşluklarını temizlediğinden konumlar orijinal PDF baytlarıyla aynı değildir. Gösterilen aralık, toplam karakter sayısı ve varsa sonraki komut bildirilir; istenen son konum sayfa sonunu aşarsa gösterilen gerçek son yazılır. Geçersiz istek, belirsiz sayfa sınırı, boş metin veya OCR hatası açıkça bildirilir. Metin güncellenirse konumlar da değişebilir. Yeni OCR, dosya değişikliği veya çevrimiçi istek yapılmaz; OCR, düzen ve metin doğruluğu garanti değildir. Sonuç düz metin ve kaynak sayfasıyla sohbet geçmişinde kalabilir; sonraki normal çevrimiçi sorularda sohbet geçmişi gönderilebilir. Çapraz PDF modunda ve bu komutun bozuk biçimlerinde de API'ye düşülmez.
- Uzun sayfanın ilk parçası ve sonraki parçaları, **doğrulama kodu içeren devam komutunu** ayrı satırda verir. Bu satırın tamamını sohbet kutusuna yapıştırın. Kod, çıkarılmış/yüklenmiş ve kenar boşlukları temizlenmiş sayfa metninin SHA-256 parmak izidir. Sonraki istek sırasında yüklü metin farklıysa parça gösterilmez; yeni ilk parçadan yeniden başlayın. Kod yazılmadan yapılan manuel aralıklar hâlâ kullanılabilir, fakat önceki parçayla eşleşmeleri doğrulanmaz ve bu durum belirtilir. Bu kod PDF dosyasının kimliği veya imzası değildir; belgedeki görseli, çıkarımın doğruluğunu ve tamlığını doğrulamaz. Diskteki PDF değiştirilse de metin uygulamada yeniden yüklenmediyse bu kontrol değişikliği tespit etmez. Farklı PDF'lerde aynı yüklü sayfa metni aynı kodu üretir. Kod ve alıntı sohbet geçmişinde saklanabilir.
- `belge kaç sayfa?`, `belge istatistikleri`, `kelime sayısı`, `karakter sayısı`: Sayımlar çıkarılmış veya OCR metnine bağlıdır; kelime sayımı yaklaşık, karakter sayımı boşluklar dahildir.
- `PDF üstverisi`, `yer imlerini listele`, `başlıkları listele`: Yer imleri PDF'de saklanmış hedeflerdir; metindeki başlıklar yalnızca mevcut markdown başlık **adaylarıdır** ve eksik/yanlış olabilir. Başlık veya yer imi olmaması gerçek belgede bulunmadığı anlamına gelmez.
- `ara: sözleşme` veya `"sözleşme" ara`: Yüklü metinde Türkçe I/İ ayrımını koruyan tam ifade araması, en fazla 10 alıntı. `sayfalar: sözleşme` eşleşen ilk 100 sayfayı, `say: sözleşme` örtüşmeyen toplam eşleşmeyi verir. Anlamca benzer ifadeleri bulmayı garanti etmez. Yüklü çıkarılmış/OCR metni eksik veya hatalı olabilir; sonuç bulunmaması PDF’de yokluğu kanıtlamaz. Yeni OCR, API isteği veya disk PDF güncellik denetimi yapılmaz. Yüklenmiş kayıt değişirse ya da işlem durdurulursa kısmi alıntı, sayım ve kaynaklar gösterilmez. Tarama sayfa ve uzun metin bloklarında durdurmayı denetler; başlangıçtaki metin bölme ve tek bir işlem sırasında anında iptal garantisi yoktur. Sayfa sınırları belirlenemeyen metinde fiziksel kaynak verilmez. Sonuçlar sohbet geçmişinde kalabilir ve sonraki çevrimiçi sorularda gönderilebilir.
  **Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında üç komut arayüzden çalıştırıldı; eşleşen sayfalar ve örtüşmeyen sayı aynı yüklenmiş metnin bağımsız sayımıyla karşılaştırıldı. Diskteki kopya değiştiğinde yüklenmiş metnin kullanılmaya devam ettiği ve uyarının gösterildiği; kayıt değiştirildiğinde kısmi çıktı/kaynakların reddedildiği kontrol edildi. Yükleme sonrası yeni OCR, ağ, tokenizer ve PDF disk okuması engellendi; ilk yükleme için OCR ve indeks başlatmaları testte devre dışıydı. Orijinal PDF değiştirilmedi. PDF görünümü veya metin çıkarım doğruluğu bu deneyde ölçülmedi.
- `bm25: sözleşme süresi`: Hazır BM25 indeksinin döndürdüğü ilk 5 aday parça. İndeks henüz hazır değilse bekleyip tekrar deneyin. İndeks atanırken aynı yüklü kayıt ve metinle ilişkilendirilir; işlem öncesinde ve sonunda kayıt, indeks nesnesi ve hazırlık durumu denetlenir. Bağ doğrulanamazsa veya bunlar değişirse aday ve kaynaklar gösterilmez. Arka planda başlayan eski bir BM25 işi, aynı metni taşısa bile onun yerine açılmış yeni bir kayda yüklenmez. Bu kayıt bağı kriptografik doğrulama değildir ve indeks içeriğinin değiştirilmediğini veya doğruluğunu garanti etmez. İndeks oluşturulurken yüklü metne ek olarak diskteki PDF’den çıkarılmış tablo adayları da kullanılmış olabilir; arama sırasında disk PDF güncelliği kontrol edilmez. Yeni OCR veya çevrimiçi istek yapılmaz. Aday sırası cevap doğruluğu veya anlam garantisi değildir; eşleşme olmaması belgede bilgi olmadığını kanıtlamaz. Durdurma, BM25 sıralama çağrısı başladıktan sonra dönüşüne kadar gecikebilir; kısmi sonuç gösterilmez. Sonuçlar sohbet geçmişinde kalabilir ve sonraki çevrimiçi sorulara eklenebilir.
  **Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF’sinin geçici kopyasında gerçek `bm25s` ve paketli Zeyrek ile 1.182 parçalık indeks oluşturuldu ve `bm25: Fusaro` arayüzden çalıştırıldı. Diskteki kopya değiştirildiğinde mevcut indeks kullanılmaya devam etti ve kapsam uyarısı gösterildi; yüklenmiş kayıt değiştirildiğinde adaylar ve kaynaklar reddedildi. İndeks oluşturma aşaması geçici PDF’yi ve yerel önbelleği okuyabilir; ilk PDF yüklemesinde otomatik OCR ve indeks başlatmaları testte kapalıydı. Komut sırasında ağ bağlantısı, API, Hugging Face tokenizer ve PDF açma/karma çağrıları engellendi. Orijinal PDF değişmedi; bu deneme sıralamanın anlamsal doğruluğunu veya PDF görünümünü ölçmedi.
- `tarihleri listele`, `e-postaları listele`, `telefonları listele`, `bağlantıları listele`, `sayıları listele`: Sayfa ve bağlam ile ilk 30 **desen adayı**. Tarihler yalnızca geçerli sayısal GG.AA.YYYY veya YYYY-AA-GG biçimlerindedir; farklı tarih biçimleri, hatalı OCR ve bazı telefon biçimleri kaçabilir. Değerlerin anlamı, güncelliği veya doğruluğu teyit edilmez. Çok uzun adaylar hem değer hem bağlamda kısaltılır ve belirtilir.
- `şekil ve tablo göndermeleri`, `gönderme ara: Şekil 1-1`: Şekil/tablo etiket satırları ile metin geçişlerini ayrı kaynak sayfalarında aday olarak karşılaştırır; doğrulanmış ilişki veya görsel çıkarımı değildir.
- `içindekiler adayları`, `pdf iç bağlantıları`: PDF metnindeki içindekiler başlıklarını ve PDF içinde saklanan bağlantıları ayrı, yerel adaylar olarak listeler. Basılı sayı fiziksel sayfaya dönüştürülmez.
- `dipnot adayları`, `dipnot ara: 18`: Bölüm/not başlığı ve not satırı, sayfa taşması ve bazı aynı sayfa dipnot eşleşmelerini **aday** olarak listeler; ilişkileri doğrulamaz. Ayrıntı ve sınırlar aşağıdadır.
- `tabloları göster`: PyMuPDF ile en fazla 50 sayfa ve 5 tablo adayı; tablo başına 30 satır, 12 sütun, hücre başına 240 karakter sınırı. Tarama/satır kesilmesi bildirilir. Özellikle taranmış veya çizgisiz tablolarda yanlış veya eksik sonuç olabilir. İlk satır başlık varsayılmaz.
- `sayfa N tablosunu göster` (örnekler: `sayfa 55'teki tabloyu göster`, `55. sayfadaki tabloları yaz`, `sayfa 3-4 tablolarını listele`): Yukarıdaki belge-geneli komutun **sayfa-hedefli** hâli; yalnız istenen sayfa(lar) taranır ve bu yolda tablo üst sınırı 8'dir (tablo başına 30 satır, 12 sütun, hücre başına 240 karakter). Tablolar sohbet penceresinde Markdown grid olarak gösterilir; ayrı bir tablo penceresi açılmaz. Aralık önce doğrulanır: başlangıç bitişten büyükse veya istenen sayfa belgeyi aşıyorsa çevrimiçi istek yapılmadan Türkçe uyarı döner. Sonuç bulunamazsa "N/M istenen sayfa denendi" kapsamıyla bildirilir. Bu da aday listesidir: çizgisiz/taranmış tablolar kaçabilir, ilk satır başlık varsayılmaz, hücreler doğrulanmalıdır. İşlem sırasında dosya parmak izi ve yüklü kimlik yeniden denetlenir; belge değişmişse kısmi sonuç reddedilir.
- `hesapla: 12,5 * 3`: Yalnız kullanıcının yazdığı sayılarla +, -, *, / ve parantez işlemi. Sayılar PDF'den alınmış veya doğrulanmış sayılmaz; bölme sonucu yuvarlanabilir.

**Sayfa gösterimi ve istatistiklerde kayıt güvencesi:** Sayfa, sayfa aralığı, karakter aralığı ve yerel istatistik komutları yalnız uygulamada yüklü metni ve kaydedilmiş sayfa sayısını kullanır. Disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez; yeni OCR veya çevrimiçi istek yapılmaz. Yüklü kayıt değişirse ya da işlem durdurulursa kısmi metin, sayım ve kaynaklar gösterilmez. Sayfa aktarımında ve istatistiklerde sayfalar arasında, uzun kelime sayımında ve sayfa metni parmak izinde bloklar arasında durdurma kontrol edilir; başlangıçtaki metin bölme ve tek bir blok işlenirken anında iptal garantisi yoktur. Metin eksik/yanlış olabilir, PDF görünümüyle birebirliği garanti edilmez. Çıktılar sohbet geçmişinde kalabilir ve sonraki çevrimiçi sorularda gönderilebilir.

Kelime sayımı Unicode `\w` dizilerini sayan yaklaşık bir ölçüdür; dilsel sözcük sayımı değildir. Karakter sayısı, sayfa metinleri arasına eklenen satır sonlarını da içerir. Sayfa metni devam parmak izi yalnız normalize edilmiş yüklü metnin karmasıdır; disk PDF'nin kimliği veya doğruluk kanıtı değildir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF’sinin geçici kopyasında sekiz sayfa/istatistik komutu arayüzde çalıştırıldı. Kelime ve karakter sayıları yüklü metin üzerinden bağımsız eski sayım yöntemiyle, sayfa parçası da aynı metnin ilgili aralığıyla karşılaştırıldı. Diskteki kopya değiştirildiğinde yüklü metnin kullanıldığı ve uyarının gösterildiği; yüklü kayıt değiştirilince sonuç ve kaynakların reddedildiği kontrol edildi. İlk yüklemenin OCR ve indeks başlatmaları testte devre dışıydı; işlemlerde ağ, yeni OCR, tokenizer ve PDF disk okuması engellendi. Orijinal dosya değişmedi; bu deney PDF görünümüne göre çıkarım doğruluğunu ölçmez.

**Başlık ve desen adaylarının kayıt güvencesi:** Bu altı komut yalnızca uygulamada yüklü çıkarılmış/OCR metnini tarar; disk PDF’nin mevcut durumu kontrol edilmez, yeni OCR veya API çağrısı yapılmaz. Yüklenmiş kayıt değişirse veya işlem durdurulursa kısmi adaylar ve kaynaklar gösterilmez. İlerleme sayfa başlarında bildirilir; iptal sayfa başlarında, desen eşleşmeleri arasında ve başlık taramasında yaklaşık 256 satırda bir denetlenir. Metnin ilk bölünmesi, tek bir uzun düzenli ifade eşleştirmesi veya tek bir satır işlenirken anında iptal garantisi yoktur. Sayfa sınırları doğrulanamazsa fiziksel kaynak verilmez. Eksik/bozuk metinde aday bulunmaması PDF’de bulunmadığını kanıtlamaz. Adaylar sohbet geçmişinde kalabilir ve sonraki çevrimiçi sorulara eklenebilir.

**Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF’sinin geçici kopyasında altı komutun aday kaynak sayfaları yüklenmiş metinden ayrı bir sayımla kontrol edildi. Diskteki kopya değiştirildiğinde önceki yüklü metnin kullanılmaya devam ettiği; yüklenmiş kayıt değiştirildiğinde kısmi aday ve kaynakların reddedildiği doğrulandı. İlk yüklemede OCR/indeks başlatmaları test için devre dışıydı; işlem sırasında ağ, yeni OCR, tokenizer ve PDF disk okuması engellendi. Orijinal PDF değişmedi. Deney adayların görsel veya anlamsal doğruluğunu ölçmedi.

Komutlar arka planda çalışır; sohbet ve sayfa kaynakları oturuma kaydedilir. Doğrudan sayfa, desen ve tablo işlemleri dil veya embedding modeli çağırmaz; BM25 komutu BM25 indeksini kullanır. Standart kipte PDF açıldığında BM25/FastEmbed indeksleri ayrıca arka planda hazırlanabilir ve CPU/RAM kullanabilir. Çapraz PDF modunda tanınan açık yerel komutlar uygulanmaz ve çevrimiçi isteğe dönüştürülmez; tek PDF moduna dönmeniz istenir. Tanınmayan veya bozuk komutlar normal soru olarak algılanabilir.

FastEmbed semantik belge indeksi, spaCy ve diğer uygulama bileşenleri normal kullanımda aktiftir; BM25 ve FastEmbed indeksleri hazırlandıkça arka planda kullanılır. Bu süreç CPU/RAM tüketebilir. `PDFCHAT_AUTO_DOWNLOAD=0` eksik model/veri indirmelerini kapatır; FastEmbed belge indeksi de bu durumda yalnız mevcut önbelleği dener. `PDFCHAT_LIGHT` eski deneysel kipi artık kullanılmaz.

İstek doğrudan yerel komutlarla yanıtlanamıyorsa, seçilen Groq, Ollama Cloud veya Cohere sağlayıcısına **ek onay penceresi olmadan** otomatik yönlendirilir. Sorunuz, sohbet geçmişi ve belgenin tamamı veya seçilen parçaları sağlayıcıya gönderilebilir. API anahtarı yoksa uyarı verilir; yerel komutlar anahtar gerektirmez. Tam metin aramasında sonuç bulunmaması veya bir aday çıkarımının başarısızlığı yanlış kesin cevap üretilerek telafi edilmez. Bu doğrudan komutlar çevrimiçi modele geçişi zorunlu kılmaz.

GGUF önişlem varsayılan olarak **kapalıdır**: model dosyasının bulunması tek başına onu yüklemez. Açıkça kullanmak isteyenler `data/system/config/config.toml` içindeki `[gguf]` bölümünde `preprocess_enabled = true` ayarlayabilir. Ayrıca Docker içindeki uyumlu `llama-cpp-python` ve **üretken** bir GGUF gerekir; sağlanan Docker imajı bu paketi otomatik kurmaz. İsteğe bağlı model açılırsa mevcut 512 gibi eski `n_threads_batch` değerleri kullanılabilir CPU sayısına ve azami 4'e sınırlandırılır; 512, batch boyutuyla karıştırılan thread sayısıdır. Varsayılan thread sayısı 2'dir. Timeout olduğunda uyumlu `llama-cpp-python` sürümünde token üretimine işbirlikçi durdurma isteği gönderilir; native prompt işleme veya eski sürümlerde anlık durma garantisi yoktur. Gerçek GGUF performansı ya da model kalitesi bu testlerde ölçülmedi.

## Yanıtların görünümü

Özet ve diğer yanıtlar yerleşim tamamlandıktan sonra gerçek metin yüksekliğine göre boyutlandırılır; pencere genişliği veya ölçek değiştiğinde yeniden hesaplanır. Yanıt sonundaki boş satırlar yalnızca ekranda temizlenir; `---`, metin içi paragraf/kod blokları ve sohbet geçmişindeki ham yanıt korunur. Çok uzun yanıtlarda metin kesilmez, gerektiğinde iç kaydırma kullanılır.

Gerçek Markdown tabloları metinle birlikte ve sırasıyla gösterilir; kod bloklarındaki veya sıradan metindeki dik çizgiler tabloya dönüştürülmez. Hücreler pencere genişliğine göre sarılır; çok geniş tablolarda kaydırılabilir metin görünümü kullanılır. Sağlayıcı yanıtı token sınırıyla kestiğini bildirirse uygulama uyarır; eksik üretilen metin görünüm düzeltmesiyle geri getirilemez. Normal yanıt veya geçmiş kaydı kaynak/güven bilgisi içermiyorsa boş bir alt bilgi alanı oluşturulmaz. Akışta satır ve sözcükler tekrarlanmaz; metin içindeki anlamlı boşluklar korunurken en sondaki boşluklar geçici görünümde bekletilir. Model, kullanıcı açıkça istemese de geçerli Markdown tablo üretirse tablo olarak gösterilir; eski oturumlarda kaydedilmiş `show_tables=false` değeri ham tabloyu düz yazıya zorlamaz. Varsayılan sistem talimatı hâlâ kullanıcı istemedikçe modele tablo oluşturmamasını söyler; sonuçta tablo varsa görüntüleyici gösterir. Akışta tekrar tahminiyle yanıt erken kesilmez; bağlantı yarıda koparsa eksik yanıt uyarılır, ikinci uç noktanın çıktısı ilkine eklenmez.

Güncel uygulamanın başlangıç günlüğünde `Kaynak sürümü: yerel-ocr-dizini-20261103` görünür. Bu satır yoksa eski kaynak dizini veya eski AppImage açılmış olabilir. Docker imajını da güncellemek için proje dizininde `./pdf-chat.sh --build` çalıştırın.

## Yerel Zeyrek

Sağlanan `src/zeyrek_combined.py` öncelikli kullanılır. Uyumlu sözlükler `src/resources/tr/` altındadır; kaynak ve lisans notları `src/resources/ZEYREK_KAYNAKLARI.md` dosyasındadır. Yerel kök analizi için harici `zeyrek` pip paketi veya NLTK `punkt_tab` modeli gerekmez. Harici Zeyrek yalnızca yerel modül başlatılamazsa denenir; ikisi de kullanılamazsa ek ayırma yedeği çalışır. Zeyrek tarafından `Unk` (bilinmeyen) olarak işaretlenen sözcükler ortak `unk` köküne dönüştürülmez; ham küçük harfli sözcük korunur. Böylece bilinmeyen özel adlar birbiriyle eşleşmez. Zeyrek kapalı veya kullanılamıyorsa ek ayırma yedeği hâlâ yaklaşık sonuç verir. Eski BM25 önbellekleri gerektiğinde yeniden oluşturulur; indeks biçimi değişmeyen uyumlu FastEmbed önbelleği korunur. `--appimage` için tüm kaynak ve sözlük dosyaları pakete dahil edilir.

## Arama katmanları ve OCR

- Dosya seçiciden açılan PDF'ler sayfa sınırlarını koruyan PDF okuyucusundan geçer. Boş sayfalar bile sonraki sayfa numaralarını kaydırmaz; eski sayfasız PDF önbelleği yeni okuyucu tarafından kullanılmaz. Yapısal metin dönüştürülürken sayfa işaretleri korunur.
- Geri yüklenen ve sonradan etkinleştirilen PDF'lerin indeksleri de başlatılır; açılışta aynı yapılandırılmış metin hazırlanır. Taranmış PDF geri yüklenirse OCR bağımlılıkları mevcut olduğunda OCR arka planda yeniden denenir. OCR çıktısı ayrı kalıcı önbellek garantisiyle saklanmaz.
- BM25 ve semantik belge indeksleri birbirini beklemeden ayrı işlerde oluşturulur. BM25 kurulumunda tekrarlanan kelimeler aynı kök analiziyle tekrar tekrar işlenmez; gerçek hız donanıma ve belgeye bağlıdır. Başlangıç, hazır olma ve bağlam seçimi günlükte görünür. Kapanış tamamlanmamış işi keserse yeniden açılışta indeks yeniden oluşturulabilir.
- Semantik indeks işi, başlatıldığı yüklü kayıt ve metne bağlanır. Aynı yolda aynı metinle yeni bir kayıt açılırsa, önceki işin cache veya yeni indeks sonucu ona kurulmaz. Aynı kayıt için daha yeni bir semantik iş başlatılırsa, henüz kurulmamış eski işin sonucu da uygulanmaz; kurulmamış yeni indeks diske kaydedilmez. Bunlar işin başlangıcında ve sonucu kayda atarken kontrol edilir. Başlamış model yükleme veya embedding çağrısı anında kesilmez. Önceden kurulmuş indeks yeni iş bitene kadar kalabilir; diske kayıt, kayda atomik atamanın dışında gerçekleşir. Kayıt bağı, disk PDF'nin değişmezliği, aradaki değişip geri dönmeler, önbellek/indeks bütünlüğü veya arama ve yanıt doğruluğu garantisi değildir. Bu kontroller tek başına indeksin her kullanımında değişmezlik garantisi vermez.
  **Sınırlı gerçek deneme:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasıyla SHA-256 doğrulanmış gerçek çok dilli MiniLM FastEmbed modeli çevrimdışı yüklendi; 1.182 parça ve 1.956 embedding girdisinden semantik indeks oluşturuldu, gerçek bir sorgu ve önbellekten yükleme denendi. Önbellek yüklemesi sırasında kayıt değiştirilince sonuç reddedildi. Model test öncesinde çevrimiçi indirildi; indeks ve sorgu sırasında soket/API bağlantıları engellendi. BM25 işçisi ve ilk yüklemedeki OCR/otomatik indeks başlatma testte taklit edildi; orijinal PDF değişmedi. Sıralamanın anlamsal doğruluğu, sağlayıcı ve kullanıcı donanımındaki hız ölçülmedi. Test modeli ve PDF ZIP'e konmadı; Docker/AppImage model kurulum düzeni değişmedi.
- Akışlı ve akışsız normal soru-cevapta ve çapraz PDF'de, semantik indeks yalnız hazırsa ve o soru için yakalanan yüklü kayıt, metin ve indeks nesnesiyle bağı doğrulanırsa kullanılır. Bağ doğrulanamazsa semantik indeks atlanır; kullanılabilir diğer yerel yöntemler çalışır. İndeks sonradan hazır olursa önceden seçilen yedek işlem bozulmaz. Çapraz yanıtta kaç PDF'nin semantik indeksinin kullanıma hazır olmadığı belirtilir. Kullanılmış olabilecek semantik indeks, bağı veya kayıt bağlam seçimi sırasında değişirse ve bu değişiklik istek öncesi kontrolünde sürüyorsa üretken istek yapılmaz; tekrar deneyebilirsiniz. Sağlayıcı hız sınırı beklemesinden sonra da Groq, Ollama ve Cohere için kontrol tekrarlanır. Belge bağlama bütçesine tam sığıyorsa veya yalnız istenen sayfa kullanılıyorsa, kullanılmayan bir semantik indeksin değişmesi tek başına normal soruyu engellemez.

  Bu, bellek içindeki nesne/bağ ve hazır olma kontrolüdür: indeksin içeriğinin yerinde değiştirilmesini veya kontrol aralarında değiştirilip geri alınmasını saptamayı, diskin ve önbelleğin bütünlüğünü, seçkinin doğruluğunu ya da kontrol ile ağ çağrısı arasında tam atomiklik sağlamayı garanti etmez. Başlamış ağ çağrısı geri alınamaz. BM25 ve semantik indeksler için kontroller ayrı uygulanır; indeks nesnelerinin içerik bütünlüğü bu kontrollerle doğrulanmaz. Doğrudan `ChatEngine` çağrıları, uygulama arayüzünün kayıt kontrolünü kendiliğinden edinmez. Tek ekonomik üretken istek ve mevcut kapsam uyarısı korunur.

  **Gerçek modelle sınırlı soru-cevap denemesi:** 61 sayfalık PDF'nin iki geçici özdeş kopyası açıldı. Birinde gerçek FastEmbed ile 1.182 parçalık indeks kurularak akışlı, akışsız ve çapraz bağlam seçiminde gerçek semantik arama çalıştırıldı. Çapraz denemede ikinci kopyanın semantik indeksi yoktu; yerel yedek ve uyarı kullanıldı. Bağ arama sırasında değiştirildiğinde akışlı ve çapraz denemelerde üretken çağrı engellendi. Başarılı üç sorunun her biri taklit sağlayıcıya bir çağrı yaptı; gerçek ağ engellendi. Model test öncesi SHA-256 doğrulanarak indirildi. BM25 işçisi ve ilk otomatik OCR/indeks başlatma taklit edildi; Zeyrek çapraz yedekte gerçek kullanıldı, orijinal PDF değişmedi. Model yanıtının veya seçilen bölümlerin doğruluğu, gerçek sağlayıcı, Docker ve yeni AppImage bu denemede ölçülmedi.
- **BM25 soru bağ güvencesi:** Akışlı, akışsız ve çapraz soru-cevapta BM25 ve semantik indeksler aynı PDF kilidi altında yakalanır; BM25 yalnız hazırsa ve kayıt, metin ile indeks nesnesine bağı doğrulanıyorsa kullanılır. Bağı doğrulanamayan veya hazır olmayan BM25 yerine kullanılabilir semantik veya diğer yerel seçim kullanılır. Çapraz yanıtta BM25 ve semantik indeks eksiklikleri ayrı sayılır. Soru için kullanılabilecek BM25'in bağı, nesnesi veya hazır olma durumu bağlam hazırlanırken ya da sağlayıcı hız sınırı beklenirken değişirse ve değişiklik kontrolde sürüyorsa üretken istek yapılmaz. Genel özet sorusunda BM25 kullanılabileceği için bu kontrol uygulanır; belgenin tümü sığdığında veya yalnız doğrudan istenen sayfa kullanıldığında kullanılmayan indeks değişimi tek başına işlemi engellemez. Çapraz bağlamda kontrol daha ihtiyatlıdır ve hazır bir indeks fiilen kullanılmasa bile değişimi işlemi durdurabilir.

  Aynı yüklü kayda ikinci BM25 işi başlatıldığında, önceki işin henüz kurulmamış sonucu daha yeni işin sonucunun üzerine yazılmaz; kurulmayan yeni indeks diske kaydedilmez. Başlamış kök bulma veya indeksleme anında durmayabilir; önceden kurulu indeks yenisi hazır olana kadar kalabilir. Diske yazma kayda atamadan ayrı olduğu için mutlak atomiklik yoktur. Kayıt ve indeks bağları kriptografik içerik doğrulaması, PDF/önbellek bütünlüğü, arada değiştirilip geri alınma algısı veya arama ve yanıt doğruluğu garantisi değildir. Kontrol ile ağ gönderimi arasında çok kısa bir yarış aralığı kalır; başlamış ağ isteği geri alınamaz. Doğrudan `ChatEngine` çağrıları arayüzün kayıt kontrolünü otomatik olarak edinmez. Tek ekonomik üretken istek ve kapsam uyarısı korunur.

  **Karma arama gerçek denemesi:** Kullanıcının 61 sayfalık PDF'sinin iki geçici özdeş kopyası açıldı. Bir kopya için gerçek `bm25s`, paketli Zeyrek ve SHA-256 doğrulanmış gerçek FastEmbed modeliyle iki indeks bağımsız işlerde paralel oluşturuldu; her biri 1.182 parçalıydı. Akışlı, akışsız ve çapraz sorguda her iki gerçek arama da kullanıldı. Çapraz sorguda ikinci kopyanın indeksleri yoktu; yedek seçim ve ayrı uyarılar gösterildi. BM25 bağı sorgu sırasında değiştirildiğinde üç yolda, semantik bağı değiştirildiğinde çapraz yolda üretken çağrı engellendi. Başarılı üç soru için taklit sağlayıcıya birer çağrı yapıldı; gerçek ağ kapalıydı. İlk yüklemedeki OCR ve otomatik indeks başlatması taklit edildi, gerçek indeks işleri sonradan paralel başlatıldı. Model önceden çevrimiçi indirildi, orijinal PDF değişmedi. Bu deneme sıralama/yanıt doğruluğunu, gerçek sağlayıcıyı veya kullanıcı bilgisayarı hızını ölçmedi; PDF ve test modeli ZIP'e konmadı.
- BM25 ve FastEmbed artık aynı sayfa-korumalı bölücüyü kullanır. Paragraf/cümle sınırları gözetilir; gerektiğinde daha küçük sınırda bölünür. Hibrit sonuçlarda sayfa ve metin eşleştirilir; tek indeks hazırsa diğerinin beklenmesi gerekmez. Tokenizer ile modelin etkin sınırını (yerleşik modelde 128 token) aşan bir ortak parça embedding sırasında alt parçalara ayrılır, vektörler ağırlıklı birleştirilir; bu yeniden indekslemeyi yavaşlatabilir. Tokenizer okunamazsa ihtiyatlı bayt yedeği kullanılır ama kesilme olmaması garanti edilmez. Arama ve yanıt doğruluğu garanti edilmez.
- “Bu belge ne hakkında?” gibi genel sorular otomatik tam özet akışını başlatmaz; bütçe aşıldığında yerel puanlanan seçkiyle ekonomik yanıt verilir ve kapsam notu eklenir. İndeksler arka planda kurulur; hazır olmadan gelen istekler mevcut yedek yollarla çalışır. Yeni içerik-duyarlı indeks anahtarı eski indeks önbelleklerine dokunmaz; ilk kullanımda yeni indeks kurulur.
- Yapılandırılmış metinde `#` ile belirlenen başlık adayları ve bunların **gerçek fiziksel sayfaları**, hiyerarşik olarak sonraki parçalara üstveri olarak eklenir. Aynı tespit edilmiş Markdown tablosu parçalara bölündüğünde sütun adları ve ayırıcı satırı ilgili parçalara bağlanır. Bu terimler BM25 ve FastEmbed aramasında kullanılır; seçilen kanıtın yanına da bütçe elverdiğince eklenir. Bölüm başlığının sayfası, içerik parçasının sayfasıyla karıştırılmamalıdır. Alan azaldığında önce üst düzey başlıklar, gerekirse tablo başlığı çıkarılabilir; parça ayrıca kısaltılabilir. Gerektiğinde yeni BM25 `_v6_` ve FastEmbed `_v5_` yerel önbellekleri oluşturulur; eski dosyalar otomatik silinmez.
- Normal parçalı aramada, aynı sayfada ardışık seçilen parçalara ait uygulamanın ürettiği **tamamen aynı** başlık etiketleri bir kez gösterilir. Başlık zinciri değişirse veya ara parçada başlık bilgisi yoksa etiket yeniden gösterilir. Belge metnine dokunulmaz; tabloların sütun başlıkları her ilgili parçada tutulur. Ayrılan alan başka yüksek puanlı kanıtlara kullanılabilir. Bu seçim garantisini artırmaz ve genel özet seçimi farklı bir yoldan çalışır.
- Başlıklar ve tablolar yalnızca çıkarılmış metinde algılanan adaylardır: font ayrıştırıcısı veya OCR hatalı/eksik olabilir, ham metin yedeğinde Markdown biçimi bulunmayabilir. Tablo başlığı, yalnızca aynı sayfada aynı tespit edilmiş Markdown tablo bloğuna bağlanır; sayfalar arasında tablo devamı **tahmin edilmez**. Satırları aşırı uzun veya karmaşık tabloların görünümü ve sorgunun tüm ilgili parçaları seçmesi garanti edilmez. Genel soru için yerel cümle seçimi bu etiketleri her seçilen cümleye ayrı eklemez.
- Yapısal çıkarım metni kaybediyorsa sayfanın ham metni tercih edilir. Font ayrıştırıcısının başlık adayı, o ham sayfada **benzersiz bir tam satırla birebir eşleşiyorsa** yalnızca satırın başına Markdown işareti eklenir; ham karakterler silinmez. Tekrarlanan, bölünmüş veya eşleşmeyen adaylar geri eklenmez. Bu, tespit edilen adayın gerçekten bir başlık olduğunu garanti etmez.
- İlgili parçalar, bütçe uygulanmadan önce sayfalar arasında puanlarına göre seçilir; böylece ilk sayfadaki düşük puanlı parçalar başka sayfanın daha yüksek puanlı adaylarını gereksiz yere dışlamaz. En üst adaylarda kayıtlı örtüşmeyle doğrulanan, aynı sayfada ve aynı bölüm üstverisindeki sonraki parça da aday olabilir. Bu işlem tek isteğin karakter bütçesi içinde kalır; ilgili her paragrafı bulma garantisi vermez.
- Genel sorularda cümle seçimi, baş ve son dahil farklı konumlardaki sayfalara öncelik vererek bütçeyi doldurur. Bu yine yalnızca sınırlı bir seçkidir, tüm sayfalarda eşit veya eksiksiz temsil garanti etmez.
- Aynı adlı farklı dosyalar birbiriyle karıştırılmaz veya eski kopyanın üzerine yazılmaz; içerik özetiyle ayrı bir kopya oluşturulur. OCR başarısı font ayrıştırıcısı tarafından üzerine yazılmaz.
- OCR **varsayılan imajda isteğe bağlıdır**. Taranmış PDF'ler için Docker imajını Türkçe/İngilizce Tesseract, Poppler ve Python OCR paketleriyle derlemek ve AppImage'ı üretmek için:

  ```bash
  INSTALL_OPTIONAL=1 ./pdf-chat.sh --all
  ./pdf-chat.sh --run
  ```

  Bu işlem mevcut imajı yeniden derler; `--all` testleri ve AppImage üretimini de çalıştırır. OCR kurulu değilse uygulama taranmış belge için uyarır. OCR, metni az olan ilk 200 fiziksel sayfayı aday sayar ve görüntüleri tek tek hazırlar; mevcut metinli sayfaları korur. Boş sayfa da aday olabilir, çok metinli ama eksik sayfalar atlanabilir ve sonuç doğruluğu taramanın kalitesine bağlıdır. İsteğe bağlı AppImage derlemesi OCR araçlarını ve dil verilerini paketlemeyi, ardından `--ocr-self-test` ile araçları doğrulamayı dener. Bu son Docker/AppImage derlemesi henüz bu ortamda çalıştırılamamıştır; kullanıcının çalıştırdığı `--all` sonucu esas alınmalıdır.
- Bu sürümde yerel test ortamında saf tarama ve karışık metin/tarama örnekleri gerçek Tesseract ve Poppler ile sınandı. SHA-256 doğrulanmış gerçek FastEmbed modeliyle başlık/tablo içeren örnekte 5 ortak parça, 9 alt girdi (en çok 128 token) ve 384 boyutlu vektör/arama testi çevrimdışı çalıştırıldı; yapay iki sayfalı PDF’de font tabanlı başlık çıkarımı denendi; bu, her belgedeki arama kalitesini veya eski CPU uyumluluğunu kanıtlamaz. Gerçek eski AppDir testleri bu sürüm için yenilenmedi; bazı arama testlerinde sonuçlar taklit edilir. Gerçek Ollama/Groq kalitesi bu testlerden çıkarılamaz.

## Groq ve BM25 düzeltmeleri

`bm25s`, `rank-bm25`, NumPy ve `tiktoken` temel bağımlılıklardadır. bm25s mevcutsa gerçek indeksleme ve sorgulama kullanılır; çalışmazsa rank-bm25 yedeği devreye girer. Önceki rank-bm25 önbelleğindeki tokenlar uygun hızlı motorda yeniden kurulur. `cl100k_base` token verisi Docker derlemesinde resmi kaynaktan indirilir ve SHA-256 ile doğrulanır; AppImage içine de eklenir. Bu kodlama farklı sağlayıcıların kendi tokenizer'larıyla birebir aynı olmayabilir. Token verisi yüklenemezse uygulama tahmini sayıma döner. Eski/boş BM25 indeksi hazırmış gibi kullanılmaz. Groq isteğinde sistem mesajı içindeki PDF bağlamı gerekirse kısaltılır; son soru korunur ve kullanıcının sohbet geçmişi değiştirilmez. Sunucu büyük istek hatası verirse otomatik yeniden deneme yapılmaz; kullanıcı isterse yeni bir istek başlatabilir. Büyük belgelerde yalnızca seçilen bölümler gönderilir; model tüm belgeyi görmez. Model erişimi ve TPM sınırları Groq hesabına bağlıdır.

## Mevcut kurulum

Bu ZIP tam proje içerir; ayrı güncelleme/yama betiği gerektirmez. Mevcut projenizin `data/`, `documents/` ve kendi kaynak değişikliklerini önce yedekleyin. Yeni projeyi ayrı bir dizine açıp gereken kullanıcı verilerini bilinçli olarak taşıyın; sonra `./pdf-chat.sh --build`, `--models` ve `--test` çalıştırın. Eski AppImage kendiliğinden güncellenmez; `./pdf-chat.sh --appimage` ile yenisini üretin.


### Ekonomik soru-cevap ve yerel kapsam

Tek etkin PDF'de uygulama çıkarılmış sayfa metinlerinden BM25 (Zeyrek kökleriyle) ve FastEmbed indekslerini arka planda kurar. Uzun noktasız paragraflar dahil metin, sayfa numaraları korunarak UTF-8 bayt sınırına göre bölünür; ilk kullanımda yeni BM25 `v7` indeksi oluşturulur; mevcut uyumlu FastEmbed `v5` indeksi tekrar kullanılabilir. Eski önbellek otomatik silinmez. İndeksler henüz hazır değilse anahtar kelime yedeği mevcut çıkarılmış sayfaları kullanır. Sayfa sınırları doğrulanamıyorsa normal tek-PDF sorusu başlatılmaz. Yapısal ayrıştırma ham sayfa metniyle karşılaştırılır; kayıp şüphesi olan sayfada ham metin tercih edilir. Bu karşılaştırma OCR doğruluğunu garanti etmez.

BM25'te bir sözcüğün seçilen Zeyrek kökü durak sözcüğüyse, açık ve özel ad olmayan bazı isim analizleri belge ve sorguda aynı ihtiyatlı kuralla korunur: örneğin `denizde` ve `deniz` aramada `deniz` olarak eşleşebilir; `varlığı`/`varlık` da eşleşebilir. Yüzey biçiminden veya ek soymadan yeni isim uydurulmaz; `ol` ailesi ve bazı doğrudan işlev sözcüğü analizleri kurtarılmaz. Hızlı motorda `su` artık yanlışlıkla durak sayılmaz, `şu` sayılır. İki motorda `mi`, `mı`, `mu`, `mü` soru kökleri elenir; Zeyrek'in uygun isim analizi varsa `müdür` ve `müdürler` gibi biçimler `müdür` olarak eşleşebilir. `müdür` soru eki olarak da kullanılabildiğinden bağlamsız seçim yanlış eşleşme üretebilir; kısa özel adlar veya kısaltmalar da durak filtresine takılabilir. İki motorda `için` ve `ile` yalnızca bu yazılışlarıyla elenir; bağımsız `iç` ve `il` kökleri korunur. Bu yüzey filtresi bağlamı anlamaz: nadir bir bağlamda aynı yazılışlar anlamlı olsa da yine elenir. `iç` için isim/fiil anlamları arasında da ayrım yapmaz. İki motorun diğer durak listeleri tümüyle aynı değildir. Bu bir bağlamsal anlam çözümleyicisi değildir: `deyiniz` gibi belirsiz biçimler yanlış yorumlanabilir, bazı geçerli isimler yine kaçabilir; Zeyrek yoksa isim alternatifi aranmaz. İndeks kurulumunda Zeyrek zaman aşımı yaşanırsa karışık BM25 indeksi uygulanmaz veya kaydedilmez. Yeni kökleme kimliği nedeniyle önceki BM25 disk önbelleği ilk kullanımda yeniden kurulur; bu değişiklik semantik indeks kurulumunu değiştirmez.

Belge bağlam bütçesine sığıyorsa çıkarılmış metin gönderilir; sığmıyorsa yerel olarak seçilmiş bölümler tek normal cevap isteğine konur. Genel sorularda tüm çıkarılmış sayfalardaki uygun cümleler yerel puanlanır; uygun cümle bulunamazsa dengeli örneklem kullanılır. **Seçki tam özet veya bütün bulguların garantisi değildir.** Yanıtın altına uygulama tarafından kapsam notu, çıkarılmış metni boş veya OCR hatalı sayfalar için ayrıca uyarı eklenir. Sorgu sıralaması, indeksler, OCR ve model hata yapabilir; yok bulunan bilginin belgede kesinlikle olmadığını göstermeyeceği unutulmamalıdır.

Normal soru-cevapta tek üretken istek veya hazırlık engelinde sıfır istek yapılır; otomatik yeniden deneme, yönlendirme veya başka uç noktaya geçiş yoktur. Sağlayıcının gerçek tokenizer'ı ve hesap kotası değişebilir, bütçe tahmini kesin değildir. API anahtarı kontrolü ayrıca bir model-listesi/kullanım GET isteği oluşturur. Map-reduce seçeneği tek-istek tercihi için kapalıdır; çapraz PDF tek üretken istekle ve ayrı kapsam uyarısıyla çalışır. `yerel özet` API kullanmayan cümle seçkisidir, tam özet değildir.

Normal tek-PDF cevaplarında modelin kaynak listesi bağlamda kalan sayfa işaretleriyle ve yüklenmiş metnin doğrulanabilen fiziksel sınırlarıyla ihtiyatla karşılaştırılır. Groq için son yerel bütçe kısaltması da dikkate alınır; sınırlamalar yukarıdaki kaynak kontrolü bölümündedir. Metnin içine yazılan atıflar veya iddiaların doğruluğu denetlenmez. İndeksler hazır değilse veya kullanılamıyorsa yanıtın altında arama durumu belirtilir. Çoklu PDF ve eski Map-reduce bu kontrol kapsamı dışındadır.

Sentetik temel ölçüm: `PDFCHAT_AUTO_DOWNLOAD=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python tests/benchmark_synthetic_qa.py`. Test 61 yapay sayfada 20 tek-kelime soruda yalnız BM25 aday sayfasını ölçer; gerçek kitabı, anlamsal aramayı veya yanıt kalitesini temsil etmez. Bu ortamda önce ilk 1'de 19/20 ve ilk 5'te 20/20, Zeyrek bilinmeyen sözcük düzeltmesinden sonra ilk 1'de 20/20 ve ilk 5'te 20/20 bulundu. Sonuçlar küçük ve yapay olduğu için genel başarı göstergesi değildir.


### Yerel çıkarımsal özetin kayıt kontrolü

Tek etkin PDF'de `yerel özet` komutu, yüklü metinden sayfalara dağıtılmış cümle adayları seçer; üretken model veya API çağrısı yapmaz. Hazır ve yüklü kayıtla bağı doğrulanmış BM25 indeksi ile kullanılabilir spaCy cümle ayracı kullanılır. BM25 yoksa, hazır değilse veya kayıt bağı doğrulanamıyorsa BM25 kullanılmaz ve bu açıkça belirtilir; yerel sözcük sıklığı ve kullanılabiliyorsa spaCy ile seçime devam edilir. Özet başlarken kullanılmayan bir indeksin sonradan hazır olması işlemi bozmaz. Kullanılan BM25 nesnesi, bağı veya hazırlık durumu işlem sırasında ya da teslimden önce değişirse seçilmiş cümleler ve kaynaklar gösterilmez. İndeksin hazırlanmasında diskteki PDF’den eklenmiş tablo adayları sıralamayı etkileyebilir; seçilen cümleler yüklü metindendir. Kayıt bağı kriptografik indeks bütünlüğü veya anlamsal doğruluk garantisi değildir. Seçki eksiksiz veya doğrulanmış özet değildir; hangi fiziksel sayfaların temsil edildiği ve hangilerinin dışarıda kaldığı belirtilir. API token sayımı için kullanılan tokenizer başlatılmaz; spaCy kullanılırsa kendi metin işleyicisi normal çalışır.

İşlem yalnız yüklü metni kullanır; disk PDF'sini yeniden açmaz veya güncel dosya karmasını kontrol etmez. Diskin yükleme sonrasında değiştiği bu komutla saptanamaz; şüphede belgeyi yeniden açın. Gönderimdeki yüklü kayıt, metin, sayfa sayısı ve kimlik seçim boyunca ve sonuç arayüze verilmeden önce kontrol edilir. Kayıt değişir veya işlem durdurulursa kısmi cümleler ve kaynaklar gösterilmez. Sözcük ve cümle taraması ilerleme bildirir; tek bir spaCy çalışması, BM25 sorgusu, düzenli ifade veya dil aracı yüklemesi sürerken durdurma gecikebilir. Yeni OCR başlatılmaz. Seçilen cümleler sohbet geçmişine kaydedilebilir ve geçmiş sonraki isteklerde kullanılırsa gönderilebilir.

**Sınırlı arayüz denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında, gerçek spaCy kütüphanesinin boş çok dilli cümle ayırıcıyla yerel seçki üretildi; uygulamanın yapılandırılmış dil modeli bu denemede kullanılmadı ve ilk yüklemede OCR/BM25/FastEmbed indeksleri test için devre dışıydı. Disk kopyası değiştirildikten sonra yalnız yüklü metnin kullanıldığı raporlandı; yüklenmiş kayıt değiştirildiğinde sonuç reddedildi. Orijinal PDF korundu. Seçki anlamsal olarak veya kapsam bakımından doğrulanmadı. BM25 ve spaCy kullanım yolları ayrıca sentetik testlerle denetlendi.

**BM25 bağının gerçek belge denemesi:** Aynı 61 sayfalık PDF’nin geçici kopyasında gerçek `bm25s` ve paketli Zeyrek ile 1.182 parçalık indeks kuruldu; `yerel özet` gerçek spaCy kütüphanesinin boş çok dilli cümle ayırıcısıyla çalıştırıldı. BM25 sonucuna gerçekten başvuruldu. İndeksin kayıt bağı kaldırıldığında BM25 atlandı, spaCy ve yerel sıklıkla seçime devam edildi; kayıt değiştirildiğinde sonuç reddedildi. İlk yüklemedeki otomatik OCR ve indeks başlatmaları testte kapalıydı; indeks sonradan gerçek olarak oluşturuldu ve bu aşama geçici PDF’yi okuyabilir. Komut sırasında ağ bağlantısı, API, Hugging Face tokenizer, PDF açma ve PDF karma çağrıları engellendi. Orijinal PDF değişmedi. Bu deneme yapılandırılmış spaCy dil modelini veya özetin anlamsal doğruluğunu ölçmedi.

### Fiziksel sayfa soruları

`42. sayfayı özetle`, `sayfa 30 hakkında ne düşünülüyor?`, `2-4. sayfaları özetle`, `2. ve 4. sayfaları karşılaştır` ve `son sayfa` gibi açık başvurular önce PDF'nin **fiziksel** sayfa numaraları olarak çözülür. Bu numaralar kitapta basılı sayfa numarasından farklı olabilir. İlgili sayfalar arama sıralamasına veya genel özet seçimine bırakılmaz; sınırlar doğrulanıp doğru kaynak işaretleriyle bütçeli bağlama eklenir. Belge bütçeye sığsa da başka sayfalar otomatik eklenmez. Kullanıcı ayrıca belgenin diğer sayfalarıyla karşılaştırma istediğinde hedef sayfaların yanına yerel aramadan adaylar eklenir; bu adaylar tüm belgenin temsil edildiği anlamına gelmez. Bazı farklı ifade biçimleri otomatik çözümlenemeyebilir.

İstenen metnin tamamı sığmazsa sayfalardan başlangıç, orta ve son örnekleri alınabilir; çok geniş aralıklarda en fazla 12 hedef sayfa bütçeye göre örneklenir. Uygulama eksik kapsamı yanıtın altında belirtir. Bu örnekleme bütün önemli ayrıntıları veya doğru model yanıtını garanti etmez. Çıkarılmış metni olmayan veya OCR hatalı sayfalar açıkça belirtilir. Sıfır, negatif, ters veya belge dışı sayfalar yerel hata olarak gösterilir; çevrimiçi istek yapılmaz. `61. sayfanın tamamını yaz` gibi kesin metin gösterme komutları yereldir ve API gerektirmez; metin 24.000 karakterden uzunsa kesildiği belirtilir. Tarama/OCR hataları düzeltilemez ve yerel metin PDF görünümüyle birebir aynı olmayabilir. Tarih veya yıl gibi tek başına geçen sayılar sayfa numarası sayılmaz.

Bu sürümün kullanıcı tarafından paylaşılan gerçek 61 sayfalık PDF ile yapılan yerel testinde, 6.000 karakter bütçesi altında 42, 57, 30 ve son sayfa ayrı ayrı doğru ve çıkarılmış metinleri tam seçildi; 2–4 ve 2 ile 4 sayfaları doğru seçildi ama bütçe nedeniyle kısaltıldı. Son sayfayı tam yazdırma yerel işlemle denendi. BM25/Zeyrek ve gerçek FastEmbed indeksleri kurulu halde test edildi; taklit sağlayıcıyla 42. sayfa için bir istek ve bağlam dışı kaynağın reddi doğrulandı. Bu, gerçek bir sağlayıcıyla yanıt kalitesi veya OCR doğruluğu testi değildir. Kullanıcının PDF'i ZIP'e eklenmemiştir.


### Karma aramada sınırlı sözcük ipucu

Zeyrek köklemesi sözcük biçimindeki önemli ayrımları (örneğin olumsuzluk eklerini) azaltabilir. BM25 ve FastEmbed birlikte kullanılırken mevcut BM25 ilk 50 adayı içinde, **görünen kaynak metinde** nadir ve uzun bir sözcüğün tam eşleşmesi ile başka bir sözcüğün yeterince benzer biçimde bulunması birlikte aranır. İlk üç karma aday korunur; koşulları sağlayan en fazla bir gerçek BM25 parçası daha üstte denenir ve aynı bağlam bütçesi içinde kalır. Aynı parçanın üst sıralarda olması halinde yeni kopya eklenmez. Parça ve fiziksel sayfa kimliği denetlenir; başlık ve tablo üstverisi mevcut kaynak konumunu korur. Benzerlik, eşanlamlılık veya iddia doğruluğu kanıtı değildir; yanlış eşleşme ya da eksik seçim hâlâ mümkündür.

Bu isteğe bağlı ek kontrol, aşırı maliyeti sınırlamak için en fazla 25.000 parçalık indekslerde ve sorgu başına en çok dört tam sözcük sıklığı taramasıyla çalışır. Bu sınır yalnızca bu ek kontrole aittir; BM25, Zeyrek veya FastEmbed indekslerinin belgeyi taramasına kısıtlama getirmez. Kontrol çalışmazsa mevcut karma sıralamaya dönülür. BM25 ya da FastEmbed tek başına kullanıldığında eski sıralama sürer. Yeni model, yeni kalıcı indeks veya ek API çağrısı gerekmez.

Paylaşılan 61 sayfalık PDF'deki önceki 16 elle seçilmiş soruda, 6.000 karakterlik bağlamda beklenen sözcüğün seçkide bulunması **15/16 → 16/16** oldu; geliştirmede kullanılan dolaylı teknik kavram sorusunda 40. sayfadaki sözcük bu bütçede seçildi. Aynı PDF'den hazırlanan ek kümede **19 geçerli hedef sözcük örneği** için sonuç **17/19 → 17/19** idi. Önceki 20 soruluk sonuçtaki Aristoteles/erdem/mutluluk sorusu çıkarıldı: PDF'de Aristoteles adı geçse de sorudaki görüş için kanıt doğrulanamadı; sırf adı bulmak cevap kanıtı değildir. Diğer örnekler de genel olarak yalnızca hedef sözcük kontrolüdür; bunlar bağımsız belgeler veya doğrulanmış cevap testleri değildir. Ayrıca 2.000 karakter bütçesinde önceki 16 sorunun sonucu **15/16 → 15/16** kaldı ve söz konusu kavram yine seçilmedi; bazı farklı soru biçimleri de kaçtı. Sahte sağlayıcıyla bir istek, 40. sayfanın kaynak olarak kabulü ve bağlam dışı kaynak uyarısı denendi; gerçek üretken model çağrılmadı.

Önceki sözcük-ipucu değişikliği için aynı 6.000 karakter bütçesinde ölçülen 36 sorunun (sonradan geçersiz olduğu anlaşılan örnek dahil) seçilen bağlamları `cl100k_base` ile toplam **82.861 → 82.771 token** sayıldı; 2 soruda arttı, 6 soruda azaldı ve 28 soruda değişmedi. Bu, sağlayıcıların gerçek faturalaması değildir ve her soruda tasarruf anlamına gelmez. Sentetik, şablonlu 55 sayfa/20 soruluk ayrı örnekte 1.500, 3.000 ve 6.000 karakter bütçelerinde beklenen işaretin seçimi her iki sürümde de 20/20 idi; gerçek belgeler için başarı oranı olarak alınmamalıdır. Model yerelde hazırsa bu basit ölçüm `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_surface_evidence.py` ile tekrarlanabilir. Kullanıcının PDF'i bu ZIP'e eklenmemiştir.


### Karma sıralamada ölçülü sıra desteği

BM25 ve FastEmbed birlikte sonuç verdiğinde iki yöntemin ilk 50 adayı ayrı ayrı 0–1 aralığında normalize edilir. Her yöntemin puanına %75 normalize gerçek skor ve %25 normalize ters-sıra bileşeni (k=60) uygulanır; iki kaynak yine eşit ağırlıkla birleşir. Böylece iki yöntemde de nispeten üstte bulunan bir parça, ham skor dağılımlarından birinin keskinliği yüzünden tamamen kaybolmayabilir. İlk ve son adaya göre normalize edilen sıra bileşeni yalnız seçim sezgisidir, güven skoru değildir. Tamamen eşit puanlı bir listede sıralama puanı eklenmez; kaynaklardan biri sonuç vermezse önceki salt skor normalizasyonu kullanılır. Önceki sözcük ipucu kontrolü, fiziksel sayfa/metin kimliği, karakter bütçesi ve tek API çağrısı korunur. Model, bağımlılık ve kalıcı indeks değiştirilmez.

**61 sayfalık kullanıcı PDF'si:** Ayar bu belgede araştırıldı; bağımsız doğrulama olarak alınmamalıdır. 16 geliştirme ve 19 ek soruda, 2.000/3.000/4.000/6.000/8.000 karakter bütçelerindeki 175 karşılaştırmada hedef sözcük açısından kayıp görülmedi. 4.000 karakterde ek küme **13/19 → 14/19**, 6.000 karakterde **17/19 → 18/19** oldu; geliştirme kümesi 6.000'de **16/16 → 16/16** kaldı. Son kazançtaki “Teknik eleştirilebilir fakat değiştirilemez...” sorusunda yalnız sözcük değil, 40. fiziksel sayfada Gestell ile teknik/eleştirilebilir/değiştirilemez ifadesini içeren metnin seçildiği ayrıca doğrulandı. Diğerleri ağırlıkla sözcük kontrolüdür; doğru yanıtı kanıtlamaz. “Güvencesiz toplumsal grup” için tek bir hedef kelime zorunluymuş gibi değerlendirmek de yanıltıcı olabilir.

35 sorunun 6.000 karakterlik seçkilerinde `cl100k_base` ile sayılan toplam **80.392 → 80.281 token** idi (8 sorguda artış, 9'unda azalma, 18'inde değişiklik yok). Bu yalnız yerel bir tahmindir; gerçek sağlayıcı tokenizer'ı/faturalaması veya her sorguda tasarruf değildir.

**Başka bir gerçek PDF:** Türkçe Vikipedi katkıcılarının [Güneş Sistemi](https://tr.wikipedia.org/wiki/G%C3%BCne%C5%9F_Sistemi) maddesinden PDF dışa aktarımı (18 sayfa, sürüm `38207553`, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)) üzerinde 22 + 19 elle yazılmış soru kullanıldı; beklenen kanıt ifadeleri önce kaynak fiziksel sayfalarında doğrulandı. Test edilen bütün 2.000–8.000 karakter bütçelerinde ilk küme eski ve yeni yöntemde **22/22**, ek küme **17/19** idi. İki küme aynı belgeyi ve kısmen aynı kanıtları kullanır; 41 bağımsız bilgi veya model yanıtı değildir. Kaynak PDF ZIP'e dahil değildir. Tam olarak test edilen PDF'nin SHA-256 değeri `f0f5c796fdf39b8bb65685f3f428d250e4f1a63d47dbfbc159489df40f979055`; bu dosya ve yerel model hazırsa `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_rank_fusion.py /yol/wiki.pdf` ile kontrol yapılabilir. Değişmiş PDF aynı sonuçlar için kullanılamaz. Küçük örnekler genel başarı garantisi sağlamaz; gerçek üretken model ve sağlayıcı API yanıtı bu deneyde test edilmemiştir.

### Seçilmiş parçaların kaynak sırası

Karma arama ve BM25 araması önceki gibi parçaları **ilgi sırasına göre seçer**. Ardından, aynı sayfada seçilmiş ve eksiksiz kalan parçalar, doğrulanmış indeks metninde benzersiz olarak bulunabiliyorsa o sayfanın çıkarılmış kaynak sırasına göre düzenlenir. İki indeksin parça numaralarının aynı olduğu varsayılmaz; sayfa ve görünen metin eşleşir. Kesilmiş, eşleşmeyen veya aynı sayfada birden çok kez geçen metinlerde ve sayfa sırası tutarsız indekste bu düzenleme yapılmaz. Kaynak metnin sırası PDF'den metin çıkarımına bağlıdır; karmaşık sayfa düzenlerinde gerçek görsel okuma sırası garanti değildir.

Seçilmemiş parçalar arasındaki boşluk, yer varsa `[...]` ile gösterilir; filtrelenmiş BM25 indeksinde ardışıklık kanıtlanamadığından parçalar arasında ihtiyatlı davranılır. Başlık konumu ve tablo sütun başlığı korunur. Ek ayraçlar veya yeniden yerleştirilen başlıklar karakter bütçesine sığmıyorsa ilgili sayfa eski seçilme sırasıyla bırakılır; bu durumda atlanan yerlerin işaretlenmesi veya metin sırası garanti değildir. İşlem yeni kanıt, yeni model ya da ek API çağrısı üretmez.

Paylaşılan 61 sayfalık PDF'de, önceki 16 + 19 elle yazılmış soru beş bütçede tekrar kontrol edildi: **175 karşılaştırmada hedef sözcük bakımından değişiklik yoktu** (6.000 karakterde sırasıyla 16/16 ve 18/19). Bu kontrol cevap doğruluğunu ölçmez. Aynı 35 sorunun 6.000 karakterlik bağlamları `cl100k_base` ile **80.281 → 79.922 token** sayıldı; 21 soruda arttı, 6'sında azaldı, 8'inde değişmedi. Gerçek faturalama veya her soruda tasarruf değildir.

Yukarıdaki Vikipedi PDF'sinde, kaynak sayfası ve kanıt ifadesi ölçütüyle, 22 soruluk küme bütün 2.000–8.000 karakter testlerinde **22/22 → 22/22** kaldı. Aynı belgeye dayanan 19 ek soruda 2.000 ve 3.000'de **17/19 → 17/19**, 4.000, 6.000 ve 8.000'de **17/19 → 18/19** oldu. Son örnekte Galileo ile Gaspra/Ida cümleleri önceden de seçilmişti ama araya başka parçalar girmişti; yeni sıra bu cümleleri kaynakta olduğu gibi bir araya getirdi. Bu yeni kanıt bulunması veya modelin doğru cevap verdiğinin kanıtı değildir. Bu önceki sürümde Ceres'in keşfine ilişkin dolaylı soru 6.000 karakterde hâlâ kaçıyordu; sonraki başlık konumu düzeltmesi aşağıda açıklanmıştır. `tests/benchmark_source_order.py` kaynağın tam SHA-256 eşleşen PDF'si ve yerel modelle kaynak sırası karşılaştırması yapar; diğer aşamalar değişmişse tarihsel sayılarla birebir karşılaştırılmamalıdır.

Önceki karma-sıralama ölçümü o zamanki çıktı düzeniyle yapılmış tarihsel bir karşılaştırmadır. Kaynak sırası değişikliğiyle iki yöntem etkileşebilir: başlık konumu düzeltmesinden önce `benchmark_rank_fusion.py` karşılaştırmasında Vikipedi ek kümesi 3.000 karakterde salt skordan karma sıraya **18/19 → 17/19** gerilemişti; diğer dört bütçede fark görülmemişti. Güncel başka bir çıkarım düzeninde bu sayılar değişebilir. Bu iki test kümesi küçük, aynı belgeye bağlı ve kısmen ortak kanıtlar içerir; yöntemlerin her soru ve bütçede iyileşeceği varsayılmamalıdır. Üretken model yanıtı test edilmemiştir.


### Doğrulanabilen başlık konumlarının düzeltilmesi

PDF içindeki metin sırası görsel konum sırasıyla uyuşmayabilir. Mevcut yapısal çıktı zaten bir Markdown başlık adayı içeriyorsa, bu satır ve hemen altında yer alan hizalı metin satırı **aynı fiziksel PDF sayfasında** benzersiz eşleşme ve yakın koordinatlarla doğrulanabilirse, başlık satırı seçilen metin içinde ilgili paragrafın önüne taşınır. Çok yakın başka bir sütun, tekrarlanan/eşleşmeyen satırlar, belirsiz konum veya sıra zaten doğruysa ilgili başlık değiştirilmez. Bu yalnızca mevcut başlıkların yerleştirilmesidir; sayfadaki diğer metinlerin sırası ve içeriği değiştirilmez. Sondan taşınan başlık için gerekirse satır sonu eklenir. 2.000'den çok satırlı sayfalar ve 100'den çok başlık içeren sayfalar bu denetimde atlanır. OCR metni kullanıldığında orijinal PDF metin koordinatlarına dayanılmadığı için denetim yapılmaz.

Bu yöntem genel çok-sütun düzenleyicisi veya Docling değildir; fontla bulunmuş bir adayın gerçekten başlık olduğunu kanıtlamaz. Koordinatları yanlış veya karmaşık PDF'lerde başka hata olasılıkları sürer. Ham metin/güvenli yedek, fiziksel sayfa kaynağı, tek isteklik API sınırı ve kapsam uyarısı korunur. Çıkarılmış metin değişirse metin-özetli indeks anahtarı değiştiğinden BM25 ve FastEmbed indeksi gerektiğinde yeniden hazırlanır; metni değişmeyen belgenin uyumlu indeksi korunur. Yeni paket, model veya servis eklenmez.

**Gerçek belge kontrolleri:** Kullanıcının 61 sayfalık PDF'sinde bu denetim hiçbir satırı taşımadı; önceki ve sonraki yapılandırılmış metin aynıdır. Önceki 35 sorunun beş bütçeyle hedef sözcük kontrolündeki sonuçları değişmedi. Gerçek üretken model yanıtı ölçülmedi.

Türkçe Vikipedi Güneş Sistemi PDF'sinde, 10. sayfadaki Ceres paragrafının önce yanlışlıkla 9. sayfanın bölüm başlığını taşıdığı, yeni işlemden sonra 10. sayfadaki “Keşif ve araştırma / Teleskobik gözlemler” başlıklarını taşıdığı kontrol edildi. Belgenin 8 sayfasında 19 mevcut başlık taşındı; başlık olmayan satırlar korunup sıraları değiştirilmedi. Aynı PDF'de hazırlanan ve düzeltmeyi geliştirmekte kullanılan soru kümelerinde kaynak sayfası + kanıt ifadesi kontrolü, ilk 22 soruda bütün bütçelerde **22/22 → 22/22**, 19 ek soruda 2.000 karakterde **17/19 → 18/19**, 3.000'de **17/19 → 19/19**, 4.000/6.000/8.000'de **18/19 → 19/19** oldu. Bu iki küme aynı belgeye ve kısmen ortak kanıtlara dayanır; bağımsız test veya model yanıt başarısı değildir. Birebir PDF ve yerel modelle seri karşılaştırma: `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_heading_order.py /yol/wiki.pdf`.

Ayrı 32 sayfalık Türkçe Vikipedi **Türkiye ekonomisi** PDF dışa aktarımında (SHA-256 `b6f36547c21bbe7db4eb48eb8c672fe1b2088fd3e8445fb1fe41fe5990a77c24`) 9 sayfada 14 başlık taşındı; başlık dışı satırların aynı sırada kaldığı kontrol edildi. Bu belge aynı kaynağın farklı maddesidir; soru-cevap veya bağımsız elle etiketlenmiş doğruluk testi yapılmadı ve ZIP'e eklenmedi. Her iki Vikipedi kaynağı güncel bilgi garantisi değil, belge içi yapı deneyi için kullanıldı.

41 Vikipedi sorusunun 6.000 karakterlik seçkilerinde `cl100k_base` toplamı **93.867 → 91.804 token** oldu; 13 soruda arttı, 28'inde azaldı. Bu yerel tahmin gerçek sağlayıcı faturalaması veya her sorguda tasarruf değildir. Docker/AppImage bu ortamda yeniden derlenmedi; gerçek model/API yanıtları doğrulanmadı.

### Sayısal tablo adaylarının yerel aramada kullanılması

Normal parçalı soru-cevap aramasında, **orijinal sayfa metnini değiştirmeden**, basit PDF tablo adayları BM25 ve FastEmbed indekslerine eklenebilir. Yeni bir model veya API isteği kullanılmaz. Tüm sayfaların çıkarılmış metni önce ucuz bir sayısal-yoğunluk süzgecinden geçirilir; yalnız uygun aday sayfalarda PyMuPDF çizgi tabanlı tablo araması yapılır. Bu yüzden sayısal olmayan, seyrek, çizgisiz veya OCR'a dayalı tablolar kaçabilir. Bu, belgenin geri kalanında yerel metin aramasını kapatmaz.

Bu aşama yalnız aynı sayfada 3–200 satır, 2–12 sütunlu, birleşik hücre içermeyen düzenli ızgaraları kabul eder. Hücre dikdörtgenleri ve her hücrenin PDF metin katmanındaki içeriği karşılaştırılır; ilk satırın tamamında yazı bulunması ve sonraki satırların sayısal veri içermesi beklenir. Satırı 360 UTF-8 baytını geçen, çok uzun başlıklı veya belirsiz tablolar atlanır. Bu kontroller yalnızca ihtiyatlı bir süzgeçtir: **ilk satırın gerçekten başlık olduğunu veya tablonun anlamsal olarak doğru olduğunu kanıtlamaz**; renk, çizim simgeleri, hatalı metin katmanı ve kaynağın kendi hataları algılanamayabilir. Başlık sonraki sayfaya aktarılmaz ve bölüm başlığı uydurulmaz. Seçilen satırlar bölünmeden ve aynı sayfa numarasıyla, açıkça “tablo adayı” etiketi ve başlık adayıyla gönderilir; bütçeye sığmayan böyle bir aday parçalanmak yerine atlanır. Sağlayıcı isteği sonradan küçültürse ayrıca kesilme olabilir.

Hazırlık BM25 ile FastEmbed arka plan işlerinin paylaştığı tek taramadır; belgelerin yeniden açılışında da tablo taraması sürebilir ve iki indeks bu hazırlığı bekler. Kullanılan metin ayrı indeks girdisidir; sayfa gösterimi ve kaynak belge metni değiştirilmez. Belgenin tamamı bağlama sığdığında veya kullanıcı doğrudan sayfa istediğinde bu ek indeks temsili kullanılmaz. Özet/çapraz PDF ve eski önceden çekilmiş bağlam yollarında aynı davranış garanti edilmez. Tablo bulunamaması tabloların bulunmadığı anlamına gelmez; `tabloları göster` komutu eski bağımsız sınırları ve farklı, genel sütun yaklaşımıyla çalışmaya devam eder.

32 sayfalık [Türkçe Vikipedi Türkiye ekonomisi PDF'si](https://tr.wikipedia.org/api/rest_v1/page/pdf/T%C3%BCrkiye_ekonomisi), SHA-256 `b6f36547c21bbe7db4eb48eb8c672fe1b2088fd3e8445fb1fe41fe5990a77c24` üzerinde 9, 10 ve 15. sayfalardaki 3 basit aday kabul edildi; bir sonraki sayfada başlıksız devam ve 11. sayfadaki birleşik/tutarsız tablo otomatik başlıklandırılmadı. 9, 10 ve 15. sayfaların görüntüleri ve testteki ilgili hücreler incelendi. Aynı belgede 12 tablo sorusunda, **hedef satırdaki anahtar ve değerin yakınlığı ile aynı fiziksel sayfada ilgili başlık sözcüğünün bulunması** sayıldı: 2.000 karakterde 5→6, 3.000'de 5→9, 4.000'de 5→10, 6.000'de 7→12 ve 8.000'de 8→12. Aynı belgede 12 normal soru için hedef sayfa/ifade ölçüsü tüm bütçelerde 12→12 kaldı. Kümeler küçük ve aynı belgeye aittir; bu ölçü başlığın satırla doğru ilişkilendirildiğini veya üretken model yanıtının doğruluğunu tek başına kanıtlamaz. 6.000 karakterde 12 tablo bağlamının `cl100k` sayımı 30.412→32.583 oldu; bu gerçek sağlayıcı faturası değildir. `tests/benchmark_table_evidence.py` tam SHA eşleşen ayrı yerel PDF ve FastEmbed modeliyle iki indeksi ayrı işlemlerde yeniden kurarak ölçümü tekrarlar; PDF proje ZIP'ine eklenmez.

Kullanıcının 61 sayfalık PDF'sinde mevcut süzgeç 2 sayfayı kontrol etti, uygun aday bulunmadı ve indeks metni önceki sürümle aynı kaldı. Güneş Sistemi örneğinde de uygun basit aday bulunmadı; birleştirilmiş hücreli tablo atlandı. Bu sonuç tüm tabloların veya tüm belgelerin algılandığı anlamına gelmez. Yeni Docker/AppImage derlemesi ve gerçek sağlayıcı yanıtı bu aşamada sınanmadı.

### Sayfa eşleştirmesi: fiziksel konum, PDF etiketi ve basılı aday

Tek etkin PDF açıkken sohbete **`sayfa eşleştirmesi`** yazarak yerel envanteri açın. **`basılı sayfa: 207`** numarayı PDF'nin kenar metninde aday olarak arar; **`pdf etiketi: iv`** ise PDF dosyasının mantıksal etiketinde tam ve büyük/küçük harfe duyarlı eşleşmeleri listeler. Etiketin başındaki veya sonundaki anlamlı boşluğu korumak için tırnak kullanın: `pdf etiketi: " Long Label - 11"`. Yalnızca `0–9` ve standart, tek tip büyük/küçük harfli Roma sayıları basılı numara adayı olarak aranır; etikette Unicode ve ön ekler aranabilir. Birden fazla eşleşmede ilk 30 aday sayfa ve toplam sayı gösterilir, tek sayfa seçilmez. Aday bulunmaması ilgili numaranın mevcut olmadığını kanıtlamaz.

**Fiziksel sayfa** dosyadaki 1'den başlayan konumdur. **PDF etiketi** açıkça varsa PDF üstverisinden okunur; etiket yoksa fiziksel numara etiketmiş gibi üretilmez. Doğru Unicode/özel ön ek işleme ve PDF'nin alfabetik sıra kuralları için yeni hafif `pypdf` bağımlılığı kullanılır; PyMuPDF'nin bilinen etiket-ön-eki okuma hatalarından kaçınılır. Etiket ağacı bozuk, desteklenmeyen veya çok büyükse ya da `pypdf` yoksa etiketler tahmin edilmez ve durum bildirilir. `pypdf` eksikken uygulamanın diğer işlevleri çalışır; bağımlılıklar yeniden kurularak etiket taraması etkinleştirilebilir. Etiketin gerçekten sayfa üzerinde yazılı numara ile aynı olduğu doğrulanmaz.

**Basılı numara adayı**, OCR yapılmadan, PyMuPDF metin katmanında sayfanın en üst veya alt %8'inde tek başına görünen sayı/Roma sayısıdır. Yakın satırdaki tablo hücresi ya da metin parçalarına benzeyen öğeler elenir. Üç komşu fiziksel sayfada tek adayın birer artması **ardışık destek** olarak raporlanır; bu bile görsel doğruluk kanıtı değildir. Çakışan adaylar, döndürülmüş sayfalar ve okunamayanlar tahmin edilmez. Bölüm başında numaralamanın sıfırlanması, farklı konumlar, görüntüden oluşan numaralar, süslü numaralar, grafik/tablo değerleri veya gömülü metin hataları sonucu etkileyebilir. Desteksiz adaylar da açıkça belirtilerek gösterilebilir. Hiçbir sabit ofset çıkarılıp gösterilmeyen sayfalara uygulanmaz.

Komutlar arka planda **0 API çağrısıyla** çalışır; PDF'yi, indeksleri ve normal soru-cevap bağlamını değiştirmez. Adaylar **otomatik hedef seçimine aktarılmaz**: `207. sayfayı özetle` her zamanki gibi 207. fiziksel sayfayı ifade eder; basılı numara olduğunu özellikle söyleyen özet soruları güvenli tarafta kalmak için çevrimiçine gönderilmez, önce adayları kontrol edip fiziksel sayfayı belirtmeniz istenir. Tek PDF şartı çapraz modda korunur. Raporların sayıları ve etiketleri sohbet geçmişine kaydedilebilir. PDF tarama sırasında değişirse sonuç atılır; dosyanın yükleme öncesi değişip değişmediği garanti edilemez.

Üst sınırlar: 5.000 fiziksel sayfa, 1.000 etiket kuralı, etiket başına 200 karakter, sayfa kenarında 5.000 satır ve 20 olası sayı. Limit/okuma hataları açıkça bildirilir; en fazla 30 sonuç veya dizi listelenir. Uzun/bozuk Roma veya alfabetik etiketlerde ilgili sayfa bilinmiyor olarak bırakılır. Tek komutla örnek tarama: `python tests/benchmark_page_numbering.py belge.pdf --printed 207`.

**Sınırlı testler:** Kullanıcının 61 sayfalık PDF'sinde basılı adaylar 1–61 ile fiziksel sayfalar arasında ardışık bulundu; 1., 30. ve 61. sayfaların görüntüleri ayrıca kontrol edildi. 14 sayfalık APA örneğinde basılı 199–212 fiziksel 1–14 adayları bulundu; basılı 207'nin fiziksel 9. sayfadaki görüntüsü kontrol edildi. 192 sayfalık Türkçe raporda 179 sayfa ardışık destekliydi; fiziksel 176'da gerçekten iki adet `176` görünmesi nedeniyle sayfa belirsiz bırakıldı. İki Vikipedi PDF'sinde tabloların değerlerinden tekil kenar adayları çıkabildi ama ardışık destekli dizi çıkmadı. Gerçek BERT makalesinde PDF etiketi `1` hem fiziksel 1. hem 12. sayfaya karşılık geldi; ikisi de listelendi. PDF Association'ın etiket test dosyasında Roma, boşluklu ve `٤` gibi Unicode etiketler sınandı. Bu örnekler genel doğruluk veya kapsam garantisi değildir; örnek/kullanıcı PDF'leri ZIP'e eklenmez.

Kaynaklar: [PyMuPDF etiket ön ekleriyle ilgili hata](https://github.com/pymupdf/PyMuPDF/issues/5214); [PDF Association örnek ve açıklaması](https://pdfa.org/pdf-ux-page-labels/); [BERT PDF](https://arxiv.org/pdf/1810.04805).

### PDF üstverisi, yer imleri ve basit tablo adayları

Tek etkin PDF açıkken `PDF üstverisi`, `yer imlerini listele` veya `tabloları göster` komutları yerel çalışır. Başlangıç ve sonuç öncesinde dosyanın SHA-256 özeti ve yüklenmiş PDF kaydı denetlenir; PDF sayfa sayısı yüklü kayıtla uyuşmazsa, dosya veya kayıt değişirse ya da işlem durdurulursa rapor ve kaynaklar gösterilmez. Yükleme özeti bilinmeyen eski kayıtlarda işlem açık uyarıyla sürer; PDF'nin yüklenen belgeyle aynı olduğu doğrulanmış sayılmaz. Denetim iki disk okuması gerektirir, dijital imza veya atomik dosya görüntüsü değildir ve geçici değiştirilip geri alınan dosyayı yakalamayabilir.

Üstveri PDF kaydındaki alanlardır, doğrulanmış içerik özeti değildir. Yer imlerinin ilk 100'ü ve çözülebilen fiziksel sayfa hedefleri gösterilir; yer imi bulunmaması içindekiler olmadığı anlamına gelmez ve hedefin doğruluğu kanıtlanmaz. PDF kütüphanesi gösterim sınırından önce yer imi listesini okuyabilir. Basit tablo gösterimi en fazla ilk 50 sayfayı ve beş tabloyu inceler; en fazla 30 satır, 12 sütun ve hücre başına 240 karakter gösterilir. İlk satır başlık varsayılmaz. Çizgisiz, taranmış veya karmaşık tablolar kaçabilir; tablo ve hücreleri PDF görselinden kontrol edin.

Üç işlem arka planda durdurulabilir; tablo algılayıcı kilidini beklerken de kontrol yapılır. Tek bir dosya bloğu, PyMuPDF yer imi okuması, tablo algılama veya tablo çıkarımı sırasında durdurma gecikebilir. Komutlar yeni OCR, üretken model, API veya tokenleştirici kullanmaz. Gösterilen belge parçaları sohbet geçmişine kaydedilebilir. Çapraz PDF modunda kullanılamaz.

**Sınırlı arayüz denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında üç komut, bilinen/bilinmeyen kimlik ve yükleme sonrasında dosyanın değiştirilmesi durumlarında sınandı. Orijinal dosya ve yüklü metin korunmuş, ilk yüklemede OCR ve indeks işlemleri test için devre dışı bırakılmıştır. Tablo ve yer imlerinin görsel doğruluğu değerlendirilmedi; bu bir doğruluk veya kapsam ölçümü değildir.

### İsteğe bağlı tablo bağlantısı adayları

Tek etkin PDF açıkken **`tablo bağlantıları`** veya **`tablo bağlantılarını göster`** yazın. Komut arka planda **0 API çağrısıyla** çalışır; PDF'yi değiştirmez, arama indeksini ve normal soru-cevap bağlamını etkilemez. Tekil ve birbirine yakın tablo–numaralı etiket adaylarını, fiziksel sayfaları, tablo önizlemesini ve aynı numaranın ham metindeki geçiş adaylarını gösterir. Ayrı sayfalardaki metin geçişleri de aranır. Aynı numara tespit edilen birden çok tablo adayına aitse metin geçişleri bağlanmaz. Bulunanların tümü **adaydır**, metin geçişinin gerçekten gönderme olduğu veya etikete ait tablo doğrulanmış değildir; tekillik sadece tespit edilebilen tablolar içindir.

Bu özellik yalnız PyMuPDF ile belirli ızgara tabloları ve tek satırda sınırlı biçimli numaralı etiketleri bulur; sayısal ön eleme, çizgisiz/karmaşık tablolar, başlık biçimleri, OCR ve metin katmanındaki eksikler nedeniyle birçok tablo ya da geçiş kaçabilir. Tespit olmaması tablo olmadığı anlamına gelmez. PDF sayfa sınırları uyuşmuyorsa veya dosyada değişiklik tespit edilirse rapor reddedilir. 5.000 sayfa, sayfa başına 500.000 karakter, 2.000 etiketli aday ve 5.000 metin geçişi sınırları vardır; en fazla 30 tablo ve her biri için 5 geçiş gösterilir. Tarama hataları/sınırlar raporda belirtilir. Çapraz PDF modunda işlem çevrimiçine yönlendirilmez; önce tek PDF seçilmelidir. Sohbet geçmişi rapordaki belge parçalarını saklayabilir.

**Yükleme kimliği ve durdurma:** Başta ve sonuç hazırlanırken sonda dosyanın SHA-256 değeri kontrol edilir; bilinen yükleme kimliğiyle uyuşmazsa veya arayüzde yüklenmiş PDF kaydı değişirse adaylar ve kaynak sayfalar gösterilmez, belge yeniden açılmalıdır. Eski bir yüklemede kimlik bilinmiyorsa işlem geriye uyumlu sürer ve bu durum açıkça uyarılır; disk dosyasının yüklenen belgeyle aynı olduğu doğrulanmış sayılmaz. Karma hesabı ek disk okuması gerektirir. Denetimler atomik bir dosya görüntüsü veya dijital imza değildir; iki kontrol arasında değiştirilip geri alınan dosyayı yakalamayabilir.

İşlem arka planda durdurulabilir. Paylaşılan tablo algılama kilidini beklerken de iptal ve yükleme kaydı değişimi kontrol edilir. Ancak tek bir PyMuPDF metin çıkarımı, tablo algılama veya karma bloğu sürerken durdurma gecikebilir. İptalde kısmi rapor ve kaynak sayfalar gösterilmez. Komut yeni OCR, üretken model, API veya tokenleştirici kullanmaz.

**Sınırlı gerçek arayüz denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında bilinen/bilinmeyen kimlik ve yükleme sonrasında değişmiş dosya durumları sınandı; orijinal ve yüklenmiş metin korunmuş, model/API/tokenleştirici kullanılmamıştır. İlk yüklemede OCR ve arama indeksi başlatmaları test için devre dışıydı. Bulunan adayların görsel doğruluğu değerlendirilmedi; bu, kapsam veya doğruluk ölçümü değildir.

İsteğe bağlı gerçek PDF kontrolü: `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_table_links.py belge.pdf`. Bu, aday raporu üretir; doğruluk veya kapsam puanı değildir ve örnek PDF paketle birlikte dağıtılmaz.

### İsteğe bağlı sayfa bazlı metin karşılaştırması

**Durdurma ve dosya değişikliği kontrolü:** `metin karşılaştırması` sırasında arayüzde ilerleme gösterilir ve işlem durdurulabilir. Durdurma, o anki dosya bloğu, PDF sayfası veya belirteç karşılaştırması bitene kadar gecikebilir; durdurulursa kısmi rapor ve kaynak sayfa etiketleri gösterilmez. Başlangıçta ve bitişte PDF dosyasının SHA-256 değeri, sayfalar arasında dosya kimlik/istatistik bilgileri kontrol edilir; tespit edilen değişiklikte rapor reddedilir. Dosya iki kez okunacağı için büyük PDF'lerde ek disk erişimi ve bekleme oluşabilir; karşılaştırma ve hash arka plandadır. PDF, indeks ve yüklü metin değiştirilmez, çevrimiçi istek veya yeni OCR yapılmaz.

Yükleme kimliği biliniyorsa kontrol güncel PDF özetini bu kimlikle de karşılaştırır; bilinmiyorsa açıkça bildirir. Gönderim anında alınan yüklü PDF kaydı, metni, sayfa sayısı ve kimliği tarama boyunca ve rapor arayüze aktarılmadan önce kontrol edilir. Kayıt değişir veya kontrol edilemezse eski kayıtla üretilmiş örnekler ve kaynak sayfalar gösterilmez; belge yeniden açılmalıdır. Karma hesabı blokları arasında, sayfa çıkarımı ve karşılaştırma öncesinde/sonrasında iptal ve kayıt kontrol edilir; tek bir PyMuPDF çağrısı veya belirteç karşılaştırması sırasında durdurma hemen gerçekleşmeyebilir. **Geçici değiştirilip geri alınmış dosya, PDF imzası veya çıkarılmış metnin görsel doğruluğu garanti edilmez**. Değişiklikten şüpheleniyorsanız belgeyi yeniden açın. Eşleşmeyen belirteçler ve sıra adayları da otomatik doğruluk kararı değildir.

**Sınırlı deneme:** Kullanıcının 61 sayfalık PDF'sinde PyMuPDF ile o anda çıkarılan sayfalar yine aynı PDF'nin metin katmanıyla karşılaştırıldığında 61 sayfada fark adayı bulunmadı. Ayrı denemede üçüncü sayfadan önce durdurma verildi ve kısmi rapor gösterilmedi; PDF dosyasının test öncesi/sonrası hash'i değişmedi. Aynı PDF ile Tk arayüzündeki komut da çalıştırıldı; anahtar istenmedi, ağ çağrısı yapılmadı ve hash kontrolü notu gösterildi. Bu aynı kaynağı kendisiyle karşılaştıran temel bir kontrol olup PDF/OCR doğruluğunu veya farklı yükleme yöntemleriyle eşleşmeyi ölçmez. Yerel Xvfb tam testinde **1209 test geçti**. Test gerçek ağ, Docker veya yeni AppImage kullanmadı ve PDF pakete eklenmedi.

PDF yüklüyken sohbete **`metin karşılaştırması`** (veya `yerel metin denetle`) yazın. Bu açık yerel komut, **0 API çağrısıyla**, PDF'nin o andaki PyMuPDF metin katmanını uygulamada yüklü sayfa metniyle karşılaştırır. PDF değişmez; indeks, arama sonuçları ve model bağlamı bu işlemle değiştirilmez. Komut arka planda çalışır ve sonuç standart sohbet geçmişine kaydedilebilir; rapordaki belirteç örnekleri de geçmişte bulunabilir. Çapraz PDF modunda komut çevrimiçine yönlendirilmez, önce tek PDF moduna geçilmesi istenir. PDF sayfa sayısı yüklü metnin fiziksel sayfa sınırlarıyla uyuşmazsa karşılaştırma yapılmaz. Bilinen yükleme kimliğiyle PDF uyuşmazsa veya dosyanın tarama sırasında değiştiği algılanırsa sonuç reddedilir; kimliği bilinmeyen belgelerde şüphede belge yeniden açılmalıdır.

Her fiziksel sayfada Unicode NFC uygulanmış kelime/sayı ve noktalama/işaret belirteçlerinin adetleri karşılaştırılır; formülleri birleştiren veya büyük/küçük harfi silen bir normalizasyon yapılmaz. Kaynakta olup hedefte eşleşmeyen belirteç sayıları ve en fazla beş örnek gösterilir. Karşılaştırma yapamayan boş/metin katmansız, OCR hata işaretli, okunamayan veya 500.000 karakteri aşan sayfalar ayrıca bildirilir. İlk yüklemedeki ham/yapısal metin uzlaştırması ayrı ve önceki davranışıyla devam eder.

**Ayrı sıra incelemesi:** Her iki metinden aynı fiziksel sayfada kısa belirteç dizileri oluşturulur. Kaynağı 3–4 belirteç olan sayfalarda üçlü, diğerlerinde beşli diziler kullanılır; belirteçleri hedef sayfada bulunmasına rağmen dizilişi hedefte aynı sıklıkta görülmeyen diziler ve en fazla üç kaynak örneği **sıra/komşuluk farkı adayı** olarak gösterilir. Yalnız bu sıra kontrolünde satır başı Markdown başlık işaretleri çıkarılır; özgün belirteç sayımı değişmez. Örtüşen diziler bağımsız hata sayısı değildir. Sayfada iki metinde de tekil olan sözcük çıpaları arasında sayısal belirteçler farklıysa ve ilgili sayıların sayfa genelindeki adetleri eşitse en fazla üç kaynak/yüklü komşuluk örneği de verilir. Bu bir sayı yer değiştirme olasılığıdır; sayıların aynı tablo hücresine ait olduğunu veya anlamını kanıtlamaz. Tekrarlı/karmaşık çıpalar ve birçok farklı değişiklik kaçabilir.

Sıra incelemesi her metin için 30.000 belirteçle sınırlıdır; çok kısa veya sınırı aşan sayfalar ayrıca bildirilir. Sayım farkları, sıra adayları ve sıra bakımından incelenemeyen sayfalar ayrı gruplardır ve bir sayfa birden fazla grupta bulunabilir. Her gruptan ilk 30 sayfa gösterilir. Sayım farkının olmaması sıra farkı olmadığı anlamına gelmez.

**Bu rapor içerik doğrulaması değildir.** Kaynak yalnızca PDF'nin metin katmanıdır; PDF görseli, OCR, denklem anlamı ve tablo hücre ilişkileri doğrulanmaz. Çıkarım yöntemlerinin farklı okuma sıraları, taşınan başlıklar, biçim ve sözcük parçalanmaları meşru sıra farkları veya yanlış uyarılar verebilir. Tekrarlı diziler, görselde olup metin katmanında bulunmayan içerik, sözcüklerin başka yerde tekrar edilmesi ve beşli dizileri koruyan yer değiştirmeler kaçabilir. Aday yokluğu doğru/eksiksiz içerik veya doğru sıra kanıtı değildir. Kesin kayıp, otomatik düzeltme veya model yanıtının doğruluğu iddia edilmez.

**Sınırlı ölçüm:** Kullanıcı PDF'sinde 61 sayfanın 4'ünde önceki belirteç-sayımı farkı, hiçbirinde yeni sıra veya sayı-komşuluğu adayı çıktı. Ekonomi belgesinin 32 sayfasından 9'unda ve Güneş Sistemi belgesinin 18 sayfasından 8'inde sıra adayı görüldü; bunlar hata sayısı değildir ve örneklerde başlık/çıkarım sırası değişikliği de bulunur. Ayrı APA örneğinde 14 sayfanın 1'inde; 192 sayfalık Türkçe raporda 2 sayfada sıra adayı çıktı ve 10 sayfa metin katmanı olmadığından değerlendirilemedi. Beş belgenin hiçbirinde değişiklik yapılmamış metinde sayı komşuluğu adayı çıkmadı. Üç belgede özel olarak uygun seçilen 22 sayfada iki farklı sayısal belirtecin yüklü metinde yapay olarak yeri değiştirildi: eski sayım sonucu değişmezken yeni inceleme 22/22 sayfayı işaretledi ve seçilen sayı komşuluğunu gösterdi. Bu, bağımsız doğruluk, gerçek tablo/hücre doğrulaması veya tüm yer değiştirmelerde başarı ölçümü değildir. PDF'ler ZIP'e eklenmez.

### İsteğe bağlı atıf ve kaynak adayı envanteri

Tek etkin PDF açıkken sohbete **`atıf denetimi`**, `atıfları listele` veya `kaynakça adayları` yazın. Belirli bir isim veya ifade için **`atıf ara: Fusaro`** kullanılabilir. Arama, tespit edilen adayların metninde ve gösterilen yakın bağlamında Türkçeye uygun büyük/küçük harf dönüşümüyle **tam ifade** arar; belgenin tüm metnindeki genel arama yerine geçmez. Komut yüklü sayfa metni üzerinde arka planda çalışır ve **0 API çağrısı** yapar. Sayfa sınırları doğrulanamazsa rapor üretilmez. Çapraz PDF modundayken çevrimiçine yönlendirilmez; önce tek PDF moduna geçilmesi istenir. Rapor standart sohbet geçmişinde saklanabilir ve belge metninden kısa parçalar içerir.

**Yüklü kayıt ve durdurma:** Bu komut yalnız uygulamada o anda yüklü metni tarar; disk PDF'sini yeniden açmaz veya mevcut dosyanın SHA-256 değerini hesaplamaz. Bu nedenle dosyanın yüklemeden sonra değiştirilip değiştirilmediğini saptamaz; şüphede belgeyi yeniden açın. Gönderimdeki yüklü kayıt ve metin tarama boyunca ve sonuç arayüzde gösterilmeden önce kontrol edilir. Kayıt değişirse veya işlem durdurulursa kısmi adaylar ve kaynak sayfalar gösterilmez. Sayfalar ve uzun satır/adayı döngüleri arasında kontrol yapılır; tek bir düzenli ifade işlemi veya bellek ayırma sırasında durdurma gecikebilir. Yeni OCR, üretken model, API veya tokenleştirici kullanılmaz.

**Son kayıt denemesi:** Kullanıcının PDF'sinin geçici kopyasında 61 sayfalık genel tarama ve `Fusaro` süzgeci arayüzde sınandı; süzülen adaylar fiziksel 60–61. sayfalarda listelendi. Yükleme kaydı değiştirilince rapor gösterilmedi. Geçici disk dosyası değiştirildiğinde, yalnız yüklü metin tarandığı için eski metin sonuçları gösterilmeye devam etti ve disk kontrolü yapılmadığı belirtildi. İlk yükleme OCR/indeks işlemleri test için devre dışıydı; orijinal PDF korundu ve adayların doğruluğu görsel olarak yeniden doğrulanmadı.

Tüm erişilebilir sayfalarda belirli desenler taranır: `Smith (2020)`, `(Smith, 2020a)` gibi yazar–yıl benzeri ifadeler (1500–2099 ve isteğe bağlı a–z yıl eki); `Smith, J. (2020)` biçimindeki künye satırları; numaralı, künye veya kaynağa benzeyen satırlar; ve üst simge sayı adayları. `Kaynakça`, `References`, `Dipnotlar` gibi **ayrı satırdaki** başlık adayları ve fiziksel sayfaları ayrıca listelenir. Başlık tespiti kaynakçanın tam sınırını belirlemez. Künye ve atıf adaylarında tek bir yazar ile yıl/yıl eki aynıysa ve tespit edilmiş künyeler arasında aday tekilse iki sayfa birlikte gösterilir. Çok yazarlı atıflar bu eşleştirmeye alınmaz. Ad-yıl eşleşmesi aynı çalışmayı veya atfın doğruluğunu kanıtlamaz; numaralı notlar üst simge işaretlerle otomatik eşleştirilmez. Eşleşme yoksa kaynağın veya kaynakçanın bulunmadığı söylenmez. Web'e çıkılmaz ve bibliyografik doğrulama yapılmaz.

**Sınırlar:** Desenler kurum adlarını, yer–yıl ifadelerini veya kitap başlıklarını atıf sanabilir; bulunamayan biçimler de vardır. Birden fazla sayfaya bölünmüş notlar sayfalar arası otomatik birleştirilmez. Tekrar eden not numaraları, sayısal atıflar, çok yazarlı ve kurumsal kaynaklar, tarih, OCR ve karmaşık mizanpajlar ayrıca gözden geçirilmelidir. Çıkarılabilir metni olmayan veya hata işaretli sayfalar ile 500.000 karakteri ya da 50.000 satırı aşan sayfalar atlanıp sayıları ve ilk 30 sayfa numarası bildirilir. Her türden en fazla 5.000 aday bellekte tutulur; fazlası bildirilir ve künye sınırı aşılmışsa yanlış tekillik iddiasını önlemek için ad–yıl eşleştirmesi kapatılır. Raporda her türden ilk 12 aday, üst simgelerden ilk 8'i gösterilir; daha fazla aday varsa sayı gösterilir. Süzgeç yalnız saklanmış adaylarda aranır. Tespit edilen eşleşen ifade bağlamıyla gösterilir, ancak kaynakların gerçeğe uygunluğu garanti edilmez.

**Gerçek belge denemesi:** Kullanıcının 61 sayfalık PDF'sinde tüm 61 çıkarılmış sayfa tarandı; ayrı satır kaynakça başlığı bulunmadı, 60–61. sayfalarda 20 numaralı not/künye adayı ve metinde 100 üst simge sayı adayı bulundu. Dört yazar–yıl benzeri adayın incelenenleri gerçek yazar–yıl atfı değil, örneğin `(Torino, 1983)` gibi yer/yıl veya başlık/yıl ifadeleriydi. `atıf ara: Fusaro` üç not/künye adayını 60 ve 61. sayfalarda gösterdi; 18 numaralı notun bir bölümü sayfa sınırını aştığından notların tamamının yakalandığı iddia edilmez. 32 sayfalık ekonomi ve 18 sayfalık Güneş Sistemi örneklerinde `Kaynakça` başlık adayları sırasıyla 21 ve 12. sayfalarda bulundu; otomatik aday sayıları kesin kaynak sayısı değildir. Bu üç belge seçilmiş test örnekleridir, bağımsız doğruluk ölçümü yapılmamıştır. PDF'ler ZIP'e eklenmez. Yerel tekrar deneyi: `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_citation_inventory.py /yol/belge.pdf Fusaro`; uygulamanın normal yerel önbelleğini kullanır ve rapor belge metninden parçalar yazdırır.


### Bölüm/not ve dipnot adayları (yerel)

Tek etkin PDF açıkken `dipnot adayları` veya numarayı süzmek için `dipnot ara: 18` yazın. Bunlar arka planda ve **0 API çağrısıyla** çalışır; yeni OCR yapılmaz. Yüklenmiş çıkarılmış/OCR metni ve mevcut PDF'nin metin geometrisi kullanılır. Çapraz PDF kipinde işlem yapılmaz, çevrimiçi isteğe düşmez. Geçersiz numaralı komut da yerel kullanım uyarısı verir. Rapordaki tüm sayfalar **fiziksel PDF sırasıdır**, PDF etiketleri veya basılı sayfa numaraları değildir. Standart sohbet geçmişinde belge alıntıları saklanabilir.

**Yükleme kimliği ve durdurma:** Önce ve sonuç hazırlığı sonunda disk PDF'sinin SHA-256 özeti alınır; bilinen yükleme özetiyle uyuşmazsa veya dosyada değişiklik saptanırsa adaylar ve kaynak sayfalar gösterilmez. Yükleme kimliği bilinmeyen eski kayıtlarda geriye uyumlu tarama açık bir uyarıyla sürer; diskteki PDF ile yüklü metnin aynı belgeye ait olduğu doğrulanmış sayılmaz. Gönderimdeki yüklü kayıt, metin, sayfa sayısı ve kimlik tarama boyunca ve rapor gösterilmeden önce denetlenir; kayıt değişirse rapor reddedilir. İki karma hesabı ek disk erişimi gerektirir. Bu kontroller atomik dosya görüntüsü veya dijital imza değildir; arada değiştirilip geri alınan dosyayı yakalamayabilir ve metin/geometri doğruluğunu kanıtlamaz.

İşlem durdurulabilir; metin taraması, aday gruplaması, geometri taraması ve rapor süzmesi sırasında aralıklı kontroller yapılır. Tek bir PDF metin/geometri çıkarımı, düzenli ifade veya hash bloğu sürerken durdurma gecikebilir. Durdurulursa kısmi aday ve kaynak gösterilmez. Üretken model, API, yeni OCR veya tokenleştirici kullanılmaz.

**Son kimlik denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyasında genel komut ve `dipnot ara: 18`, bilinen ve bilinmeyen kimlikle çalıştırıldı; süzülmüş raporda fiziksel 60–61. sayfalar kaynak olarak yer aldı. Yükleme sonrasında değiştirilen dosya eski kimlikle reddedildi. Orijinal PDF ve yüklü metin korundu; ilk yüklemenin OCR ve indeks başlatmaları test için devre dışıydı. Bu denemede adaylar yeniden görsel olarak doğrulanmadı; sonuç doğruluk veya kapsam oranı değildir.

Yüklenmiş metindeki bölüm numaralı Markdown başlık veya `Notlar`/`Dipnotlar` benzeri açık başlığı hemen `1, 2` biçimindeki künye/not adayları izliyorsa, başlıkla başlayan ardışık bir **not-listesi adayı** gösterilir. Bu, başlığın gerçek bölüm sınırını veya gövdedeki bölümün aynı bölüm olduğunu doğrulamaz; normal paragraf ya da kaynakça satırları da aday sanılabilir. Sıfırlanmış aynı numara ayrı listelerde ayrı gösterilir. Gövdedeki üst simgeler ve belge sonu notları **numara eşitliğine bakılarak otomatik ilişkilendirilmez**. Sayfa taşması için yalnız ardışık tespit edilmiş numaralar, bitişik fiziksel sayfalar ve önceki notta açılmış/sonraki sayfada kapanmış parantez gibi dar kanıtlar incelenir. Olası parçalar iki sayfa kaynağıyla ayrı gösterilir, birleştirilmez; sayfa sonundaki tek sayı fiziksel sayfa sayısına eşitse folyo olabileceği varsayımı belirtilir. Benzer başlık veya parantezler yanlış aday yaratabilir; eksik/başka biçimdeki notlar ve çok sayfaya taşan parçalar kaçabilir.

İkinci, ayrı bir yöntem PDF geometrisinde aynı fiziksel sayfada üst simge sayı ve sayfanın alt bölümündeki küçük numaralı not satırını arar. Yalnızca tespit edilenler arasında numara tekilse, benzer sütun hizasında ve not daha aşağıdaysa **çift adayı** gösterir. Yalnız notun ilk satırı verilir; yazar, eser, cümle veya eşleşme doğrulanmaz. Matematiksel üstler, numaralı listeler, tablolar ve düzen hataları yanlış eşleşebilir; numara tekrarı, OCR, farklı yazı tipleri, çok sütunlu düzen, alt notun sayfanın üst kısmında olması, tek bir metin aralığında kodlanmış üst simgeler veya başka sayfadaki notlar nedeniyle gerçek notlar kaçabilir. Numara süzgeci yalnız tespit edilen, saklanmış adayları arar; 01 ve 1 farklıdır. Her sonuç türünden ilk 12 gösterilir. Metin sayfası 500.000 karakter/50.000 satırı, geometri sayfası 5.000 satır/20.000 aralığı veya 200 adayı aşarsa ya da geometri döndürülmüşse o yöntem için sayfa atlanır ve bildirilir. Tür başına en fazla 5.000 aday tutulur; taşma bildirilir. En çok 5.000 sayfalık belge desteklenir. PDF dosyasının tarama sırasında değişmesi veya yüklü metin sayısıyla uyuşmaması işlemi durdurur; yükleme öncesinde yapılan değişiklik kesin saptanamayabilir. **Aday yokluğu dipnot olmadığı anlamına gelmez.**

**Sınırlı gerçek belge incelemesi:** Kullanıcının 61 sayfalık PDF'sinde 60. sayfadaki başlık altında 1–20 numaralı ardışık not listesi adayı saptandı. 18 numaranın fiziksel 60 sonundan 61 başına taşması PDF görselinde ayrıca doğrulandı; uygulama parçaları yalnız devam adayı olarak gösterir ve 9. sayfadaki ¹⁸ işaretini otomatik bağlamaz. Bakanlık raporunda fiziksel 11. sayfada 1 numaralı geometrik çift bulunurken aynı sayfadaki 2 numaralı gerçek dipnot bulunmadı; bu yöntem kapsamlı değildir. BERT PDF'sinde 11 geometrik çift adayı oluştu; bunlar toplu doğruluk ölçümü değildir. Bağımsız, 454 sayfalık J. M. Powers termodinamik ders notlarında numara 1 hem birinci bölümde fiziksel 11. sayfada hem ikinci bölümde fiziksel 46. sayfada yeniden başlar. Her iki sayfadaki ayrı işaret/not çifti görsel olarak kontrol edildi ve farklı sayfalarda ayrı adaylar olarak döndü. Tüm belgede 77 geometrik çift adayı çıktı, hepsi elle doğrulanmadı. Bu rakamlar seçilmiş belgeler için gözlemdir, genel doğruluk veya kapsama yüzdesi değildir. Kaynak PDF'ler pakete eklenmez. Tekrar deneyi: `PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_note_context.py /yol/belge.pdf 18` (ekrana belge alıntıları yazdırır). Bağımsız ders notlarının kaynağı: https://academicweb.nd.edu/~powers/ame.20231/notes.pdf (incelenen dosya SHA-256: `80913a252d5422e525b5ecefe82f77f4a03e7beda6ce1c1740190429dd1d2103`).


### İçindekiler ve PDF iç bağlantı adayları (yerel)

Tek etkin PDF açıkken `içindekiler adayları` veya `pdf iç bağlantıları` yazın. İki komut da PDF'nin metin katmanını, yer imi kayıtlarını ve iç/adlandırılmış bağlantı kayıtlarını inceler; **0 API çağrısı** yapılır, bağlantı açılmaz ve yeni OCR başlatılmaz. İlk komut içindekiler başlığı bulunan fiziksel sayfalardaki bağlantıları, ikincisi tüm belgedeki iç/adlandırılmış bağlantılardan ilk 12'sini gösterir. Çapraz PDF modunda çalışmaz ve ağa yönlendirilmez. Sohbet geçmişinde belge alıntıları saklanabilir.

Yalnız ayrı metin satırı biçimindeki `İçindekiler`, `Contents`, `Table of Contents`, `Sommaire` ve `Inhalt` benzeri başlıklar **aday** olarak bulunur; sayfa başına sonraki ilk sekiz metin satırı kaynak sayfasıyla gösterilir. Satırlar otomatik birleştirilmez. Böylece basılı içindekiler sayıları, fiziksel PDF sırası veya PDF etiketiyle **eşit varsayılmaz**; otomatik sayfa hedefi veya konum ofseti türetilmez. Bulunmayan başlık/dizinler, çok sütunlu sayfa sırası, çizgi noktaları, satır aralarında bölünmüş başlık–sayılar, kaynakça ve bölüm üstbilgileri nedeniyle sonuç eksik veya yanıltıcı olabilir. Tekrarlanan `CONTENTS` üstbilgileri yanlış sayfa adayı oluşturabilir. Kullanıcı doğrulamak için ayrıca `basılı sayfa: 207`, `pdf etiketi: iv` veya fiziksel sayfa komutlarını kullanabilir.

PDF dosyasının gerçekten sakladığı yer imi ve iç/adlandırılmış bağlantılarda PDF kütüphanesinin çözdüğü fiziksel hedef ve kaynak sayfası ayrı gösterilir. Kullanıcının gösterdiği metin veya basılı sayı hedef olarak kullanılmaz. Hedefin bulunması içeriğin, doğru bölümün veya koordinatın doğrulanması demek değildir; eski, hatalı veya görünür alan dışında kalan bağlantılar olabilir. Çözülemeyen hedef için sayfa uydurulmaz. Bağlantı dikdörtgeninde bulunan kelimeler yalnız çevre metni adayıdır; komşu satırları içerebilir veya yazıyı kaçırabilir. URL, harici PDF/dosya ve uygulama başlatma bağlantıları açılmaz; yerel hedef sanılmaz. PDF tarama sırasında değişirse veya yüklü sayfa sayısı uyuşmazsa sonuç kullanılmaz; yüklemeden önce değişiklik kesin saptanamayabilir. En fazla 5.000 sayfa, tür başına 5.000 saklanan aday ve sayfada 10.000 bağlantı taranır; sınır/atlama raporlanır. Metin için 500.000 karakter veya 50.000 satır sınırı vardır. Görünür listelerde tür başına ilk 12 kayıt vardır; başlık çevresinde ilk sekiz satır gösterilir. **Aday olmaması gerçek içindekiler veya bağlantı yokluğunu kanıtlamaz.**

**Sınırlı gerçek belge incelemesi:** Kullanıcı PDF'sinde birinci fiziksel sayfadaki `İçindekiler` bulundu; dosyada PyMuPDF'nin tespit ettiği yer imi ve iç/adlandırılmış bağlantı kaydı bulunmadı, dolayısıyla başlıklar için hedef sayfa uydurulmadı. Bakanlık raporunda fiziksel 5. sayfadaki `İçindekiler` ve `Tablolar ... 8` satırı, bağımsız olarak PDF görselinde görüldü; program bu basılı 8'i fiziksel 8'e dönüştürmedi. 454 sayfalık J. M. Powers ders notlarında PDF yer imleri ve 3. sayfadaki içindekiler bağlantıları bulundu; örneğin dosyanın `Introduction` bağlantısı fiziksel 11. sayfayı işaret eder. Beş gerçek içerik sayfasına ek olarak 8 ve 10. sayfalardaki tekrarlanan `CONTENTS` üstbilgisi de başlık adayı oldu; bunlar gerçek içerik listesi sayfası olarak doğrulanmış değildir. Bu PDF'de 5.000 bağlantı saklama sınırı aşıldı ve raporlandı. Vikipedi örneğinde 124 iç/adlandırılmış kayıt saklandı; hepsi doğrulanmadı. Bu örnekler başarı yüzdesi veya tüm kitaplarda doğruluk garantisi değildir. PDF'ler ZIP'e eklenmez. Tekrar deneyi: `python tests/benchmark_navigation_audit.py /yol/belge.pdf` veya sonuna `links` ekleyin; çıktı belge metninden alıntılar içerir.

**Basılı–fiziksel ayrımı için ek gerçek örnek:** Edinburgh Üniversitesi'nin [LaTeX for Beginners](https://www.colorado.edu/aps/sites/default/files/attached-files/latex_primer.pdf) PDF'sinde fiziksel 5. sayfadaki içindekiler `Introduction` için basılı `1` gösterirken PDF'deki yer imi ve bağlantı fiziksel 7. sayfayı hedefler; iki sayfa görsel olarak kontrol edildi. Fiziksel 6. sayfa içindekilerin başlıksız devamıdır ve başlık taraması onu bulmadı. Fiziksel 14. sayfadaki normal `Table of Contents` alt bölüm başlığı ise yanlış içindekiler adayıdır. İncelenen PDF SHA-256: `7298f1c92245e4243d9fd84a3f54dcbaa87dca372316e5e34d1db103aca26cfa`. Bu örnekler yöntem sınırlarını gösterir, genel ölçüm değildir.


### Şekil ve tablo gönderme adayları (yerel)

Tek etkin PDF açıkken `şekil ve tablo göndermeleri` yazın; belirli etiket için `gönderme ara: Şekil 1-1`, `gönderme ara: Şekil 1-3a` veya `gönderme ara: Fig. 1.1` kullanın. Komutlar PDF'nin ham metin katmanını yerel olarak tarar; **0 API çağrısı** yapılır, yeni OCR çalıştırılmaz ve PDF değiştirilmez. Çapraz PDF kipinde veya hatalı sorguda çevrimiçine yönlendirilmez. Sohbet geçmişinde kısa belge alıntıları saklanabilir.

`Şekil`, `Sekil`, `Figure`, `Fig.`, `Tablo`, `Çizelge`, `Table`, `Grafik`, `Chart` ve bunları izleyen sayılar taranır. Yalnız İngilizce `Figure` ve `Fig.` aynı tür kabul edilir; Türkçe/İngilizce terimler, aksanlar ve `1.2`, `1-2`, `1.20`, `1.2a` gibi farklı numara/ekler birleştirilmez. Satır başında etiket ve büyük harfle başlayan metin bulunması **etiket satırı adayı** sayılır; diğer metin geçişleri **gönderme adayıdır**. Bu, şekil veya tablonun varlığını, ilişkiyi, bölüm bağlamını ya da verilerin doğruluğunu kanıtlamaz. PDF'de çizim, resim veya tablo hücreleri çıkarılmaz. Örneğin paragraf satırı etiket sanılabilir, kaynakçadaki başka esere ait tablo göndermesi aday çıkabilir.

Aynı tür ve numaranın yalnızca bir etiket satırı tespit edilmişse ilgili metin geçiş adayları ayrı fiziksel sayfalarıyla gösterilir. Aynı numaralı birden fazla etiket adayı varsa geçişler bunlara bağlanmaz; bağımsız aday olarak listelenir. Boş/taranamayan sayfa veya etiket belleği taşması varsa **belge genelinde tekillik varsayılmaz**, tüm geçişler ayrı kalır. Tekillik yalnız bulunan adaylardadır; desteklenmeyen veya algılanmayan etiketler bulunabilir. `....` içeren satırlar şekil/tablo listesi olabileceğinden tarama dışında bırakılır ve sayılır; gerçek göndermeler de bu nedenle kaçabilir. Çok satırlı ve başlığın sonraki satırda olduğu etiketler, `Tablo 1E1.2` gibi farklı numaralama, metinde olmayan grafik yazıları, OCR gerektiren sayfalar ve farklı gösterimler kaçabilir. Yüklü metindeki önceki OCR bu taramaya aktarılmaz. Aday yokluğu şekil/tablo olmadığını kanıtlamaz.

En fazla 5.000 sayfa, sayfa başına 500.000 karakter / 50.000 satır / 1.000 aday ve her türde 5.000 saklanan aday vardır; aşım ve atlanan sayfalar belirtilir. Raporda ilk 12 etiket, her etiket için ilk beş metin geçişi ve ilk 12 eşleştirilmemiş geçiş gösterilir; tam etiket komutuyla arama daraltılabilir. PDF sayfa sayısı yüklü belgeyle uyuşmazsa veya dosya tarama sırasında değişirse sonuç kullanılmaz; yükleme öncesindeki değişiklik kesin saptanamaz. Fiziksel sayfa numaraları basılı sayfa veya PDF etiketi olarak yorumlanmaz.

**Sınırlı gerçek örnekler:** Bakanlık raporunda `Şekil 1-1` metin geçişi fiziksel 22. sayfada, etiket satırı 23. sayfada PDF görselinde kontrol edildi. Ancak PDF metin katmanı olmayan 10 sayfa içerdiğinden uygulama bu iki adayı otomatik bağlamaz; ayrı listeler. `Şekil 1-3a` için fiziksel 24 ve 25. sayfalardaki adaylar da ayrı gösterilir; `1-3b` ile karıştırılmaz. APA örneğinde `Fig. 1.1` geçişi fiziksel 2. sayfada, etiket fiziksel 3. sayfada görsel olarak kontrol edildi; aynı numaranın 2 geçiş adayı raporlandı. Termodinamik kitabında fiziksel 12. sayfanın paragraf satırındaki `Fig. 1.2. In ...` yanlışlıkla etiket adayı, fiziksel 13. sayfanın `Figure 1.2:` gerçek etiket satırı da ikinci aday olarak bulundu: program belirsizliği bildirip bağlantı kurmadı. Bu örnekler otomatik başarı yüzdesi değildir. Kullanıcının 61 sayfalık PDF'sinde bu desenlerle aday bulunmadı; bu, belge üzerinde şekil/tablo olmadığı iddiası değildir. PDF'ler ZIP'e eklenmez. Tekrar deneyi: `python tests/benchmark_crossrefs.py /yol/belge.pdf 'Şekil 1-3a'` (çıktıda belge alıntıları bulunur).


### Çıkarılmış metinde karakter uyarısı ve yerel denetim

Normal soru-cevap tamamlandığında uygulama, sayfa sınırları doğrulanabilen **yüklü belgenin metnini** yerel olarak denetler. Bir harf/rakama hemen bitişik Unicode özel kullanım alanı (PUA) karakteri veya U+FFFD varsa, hangi fiziksel sayfalarda adaylar bulunduğunu yanıtın sonuna uyarı olarak ekler. Bu denetim modelin seçilmiş bağlamından değil tüm yüklü metinden yapılır; uyarının bulunduğu sayfaların modele gönderildiği veya yanıtta kullanıldığı varsayılmamalıdır. Sayfa sınırları doğrulanamazsa sayfa numarası verilmez. İzole PUA karakterleri normal yanıt sonunda otomatik hata sayılmaz. Büyük metinlerde bu işlem akışlı yanıtta da arka plandadır.

Ayrıntı için tek etkin PDF'de sohbete **`karakter denetimi`** yazın. Komut mevcut çıkarılmış/OCR metnini tarar, özel kullanım kodlarını ve U+FFFD'yi sayfa bazında sayar, her sayfada kısa bir çevre örneği verir; özel kodları örnekte `U+F0F5` gibi gösterir. Yalnız ilk 20 aday sayfa listelenir; toplamlar taranabilen sayfaların tümünü kapsar. Komut yereldir, API anahtarı, yeni model, yeni OCR veya API isteği gerektirmez. Çapraz PDF kipinde çevrimiçi sorguya dönüşmez; tek PDF kipine geçilmesi istenir. Rapor ve belge alıntıları sohbet geçmişinde saklanabilir.

**Yerel komutta kayıt kontrolü ve durdurma:** `karakter denetimi` yalnızca yüklü metni inceler; disk PDF'sini yeniden açıp mevcut dosya özetini kontrol etmez. Bu nedenle diskin yükleme sonrasında değiştiğini saptamaz; şüphede belgeyi yeniden açın. Gönderim anındaki yüklü kayıt, metin, sayfa sayısı ve kimlik tarama boyunca ve sonuç arayüze verilmeden önce kontrol edilir. Kayıt değişir veya kontrol edilemezse ya da işlem durdurulursa kısmi rapor ve kaynaklar gösterilmez. Sayfalar ve sık görülen özel karakterlerin taranması arasında kontroller yapılır; tek bir düzenli ifade işlemi veya bellek ayırma sırasında durdurma gecikebilir. Yerel komut tokenleştirici başlatmaz. Normal soru-cevap sonundaki ayrı karakter uyarısı ve tek istek davranışı korunur.

**Son arayüz denemesi:** Kullanıcının 61 sayfalık PDF'sinin geçici kopyası yüklendikten sonra karakter denetimi çalıştırıldı. Diskteki geçici dosya değiştirilince, komut diski incelemediğini belirterek aynı yüklü metin raporunu verdi; yüklenmiş kayıt değiştirilince rapor reddedildi. Orijinal PDF ve yüklü metin korunmuş; ilk yüklemede OCR/indeks başlatmaları test için devre dışı bırakılmıştır. Bulguların görsel karşılığı bu denemede değerlendirilmedi.

PUA fonta özel metin, matematik veya madde işareti olabilir; bitişiklik tek başına hata değildir ve U+FFFD bilinçli de kullanılmış olabilir. Bitişiklik yalnız hemen komşu harf/rakama bakar; birleşik işaretler ve birden fazla art arda PUA kaçabilir, matematiksel gösterim uyarı verebilir. Bu denetim karakterlerin görsel karşılığını, eksik metni, doğru sırayı veya OCR doğruluğunu kanıtlamaz. **Dosya, yüklü metin, arama indeksleri ve modele gönderilecek bağlam düzeltilmez/değiştirilmez; bu özellik arama başarısını artırmaz.** Güvenilir eşleme olmadan bir karakteri `ı` gibi başka bir harfe dönüştürmez. Kontrol için ilgili PDF sayfasının görseline bakılmalıdır. Bu yanıtta ayrıca API çağrısı yapılmaz ve uyarı o isteğin bağlamına eklenmez. Ancak uyarı sohbet geçmişine kaydedildiğinden, geçmiş sonraki isteklere dahil edilirse o sonraki istekte ek token tüketebilir.

Tarama en fazla ilk 5.000 fiziksel sayfayı ve toplam 10 milyon karakteri işler; 500.000 karakterden uzun sayfalar ve bütçeye sığmayan diğer sayfalar atlanır ve atlama sayısı açıkça bildirilir. Boş/OCR hatalı sayfalar ayrı sayılır. Karakter kodu sayfa başına ilk 12 farklı türle sınırlandırılır; diğer kodların geçiş sayısı ayrıca verilir. Çok sayıda aday veya eksik tarama, sonuç yokluğunun metnin sağlam olduğunun kanıtı olmadığını gösterir.

**Sınırlı gerçek PDF kontrolleri:** 192 sayfalık Bakanlık raporunun yüklü metninde 176 fiziksel sayfada harf/rakama bitişik toplam 14.192 U+F0F5 geçişi bulundu; 10 sayfada metin yoktu. İncelenen bazı görsellerde bu kod `ı` gibi görünse de gömülü fontun isim/cmap verisi güvenilir bir genel dönüşüm sağlamadı. 454 sayfalık bağımsız termodinamik belgesinde 386 izole PUA matematik karakteri ve 14 sayfalık APA belgesinde 58 izole madde işareti bulundu; otomatik karakter uyarısı verilmedi, yerel raporda görüldüler. Kullanıcının 61 sayfalık PDF'sinde ve iki Türkçe Vikipedi örneğinde bu karakterler bulunmadı. Bu sayıların doğruluğu bu yüklü metinler içindir; belge içeriğinin doğruluğunu kanıtlamaz. Altı belgede ayrı tarama bu test ortamında yaklaşık 0–0,016 saniye sürdü; büyük/patolojik metinlerde süre artabilir. Hazırlık süresi dahil değildir. Test PDF'leri pakete eklenmez; tekrarlama: `python tests/benchmark_text_quality.py /yol/belge.pdf`.


### Sayfa görseli ve yüklü metnin yerel OCR karşılaştırması

Tek PDF açıkken `OCR karşılaştır: 22` yazın; sayı PDF dosyasındaki **fiziksel** sayfadır, basılı sayfa veya PDF etiketi değildir. Komut mevcut yüklü metinden o sayfanın ilk 5.000 karakterini ve PDF'nin o andaki sayfa görselinden bağımsız OCR sonucunun ilk 5.000 karakterini ayrı ayrı gösterir. Uzun metinler açıkça kısaltılır. Özel kullanım ve U+FFFD kodları yalnız rapor görünümünde `[U+F0F5]` gibi yazılır; satır öneki `│` yalnız gösterim içindir. Yüklü metin geçmiş bir OCR sonucu da olabilir; iki metnin aynı sırada veya birebir eşleştiği varsayılmaz.

Bu araç **yalnızca karşılaştırma adayıdır**: OCR yanlış harf, rakam, satır, tablo hücresi, sütun, matematik, dipnot ya da sayfa düzeni üretebilir veya bunları kaçırabilir. Karakter değişimi tahmin edilmez; iki çıktı birleştirilmez. Gerçek karşılık ve ilişkiler için PDF görseli kontrol edilmelidir. Komut otomatik düzeltme veya OCR metnini arama/embedding indeksine ve mevcut API bağlamına ekleme yapmaz; dolayısıyla aramayı kendiliğinden iyileştirmez. **0 API çağrısı** yapılır; yine de sonuç/alıntılar sohbet geçmişine kaydedilebilir ve geçmiş sonraki bir çevrimiçi istekte kullanılırsa token tüketebilir. Çapraz PDF modunda çevrimiçine yönlendirilmez.

Yerel Tesseract ve `tur` + `eng` dil verileri gereklidir. Bunlar isteğe bağlı Docker/AppImage OCR kurulumunda bulunur: `INSTALL_OPTIONAL=1 ./pdf-chat.sh --all-run`. Yerel kaynak çalıştırmada Debian paketleri `tesseract-ocr`, `tesseract-ocr-tur`, `tesseract-ocr-eng` gerekir. Bu komut bir Python worker içinde PyMuPDF ile yalnız bir sayfayı 250 DPI görüntüler ve Tesseract'a yerel alt süreç üzerinden PNG akışı aktarır; yeni ağ isteği veya OCR için ara görüntü dosyası oluşturmaz. Tesseract bu komutta tek CPU iş parçacığına sınırlandırılır ve 60 saniye sonunda tamamlanmazsa kısmi çıktısı kullanılmaz; PDF görüntüsünün hazırlanması bu zaman sınırına dahil değildir. Arayüz işlemi beklerken açık kalır.

Görüntü 12 milyon pikseli veya herhangi bir kenarda 5.000 pikseli aşarsa OCR başlatılmaz. Belge sayfa sayısı yüklü metinle uyuşmaz, fiziksel sınırlar doğrulanamaz veya PDF işlem sırasında değişirse sonuç reddedilir; yüklemeden **önce** aynı dosyanın değiştirilmiş olması yalnızca bu kontrollerle anlaşılamayabilir. PDF açıldıktan sonra değiştiyse tekrar açın. PDF sayfa çizimi karmaşıksa bu işlem sürebilir; sınırlı görüntü boyutu süre garantisi değildir. Diğer PDF yükleme OCR davranışı değiştirilmemiştir ve onun 200 sayfa sınırı bu tek sayfalık komut için uygulanmaz.

**Sınırlı örnekler:** Bakanlık raporu fiziksel 22. sayfada yüklü ham metinde 180 U+F0F5 içerirken OCR adayında `yaşlı erkeği` ve `kadınların çalışmasıyla` okunabildi; OCR çıktısı üstbilgide fazladan `LL` de üretti. Kullanıcının PDF'sinin fiziksel 60. sayfasında OCR, dipnot numaralarının sırasını ve bazı yabancı kelimeleri bozdu. APA PDF'si fiziksel 3. sayfada resimdeki tabloyu da okumaya çalıştı, ama satır/hücre ilişkileri ve bazı sayılar güvenilir değildi. Bunlar seçilmiş örneklerdir ve doğruluk oranı değildir. Üç gerçek belgeyle arayüzde API çağrısı yapılmadan dosya ve yüklü metin karmalarının değişmediği kontrol edildi. Tekrar deneyinde `python tests/benchmark_ocr_compare.py /yol/belge.pdf 22` çıktısı belge metnini içerir.


### Seçili sayfalarda yerel OCR araması

Belgede `karakter denetimi` ile şüpheli fiziksel sayfaları gördükten sonra, tek etkin PDF'de `OCR ara: 22 | kadınların` veya `OCR ara: 22-24 | kadınların` yazın. Komut yalnızca seçilen **en fazla üç fiziksel sayfayı** birer birer görüntüleyip yerel OCR ile arar; ilk beş eşleşme çevresi ve OCR metnindeki eşleşme sayısı sayfa bazında gösterilir. Bir sayfada OCR başarısız olursa işlem durur, başarısız ve kalan sayfaların taranmadığı belirtilir. Bu, belgenin tamamında OCR araması veya normal belge aramasına katılan yeni bir indeks **değildir**. Her komutta OCR yeniden çalışır, cache oluşturulmaz.

Arama sözcük kökü, anlam, yaklaşık eşleşme veya yazım düzeltmesi kullanmaz. Türkçe `I→ı`, `İ→i` dönüşümü ve Unicode `casefold` sonrası alt dize aranır; `kar` ve `kâr`, `i` ve `ı` ayrıdır. Unicode casefold bazı karakterleri birden çok harfe eşleyebilir. OCR metnindeki satır sonları boşluğa dönüşmez; bu yüzden satırdan bölünen bir ifade bulunmayabilir. Sayfada OCR'nin ilk 100.000 karakterinden fazlası üretilirse yalnız ilk bölüm aranır ve kesilme bildirilir. Eşleşme olmaması sayfada ifade bulunmadığını kanıtlamaz.

OCR çıktısı hatalı, eksik veya sırası bozuk olabilir; sonuçlar **adaydır**, görselde kontrol edilmelidir. PDF işlem sırasında değişirse önceki sayfalardan bulunanlar da reddedilir; yüklemeden önce değişmiş olması kesin saptanamayabilir. OCR hatasında önceden tamamlanan sayfalar açıkça kısmi sonuç olarak gösterilir. Komut 0 API çağrısı yapar; PDF, yüklü metin, BM25/FastEmbed indeksleri ve normal soru-cevap bağlamı değişmez. Ancak alıntı içeren rapor sohbet geçmişine kaydedilebilir ve sonraki çevrimiçi istekte geçmişe dahil edilirse token tüketebilir. Çapraz PDF kipinde çevrimiçine yönlendirilmez. OCR kurulumu, 250 DPI, 12 milyon piksel/5.000 kenar sınırı, tek iş parçacığı ve sayfa başına 60 saniyelik Tesseract sınırı önceki `OCR karşılaştır` komutundakiyle aynıdır; görüntüleme süresi bu sınıra dahil değildir. Arayüz işlemi arka planda yapar; üç sayfa eski donanımda zaman alabilir.

**Sınırlı gerçek örnek:** Bakanlık PDF'sinin fiziksel 22. sayfasındaki yüklü metinde `kadınların` için tam alt dize 0 kez bulunurken OCR adayında 5 kez bulundu; fiziksel 23 ve 24. sayfalarda sırasıyla 5 ve 1 aday çıktı. Bu küçük, seçilmiş bir örnektir; OCR'nin bütün eşleşmeleri veya karakterleri doğru tanıdığını kanıtlamaz. Kendi 61 sayfalık PDF'nizde fiziksel 60. sayfada `Gramsci` OCR araması da arayüzde kontrol edildi. Bu iki gerçek PDF'de PDF dosyası ve yüklü metin karmaları değişmedi; API çağrısı yapılmadı. Deneyi tekrarlamak için `python tests/benchmark_ocr_search.py /yol/belge.pdf 22 24 kadınların`; çıktı belge alıntıları içerir.


### Seçilen OCR sayfasına çevrimiçi soru

Bir PDF etkin ve sağlayıcı anahtarı girilmişken `OCR sor: 22 | Bu sayfada ne anlatılıyor?` yazın. Fiziksel **tek sayfanın** görseli yerelde OCR ile okunur. Başarılıysa soru, PDF dosya adı, sistem talimatı ve o sayfanın **OCR adayının baştan bütçeye sığan kısmı** seçili Groq, Ollama Cloud veya Cohere sağlayıcısına gönderilir. OCR adayının tamamı 5.000 UTF-8 baytı ve model/sağlayıcı bütçesine sığmazsa kısaltma yanıtta ayrıca bildirilir. İçeriğin baştan kesilmesi sonuç için gereken bölümü dışarıda bırakabilir. Üst sınırlar korumacı tahminlerdir; her sağlayıcının tokenizer ve kota limitini kesin garanti etmez. Yanıt 1.024 çıktı tokenı sınırına tabidir.

**Yükleme kimliği:** `OCR sor` dosyayı OCR öncesi ve istek öncesi kontrol eder; bilinen yükleme kimliği farklıysa istek durur, bilinmiyorsa başarılı yanıtta belirtilir. Sınırlamalar ve kapsam yukarıdaki yeni bölümde açıklanmıştır.

**Bu komut çevrimiçidir:** başarılı OCR sonrasında en fazla bir üretken soru-cevap HTTP isteği yapılır; otomatik retry, model değiştirme veya ek özet çağrısı yoktur. Anahtar doğrulama gibi ayrı arka plan işlemleri başka istekler yapabilir. Ağ/429/sağlayıcı hatasında uygulama yeniden denemez. OCR başarısız, sayfa numarası/sınırları geçersiz veya bütçe yetersizse bu komut için üretken model isteği yapılmaz. Daha önceki sohbet, belgenin diğer sayfaları, yüklü metin ve arama indeksleri bu isteğe dahil edilmez. Böylece bu komut **tüm belge hakkında cevap değil**, seçilmiş sayfaya yönelik soru-cevaptır; önceki konuşmaya dayalı sorular eksik kalabilir. Bu özel yol yanıtı akış tamamlandıktan sonra gösterir, streaming değildir. Normal soruların mevcut yerel arama ve streaming yolları değişmez.

OCR tahmindir ve satır, rakam, tablo ve formülleri bozabilir; modelin yanıtı da hatalı olabilir. Yanıtın altındaki OCR/kapsam uyarısı her zaman gösterilir; kısıtlı OCR metni ve sağlayıcı tarafından kesilen veya bitiş nedeni belirsiz yanıt ayrıca bildirilir. Yalnız verilen fiziksel sayfayı kaynak listesine kabul etmek modelin ifadelerini doğrulamaz; yanıt içinde uydurulan başka sayfa referansları otomatik silinmez. PDF görselinden kontrol edin. PDF/indeks/yüklü metin değiştirilmez, OCR metni kalıcı arama indeksi yapılmaz. Sohbete soru ve yanıt kaydedilebilir; bunlar daha sonraki normal isteklerin geçmişine girebilir. OCR için önceki bölümdeki isteğe bağlı Tesseract ve `tur+eng` kurulumu gerekir; görüntüleme/OCR ana arayüzü bloke etmez. Çapraz PDF kipinde ve geçersiz komutta çevrimiçi isteğe dönüşmez.

**Gerçek belge deneyi:** Bakanlık raporunun fiziksel 22. sayfası ve kullanıcının 61 sayfalık PDF'sinin fiziksel 60. sayfası gerçek Tesseract ile okundu. Arayüz testinde gerçek ağ yerine sahte sağlayıcı kullanılarak OCR adayı, yalnız soru ve bir isteklik yönlendirme kontrol edildi; PDF dosyası ve yüklü metin karmaları değişmedi. Üretken model yanıtının gerçek doğruluğu veya gerçek sağlayıcı kotası bu deneyde ölçülmedi.


### Belge genelinde yerel OCR dizini (isteğe bağlı)

Tek PDF açıkken şu komutları kullanın:

- **`OCR dizini oluştur`** — belge sayfalarını sırayla OCR ile okur ve kaydeder; API çağrısı yapmaz.
- **`OCR dizini oluştur: 22-24`** — yalnız seçili en fazla üç fiziksel sayfanın henüz işlenmemiş olanlarını OCR ile okuyup aynı dizine ekler.
- **`OCR dizin durumu`** — kaç sayfanın işlendiğini ve kapsam eksiklerini gösterir.
- **`OCR dizin haritası`** veya **`OCR dizin haritası: 1-50`** — hangi fiziksel sayfaların kayıtlı, boş, hatalı, işlenmemiş veya kısaltılmış olduğunu yerelde listeler.
- **`OCR dizininde ara: kadınların`** — kaydedilmiş OCR metninin tamamında yerel alt dize araması yapar.
- **`OCR dizin karşılaştır: 22-24`** — kayıtlı OCR ile PDF metin katmanını, yeni OCR yapmadan karşılaştırır.
- **`OCR alıntısını denetle: 22-24 | aranacak alıntı`** — alıntıyı seçili fiziksel sayfaların kayıtlı OCR ve PDF metin katmanlarında ayrı ayrı arar; yerel bir aday denetimidir.
- **`OCR dizininde alıntı ara: aranacak alıntı`** — bütün kayıtlı OCR sayfalarında birebir ve yalnız boşluk farklarına esnek alıntı araması yapar; eksik dizin kapsamını bildirir.
- **`PDF metninde alıntı ara: aranacak alıntı`** — OCR dizini gerektirmeden PDF metin katmanını belge genelinde yerelde arar; boş veya taranamayan kapsamı bildirir.
- **`PDF OCR adayları`** veya **`PDF OCR adayları: 1-50`** — mevcut OCR dizininde işlenmemiş boş/kısa metinli sayfalardan en fazla üç inceleme adayı önerir; dizin erişilemiyorsa yalnız PDF metnine göre görsel inceleme adayları gösterir. OCR başlatmaz.
- **`PDF OCR kapsamı`** veya **`PDF OCR kapsamı: 1-50`** — PDF metin katmanının ve mevcut kayıtlı OCR durumlarının fiziksel sayfa kapsamını yerel olarak gösterir.
- **`Alıntı kaynaklarını karşılaştır: aranacak alıntı`** — PDF metin katmanı ile kayıtlı OCR’ın belge geneli alıntı aday sayfalarını tek yerel raporda karşılaştırır.
- **`OCR dizin denetimi`** — kayıtlı OCR sayfalarını belge genelinde yerel olarak karşılaştırıp kapsam ve fark adaylarını listeler.
- **`OCR dizininden sor: 22-24 | Bu sayfalarda neler anlatılıyor?`** — seçili 1–3 fiziksel sayfanın kayıtlı OCR metni veya seçilmiş parçalarına dayanarak en fazla bir çevrimiçi istekle yanıt ister.
- **`OCR dizininden önizle: 22-24 | Bu sayfalarda neler anlatılıyor?`** — aynı seçim mantığının o an ürettiği OCR bağlamını yerelde gösterir; API anahtarı gerektirmez.
- **`OCR dizininden istemi önizle: 22-24 | Bu sayfalarda neler anlatılıyor?`** — doğrulanmış soru için planlanan tam JSON istek gövdesini yerelde gösterir; API anahtarı gerektirmez.
- **`OCR dizininden doğrula: 22-24 | 64-karakterli-parmak-izi | Bu sayfalarda neler anlatılıyor?`** — önceki önizlemedeki plan parmak izi eşleşirse tek çevrimiçi soru gönderir; eşleşmezse göndermez.
- **`OCR dizininde kanıt ara: Kadınların çalışması nasıl ele alınmış?`** — kaydedilmiş OCR metninde soru sözcüklerine göre yerel kanıt adayları sıralar; yanıt üretmez.
- **`OCR dizini hatalarını sıfırla`** — bütün belgedeki yalnız boş/hatalı sayfa kayıtlarını yeniden denenmek üzere sıfırlar.
- **`OCR dizini hatalarını sıfırla: 2-13`** — yalnız seçili en fazla 50 fiziksel sayfadaki boş/hatalı kayıtları sıfırlar.
- **`OCR dizinini sil`** — mevcut PDF içeriğine ait yerel OCR veritabanlarını siler.

Oluşturma açıkça başlatılmalıdır; normal PDF açılışında otomatik OCR dizini oluşturulmaz. Arayüz açık kalır; gönder düğmesi durdurmaya dönüşür ve o an işlenen OCR sayfası tamamlandıktan sonra durur. Tesseract için sayfa başına 60 saniye sınırı vardır, ancak sayfanın görüntülenme süresi dahil değildir; karmaşık PDF'de durma daha uzun sürebilir. İşlem boyunca yeni sohbet gönderimi bekler. Bitmiş sayfalar tek tek kaydedildiğinden aynı komutla kaldığı yerden devam edilir. Metin üretmeyen ve boyut sınırını aşan sayfalar ayrıca sayılır; başka bir sayfa hatası işlemi durdurabilir ve o sayfa hatalı işaretlenir. Hatalı/boş işaretlenen sayfaları başarılı sayfaları koruyarak yeniden denemek için `OCR dizini hatalarını sıfırla`, ardından `OCR dizini oluştur` yazın. Arama sonucu, işlenmeyen, hatalı, metin üretmeyen veya kısaltılan sayfaların sayısını her zaman belirtir.

**Gizlilik:** OCR metni şifrelenmeden uygulamanın kullanıcı veri alanındaki `cache/ocr_indexes` klasöründe SQLite olarak saklanır (Docker kullanımında `data/user/cache/ocr_indexes`). OCR metni belgeye ait hassas bilgiler içerebilir. Klasör ve dosyalara sırasıyla 0700 ve 0600 izinleri verilmeye çalışılır; bu şifreleme veya diğer ayrıcalıklı kullanıcılara karşı güvence değildir. `OCR dizinini sil` yalnızca o andaki PDF içeriğinin bütün motor sürümlerine ait OCR veritabanlarını siler; kaynak PDF'yi, BM25/FastEmbed indekslerini ve sohbet geçmişini silmez. Küçük boş kilit dosyası kalabilir. PDF değişmiş veya artık erişilemiyorsa eski OCR önbelleğini bu komutla eşleştirmek mümkün değildir; gerekirse kullanıcı `cache/ocr_indexes` klasörünü elle silebilir. Yedekler, dosya sistemi ve depolama ortamında kalmış kopyaların güvenli biçimde silinmesi garanti edilmez.

Dizin PDF dosyasının SHA-256 özeti, fiziksel sayfa sayısı, OCR yapılandırması, PyMuPDF sürümü, Tesseract dosyası/sürümü ve `tur+eng` dil verilerinin özetlerine bağlıdır. Farklı PDF veya farklı motor verisi otomatik karıştırılmaz. Motor mevcutsa değişiklik yeni dizin oluşturulmasını gerektirir; eski veritabanı otomatik silinmez. Motor bulunamazsa yalnızca **tek** eski dizin varsa belirtilerek aranabilir; birden fazla eski dizin varsa seçim yapılmaz. Her yeni sayfanın kaydından önce PDF özeti ve OCR motoru yeniden doğrulanır; kayıttan önce değişiklik algılanırsa o sayfa kaydedilmez; işlem durur ve önceki dizin otomatik silinmez. Daha önce doğrulanıp kaydedilmiş sayfalar kalır; değiştirilmiş PDF ile eski dizin eşleşmez. PDF, motor ve SQLite kaydı ayrı kaynaklardır; doğrulama ile kayıt birlikte atomik olmadığından eşzamanlı veya kötü niyetli değişiklikleri kesin önlediği iddia edilmez. Her sayfada PDF ve motor/dil dosyalarının yeniden okunması özellikle büyük belgelerde ek süre ve iptal gecikmesi yaratabilir. Bu kontroller, yüklü metnin PDF açılmadan önceki dosyayla aynı olduğunu veya önbelleğin kötü niyetli değiştirilmediğini kesin kanıtlamaz. Başka bir uygulama örneği aynı PDF için dizinleme/silme yaparken işlem kilidi uygulanır.

En fazla 5.000 fiziksel sayfa, sayfa başına 100.000 ve dizin başına 20 milyon OCR karakteri saklanır; aşım raporlanır. Satır sonları boşluk sayılmayan Türkçe I/İ ayrımlı casefold alt dize araması yapılır; ilk 20 eşleşen sayfa ve sayfa başına ilk beş çevre örneği gösterilir. OCR, rakamları ve tablo ilişkilerini bozabilir; sonuç yokluğu belge içeriğinin yokluğunu kanıtlamaz. **Bu dizin normal soru-cevap aramasına, BM25/FastEmbed indekslerine veya API bağlamına otomatik eklenmez.** Rapor alıntıları sohbet geçmişinde saklanabilir ve sonraki normal isteklerde geçmiş gönderilirse token tüketebilir. Bu komutlar çapraz PDF modunda çevrimiçine yönlendirilmez. OCR kurulum ve raster sınırları önceki bölümdekiyle aynıdır.

**Sınırlı gerçek deneme:** 192 sayfalık Bakanlık PDF'sinde işlem 23 sayfa değerlendirildikten sonra durduruldu: 21 sayfada OCR metni, iki sayfada metin üretilemedi, 169 sayfa işlenmemişti. `kadınların` için kaydedilmiş OCR'de fiziksel 22 ve 23. sayfalarda beşer aday bulundu. Devam edildiğinde önceki 23 sayfa korundu ve iki sayfa daha işlendi; fiziksel 24'te de bir aday bulundu, 167 sayfa hâlâ işlenmemişti. İlk aşama test ortamında yaklaşık 53 saniye, ikinci aşama 5 saniye, kayıtlı metindeki arama yaklaşık 0,08 saniye sürdü; bunlar kullanıcının bilgisayarı için tahmin değildir. Ayrıca 14 sayfalık APA PDF'sinde tam dizin oluşturma/arama/silme ve kullanıcının 61 sayfalık PDF'sinde durdurma arayüzden test edildi. Sayılar OCR adaylarıdır, doğruluk ölçümü değildir. Gerçek PDF'ler ZIP'e eklenmez. Bağımsız sınırlı deneme: `python tests/benchmark_ocr_index.py /yol/belge.pdf 10 sözcük`; geçici OCR dizini program bitince silinir.


### Seçili fiziksel sayfalarda OCR dizini oluşturma

Örneğin **`OCR dizini oluştur: 22-24`** veya **`OCR dizini oluştur: 22`** yazın. Bir işlemde yalnız belirtilen **1–3 ardışık fiziksel sayfa** kapsanır; belge veya dizin yoksa yeni dizin oluşturulabilir. Seçili sayfalardan yalnız önceden işlenmemiş olanlarda yeni Tesseract OCR çalıştırılır. Aralık dışındaki işlenmemiş sayfalar OCR için seçilmez. Mevcut metinli, boş veya hatalı sayfa kayıtları tekrar işlenmeden korunur. Rapor her seçili sayfanın son durumunu, önceden kayıtlı olup olmadığını, kısaltılmış kaydı, bu işlemdeki OCR deneme sayısını ve belge genelindeki kapsam sayılarını ayrı gösterir. Kayıtlı metin doğru veya tam olmak zorunda değildir.

Boş veya hatalı seçili sayfaları yeniden denemek için önce örneğin `OCR dizini hatalarını sıfırla: 22-24`, sonra `OCR dizini oluştur: 22-24` yazın. Sıfırlama yalnız boş/hatalı kayıtları etkiler; zaten metinli bir sayfa, kaydı kısaltılmış olsa bile yeniden OCR edilmez. Farklı bir OCR denemesi incelemek için sayfa bazlı `OCR karşılaştır: 22` kullanılabilir; bu karşılaştırma dizini güncellemez. Aralıksız **`OCR dizini oluştur`** ise önceki gibi tüm belgeyi fiziksel sırayla işler, başka işlenmemiş sayfalara da devam eder.

Yeni OCR açıkça bu komutla başlatılır; **çevrimiçi istek yapılmaz**. Tesseract ve Türkçe/İngilizce dil verileri gerekir. OCR metni şifrelenmeden `cache/ocr_indexes` altında saklanır; özel bilgi içerebilir. İstek başına en fazla üç sayfa sınırı, dizinin belge başına 5.000 sayfa, sayfa başına 100.000 ve toplam 20 milyon OCR karakteri sınırlarını kaldırmaz. Başka bir dizin işlemi sürüyorsa kilit uygulanır. OCR motorunun sürümü veya dil verisi değişmişse farklı dizin kullanılır; eski dizin otomatik karıştırılmaz.

İşlem arka planda çalışır; durdurma istenirse başlamak üzere olan sayfa atlanır, çalışmakta olan Tesseract sayfası bitene kadar beklenir ve son sonucu kaydedilmez. Tesseract subprocess sınırı 60 saniyedir, ancak PDF rasterlaştırma bu sınıra dahil değildir. Sayfalar tek tek kaydedildiğinden önceden biten sayfalar normal iptalde korunur. **PDF veya motor değişikliği sayfa kaydından önce algılanırsa** o sayfa kaydedilmez ve önceki dizin otomatik silinmez. Her yeni sayfa kaydından önce ve işlem sonunda PDF ve motor kimliği yeniden kontrol edilir. Kaydetme sırasında iptal geç kalabilir; kaydetme sonucu doğrulanamazsa uygulama durumun belirsiz olduğunu bildirir ve `OCR dizin haritası` ile kontrol istenir. Kimlik kontrolleri ile SQLite kaydı birlikte atomik değildir; her eşzamanlı değişikliğin yakalanması garanti edilemez. PDF dosyası ve yüklenmiş metin otomatik değiştirilmez; kimlik denetimi kötü niyetli önbellek veya uygulamanın açılışından önce gerçekleşen dosya değişikliğine karşı kesin güvence değildir. Çapraz PDF modunda çalışmaz. Durum raporundaki sayfa numaraları sohbet geçmişinde kalabilir.

**Yeni güvenlik denemesi:** Bakanlık, kullanıcı ve APA PDF'lerinin her birinde önce bir sayfa gerçek Tesseract ile geçici dizine kaydedildi; sonraki sayfada yine gerçek OCR çalıştırılırken motor kimliği değişikliği testte benzetildi. Arayüz hatayı bildirdi; önceki OCR kaydı ve PDF/yüklü metin değişmedi, sonraki sayfa işlenmemiş kaldı. Ağ engellendi. Bu, gerçek motor dosyasının değiştirilmesi veya görsel OCR doğruluğunun testi değildir.

**Gerçek OCR denemesi:** Bakanlık PDF'sinde fiziksel 22, kullanıcı PDF'sinde fiziksel 60 ve APA PDF'sinde fiziksel 3, geçici ve başlangıçta boş dizinlere gerçek Tesseract ile **yalnız seçili sayfa** olarak arayüzden işlendi. Her denemede bir OCR çağrısı ve bir metinli kayıt, diğer sayfalarda işlenmemiş durum doğrulandı; gerçek ağ engellendi ve PDF/yüklü metin karmaları değişmedi. Ayrı komut satırı denemelerinde bu ortamda sırasıyla yaklaşık 2,69, 3,17 ve 1,92 saniye ölçüldü; bunlar kullanıcının donanımı için tahmin veya OCR doğruluk ölçüsü değildir. Geçici dizinler normal çıkışta silindi; depolama kalıntılarının silinmesi garanti edilmez. PDF ve OCR önbelleği ZIP'e eklenmez. Tekrarlama (gerçek OCR, geçici dizin): `python tests/benchmark_ocr_index_build_range.py /yol/belge.pdf 22 24`.


### Kayıtlı OCR sayfa haritası

`OCR dizin haritası` tüm belgenin fiziksel sayfa durumlarını, örneğin `OCR dizin haritası: 1-50` ise belirtilen **en fazla 50 ardışık fiziksel sayfanın** durumunu gösterir. Tek sayfa için `OCR dizin haritası: 22` yazılabilir. Rapor sayfa numaralarını dört ayrı grupta sayar ve ardışık aralıklarla listeler: **OCR metni kayıtlı**, **OCR metin üretmemiş**, **OCR hatalı/atlanan**, **dizinde henüz işlenmemiş**. Önceden kısaltılmış OCR kayıtları ayrıca gösterilir; bunlar metni kayıtlı grubunun alt kümesidir, dört gruba eklenmez. Bunlar basılı sayfa veya PDF etiketi değil, fiziksel sayfa numaralarıdır.

Her grupta en fazla 30 ayrı ardışık aralık gösterilir; aşılırsa gösterilmeyen aralık ve sayfa sayıları belirtilir. Belirli bir en fazla 50 sayfalık aralık istendiğinde listedeki sayfaların tamamı gösterilebilir. Dizin hiç yoksa bütün sayfalar işlenmemiş varsayılmaz; önce `OCR dizini oluştur` önerilir. Motor değişmişse yeni dizin gerekir. Motor doğrulanamıyorsa tek eski dizin varsa bu durum belirtilerek okunur; birden çok eski dizinden rastgele seçim yapılmaz. Hatalı kayıt veya PDF kimliği uyuşmazlığı sonuç üretilmesini engeller.

Harita kayıtlı durum üstverisini kullanır; **yeni OCR, PDF metni çıkarma veya çevrimiçi istek yapmaz**. Kaydın metni boş/geçersiz mi diye yerel doğrulama yapılır, fakat OCR içeriği veya hata ayrıntıları raporlanmaz. PDF ve dizin değiştirilmez. Arka planda çalışır ve durdurulabilir; PDF parmak izi, motor denetimi veya SQLite doğrulaması sürerken durma gecikebilir. PDF'nin sayfa sayısı ve SHA-256/istatistik kimliği kontrol edilir ve istek tamamlanmadan yeniden doğrulanır; bu kontroller kötü niyetle değiştirilmiş önbelleği ya da PDF yüklenmeden önceki değişiklikleri kesin saptama garantisi değildir. Çapraz PDF modunda çalışmaz. Sayfa durumları sohbet geçmişine kaydedilebilir; sonraki normal çevrimiçi istek geçmişi gönderirse bu durumlar da gönderilebilir.

**Kapsam ve doğruluk:** OCR metni kayıtlı olmak, sayfanın okunabilir, eksiksiz veya doğru olduğu anlamına gelmez. Boş/hatalı sayfa belge içeriğinin boş olduğu anlamına gelmez. OCR dizini önceden 100.000 karakter/sayfa, 20 milyon karakter ve 5.000 sayfa sınırlarıyla hazırlanır. `OCR dizin karşılaştır: 22` veya PDF görseli doğrulama için kullanılabilir. Boş/hatalı kayıtları yeniden denemeye hazırlamak için tüm belgeye `OCR dizini hatalarını sıfırla` veya seçili aralığa `OCR dizini hatalarını sıfırla: 2-13` uygulanabilir. Yeniden deneme otomatik başlamaz. Ardından seçili 1–3 sayfa için `OCR dizini oluştur: 2-3` veya tüm belge için `OCR dizini oluştur` kullanılabilir.

**Sınırlı gerçek deneme:** APA PDF'sinde fiziksel 1–14 kayıtlıydı. Bakanlık raporunda fiziksel 1, 3–12 ve 14–25 kayıtlı; 2 ve 13 boş OCR; 26–192 işlenmemişti. Kullanıcının PDF'sinde fiziksel 1–3 kayıtlı, 4–61 işlenmemişti. Üç belge arayüzde gerçek ağ ve yeni OCR engellenerek denendi; PDF, OCR veritabanı ve yüklenmiş metin karmaları değişmedi. Bunlar yalnız test anındaki önbelleklerin durumudur, OCR doğruluk ölçümü değildir. Belge ve önbellek ZIP'e eklenmez. Tekrarlama: `python tests/benchmark_ocr_index_map.py /yol/belge.pdf /uygulama/veri` veya `python tests/benchmark_ocr_index_map.py /yol/belge.pdf /uygulama/veri 1 50`.


### Seçili sayfalardaki OCR hata kayıtlarını sıfırlama

Önce `OCR dizin haritası` ile sayfa durumlarını inceleyin. Örneğin **`OCR dizini hatalarını sıfırla: 2-13`** yalnız fiziksel 2–13 aralığındaki, en fazla 50 sayfanın **boş veya hatalı/atlanan** OCR kayıtlarını sıfırlar; tek sayfa için `OCR dizini hatalarını sıfırla: 2` yazılabilir. Bu kayıtlar ve kaydedilmiş hata ayrıntıları yerel veritabanından silinir; ilgili sayfalar işlenmemiş olur. Başarılı/metni kayıtlı olarak işaretlenmiş sayfalar (kısaltılmış kayıtlar dahil), zaten işlenmemiş sayfalar ve aralık dışındaki bütün kayıtlar korunur. Raporda sıfırlanan boş ve hatalı sayfalar ile korunan ve zaten işlenmemiş sayfalar ayrı listelenir. PDF, yüklü PDF metni ve BM25/FastEmbed indeksleri değiştirilmez.

**Kapsam farkı:** Aralık yazılmadan verilen `OCR dizini hatalarını sıfırla` mevcut davranışını korur ve **belgenin tamamındaki** boş/hatalı kayıtları sıfırlar. Yeni aralıklı komut yalnız seçilen aralığı etkiler. Bu işlem **yeniden OCR başlatmaz ve API isteği yapmaz**. Sonrasında yalnız istenen en fazla üç sayfayı yeniden denemek için örneğin `OCR dizini oluştur: 2-3` yazabilirsiniz. Aralıksız `OCR dizini oluştur` ise belgeyi fiziksel sırayla sürdürür ve seçilen aralık dışındaki diğer işlenmemiş sayfaları da OCR ile okuyabilir.

Dizin/PDF ve motor kimlikleri doğrulanır; başka dizin işlemi varsa kilit nedeniyle sıfırlama yapılmaz. Motor doğrulanamıyorsa yalnız tek eski dizin varsa durum belirtilerek kullanılır; birden çok eski dizin arasında seçim yapılmaz. Değişiklikler tek SQLite işlemiyle kaydedilir; kayıttan önce iptal veya doğrulanmış hata durumunda işlem geri alınır. İptal, PDF/motor doğrulaması veya SQLite işlemi sürerken gecikebilir; **kaydetme başladıktan sonra** durdurma işlemi geri alamayabilir. Kaydetme/geri alma hatasında sonuç doğrulanamıyorsa uygulama bunu bildirir; `OCR dizin haritası` ile kontrol edin. PDF kimliği son kez kontrol edilse de dosya sistemi ile veritabanı birlikte atomik değildir ve kötü niyetli değişikliklere karşı kesin güvence yoktur. Çapraz PDF modunda çalışmaz.

Sıfırlama OCR veritabanını gerçekten değiştirir; hata detayları da kaldırılır. SQLite güvenli silme ayarı kullanılsa bile yedekler, günlükler veya depolama ortamındaki eski kopyaların güvenli biçimde yok edilmesi garanti edilmez. Rapor sayfa durumlarını sohbet geçmişine kaydedebilir; sonraki normal çevrimiçi istekte geçmiş gönderilirse bu durumlar da gönderilebilir.

**Sınırlı gerçek deneme:** Bakanlık, APA ve kullanıcının PDF'leri için orijinal OCR önbelleklerinin **geçici kopyaları** arayüzde denendi; gerçek ağ ve yeni OCR engellendi. Bakanlık kopyasında 1–2 aralığı sıfırlandığında fiziksel 2'deki boş kayıt işlenmemiş duruma geçti, 1 ve aralık dışındaki kayıtlar korundu. APA ve kullanıcı PDF kopyalarında 1–2 aralığında boş/hatalı kayıt yoktu ve sıfırlanan sayı sıfırdı. Orijinal veritabanı, PDF ve yüklü metin karmaları değişmedi. Test gerçek OCR yeniden denemesini veya OCR doğruluğunu ölçmez; belge ve önbellek ZIP'e eklenmez. Geçici kopya üzerinde ağsız tekrar: `python tests/benchmark_ocr_index_reset_range.py /yol/belge.pdf /uygulama/veri 1 2`. Bu deneme hassas OCR içeren geçici dosya oluşturur; normal çıkışta siler, ancak depolama kalıntılarının silinmesi garanti değildir.


### OCR dizininde soruya göre yerel kanıt adayları

Önce `OCR dizini oluştur`, sonra örneğin `OCR dizininde kanıt ara: Kadınların çalışması nasıl ele alınmış?` yazın. Kaydedilen **bütün kullanılabilir OCR sayfaları** fiziksel sayfa sınırları korunarak en fazla 900 karakterlik bitişik parçalara ayrılır. Türkçe I/İ dönüşümü ve etkin Zeyrek kökleriyle soru ve parçalar karşılaştırılır; sorgu terimlerinin belge sıklığı, parça uzunluğu ve terim sıklığı kullanılarak sözcüksel BM25 formülüyle sıralanır. Bu işlem normal PDF indeksiyle kullanılan bm25s nesnesini değiştirmez; sorguya özel ayrı, geçici bir BM25 hesaplamasıdır. FastEmbed veya spaCy devre dışı bırakılmaz, ancak bu komutta anlamsal arama için kullanılmaz. Zeyrek henüz hazır değilse bekleyip yeniden deneyin; sessizce çevrimiçine geçilmez. Uygulamanın kökleyicisi tekil analiz hatalarında mevcut ek-soyma yedeğini kullanabilir.

Soru tek satırda en fazla 500 karakter ve 32 farklı aranabilir kök içerebilir. Sözcüğü 128 karakteri aşanlar ve parça sınırında bölünen uzun sözcük parçaları analiz dışında kalır ve raporlanır. Arama 10 adaya kadar, sayfa başına en fazla iki bitişik OCR parçası gösterir. Sıralama yalnız sözcükseldir: aynı kök farklı anlamlara gelebilir, soru kökünü içeren içindekiler veya şekil listesi üst sıraya çıkabilir, OCR harf/rakamları bozabilir. Hiçbir aday cevap veya doğrulanmış ilişki değildir; tablo hücreleri ve parçaların baş/sonundaki cümleler kesilmiş olabilir. Metni sayfa görseliyle doğrulayın. İşlenmeyen, boş, hatalı veya kısaltılmış sayfalar ve eşleşen parça sayısı ayrıca raporlanır; sonuç yokluğu, bilgi yokluğu değildir.

Komut **API isteği veya yeni OCR yapmaz**; sorgu için geçici hesaplama dışında dizini değiştirmez ve normal soru-cevap, BM25/FastEmbed veya API bağlamına otomatik eklemez. Rapor ve alıntılar sohbet geçmişinde saklanabilir; daha sonra geçmiş sağlayıcıya gönderilirse bu içerik de gönderilebilir. Arayüzde gönder düğmesi durdurma düğmesine dönüşür; durdurulursa kısmi sıralama gösterilmez. Büyük veya OCR hataları nedeniyle çok sayıda farklı sözcük içeren belgelerde kök analizi uzun sürebilir; kaynak dosya veya motor parmak izi kontrolünün tamamlanması da durdurmayı geciktirebilir. Çapraz PDF modunda çalışmaz.

**Sınırlı gerçek denemeler:** Bakanlık raporunda 192 sayfanın 25'i değerlendirilmiş dizinde (23 OCR metni, iki boş; 167 henüz işlenmemiş) `Kadınların çalışmasıyla ilgili görüşler nelerdir?` için fiziksel 22. sayfa ilk 10 aday arasındaydı. Farklı bir işgücü sorusunda fiziksel 10'daki şekil listesi en üst aday oldu; bu, gerçek bilgiyi bulduğunu göstermez. Yaklaşık 3 saniyelik sorgu süreleri yalnız bu test ortamındaki kısmi dizin içindir; dizin oluşturma ve ilk Zeyrek yükleme dahil değildir. Kullanıcı PDF'sinde üç OCR sayfası ile `kitap` sorgusunun adayları fiziksel 1 ve 3'tendi; 58 sayfa işlenmemişti. Her iki PDF'de arayüzde sıfır API çağrısı, fiziksel kaynaklar ve değişmeyen PDF/yüklü metin kontrol edildi. Bunlar doğruluk veya kullanıcı donanımı hız ölçümü değildir. Metni ekrana yazdırmayan tekrar deneyi: `python tests/benchmark_ocr_rank.py /yol/belge.pdf /uygulama/veri "soru"`; önceden oluşturulmuş yerel OCR dizini ve yerleşik Zeyrek gerektirir.

### OCR dizinine dayalı tek istekli soru-cevap (isteğe bağlı)

1. PDF açıkken `OCR dizini oluştur` komutuyla istediğiniz kadar sayfanın yerel OCR dizinini hazırlayın. `OCR dizin durumu` ile eksikleri kontrol edin.
2. Çevrimiçi sağlayıcı ve anahtar seçiliyken örneğin **`OCR dizinine sor: Kadınların çalışması nasıl ele alınmış?`** yazın.

Bu açık komut, önce kayıtlı OCR metni olan **bütün sayfaları yerelde** Zeyrek ve sözcüksel BM25 ile tarar; en fazla 10 aday arasından bütçeye sığan bütün parçaları seçer. Seçimde önce farklı fiziksel sayfalara öncelik verilir; ardından seçilen parçalar fiziksel sayfa/sıra düzeninde sunulur. Anlamsal eşdeğerlik, en iyi parçaların bulunması veya cevap doğruluğu garanti edilmez. Seçilen OCR parçaları bütçeyi aşarsa bütçe için parça kesilmez; sığmayan parçalar gönderilmez. Güvenlik sınırlayıcılarına benzeyen bazı metin işaretleri gönderim öncesi dönüştürülür. Model yalnız gönderilen bu parçaları görür, kaydedilmiş dizinin veya PDF'nin tamamını görmez. Önceki sohbet, ham PDF dosyası ve yüklü normal metin bu isteğe eklenmez. **Soru, PDF adı, seçilmiş OCR parçaları, uygulama sistem talimatları ve varsa kullanıcı PDF talimatı seçili sağlayıcıya gönderilir.** Bunlar hassas bilgiler içerebilir; sağlayıcının veri politikası geçerlidir. Soru ve yanıt sohbet geçmişinde saklanabilir; daha sonraki normal istek geçmişi gönderirse bu içerik de gönderilebilir. Bu işlem normal soru-cevap indeksini veya bağlamını değiştirmez.

En fazla **bir üretken HTTP isteği** yapılır; otomatik tekrar, yönlendirme veya başka modele geçiş yapılmaz. Aday yoksa, OCR dizini/Zeyrek yoksa, sınırlar doğrulanamıyorsa, PDF değişmişse ya da hiçbir parça güvenli bütçeye sığmıyorsa çevrimiçi istek yapılmaz. Soru tek satırda en fazla 500 karakterdir. Soru açık fiziksel sayfa hedefi veya basılı sayfa/PDF etiketi içerirse bu komut yanlış sayfadan yanıt vermemek için durur; kayıtlı bir–üç fiziksel sayfa için `OCR dizininden sor: 22-24 | sorunuz`, tek sayfayı yeniden OCR ile okumak için `OCR sor: 22 | sorunuz` kullanılabilir. İstekten önceki yerel işlem durdurulabilir. Ağ isteği başladıktan sonra hemen iptal garantisi yoktur; durdurma istendiğinde istek tamamlanmış ve ücret/kota oluşmuş olabilir, yanıt gösterilmez.

Bütçe, bu akışta en fazla 8.192 birimlik muhafazakâr bir UTF-8 bayt/token yaklaşımı, 1.024 çıktı tokenı ve ek 512 güvenlik payıyla belirlenir; OCR bağlamı ayrıca en fazla 5.000 UTF-8 bayttır. Groq için mevcut model/hız limiti tahmini de uygulanır. Gerçek sağlayıcı tokenizer'ı ve hesap limitleri farklı olabileceğinden bu yaklaşım limitin kesin aşılmayacağı veya belirli bir maliyet garantisi değildir. Sağlayıcı giriş/çıkış token sayısını bildirirse gösterilir; bildirmezse gerçek maliyet doğrulanamaz.

Yanıttaki kapsam notunda fiziksel toplam, OCR metni taranan, boş, hatalı, işlenmeyen ve kısaltılan sayfalar; eşleşen ve gönderilen parça sayıları ile gönderilen fiziksel sayfalar yer alır. Modelin kaynak listesi **yalnız gerçekten gönderilmiş sayfalara** göre filtrelenir; OCR metnindeki sahte sayfa etiketleri bu kontrolü genişletmez. Ancak yanıt gövdesindeki yanlış atıflar filtrelenmez; kaynak listesinde bir sayfanın bulunması da iddianın o sayfa tarafından desteklendiğini kanıtlamaz. OCR rakam, cümle sırası, formül ve tablo hücrelerini bozabilir; kullanıcı PDF görselini kontrol etmelidir. Kullanılmış PDF dosyasının SHA-256/istatistik bilgisi istek öncesi tekrar kontrol edilir; bu, uygulamada daha önce yüklenen metnin dosyayla aynı olduğunu veya önbelleğin kötü niyetle değiştirilmediğini kesin kanıtlamaz.

**Sınırlı gerçek denemeler:** Bakanlık raporunun kısmi OCR dizininde 23 metinli, 2 boş ve 167 işlenmeyen sayfa vardı. Kadınların çalışmasına ilişkin sorguda gerçek Zeyrek/OCR sıralaması yapıldı; fiziksel 17, 19, 21 ve 22. sayfalardan dört seçilmiş parça **gerçek servis yerine sahte sağlayıcıya** bir kez verildi ve gönderilmeyen sayfa numarası kaynak listesinden çıkarıldı. Kullanıcının 61 sayfalık PDF'sinin üç sayfalık OCR dizininde `kitap` sorgusuyla aynı arayüz yolu denendi; 58 sayfa işlenmemişti. Her iki denemede PDF ve yüklü metin değişmedi. Bu test, gerçek sağlayıcı yanıtının doğruluğunu, maliyetini veya Docker/AppImage çalışmasını kanıtlamaz. Gerçek belge dosyaları ve OCR önbelleği pakete eklenmez. Tekrar deneyi: `python tests/benchmark_ocr_index_question.py /yol/belge.pdf /uygulama/veri "soru"`; sahte sağlayıcı kullanır, ağ bağlantısını engeller ve OCR alıntısı yazdırmaz.


### Seçilmiş fiziksel sayfaların kayıtlı OCR metnine soru sorma

Önce `OCR dizini oluştur` ile gerekli sayfaları kaydedin. Sonra örneğin **`OCR dizininden sor: 22-24 | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?`** veya **`OCR dizininden sor: 22 | Bu sayfada ne yazıyor?`** yazın. Sayılar PDF içindeki basılı numara veya PDF etiketi değil, **fiziksel sayfa sırasıdır**. Tek sayfa veya ardışık en fazla üç sayfa seçilir; soru tek satırda en fazla 500 karakterdir. Herhangi bir seçili sayfa henüz işlenmemişse, boşsa veya hatalıysa işlem durur: başka sayfayla ikame, yeni OCR veya çevrimiçi istek yapılmaz. Dizinin kimliği/motoru doğrulanamazsa, PDF değişmişse ya da güvenli bütçeye her sayfadan kullanılabilir parça sığmıyorsa da istek yapılmaz. Eksikleri `OCR dizin durumu` ile inceleyip dizin oluşturmayı sürdürebilirsiniz; boş/hatalı kayıtları yeniden denemek için önce `OCR dizini hatalarını sıfırla` kullanılır.

**Yerel parça seçimi:** Seçili kayıtların tamamı güvenli bütçeye sığıyorsa metinleri bütün olarak kullanılır; sıralama yapılmaz. Sığmıyorsa ve Zeyrek hazırsa, seçili sayfaların kayıtlı metinleri en fazla 900 karakterlik ardışık parçalarda soru kökleriyle yerel olarak karşılaştırılır; sorguya özgü sözcüksel BM25 ile her sayfadan en yüksek puanlı eşleşen parça belirlenir. O parçadaki ilk eşleşmenin çevresinden bütçeye sığan **tek bitişik pencere** alınır. Puanlamadaki 900 karakterlik parçanın tamamı pencereye sığmayabilir. Eşleşme olmayan sayfa için başlangıç kullanılır. Soru yalnız genel soru kalıbından oluşuyorsa, Zeyrek hazır değilse veya yerel sıralama tamamlanamıyorsa da başlangıç kullanılır; bu durum bildirilir. Aşırı uzun sorgu sözcükleri ve 32'den fazla farklı sorgu kökü de başlangıç yedeğine yol açar. Parça sınırında bölünen ve 128 karakterden uzun sözcükler analiz dışı kalabilir; sayıları raporlanır. Zeyrek'in mevcut tekil analiz yedekleri geçerlidir; FastEmbed ve spaCy kısıtlanmaz, ancak bu yerel sözcüksel seçimde kullanılmaz.

Soru açıkça sayfanın veya paragrafın **başını** ya da **sonunu** soruyorsa, tanınan ifadelerde ilgili uç tercih edilir. Açıkça hem başı hem sonu sorulan uzun bir seçim isteğe bütünüyle sığmıyorsa istek yapılmaz ve soru daraltılması istenir. Sayfa sonu sorulduğunda seçili OCR dizin kayıtlarından biri önceden kısaltılmışsa gerçek son kayıtlı olmayabileceğinden istek yapılmaz. Bu kurallar dilin bütün biçimlerini anlayamaz. Açık kapsam çelişkileri (başka fiziksel sayfalar veya tüm belge gibi) de ihtiyatlı kurallarla reddedilir; örtük ya da farklı biçimde ifade edilmiş kapsam ihtiyaçları kaçabilir veya belirsiz ifadeler gereğinden fazla reddedilebilir. Soruyu açık seçili sayfalarla sınırlayın.

Seçilen sayfalara eşit UTF-8 bayt kotası uygulanır; kısa sayfa kotasını doldurmazsa ortak kota yükseltilebilir. Sayfa başlıklarıyla birlikte OCR bağlamı en fazla 5.000 bayt; istem, soru, 1.024 çıktı tokenı ve 512 güvenlik payı için genel üst sınır 8.192 birimlik muhafazakâr bayt/token yaklaşımıdır (Groq için ek tahmin uygulanır). Bu, gerçek sağlayıcı sınırı veya fiyatı garanti etmez. Her sayfa için gönderilen/kayıtlı karakter sayısı, başlangıç seçimi veya parçanın sıfır tabanlı ve sonu hariç karakter aralığı, önceden kısaltılmış dizin kaydı ve seçim yöntemi raporlanır. Bazı özel sınırlayıcılar güvenlik amacıyla dönüştürülebilir.

**Önemli sınırlamalar:** Sözcük eşleşmesi anlamsal uygunluk veya en iyi parçanın seçildiği anlamına gelmez; kök belirsizliği, genel sözcükler, OCR hataları ve bitişik olmayan bilgiler sonucu yanıltabilir. Sayfanın gönderilmeyen başı veya sonu, başka bir parçası, tablo hücreleri ya da cümle devamı cevabı değiştirebilir. Bir sayfada eşleşme bulunmaması bilginin orada bulunmadığını kanıtlamaz. OCR'nin tamamı gönderilse bile dizin kaydı daha önce kısaltılmış veya OCR hatalı olabilir. Yanıtın kaynak listesi yalnız gönderilen sayfalarla filtrelenir; yanıt gövdesindeki atıflar ve iddialar doğrulanmaz. PDF görselinden kontrol edin.

**Gizlilik ve maliyet:** Soru, PDF adı, seçilen sayfaların OCR metni veya parçaları, sistem talimatı ve varsa özel kullanıcı talimatı seçili sağlayıcıya gider. PDF dosyası, diğer sayfalar, yüklü normal PDF metni ve önceki sohbet bu isteğe eklenmez. Soru ve yanıt sohbet geçmişine yazılabilir; sonraki normal istek bu geçmişi gönderebilir. En fazla bir üretken istek yapılır; yönlendirme veya otomatik tekrar yoktur. Sağlayıcı kullanım sayısını bildirirse gösterilir, yoksa gerçek maliyet bilinmez. Yerel tarama arka planda çalışır ve gönderimden önce iptal yapılabilir; başlamış ağ isteği hemen durdurulamayabilir ve ücret/kota oluşabilir. Çapraz PDF modunda kullanılmaz. OCR önbelleği paylaşımlı kilit altında belleğe alınır, ağdan önce kilit bırakılır ve PDF kimliği yeniden kontrol edilir; bu kontroller kötü niyetli önbellek değişikliğine veya modelin doğruluğuna kesin güvence değildir.

**Sınırlı gerçek deneme:** APA, Bakanlık ve kullanıcının PDF'sinde kayıtlı OCR ile Tk arayüzünde **sahte sağlayıcı** kullanıldı; gerçek ağa ve yeni OCR'a izin verilmedi. Bakanlık 22–24'te kadınların istihdamı sorusunda 22. sayfadaki başlangıç yerine 325–2018 karakter aralığı seçildi; soru köklerinden seçilen parçada görülen farklı kök sayısı başlangıca göre 3'ten 4'e çıktı (beş sorgu kökü). Kullanıcı PDF 1–3'te `kitap` sorgusunda fiziksel 3. sayfada başlangıçta eşleşmeyen kök seçilmiş pencerede görüldü; 2. sayfada eşleşme bulunmadığından başlangıç kullanıldı. APA 1–3'te `table data` sorgusunda farklı pencere seçildi ancak basit soru kökü kapsam sayımı başlangıçla aynı kaldı. **Bu küçük, sorguya bağlı sözcüksel sayımlar yanıt doğruluğunu, anlamsal uygunluğu veya genel iyileşmeyi kanıtlamaz.** PDF ve yüklü metin değişmedi; gerçek sağlayıcı, maliyet ve Docker/AppImage ölçülmedi. Dosya ve önbellek ZIP'e eklenmez. Başlangıç ile yerel seçimi sahte sağlayıcıyla ayrı ayrı, ağsız ve alıntı yazdırmadan karşılaştırmak için: `python tests/benchmark_ocr_page_windows.py /yol/belge.pdf /uygulama/veri 22 24 "soru"`.


### Seçili OCR soru bağlamını çevrimdışı önizleme

Örneğin **`OCR dizininden önizle: 22-24 | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?`** yazın. Komut, `OCR dizininden sor` ile aynı fiziksel sayfa ve soru kurallarını, seçili sağlayıcı/model bütçesini, PDF özel talimatını ve mevcut OCR parça seçimini kullanır. En fazla üç ardışık sayfa seçilir. Her sayfanın seçilen/kayıtlı ham OCR karakter sayısı, sıfır tabanlı ve sonu hariç karakter aralığı, kısaltılmış kayıtlar ve seçim yöntemi gösterilir. Bir seçili kayıt eksik, boş veya hatalıysa başka sayfa ikame edilmez ve önizleme üretilmez.

Görüntülenen kod bloğu, soru isteği için hazırlanan **OCR bağlamını** ve uygulamanın eklediği sayfa/kapsam etiketlerini gösterir; satır başındaki `│ ` yalnız gösterim önekidir. OCR içindeki talimatlar veya sayfa etiketleri güvenilir kaynak değildir. Güvenlik sınırlayıcıları aynı soru akışındaki gibi dönüştürülür. Görsel açıklık için kontrol/biçim karakterleri ve özel satır ayırıcıları `[U+…]` olarak gösterilir; bu görünüm dönüşümü gerçek istekteki karakterlerin aynı şekilde değiştirileceği anlamına gelmez. OCR hatalarını ve tabloları PDF görselinden doğrulayın.

**Bu bir tam istem dökümü veya gönderim onayı değildir.** Gerçek soru isteği ayrıca soruyu, PDF adını, sistem talimatını ve varsa özel kullanıcı talimatını sağlayıcıya gönderir; bu alanların tam içeriği önizlemede gösterilmez. PDF dosyası ve önceki sohbet bu özel soru isteğine eklenmez. Önizleme kayıtlı OCR içerir ve sohbet geçmişine kaydedilebilir; sonraki **normal** istek geçmişi gönderirse bu alıntılar da sağlayıcıya gidebilir. Bu nedenle gizli OCR içeriğini önizlemeden önce bu sınırı dikkate alın.

Önizleme API anahtarı, yeni OCR veya üretken servis isteği gerektirmez; hiçbir şey otomatik gönderilmez. İsterseniz aynı soruyla ayrıca `OCR dizininden sor: 22-24 | ...` yazabilirsiniz; bu komut daha önce seçildiği gibi en fazla bir çevrimiçi istek yapar. **Sonraki istek önizlemeyi yeniden kullanmaz, seçimi yeniden hesaplar:** PDF/dizin, soru, model, sağlayıcı, özel talimat veya Zeyrek durumu değişirse farklı içerik gönderilebilir. Groq için tokenleştirici henüz yüklü değilse önizleme onu indirmez/yüklemez, çevrimdışı yaklaşık bütçeyi kullanır; gerçek istekte tokenleştirici durumu değişirse seçim de değişebilir. Önizleme sırasında arayüzdeki token tahmini güncellenmez. Bu nedenle önizleme daha sonra gönderilecek içeriğin değişmezliğini veya yanıtın doğruluğunu garanti etmez.

### Doğrulanmış sorunun tam istek gövdesini çevrimdışı önizleme

**`OCR dizininden istemi önizle: 22-24 | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?`** komutu, önceki yalnız-OCR önizlemesinden farklı olarak, doğrulanmış soru için planlanan **tüm JSON gövdesini** gösterir: model, rol ve mesajlar, tam sistem istemi, PDF adı, seçilen OCR metni, varsa özel kullanıcı talimatı, soru ve sağlayıcıya özgü istek seçenekleri. Yeni OCR, sağlayıcı isteği veya Groq tokenleştiricisi indirmesi yapılmaz; anahtar gerekmez. En fazla üç fiziksel sayfa ve önceki kapsam kontrolleri geçerlidir. Kaynak sayfa/karakter kapsamı sistem isteminin OCR etiketlerinde, ayrıca daha okunaklı sayım ve seçim bilgileri `OCR dizininden önizle` çıktısında görülebilir.

Kod bloğunun her satırındaki `│ ` yalnız gösterim önekidir. Görünümde JSON kaçışları (`\n`, `\t`, `\u…`) kullanılır; bunlar gönderilecek karakterleri değiştirmez. Gösterim, HTTP üzerindeki birebir bayt dizisi değil, **JSON alanları ve değerleridir**. API anahtarı, HTTP başlıkları ve taşıma ayrıntıları gösterilmez; gönderim sırasında sağlayıcıya yetkilendirme başlığı eklenir. PDF dosyası ve önceki sohbet bu özel isteğin gövdesine eklenmez. OCR içindeki sahte talimatlar ve etiketler güvenilir değildir.

Bu görünüm **hassas sistem talimatlarını, soru ve OCR'ı** açığa çıkarabilir; sohbet geçmişine kaydedilebilir ve sonraki normal sohbette sağlayıcıya gidebilir. Uygulama, gösterilen gövdeyi daha sonra otomatik göndermez. Aynı soru/ayarlar korunarak görüntüdeki parmak izi `OCR dizininden doğrula` ile kullanılırsa, yeniden planlama ve HTTP adaptörünün hazırladığı JSON değerleri gönderim öncesinde kontrol edilir; farklıysa istek yapılmaz. Sıradan `OCR dizininden sor` bu kontrolü yapmaz ve özellikle Groq'ta hazırlama sırasında içerik değişebilir.

Parmak izi artık JSON gövdesinin **bütün alanlarını ve değerlerini** de kapsayan v2 biçimindedir. Bu güncellemeden önce alınmış v1 parmak izleri eşleşmez; yeniden önizleme alın. Parmak izi API anahtarını kapsamaz ve bir imza veya içerik doğruluğu kanıtı değildir. Gösterim ile gönderim arasında PDF/dizin, ayarlar, soru, seçici veya bütçe değişirse doğrulama durabilir. Başlamış ağ isteğinin iptali/ücret oluşmaması garanti edilmez.

**Sınırlı gerçek deneme:** Bakanlık 22–24, kullanıcının PDF’i 1–3 ve APA 1–3 OCR kayıtlarıyla üç farklı sağlayıcı adaptörü Tk arayüzünde denendi. Gerçek ağ ve yeni OCR engelliyken yanlış soruda sıfır istek, eşleşen planda her belge için bir sahte istek ve önizlenen tüm JSON değerleriyle eşitlik görüldü; PDF, yüklü metin ve OCR veritabanı karmaları değişmedi. Gerçek sağlayıcı yanıtı veya ücret ölçülmedi.

Ağsız ve yeni OCR yapmadan kendi kayıtlarınızla tüm gövde değerlerini sahte HTTP adaptörüne karşı karşılaştırmak için: `python tests/benchmark_ocr_index_payload_preview.py /yol/belge.pdf /uygulama/veri 22 24 "soru" groq` (son argüman `groq`, `ollama` veya `cohere`). Deneme OCR içeriğini veya soruyu yazdırmaz.

### İsteğe bağlı plan parmak iziyle doğrulanmış soru

1. Önce `OCR dizininden önizle: 22-24 | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?` veya `OCR dizininden istemi önizle: 22-24 | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?` yazın ve **Plan parmak izi (SHA-256)** yanındaki 64 onaltılık karakteri kopyalayın.
2. Aynı seçili sağlayıcı, model, sayfalar ve soruyla `OCR dizininden doğrula: 22-24 | BURAYA_64_KARAKTERLİ_PARMAK_İZİ | Bu sayfalarda kadınların istihdamı nasıl ele alınıyor?` yazın. Yer tutucuyu kopyaladığınız gerçek parmak iziyle değiştirin. Bir sayfa için `22` kullanılabilir. Komut API anahtarı gerektirir ve eşleşirse **en fazla bir** üretken HTTP isteği yapar; otomatik tekrar, yeniden OCR veya yedek sağlayıcı yoktur.

Önizleme ve doğrulama planı yeniden hesaplar. Sürümlü parmak izi seçilen sağlayıcıyı, tüm planlanan JSON alanlarını ve değerlerini (model, soru, sistem istemi, OCR bağlamı, PDF adı, özel talimat ve istek seçenekleri dahil), PDF içeriğinin SHA-256 kimliğini, seçilen fiziksel sayfaları, kayıt/karakter aralıklarını ve yerel istek bütçesini kapsar; **API anahtarını içermez**. Anahtar değişimi bu doğrulamanın amacı değildir. Plan uyuşmazsa veya kayıtlar kullanılamıyorsa çevrimiçi istek yapılmaz; yeni bir önizleme alın. Doğrulanmış yol, hazırlanmış HTTP JSON içeriğini de gönderimden hemen önce planlanan istekle karşılaştırır ve Groq bütçesi sonradan değişir veya istek metni değişirse göndermeden durur. Zamanlama nedeniyle ağ isteği başladıktan sonra anında iptal veya ücret oluşmaması garanti edilemez.

Groq'ta doğrulanmış işlem, önizleme gibi yalnız zaten yüklü tokenleştiriciyi veya çevrimdışı tahmini kullanır; tokenleştirici indirmesi başlatmaz. İki işlem arasında tokenleştirici ya da yerel bütçe değişip planı etkilerse eşleşme başarısız olabilir. Tahmin gerçek sağlayıcı token sayımı veya hesap limitleriyle birebir aynı olmayabilir; sunucu isteği reddedebilir. İstemle aynı içeriğin hazırlanmasını kontrol etmek, modelin, OCR'ın veya yanıtın doğruluğunu ya da seçimin yeterli kapsamda olduğunu kanıtlamaz; bu, imza, kimlik doğrulaması veya yetkilendirme de değildir. PDF'nin disk üzerinde sonraki değişimlerine karşı kilit veya sunucuda içeriğin nasıl işlendiğinin garantisi verilmez.

**Doğrulama denemesi:** Bakanlık 22–24 (Groq), kullanıcı PDF 1–3 (Ollama) ve APA 1–3 (Cohere) gerçek yerel kayıtlarıyla arayüzde önizleme yapıldı. Gerçek ağ/yeni OCR engelliyken değişmiş soruda sıfır istek; doğru parmak izi ve soruda her belge için HTTP adaptöründen bir sahte istek ve aynı OCR bağlamı gözlendi. Bu, gerçek sağlayıcı veya model yanıtı testi değildir.

Parmak izi gizli anahtar içermeyen bir özettir; gizli içeriğin kendisi değildir, fakat tekrar eden planların ilişkilendirilmesine veya kolay tahmin edilen içeriklerin denenmesine yardımcı olabilir. Parmak izi ve önizlenen OCR sohbet geçmişinde saklanabilir ve sonraki normal sohbete dahil olabilir; gizli belgelerde buna dikkat edin. Normal `OCR dizininden sor` komutu değişmemiştir ve parmak izi/onay şartı olmadan çalışır.

Önizleme arka planda çalışır ve durdurulabilir; PDF parmak izi veya yerel tarama nedeniyle iptal gecikebilir. Çapraz PDF modunda çalışmaz. Seçim Zeyrek+sözcüksel BM25 veya belirtilen başlangıç yedeği kullanır; en ilgili parçanın bulunduğunu ya da çıkarılmayan metnin önemsiz olduğunu kanıtlamaz.

**Sınırlı gerçek deneme:** Bakanlık 22–24, kullanıcı PDF 1–3 ve APA 1–3 kayıtlı OCR sayfaları arayüzde önizlendi; gerçek ağ ve yeni OCR engellendi. Ardından aynı soru ve ayarlarla gerçek servis yerine birer sahte sağlayıcı çağrısı yapıldı; bu üç denemede görüntülenen bağlam ile sahte istekteki OCR bağlamı eşleşti. PDF, yüklü metin ve OCR veritabanı karmaları değişmedi. Bu sonuç başka bir zamanda veya farklı ayarlarda aynı içeriğin gönderileceğinin, model doğruluğunun veya gerçek maliyetin kanıtı değildir. Belgeler/önbellek ZIP'e eklenmez. OCR alıntısı yazdırmayan ağsız tekrar: `python tests/benchmark_ocr_index_pages_preview.py /yol/belge.pdf /uygulama/veri 22 24 "soru"`; karşılaştırma için bir sahte çağrı yapar.


### İncelenebilecek OCR sayfası adayları

**`PDF OCR adayları`** tüm fiziksel sayfaları; **`PDF OCR adayları: 1-50`** ise belirtilen en fazla 50 ardışık fiziksel sayfayı inceler. Tek sayfa için `PDF OCR adayları: 22` yazabilirsiniz. Tam okunmuş, boş veya 1–50 boşluk dışı karakterli PDF metnine sahip ve **mevcut OCR dizininde işlenmemiş** durumdaki sayfaları sayar; önce boş, sonra kısa gruptan fiziksel sırayla en fazla üç aday gösterir. Bu sıralama önem veya doğruluk sıralaması değildir. Metni kısaltılmış, okunamayan veya toplam sınırı nedeniyle atlanan sayfalar ile OCR dizininde kayıtlı, boş veya hatalı durumdakiler aday sayılmaz. Aday bulunmaması belgenin OCR gerektirmediğini veya eksiksiz olduğunu kanıtlamaz.

Rapor her adayın yanında yalnız o sayfaya yönelik `OCR dizini oluştur: 22` biçiminde ayrı bir komut gösterir. **Aday raporu OCR çalıştırmaz veya veritabanını değiştirmez.** Kullanıcı ilgili komutu ayrı olarak çalıştırırsa o fiziksel sayfada yeni yerel OCR denenebilir; OCR metni şifrelenmeden yerel önbelleğe kaydedilir. Durum arada değişebilir; dizinleme PDF/motor kimliğini ve mevcut kaydı yeniden kontrol eder, motor doğrulanamıyorsa başlayamayabilir. Dizin yok, bozuk, kilitli veya erişilemezse OCR durumu **bilinmiyor** olarak gösterilir; OCR için aday veya işlenmemiş sayfa sayısı uydurulmaz ve OCR komutu önerilmez. Bunun yerine yalnız tam okunmuş boş/kısa **PDF metin katmanlarına** göre sayfa sayısı ve en fazla üç görsel inceleme adayı gösterilir. Bunların OCR durumu bilinmez; listenin sıralaması önem, doğruluk veya OCR gereksinimi sıralaması değildir. `PDF OCR kapsamı` komutuyla metin katmanı ayrıca incelenebilir.

Gösterilen en fazla üç aday için ayrıca PyMuPDF’nin bulduğu **gömülü görüntü yerleşim sayısı** ve tek en büyük, sayfa sınırıyla kesiştirilmiş **eksenlere paralel görüntü kutusunun yaklaşık alan oranı** verilir. Bu, görüntülerin toplam kapladığı alan ya da görünen piksellerin yüzdesi değildir; üst üste gelen kutular birleştirilmez. Kırpma yolu, saydamlık, maske, örtülme ve görüntü içeriği değerlendirilmez; vektörler, anotasyonlar ve algılanamayan içerik dışarıda kalabilir. Aynı görüntünün birden fazla yerleşimi ayrı sayılabilir. Döndürülmüş/kırpılmış sayfalar PyMuPDF’nin döndürülmemiş koordinatlarında işlenir. Bir sayfada 512’den fazla yerleşim veya okunamayan/geçersiz bilgi varsa sıfır yerine **bilinmiyor** gösterilir. Görüntü varlığı veya yokluğu sayfanın taranmış, önemli veya OCR gerektiriyor olduğunun kanıtı değildir; gerçek sayfa görselini kontrol edin. Yerleşim listesini PyMuPDF sınır kontrolünden önce oluşturduğundan süre/bellek ve anında iptal garantisi yoktur; görsel veya piksel verisi rapora yazılmaz. PDF değişirse veya iptal edilirse kısmi sonuç verilmez. Sınırlı gerçek denemede OCR dizini olmayan Bakanlık PDF’sinde ilk üç adayın (fiziksel 13, 14 ve 69) her birinde bir yerleşim ve %100 kutu oranı hesaplandı; kullanıcı ve APA PDF’lerinde metin ölçütüne uyan aday olmadığından görüntü yerleşimi değerlendirilmedi. Seçim ve kutular bağımsız PyMuPDF okumasıyla karşılaştırıldı; bu test bu sayfaların gerçek görsel kaplamasını veya OCR gereksinimini doğrulamaz.

Boş/kısa metin, bir sayfanın taranmış, hatalı, önemsiz veya OCR’a muhtaç olduğunu kanıtlamaz; görsel sayfayı kontrol edin. İşlem yeni OCR, API, üretken model veya tokenleştirici kullanmaz. Kapsam haritasının 100.000 karakter/sayfa ve 20.000.000 karakter/toplam sınırları burada da geçerlidir; ham PyMuPDF çıkarımı sınırdan önce gerçekleştiğinden süre/bellek ve anında iptal garantisi yoktur. PDF ve OCR ayrı anlık okumalardır; PDF değişikliği algılanırsa veya işlem iptal edilirse kısmi sonuç gösterilmez. Çapraz PDF modunda çalışmaz. Durumlar sohbet geçmişine kaydedilebilir ve sonraki normal isteğe eklenebilir; kaynak metin raporda gösterilmez.

**Sınırlı gerçek deneme:** Bakanlık PDF’sinde 192 sayfa ve 6 kayıtlı OCR sayfası varken 10 adaydan ilk 3’ü gösterildi; kullanıcının 61 sayfalık PDF’sinde 4 kayıtlı OCR ve APA’nın 14 sayfalık PDF’sinde 14 kayıtlı OCR varken bu ölçüte uyan aday çıkmadı. Adaylar bağımsız PDF metni/SQLite durum okumasıyla karşılaştırıldı; üç arayüz denemesinde ağ ve yeni OCR kapalı, PDF/yüklü metin/OCR dizini değişmezdi. OCR dizini olmayan kullanıcı PDF’sinde durumun bilinmediği ayrıca denendi. Bu test, adayların gerçekte OCR gerektirip gerektirmediğini veya görsel doğruluğu ölçmez.

**Dizinsiz görsel inceleme denemesi:** OCR dizini olmayan geçici veri klasörleriyle Bakanlık PDF’sinde 10, kullanıcı PDF’sinde 0 ve APA PDF’sinde 0 boş/kısa PDF metni sayfası bulundu; Bakanlık raporunda ilk üçü görsel inceleme için gösterildi. Sayımlar bağımsız PyMuPDF okumasıyla karşılaştırıldı. Üç arayüz denemesinde ağ ve yeni OCR kapalıydı; OCR durumları bilinmiyor kaldı ve dosya/önbellek oluşturulmadı. Bunlar sayfaların görsel olarak taranmış olduğuna veya OCR gerektiğine dair test değildir.

İçeriksiz yerel ölçüm: `python tests/benchmark_ocr_triage.py /belge.pdf /veri`; ağ ve yeni OCR engellenir, dosya adı, sayfa metni veya parmak izi yazdırılmaz.

### PDF metin katmanı ve kayıtlı OCR kapsam haritası

**`PDF OCR kapsamı`** tüm fiziksel sayfaları, **`PDF OCR kapsamı: 1-50`** belirtilen en fazla 50 ardışık fiziksel sayfayı inceler; tek sayfa için `PDF OCR kapsamı: 22` yazın. Sayılar basılı sayfa veya PDF etiketi değil, fiziksel sıradır. İşlem yeni OCR, üretken model, tokenleştirici veya API kullanmaz; kaynak metni göstermez ve PDF, yüklü metin ve OCR dizinini değiştirmez.

PDF metin katmanı PyMuPDF ile yeniden okunur. Tam okunmuş sayfalar boş, 1–50 boşluk dışı karakterli kısa ve daha uzun olarak ayrılır; kısaltılan, okunamayan ve toplam sınır nedeniyle atlanan sayfalar ayrı bildirilir ve boş/kısa sayılmaz. Boş ve kısa PDF metni grupları mevcut OCR dizininin **kayıtlı metin, boş, hatalı/atlanan ve işlenmemiş** durumlarıyla ayrıca kesiştirilir; kısaltılmış OCR kayıtları sayısı ayrıca gösterilir. Dizin yoksa, bozuksa, kilitliyse veya kullanılamıyorsa OCR durumu **bilinmiyor** denir; sayfaların işlenmemiş ya da boş olduğu varsayılmaz. PDF ve OCR ayrı anlık okumalardır; PDF kimliği yeniden doğrulanır, ancak dosya sistemi ve veritabanı birlikte atomik bir anlık görüntü değildir. İptal veya PDF değişikliği algılanırsa kısmi harita gösterilmez. Çapraz PDF modunda çalışmaz.

Boş/kısa PDF metni yalnız daha yakından incelenebilecek bir adaydır; sayfanın taranmış, hatalı veya önemsiz olduğunu kanıtlamaz. Kayıtlı OCR da doğru veya eksiksiz olmak zorunda değildir: orijinal sayfa görselini kontrol edin. Bir listede en fazla 30 ardışık aralık gösterilir; eksik aralık ve sayfa sayısı varsa bildirilir. Daha küçük aralıklarla ayrıntıya bakılabilir. Metin sınırı sayfa başına 100.000, toplam 20.000.000 karakterdir; PyMuPDF ham metni bu sınır uygulanmadan çıkarır, dolayısıyla süre, bellek ve anında iptal garantisi yoktur. Rapor ve sayfa durumları sohbet geçmişinde saklanabilir ve sonraki normal çevrimiçi isteğe eklenebilir.

**Sınırlı gerçek deneme:** Bakanlık PDF’si 192 sayfada 10 boş metin katmanı ve 6 kayıtlı OCR sayfası; kullanıcı PDF’si 61 sayfada 0 boş ve 4 kayıtlı OCR; APA 14 sayfada 0 boş ve 14 kayıtlı OCR gösterdi. Sayımlar bağımsız PyMuPDF/SQLite okumasıyla karşılaştırıldı. Üç belgede arayüzde ağ ve yeni OCR kapalıydı; PDF, OCR dizini ve yüklü metin değişmedi. OCR dizini olmayan kullanıcı PDF’sinde durumun bilinmediği ayrıca sınandı. Bu deneme görsel doğruluğu veya gerçek sağlayıcıyı ölçmez.

İçeriksiz yerel ölçüm: `python tests/benchmark_text_ocr_coverage.py /belge.pdf /veri`. Örnek ölçüm içeriği, PDF adını veya parmak izini yazdırmaz; ağ ve yeni OCR'ı kapatır.

### PDF metni ve kayıtlı OCR’da alıntı adaylarını karşılaştırma

**`Alıntı kaynaklarını karşılaştır: aranacak alıntı`** komutu, aynı tek satırlı 1–500 karakterli ifadeyi önce PDF metin katmanında, ardından mevcut kayıtlı OCR dizininde yerel olarak arar. Yeni OCR, üretken model veya API isteği yapmaz. `|` alıntının bir parçası olabilir. PDF metni için sayfa başına 100.000 ve toplam 20.000.000 karakter sınırları; OCR için dizindeki sayfa/karakter sınırları geçerlidir. Fiziksel sayfa sınırları doğrulanamazsa, PDF değişirse veya işlem iptal edilirse kısmi sonuç gösterilmez. Karmaşık PDF sayfalarının PyMuPDF ile ilk çıkarımı bu karakter sınırından önce gerçekleşir ve süre/bellek garantisi değildir.

Raporda iki kaynağın **birebir** ve yalnız Unicode boşluk dizilerini tek boşluğa indirgeyen **boşluk esnek** sayımları, her kaynakta eşleşen fiziksel sayfalar ve kapsam ayrı gösterilir. Sayfa kümeleri boşluk esnek aramaya dayanır: iki aday listesinde de bulunan sayfalar, yalnız PDF aday listesinde bulunanlar ve yalnız OCR aday listesinde bulunanlar listelenir. Bu son iki liste **diğer kaynakta kesin yokluk anlamına gelmez**: sayfa boş, okunamayan, işlenmemiş, hatalı, kısaltılmış veya sınır nedeniyle atlanmış olabilir. PDF tarafında bu sayfalar ayrıca listelenir; OCR tarafında durum ve kısaltılma sayıları raporlanır. OCR dizini yoksa, kilitliyse veya doğrulanamıyorsa PDF sonucu ayrıca gösterilir, OCR için sıfır eşleşme uydurulmaz ve iki kaynak arasındaki fark listesi üretilmez.

Birebir arama büyük/küçük harf ve noktalama duyarlıdır. Esnek arama yalnız boşlukları değiştirir; sözcük içi ve çakışan eşleşmeler sayılabilir, fiziksel sayfalar birleştirilmez. **Aynı sayfada iki kaynakta aday bulunması, bunların aynı bağlama veya görsel konuma ait olduğunu kanıtlamaz.** OCR ile PDF metin katmanı hatalı/eksik olabilir; alıntının, atfın, sayıların ve tablo ilişkilerinin doğruluğunu PDF görselinden denetleyin. Adayların tam metin ve ofsetleri için ayrı `PDF metninde alıntı ara`, `OCR dizininde alıntı ara` veya seçili sayfada `OCR alıntısını denetle` komutu kullanılabilir. Bu karşılaştırma raporu alıntı metni göstermez; tüm eşleşen sayfa numaraları yazılır, kaynak sayfa etiketleri ilk 20 sayfayla sınırlıdır.

İki arama kaynakları ayrı ayrı okur ve PDF kimlikleri karşılaştırılır; OCR dizini aramalar arasında veya işlem sonrasında dışarıdan değiştirilebilir. Komut arka planda durdurulabilir; çapraz PDF modunda çalışmaz. Sorgu ve sayfa istatistikleri sohbet geçmişinde saklanıp sonraki normal isteğe eklenebilir. **Sınırlı gerçek deneme:** Bakanlık (OCR 6/192 sayfa), kullanıcının PDF’si (OCR 4/61) ve APA (OCR 14/14) ile arayüzde mevcut ve bulunmayan ifadeler, gerçek ağ ve yeni OCR engellenerek denendi. Sayfa kümeleri iki ayrı yerel aramanın kümeleriyle karşılaştırıldı; PDF, uygulamada yüklü metin ve OCR veritabanı değişmedi. Eksik OCR kapsamında tek-kaynak aday listeleri kesin yokluk sayılmaz; deneme görsel doğruluğu veya gerçek sağlayıcıyı ölçmez.

Kendi dosyanız ve dizininizle içeriği yazdırmadan ağsız deneme: `python tests/benchmark_quote_sources_compare.py /yol/belge.pdf /uygulama/veri "alıntı"`.

### Belge genelinde PDF metin katmanında alıntı arama

**`PDF metninde alıntı ara: aranacak alıntı`** komutu, etkin PDF'nin metin katmanını PyMuPDF ile fiziksel sayfa sırasına göre yerelde yeniden okuyup arar. OCR dizini veya OCR motoru gerektirmez; yeni OCR, tokenleştirici indirmesi, model veya API isteği yapmaz. Uygulamada yüklü/yapılandırılmış metin, BM25/FastEmbed indeksi ve önceki OCR dizini kullanılmaz veya değiştirilmez. Soru tek satırda 1–500 karakterdir; `|` işareti aranan metnin parçasıdır. Fiziksel sayfa sınırları doğrulanamayan, şifreli veya 5.000 sayfayı aşan PDF'lerde işlem durur.

Birebir alt dize araması büyük/küçük harf ve noktalama duyarlıdır. İkinci arama yalnız ardışık Unicode boşluklarını (satır sonu dahil) tek boşluk kabul eder; aksan, kök, noktalama veya satır sonundaki tireleri düzeltmez. Sözcük içi ve çakışan eşleşmeler sayılabilir; sayfalar birleştirilmez. Eşleşen tüm fiziksel sayfalar aralıklarla listelenir. En fazla ilk 20 eşleşen sayfada birer örnek ve kaynak sayfa etiketi gösterilir; önce birebir örnek, yoksa boşluk esnek örnek seçilir. Karakter aralıkları bu PDF metin katmanında sıfır tabanlı, sonu hariçtir. `│ ` ve `[U+…]` yalnız güvenli gösterim işaretleridir.

Metin okunan sayfa başına en çok **100.000**, toplamda **20.000.000 karakter** taranır. Sınırı aşan sayfaların taranan kısmı ve toplam sınıra ulaşıldıktan sonra atlanan sayfalar ayrı bildirilir; boş veya okunamayan sayfalar da listelenir. PyMuPDF önce sayfa metnini çıkarıp uygulama sonra sınırlar; büyük/karmaşık bir sayfanın çıkarılması süre veya bellek bakımından bu karakter sınırıyla garanti edilmez ve iptal gecikebilir. İptal veya PDF kimliğindeki değişim durumunda kısmi rapor gösterilmez.

**Bu bir görsel veya içerik doğruluğu denetimi değildir.** Metin katmanı bozuk karakterler, yanlış okuma sırası, eksik metin veya tablo hücrelerinin karışmasını içerebilir; görünen bir alıntı gerçekte farklı bir düzende olabilir. Özellikle boş, okunamayan, kısaltılmış ve atlanmış sayfalarda ya da taranmış görsellerde “belgede yok” sonucuna varmayın. PDF görselini kontrol edin. Kayıtlı OCR ile ayrıca `OCR dizininde alıntı ara: alıntı` veya `OCR alıntısını denetle: 22 | alıntı` kullanabilirsiniz; kaynaklar ayrı kalır.

Komut arka planda ve durdurulabilir çalışır; çapraz PDF modunda çalışmaz. Sorgu ve aday alıntılar sohbet geçmişine kaydedilebilir, sonraki normal isteğe eklenebilir. PDF kimliği işlem sonunda yeniden kontrol edilir; bu kontrol işlem sonrasındaki değişikliklere veya kötü niyetli eşzamanlı müdahaleye kesin güvence değildir. **Sınırlı gerçek deneme:** Bakanlık PDF’sinde 192/192, kullanıcı PDF’sinde 61/61 ve APA PDF’sinde 14/14 sayfanın metin katmanı denenmiş; sırasıyla 10, 0 ve 0 sayfanın taranan bölümü boş bulunmuştur. Bu üç denemede sayfa çıkarma hatası veya sınır nedeniyle kısaltma/atlama görülmedi. Gerçek ağ ve OCR engelliyken arayüzden bir mevcut ve bir bulunmayan ifade arandı; sayfa ve eşleşme sayımları bağımsız alt dize hesabıyla karşılaştırıldı, PDF ve yüklü metin değişmedi. Bu ölçüm PDF görseli, OCR veya yanıt doğruluğunu kanıtlamaz.

Kendi PDF'nizde içeriği yazdırmadan ağsız deneme: `python tests/benchmark_pdf_quote_search.py /yol/belge.pdf "alıntı"`.

### Belge genelinde kayıtlı OCR alıntısı arama

Önce `OCR dizini oluştur` ile istenen sayfaları kaydedin. Ardından **`OCR dizininde alıntı ara: aranacak alıntı`** yazın. Bu işlem tüm PDF'deki **kayıtlı OCR metni olan** sayfaları fiziksel sırayla, birer sayfa halinde tarar; yeni OCR, PDF metin katmanı çıkarımı, tokenleştirici indirmesi veya API isteği yapmaz. Alıntı tek satırda 1–500 karakterdir; `|` işareti ifadenin parçasıdır. Eski `OCR dizininde ara` komutu değişmez.

Birebir alt dize araması büyük/küçük harf ve noktalama duyarlıdır. İkinci arama yalnız ardışık Unicode boşluklarını (satır sonu dahil) tek boşluk kabul eder; harf, aksan, noktalama, kök veya tireleri değiştirmez. Sözcük içi ve çakışan eşleşmeler sayılabilir; sayfalar birleştirilmez. İki sayım bağımsızdır. Eşleşen tüm fiziksel sayfalar ardışık sayfa aralıklarıyla listelenir; örnek alıntılar yalnız ilk 20 eşleşen sayfadan birer tane gösterilir. Önce birebir örnek, yoksa boşluk esnek örnek seçilir. Kaynak sayfa etiketleri yalnız bu 20 örnek sayfasını gösterir. Karakter aralıkları sıfır tabanlı, sonu hariçtir; `│ ` ve `[U+…]` yalnız güvenli gösterim işaretleridir.

Toplam fiziksel sayfa ve kayıtlı, boş, hatalı, henüz işlenmemiş veya kısaltılmış OCR kayıtlarının sayıları bildirilir. **Bütün PDF'nin doğrulukla tarandığı varsayılmamalıdır:** eksik/kısaltılmış veya OCR hatalı sayfalarda yokluk çıkarılamaz; tam kayıtta da OCR görseldeki metni kaçırmış olabilir. Eşleşme, alıntının bağlamını, atfını veya doğruluğunu kanıtlamaz. Bir adayı PDF metin katmanıyla da karşılaştırmak için `OCR alıntısını denetle: 22 | alıntı` kullanın ve PDF görselini kontrol edin.

OCR dizini kilit altında salt okunur SQLite işlemiyle sayfa sayfa incelenir; PDF kimliği taramadan sonra tekrar kontrol edilir. Başka uygulamaların kilit protokolüne uymayan müdahaleleri veya PDF'nin işlem sonrasında değişmesi tamamen önlenmez. Arama arka planda durdurulabilir; iptalde kısmi sonuç gösterilmez. Çapraz PDF modunda çalışmaz. Sorgu ve gösterilen alıntılar sohbet geçmişinde saklanabilir ve sonraki normal isteğe eklenebilir; gizli belgelerde dikkat edin.

**Sınırlı gerçek deneme:** Bakanlık PDF’sinde 6/192, kullanıcı PDF’sinde 4/61 ve APA PDF’sinde 14/14 kayıtlı OCR sayfasıyla arayüzde mevcut ve bulunmayan ifadeler arandı; eksik sayfa sayıları doğru bildirildi. Gerçek ağ, yeni OCR ve PDF metin katmanı çıkarımı arama sırasında engellendi; PDF, yüklenmiş metin ve OCR veritabanı karmaları değişmedi. Tam kayıt bile OCR veya görsel doğruluk garantisi değildir.

Kendi OCR dizininizle, sorguyu ve alıntıları yazdırmadan ağsız karşılaştırma: `python tests/benchmark_ocr_quote_search.py /yol/belge.pdf /uygulama/veri "alıntı"`. Ölçülen zaman kullanıcı donanımındaki performansı garanti etmez.

### Seçili sayfalarda yerel alıntı denetimi

Önce ilgili sayfalar için `OCR dizini oluştur` veya `OCR dizini oluştur: 22-24` ile kayıtlı OCR oluşturun. Sonra örneğin **`OCR alıntısını denetle: 22-24 | aranacak alıntı`** yazın; tek sayfa veya en fazla üç ardışık **fiziksel PDF sayfası** seçilebilir. Alıntı tek satırda 1–500 karakterdir; iki dikey çizgiden sonraki `|` işaretleri alıntının parçasıdır. Sorgu ve seçilen alıntı adayları sohbet geçmişine kaydedilebilir ve sonraki normal sohbette sağlayıcıya gönderilebilir.

Komut kayıtlı OCR metnini ve aynı PDF'den PyMuPDF ile yeniden çıkarılan metin katmanını **ayrı ayrı** inceler: (1) birebir, büyük/küçük harf ve noktalama duyarlı alt dize; (2) yalnız ardışık Unicode boşluklarını, satır sonları dahil, tek boşluğa indirgeyen alt dize. Sözcük sınırı, kök, anlam, aksan, harf büyüklüğü, noktalama veya satır sonu tireleri eşitlenmez; bir sözcüğün içi de eşleşebilir. Çakışan eşleşmeler sayılır; sayfalar birleştirilmez. Boşluk esnek sayısı birebir eşleşmeleri de kapsayabilir. Her kaynakta önce birebir adaylardan, birebir yoksa boşluk esnek adaylardan en fazla üç örnek gösterilir. Karakter aralığı kaynak metinde sıfır tabanlı ve sonu hariçtir; `│ ` ve `[U+…]` yalnız güvenli görüntüleme işaretleridir.

Sayfanın OCR kaydı işlenmemiş, boş veya hatalıysa arama yapılmadığı açıkça belirtilir; yine de aynı sayfanın PDF metin katmanı ayrı aranır. Kısaltılmış OCR kayıtları ve PDF metninin 100.000 karakterden sonraki kısmı kapsam dışıdır. PDF metni çıkarımı önce sayfa metnini alıp sonra sınırlar; karmaşık sayfalarda işlem ve iptal gecikebilir. Boş/okunamayan metin katmanı veya eşleşme yokluğu görselde yokluk anlamına gelmez. Dizin yoksa, PDF kimliği/sayfa sınırları doğrulanamazsa veya işlem iptal edilirse kısmi sonuç gösterilmez.

**Bu yöntem bir alıntının gerçekten doğru olduğu, doğru kişiye atfedildiği, bağlamını koruduğu veya sayı/tablo ilişkilerinin doğru olduğu kanıtı değildir.** OCR ve PDF metin katmanı aynı hatayı paylaşabilir veya ikisi de görselden farklı olabilir. Alıntı bitişik görünse bile görsel yerleşimi farklı olabilir; her adayı PDF görselinde kontrol edin. Yeni OCR, üretken model/API veya tokenleştirici indirmesi yapılmaz. Dosya ve dizin değiştirilmez; OCR kaydı kilit altında okunup bellek görüntüsüyle çalışılır, PDF kimliği sonunda yeniden kontrol edilir. Çapraz PDF modunda çalışmaz.

**Sınırlı gerçek deneme:** Bakanlık 22–24, kullanıcı PDF 1–3 ve APA 1–3 kayıtlı OCR sayfalarında, gerçek ağ ve yeni OCR engellenerek arayüzde mevcut bir OCR alıntısı ve bulunmayan bir ifade arandı. Üçünde de kaynaklar doğru fiziksel sayfalarla listelendi; PDF, uygulamada yüklenen metin ve OCR veritabanı karmaları değişmedi. Bu denemeler OCR veya alıntının görsel doğruluğunu ölçmez. Kendi kayıtlarınızda içerik yazdırmadan ağsız ölçüm: `python tests/benchmark_ocr_quote_audit.py /yol/belge.pdf /uygulama/veri 22 24 "alıntı"`.

### Kayıtlı OCR ile PDF metin katmanını karşılaştırma

Önce ilgili sayfalar için `OCR dizini oluştur` komutunu çalıştırın. Sonra `OCR dizin karşılaştır: 22` veya `OCR dizin karşılaştır: 22-24` yazın. Bir istekte en fazla **üç fiziksel sayfa** karşılaştırılır. Komut kayıtlı OCR metnini okur; Tesseract ile yeni OCR veya çevrimiçi istek yapmaz. PyMuPDF aynı PDF dosyasının metin katmanını yeniden çıkarır. Bu metin uygulamada daha önce yüklenen veya yapılandırılan metinden farklı olabilir; otomatik olarak birbirinin yerine konmaz. PDF, yüklenmiş metin ve diğer indeksler değiştirilmez.

Her sayfada iki metnin karakter ve PUA/U+FFFD sayıları ile metinlerin ilk 1.200 karakteri ayrı gösterilir. PDF tarafında en fazla 100.000 karakter taranır; kayıtlı OCR tarafında dizinin kendi kısıtları geçerlidir. Kısaltılmış, henüz işlenmemiş, boş veya hatalı sayfalar açıkça belirtilir; OCR yoksa sayısal karşılaştırma yapılmaz. Görsel alıntıda belirsiz PUA/U+FFFD kod noktaları `[U+...]` biçiminde gösterilir, saklanan metin değiştirilmez.

Sayısal dizgi farkı, **aynı fiziksel sayfadaki dizgilerin frekans farkıdır**; her iki yönde en fazla 12 farklı örnek ve toplam fazla geçiş sayısı gösterilir. `1,2` ile `1.2` eşitlenmez, işaret/birim/bilimsel gösterim çözülmez, harfe bitişik sayılar ve 64 karakterden uzun sayı dizgileri atlanır. Tarih, sayfa numarası, dipnot, çizelge ekseni, satır sonu ve OCR hataları fark üretebilir. Metinlerin sıra, anlam veya tablo hücresi ilişkileri karşılaştırılmaz; eşit sayılar doğru ilişki kanıtı, farklı sayılar da otomatik hata kanıtı değildir. PDF görselini inceleyin.

İşlem arayüzü kilitlemeden çalışır ve durdurulabilir; PDF metin çıkarımı, dizin doğrulaması veya parmak izi kontrolü devam ederken durma gecikebilir. İptalde kısmi sonuç gösterilmez. Motor mevcut değilse yalnız bir eski OCR dizini varsa kimliği belirtilerek kullanılır; birden fazlaysa seçim yapılmaz. Rapor alıntıları ve sayı adayları sohbet geçmişine yazılabilir; daha sonra geçmiş sağlayıcıya gönderilirse bu bilgiler de gönderilebilir. Çapraz PDF modunda çalışmaz.

**Sınırlı gerçek denemeler:** Bakanlık PDF'sinin fiziksel 22–24. sayfalarında PDF metin katmanında sırasıyla 180, 91 ve 44 PUA; kayıtlı OCR'de sıfır PUA sayıldı. Fiziksel 23'te sayı dizgisi sayımında PDF tarafında 7, OCR tarafında 1 fazla geçiş adayı oluştu; PDF görselinde grafikli eksenler bulunduğu kontrol edildi, ancak sayısal farklar tek tek hata olarak doğrulanmadı. Kullanıcının PDF'sinin ilk üç sayfası da mevcut OCR dizininden arayüzde karşılaştırıldı; dosya ve yüklü metin değişmedi, yeni OCR veya API çağrısı yapılmadı. Fiziksel 26 henüz işlenmemiş olarak bildirildi. Bu gözlemler doğruluk oranı veya kullanıcı bilgisayarı hız ölçümü değildir; gerçek PDF ve OCR önbelleği pakete eklenmez. Alıntı veya sayı değerlerini yazdırmadan tekrar deneyi: `python tests/benchmark_ocr_index_compare.py /yol/belge.pdf /uygulama/veri 22 24`.


### Belge genelinde kayıtlı OCR dizin denetimi

`OCR dizin denetimi` komutu kayıtlı OCR metni bulunan **bütün fiziksel sayfaları** sırayla değerlendirir; yeni OCR veya API çağrısı yapmaz. Her sayfada OCR ile PyMuPDF'nin aynı PDF dosyasından yeniden çıkardığı metin katmanını karşılaştırır. Bu metin katmanı uygulamada yüklü/yapılandırılmış metinden farklı olabilir. PDF veya dizin değiştirilmez. Önce `OCR dizini oluştur` ile daha fazla sayfa kaydetmek, daha fazla sayfanın denetime girmesini sağlar.

Rapor; toplam sayfaları, OCR metni kaydedilmiş, metin üretmeyen, hatalı ve dizinde henüz işlenmemiş sayfa sayılarını gösterir. İki metni gerçekten karşılaştırılmış sayfalar; PDF metninin taranan kısmı boş olanlar, PDF çıkarma hataları, sınır nedeniyle atlananlar ve kısaltılmış metinler ayrı sayılır. OCR metni olmayan veya PDF metninin taranan kısmı boş olan sayfa karşılaştırılmış sayılmaz. PDF metni sayfa başına 100.000, karşılaştırılan sayfalar toplamında 20 milyon karakterle sınırlıdır; sınır nedeniyle atlanan sayfalar raporlanır. PyMuPDF sayfa metnini kesmeden önce çıkarır; aşırı büyük veya karmaşık sayfalarda süre ve bellek kullanımı yine artabilir. Dizinin kendi 5.000 sayfa ve OCR metin sınırları da geçerlidir.

Sayı dizgilerinin aynı sayfadaki çoklu küme sıklık farkı bulunan sayfalar ve PUA/U+FFFD karakteri içeren karşılaştırılmış sayfalar ayrı listelenir; her listenin toplamı ve fiziksel sırada ilk 30 sayfası gösterilir. Rapor belge metnini veya sayı değerlerini içermez, ancak sayfa numarası ve istatistikler sohbet geçmişine kaydedilebilir. Bu istatistikler hata yüzdesi değildir. Sayı işaretleri, birimler ve bilimsel gösterim çözülmez; harfe bitişik sayı ve 64 karakterden uzun sayısal dizgiler karşılaştırılmaz. Sayfa numaraları, grafikler ve dipnotlar adayları etkiler. Sayıların sırası ve tablo hücre ilişkileri denetlenmez; PUA meşru simge/matematik olabilir. **Fark hata kanıtı, fark yokluğu doğruluk veya kapsam kanıtı değildir.** Bir adayı `OCR dizin karşılaştır: 22` gibi bir komutla ve PDF görseliyle inceleyin.

Denetim arka planda çalışır ve durdurulabilir; parmak izi, dizin doğrulaması veya o anki PDF metin çıkarımı bitene kadar durma gecikebilir. İptalde kısmi rapor gösterilmez. OCR motoru doğrulanamazsa yalnız tek eski dizin varsa belirtilerek kullanılır; birden çok dizin arasında seçim yapılmaz. Çapraz PDF modunda çalışmaz. Önceki sohbet geçmişinin sonraki çevrimiçi isteklere eklenmesi uygulamanın mevcut sohbet davranışına bağlıdır.

**Sınırlı gerçek denemeler:** 14 sayfalık APA örneğinde 14 sayfanın OCR dizini oluşturuldu ve tamamı karşılaştırıldı; 9 sayfada sayı dizgisi sıklık farkı, 10 sayfada PUA/U+FFFD bulundu. APA'daki bazı PUA karakterleri madde işaretleridir; bunlar hata sayılmaz. 192 sayfalık Bakanlık raporunun kısmi dizininde 23 OCR metinli, 2 OCR metni üretmeyen ve 167 işlenmemiş sayfa vardı; PDF metni taranan kısmı boş 1 sayfa çıkarılarak 22 sayfa karşılaştırıldı. Bunların 21'inde sayı dizgisi farkı, 19'unda PUA/U+FFFD vardı; sayfa 23'teki grafik eksenleri fark nedenlerinden biri olabilir, adaylar topluca doğrulanmış değildir. Kullanıcının PDF'sinde üç OCR sayfası karşılaştırıldı; 58 sayfa işlenmemişti. Üç gerçek belge arayüzde yeni OCR/API çağrısı olmadan denetlendi; PDF ve yüklü metin değişmedi. Deneme sonuçları genellenebilir doğruluk oranı veya kullanıcı bilgisayarı hız ölçümü değildir. Gerçek PDF ve önbellek ZIP'e eklenmez. Tekrar deneyi: `python tests/benchmark_ocr_index_audit.py /yol/belge.pdf /uygulama/veri`; metin veya sayı değerleri yazdırmaz.
