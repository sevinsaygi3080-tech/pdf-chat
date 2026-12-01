# Dış-rapor-7 doğrulaması (2026-11-12) — "gerçek mi sahte mi?"

Rapor: 53-modül + 2027-test kapsamlı inceleme; K1/Y1-Y4/O1-O12 öncelikli-liste.
**Temel-bulgu: rapor SAHTE-değil — dürüst-inceleme; AMA aday-57-ağacına bakıyor**
(279-dosya-MANIFEST + 25.022-satır + eski-satır-numaraları). Bizim-ağaç: 283-dosya,
25.042-satır (aday-58R + aday-59 sonrası). Raporun başlık-bulgu K1 tam-olarak
**aday-59 ile düzeltildi** (önceki-tur). Canlı-kanıt-zinciri:

## Kritik/High

- **K1 (stored-XSS): BAYAT — bizde-kapalı.** Raporun-birebir-payload'ı güncel-ağaçta:
  `'Merhaba STASH0&lt;img src=x onerror=alert(1)&gt;'` — ham-`<img`-yok, NUL-strip-var.
  Eski-kaçışsız-dal (`lines.append(line)`) kaynakta-yok (yalnız-ilgisiz-`peek_lines`-5573).
  Onların-4-önerisi ≈ aday-59'un-3-hunk'ı (C0-strip ✓, kaçışsız-dal-kaldırıldı ✓,
  regresyon ×8 ✓); öneri-2 (uuid4-anahtar) şart-değil — NUL-strip + `_MD_STASH_RE`-
  şekil-deneti eşdeğer-kapanım. Değerlendirme "orta-yüksek" aday-57-için-adildi.
- **Y1 (monolit, 942-satır-_send): GÖZLEM-GERÇEK** (25.042-satır; `_send` 17061).
  Komut-tablosu-refactor = büyük-davranışsal-iş → onaylı-ayrı-iş; kural-gereği-dokunulmadı.
- **Y2 (kilit-defteri): KISMEN-GERÇEK, latent.** `_held`-stale-entry çapraz-thread-
  release'te gerçek (1216-1223: çağıran-tid-siliyor). AMA (a) `is_held` metodu
  bizde-YOK → "yanlış-cevap"-tüketici-yok; (b) "sürekli-büyür" aşırı — anahtar=
  acquirer-tid, acquire-yalnız-ana-thread → ~1-2-girdi-sabiti. Dış-rapor-6-repro-
  sonucu-aynı: davranış-hasarı-gösterilemedi. Opsiyonel-temizlik (aday-60-adayı).
