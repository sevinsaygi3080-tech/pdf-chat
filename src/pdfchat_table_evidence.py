"""Conservative, supplemental PDF table candidates for local retrieval.

The source text is never replaced.  Scanning is heuristic and intentionally
incomplete; the header and the source document's semantics are not verified.
"""
from __future__ import annotations

import hashlib
import math
import logging
import re
import threading
from collections import OrderedDict
from pathlib import Path
from contextlib import contextmanager
from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, _LoadedIdentityError, Identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

log = logging.getLogger('pdfchat.table_evidence')
TABLE_MARKER = '[Tablo adayı; ilk satır başlık olarak yorumlandı] '
TABLE_LOCK = threading.RLock()  # find_tables uses module-global state
_CACHE_LOCK = threading.Lock()
_CACHE: OrderedDict[tuple, tuple[threading.Event, list]] = OrderedDict()
_NUMBERS = re.compile(r'(?<!\w)[+−–-]?\d[\d.,]*%?')
_LETTERS = re.compile(r'[a-zA-ZçğıöşüÇĞİÖŞÜ]')
# A line starting with an explicit numbered label, not a reference embedded in
# a sentence. Multiline captions are conservatively rejected below.
_CAPTION = re.compile(r'^(?P<kind>Tablo|Çizelge|Table)\s+'
                      r'(?P<number>\d{1,4}(?:[.\-]\d{1,4}){0,4})'
                      r'(?:\.(?=\s|$)|[:–—-](?=\s|$))\s*.*$', re.I)
CAPTION_MARKER = '[Yakın etiket satırı adayı: '


def find_line_tables(page):
    """Use the original line-based detector even if pymupdf4llm enables layout.

    New PyMuPDF versions may infer cell boundaries after pymupdf4llm import;
    that can fabricate a split merged cell. Older releases lack use_layout.
    """
    try:
        return page.find_tables(use_layout=False)
    except TypeError as exc:
        if 'use_layout' not in str(exc) or 'keyword' not in str(exc):
            raise
        return page.find_tables()


def _page_lines(page):
    """Text lines in PDF coordinates; malformed geometry yields no labels."""
    import fitz
    lines = []
    for block in page.get_text('dict', flags=fitz.TEXTFLAGS_TEXT).get('blocks', []):
        if block.get('type') != 0:
            continue
        for line in block.get('lines', []):
            text = ' '.join(''.join(s.get('text', '') for s in line.get('spans', [])).split())
            box = line.get('bbox', ())
            if not text:
                continue
            if len(box) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box):
                return []
            x0, y0, x1, y1 = box
            if x1 <= x0 or y1 <= y0:
                return []
            lines.append((text, (float(x0),float(y0),float(x1),float(y1))))
            if len(lines) > 2000:
                return []
    return lines


def _label_associations(page, tables):
    """Return unique same-page label-line candidates keyed by table index.

    Only one line can match one table and vice versa; ambiguous geometry,
    intervening text, repeated label numbers and non-aligned candidates abstain.
    This is not semantic validation and does not resolve cross-page references.
    """
    lines = _page_lines(page)
    if not lines or not tables or len(tables) > 100:
        return {}
    boxes = []
    for table in tables:
        try:
            box = tuple(float(v) for v in table.bbox)
            if (len(box) != 4 or not all(math.isfinite(v) for v in box)
                    or box[2] <= box[0] or box[3] <= box[1]):
                return {}
            boxes.append(box)
        except (TypeError, ValueError, AttributeError):
            return {}
    labels = []
    for line_idx, (text, box) in enumerate(lines):
        match = _CAPTION.fullmatch(text)
        if match and len(text) <= 140 and '|' not in text:
            labels.append((line_idx, text, box, (match.group('kind').casefold(), match.group('number'))))
    # Duplicate numbers on this page are ambiguous even when geometry is close.
    from collections import Counter
    numbers = Counter(row[3] for row in labels)
    labels = [row for row in labels if numbers[row[3]] == 1]
    table_to_labels = {}; label_to_tables = {}
    for table_idx, (x0,y0,x1,y1) in enumerate(boxes):
        for line_idx, text, (lx0,ly0,lx1,ly1), _ in labels:
            if abs(lx0-x0) > 12 or lx0 >= x1 or lx1 <= x0:
                continue
            if ly1 <= y0:
                gap, low, high = y0-ly1, ly1, y0
            elif ly0 >= y1:
                gap, low, high = ly0-y1, y1, ly0
            else:
                continue
            if gap > 28:
                continue
            # A wrapped caption or paragraph between label and table makes the
            # association unclear; ignore other columns outside this table.
            if any(j != line_idx and low < (b[1]+b[3])/2 < high and
                   b[2] > x0 and b[0] < x1 for j,(_,b) in enumerate(lines)):
                continue
            table_to_labels.setdefault(table_idx,[]).append((line_idx,text))
            label_to_tables.setdefault(line_idx,[]).append(table_idx)
    return {idx: entries[0][1] for idx,entries in table_to_labels.items()
            if len(entries)==1 and len(label_to_tables[entries[0][0]])==1}


