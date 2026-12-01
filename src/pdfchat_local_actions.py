"""PDF üzerinde açık komutlarla, dil/embedding modeli veya ağ kullanmadan işlemler."""
from __future__ import annotations
import ast
import hashlib
import operator
from itertools import islice
from array import array
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext
from pathlib import Path
import re

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()


@dataclass(frozen=True)
class LocalAction:
    kind: str
    value: str = ''


@dataclass(frozen=True)
class LocalResult:
    text: str
    pages: tuple[int, ...] = ()


# Yorum/özet isteyen sorular yerel kesin komut olarak sınıflandırılmaz.
_PAGE = re.compile(
    r"(?:(?:sayfa|sf\.?|page)\s*(\d+)(?:\s*[-:]?\s*(?:göster|goster|yaz|getir|aç|ac))?"
    r"|(\d+)\s*\.?\s*(?:sayfayı|sayfayi|sayfa|sayfasını|sayfasini)\s*(?:göster|goster|yaz|getir|aç|ac))\s*[.!]?", re.I)
_RANGE = re.compile(
    r"(?:(?:sayfa|sf\.?)\s*(\d+)\s*[-–]\s*(\d+)(?:\s*(?:göster|goster|yaz|getir))?"
    r"|(\d+)\s*[-–]\s*(\d+)\s*\.?\s*(?:sayfaları|sayfalari|sayfa)\s*(?:göster|goster|yaz|getir))\s*[.!]?", re.I)
_QUOTED = re.compile(r'''(?:belgede\s+)?["“'](.+?)["”']\s*(?:kelimesini\s+|ifadesini\s+)?(?:ara|bul)\s*[.!]?''', re.I)
_PREFIX = re.compile(r"(?:belgede\s+)?(ara|bm25|hesapla|sayfalar|say)\s*:\s*(.+?)\s*", re.I)
_COMMANDS: tuple[tuple[str, str, str], ...] = (
    (r'yerel\s+(?:yardım|komutlar|araçlar)', 'help', ''),
    (r'(?:yerel\s+)?(?:sayfa\s+eşleştirmesi|sayfa\s+numaraları)', 'folio_inventory', ''),
    (r'(?:yerel\s+)?tablo\s+(?:bağlantıları|bağlantılarını)(?:\s+(?:göster|listele))?', 'table_links', ''),
    (r'(?:yerel\s+)?dipnot\s+adayları(?:\s+(?:göster|listele))?', 'note_context', ''),
    (r'(?:yerel\s+)?şekil\s+ve\s+tablo\s+göndermeleri(?:\s+(?:göster|listele))?', 'crossrefs', ''),
    (r'(?:yerel\s+)?içindekiler\s+adayları(?:\s+(?:göster|listele))?', 'navigation_contents', ''),
    (r'(?:yerel\s+)?pdf\s+iç\s+bağlantıları(?:\s+(?:göster|listele))?', 'navigation_links', ''),
    (r'(?:yerel\s+)?(?:atıf(?:ları)?(?:\s+ve\s+kaynakça)?\s+(?:denetimi|denetle|listele)|kaynakça\s+adayları)', 'citation_inventory', ''),
    (r'(?:yerel\s+)?(?:metin|çıkarım)\s+(?:karşılaştırması|karşılaştır|denetimi|denetle)', 'extraction_audit', ''),
    (r'(?:yerel\s+)?karakter\s+denetimi(?:\s+(?:göster|yap))?', 'text_quality', ''),
    (r'(?:yerel\s+özet|yerel\s+olarak\s+özetle|belgeyi\s+yerel\s+özetle)', 'extract_summary', ''),
    (r'(?:bu\s+)?(?:pdf|belge)(?:nin)?\s+kaç\s+sayfa(?:sı|si)?(?:\s+var)?', 'stats', 'pages'),
    (r'(?:toplam\s+)?sayfa\s+sayısı', 'stats', 'pages'),
    (r'(?:belgenin\s+)?(?:kelime|sözcük)\s+sayısı', 'stats', 'words'),
    (r'(?:belgenin\s+)?karakter\s+sayısı', 'stats', 'chars'),
    (r'(?:belge|pdf)\s+(?:istatistikleri|istatistiği|istatistik)', 'stats', 'all'),
    (r'(?:belge|pdf)\s+(?:üstverisi|üst\s+verisi|metadata|bilgileri)', 'metadata', ''),
    (r'(?:belge|pdf)\s+yer\s+imleri(?:ni)?(?:\s+(?:listele|göster))?', 'toc', ''),
    (r'yer\s+imleri(?:ni)?(?:\s+(?:listele|göster))?', 'toc', ''),
    (r'(?:belgedeki\s+)?başlık(?:lar|ları)(?:\s+(?:listele|göster))?', 'headings', ''),
    (r'(?:belgedeki\s+)?tablolar(?:ı)?(?:\s+(?:listele|göster|çıkar))?', 'tables', ''),
    (r'(?:belgedeki\s+)?(?:e-posta|eposta|e-mail|epostaları|e-postaları|e-postalar)(?:\s+(?:listele|göster|çıkar))?', 'candidates', 'email'),
    (r'(?:belgedeki\s+)?(?:tarih|tarihleri|tarihler)(?:\s+(?:listele|göster|çıkar))?', 'candidates', 'date'),
    (r'(?:belgedeki\s+)?(?:telefon|telefonları|telefonlar)(?:\s+(?:listele|göster|çıkar))?', 'candidates', 'phone'),
    (r'(?:belgedeki\s+)?(?:bağlantı|bağlantıları|bağlantılar|url(?:ler)?|linkler)(?:\s+(?:listele|göster|çıkar))?', 'candidates', 'url'),
    (r'(?:belgedeki\s+)?(?:sayılar|sayıları)(?:\s+(?:listele|göster|çıkar))?', 'candidates', 'number'),
)


def _printed_page_scope(query: str) -> bool:
    # Never turn an explicitly printed-page question into a physical-page
    # request merely because the two words are separated by other text.
    return bool(re.search(r'\b(?:basılı|basili)\b', query, re.I) and
                re.search(r'\bsayfa\w*', query, re.I))


