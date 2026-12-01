"""Bounded, model-free citation/note candidates with physical-page provenance.

This is an inventory, not bibliographic verification. Never modify the PDF,
search the web, or infer links by footnote number.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import defaultdict
from bisect import bisect_right
import re
import unicodedata

MAX_PAGE_CHARS = 500_000
MAX_PAGE_LINES = 50_000
MAX_ITEMS = 12
MAX_MARKS = 8
MAX_STORED = 5_000  # per category; overflow is disclosed
_YEAR = r'(?:1[5-9]\d{2}|20\d{2})[a-z]?'
_UPPER = r'[A-ZÇĞİÖŞÜÀ-ÖØ-Þ]'
_CAP = _UPPER + r"[^\W\d_]{0,79}(?:['’\-][^\W\d_]{1,80}){0,3}"
_NAME = r'(?:(?:de|del|della|di|da|van|von|der|la|le)\s+){0,2}' + _CAP + r'(?:\s+' + _CAP + r'){0,2}'
_AUTHORS = _NAME + r'(?:\s*(?:,?\s*(?:ve|and|ile|&)\s*' + _NAME + r'|(?:vd\.|et\s+al\.)))?'
_NARRATIVE = re.compile(r'(?<![\w])(?P<names>' + _AUTHORS + r')\s*\(\s*(?P<year>' + _YEAR + r')\s*\)')
_PAREN = re.compile(r'\(\s*(?P<names>' + _AUTHORS + r')\s*,\s*(?P<year>' + _YEAR + r')\s*\)')
_NUMBERED = re.compile(r'^\s*(?:\[(\d{1,4})\]|(\d{1,4})[.)])\s+(\S.*)$')
_APA = re.compile(r'^\s*(?P<name>' + _NAME + r')\s*,\s*(?:' + _UPPER + r'\.\s*){1,4}\(\s*(?P<year>' + _YEAR + r')\s*\)')
_INITIAL_AUTHOR = re.compile(r'(?<!\w)(?:' + _UPPER + r'\.\s*){1,4}(?P<name>' + _NAME + r')\s*,')
_YEARS = re.compile(r'(?<!\d)(' + _YEAR + r')(?!\w)')
_HEADING = re.compile(r'^\s*(?:#{1,6}\s*)?(?:kaynakça|kaynaklar|bibliyografya|references|bibliography|dipnotlar|sonnotlar|endnotes|notes)\s*[:.]?\s*$', re.I)
_MARK = re.compile(r'(?<!\d)(?<=[\w.,;:!?…\]\)])[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,4}(?![⁰¹²³⁴⁵⁶⁷⁸⁹])')
_URL = re.compile(r'(?:https?://|www\.|[\w-]+\.(?:com|org|net|it|tr|edu)\b)', re.I)
_REPEAT = re.compile(r'\b(?:aynı yazar|a\.\s*g\.\s*e\.|ibid\.|op\.\s*cit\.)', re.I)


@dataclass(frozen=True)
class Item:
    page: int
    start: int
    end: int
    text: str
    author: str = ''
    year: str = ''


@dataclass(frozen=True)
class Inventory:
    scanned: int
    total: int
    skipped: tuple[int, ...]
    headings: tuple[Item, ...]
    citations: tuple[Item, ...]
    entries: tuple[Item, ...]
    marks: tuple[Item, ...]
    matches: tuple[tuple[Item, Item], ...]
    overflow: tuple[tuple[str, int], ...] = ()


def _soyad(author: str) -> str:
    """Eşleşme anahtarı: tam adın SON belirteci ('Ahmet Yılmaz'→'yılmaz',
    'Bkz Yılmaz'→'yılmaz', 'de La Boétie'→'boétie'); künye tarafındaki
    'Soyadı, A.' biçimiyle buluşur (aday 10)."""
    parcalar = author.strip().split()
    return _key(parcalar[-1]) if parcalar else ""


def _key(s: str) -> str:
    return unicodedata.normalize('NFC', s).translate(str.maketrans({'I':'ı','İ':'i'})).casefold()


def _single_author(names: str) -> str:
    # Coauthors and abbreviated multi-author citations are not linked.
    if re.search(r'(?:\b(?:ve|and|ile|vd|et)\b|&|,)', names, re.I):
        return ''
    return ' '.join(names.split())


def _excerpt(s: str, limit: int = 260) -> str:
    s = ' '.join(s.split())
    return s[:limit] + ('… [kısaltıldı]' if len(s) > limit else '')


def _checked_iter(items, check):
    for index,item in enumerate(items):
        if index % 64 == 0:check()
        yield item


def _note_entries(text: str, page: int, *, check=lambda:None) -> tuple[list[Item], list[tuple[int,int]]]:
    """Only anchored candidate entries; joined continuations stay on this page."""
    lines = list(_checked_iter(re.finditer(r'[^\n]*(?:\n|$)', text),check))
    entries, spans = [], []
    i = 0
    while i < len(lines):
        if i%64==0:check()
        line = lines[i].group().rstrip('\n\r')
        m = _NUMBERED.match(line)
        if m:
            start = lines[i].start()
            pieces = [line.strip()]
            end = lines[i].end()
            j = i + 1
            # Do not jump over blank lines, headings, separate entries or pages.
            while j < len(lines) and sum(map(len, pieces)) < 800:
                if j%64==0:check()
                nxt = lines[j].group().strip()
                if not nxt or _NUMBERED.match(nxt) or nxt.startswith('#') or re.fullmatch(r'\d{1,4}', nxt):
                    break
                pieces.append(nxt)
                end = lines[j].end()
                j += 1
            joined = ' '.join(pieces)
            body = ' '.join([m.group(3)] + pieces[1:])
            author_match = _INITIAL_AUTHOR.search(body)
            # Numaralı künye "Soyadı, A. (yıl)" biçiminde de olabilir (APA/IEEE).
            apa_match = None if author_match else _APA.match(body)
            years = {y.group(1) for y in _YEARS.finditer(body)}
            # A number alone isn't a bibliographic entry. Unresolved short forms
            # are listed without guessing their author or year.
            if (author_match or _REPEAT.search(body) or (years and (',' in body or _NARRATIVE.search(body)))
                    or _URL.search(body)):
                if author_match:
                    author = author_match.group('name')
                    initial_hits = len(list(_INITIAL_AUTHOR.finditer(body)))
                    unambiguous = initial_hits == 1 and len(years) == 1
                elif apa_match:
                    author = apa_match.group('name')
                    unambiguous = len(years) == 1
                else:
                    author, unambiguous = '', False
                entries.append(Item(page,start,end,joined, author if unambiguous else '',
                                    next(iter(years)) if unambiguous else ''))
                spans.append((start,end))
                i = max(i+1,j)
                continue
        apa = _APA.match(line)
        if apa:
            start,end = lines[i].start(),lines[i].end()
            entries.append(Item(page,start,end,line,apa.group('name'),apa.group('year')))
            spans.append((start,end))
        i += 1
    return entries, spans


def scan_pages(pages: list[str], *, check=lambda:None, progress=lambda _:None) -> Inventory:
    citations, entries, headings, marks, skipped = [], [], [], [], []
    overflow = defaultdict(int)
    def retain(items, item, category):
        if len(items) < MAX_STORED:
            items.append(item)
        else:
            overflow[category] += 1
    for number, page in enumerate(pages, 1):
        check();progress(f'Atıf adayları: fiziksel sayfa {number}/{len(pages)}');check()
        if (len(page) > MAX_PAGE_CHARS or page.count('\n') > MAX_PAGE_LINES
                or not page.strip() or page.strip() in ('[OCR hatası]', '[boş sayfa]')):
            skipped.append(number)
            continue
        for line in _checked_iter(re.finditer(r'[^\n]+',page),check):
            if _HEADING.fullmatch(line.group()):
                retain(headings, Item(number,line.start(),line.end(),_excerpt(line.group())), 'başlık')
        page_entries, spans = _note_entries(page, number, check=check)
        for entry in _checked_iter(page_entries,check):
            retain(entries, entry, 'künye')
        candidates = sorted([*_checked_iter(_NARRATIVE.finditer(page),check), *_checked_iter(_PAREN.finditer(page),check)], key=lambda m:(m.start(),m.end()))
        check()
        starts = [start for start, _ in spans]
        last_end = -1
        for match in _checked_iter(candidates,check):
            span_index = bisect_right(starts, match.start()) - 1
            inside_entry = span_index >= 0 and match.start() < spans[span_index][1]
            if match.start() < last_end or inside_entry:
                continue
            last_end = match.end()
            names=match.group('names')
            context = _excerpt(page[max(0,match.start()-60):min(len(page),match.end()+60)])
            retain(citations, Item(number,match.start(),match.end(),
                                  f'Tespit: {match.group(0)} — …{context}…',
                                  _single_author(names),match.group('year')), 'atıf')
        for match in _checked_iter(_MARK.finditer(page),check):
            retain(marks, Item(number,match.start(),match.end(),_excerpt(page[max(0,match.start()-45):min(len(page),match.end()+45)],140)), 'üst simge')
    entry_index = defaultdict(list)
    check()
    for entry in _checked_iter(entries,check):
        if entry.author and entry.year:
            entry_index[(_soyad(entry.author),_key(entry.year))].append(entry)
    matches=[]
    for c in _checked_iter(citations,check):
        if c.author and c.year and not overflow['künye']:
            possible = entry_index.get((_soyad(c.author),_key(c.year)),[])
            if len(possible) == 1:
                matches.append((c, possible[0]))
    check()
    return Inventory(len(pages)-len(skipped),len(pages),tuple(skipped),tuple(headings),tuple(citations),tuple(entries),tuple(marks),tuple(matches),tuple((k,v) for k,v in overflow.items() if v))


def format_inventory(inv: Inventory, term: str = '', *, check=lambda:None) -> tuple[str, tuple[int, ...]]:
    """All pages scanned; filter is applied to detected candidate text only."""
    check()
    needle = _key(term.strip())
    def _icerik(metin: str) -> str:
        # 'Tespit: …' etiketi rapor-süsüdür; süzgeç etiket kelimesinde yanlış
        # tüm adayları getirmesin (aday 10) — yalnız gerçek aday metni taranır.
        return metin[len('Tespit: '):] if metin.startswith('Tespit: ') else metin
    def select(items):
        return [item for item in _checked_iter(items,check) if not needle or needle in _key(_icerik(item.text))]
    citations, entries, marks = select(inv.citations), select(inv.entries), select(inv.marks)
    matches = [(a,b) for a,b in _checked_iter(inv.matches,check) if not needle or needle in _key(_icerik(a.text)) or needle in _key(_icerik(b.text))]
    heading_str=', '.join(str(h.page) for h in inv.headings[:30]) or 'tespit edilmedi'
    if len(inv.headings)>30:
        heading_str += f' (ilk 30; saklanan {len(inv.headings)})'
    lines = [
        '**Yerel atıf ve kaynak adayları — 0 API çağrısı**',
        'Kaynak yalnız uygulamada yüklü metindir; disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez.',
        f'Fiziksel sayfa: {inv.total}; taranan: {inv.scanned}; boş, OCR hatalı, çok büyük veya çok satırlı olduğu için atlanan: {len(inv.skipped)}.' +
        (f' İlk atlanan sayfalar: {", ".join(map(str,inv.skipped[:30]))}.' if inv.skipped else ''),
        f'Kaynakça/notlar başlık adayı olan fiziksel sayfalar: {heading_str}. Başlığın tespiti, bölümün sınırlarını veya eksiksiz kaynakça taramasını doğrulamaz.',
        ('Aday metninde ve çevresinde tam ifade süzgeci: ' + _excerpt(term, 100) + '. ' if needle else '') +
        'Taranan biçimler: Soyadı (yıl), (Soyadı, yıl) ve Soyadı, A. (yıl) (1500–2099, isteğe bağlı a–z yıl eki); numaralı künyeye benzeyen satırlar ve üst simge sayı adayları.',
    ]
    if inv.overflow:
        lines.append('Bellek sınırı nedeniyle bazı adaylar saklanmadı: ' +
                     ', '.join(f'{kind}: {count}' for kind,count in inv.overflow) +
                     '. Sayılar/süzgeç sonuçları eksik olabilir; künye sınırı aşıldıysa eşleştirme yapılmaz (saklanamayan künyeler tekillik denetimini yanıltıp yanlış eşleşme üretir; bilinçli tercih).')
    source_pages = []
    def add_page(i):
        if i not in source_pages: source_pages.append(i)
    for heading in inv.headings[:30]:
        add_page(heading.page)
    def section(label, items, limit):
        lines.append(f'{label}: {len(items)} aday' + (f' (ilk {limit} gösteriliyor)' if len(items)>limit else '') + '.')
        for item in items[:limit]:
            lines.append(f'- Fiziksel sayfa {item.page}: {_excerpt(item.text)}')
            add_page(item.page)
    section('Metin içi yazar–yıl',citations,MAX_ITEMS)
    section('Numaralı not/künye veya künye satırı',entries,MAX_ITEMS)
    section('Üst simge sayı',marks,MAX_MARKS)
    lines.append(f'Tekil aynı yazar–yıl ile eşleşen künye adayı: {len(matches)}' +
                 (f' (ilk {MAX_ITEMS} gösteriliyor)' if len(matches)>MAX_ITEMS else '') + '.')
    for c,e in matches[:MAX_ITEMS]:
        lines.append(f'- Atıf sayfa {c.page}: {_excerpt(c.text)}\n  Künye adayı sayfa {e.page}: {_excerpt(e.text)}')
        add_page(c.page); add_page(e.page)
    lines.append('Bunlar otomatik desen adaylarıdır; sayılanlar belgedeki tüm atıflar değildir. '
                 'Numaralı notlarla üst simge sayılar otomatik ilişkilendirilmez; numaralar bölümlerde tekrarlanabilir. '
                 'Tekil ad–yıl eşleşmesi de aynı eseri veya iddianın doğruluğunu kanıtlamaz. '
                 'Çok yazarlı, kurumsal, sayısal ve farklı atıf biçimleri, çok sayfalı notlar veya OCR atlanabilir. '
                 'Yazar–yıl gibi görünen yer/kurum adı veya kitap başlığı yanlış aday olabilir. '
                 'Eşleşme bulunmaması kaynakçanın ya da kaynağın bulunmadığı anlamına gelmez. Web doğrulaması yapılmadı.')
    check()
    return '\n\n'.join(lines),tuple(source_pages)