def _candidate_page(page_text: str) -> bool:
    # An inexpensive prefilter only; textual and sparse tables may be missed.
    return sum(len(_NUMBERS.findall(line)) >= 3 for line in page_text.splitlines()) >= 3


def _norm(value) -> str:
    return re.sub(r'\s+', '', str(value or ''))


def _clean(value) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _candidate_table(page, table, fitz) -> str:
    if not (3 <= table.row_count <= 200 and 2 <= table.col_count <= 12):
        return ''
    if table.header.external:
        return ''
    data = table.extract() or []
    rows = table.rows
    n = table.col_count
    if len(data) != table.row_count or len(rows) != len(data):
        return ''
    if any(len(r) != n or len(boxes.cells) != n or any(c is None for c in boxes.cells)
           for r, boxes in zip(data, rows,strict=True)):
        return ''  # merged cells / inconsistent grid
    if any(not value or not _LETTERS.search(value) for value in data[0]):
        return ''  # do not borrow a header from another page
    if any(not any(ch.isdigit() for ch in ''.join(str(c or '') for c in row))
           for row in data[1:]):
        return ''
    ref = rows[0].cells
    if any(abs(boxes.cells[j][0] - ref[j][0]) > 1 or
           abs(boxes.cells[j][2] - ref[j][2]) > 1
           for boxes in rows for j in range(n)):
        return ''
    if any(ref[j][2] > ref[j+1][0] + .5 for j in range(n-1)):
        return ''
    prev_y = None
    for values, boxes in zip(data, rows, strict=True):
        rb = fitz.Rect(boxes.bbox)
        if rb.is_empty or not page.rect.contains(rb) or (prev_y is not None and rb.y0 < prev_y - .5):
            return ''
        prev_y = rb.y1
        for value, coords in zip(values, boxes.cells, strict=True):
            cell = fitz.Rect(coords)
            if (cell.is_empty or not rb.contains(cell) or
                    abs(cell.y0-rb.y0) > .5 or abs(cell.y1-rb.y1) > .5):
                return ''
            if _norm(value) != _norm(page.get_text('text', clip=cell)):
                return ''
            if '|' in str(value or '') or len(_clean(value)) > 200:
                return ''
    header = [_clean(value) for value in data[0]]
    header[0] = TABLE_MARKER + header[0]
    top = '| ' + ' | '.join(header) + ' |\n| ' + ' | '.join(['---']*n) + ' |'
    if len(top) > 800:
        return ''
    body = ['| ' + ' | '.join(_clean(value) for value in row) + ' |' for row in data[1:]]
    if any(len(row.encode('utf-8')) > 360 for row in body):
        return ''  # don't split an extracted row
    return top + '\n' + '\n'.join(body)


def add_table_candidates(path: str, text: str) -> str:
    """Build an indexing-only representation; fail closed to original text."""
    if not path.lower().endswith('.pdf') or not text.strip():
        return text
    try:
        import fitz
    except ImportError:
        return text
    # The application's separator format has one form feed per page break.
    if '\f' in text:
        pages = [re.sub(r'^\s*--- Sayfa \d+ ---\s*', '', p).strip()
                 for p in text.split('\f')]
    elif re.search(r'^\s*--- Sayfa \d+ ---', text):
        pages = re.split(r'--- Sayfa \d+ ---', text)[1:]
        pages = [p.strip() for p in pages]
    else:
        pages = [text.strip()]
    if not any(_candidate_page(p) for p in pages):
        return text
    original_stat = Path(path).stat()
    result = pages.copy(); added = 0; errors = 0
    with TABLE_LOCK, fitz.open(path) as doc:
        if not doc.is_pdf or doc.is_encrypted or doc.page_count != len(pages):
            return text
        for i, content in enumerate(pages):
            if not _candidate_page(content):
                continue
            try:
                page = doc[i]
                if not hasattr(page, 'find_tables'):
                    return text
                for table in find_line_tables(page).tables:
                    block = _candidate_table(page, table, fitz)
                    if block:
                        result[i] += '\n\n' + block
                        added += 1
            except Exception as exc:
                errors += 1
                log.debug('Tablo adayı okunamadı (sayfa %d): %s', i+1, type(exc).__name__)
    final_stat = Path(path).stat()
    if (original_stat.st_size, original_stat.st_mtime_ns) != (final_stat.st_size, final_stat.st_mtime_ns):
        return text
    if errors:
        log.info('Tablo adayı taramasında %d sayfa atlandı', errors)
    if not added:
        return text
    log.info('Yerel indeks için %d tablo adayı eklendi; kaynak metin değiştirilmedi', added)
    return '\f'.join(f'--- Sayfa {i+1} ---\n{page}' for i, page in enumerate(result))


