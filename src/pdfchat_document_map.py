"""Yerel belge haritası: 200+ sayfalık belgeler için bölüm→sayfa eşlemesi.

İşlik 3 — harita tamamen yerde kurulur (ağ yok, ek API isteği yok), disk
önbelleğine bir kez yazılır ve sonraki koşularda oradan yüklenir. Seçkin
bölüm kapsamı bağlamın başına tek satır özet olarak eklenir; istek sayısı
değişmez (tek ekonomik istek korunur). Map-reduce kullanılmaz.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from pathlib import Path

MAP_VER = 1
LARGE_DOC_PAGES = 200
_HEADER_RE = re.compile(r'^--- Sayfa (\d+) ---', re.MULTILINE)
_DOTTED_HEADING = re.compile(r'^\s{0,12}(\d+(?:\.\d+){1,4})\.?\s+(\S.{2,87})$')
_LIST_HEADING = re.compile(r'^\s{0,12}(\d{1,3})[.)]\s+([A-ZÇĞİÖŞÜ]\S.{1,86})$')
_CAPS_NUMBERED = re.compile(r'^\s{0,12}(\d{1,3})\s+([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ0-9 .\-]{2,80})$')


def _numbered_heading(line):
    m = _DOTTED_HEADING.match(line) or _LIST_HEADING.match(line) or _CAPS_NUMBERED.match(line)
    return (m.group(1), m.group(2)) if m else None
_CAPS_HEADING = re.compile(r'^\s{0,12}([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ0-9\s.\-]{4,88})$')
_PAGE_MARKER = re.compile(r'^--- Sayfa \d+ ---$', re.MULTILINE)


def document_map_fingerprint(pdf_text: str, page_count: int) -> str:
    digest = hashlib.sha256()
    digest.update(f'{page_count}\x00'.encode('utf-8'))
    digest.update(pdf_text.encode('utf-8', 'replace'))
    return digest.hexdigest()


def _clean_title(raw: str) -> str:
    return re.sub(r'\s{2,}', ' ', raw).strip(' \t.:—-')


def build_document_map(pages: list[str]) -> dict:
    """Sayfa metinlerinden bölüm→sayfa haritası kurar (seviye 1: bölüm başlangıcı).

    Başlık sezgileri: numaralı başlıklar ("3.2 Deney Düzeneği") ve kısa
    tamamen büyük harfli satırlar. Numaralı başlık daha güvenilirdir; ikisi
    aynı sayfada üst üste binmez.
    """
    sections: list[dict] = []
    for page_idx, text in enumerate(pages):
        start = None
        title = ''
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or _PAGE_MARKER.match(stripped):
                continue
            numbered = _numbered_heading(line)
            caps = None if numbered else _CAPS_HEADING.match(line)
            if numbered and len(numbered[1].split()) <= 14:
                start = page_idx + 1
                title = f'{numbered[0]} {_clean_title(numbered[1])}'
                break
            if caps and 1 <= len(caps.group(1).split()) <= 12:
                start = page_idx + 1
                title = _clean_title(caps.group(1))
                break
        if start is not None and (not sections or sections[-1]['start'] != start):
            if sections and title.casefold() == sections[-1]['title'].casefold():
                continue
            sections.append({'title': title, 'start': start})
    if not sections:
        sections = [{'title': 'Belge', 'start': 1}]
    for i, section in enumerate(sections):
        end = sections[i + 1]['start'] - 1 if i + 1 < len(sections) else len(pages)
        section['end'] = max(section['start'], end)
    return {'_ver': MAP_VER, 'page_count': len(pages), 'sections': sections}


def map_cache_path(data_dir: str | Path, fingerprint: str) -> Path:
    return Path(data_dir) / 'cache' / 'document_maps' / f'{fingerprint[:32]}.json'


def load_document_map(data_dir: str | Path, fingerprint: str) -> dict | None:
    path = map_cache_path(data_dir, fingerprint)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('_ver') != MAP_VER:
        return None
    sections = data.get('sections')
    if (not isinstance(sections, list) or not sections
            or not isinstance(data.get('page_count'), int)):
        return None
    return data


def save_document_map(data_dir: str | Path, fingerprint: str, docmap: dict) -> None:
    path = map_cache_path(data_dir, fingerprint)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(docmap, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)


def get_or_build_document_map(pdf_text: str, pages: list[str],
                              data_dir: str | Path) -> tuple[dict, str]:
    """Önbellekten yükler; yoksa bir kez kurar ve diske yazar.

    Returns:
        (docmap, kaynak) — kaynak "cache" veya "build".
    """
    fingerprint = document_map_fingerprint(pdf_text, len(pages))
    cached = load_document_map(data_dir, fingerprint)
    if cached is not None and cached.get('page_count') == len(pages):
        return cached, 'cache'
    docmap = build_document_map(pages)
    try:
        save_document_map(data_dir, fingerprint, docmap)
    except OSError as exc:
        # aday-66 (dr9-S1): yazılamazsa her-açılışta-rebuild; sebep logda.
        logging.getLogger('pdfchat').warning(
            "Belge haritası yazılamadı (%s…): %s", fingerprint[:12], exc)
    return docmap, 'build'


def split_pages(pdf_text: str) -> list[str]:
    if '\f' in pdf_text:
        return pdf_text.split('\f')
    return [pdf_text]


def sections_for_pages(docmap: dict, selected_pages: list[int]) -> list[dict]:
    """Seçili 1-tabanlı sayfaları kapsayan bölümleri döndürür (sıralı, tekrarsız)."""
    wanted = set(selected_pages)
    covered: list[dict] = []
    for section in docmap.get('sections', []):
        if any(section['start'] <= page <= section['end'] for page in wanted):
            covered.append({'title': section['title'],
                            'start': section['start'], 'end': section['end']})
    return covered


def scope_line(docmap: dict, selected_pages: list[int]) -> str:
    sections = sections_for_pages(docmap, selected_pages)
    listed = ', '.join(f"{s['title']} (s.{s['start']}–{s['end']})"
                       for s in sections[:8])
    if len(sections) > 8:
        listed += f' +{len(sections) - 8} bölüm'
    return (f"[Yerel belge haritası: {docmap['page_count']} sayfa, "
            f"{len(docmap['sections'])} bölüm; seçki {len(set(selected_pages))} sayfa "
            f"→ {listed}]")


def select_section_pages(docmap: dict, page_scores: dict[int, float],
                         max_pages: int) -> list[int]:
    """Bölüm skorlarını sayfa skorlarından toplar; en iyi bölümlerin sayfalarını
    bütçeye kadar seçer (yerel sayfa seçkisi; ağ/istek kullanmaz)."""
    if max_pages <= 0:
        return []
    section_scores: list[tuple[float, int, int]] = []
    for section in docmap.get('sections', []):
        members = [page_scores[p] for p in range(section['start'], section['end'] + 1)
                   if p in page_scores]
        if members:
            section_scores.append((sum(members), section['start'], section['end']))
    section_scores.sort(key=lambda row: (-row[0], row[1]))
    chosen: list[int] = []
    for _score, start, end in section_scores:
        for page in range(start, end + 1):
            if len(chosen) >= max_pages:
                return sorted(set(chosen))
            chosen.append(page)
    return sorted(set(chosen))


def augment_context_with_document_map(result: str, pdf_text: str,
                                      bm25_index=None,
                                      data_dir: str | Path | None = None,
                                      large_doc_pages: int = LARGE_DOC_PAGES) -> str:
    """Bağlama harita kapsam satırı ekler; küçük belgelerde dokunmaz.

    Sayfa metinleri sırasıyla bm25_index._pages, sonuç işaretleri ve \f
    bölünmesinden türetilir; harita disk önbelleğinden gelir (yoksa bir kez
    kurulur). Başarısızlık sonucu bozmamalı: çağıran yalnız debug loglar.
    """
    if not isinstance(result, str) or not result:
        return result
    pages: list[str] | None = None
    for candidate in (getattr(bm25_index, '_pages', None),):
        if isinstance(candidate, list) and candidate:
            pages = [p if isinstance(p, str) else '' for p in candidate]
            break
    if pages is None:
        pages = split_pages(pdf_text or '')
    if len(pages) < large_doc_pages:
        return result
    if data_dir is None:
        from pdf_chat_app_v44 import DATA_DIR as _data_dir  # geç bağlama
        data_dir = _data_dir
    docmap, source = get_or_build_document_map(pdf_text, pages, data_dir)
    selected = sorted({int(m.group(1)) for m in _HEADER_RE.finditer(result)
                       if int(m.group(1)) <= len(pages)})
    if not selected:
        return result
    import logging
    logging.getLogger('pdfchat').info(
        'Belge haritası: %d sayfa/%d bölüm (%s); seçki %d sayfayı kapsıyor',
        docmap['page_count'], len(docmap['sections']), source, len(selected))
    return scope_line(docmap, selected) + '\n' + result