- **Y3 (ölü-kod): karışık.** GERÇEK: `_split_pdf_into_chunks`-ölü (v44:3496,
  çağrı-yok), MIN/MAX/CHUNK sabit-çift-tanımı (v44:3459 + merged:251),
  TurkishLemmatizer-çift (v44:733 + merged:262). BAYAT-kısmı: "merged'ta-da-tanımlı"
  (bizim-merged'ta-tanım-yok). Temizlik = onaylı-ayrı-iş (miras-bilinçli-bırakılmıştı).
- **Y4 (sessiz-except): çoğu-BAYAT.** 18865-"akış-yolu" = aday-59'un-log.debug-
  yaptığı-yer; 24925/24951-karşılıkları = Tk-teardown-guard'ları (kabul-edilebilir).
  AST-kapı-önerisi = süreç-kararı.

## Orta (O-grubu)

| # | Hüküm | Kanıt |
|---|---|---|
| O1 CI-yok | GERÇEK (süreç-kararı) | `.github`-yok |
| O2 çift-test-koşusu | plausible-GERÇEK (onaylı-optimizasyon) | pdf-chat.sh 6-eşleşme |
| O3 README=changelog | GERÇEK ama BİLİNÇLİ (kullanıcı-onaylı-aday-log; 2354-satır) | wc |
| O4 aralık-pin | GERÇEK, düşük | `tkinterdnd2>=0.4,<1` |
| O5 tkinterdnd2-çelişki | GERÇEK-nit | requirements:39 |
| O6 güvenli-ad-çakışması | **BAYAT** | canlı: `a/b→"b"`, `a_b→"a_b"` (farklı); `rapor.pdf→"rapor.pdf"`, `rapor.docx→"rapor.docx"` (farklı) |
| O7 embed-_oku-bozuk-JSON | **GERÇEK (yeni-kanıt)** | canlı: bozuk-satır → `JSONDecodeError`-FIRLADI (geçerli-satır-OK). Latent-crash-yolu. Not: onların-testi bu-yolu-kapsamıyor (None-surec-yolu) — test-kalite-niti |
| O8 startswith→is_relative_to | **GERÇEK-hardening** | bizde-23733; kardeş-önek-latent; tek-satır |
| O9 okuma-mkdir-on-read | **GERÇEK-minör** | okuma.py:27; RO-dizin-edge; mevcut-testler-yalnız-yok-dizini-kapsar |
| O10 yedek-sayım | gerek-yok (dr6-testleri-yeşil; tasarım-tercihi) | — |
| O11 file://-as_uri | **BAYAT** (aday-53-G5) | bizde-1-as_uri-kullanımı |
| O12 doc-lock/render | **BAYAT** (aday-53-G6) | `_doc_lock` 8137/8386/8500 |

## HÜKÜM

**SAHTE-değil; gerçek-ama-BAYAT-bazlı.** Raporun-güvenlik-başlığı (K1) bizde-
aday-59'la-kapalı; A11/A13/O6/O7'nin-yarısı-eski-bulguların-tekrarı. Yeni-ve-
kanıtlanmış-kalan: **O7 + O8 + O9** (+ ops: Y2-stale-defter, ölü-def-çıkarma).

## aday-60 aday-listesi (onay-bekler; hepsi-küçük-düşük-risk)

1. O7: `_oku`'ya `except (json.JSONDecodeError, UnicodeDecodeError, OSError)` →
   None + çocuk-süreci-yeniden-başlatma + tek-retry (test: canlı-reprodan)
2. O8: `_temp_dir.startswith(_sys_tmp)` → `Path(_temp_dir).is_relative_to(_sys_tmp)`
3. O9: okuma-yolunda mkdir-kaldır / RO-guard → boş-liste (test: RO-tmp_path)
4. (ops) Y2: `_held`-stale-temizliği (release'de-kilit-kayıt-sahipliği)
5. (ops) `_split_pdf_into_chunks`-ölü-def + sabit-çift-tanım-çıkarma

Süreç-önerileri (O1/O2/O3/O4) proje-altyapısı-kararıdır — paket-işine-dokunmaz.

## aday-60 UYGULAMA (2026-11-12, "devam et"=onay) + İKİ-DÜRÜST-DÜZELTME

**Düzeltme-1 (Y2):** önceki-hükümde "is_held bizde-YOK" yazdım — YANLIŞ;
head-kesen-grep (head -8) satır-1233'teki def'i saklamış. is_held VAR ve
raporun-stale-senaryosu GERÇEK'ti. **Düzeltme-2 (Y3):** "merged'ta-def-yok"
YANLIŞ (aynı-head-kesme); merged'ta da def + __all__-girdisi + 2-docstring
vardı. Ders-kayıtı: kanıt-aramasında head-kesme/çoklu-desen-kuralı (A10-dersi
tekrarı). Bu-iki-düzeltmeyle Y2+Y3 tamamen-GERÇEK → uygulandı.

Uygulanan (19+3-replace, count-assert'li):
1. O7: _oku → except (UnicodeDecodeError, json.JSONDecodeError) →
   log.warning + _temizle_surec (desync-kurban) + None (v44 değil embed-modul)
2. O8: startswith(_sys_tmp) → Path(...).is_relative_to(_sys_tmp) (v44:23733)
3. O9: pdfchat_okuma _klasor_oku (mkdir-yok); konum_oku/konum_sil/
   tum_konumlar/yer_imleri_oku ona-geçti; 4-yazma-yolu _klasor-kaldı
4. Y2: LockManager._sahip (kilit-adı→alan-tid); acquire/try_acquire kayıt,
   release/acquire-finally SAHİP-üzerinden temizlik (çapraz-thread-doğru);
   is_held gövdesi-dokunulmadı (artık-doğru-veri-okur)
5. Y3: _split_pdf_into_chunks def ×2-dosya + MIN/MAX/CHUNK sabitleri ×2-dosya
   + merged __all__-girdisi + 5-docstring-mentionu (v44×3 + merged×2) kaldı;
   __all__-tutarlılık-kanıtı: all(hasattr(mm, n) for n in mm.__all__) True

Testler: test_bellek_aday60 (10P: O7×4 [bozuk-json→None+kurban-süreç, bozuk-
utf8, geçerli, boş], O9×2 [RO-dizin-okuma-çökmez, yazma-roundtrip], Y2×2
[çapraz-thread-defter-temiz + gerçek-akış-mirror, is_held-tutarlı], pinler,
Y3-ölü-tanım-0) + regresyon aynı-process: 59 + markdown_xss + okuma →
**21P+4S**; ruff All-checks-passed. Test-dersi: _temizle_surec sahte'sinde
stdout.close()-eksik → AttributeError (üretim-kodu-doğru'ydu).

## aday-60a DÜZELTME (2026-11-12) — Y3 çıkarması 5-test-pinini kırdı; KULLANICININ 7. KOŞUMU collect'de düştü

**Benim-hata (kayıtlı):** aday-60 pin-taramam `grep ... | head -14` ile KESTİ →
test_document_qa_coverage:17/114/196 + test_pdf_page_index_lifecycle:46 +
test_retrieval_layer_integration:45-46'daki module-level
`app./aux._split_pdf_into_chunks` pinlerini GÖRMEDİM. Kullanıcı-koşumu:
2-collect-error + pytest INTERRUPTED (gerisi-görünmeden-kesildi). Üçüncü-kez
aynı-ders → **SERT-KURAL:** (1) pin-taraması TAM-çıktı, head-SİZ; (2) desen
çoklu-form: `mod.x`, `mod,`, `setattr(mod`; (3) kaynak-def-silen-turun
kapanış-kanıtı `pytest --collect-only tests/` (0-error) ZORUNLU.

**Fix (yalnız-test-tarafı; üretim-kodu-dokunulmadı):** 3-dosya →
parametrize/gövde-pinleri `from pdfchat_chunking import
split_document_chunks`'a (tek-splitter-gerçeği); qa-retrieval'da aux-importları
kullanımda-kaldığı-için-geri-geldi (68-69 + 309). Arada-F821-ruff-yakaladı ✓.

**Kanıtlar:** TÜM-tests `--collect-only` → **3381-collected / 0-error**;
kırılan-4 + aday-59/60/xss/okuma aynı-process → **144P+6S**; ruff
All-checks-passed. Paket-yenilendi (285-dosya; test-fix dahil).

## Hijyen-üçlüsü kapanışı (2026-11-12, "devam et" = onay): O1 + O3 + Y1

- **O1 CI-yok → KAPANDI (yerel-CI ile):** `.github`-yok bilinçli-süreç-kararı
  kalır (ZIP/Drive-dağıtımı; GitHub-host-yok — Actions-koşamayacağı-için-
  anlamsız-olurdu). Yerine `scripts/ci_yerel.sh`: ruff + collect-kapısı +
  duman-batch (aynı-process kompozisyonu; env -u DISPLAY kuralı) + tam-suite
  seçeneği. Canlı-kanıt: script-kendini-koştu → ruff ✓ / collect 3396 /
  duman 94P / "CI-YEREL: YEŞİL". Kurulu-pakette-bütünlük:
  `python3 scripts/paket_dogrula.py`.
- **O3 README=changelog → KAPANDI (bölme):** README 2509-satır/153-bölüm →
  102-satır (başlık + üçlü-kapanış + 2026-11-12-zinciri; 10-bölüm) + eski-144-
  bölüm `dogrulama/README-arsiv.md`'ye BİREBİR-taşındı (teyit: bölüm-sayımı
  10+144, satır-toplamı-tutarlı). Yeni-bölümler-yine-topa-gelir; birikince-
  arşive (aday-log-deseni-kullanıcı-onaylı-kalır).
- **Y1 _send-monolit → YAPILMAMA-kararı (KAPANDI):** gözlem-gerçek ama-defect-
  değil (dr7-hükmü); 942-satır (L16672-17613) GUI-metodunda test-örtüsü-
  parçalı → 942-satır-cerrahisi-regresyon-riski >> salt-okunabilirlik-kazancı
  (aday-65-decision-deseni; 7-koşum-yeşil-stability korunur). Ters-karar-
  için-açık-kullanıcı-işi-gerekli.