def index_text(path: str, text: str) -> str:
    """Share one preparation between the two independently running indexes."""
    try:
        stat = Path(path).stat()
        key = (path, stat.st_size, stat.st_mtime_ns, hashlib.sha256(text.encode('utf-8')).digest())
    except (OSError, UnicodeError):
        return text
    with _CACHE_LOCK:
        item = _CACHE.get(key)
        owner = item is None
        if owner:
            item = (threading.Event(), [])
            _CACHE[key] = item
        else:
            _CACHE.move_to_end(key)
    event, box = item
    if owner:
        try:
            box.append(add_table_candidates(path, text))
        except Exception as exc:
            log.warning('Tablo kanıtı hazırlanamadı; özgün indeks metni kullanılıyor: %s', type(exc).__name__, exc_info=True)  # aday-66: traceback-koru
            box.append(text)
        finally:
            event.set()
            with _CACHE_LOCK:
                # Do not evict pending tasks; keep at most 4 completed documents.
                for oldkey, olditem in list(_CACHE.items()):
                    if len(_CACHE) <= 4:
                        break
                    if olditem[0].is_set() and oldkey != key:
                        _CACHE.pop(oldkey, None)
    else:
        event.wait()
    return box[0] if box else text

# The following is a separate, explicitly requested offline inventory.  It is
# deliberately not fed into retrieval or the model's evidence context.
_REFERENCE = re.compile(r'(?<!\w)(Tablo|Table|Çizelge)\s+(\d{1,4}(?:[.\-]\d{1,4}){0,4})(?!\w|[.\-]\d)', re.I)


def _reference_key(match):
    return (match.group(1).casefold(), match.group(2))


def _reference_lines(text, page, captions, *, check=lambda:None):
    """Return literal number occurrences, not verified semantic references."""
    hits = []
    for index,line in enumerate(text.splitlines()):
        if index%64==0:check()
        normalized = ' '.join(line.split())
        # Do not report the caption line itself as a narrative reference.
        if normalized in captions:
            continue
        for match in _REFERENCE.finditer(line):
            left, right = max(0, match.start()-100), min(len(line), match.end()+100)
            snippet = ' '.join(line[left:right].split())
            hits.append((_reference_key(match), page, snippet))
            if len(hits) >= 5000:
                return hits, True
    return hits, False


@contextmanager
def _cancellable_table_lock(check):
    """Wait cooperatively for the shared PyMuPDF detector lock."""
    acquired=False
    try:
        while not acquired:
            check()
            acquired=TABLE_LOCK.acquire(timeout=0.1)
        check()
        yield
    finally:
        if acquired:TABLE_LOCK.release()