def parse_local_action(query: str) -> LocalAction | None:
    q = query.strip()
    window_context = re.fullmatch(r'(?:yerel\s+)?pdf\s+pencere\s+fark\s+bağlamı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if window_context:
        page, af, al, bf, bl, candidate, digest = window_context.groups()
        if (1 <= int(af) <= int(al) and int(al)-int(af)+1 <= 300 and
                1 <= int(bf) <= int(bl) and int(bl)-int(bf)+1 <= 300 and int(candidate) >= 1):
            return LocalAction('two_pdf_window_context', f'{page}|{af}-{al}|{bf}-{bl}|{candidate}|{digest.lower()}')
        return LocalAction('two_pdf_window_context_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+pencere\s+fark\s+bağlamı\b', q, re.I):
        return LocalAction('two_pdf_window_context_help')
    window_line = re.fullmatch(r'(?:yerel\s+)?pdf\s+pencere\s+fark\s+satırı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if window_line:
        page, af, al, bf, bl, candidate, first, last, digest = window_line.groups()
        if (1 <= int(af) <= int(al) and int(al)-int(af)+1 <= 300 and
                1 <= int(bf) <= int(bl) and int(bl)-int(bf)+1 <= 300 and int(candidate) >= 1 and
                1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 2000):
            return LocalAction('two_pdf_window_line_slice', f'{page}|{af}-{al}|{bf}-{bl}|{candidate}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_window_line_slice_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+pencere\s+fark\s+satırı\b', q, re.I):
        return LocalAction('two_pdf_window_line_slice_help')
    window_cont = re.fullmatch(r'(?:yerel\s+)?pdf\s+sayfa\s+pencere\s+devamı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if window_cont:
        page, af, al, bf, bl, first, last, digest = window_cont.groups()
        if (1 <= int(af) <= int(al) and int(al)-int(af)+1 <= 300 and
                1 <= int(bf) <= int(bl) and int(bl)-int(bf)+1 <= 300 and
                1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 20):
            return LocalAction('two_pdf_window_continuation', f'{page}|{af}-{al}|{bf}-{bl}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_window_continuation_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+sayfa\s+pencere\s+devamı\b', q, re.I):
        return LocalAction('two_pdf_window_continuation_help')
    page_window = re.fullmatch(r'(?:yerel\s+)?pdf\s+sayfa\s+pencere\s+farkı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*', q, re.I)
    if page_window:
        page, af, al, bf, bl = page_window.groups()
        if (1 <= int(af) <= int(al) and int(al)-int(af)+1 <= 300 and
                1 <= int(bf) <= int(bl) and int(bl)-int(bf)+1 <= 300):
            return LocalAction('two_pdf_page_window_diff', f'{page}|{af}-{al}|{bf}-{bl}')
        return LocalAction('two_pdf_page_window_diff_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+sayfa\s+pencere\s+farkı\b', q, re.I):
        return LocalAction('two_pdf_page_window_diff_help')
    context_line = re.fullmatch(r'(?:yerel\s+)?pdf\s+fark\s+çevresi\s+satırı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if context_line:
        page, candidate, number, first, last, digest = context_line.groups()
        if int(candidate) >= 1 and int(number) >= 1 and 1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 2000:
            return LocalAction('two_pdf_context_line_slice', f'{page}|{candidate}|{number}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_context_line_slice_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+fark\s+çevresi\s+satırı\b', q, re.I):
        return LocalAction('two_pdf_context_line_slice_help')
    block_continuation = re.fullmatch(r'(?:yerel\s+)?pdf\s+fark\s+bloğu\s+devamı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([12])\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if block_continuation:
        page, candidate, source, first, last, digest = block_continuation.groups()
        if int(candidate) >= 1 and 1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 10:
            return LocalAction('two_pdf_block_continuation', f'{page}|{candidate}|{source}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_block_continuation_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+fark\s+bloğu\s+devamı\b', q, re.I):
        return LocalAction('two_pdf_block_continuation_help')
    diff_block = re.fullmatch(r'(?:yerel\s+)?pdf\s+fark\s+bloğu\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if diff_block:
        page, candidate, digest = diff_block.groups()
        if int(candidate) >= 1:
            return LocalAction('two_pdf_diff_block', f'{page}|{candidate}|{digest.lower()}')
        return LocalAction('two_pdf_diff_block_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+fark\s+bloğu\b', q, re.I):
        return LocalAction('two_pdf_diff_block_help')
    diff_context = re.fullmatch(r'(?:yerel\s+)?pdf\s+fark\s+bağlamı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if diff_context:
        page, candidate, digest = diff_context.groups()
        if int(candidate) >= 1:
            return LocalAction('two_pdf_diff_context', f'{page}|{candidate}|{digest.lower()}')
        return LocalAction('two_pdf_diff_context_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+fark\s+bağlamı\b', q, re.I):
        return LocalAction('two_pdf_diff_context_help')
    diff_line = re.fullmatch(r'(?:yerel\s+)?pdf\s+fark\s+satırı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if diff_line:
        page, candidate, first, last, digest = diff_line.groups()
        if int(candidate) >= 1 and 1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 2000:
            return LocalAction('two_pdf_line_slice', f'{page}|{candidate}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_line_slice_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+fark\s+satırı\b', q, re.I):
        return LocalAction('two_pdf_line_slice_help')
    continuation = re.fullmatch(r'(?:yerel\s+)?pdf\s+sayfa\s+farkı\s*:\s*([0-9]{1,6})\s*\|\s*([0-9]{1,6})\s*-\s*([0-9]{1,6})\s*\|\s*([0-9a-fA-F]{64})\s*', q, re.I)
    if continuation:
        page, first, last, digest = continuation.groups()
        if 1 <= int(first) <= int(last) and int(last)-int(first)+1 <= 20:
            return LocalAction('two_pdf_page_diff', f'{page}|{first}-{last}|{digest.lower()}')
        return LocalAction('two_pdf_page_diff_help')
    page_diff = re.fullmatch(r'(?:yerel\s+)?pdf\s+sayfa\s+farkı\s*:\s*([0-9]{1,6})\s*[.!]?', q, re.I)
    if page_diff:
        return LocalAction('two_pdf_page_diff', page_diff.group(1))
    if re.match(r'^(?:yerel\s+)?pdf\s+sayfa\s+farkı\b', q, re.I):
        return LocalAction('two_pdf_page_diff_help')
    if re.fullmatch(r'(?:yerel\s+)?pdf\s+metinlerini\s+karşılaştır\s*[.!]?', q, re.I):
        return LocalAction('two_pdf_compare')
    if re.match(r'^(?:yerel\s+)?pdf\s+metinlerini\s+karşılaştır\b', q, re.I):
        return LocalAction('two_pdf_compare_help')
    payload_preview = re.fullmatch(r'ocr\s+dizininden\s+istemi\s+önizle\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*(.*?)\s*',q,re.I)
    if payload_preview:
        a,b,question=payload_preview.group(1),payload_preview.group(2) or payload_preview.group(1),payload_preview.group(3).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_pages_payload_preview',a+'-'+b+'|'+question)
        return LocalAction('ocr_index_pages_payload_preview_help')
    if re.match(r'^ocr\s+dizininden\s+istemi\s+önizle\b',q,re.I):
        return LocalAction('ocr_index_pages_payload_preview_help')
    verified = re.fullmatch(r'ocr\s+dizininden\s+doğrula\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*([0-9a-fA-F]{64})\s*\|\s*(.*?)\s*',q,re.I)
    if verified:
        a,b,digest,question=verified.group(1),verified.group(2) or verified.group(1),verified.group(3).lower(),verified.group(4).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_pages_verified',a+'-'+b+'|'+digest+'|'+question)
        return LocalAction('ocr_index_pages_verified_help')
    if re.match(r'^ocr\s+dizininden\s+doğrula\b',q,re.I):
        return LocalAction('ocr_index_pages_verified_help')
    preview = re.fullmatch(r'ocr\s+dizininden\s+önizle\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*(.*?)\s*',q,re.I)
    if preview:
        a,b,question=preview.group(1),preview.group(2) or preview.group(1),preview.group(3).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_pages_preview',a+'-'+b+'|'+question)
        return LocalAction('ocr_index_pages_preview_help')
    if re.match(r'^ocr\s+dizininden\s+önizle\b',q,re.I):
        return LocalAction('ocr_index_pages_preview_help')
    target_question = re.fullmatch(r'ocr\s+dizininden\s+sor\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*(.*?)\s*',q,re.I)
    if target_question:
        a,b,question=target_question.group(1),target_question.group(2) or target_question.group(1),target_question.group(3).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_pages_question',a+'-'+b+'|'+question)
        return LocalAction('ocr_index_pages_help')
    if re.match(r'^ocr\s+dizininden\s+sor\b',q,re.I):
        return LocalAction('ocr_index_pages_help')
    triage = re.fullmatch(r'(?:yerel\s+)?pdf\s+ocr\s+adayları(?:\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?)?\s*[.!]?',q,re.I)
    if triage:
        import unicodedata
        if any(unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') for c in q):
            return LocalAction('ocr_triage_help')
        first,last=triage.group(1),triage.group(2)
        return LocalAction('ocr_triage',first+'-'+(last or first) if first else '')
    if re.match(r'^(?:yerel\s+)?pdf\s+ocr\s+adayları\b',q,re.I):
        return LocalAction('ocr_triage_help')
    text_ocr = re.fullmatch(r'(?:yerel\s+)?pdf\s+ocr\s+kapsamı(?:\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?)?\s*[.!]?',q,re.I)
    if text_ocr:
        import unicodedata
        if any(unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') for c in q):
            return LocalAction('text_ocr_coverage_help')
        first,last=text_ocr.group(1),text_ocr.group(2)
        return LocalAction('text_ocr_coverage',first+'-'+(last or first) if first else '')
    if re.match(r'^(?:yerel\s+)?pdf\s+ocr\s+kapsamı\b',q,re.I):
        return LocalAction('text_ocr_coverage_help')
    quote_sources = re.fullmatch(r'(?:yerel\s+)?alıntı\s+kaynaklarını\s+karşılaştır\s*:\s*(.*?)\s*',q,re.I)
    if quote_sources:
        quote=quote_sources.group(1).strip()
        from pdfchat_ocr_quote_audit import _valid_quote
        import unicodedata
        single_line=not any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in q)
        return LocalAction('quote_sources_compare',quote) if single_line and _valid_quote(quote) else LocalAction('quote_sources_compare_help')
    if re.match(r'^(?:yerel\s+)?alıntı\s+kaynaklarını\s+karşılaştır\b',q,re.I):
        return LocalAction('quote_sources_compare_help')
    native_quote = re.fullmatch(r'(?:yerel\s+)?pdf\s+metninde\s+alıntı\s+ara\s*:\s*(.*?)\s*',q,re.I)
    if native_quote:
        quote=native_quote.group(1).strip()
        from pdfchat_ocr_quote_audit import _valid_quote
        import unicodedata
        single_line=not any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in q)
        return LocalAction('pdf_quote_search',quote) if single_line and _valid_quote(quote) else LocalAction('pdf_quote_search_help')
    if re.match(r'^(?:yerel\s+)?pdf\s+metninde\s+alıntı\s+ara\b',q,re.I):
        return LocalAction('pdf_quote_search_help')
    quote_audit = re.fullmatch(r'(?:yerel\s+)?ocr\s+alıntısını\s+denetle\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*(.*?)\s*',q,re.I)
    if quote_audit:
        first,last,quote=quote_audit.group(1),quote_audit.group(2) or quote_audit.group(1),quote_audit.group(3).strip()
        from pdfchat_ocr_quote_audit import _valid_quote
        import unicodedata
        single_line=not any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in q)
        return LocalAction('ocr_index_quote',first+'-'+last+'|'+quote) if single_line and _valid_quote(quote) else LocalAction('ocr_index_quote_help')
    if re.match(r'^(?:yerel\s+)?ocr\s+alıntısını\s+denetle\b',q,re.I):
        return LocalAction('ocr_index_quote_help')
    quote_search = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizininde\s+alıntı\s+ara\s*:\s*(.*?)\s*',q,re.I)
    if quote_search:
        quote=quote_search.group(1).strip()
        from pdfchat_ocr_quote_audit import _valid_quote
        import unicodedata
        single_line=not any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in q)
        return LocalAction('ocr_index_quote_search',quote) if single_line and _valid_quote(quote) else LocalAction('ocr_index_quote_search_help')
    if re.match(r'^(?:yerel\s+)?ocr\s+dizininde\s+alıntı\s+ara\b',q,re.I):
        return LocalAction('ocr_index_quote_search_help')
    coverage_map = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizin(?:i)?\s+haritası(?:\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?)?\s*[.!]?',q,re.I)
    if coverage_map:
        first,last=coverage_map.group(1),coverage_map.group(2)
        return LocalAction('ocr_index_map', f'{first}-{last or first}' if first else '')
    if re.match(r'^(?:yerel\s+)?ocr\s+dizin(?:i)?\s+haritası\b',q,re.I):
        return LocalAction('ocr_index_map_help')
    if re.fullmatch(r'(?:yerel\s+)?ocr\s+dizin(?:i)?\s+(?:denetimi|denetle)\s*[.!]?',q,re.I):
        return LocalAction('ocr_index_audit')
    if re.match(r'^(?:yerel\s+)?ocr\s+dizin(?:i)?\s+(?:denetimi|denetle)\b',q,re.I):
        return LocalAction('ocr_index_audit_help')
    compare = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizin(?:i)?\s+karşılaştır\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*', q, re.I)
    if compare:
        first,last=compare.group(1),compare.group(2) or compare.group(1)
        return LocalAction('ocr_index_compare',first+'-'+last)
    if re.match(r'^(?:yerel\s+)?ocr\s+dizin(?:i)?\s+karşılaştır\b', q, re.I):
        return LocalAction('ocr_index_compare_help')
    indexed_question = re.fullmatch(r'ocr\s+dizinine\s+sor\s*:\s*(.*?)\s*', q, re.I)
    if indexed_question:
        question = indexed_question.group(1).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_question',question)
        return LocalAction('ocr_index_question_help')
    if re.match(r'^ocr\s+dizinine\s+sor\b', q, re.I):
        return LocalAction('ocr_index_question_help')
    evidence = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizininde\s+kanıt\s+ara\s*:\s*(.*?)\s*', q, re.I)
    if evidence:
        question=evidence.group(1).strip()
        if 1<=len(question)<=500 and not any(ord(c)<32 or ord(c)==127 for c in question):
            return LocalAction('ocr_index_rank',question)
        return LocalAction('ocr_index_rank_help')
    if re.match(r'^(?:yerel\s+)?ocr\s+dizininde\s+kanıt\s+ara\b', q, re.I):
        return LocalAction('ocr_index_rank_help')
    indexed = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizininde\s+ara\s*:\s*(.*?)\s*', q, re.I)
    if indexed:
        term=indexed.group(1).strip()
        if 1<=len(term)<=100 and not any(ord(c)<32 or ord(c)==127 for c in term):
            return LocalAction('ocr_index_search',term)
        return LocalAction('ocr_index_help')
    if re.match(r'^(?:yerel\s+)?ocr\s+dizininde\s+ara(?:\s*:|\s*$)', q, re.I):
        return LocalAction('ocr_index_help')
    if re.fullmatch(r'(?:yerel\s+)?ocr\s+dizini\s+oluştur\s*[.!]?', q, re.I):
        return LocalAction('ocr_index_build')
    build_range = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizini\s+oluştur\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*',q,re.I)
    if build_range:
        first,last=build_range.group(1),build_range.group(2) or build_range.group(1)
        return LocalAction('ocr_index_build_range',first+'-'+last)
    if re.match(r'^(?:yerel\s+)?ocr\s+dizini\s+oluştur\b',q,re.I):
        return LocalAction('ocr_index_build_help')
    if re.fullmatch(r'(?:yerel\s+)?ocr\s+dizin\s+durumu\s*[.!]?', q, re.I):
        return LocalAction('ocr_index_status')
    if re.fullmatch(r'(?:yerel\s+)?ocr\s+dizini\s+hatalarını\s+sıfırla\s*[.!]?', q, re.I):
        return LocalAction('ocr_index_reset')
    reset_range = re.fullmatch(r'(?:yerel\s+)?ocr\s+dizini\s+hatalarını\s+sıfırla\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*',q,re.I)
    if reset_range:
        first,last=reset_range.group(1),reset_range.group(2) or reset_range.group(1)
        return LocalAction('ocr_index_reset_range',first+'-'+last)
    if re.match(r'^(?:yerel\s+)?ocr\s+dizini\s+hatalarını\s+sıfırla\b',q,re.I):
        return LocalAction('ocr_index_reset_help')
    if re.fullmatch(r'(?:yerel\s+)?ocr\s+dizinini\s+sil\s*[.!]?', q, re.I):
        return LocalAction('ocr_index_delete')
    question = re.fullmatch(r'ocr\s+sor\s*:\s*([0-9]{1,6})\s*\|\s*(.*?)\s*', q, re.I)
    if question:
        page, text = question.group(1), question.group(2).strip()
        if 1 <= len(text) <= 1000 and not any(ord(c)<32 or ord(c)==127 for c in text):
            return LocalAction('ocr_question',page+'|'+text)
        return LocalAction('ocr_question_help')
    if re.match(r'^ocr\s+sor(?:\s*:|\s*$)', q, re.I):
        return LocalAction('ocr_question_help')
    search = re.fullmatch(r'(?:yerel\s+)?ocr\s+ara\s*:\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*\|\s*(.*?)\s*', q, re.I)
    if search:
        a, b, term = search.group(1), search.group(2) or search.group(1), search.group(3).strip()
        if 1<=len(term)<=100 and not any(ord(c)<32 or ord(c)==127 for c in term):
            return LocalAction('ocr_search',f'{a}-{b}|{term}')
        return LocalAction('ocr_search_help')
    if re.match(r'^(?:yerel\s+)?ocr\s+ara(?:\s*:|\s*$)', q, re.I):
        return LocalAction('ocr_search_help')
    ocr = re.fullmatch(r'(?:yerel\s+)?ocr\s+karşılaştır\s*:\s*([0-9]{1,6})\s*[.!]?\s*', q, re.I)
    if ocr:
        return LocalAction('ocr_compare', ocr.group(1))
    if re.match(r'^(?:yerel\s+)?ocr\s+karşılaştır(?:\s*:|\s*$)', q, re.I):
        return LocalAction('ocr_help')
    printed = re.fullmatch(r'(?:basılı|basili)\s+sayfa\s*:?\s*([0-9]{1,6}|[IVXLCDMivxlcdm]{1,15})\s*[.!?]?', q, re.I)
    if printed:
        return LocalAction('folio_printed', printed.group(1))
    label = re.fullmatch(r'(?:pdf\s+etiketi|pdf\s+sayfa\s+etiketi)\s*:\s*(.+?)\s*', q, re.I)
    if label:
        value = label.group(1).strip()
        if len(value) >= 2 and value[0] in ('\"', "'") and value[-1] == value[0]:
            value = value[1:-1]  # quoted leading/trailing spaces are significant
        if 1 <= len(value) <= 200 and not any(c in value for c in ('\n','\r','\x00')):
            return LocalAction('folio_label', value)
        return LocalAction('folio_help')
    if _printed_page_scope(q) or re.search(r'\bpdf\s+(?:sayfa\s+)?etiketi\b', q, re.I):
        return LocalAction('folio_help')
    # Yapılandırılmış sayfa metni aralığı. Bozuk biçim de çevrimiçine
    # düşmez; kullanıcıya yerel komutun biçimi ve sınırları gösterilir.
    page_slice = re.fullmatch(
        r"sayfa\s+([0-9]{1,6})\s+metni\s*:\s*([0-9]{1,12})\s*[-–—]\s*([0-9]{1,12})(?:\s*\|\s*([0-9a-f]{64}))?\s*", q, re.I)
    if page_slice:
        page, first, last, digest = page_slice.groups()
        return LocalAction('page_text_slice', '|'.join((page, first, last) + ((digest.lower(),) if digest else ())))
    if re.match(r'^sayfa\s+[0-9]+\s+metni\s*:', q, re.I):
        return LocalAction('page_text_slice_help')
    # Doğrudan sayfa metni isteyen açık aralıklar yerelde karşılanır.
    # Yorum/özet/karşılaştırma içeren karma sorular bu kalıba girmez.
    full_range = re.fullmatch(
        r"(?:(?:sayfa|sf\.?)\s*(\d{1,6})\s*[-–—]\s*(\d{1,6})\s+arasında(?:\s+yer\s+alan)?|"
        r"(\d{1,6})\s*[-–—]\s*(\d{1,6})\s*\.?\s*sayfalar(?:ın|daki|ı)?(?:\s+arasında(?:\s+yer\s+alan)?)?|"
        r"sayfa\s*(\d{1,6})\s*[-–—]\s*(\d{1,6})(?:['’]?(?:nın|nin|nün|nun))?\s+met(?:in|n)(?:ini|lerini))"
        r"\s+(?:(?:metnin|metinlerin|metni|metin)\s+)?tamamını\s+(?:metin\s+olarak\s+)?(?:buraya\s+)?(?:aktar|yaz|göster|getir)\s*[.!]?|"
        r"sayfa\s*(\d{1,6})\s*[-–—]\s*(\d{1,6})(?:['’]?(?:nın|nin|nün|nun))?\s+met(?:in|n)(?:ini|lerini)\s+"
        r"(?:buraya\s+)?(?:aktar|yaz|göster|getir|kopyala)\s*[.!]?", q, re.I)
    if full_range:
        g = full_range.groups()
        first, last = next((g[i], g[i + 1]) for i in (0, 2, 4, 6) if g[i])
        return LocalAction('range_full', first + '-' + last)
    # Exact page reproduction is a local read, not a generative API request.
    # "sayfa 55 metnini yaz" gibi doğal ifadeler da tam sayfa aktarımıdır;
    # BM25 seçkisine düşürmemek için burada yakalanır (2026-11-09 bildirimi:
    # tanınmayan ifade arama yanıtıyla karışıyordu).
    full = re.fullmatch(
        r"(?:(\d+)\s*\.?\s*sayfa(?:nın|sının|nin|sinin)?\s+(?:tamamını|metnini)|"
        r"sayfa\s*(\d+)(?:['’]?(?:nın|nin|nün|nun|ın|in|ün|un))?\s+(?:tamamını|metnini))"
        r"\s+(?:buraya\s+)?(?:metin\s+olarak\s+)?(?:yaz|göster|ver|getir|aktar|kopyala)\s*[.!]?", q, re.I)
    if full:
        return LocalAction('page', next(g for g in full.groups() if g))
    # Sayfa-hedefli tablo gösterimi: 'sayfa 55'teki tabloyu göster',
    # '55. sayfadaki tabloları yaz', 'sayfa 3-4 tablolarını listele'.
    # Belgelik 'tabloları göster' (ilk 50 sayfa/5 tablo) yerinde kalır.
    tablo = re.fullmatch(
        r"(?:(?:sayfa|sf\.?)\s*(\d{1,6})(?:\s*[-–—]\s*(\d{1,6}))?(?:['’]?(?:nın|nin|daki|deki|teki|tadaki))?\s+tablo(?:lar)?(?:sunu|unu|larını|yu|yü|ı|i|u|ü)?|"
        r"(\d{1,6})\s*\.?\s*sayfa(?:nın|sının|nin|sinin|daki|deki)?\s+tablo(?:lar)?(?:sunu|unu|larını|yu|yü|ı|i|u|ü)?)\s+"
        r"(?:bana\s+)?(?:göster|yaz|listele|çıkar|getir|ver)\s*[.!]?", q, re.I)
    if tablo:
        if tablo.group(3):
            first = last = tablo.group(3)
        else:
            first = tablo.group(1)
            last = tablo.group(2) or tablo.group(1)
        return LocalAction('page_tables', f'{first}-{last}')
    m = _RANGE.fullmatch(q)
    if m:
        a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        return LocalAction('range', f'{a}-{b}')
    m = _PAGE.fullmatch(q)
    if m:
        return LocalAction('page', m.group(1) or m.group(2))
    m = _QUOTED.fullmatch(q)
    if m:
        term = m.group(1).strip()
        if 1 <= len(term) <= 200 and '\n' not in term and '\r' not in term:
            return LocalAction('search', term)
    m = re.fullmatch(r'(?:yerel\s+)?gönderme\s+ara\s*:\s*(.*?)\s*', q, re.I)
    if m:
        from pdfchat_crossrefs import parse_query
        value=m.group(1)
        return LocalAction('crossrefs',value) if len(value)<=100 and parse_query(value) else LocalAction('crossrefs_help')
    m = re.fullmatch(r'(?:yerel\s+)?dipnot\s+ara\s*:\s*([0-9]{1,4})\s*', q, re.I)
    if m and int(m.group(1)) > 0:
        return LocalAction('note_context', m.group(1))
    if re.match(r'^(?:yerel\s+)?dipnot\s+ara\s*:', q, re.I):
        return LocalAction('note_help')
    m = re.fullmatch(r'(?:atıf|kaynakça)\s+ara\s*:\s*(.+?)\s*', q, re.I)
    if m:
        term = m.group(1).strip()
        if 1 <= len(term) <= 200 and '\n' not in term and '\r' not in term:
            return LocalAction('citation_inventory', term)
    m = _PREFIX.fullmatch(q)
    if m:
        kind = {'ara': 'search', 'bm25': 'bm25', 'hesapla': 'calculate', 'sayfalar': 'pages_with', 'say': 'count_matches'}[m.group(1).lower()]
        term = m.group(2).strip()
        if 1 <= len(term) <= (100 if kind == 'calculate' else 200) and '\n' not in term and '\r' not in term:
            return LocalAction(kind, term)
    q = q.rstrip('?! .')
    for pattern, kind, value in _COMMANDS:
        if re.fullmatch(pattern, q, re.I):
            return LocalAction(kind, value)
    return None


def _fold_map(s: str, *, check=lambda:None) -> tuple[str, array]:
    chunks, offsets = [], array('I')
    check()
    for i, char in enumerate(s):
        if i and i%4096==0:check()
        folded = ('ı' if char == 'I' else 'i' if char == 'İ' else char.casefold())
        chunks.append(folded)
        offsets.extend([i] * len(folded))
    check()
    return ''.join(chunks), offsets


def _fold_text(text: str) -> str:
    return text.translate(str.maketrans({'I': 'ı', 'İ': 'i'})).casefold()


def _count_folded(page: str, needle: str, *, check=lambda:None, chunk_size=65536) -> int:
    """Fold in bounded chunks, preserving non-overlap and cross-boundary matches."""
    if not needle or chunk_size<1:raise ValueError('Arama ifadesi veya blok boyutu geçersiz.')
    total=0;tail='';keep=len(needle)-1
    check()
    for offset in range(0,len(page),chunk_size):
        check()
        buffer=tail+_fold_text(page[offset:offset+chunk_size])
        pieces=buffer.split(needle)
        total+=len(pieces)-1
        tail=pieces[-1][-keep:] if keep else ''
        check()
    return total


def _page_matches(term: str, pages: list[str], known: bool, kind: str, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    check();needle = _fold_text(term)
    total, matched_pages = 0, []
    for i, page in enumerate(pages):
        check();progress(f'Yerel ifade taraması: fiziksel sayfa {i+1}/{len(pages)}' if known else f'Yerel ifade taraması: metin bölümü {i+1}/{len(pages)} (sayfa sınırları bilinmiyor)');check()
        occurrences = _count_folded(page,needle,check=check)  # örtüşmeyen tam eşleşmeler
        if occurrences:
            total += occurrences
            if len(matched_pages) < 100:
                matched_pages.append(i + 1)
    check()
    if not total:
        return LocalResult(f'Yerel tam ifade araması: “{term}” bulunamadı; anlamca benzer ifadeler araştırılmadı.')
    note = (' Sayfa sınırları bilinmiyor.' if not known else
            ' Sayfalar: ' + ', '.join(map(str, matched_pages)) +
            (' [İlk 100 sayfa listelendi.]' if len(matched_pages) == 100 and len(pages) > matched_pages[-1] else ''))
    prefix = (f'“{term}” çıkarılmış metinde toplam {total} kez geçti (örtüşmeyen tam eşleşmeler).'
              if kind == 'count_matches' else f'“{term}” için eşleşen fiziksel sayfalar bulundu.')
    return LocalResult(prefix + note, tuple(matched_pages) if known else ())


def _page_text_digest(body: str, *, check=lambda:None) -> str:
    """Normalize edilmiş yüklü sayfa metninin SHA-256 parmak izi; PDF kimliği değildir."""
    digest = hashlib.sha256()
    # Tek seferde bütün metnin bir UTF-8 kopyasını oluşturmadan hesapla.
    check()
    for offset in range(0, len(body), 65536):
        check()
        digest.update(body[offset:offset + 65536].encode('utf-8', errors='surrogatepass'))
    check()
    return digest.hexdigest()


def _page_result(page_no: int, pages: list[str], known: bool, total_pages: int, *, check=lambda:None) -> LocalResult:
    if page_no < 1 or (total_pages and page_no > total_pages):
        return LocalResult(f"Yerel işlem: {page_no}. sayfa bulunmuyor. Belge {total_pages} sayfa.")
    if not known or page_no > len(pages):
        return LocalResult('Bu belgenin sayfa sınırları mevcut metinde belirlenemedi; yanlış sayfa gösterilmedi.')
    check();body = pages[page_no - 1].strip();check()
    if not body or body in ('[OCR hatası]', '[boş sayfa]'):
        return LocalResult(f'Yerel işlem — Sayfa {page_no}: Çıkarılabilir metin yok veya OCR başarısız. Sayfa boş veya taranmış olabilir.', (page_no,))
    note = (f'\n\n[Sayfa metni çok uzun; ilk 24.000 karakter gösterildi.]\n'
            f'Devam komutu:\nsayfa {page_no} metni: 24001-{min(len(body), 48000)} | {_page_text_digest(body,check=check)}'
            if len(body) > 24000 else '')
    return LocalResult(f'Yerel işlem — Sayfa {page_no} metni:\n\n{body[:24000]}{note}', (page_no,))


def _search(term: str, pages: list[str], known: bool, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    check();needle, _ = _fold_map(term,check=check)
    hits, source_pages, total_hits = [], [], 0
    for i, page in enumerate(pages):
        check();progress(f'Yerel ifade taraması: fiziksel sayfa {i+1}/{len(pages)}' if known else f'Yerel ifade taraması: metin bölümü {i+1}/{len(pages)} (sayfa sınırları bilinmiyor)');check()
        haystack, offsets = _fold_map(page,check=check)
        start = 0
        while True:
            check()
            j = haystack.find(needle, start)
            if j < 0:
                break
            total_hits += 1
            if len(hits) < 10:
                left, right = offsets[j], offsets[j + len(needle) - 1] + 1
                lo, hi = max(0, left - 140), min(len(page), right + 140)
                snippet = page[lo:hi].strip().replace('\n', ' ')
                loc = f'Sayfa {i + 1}' if known else 'Sayfa konumu bilinmiyor'
                hits.append(f"{loc}: {'…' if lo else ''}{snippet}{'…' if hi < len(page) else ''}")
                if known and i + 1 not in source_pages:
                    source_pages.append(i + 1)
            start = j + max(len(needle), 1)
            if total_hits >= 11:
                break
        if total_hits >= 11:
            break
    check()
    if not hits:
        return LocalResult(f'Yerel tam metin araması: “{term}” ifadesi bulunamadı. Bu, anlamca benzer ifadelerin olmadığı anlamına gelmez.')
    note = '\n\n[İlk 10 eşleşme gösterildi; daha fazla eşleşme var.]' if total_hits > 10 else ''
    return LocalResult(f'Yerel tam metin araması — “{term}”:\n\n' + '\n\n'.join(hits) + note, tuple(source_pages))


_CANDIDATES = {
    'email': ('E-posta', re.compile(r'(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w-])', re.UNICODE)),
    'url': ('Bağlantı', re.compile(r'https?://[^\s<>"\']+', re.I)),
    'date': ('Tarih', re.compile(r'(?<!\d)(?:\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{4}-\d{1,2}-\d{1,2})(?!\d)')),
    'phone': ('Telefon', re.compile(r'(?<![\w\d])(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-])?\d{3,4}[\s.-]\d{2,4}[\s.-]\d{2,4}(?!\d)')),
    'number': ('Sayı', re.compile(r'(?<![\w])[-+]?\d+(?:[.,]\d+)*(?:\s*%)?(?![\w])')),
}


def _valid_date(value: str) -> bool:
    parts = re.split(r'[./-]', value)
    try:
        y, m, d = (map(int, parts) if len(parts[0]) == 4 else (int(parts[2]), int(parts[1]), int(parts[0])))
        date(y, m, d)
        return True
    except (ValueError, TypeError):
        return False


def _candidates(kind: str, pages: list[str], known: bool, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    label, pattern = _CANDIDATES[kind]
    lines, page_numbers = [], []
    exceeded = False
    for i, page in enumerate(pages):
        check();progress(f'Yerel aday taraması: fiziksel sayfa {i+1}/{len(pages)}' if known else f'Yerel aday taraması: metin bölümü {i+1}/{len(pages)} (sayfa sınırları bilinmiyor)');check()
        for match in pattern.finditer(page):
            check()
            value = match.group(0).rstrip('.,;:') if kind == 'url' else match.group(0)
            if kind == 'date' and not _valid_date(value):
                continue
            if kind == 'phone' and not 7 <= sum(ch.isdigit() for ch in value) <= 15:
                continue
            if len(lines) >= 30:
                exceeded = True
                break
            lo, hi = max(0, match.start()-80), min(len(page), match.end()+80)
            # Bağlam da adayın kendisini içerir: uzun eşleşmeyi yalnız
            # değer alanında değil bağlamda da sınırla.
            if match.end()-match.start()>240:
                snippet=(page[lo:match.start()]+page[match.start():match.start()+240]
                         +'…[aday kısaltıldı]'+page[match.end():hi])
            else:snippet=page[lo:hi]
            snippet=snippet.strip().replace('\n', ' ')
            loc = f'Sayfa {i+1}' if known else 'Sayfa konumu bilinmiyor'
            shown = value[:240] + ('…[aday kısaltıldı]' if len(value) > 240 else '')
            lines.append(f'{loc}: {shown} — …{snippet}…')
            if known and i+1 not in page_numbers:
                page_numbers.append(i+1)
        check()
        if exceeded:
            break
    check()
    if not lines:
        return LocalResult(f'Yerel {label.lower()} taraması: eşleşen aday bulunamadı. Taranmış sayfalar ve farklı biçimler atlanmış olabilir.')
    note = '\n\n[İlk 30 aday gösterildi; daha fazla eşleşme var.]' if exceeded else ''
    return LocalResult(f'Yerel {label.lower()} adayları — otomatik desen eşleşmeleri, doğruluk ve anlamları garanti edilmez:\n\n' + '\n\n'.join(lines) + note, tuple(page_numbers))


def _bm25(query: str, index, known: bool, total_pages: int, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    check()
    if index is None or not getattr(index, 'is_ready', False):
        return LocalResult('BM25 indeksi henüz hazır değil veya kullanılamıyor. Bir süre sonra yeniden deneyin; çevrimiçi istek yapılmadı.')
    check();progress('Yerel BM25 sıralaması yapılıyor');check()
    try:
        chunks = index.get_top_chunks(query, top_k=5)
    except Exception:
        check()
        return LocalResult('BM25 araması çalışmadı; çevrimiçi istek yapılmadı. Günlükteki indeks hatasını kontrol edin.')
    check()
    lines, sources = [], []
    for item in islice(chunks,5):
        check()
        if not isinstance(item, (tuple, list)) or len(item) < 4:
            continue
        _, page_index, score, text = item[:4]
        if not isinstance(text, str) or not text.strip() or isinstance(page_index, bool):
            continue
        try:
            page = operator.index(page_index) + 1
        except TypeError:
            continue
        page_ok = known and 1 <= page <= total_pages
        loc = f'Sayfa {page}' if page_ok else 'Sayfa konumu bilinmiyor'
        snippet = text.strip()
        note = ' …[parça kısaltıldı]' if len(snippet) > 1600 else ''
        lines.append(f'{loc}:\n{snippet[:1600]}{note}')
        if page_ok and page not in sources:
            sources.append(page)
    check()
    if not lines:
        return LocalResult('BM25 ile eşleşen parça bulunamadı. Bu, belgede konuyla ilgili bilgi bulunmadığını kanıtlamaz.')
    return LocalResult('Yerel BM25 sonuçları: anahtar kelimeyle sıralanmış aday parçalar; kesin yanıt veya anlam garantisi değildir.\n\n' + '\n\n'.join(lines), tuple(sources))


def _calc(expr: str) -> LocalResult:
    # Kullanıcı tarafından yazılan sayılar; PDF'den çıkarılmış bilgi değildir.
    source = expr.replace(',', '.')
    try:
        if len(source) > 100 or not re.fullmatch(r'[0-9+*/().\-\s]+', source):
            raise ValueError
        tree = ast.parse(source, mode='eval')
        if sum(1 for _ in ast.walk(tree)) > 60:
            raise ValueError
        def run(node):
            if isinstance(node, ast.Expression): return run(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                literal = ast.get_source_segment(source, node)
                if not literal or len(literal) > 24: raise ValueError
                return Decimal(literal)
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                value = run(node.operand)
                return value if isinstance(node.op, ast.UAdd) else -value
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
                a, b = run(node.left), run(node.right)
                value = (a+b if isinstance(node.op, ast.Add) else a-b if isinstance(node.op, ast.Sub)
                         else a*b if isinstance(node.op, ast.Mult) else a/b)
                if not value.is_finite() or abs(value) > Decimal('1e24'): raise ValueError
                return value
            raise ValueError
        with localcontext() as ctx:
            ctx.prec = 28
            result = run(tree)
        return LocalResult(f'Yerel hesaplama: {expr} = {result}\nSadece sizin yazdığınız sayılar kullanıldı; PDF’den doğrulanmadı. Bölme sonucu yuvarlanmış olabilir.')
    except (ValueError, SyntaxError, InvalidOperation, DivisionByZero, ZeroDivisionError, RecursionError):
        return LocalResult('Hesaplama yapılamadı. +, -, *, / ve parantez kullanın; sıfıra bölme ve aşırı büyük sayılar desteklenmez.')


def _headings(pages: list[str], known: bool, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    found, sources = [], []
    for i, page in enumerate(pages):
        check();progress(f'Yerel başlık taraması: fiziksel sayfa {i+1}/{len(pages)}' if known else f'Yerel başlık taraması: metin bölümü {i+1}/{len(pages)} (sayfa sınırları bilinmiyor)');check()
        for line_index,line in enumerate(page.splitlines()):
            if line_index%256==0:check()
            m = re.match(r'^\s*#{1,6}\s+(.{1,200})\s*$', line)
            if not m: continue
            if len(found) >= 50:
                return LocalResult('Çıkarılmış metindeki başlık adayları (ilk 50; tespit kesin değildir):\n\n'+'\n'.join(found)+'\n\n[Daha fazla aday var.]', tuple(sources))
            loc = f'Sayfa {i+1}' if known else 'Sayfa konumu bilinmiyor'
            found.append(f'{loc}: {m.group(1).strip()}')
            if known and i+1 not in sources: sources.append(i+1)
        check()
    check()
    if not found:
        return LocalResult('Çıkarılmış metinde başlık adayı tespit edilmedi. Bu, PDF’de başlık bulunmadığı anlamına gelmez.')
    return LocalResult('Çıkarılmış metindeki başlık adayları (otomatik tespit; kesin değildir):\n\n'+'\n'.join(found), tuple(sources))


def _pdf_action(kind: str, path: str, expected_pages=0, *, cancelled=lambda:False, progress=lambda _:None,
                loaded_pdf_sha256=None, snapshot_current=lambda:True, value: str = '') -> LocalResult:
    if not path or Path(path).suffix.lower() != '.pdf':
        return LocalResult('Bu işlem için etkin PDF dosyası gereklidir.')
    from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, _LoadedIdentityError, Identity
    from pdfchat_page_numbering import _stat_key
    try:
        identity=None
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,identity)
        def hash_cancelled():
            check()
            return False
        check()
        if expected_pages<=0:
            return LocalResult('Yüklü PDF sayfa sayısı bilinmiyor; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        progress('PDF dosya kimliği yerel işlem öncesinde doğrulanıyor')
        check();before=_stat_key(path);digest=_hash_file(path,hash_cancelled)
        if _stat_key(path)!=before:raise RuntimeError('PDF işlem sırasında değişti; belgeyi yeniden açın.')
        identity=Identity(digest,before,expected_pages);check()
        import fitz
        with fitz.open(path) as doc:
            check()
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return LocalResult('PDF okunamadı veya şifreli; yerel işlem yapılamadı.')
            if doc.page_count!=expected_pages:
                return LocalResult('PDF ile yüklenmiş belgenin sayfa sayısı uyuşmuyor; belgeyi yeniden açın.')
            if kind == 'metadata':
                progress('PDF üstverisi okunuyor');check()
                meta = doc.metadata or {};check()
                fields = [('Başlık', 'title'), ('Yazar', 'author'), ('Konu', 'subject'),
                          ('Anahtar sözcükler', 'keywords'), ('Oluşturma', 'creationDate'),
                          ('Değiştirme', 'modDate'), ('Oluşturan yazılım', 'creator')]
                lines = [f'{label}: {str(meta.get(key) or "belirtilmemiş")[:500]}' for label, key in fields]
                result=LocalResult(f'PDF üstverisi — {Path(path).name}\nFiziksel sayfa sayısı: {doc.page_count}\n' + '\n'.join(lines) + '\nÜstveri belge içeriğinin doğrulanmış özeti değildir.')
            elif kind == 'toc':
                progress('PDF yer imleri okunuyor');check()
                toc = doc.get_toc();check()
                if not toc:result=LocalResult('PDF içinde yer imi bulunamadı; bu, başlık veya içindekiler olmadığı anlamına gelmez.')
                else:
                    lines, sources = [], []
                    for level, title, page in toc[:100]:
                        check()
                        valid = isinstance(page, int) and 1 <= page <= doc.page_count
                        if valid and page not in sources: sources.append(page)
                        lines.append(f'Seviye {level}, '+(f'Sayfa {page}' if valid else 'sayfa hedefi bilinmiyor')+f': {str(title)[:200]}')
                    note = '\n[İlk 100 yer imi gösterildi.]' if len(toc) > 100 else ''
                    result=LocalResult('PDF yer imleri (belgede kayıtlı hedefler):\n\n'+'\n'.join(lines)+note, tuple(sources))
            elif kind == 'tables':
                from pdfchat_table_evidence import _cancellable_table_lock
                progress('Tablo algılayıcısı bekleniyor')
                with _cancellable_table_lock(check):
                    result=_pdf_tables(doc,check=check,progress=progress)
            elif kind == 'page_tables':
                ilk_t, son_t = (int(x) for x in (value or '').split('-'))
                if son_t < ilk_t:
                    result = LocalResult('Geçersiz sayfa aralığı: başlangıç bitişten büyük. Çevrimiçi istek yapılmadı.')
                elif son_t > doc.page_count:
                    result = LocalResult(f'Geçersiz sayfa aralığı. Belge {doc.page_count} sayfa; çevrimiçi istek yapılmadı.')
                else:
                    from pdfchat_table_evidence import _cancellable_table_lock
                    progress('Tablo algılayıcı bekleniyor')
                    with _cancellable_table_lock(check):
                        result=_pdf_tables(doc,check=check,progress=progress,sayfa_araligi=(ilk_t,son_t))
            else:return LocalResult('Bilinmeyen PDF işlemi.')
        check();progress('PDF dosya kimliği yerel işlem sonrasında yeniden doğrulanıyor');check()
        if _stat_key(path)!=before or _hash_file(path,hash_cancelled)!=digest or _stat_key(path)!=before:
            raise RuntimeError('PDF işlem sırasında değişti; belgeyi yeniden açın.')
        check()
        if loaded_pdf_sha256 is None:
            return LocalResult(result.text+'\n\nDosya kimliği uyarısı: Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.',result.pages)
        return result
    except InterruptedError:
        return LocalResult('İşlem durduruldu; kısmi PDF raporu ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
    except _LoadedIdentityError as exc:
        return LocalResult(str(exc)+' Çevrimiçi istek yapılmadı.')
    except RuntimeError as exc:
        if str(exc).startswith(('PDF işlem sırasında değişti', 'Dosya hesaplama sırasında değişti')):
            return LocalResult('PDF işlem sırasında değişti; belgeyi yeniden açın. Kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult('PDF yerel olarak okunamadı: RuntimeError. Çevrimiçi istek yapılmadı.')
    except Exception as exc:
        import os as _os
        if _os.environ.get('PDFCHAT_DEBUG_RAISE'):
            raise
        return LocalResult(f'PDF yerel olarak okunamadı: {type(exc).__name__}. Çevrimiçi istek yapılmadı.')


def _pdf_tables(doc, *, check=lambda:None, progress=lambda _:None, sayfa_araligi=None) -> LocalResult:
    """Belge-geneli (ilk 50 sayfa, ilk 5 tablo) ya da sayfa-hedefli tarama.

    sayfa_araligi: (ilk, son) 1-tabanlı kapsayıcı; verilirse yalnız istenen
    sayfalar taranır ve tablo üst sınırı 8'e çıkar (kullanıcı hedefi bilir;
    2026-11-09 'sayfa N tablosunu göster' — sohbette grid widget tasarımı).
    """
    table_texts, sources, errors, limits = [], [], 0, False
    if sayfa_araligi:
        ilk = max(1, int(sayfa_araligi[0]))
        son_ = min(int(doc.page_count), int(sayfa_araligi[1]))
        indexes = range(ilk - 1, son_)
        hedef_adet = max(0, son_ - ilk + 1)
        tablo_siniri = 8
        toplam = son_
    else:
        limit = min(doc.page_count, 50)
        indexes = range(limit)
        hedef_adet = limit
        tablo_siniri = 5
        toplam = limit
        if doc.page_count > limit: limits = True
    processed = 0
    from pdfchat_ocr_index import _LoadedIdentityError
    for page_index in indexes:
        check();progress(f'Tablo taraması: fiziksel sayfa {page_index+1}/{toplam}');check()
        processed += 1
        try:
            page = doc[page_index]
            if not hasattr(page, 'find_tables'):
                return LocalResult('Bu PyMuPDF sürümü tablo tespitini desteklemiyor; çevrimiçi istek yapılmadı.')
            from pdfchat_table_evidence import find_line_tables
            page_tables = find_line_tables(page).tables
            check()
            for table in page_tables:
                check()
                if len(table_texts) >= tablo_siniri:
                    limits = True
                    break
                rows = table.extract() or []
                check()
                if not rows or not any(any(str(c or '').strip() for c in (row or [])) for row in rows):
                    continue
                columns = min(max((len(r or []) for r in rows), default=0), 12)
                if not columns: continue
                truncated = len(rows) > 30 or any(len(r or []) > 12 for r in rows[:30])
                def cell(value):
                    nonlocal truncated
                    text = str(value or '').replace('\n', ' ').strip()
                    if len(text) > 240: truncated = True
                    return text[:240].replace('|', r'\|')
                header = '| ' + ' | '.join(f'Sütun {j+1}' for j in range(columns)) + ' |'
                sep = '| ' + ' | '.join('---' for _ in range(columns)) + ' |'
                body = ['| ' + ' | '.join(cell((row or [])[j] if j < len(row or []) else '') for j in range(columns)) + ' |' for row in rows[:30]]
                label = f'Sayfa {page_index+1} — tablo adayı' + (' [satır/sütun/hücre sınırı uygulandı]' if truncated else '')
                table_texts.append(label+'\n\n'+header+'\n'+sep+'\n'+'\n'.join(body))
                if page_index+1 not in sources: sources.append(page_index+1)
            if len(table_texts) >= tablo_siniri:
                if sayfa_araligi is None:
                    # Tam olarak sınır doluysa sonraki sayfalardaki tabloları
                    # aramayız; tamamının tarandığını iddia etmeyiz.
                    if page_index < indexes[-1] or len(page_tables) > tablo_siniri: limits = True
                else:
                    limits = True
                break
        except (InterruptedError,_LoadedIdentityError):
            raise
        except Exception:
            errors += 1
        check()
    if sayfa_araligi:
        scope = f'{processed}/{hedef_adet} istenen sayfa denendi.'
    else:
        scope = f'{processed}/{doc.page_count} sayfa denendi.'
    if errors: scope += f' {errors} sayfada tablo okuma hatası oldu.'
    if limits: scope += ' Tarama/sonuç sınırı nedeniyle tüm tablolar gösterilmiyor olabilir.'
    if not table_texts:
        if sayfa_araligi:
            return LocalResult(f'İstenen sayfa(lar)da PDF tablo adayı tespit edilemedi. {scope} Taranmış veya çizgisiz tablolar atlanmış olabilir.')
        return LocalResult(f'PDF tablo adayı tespit edilemedi. {scope} Taranmış veya çizgisiz tablolar atlanmış olabilir.')
    return LocalResult('Yerel PDF tablo adayları — tespit ve hücreler doğrulanmalıdır. İlk satır başlık varsayılmadı.\n'+scope+'\n\n'+'\n\n'.join(table_texts), tuple(sources))


_STATS_WORDS=re.compile(r'\w+',re.UNICODE)
_STATS_WORD_CHAR=re.compile(r'\w',re.UNICODE)


def _stats_word_count(text: str, *, check=lambda:None, chunk_size=65536) -> int:
    r"""Equals len(re.findall(r'\b\w+\b', text)) without a whole-text word list."""
    if chunk_size<1:raise ValueError('Blok boyutu geçersiz.')
    words=0;previous_word=False;check()
    for offset in range(0,len(text),chunk_size):
        check();block=text[offset:offset+chunk_size]
        words+=len(_STATS_WORDS.findall(block))
        if previous_word and _STATS_WORD_CHAR.fullmatch(block[0]):words-=1
        previous_word=bool(_STATS_WORD_CHAR.fullmatch(block[-1]));check()
    return words


def _loaded_text_action(action: LocalAction, pages: list[str], known: bool, total_pages: int, *, check=lambda:None, progress=lambda _:None) -> LocalResult:
    if action.kind == 'page':
        check();progress('Yerel sayfa metni hazırlanıyor');check()
        return _page_result(int(action.value), pages, known, total_pages,check=check)
    if action.kind == 'page_text_slice':
        fields = action.value.split('|')
        page_no, first, last = map(int, fields[:3])
        expected_digest = fields[3] if len(fields) == 4 else None
        if page_no < 1 or not total_pages or page_no > total_pages:
            return LocalResult(f'Geçersiz fiziksel sayfa. Belge {total_pages} sayfa; çevrimiçi istek yapılmadı.')
        if first < 1 or last < first or last - first + 1 > 24000:
            return LocalResult('Geçersiz karakter aralığı: konumlar 1’den başlar, son dahil ve en fazla 24.000 karakterdir. Çevrimiçi istek yapılmadı.')
        if not known or page_no > len(pages):
            return LocalResult('Sayfa sınırları belirlenemedi; parça gösterilmedi. Çevrimiçi istek yapılmadı.')
        check();progress(f'Yerel sayfa metni: fiziksel sayfa {page_no}/{total_pages}');check()
        body = pages[page_no - 1].strip();check()
        if not body or body in ('[OCR hatası]', '[boş sayfa]'):
            return LocalResult(f'Sayfa {page_no}: Çıkarılabilir metin yok veya OCR başarısız; çevrimiçi istek yapılmadı.', (page_no,))
        digest = _page_text_digest(body,check=check)
        if expected_digest is not None and expected_digest != digest:
            return LocalResult(f'Sayfa {page_no} için yüklü metin parmak izi uyuşmuyor; '
                               'metin değişmiş olabilir. Parça gösterilmedi, çevrimiçi istek yapılmadı. '
                               'Sayfayı yeniden aktararak güncel devam komutunu kullanın.')
        if first > len(body):
            return LocalResult(f'Sayfa {page_no} yüklü metni {len(body)} karakter; başlangıç metnin sonunda. Çevrimiçi istek yapılmadı.', (page_no,))
        end = min(last, len(body))
        info = (f'Yerel aktarım — Sayfa {page_no}, yüklü metnin {first}–{end}. karakterleri '
                f'(toplam {len(body)}; 1’den başlayan konumlar, uçlar dahil). '
                'Çevrimiçi istek yapılmadı. Çıkarım/OCR görselle birebir olmayabilir.')
        if expected_digest:
            info += ' Yüklü sayfa metni parmak izi eşleşti.'
        else:
            info += ' Önceki parça için doğrulama kodu verilmedi.'
        if end < len(body):
            info += f'\nDevam komutu:\nsayfa {page_no} metni: {end + 1}-{min(end + 24000, len(body))} | {digest}'
        else:
            info += ' Yüklü sayfa metninin sonuna ulaşıldı.'
        return LocalResult(info + '\n\n' + body[first - 1:end], (page_no,))
    if action.kind in ('range', 'range_full'):
        a, b = map(int, action.value.split('-'))
        if a < 1 or b < a or (total_pages and b > total_pages):
            return LocalResult(f'Geçersiz sayfa aralığı. Belge {total_pages} sayfa; örnek: 2-4. sayfaları göster.')
        if b-a+1 > 10:
            return LocalResult('Tek seferde en fazla 10 sayfa gösterilir; daha küçük bir aralık seçin.')
        if not known or b > len(pages):
            return LocalResult('Sayfa sınırları belirlenemedi; aralık tahmin edilmedi.')
        parts=[]
        for i in range(a,b+1):
            check();progress(f'Yerel sayfa aktarımı: fiziksel sayfa {i}/{total_pages}');check()
            parts.append(_page_result(i,pages,known,total_pages,check=check))
            check()
        if action.kind == 'range_full':
            # _page_result sayfa başına 24.000 karakterin aşılmasını açıkça
            # bildirir; sıradan aralık görünümündeki 6.000 sınırını uygulama.
            header = ('Yerel metin aktarımı — çevrimiçi istek yapılmadı. '
                      'Yüklü PDF metni/OCR adayıdır; görselle birebir ve eksiksiz olması garanti değildir. '
                      'Sayfa başına 24.000 karakter sınırı aşılırsa belirtilir.')
            return LocalResult(header + '\n\n' + '\n\n---\n\n'.join(p.text for p in parts), tuple(range(a, b+1)))
        limited = [p.text[:6000] + ('\n[Bu sayfa aralık görünümünde 6.000 karakterle sınırlandı.]' if len(p.text) > 6000 else '') for p in parts]
        return LocalResult('\n\n---\n\n'.join(limited), tuple(range(a, b+1)))
    if action.kind == 'stats':
        count = total_pages if total_pages > 0 else None
        words=0;chars=max(0,len(pages)-1)
        if action.value!='pages':
            for i,page in enumerate(pages):
                check();progress(f'Yerel istatistik: fiziksel sayfa {i+1}/{len(pages)}' if known else f'Yerel istatistik: metin bölümü {i+1}/{len(pages)} (sayfa sınırları bilinmiyor)');check()
                chars+=len(page)
                if action.value in ('words','all'):words+=_stats_word_count(page,check=check)
                check()
        values = {'pages': f'Fiziksel sayfa sayısı: {count if count is not None else "bilinmiyor"}',
                  'words': f'Çıkarılmış metindeki yaklaşık kelime sayısı: {words}',
                  'chars': f'Çıkarılmış metindeki karakter sayısı (boşluklar dahil): {chars}'}
        lines = [values[action.value]] if action.value != 'all' else list(values.values())
        check()
        return LocalResult('Yerel belge istatistikleri:\n'+'\n'.join(lines)+'\nSayım çıkarılmış/OCR metnine bağlıdır; görseller ve biçimlendirme sonucu etkileyebilir.')
    raise ValueError('Bilinmeyen yüklü metin işlemi')


def execute_local_action(action: LocalAction, pdf_text: str, total_pages: int,
                         split_pages, *, pdf_path: str = '', bm25_index=None, nlp_factory=None, data_dir: str = '',
                         lemmatizer=None, cancelled=lambda:False, progress=lambda _:None,
                         loaded_pdf_sha256: str | None = None, snapshot_current=lambda:True,
                         require_loaded_identity=False, summary_bm25_note='') -> LocalResult:
    """PDF salt okunur; bazı işlemler yerel OCR önbelleği yazar/siler. Ağ yoktur."""
    if action.kind in ('bm25','page','range','range_full','page_text_slice','stats','search','pages_with','count_matches','candidates','headings'):
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        try:
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        except InterruptedError:
            return LocalResult('Yerel işlem durduruldu; kısmi sonuçlar ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    pages = split_pages(pdf_text)
    known = False
    if total_pages > 0:
        from pdfchat_extract_summary import physical_pages
        try:
            pages = physical_pages(pdf_text, total_pages)
            known = True
        except ValueError:
            # Local searches may still inspect text, but must not claim page provenance.
            known = False
    if action.kind == 'help':
        return LocalResult(
            'Model gerektirmeyen yerel komutlar (tek etkin PDF):\n\n'
            'yerel özet  |  12. sayfayı göster  |  2-4. sayfaları göster\n'
            'sayfa 2-4 arasında yer alan metnin tamamını aktar\n'
            'sayfa 12 metni: 24001-48000\n'
            'belge kaç sayfa  |  belge istatistikleri  |  PDF üstverisi\n'
            'ara: sözleşme  |  sayfalar: sözleşme  |  say: sözleşme\n'
            'bm25: sözleşme süresi  |  yer imlerini listele  |  başlıkları listele\n'
            'e-postaları listele  |  tarihleri listele  |  telefonları listele\n'
            'bağlantıları listele  |  sayıları listele  |  tabloları göster\n'
            'metin karşılaştırması  |  PDF metinlerini karşılaştır (iki PDF)  |  PDF sayfa farkı: 22  |  karakter denetimi  |  OCR karşılaştır: 22\n'
            'OCR ara: 22-24 | sözcük\n'
            'OCR dizini oluştur  |  OCR dizin durumu  |  OCR dizininde ara: sözcük\n'
            'OCR dizin denetimi  |  OCR dizin karşılaştır: 22-24\n'
            'OCR alıntısını denetle: 22-24 | alıntı\n'
            'OCR dizininde alıntı ara: alıntı\n'
            'PDF metninde alıntı ara: alıntı\n'
            'Alıntı kaynaklarını karşılaştır: alıntı\n'
            'PDF OCR kapsamı  |  PDF OCR kapsamı: 1-50\n'
            'PDF OCR adayları  |  PDF OCR adayları: 1-50\n'
            'OCR dizininde kanıt ara: sorunuz (yerel BM25 adayları)\n'
            'OCR dizinine sor: sorunuz (seçili OCR adayları tek istekte çevrimiçine gider)\n'
            'OCR dizininden sor: 22-24 | soru (seçili OCR sayfaları çevrimiçine gider)\n'
            'OCR dizini hatalarını sıfırla  |  OCR dizinini sil (OCR yerel diskte saklanır)\n'
            'OCR sor: 22 | soru (bu komut çevrimiçi tek istek yapar)\n'
            'atıf denetimi  |  atıf ara: yazar\n'
            'tablo bağlantıları  |  sayfa eşleştirmesi\n'
            'dipnot adayları  |  dipnot ara: 18\n'
            'OCR dizin haritası  |  OCR dizin haritası: 1-50\n'
            'OCR dizini oluştur: 22-24\n'
            'OCR dizininden önizle: 22-24 | sorunuz\n'
            'OCR dizininden istemi önizle: 22-24 | sorunuz\n'
            'OCR dizininden doğrula: 22-24 | parmak-izi | sorunuz\n'
            'OCR dizini hatalarını sıfırla: 2-13\n'
            'içindekiler adayları  |  pdf iç bağlantıları\n'
            'şekil ve tablo göndermeleri  |  gönderme ara: Şekil 1-1\n'
            'basılı sayfa: 207  |  pdf etiketi: iv\n'
            'hesapla: 12,5 * 3\n\n'
            'Arama ve çıkarma sonuçları adaydır, anlam veya doğruluk garantisi yoktur. '
            'Diğer sorular gerektiğinde seçili çevrimiçi sağlayıcıya otomatik gönderilir.'
        )
    if action.kind == 'folio_help':
        return LocalResult('Basılı sayfa veya PDF etiketi otomatik soru hedefi olarak kullanılmaz. '
                           'Önce “basılı sayfa: 207” veya “pdf etiketi: iv” ile adayları inceleyin; '
                           'ardından doğruladığınız fiziksel sayfayı belirtin. Çevrimiçi istek yapılmadı.')
    if action.kind in ('folio_inventory', 'folio_printed', 'folio_label'):
        if total_pages <= 0:
            return LocalResult('Yüklenmiş fiziksel sayfa sayısı bilinmiyor; sayfa eşleştirmesi yapılmadı.')
        from pdfchat_page_numbering import scan_pdf, format_numbering, _candidate
        if action.kind == 'folio_printed' and not _candidate(action.value, ''):
            return LocalResult('Basılı numara biçimi tanınmadı; 0–9 veya standart Roma rakamları kullanın. Çevrimiçi istek yapılmadı.')
        result, error = scan_pdf(pdf_path, total_pages,cancelled=cancelled,progress=progress,
                                 loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        mode={'folio_inventory':'inventory', 'folio_printed':'printed', 'folio_label':'label'}[action.kind]
        text, source_pages = format_numbering(result, error, mode, action.value)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi sayfa eşleştirmesi gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text, source_pages)
    if action.kind == 'ocr_index_map_help':
        return LocalResult('Kayıtlı OCR durumlarını görmek için “OCR dizin haritası” veya en fazla 50 fiziksel sayfa için “OCR dizin haritası: 1-50” yazın. Yeni OCR ve çevrimiçi istek yapılmaz.')
    if action.kind == 'ocr_index_map':
        if not known:return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index_map import coverage, format_result
        first,last=(map(int,action.value.split('-',1)) if action.value else (None,None))
        result,error=coverage(pdf_path,pages,data_dir,first,last,cancelled=cancelled,progress=progress,
                              loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,source_pages=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi harita gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,source_pages)
    if action.kind == 'ocr_index_audit_help':
        return LocalResult('Kayıtlı OCR ile PDF metin katmanını belge genelinde karşılaştırmak için “OCR dizin denetimi” yazın. Yeni OCR veya çevrimiçi istek yapılmaz.')
    if action.kind == 'ocr_index_audit':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; OCR dizin denetimi yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index_audit import audit, format_result
        result,error=audit(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,
                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('Denetim durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_triage_help':
        return LocalResult('“PDF OCR adayları” veya “PDF OCR adayları: 1-50” yazın. Aralık en fazla 50 fiziksel sayfadır. Mevcut OCR dizininde işlenmemiş boş/kısa PDF metni sayfalarından en fazla üç aday gösterilir; dizin kullanılamıyorsa OCR durumu bilinmeyen sayfalar yalnız görsel inceleme için listelenir. Bu komut OCR veya çevrimiçi istek yapmaz. Durumlar sohbet geçmişinde kalabilir.')
    if action.kind == 'ocr_triage':
        if not known:return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; aday listesi ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_triage import triage, format_result
        interval=tuple(map(int,action.value.split('-',1))) if action.value else ()
        result,error=triage(pdf_path,pages,data_dir,*interval,cancelled=cancelled,progress=progress,
                              loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'text_ocr_coverage_help':
        return LocalResult('PDF metin katmanı ve kayıtlı OCR durumu için “PDF OCR kapsamı” veya “PDF OCR kapsamı: 1-50” yazın. Aralık en fazla 50 fiziksel sayfa; yeni OCR veya çevrimiçi istek yapılmaz. Durumlar sohbet geçmişinde kalabilir.')
    if action.kind == 'text_ocr_coverage':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; kapsam haritası ve çevrimiçi istek yapılmadı.')
        from pdfchat_text_ocr_coverage import coverage, format_result
        interval=tuple(map(int,action.value.split('-',1))) if action.value else ()
        result,error=coverage(pdf_path,pages,data_dir,*interval,cancelled=cancelled,progress=progress,
                              loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'quote_sources_compare_help':
        return LocalResult('PDF metni ve kayıtlı OCR adaylarını yerelde karşılaştırmak için “Alıntı kaynaklarını karşılaştır: alıntı” yazın. 1–500 karakter, tek satır; yeni OCR veya çevrimiçi istek yapılmaz. Sorgu ve sonuç sohbet geçmişinde kalabilir.')
    if action.kind == 'quote_sources_compare':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; kaynak karşılaştırması ve çevrimiçi istek yapılmadı.')
        from pdfchat_quote_sources_compare import compare, format_result
        result,error=compare(pdf_path,pages,data_dir,action.value,cancelled=cancelled,progress=progress,
                             loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'pdf_quote_search_help':
        return LocalResult('PDF metin katmanında yerel arama için “PDF metninde alıntı ara: alıntı” yazın. 1–500 karakter, tek satır; OCR veya çevrimiçi istek yapılmaz. Alıntılar sohbet geçmişinde kalabilir.')
    if action.kind == 'pdf_quote_search':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; PDF alıntı araması ve çevrimiçi istek yapılmadı.')
        from pdfchat_pdf_quote_search import search, format_result
        result,error=search(pdf_path,pages,action.value,cancelled=cancelled,progress=progress,
                            loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('Arama durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_index_quote_search_help':
        return LocalResult('Kayıtlı OCR dizininin tamamında yerel arama için “OCR dizininde alıntı ara: alıntı” yazın. 1–500 karakter, tek satır; yeni OCR veya çevrimiçi istek yapılmaz. Alıntılar sohbet geçmişinde kalabilir.')
    if action.kind == 'ocr_index_quote_search':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; alıntı araması ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_quote_search import search, format_result
        result,error=search(pdf_path,pages,data_dir,action.value,cancelled=cancelled,progress=progress,
                            loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('Arama durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_index_quote_help':
        return LocalResult('Kayıtlı OCR ve PDF metin katmanında alıntı adayları için “OCR alıntısını denetle: 22-24 | alıntı” yazın. En fazla 3 fiziksel sayfa, 1–500 karakter; yeni OCR veya çevrimiçi istek yapılmaz. Alıntılar sohbet geçmişinde kalabilir.')
    if action.kind == 'ocr_index_quote':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; alıntı denetimi ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_quote_audit import audit, format_result
        interval,quote=action.value.split('|',1)
        first,last=map(int,interval.split('-',1))
        result,error=audit(pdf_path,pages,data_dir,first,last,quote,cancelled=cancelled,progress=progress,
                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_index_compare_help':
        return LocalResult('Kayıtlı OCR ile PDF metin katmanını karşılaştırmak için “OCR dizin karşılaştır: 22” veya “OCR dizin karşılaştır: 22-24” yazın. En fazla 3 fiziksel sayfa; yeni OCR ve çevrimiçi istek yapılmaz.')
    if action.kind == 'ocr_index_compare':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; karşılaştırma ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index_compare import compare, format_result
        first,last=map(int,action.value.split('-',1))
        result,error=compare(pdf_path,pages,data_dir,first,last,cancelled=cancelled,progress=progress,
                             loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('Karşılaştırma durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_index_pages_verified_help':
        return LocalResult('Önce “OCR dizininden önizle: 22-24 | sorunuz” ile 64 karakterli SHA-256 plan parmak izini alın. Sonra “OCR dizininden doğrula: 22-24 | parmak-izi | sorunuz” yazın. Uyuşmazlıkta sağlayıcıya istek yapılmaz; bu yardım çevrimiçi istek yapmadı.')
    if action.kind == 'ocr_index_pages_verified':
        return LocalResult('Doğrulanmış soru uygulama arayüzünden çalıştırılmalıdır. Çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_index_pages_payload_preview_help':
        return LocalResult('Tam JSON istek gövdesini yerelde görmek için “OCR dizininden istemi önizle: 22-24 | sorunuz” yazın. En fazla 3 fiziksel sayfa; yeni OCR veya çevrimiçi istek yapılmaz. Sistem istemi, soru, OCR ve özel talimat sohbet geçmişinde kalabilir.')
    if action.kind == 'ocr_index_pages_payload_preview':
        return LocalResult('Bu istek önizlemesi sağlayıcı/model ve PDF ayarlarına göre uygulama arayüzünden çalıştırılmalıdır. Çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_index_pages_preview_help':
        return LocalResult('Kayıtlı OCR bağlamını yerelde görmek için “OCR dizininden önizle: 22-24 | sorunuz” yazın. En fazla 3 fiziksel sayfa; yeni OCR veya çevrimiçi istek yapılmaz. Rapor alıntıları sohbet geçmişinde kalabilir.')
    if action.kind == 'ocr_index_pages_preview':
        return LocalResult('Bu önizleme sağlayıcı/model ve PDF ayarlarına göre uygulama arayüzünden çalıştırılmalıdır. Çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_index_pages_help':
        return LocalResult('Kayıtlı OCR sayfalarına soru için “OCR dizininden sor: 22-24 | sorunuz” yazın. En fazla 3 fiziksel sayfanın OCR metni seçili sağlayıcıya tek istekte gönderilir. Bu açıklama çevrimiçi istek yapmadı.')
    if action.kind == 'ocr_index_pages_question':
        return LocalResult('Bu komut seçili OCR sayfalarını sağlayıcıya göndermek için uygulama arayüzünden çalıştırılmalıdır. Bu işlemde çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_index_question':
        return LocalResult('Bu komut seçili OCR parçalarını sağlayıcıya göndermek için uygulama arayüzünden çalıştırılmalıdır. Bu işlemde çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_index_question_help':
        return LocalResult('Önce OCR dizinini oluşturun; ardından “OCR dizinine sor: sorunuz” yazın. Soru ve seçili OCR parçaları sağlayıcıya tek istekte gönderilir. Bu açıklama çevrimiçi istek yapmadı.')
    if action.kind == 'ocr_index_rank_help':
        return LocalResult('Önce OCR dizini oluşturun; sonra “OCR dizininde kanıt ara: sorunuz” yazın. Bu işlem çevrimiçi istek yapmaz.')
    if action.kind == 'ocr_index_rank':
        if not known:
            return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; OCR kanıt araması yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_rank import search, format_result
        result,error=search(pdf_path,pages,data_dir,action.value,lemmatizer,cancelled=cancelled,progress=progress,
                            loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,sources=format_result(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('Arama durduruldu; kısmi sonuç gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_index_build_help':
        return LocalResult('Seçili en fazla 3 fiziksel sayfayı OCR dizinine eklemek için “OCR dizini oluştur: 22-24” yazın. Aralıksız komut tüm belgeyi sırayla işler. Çevrimiçi istek yapılmaz.')
    if action.kind == 'ocr_index_build_range':
        if not known:return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; OCR ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index import build_index, format_build
        first,last=map(int,action.value.split('-',1))
        result,error=build_index(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,target_range=(first,last),
                                 loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,require_loaded_identity=require_loaded_identity)
        text,source_pages=format_build(result,error)
        if not error and loaded_pdf_sha256 is None:text+='\n\nDosya kimliği uyarısı: Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belge eşleşmesi doğrulanamadı.'
        return LocalResult(text,source_pages)
    if action.kind == 'ocr_index_reset_help':
        return LocalResult('Seçili en fazla 50 fiziksel sayfanın yalnız boş/hatalı kayıtlarını sıfırlamak için “OCR dizini hatalarını sıfırla: 2-13” yazın. Aralıksız komut bütün belgedeki boş/hatalı kayıtları sıfırlar. Yeni OCR ve çevrimiçi istek yapılmaz.')
    if action.kind == 'ocr_index_reset_range':
        if not known:return LocalResult('Fiziksel sayfa sınırları doğrulanamadı; kayıtlar sıfırlanmadı ve çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index_reset_range import reset_range, format_result
        first,last=map(int,action.value.split('-',1))
        result,error=reset_range(pdf_path,pages,data_dir,first,last,cancelled=cancelled,progress=progress,
                                 loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,
                                 require_loaded_identity=require_loaded_identity)
        text,source_pages=format_result(result,error)
        return LocalResult(text,source_pages)
    if action.kind == 'ocr_index_help':
        return LocalResult('Önce “OCR dizini oluştur”, sonra “OCR dizininde ara: ifade” yazın. “OCR dizin durumu” ve “OCR dizinini sil” komutları da yereldir. Çevrimiçi istek yapılmadı.')
    if action.kind in ('ocr_index_search','ocr_index_build','ocr_index_status','ocr_index_delete','ocr_index_reset'):
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; OCR dizini işlemi yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_index import build_index, search_index, status_index, clear_index, reset_failed, format_build, format_search
        if action.kind == 'ocr_index_reset':
            count,error=reset_failed(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,
                                     loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,
                                     require_loaded_identity=require_loaded_identity)
            if error:return LocalResult(error+' Çevrimiçi istek yapılmadı.')
            notice=(' **Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı.' if loaded_pdf_sha256 is None else '')
            return LocalResult(f'{count} boş/hatalı sayfa yeniden denenmek üzere sıfırlandı; başarılı sayfalar korundu. “OCR dizini oluştur” ile devam edin. Çevrimiçi istek yapılmadı.'+notice)
        if action.kind == 'ocr_index_delete':
            count,error=clear_index(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,
                                    loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,
                                    require_loaded_identity=require_loaded_identity)
            if error:return LocalResult(error+' Çevrimiçi istek yapılmadı.')
            notice=(' **Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı.' if loaded_pdf_sha256 is None else '')
            return LocalResult(f'Bu PDF için {count} yerel OCR dizini silindi. Çevrimiçi istek yapılmadı.'+notice)
        if action.kind == 'ocr_index_search':
            result,error=search_index(pdf_path,pages,data_dir,action.value,cancelled=cancelled,progress=progress,
                                      loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
            text,sources=format_search(result,error)
            try:current=bool(snapshot_current())
            except Exception:current=False
            if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
            if cancelled():return LocalResult('Arama durduruldu; kısmi sonuç gösterilmedi. Çevrimiçi istek yapılmadı.')
        else:
            result,error=(build_index(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,
                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,require_loaded_identity=require_loaded_identity)
                          if action.kind == 'ocr_index_build' else status_index(pdf_path,pages,data_dir,cancelled=cancelled,progress=progress,
                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current))
            text,sources=format_build(result,error)
            if action.kind=='ocr_index_build' and not error and loaded_pdf_sha256 is None:
                text+='\n\nDosya kimliği uyarısı: Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belge eşleşmesi doğrulanamadı.'
            if action.kind=='ocr_index_status':
                try:current=bool(snapshot_current())
                except Exception:current=False
                if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
                if cancelled():return LocalResult('İşlem durduruldu; kısmi durum gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,sources)
    if action.kind == 'ocr_question_help':
        return LocalResult('Tek fiziksel sayfaya soru için “OCR sor: 22 | sorunuz” yazın. Başarılı OCR sonrasında seçilen sağlayıcıya tek çevrimiçi istek yapılır; OCR metni gönderilir. Bu açıklama için çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_search_help':
        return LocalResult('OCR araması için “OCR ara: 22 | sözcük” veya “OCR ara: 22-24 | ifade” yazın; en fazla 3 fiziksel sayfa. Çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_search':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; OCR araması yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_search import search_pages, format_search
        page_range,term=action.value.split('|',1)
        first,last=map(int,page_range.split('-',1))
        result,error=search_pages(pdf_path,pages,first,last,term,cancelled=cancelled,progress=progress,
                                  loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,source_pages=format_search(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; OCR arama sonuçları gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,source_pages)
    if action.kind == 'ocr_help':
        return LocalResult('Tek fiziksel sayfa için “OCR karşılaştır: 22” biçiminde rakam kullanın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'ocr_compare':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; OCR karşılaştırması yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_ocr_compare import compare_loaded_page, format_comparison
        result,error=compare_loaded_page(pdf_path,pages,int(action.value),cancelled=cancelled,progress=progress,
                                        loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text,source_pages=format_comparison(result,error)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; OCR sonucu gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,source_pages)
    if action.kind == 'text_quality':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; karakter denetimi yapılmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_text_quality import scan_pages, format_quality
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            check()
            result=scan_pages(pages,check=check,progress=progress)
            check()
            text,source_pages=format_quality(result,check=check)
            check()
            return LocalResult(text,source_pages)
        except InterruptedError:
            return LocalResult('Karakter denetimi durduruldu; kısmi rapor ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'crossrefs_help':
        return LocalResult('Tam etiket biçimi kullanın: “gönderme ara: Şekil 1-1” veya “gönderme ara: Fig. 1.2”. Çevrimiçi istek yapılmadı.')
    if action.kind == 'crossrefs':
        if total_pages <= 0:
            return LocalResult('Yüklenmiş fiziksel sayfa sayısı bilinmiyor; gönderme adayları taranmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_crossrefs import scan_pdf, format_crossrefs, parse_query
        key=parse_query(action.value) if action.value else None
        if action.value and key is None:
            return LocalResult('Etiket biçimi tanınmadı. Çevrimiçi istek yapılmadı.')
        result,error=scan_pdf(pdf_path,total_pages,key,cancelled=cancelled,progress=progress,
                              loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text, source_pages=format_crossrefs(result,error,action.value)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi gönderme raporu gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text,source_pages)
    if action.kind in ('navigation_contents','navigation_links'):
        if total_pages <= 0:
            return LocalResult('Yüklenmiş fiziksel sayfa sayısı bilinmiyor; PDF gezinme adayları taranmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_navigation_audit import scan_navigation, format_navigation
        result, error = scan_navigation(pdf_path, total_pages,cancelled=cancelled,progress=progress,
                                        loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text, source_pages = format_navigation(result, error, 'links' if action.kind == 'navigation_links' else 'contents')
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi gezinme raporu gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text, source_pages)
    if action.kind == 'note_help':
        return LocalResult('Numaralı adaylar için “dipnot ara: 18” biçimini ve 1–9999 arasında rakam kullanın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'note_context':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; dipnot adayları taranmadı. Çevrimiçi istek yapılmadı.')
        from pdfchat_note_context import scan_note_context, format_note_context
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            result,error=scan_note_context(pdf_path,pages,cancelled=cancelled,progress=progress,
                                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
            check()
            text,source_pages=format_note_context(result,pages,error,action.value,check=check)
            check()
            return LocalResult(text,source_pages)
        except InterruptedError:
            return LocalResult('İşlem durduruldu; kısmi dipnot adayları ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'table_links':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; tablo bağlantıları taranmadı.')
        from pdfchat_table_evidence import audit_table_links
        text, source_pages = audit_table_links(pdf_path, pages,cancelled=cancelled,progress=progress,
                                               loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi tablo bağlantısı raporu gösterilmedi. Çevrimiçi istek yapılmadı.')
        return LocalResult(text, source_pages)
    if action.kind == 'citation_inventory':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; atıf adayları taranmadı.')
        from pdfchat_citation_inventory import scan_pages, format_inventory
        class _CitationSnapshotChanged(Exception):pass
        def check():
            if cancelled():raise InterruptedError()
            try:current=bool(snapshot_current())
            except Exception:current=False
            if not current:raise _CitationSnapshotChanged()
        try:
            check()
            inventory=scan_pages(pages,check=check,progress=progress)
            check()
            text,source_pages=format_inventory(inventory,action.value,check=check)
            check()
            return LocalResult(text,source_pages)
        except InterruptedError:
            return LocalResult('Atıf taraması durduruldu; kısmi adaylar ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _CitationSnapshotChanged:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'extraction_audit':
        if not known:
            return LocalResult('Yüklenmiş fiziksel sayfa sınırları doğrulanamadı; metin karşılaştırması yapılmadı.')
        from pdfchat_extraction_audit import audit_pdf, format_audit
        results, error = audit_pdf(pdf_path, pages, cancelled=cancelled, progress=progress,
                                   loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
        text, source_pages = format_audit(results, error, load_identity_known=loaded_pdf_sha256 is not None)
        if cancelled():return LocalResult('Metin karşılaştırması durduruldu; kısmi sonuç gösterilmedi. Çevrimiçi istek yapılmadı.')
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        return LocalResult(text, source_pages)
    if action.kind == 'extract_summary':
        from pdfchat_extract_summary import select_summary, scope_text
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            check()
            if not known:raise ValueError('Fiziksel sayfa sınırları doğrulanamadı; yanlış kaynak gösterilmedi.')
            progress('Yerel özet için dil araçları hazırlanıyor');check()
            nlp=nlp_factory() if nlp_factory else None
            check()
            selection=select_summary(pages,12000,bm25_index=bm25_index,spacy_nlp=nlp,check=check,progress=progress)
            check()
            scope=scope_text(selection);check()
            body=selection.context;check()
            return LocalResult('**Yerel çıkarımsal özet — 0 API çağrısı**\n\n'
                               'Kaynak yalnız uygulamada yüklü metindir; disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez.\n\n'
                               +(summary_bm25_note+'\n\n' if summary_bm25_note else '')+scope+'\n\n'+body,selection.represented)
        except InterruptedError:
            return LocalResult('Yerel özet durduruldu; kısmi seçki ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        except ValueError as exc:
            return LocalResult('Yerel özet oluşturulamadı: '+str(exc)+' Çevrimiçi istek yapılmadı.')
    if action.kind == 'page_reference_error':
        return LocalResult(action.value)
    if action.kind == 'page_text_slice_help':
        return LocalResult('Yerel metin parçası: sayfa 12 metni: 24001-48000. '
                           'Tek fiziksel sayfa, 1’den başlayan ve uçları dahil karakter konumları; '
                           'istek başına en fazla 24.000 karakter. Otomatik devam komutunda verilen '
                           'metin parmak izini de kopyalayın. Çevrimiçi istek yapılmadı.')
    if action.kind in ('page','range','range_full','page_text_slice','stats'):
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            check();result=_loaded_text_action(action,pages,known,total_pages,check=check,progress=progress);check()
            disclosure=('Kaynak yalnız uygulamada yüklü metindir; disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez. '
                        'Çıkarılmış/OCR metni eksik veya hatalı olabilir. Yeni OCR ve çevrimiçi istek yapılmadı.')
            if action.kind=='page_text_slice' and '\n\n' in result.text:
                header,body=result.text.split('\n\n',1)
                text=header+'\n'+disclosure+'\n\n'+body
            else:text=disclosure+'\n\n'+result.text
            check()
            return LocalResult(text,result.pages)
        except InterruptedError:
            return LocalResult('Yerel işlem durduruldu; kısmi metin, sayım ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    if action.kind in ('search','pages_with','count_matches','candidates','headings'):
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            check()
            if action.kind=='search':result=_search(action.value,pages,known,check=check,progress=progress)
            elif action.kind in ('pages_with','count_matches'):result=_page_matches(action.value,pages,known,action.kind,check=check,progress=progress)
            elif action.kind=='candidates':result=_candidates(action.value,pages,known,check=check,progress=progress)
            else:result=_headings(pages,known,check=check,progress=progress)
            check()
            return LocalResult(result.text+'\n\nKaynak yalnız uygulamada yüklü metindir; disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez. Çıkarılmış veya OCR metni eksik ya da hatalı olabilir; eşleşme veya aday bulunmaması PDF’de yokluğu kanıtlamaz. Yeni OCR ve çevrimiçi istek yapılmadı.',result.pages)
        except InterruptedError:
            return LocalResult('Yerel arama durduruldu; kısmi eşleşmeler ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
    if action.kind == 'bm25':
        from pdfchat_ocr_index import _guard_loaded_identity, _LoadedIdentityError
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(None,snapshot_current)
        try:
            check();result=_bm25(action.value,bm25_index,known,total_pages,check=check,progress=progress);check()
            disclosure=('İndeks yüklü metne ve daha önce PDF’den eklenmiş tablo adaylarına dayanabilir; '
                        'disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez. '
                        'Çıkarım, tablo ve sıralama eksik veya hatalı olabilir; eşleşme olmaması belgede yokluğu kanıtlamaz. '
                        'Yeni OCR ve çevrimiçi istek yapılmadı.')
            return LocalResult(result.text+'\n\n'+disclosure,result.pages)
        except InterruptedError:
            return LocalResult('Yerel BM25 araması durduruldu; kısmi adaylar ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.')
        except _LoadedIdentityError:
            return LocalResult('Yüklü PDF kaydı veya BM25 indeksi değişti ya da bağı doğrulanamadı; yeniden açın veya indeksin hazırlanmasını bekleyin. Çevrimiçi istek yapılmadı.')
    if action.kind == 'calculate': return _calc(action.value)
    if action.kind in ('metadata', 'toc', 'tables', 'page_tables'):
        result=_pdf_action(action.kind,pdf_path,total_pages,cancelled=cancelled,progress=progress,
                           loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current,
                           value=(action.value or '') if action is not None else '')
        if cancelled():return LocalResult('İşlem durduruldu; kısmi rapor gösterilmedi. Çevrimiçi istek yapılmadı.')
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:return LocalResult('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Çevrimiçi istek yapılmadı.')
        return result
    raise ValueError('Bilinmeyen yerel işlem')


@dataclass(frozen=True)
class PageReference:
    """Explicit physical-page scope, or a safe local validation error."""
    pages: tuple[int, ...] = ()
    error: str = ''
    include_document: bool = False


def _wider_document_requested(query: str) -> bool:
    """Only explicit whole/other-document language triggers a second local search."""
    return bool(re.search(
        r"(?:tüm|bütün|diğer|kalan|geri kalan|genelindeki|genelinde)\s+(?:bir\s+)?(?:belge|kitap|pdf|sayfa|bölüm)"
        r"|(?:belge|kitap|kitab|pdf)(?:in|ın|un|ün|nin|nın|nun|nün)?\s+(?:diğer|geri kalanı|geri kalan|geneli|tamamı)"
        r"|(?:belge|kitap|pdf)\s+geneli"
        r"|(?:whole|entire)\s+(?:document|book)"
        r"|(?:other|remaining)\s+pages?|rest\s+of\s+(?:the\s+)?(?:document|book)", query, re.I))


def parse_page_reference(query: str, total_pages: int = 0) -> PageReference | None:
    """Resolve explicit page numbers/ranges without treating bare numbers as pages.

    Range expansion is bounded; pages are physical, not printed book numbers.
    An out-of-range or reversed range is an error rather than a silent fallback.
    """
    if _printed_page_scope(query) or re.search(r'\bpdf\s+(?:sayfa\s+)?etiketi\b', query, re.I):
        return PageReference(error='Basılı sayfa veya PDF etiketi otomatik hedeflenmez; önce sayfa eşleştirmesi komutunu kullanın.')
    q = _fold_text(query)
    if re.search(r'(?<!\w)-\s*\d+\s*\.?\s*(?:sayfa\w*|pages?\b)|\b(?:sayfa|page)\s*-\s*\d+', q):
        return PageReference(error='Negatif fiziksel sayfa numarası geçersiz.')
    nums = r'\d{1,100}(?:\s*\.?\s*(?:[-–—,]|ve|ile|and|to|through)\s*\d{1,100})*'
    after = re.compile(r'(?<!\w)(?:sayfa|page|sf\.?|p\.)(?:\s+(?:no|numarası|numarasi))?\s*[:#]?\s*(?P<nums>'+nums+r')(?!\d|[.,]\d)', re.I)
    before = re.compile(r'(?<![\w.,])(?P<nums>'+nums+r')\s*\.?\s*(?:sayfa(?!l[ıi]k)\w*|pages?\b)', re.I)
    expressions=[]
    matches=sorted([*after.finditer(q), *before.finditer(q)], key=lambda m:m.start())
    last_end=-1
    for match in matches:
        if match.start() < last_end:
            continue
        expressions.append(match.group('nums'))
        last_end=match.end()
    ordinals={'ilk':1,'birinci':1,'ikinci':2,'üçüncü':3,'ucuncu':3,'dördüncü':4,'dorduncu':4,
              'beşinci':5,'besinci':5,'altıncı':6,'altinci':6,'yedinci':7,'sekizinci':8,
              'dokuzuncu':9,'onuncu':10,'on birinci':11,'onbirinci':11,'on ikinci':12,'onikinci':12,
              'yirminci':20,'otuzuncu':30,'kırkıncı':40,'kirkinci':40,'ellinci':50,'yüzüncü':100,
              'yuzuncu':100,'first':1,'second':2,'third':3}
    if not expressions:
        numeric_ordinal = re.search(r"(?<![\w.,])(\d{1,100})['’]?(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)\s*(?:sayfa\w*|pages?\b)", q)
        if numeric_ordinal:
            expressions=[numeric_ordinal.group(1)]
    if not expressions:
        m=re.search(r'\b(sonuncu|son|last)\s+(?:sayfa\w*|page\b)',q,re.I)
        if m:
            return PageReference((total_pages,), include_document=_wider_document_requested(q)) if total_pages>0 else PageReference(error='Son sayfa için fiziksel sayfa sayısı bilinmiyor.')
        pattern=r'\b('+'|'.join(sorted(map(re.escape,ordinals),key=len,reverse=True))+r')\s+(?:sayfa\w*|page\b)'
        matches=list(re.finditer(pattern,q,re.I))
        if matches:
            expressions=[str(ordinals[m.group(1)]) for m in matches]
    if not expressions:
        return None
    pages=[]
    for expression in expressions:
        parts=re.split(r'\s*\.?\s*([-–—,]|ve|ile|and|to|through)\s*',expression)
        try:
            current=int(parts[0]); candidates=[current]
            for op, value in zip(parts[1::2],parts[2::2],strict=True):
                end=int(value)
                if op in ('-','–','—','to','through'):
                    if end<current:
                        return PageReference(error='Geçersiz sayfa aralığı: başlangıç bitişten büyük.')
                    if end-current>1000:
                        return PageReference(error='İstenen sayfa aralığı çok geniş; daha küçük bir aralık seçin.')
                    candidates.extend(range(current+1,end+1))
                else:
                    candidates.append(end)
                current=end
        except (ValueError,OverflowError):
            return PageReference(error='Sayfa numarası anlaşılamadı.')
        for n in candidates:
            if n<1 or (total_pages>0 and n>total_pages):
                suffix=f' Belge {total_pages} sayfa.' if total_pages>0 else ''
                return PageReference(error=f'{n}. fiziksel sayfa bulunmuyor.{suffix}')
            if n not in pages:
                pages.append(n)
    return PageReference(tuple(pages), include_document=_wider_document_requested(q))


_PAGE_SCOPE_MARKER = '[HEDEF SAYFA KAPSAMI KISITLI]'


def build_page_context(pdf_text: str, total_pages: int, reference: PageReference,
                       max_chars: int) -> str:
    """Extract requested physical pages without inferring missing pages.

    If they cannot fit, distribute the budget across up to 12 target pages and
    sample each page's beginning, middle and end, explicitly marking cuts.
    The caller should disclose _PAGE_SCOPE_MARKER to the user.
    """
    from pdfchat_extract_summary import physical_pages
    if reference.error:
        return reference.error
    if not reference.pages:
        return ''
    pages = physical_pages(pdf_text, total_pages)
    if any(n<1 or n>len(pages) for n in reference.pages):
        return 'İstenen fiziksel sayfa bulunmuyor; başka bir sayfa kullanılmadı.'
    budget = max(0, int(max_chars*.95))
    requested = list(reference.pages)
    max_page_count = max(1, min(12, (budget-120)//200))
    if len(requested) > max_page_count:
        if max_page_count == 1:
            chosen = [requested[len(requested)//2]]
        else:
            indexes = sorted(set(round(i*(len(requested)-1)/(max_page_count-1))
                                 for i in range(max_page_count)))
            chosen = [requested[i] for i in indexes]
    else:
        chosen = requested
    headers=[f'\n--- Sayfa {n} ---\n' for n in chosen]
    bodies=[(pages[n-1].strip() if pages[n-1].strip() not in ('', '[OCR hatası]', '[boş sayfa]') else '[Bu fiziksel sayfadan çıkarılabilir metin yok veya OCR başarısız; boş ya da taranmış olabilir.]')
            for n in chosen]
    full=''.join(h+b for h,b in zip(headers,bodies,strict=True))
    if len(chosen)==len(requested) and len(full)<=budget:
        return full
    if budget < 120:
        return (_PAGE_SCOPE_MARKER + ' Sayfa bağlamı için bütçe yetersiz.')[:budget]
    omitted=len(requested)-len(chosen)
    prefix=(_PAGE_SCOPE_MARKER + ' İstenen sayfaların metni bütçeye sığmadı; '
            + (f'{omitted} sayfa örneklemede dışarıda kaldı. ' if omitted else '')
            + 'Gösterilen sayfalar kısaltılmış olabilir; eksik yerleri gördüğünü varsayma.\n')
    capacity=budget-len(prefix)-sum(map(len,headers))
    if capacity < len(chosen)*30:
        return (_PAGE_SCOPE_MARKER + ' Sayfa bağlamı için bütçe yetersiz.')[:budget]
    allocations=[0]*len(chosen)
    remaining=capacity
    pending=set(range(len(chosen)))
    while pending and remaining:
        share=max(1,remaining//len(pending))
        progress=0
        for i in sorted(pending):
            added=min(share,len(bodies[i])-allocations[i],remaining)
            allocations[i]+=added;remaining-=added;progress+=added
        pending={i for i in pending if allocations[i]<len(bodies[i])}
        if not progress:break
    def excerpt(body,limit):
        if len(body)<=limit:return body
        separator='\n[... sayfa metni atlandı ...]\n'
        if limit<3*40+2*len(separator):
            return body[:max(0,limit-1)]+'…'
        width=(limit-2*len(separator))//3
        mid=(len(body)-width)//2
        return body[:width]+separator+body[mid:mid+width]+separator+body[-width:]
    result=prefix+''.join(h+excerpt(body,n) for h,body,n in zip(headers,bodies,allocations,strict=True))
    if len(result)>budget:  # aday-66 (dr9-S5): assert 'python -O' altında kaybolur
        raise ValueError(f'Özet bütçesi aşıldı: {len(result)} > {budget}')
    return result
