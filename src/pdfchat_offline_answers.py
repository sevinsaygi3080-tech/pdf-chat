"""Çevrimdışı ekstraktif yanıtlar (işlik 4).

Sağlayıcıya ulaşılamadığında (ağ/zaman aşımı/sunucu/limit) veya anahtar
yokken soru-cevap, üretken model çağrılmadan belgeden seçilen cümlelerle
yanıtlanır. Seçki pdfchat_extract_summary altyapısını kullanır: sayfa
dengeli, sorgu yanlılığı olan, deterministik ve yerel.
"""
from __future__ import annotations

import logging
import os

from pdfchat_extract_summary import physical_pages, select_summary, scope_text

log = logging.getLogger(__name__)

OFFLINE_MIN_CHARS = 1200
OFFLINE_MAX_CHARS = 6000


def _offline_pages(pdf_text: str, total_pages: int) -> list[str]:
    if total_pages and total_pages > 0:
        try:
            return physical_pages(pdf_text, total_pages)
        except ValueError:
            pass
    if '\f' in pdf_text:
        return pdf_text.split('\f')
    return [pdf_text]


def build_offline_answer(query: str, pdf_text: str, total_pages: int, *,
                         bm25_index=None, spacy_nlp=None,
                         max_chars: int = 3200, reason: str = '',
                         lemmatizer=None) -> str:
    """Belgeden sorgu yanlılıklı ekstraktif yanıt üretir.

    Önce mini anlama motoru (pdfchat_yerel_anlam: Zeyrek kökleri + soru-tipi
    hizalaması) denenir; hizalama boşsa eski sorgu-yanlılıklı seçkiye döner
    (davranış değişmez, yalnız akýllanır — 2026-11-09 v1 tam zincir).

    Raises:
        ValueError: Kullanılabilir çıkarılmış metin veya cümle yoksa.
    """
    text = (pdf_text or '').strip()
    if not text:
        raise ValueError('Belge metni yok; çevrimdışı yanıt oluşturulamadı.')
    try:
        from pdfchat_yerel_anlam import cevapla as _anlam_cevapla
        akilli = _anlam_cevapla(query, text, total_pages, lemmatizer=lemmatizer,
                                spacy_nlp=spacy_nlp, bm25_index=bm25_index,
                                max_chars=min(max_chars, 2400),
                                reason=reason or 'sağlayıcı kullanılamadı')
        if akilli:
            return akilli
    except Exception:
        log.debug('Mini anlama yolu atlandı; klasik seçkiye dönüldü', exc_info=True)
    pages = _offline_pages(text, total_pages)
    budget = max(OFFLINE_MIN_CHARS, min(int(max_chars), OFFLINE_MAX_CHARS))
    selection = select_summary(pages, budget, query=query or '',
                               bm25_index=bm25_index, spacy_nlp=spacy_nlp)
    header = ('◉ Çevrimdışı ekstraktif yanıt'
              f' ({reason or "sağlayıcı kullanılamadı"}).'
              ' Üretken model çağrılmadı; aşağıdaki cümleler belgeden seçildi'
              ' ve sayfa numaraları fiziksel sayfadır.')
    return header + '\n\n' + selection.context + '\n\n' + scope_text(selection)


def offline_fallback_enabled(settings: dict | None) -> bool:
    """Ayarlardan kapatılmadıkça ve PDFCHAT_OFFLINE_FALLBACK=0 değilse etkin."""
    if os.environ.get('PDFCHAT_OFFLINE_FALLBACK', '').strip() == '0':
        return False
    if not settings:
        return True
    return settings.get('offline_fallback_enabled', True) is not False


def should_fall_offline(exc: BaseException) -> bool:
    """Yalnız bağlantı/zaman aşımı/sunucu/limit sınıfı hatalarda True.

    Kimlik doğrulama ve diğer kalıcı APIError'lar çevrimdışı yanıtla
    gizlenmez; kullanıcı gerçek hatayı görür.
    """
    try:
        from pdf_chat_app_v44 import RetryableAPIError
    except Exception:
        return False
    return isinstance(exc, RetryableAPIError)