def audit_table_links(pdf_path: str, prepared_pages: list[str], *, cancelled=lambda:False,progress=lambda _:None,
                      loaded_pdf_sha256=None,snapshot_current=lambda:True):
    """Inspect candidates without combining them with a different loaded PDF."""
    from collections import defaultdict
    from time import perf_counter
    from pdfchat_page_numbering import _stat_key
    start=perf_counter()
    if not pdf_path or not Path(pdf_path).is_file():
        return 'Tablo bağlantıları taranamadı: PDF dosyası bulunamadı. Ağ isteği yapılmadı.', ()
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği tablo bağlantı taramasından önce doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        if len(prepared_pages)>5000:
            return 'Tablo taraması 5.000 sayfa sınırını aşıyor; adaylar gösterilmedi.', ()
        before=_stat_key(pdf_path);digest=_hash_file(pdf_path,cancelled)
        if _stat_key(pdf_path)!=before:raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
        ident=Identity(digest,before,len(prepared_pages))
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        check()
        import fitz
        captions,raw_pages,failed=[],[],[]
        progress('Yerel tablo algılayıcısı bekleniyor')
        with _cancellable_table_lock(check),fitz.open(pdf_path) as doc:
            check()
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return 'PDF açılamadı veya şifreli; bağlantı adayları gösterilmedi.', ()
            if len(doc)!=len(prepared_pages):
                return 'PDF ile yüklenmiş metnin fiziksel sayfa sayısı uyuşmuyor; bağlantı kurulmadı.', ()
            for i,page in enumerate(doc):
                check()
                if _stat_key(pdf_path)!=before:raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
                progress(f'Tablo bağlantıları: fiziksel sayfa {i+1}/{len(prepared_pages)}')
                check()
                try:
                    raw=page.get_text('text') or ''
                    check()
                    if len(raw)>500_000 or len(prepared_pages[i])>500_000:
                        raw_pages.append('');failed.append(i+1);continue
                    raw_pages.append(raw)
                    if _candidate_page(prepared_pages[i]):
                        check();tables=list(find_line_tables(page).tables);check()
                        assoc=_label_associations(page,tables);check()
                        for n,label in assoc.items():
                            check();block=_candidate_table(page,tables[n],fitz);check()
                            m=_REFERENCE.match(label)
                            if m and block:
                                captions.append((_reference_key(m),i+1,label,block))
                                if len(captions)>2000:
                                    return '2.000 tablo adayı sınırı aşıldı; belirsiz eşleşmeler gösterilmedi.', ()
                except (InterruptedError,_LoadedIdentityError):raise
                except Exception:
                    failed.append(i+1)
                    if len(raw_pages)<=i:raw_pages.append('')
        check()
        by_key=defaultdict(list)
        for entry in captions:by_key[entry[0]].append(entry)
        refs=defaultdict(list);count=0;truncated=False
        for i,raw in enumerate(raw_pages):
            check()
            caption_lines={' '.join(x[2].split()) for x in captions if x[1]==i+1}
            occurrences,local_truncated=_reference_lines(raw,i+1,caption_lines,check=check)
            for key,page,snippet in occurrences:
                count+=1
                if count<=5000 and key in by_key:refs[key].append((page,snippet))
            if local_truncated or count>5000:
                truncated=True;break
        lines=['**Tablo–etiket–metin geçişi adayları — 0 API çağrısı**',
               f'Fiziksel sayfa: {len(prepared_pages)}; etiketli tablo adayı: {len(captions)}. Yerel tarama süresi: {perf_counter()-start:.1f} sn.',
               'Etiket–tablo yakınlığı ve aynı numaranın metindeki geçişi yalnızca adaydır; gönderme anlamı veya doğruluğu doğrulanmadı. Tekillik sadece tespit edilen adaylar içindir; tespit edilemeyen tablolar bulunabilir.',
               'Tablolar sayısal ön eleme ve PyMuPDF geometri kurallarıyla aranır; metin geçişleri PDF’nin ham PyMuPDF metnindendir, OCR kullanılmaz. Çizgisiz, karmaşık veya çok satırlı tablolar/etiketler ve başka numara biçimleri kaçabilir. Dosyanın yükleme öncesi değişmediği garanti edilemez. Sayfa numaraları fizikseldir.']
        if failed:lines.append('Taranamayan sayfalar: '+', '.join(map(str,failed[:30]))+(' …' if len(failed)>30 else ''))
        if truncated:lines.append('Metin geçişleri 5.000 aday sınırında kesildi; sonuçlar eksik olabilir.')
        if not captions:lines.append('Uygun etiket–tablo çifti bulunamadı; bu belgede tablo olmadığı anlamına gelmez.')
        source_pages=set()
        for key,page,label,block in captions[:30]:
            check();source_pages.add(page)
            table_lines=block.splitlines()
            lines.append(f'\n**Fiziksel sayfa {page}:** {label}')
            lines.append('Tablo adayı (ilk satırlar):\n'+'\n'.join(table_lines[:4]))
            if len(by_key[key])!=1:
                lines.append('Aynı numara birden çok tespit edilen tablo adayında var; metin geçişleri bağlanmadı.');continue
            found=refs.get(key,[])
            if not found:lines.append('Bu numara için başka bir metin satırı adayı bulunamadı.')
            else:
                lines.append(f'Aynı numaranın metindeki geçiş adayları ({len(found)}; ilk 5):')
                for refpage,snippet in found[:5]:
                    source_pages.add(refpage);lines.append(f'- Fiziksel sayfa {refpage}: {snippet}')
        if len(captions)>30:lines.append(f'İlk 30/{len(captions)} etiketli tablo adayı gösterildi.')
        check();progress('PDF kimliği tablo bağlantı taraması sonrasında yeniden doğrulanıyor');check()
        if _stat_key(pdf_path)!=before or _hash_file(pdf_path,cancelled)!=digest or _stat_key(pdf_path)!=before:
            raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
        check()
        if loaded_pdf_sha256 is None:
            lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
        return '\n'.join(lines),tuple(sorted(source_pages))
    except InterruptedError:
        return 'İşlem durduruldu; kısmi tablo bağlantısı raporu gösterilmedi. Çevrimiçi istek yapılmadı.', ()
    except Exception as exc:
        return 'Tablo bağlantıları taranamadı: '+str(exc)[:200]+'. Adaylar gösterilmedi. Çevrimiçi istek yapılmadı.', ()
