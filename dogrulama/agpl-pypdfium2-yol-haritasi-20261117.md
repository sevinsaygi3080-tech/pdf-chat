# AGPL'den bağımsızlık yol-haritası: fitz → pypdfium2 (2026-11-17; plan-belgesi — YAMA-DEĞİL)

**Amaç:** PyMuPDF (AGPL-3.0) bağımlılığını kaldırarak kapalı-ticari-dağıtım
yolunu açmak. Bu belge planlama-kanıtıdır; kimse-yama-yapmadı. Karar-girişi:
ticari-hazirlik-değerlendirmesindeki-E1-(AGPL)-maddesi.

## 1. Mevcut-durum-kanıtı (AST/grep; 2026-11-17)

- requirements.txt: `PyMuPDF>=1.24,<2` (import-adı: fitz; src'de-26-çağrı-noktası:
  v44-29-+merged-30-satır-mention; ayırt-edilecek-API-yüzeyi-ÇOK-KÜÇÜK):
  - `fitz.open` ×12 (doküman-açma; load/session/HTML-dönüşüm/compare-yolları)
  - `fitz.TEXT_PRESERVE_WHITESPACE` ×4, `fitz.TEXT_DEHYPHENATE` ×4 (metin-flags)
  - `fitz.Rect` ×3 (vurgu/seçim-geometrisi), `fitz.Matrix` ×1 (render-zoom)
  - `fitz.FileDataError`, `fitz.EmptyFileError` (istisna-çevirisi)
- **pypdfium2-ZATEN-VAR:** aday-82 (EVRE-B) görsel-render-yolunda
  (v44-L15688+; tüm-çağrılar-`_PDFIUM_REND_KILIDI`-altında-desen-kanıtlı);
  requirements-test-eklenmiş; venv'de-kurulu.
- **Bağlama-katmanı-mimaride-hazır:** `src/pdfchat_fitz_compat.py`
  (fitz-uyum-katmanı-—-göçün-merkez-kaplama-noktası).
- alternatif-PDF-lib: pypdf (metin-sınırlı), poppler/pdf2image (wheel-dışı).

## 2. Faz-planı (en-küçük-güvenli-önce; her-faz-koşum+kanıt-zorunlu)

| Faz | Kapsam | Not / risk |
|---|---|---|
| F0 | fitz-API-envanteri-sabitlenir (test: import-surface-pini) | bu-belge |
| F1 | `fitz.open`×12 → `pdfium.PdfDocument`; FileDataError/EmptyFileError-çevirisi fitz_compat-tek-kapıda | istisna-anlamları-parite-testi |
| F2 | metin-çekirdeği: get_text("text"/"dict", flags) → TextPage.get_text_range/bounded | DEHYPHENATE-karşılığı-yok → küçük-ayrışma-farkları; 88c-başlık-eşik-paritesi |
| F3 | görsel-render: get_pixmap(Matrix(zoom)) → pdfium-render(scale)+PIL-→PNG | aday-82-deseni-reuse (kolay) |
| F4 | Rect/Matrix-geometri: vurgu/seçim-kutuları | **koordinat-kökeni-farkı:** PDF-origin-alt-sol vs fitz-üst-sol → y-flip-kanıt-testi-ŞART (88a/89c-seçim-formülleri) |
| F5 | test-parite-süiti: render-hash + metin-karşılaştırma (aday-82-EVRE-B-altyapısı-jenerikleşir) | her-fazin-kapanış-kanıtı |
| F6 | fitz-requirements'tan-ÇIKARMA + fitz_compat-katmanı-son-durum + LICENSE-kararı-girişi | paket-kararı |

**Kapsam-dışı-(fitz'e-dokunmayan):** EPUB/DOCX/ODT/RTF-yolları-(EbookLib/python-docx-zaten-bağımsız); OCR-(tesseract-poppler-yol)-(PDFCHAT_OCR_DPI-katmanı).

## 3. Başarı-ölçütü

`grep -rn "import fitz\|from fitz" src/` → 0; koşum-HEADLESS+TAM-XVFB-0F;
görsel-parite-(aday-82-EVRE-B-hash-altyapısı)-≥-mevcut-başarı-oranı;
requirements'ta-PyMuPDF-yok.

## 4. Karar-noktaları (kullanıcıya)

- (a) F1-F6-sırası-onayı (her-faz-ayrı-aday-turu).
- (b) F6-sonrası-LICENSE-stratejisi-(aşağıdaki-ticari-hazirlik-belgesi-E2).

## 5. Son-not (2026-11-17; ek-fazlar F7+F8 tamamlandı)
F6-sonrası kullanıcı-kararlarıyla iki ek faz yapıldı: **F7** — lisans-katmanı
(özel-ticari EULA taslağı LICENSE; THIRD_PARTY_NOTICES.md paket-meta-
verilerinden üretim; bulgu: EbookLib AGPLv3+ → isteğe-bağlıya taşındı —
zorunlu-ağaç AGPL-sız). **F8** — fitz-importlu 21 modülün 19'una modül-
seviyesi kapı-çağrısı (standalone-import'ta da motor-seçimi; v44-akış-
davranışı değişmedi). Kapatılan-yol-haritası: F1→F6-+F7-+F8.
