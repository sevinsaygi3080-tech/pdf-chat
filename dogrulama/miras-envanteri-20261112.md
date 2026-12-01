# Miras-envanteri (2026-11-12) — birleşik-öncesi modüller nerede yaşıyor?

Soru: uploads'taki eski dosyalarda ne vardı; içerik güncel ağaca miras alındı mı;
silmek güvenli mi? Yöntem: (1) AST ile her eski-dosyanın üst-seviye
sınıf/fonksiyon-envanteri, (2) her simgenin `merged_auxiliary_modules.py` +
`pdf_chat_app_v44.py`'de ad-varlığı, (3) src/tests/scripts içinde eski modül-
adlarına import-taraması, (4) yakın-karışımların diff'i.

## SONUÇ: 20 dosyanın HEPSİ silinebilir — hiçbir canlı-import yok

`src/ tests/ scripts/` içinde 16 eski modül-adından **hiçbirine import yok**.
Ama iki dosyanın **src'deki kopyaları canlı ve daha-yeni** (aşağıda) — uploads
kopyaları değil, src kopyaları yaşamaya devam ediyor.

## A) Tam-miras (8 dosya) — uploads'taki her simge güncel ağaçta

| Eski dosya | İçerik | Şimdi |
|---|---|---|
| advanced_processors.py | PDFProcessor (full), DOCX/EPUB/ODT/RTF Processor, EPUBToPDFConverter, register_advanced_processors | merged (header satır-6) |
| document_processor.py | DocumentData, DocumentProcessor ABC, TXT/HTML/Markdown/MultiFormat processors | merged (satır-5) |
| librarian_mode.py | TaskType, PageIntent, LibrarianPlan, LibrarianMode | merged (satır-9) |
| local_preprocessor.py | LocalPreprocessor, ThreadedLocalPreprocessor, PreprocessingResult | merged (satır-10) |
| mac_detector.py | MACDetector (+ JsonToTomlConverter) | merged:79xx bölgesi |
| multi_format_integration.py | UniversalDocumentProcessor, read_document_universal | merged (satır-7) |
| pdf_page_processor.py | PDFPageProcessor | merged (satır-10) |
| table_support - Copy.py | TableSupport (13 sembol) | merged:7671 |

## B) Kısmi-miras (8 dosya) — eksik kalanlar self-test + bilinçli-değişen-yaklaşım

| Eski dosya | Güncel-ağaçta OLMAYAN | Neden sorun-değil |
|---|---|---|
| bm25s_patch.py | `test_bm25_performance` | self-test; BM25PageIndexFast'in kendisi merged'de (satır-8) |
| semantic_search_patch.py | `_run_tests` | self-test; TurkishNormalizer/chunk/_VectorDiskCache/Engine v3 merged'de (satır-8) |
| pdf_chat_cache_patch.py | `_is_cache_valid`, `test_cache_performance` | yardımcı+self-test; önbellek v44'ün kendi mimarisine (save/load_index_to_disk + _KisitliUnpickler) evrildi |
| pdf_processor.py | `register_pdf_processor` | kayıt-çözümü register_advanced_processors'a gitti |
| multi_format_ui_integration.py | `MultiFormatUIIntegration` sınıfı | sınıf-sarmalayıcı yerine fonksiyonel-entegrasyon (log: "Multi-format UI entegrasyonu merged_auxiliary_modules içinden yüklendi"); 6/7 sembol var |
| pdf_visual_viewer.py | `_attach_optional_file_log`, `open_pdf_visual_scroll` | PdfVisualViewer + open_pdf_visual merged:8083'te tam-yeni-durumda (aday-36 cache, aday-53 doc-lock) |
| pure_python_file_converter.py | `PurePythonFileConverter` sınıfı | bilinçli-almadı: FileConverter (merged:6417) onun yerine geçti; log "PDF dönüşümü devre dışı — sadece PDF işlenecek" |
| pymupdf4llm_patch.py | `_read_with_pymupdf4llm`, `_read_with_fitz_fallback`, `get_pdf_quality_stats`, `test_pymupdf4llm_quality` | Pymupdf4llmPatch sınıfı merged:7621'de; okuma v44'ün kendi read_pdf_cached + pdfchat_fitz_compat yoluna gitti |

## C) AYRI-YAŞAYANLAR (2 dosya) — src'deki kopya CANLI ve daha-yeni

| Dosya | uploads-sürümü | src-sürümü (CANLI: v44:313 import vnlp_patch; v44:599 import zeyrek_combined) |
|---|---|---|
| vnlp_patch.py | 524 satır; genel-sürüm ("Python 3.14/Nuitka" notlu) | 525 satır; **proje-uyarlaması**: yazı-sistemi tespiti, vngrs-nlp opsiyoneli, Docker'da kapalı — daha-yeni |
| zeyrek_combined.py | 7527 satır; `lru_cache` **paylaşılan-mutable set** döndürüyordu | 7547 satır; **hata-düzeltmesi var**: `_cached_phonetic_attributes` frozenset + çağıran-başına kopya ("never hand out the shared cache value") — daha-yeni |

→ Bu ikisinin **uploads kopyalarını silin** (eski/hatalı), **src kopyalarına
dokunmayın** (paketin parçası, test-pinli).

## D) Bayat-anlık-görüntüler (3 dosya) — sadece geçmiş-değer

| Dosya | Durum |
|---|---|
| merged_auxiliary_modules.py (upload) | 10689 vs src 10739 satır; src'de tr_lower_saf (aday-9) vb. YOK → **aday-9-öncesi** kopya (1508 diff-satırı) |
| merged_auxiliary_modules-2.py | 10658 satır → onun da daha-eskisi |
| pdf_chat_app_v44.py (upload) | 16266 vs src 25007 satır → aday-30'lar-öncesi çok-eski anlık-görüntü (dış-analiz kopyası) |

## E) Kapsam-dışı not

uploads'taki diğer dosyalar (kapak_*, dizgi.py, matematik.py, gosterim_dili*.py,
tablo_denet/etiket/geri_yukle.py, ttf_font.py, yol_haritasi*.py, icindekiler.py,
yon_baslik.py, atif_denet.py, kaynak_onar.py …) pdf-chat'in değil,
**kitap-üretim projesinin** malzemesi — bu denetim dışında.

## Arşiv-uygulaması (2026-11-12, "devam et")

20 dosya + MANIFEST.sha256 + BILGI.md → `/home/user/eski-moduller-arsivi-20261112.zip`
(383.557 B, sha256 d2beff6e7034e3817446c76d019325268e9415b39f6c4e62cb555da8e8581b1f).
pdf-chat paketinin PARÇASI DEĞİLDİR (pdf-chat ağacı dışında durur, package_final
dokunmaz). src/'deki canlı vnlp_patch/zeyrek_combined kopyalarına dokunulmadı.

## Tavsiye

- pdf-chat klasörünüzde bu 20 eski dosyayı tutmanız gerekmiyor: miras ya
  tamamen (A) ya bilinçli-kararla (B) güncel ağaçta; C'nin canlısı zaten src'de;
  D yalnız geçmiş-değer. Tutarlılık için "ihtiyaç-halinde" tek arşiv-zip
  (+MANIFEST) yeterli — güncel paket zaten Drive'da pinli.
- Tek-dikkat: C'deki iki dosyayı **src/**'den asla silmeyin; uploads
  kopyalarıyla karıştırmayın (src daha-yeni, upload daha-eski/hatalı).
