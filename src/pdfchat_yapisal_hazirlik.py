"""PDF metnini font bilgili yapısal markdown ve başlık düzeniyle hazırlar."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path


def hazirla(path, text, pages, ocr_used=False):
    """İlk açılış ve geri yükleme için aynı, sayfa koruyan indeks metni."""
    # ── Hibrit Format: Document modeli oluştur ve text'i yapısal markdown'a çevir ──
    # Font-aware parser kullanılır — font boyutu bilgisini koruyarak
    # heading/paragraf ayrımı yapar. Document.to_markdown() ile yapısal
    # markdown üretilir ve BM25/Semantic/LLM pipeline'ına beslenir.
    import pdf_chat_app_v44 as _uygulama
    DATA_DIR = _uygulama.DATA_DIR
    _PDFChangedDuringPreparation = _uygulama._PDFChangedDuringPreparation
    _summary_physical_pages = _uygulama._summary_physical_pages
    annotate_exact_headings = _uygulama.annotate_exact_headings
    log = _uygulama.log
    reconcile_extracted_pages = _uygulama.reconcile_extracted_pages
    try:
        from merged_auxiliary_modules import (
            parse_pdf_with_font_info,
            save_document_cache,
            load_document_cache,
            PYDANTIC_AVAILABLE,
        )
        # Font parser resim tabanlı sayfaları yeniden okuyup OCR
        # metnini silebilir; OCR başarılıysa metni aynen koru.
        if PYDANTIC_AVAILABLE and not ocr_used:
            # Path metadata alone can identify stale data when same-sized
            # files retain their mtime. Use path + SHA-256 of PDF bytes.
            from pdfchat_extraction_audit import _hash_pdf
            try:
                before, content_digest = _hash_pdf(path, lambda: False)
            except (OSError, RuntimeError) as exc:
                raise _PDFChangedDuringPreparation("PDF yapısal okuma sırasında değişti veya erişilemiyor; belgeyi yeniden açın.") from exc
            pdf_hash = "sha256-" + hashlib.sha256(os.fsencode(path) + b"\0" + content_digest).hexdigest()
            cache_dir = str(Path(DATA_DIR) / 'cache' / 'documents')
            try:
                cached_doc = load_document_cache(pdf_hash, cache_dir)
                if cached_doc is None:
                    doc = parse_pdf_with_font_info(
                        pdf_path=path, source_pdf=path, pdf_hash=pdf_hash,
                    )
                else:
                    doc = cached_doc
            finally:
                # Check even if the optional parser itself fails.
                try:
                    _, final_digest = _hash_pdf(path, lambda: False, before)
                except (OSError, RuntimeError) as exc:
                    raise _PDFChangedDuringPreparation("PDF yapısal okuma sırasında değişti veya erişilemiyor; belgeyi yeniden açın.") from exc
                if final_digest != content_digest:
                    raise _PDFChangedDuringPreparation("PDF yapısal okuma sırasında değişti; belgeyi yeniden açın.")
            if cached_doc is None:
                cache_result = save_document_cache(doc, cache_dir)
                if cache_result:
                    log.info("Document modeli oluşturuldu ve cache'lendi: %d element → %s",
                             len(doc.elements), Path(cache_result).name)
                else:
                    log.info("Document modeli oluşturuldu: %d element (cache kaydedilemedi)",
                             len(doc.elements))
            else:
                log.info("Document modeli cache'den yüklendi: %d element", len(doc.elements))

            # KRİTİK: text'i Document.to_markdown() ile yapısal markdown'a çevir
            # Bu, BM25/Semantic/LLM pipeline'ının heading'leri görmesini sağlar.
            structured_pages: list[list[str]] = [[] for _ in range(pages)]
            for element in doc.elements:
                page_number = getattr(element, "page", 0)
                if 1 <= page_number <= pages and getattr(element, "type", "") != "page_break":
                    part = element.to_markdown().strip()
                    if part:
                        structured_pages[page_number - 1].append(part)
            structured_body = sum(len(part) for page_parts in structured_pages for part in page_parts)
            raw_body = len(re.sub(r"--- Sayfa \d+ ---|\s+", "", text))
            structured_text = "\f".join(
                f"--- Sayfa {i + 1} ---\n" + "\n\n".join(page_parts)
                for i, page_parts in enumerate(structured_pages)
            )
            if structured_body > 100 and structured_body >= raw_body * 0.7:
                raw_pages = _summary_physical_pages(text, pages)
                struct_pages = _summary_physical_pages(structured_text, pages)
                reconciled, replaced, uncertain = reconcile_extracted_pages(struct_pages, raw_pages)
                # Preserve raw characters on fallback pages while restoring
                # uniquely matched, whole-line font-derived heading candidates.
                headings_by_page: dict[int, list[tuple[int, str]]] = {}
                for element in doc.elements:
                    if getattr(element, "type", "") == "heading":
                        page_num = getattr(element, "page", 0)
                        if page_num in replaced:
                            headings_by_page.setdefault(page_num, []).append(
                                (getattr(element, "level", 1) or 1, getattr(element, "text", "") or ""))
                restored = 0
                for page_num, headings in headings_by_page.items():
                    reconciled[page_num - 1], count = annotate_exact_headings(
                        reconciled[page_num - 1], headings)
                    restored += count
                log.info("Ham sayfalarda eşsiz tam satır başlık adayı: %d", restored)
                text = "\f".join(f"--- Sayfa {i + 1} ---\n{page}"
                                  for i, page in enumerate(reconciled))
                log.info("Yapısal metin %d fiziksel sayfada karşılaştırıldı: %d sayfada ham metin korundu, %d sayfa belirsiz",
                         pages, len(replaced), len(uncertain))
            else:
                log.warning("Document.to_markdown() boş/kısa — read_pdf_cached metni kullanılıyor")
    except _PDFChangedDuringPreparation:
        raise
    except Exception as e:
        # Document modeli opsiyonel — hata olursa devam et
        log.debug("Document modeli oluşturma atlandı: %s", e)

    # Only already-marked headings can be moved, and only when their own
    # exact PDF line and immediate aligned body line are unambiguous.
    # OCR text does not have the original PDF glyph positions, so skip it.
    if not ocr_used:
        try:
            from pdfchat_layout_repair import repair_pdf_heading_order
            before = _summary_physical_pages(text, pages)
            corrected, moved = repair_pdf_heading_order(path, before)
            if moved:
                text = "\f".join(f"--- Sayfa {i + 1} ---\n{page}"
                                  for i, page in enumerate(corrected))
                log.info("PDF'de sayfa içi doğrulanmış başlık sırası: %d başlık", moved)
        except Exception as exc:
            log.debug("Başlık sırası denetimi atlandı: %s", exc)
    return text
