"""Compare two already-loaded PDFs by same-number physical page, offline.

These are literal loaded-text comparisons, not document alignment, OCR, or
proof about visual content or meaning. The document-wide report has no text
excerpts; the separately requested page-detail report does contain excerpts.
"""
from dataclasses import dataclass
from difflib import SequenceMatcher
import hashlib
import hmac
import re

from pdfchat_extract_summary import physical_pages

MAX_PAGE_CHARS = 500_000
MAX_PAGES = 10_000
MAX_LISTED = 50
_UNAVAILABLE = {'[OCR hatası]', '[boş sayfa]'}
# Markdown-like leading markers are only a lossy diagnostic. A literal '#'
# may itself be real document content, so a match never removes a difference.
_HEADING_MARKER = re.compile(r'(?m)^[ \t]{0,3}#{1,6}[ \t]+')


@dataclass(frozen=True)
class Comparison:
    left_count: int
    right_count: int
    exact: tuple[int, ...]
    whitespace_only: tuple[int, ...]
    different: tuple[int, ...]
    unavailable: tuple[int, ...]
    only_left: tuple[int, ...]
    only_right: tuple[int, ...]
    heading_marker_candidates: tuple[int, ...] = ()


def compare_loaded_documents(left: str, left_count: int, right: str, right_count: int, *, check=lambda: None, progress=lambda _s: None) -> Comparison:
    """Compare page texts, validating physical boundaries and checking cancellation.

    Leading and trailing page whitespace is stripped by physical_pages. Inside
    a page Unicode whitespace is collapsed for the secondary comparison. A
    separate advisory check also drops Markdown-like leading heading markers;
    those pages remain in the difference count. Case, accents and Unicode
    normalization are never discarded.
    """
    check()
    if (type(left_count) is not int or type(right_count) is not int or
            not 1 <= left_count <= MAX_PAGES or not 1 <= right_count <= MAX_PAGES or
            not isinstance(left, str) or not isinstance(right, str)):
        raise ValueError('Sayfa sayısı bilinmiyor veya 10.000 sayfa sınırını aşıyor.')
    a = physical_pages(left, left_count)
    check()
    b = physical_pages(right, right_count)
    check()
    equal, whitespace, different, unavailable, marker_candidates = [], [], [], [], []
    for i, (x, y) in enumerate(zip(a, b, strict=False), 1):  # belge uzunluk farkı normal
        check()
        if i == 1 or i % 25 == 0:
            progress(f'Yerel karşılaştırma: fiziksel sayfa {i}/{min(left_count, right_count)}')
            check()
        if (not x.strip() or not y.strip() or x.strip() in _UNAVAILABLE or y.strip() in _UNAVAILABLE or
                len(x) > MAX_PAGE_CHARS or len(y) > MAX_PAGE_CHARS):
            unavailable.append(i)
        elif x == y:
            equal.append(i)
        elif ' '.join(x.split()) == ' '.join(y.split()):
            whitespace.append(i)
        else:
            different.append(i)
            # Keep this page in "different" even if the deliberately lossy
            # secondary comparison matches; '#' can be meaningful text.
            check()
            nx, cx = _HEADING_MARKER.subn('', x)
            check()
            ny, cy = _HEADING_MARKER.subn('', y)
            check()
            if (cx or cy) and ' '.join(nx.split()) == ' '.join(ny.split()):
                marker_candidates.append(i)
            check()
    check()
    first_extra=tuple(range(right_count+1,left_count+1))
    second_extra=tuple(range(left_count+1,right_count+1))
    return Comparison(left_count, right_count, tuple(equal), tuple(whitespace), tuple(different), tuple(unavailable), first_extra, second_extra, tuple(marker_candidates))


def _name(name):
    return re.sub(r'[^\w .()\-]', '_', str(name), flags=re.UNICODE)[:80] or 'Adsız PDF'


def _numbers(values):
    if not values:
        return 'yok'
    s = ', '.join(map(str, values[:MAX_LISTED]))
    return s + (f' (ilk {MAX_LISTED} gösterildi)' if len(values)>MAX_LISTED else '')


def format_comparison(result: Comparison, left_name: str, right_name: str) -> str:
    rows = [
        '**İki PDF metninin yerel karşılaştırması**',
        f'Belge 1: {_name(left_name)} — {result.left_count} fiziksel sayfa',
        f'Belge 2: {_name(right_name)} — {result.right_count} fiziksel sayfa',
        '',
        f'Birebir aynı sayfa metni: {len(result.exact)} — {_numbers(result.exact)}',
        f'Yalnız iç boşlukları farklı: {len(result.whitespace_only)} — {_numbers(result.whitespace_only)}',
        f'Metinleri farklı: {len(result.different)} — {_numbers(result.different)}',
        f'Farklılar içinde, başlık işareti ve boşluklar yok sayılınca eşleşen aday: {len(result.heading_marker_candidates)} — {_numbers(result.heading_marker_candidates)}',
        f'Karşılaştırılamayan çift: {len(result.unavailable)} — {_numbers(result.unavailable)}',
        f'Yalnız belge 1 kapsamındaki fiziksel sayfalar: {len(result.only_left)} — {_numbers(result.only_left)}',
        f'Yalnız belge 2 kapsamındaki fiziksel sayfalar: {len(result.only_right)} — {_numbers(result.only_right)}',
        '',
        'Aynı fiziksel numaralar eşleştirilir; otomatik hizalama yapılmaz. Eklenen veya çıkarılan sayfalar sonrakileri kaydırabilir. Sayfa kenar boşlukları yok sayılır; iç boşluk dışındaki karakterler aynen karşılaştırılır. Boş, OCR hatalı veya 500.000 karakter sınırını aşan metinler karşılaştırılmaz.',
        'Başlık işareti adayı için satır başında en fazla üç boşluk/sekmeden sonra gelen 1–6 # işareti ve ardından gelen boşluk/sekme, ayrıca Unicode boşluk dizileri yok sayılır. Bu kayıplı karşılaştırma gerçek içerik olabilen # işaretlerini de atabilir; adaylar farklılar listesinden çıkarılmaz ve eşitlik kanıtı değildir.',
        'Çıkarım ve biçimlendirme farklılıkları, görseli veya asıl metni değiştirilmemiş sayfaları da farklı gösterebilir; bir fark, gerçek içerik değişikliğinin kanıtı değildir. Bu rapor anlamsal eşitliği, metin/OCR doğruluğunu, görselleri, tabloların düzenini veya PDF dosyalarının bütünüyle aynı olduğunu kanıtlamaz. PDF görsellerini kontrol edin. Alıntı içermez; çevrimiçi istek yapılmadı. Rapor sohbet geçmişinde kalabilir ve sonraki normal isteğe eklenebilir.',
    ]
    return '\n'.join(rows)


# Detailed comparison is intentionally smaller than the document-wide scan:
# SequenceMatcher is quadratic on adversarial repeated lines. A running call
# cannot be preempted, so both characters and line counts are strictly bounded.
MAX_DIFF_PAGE_CHARS = 30_000
MAX_DIFF_LINES = 300
MAX_DIFF_ROWS = 20
MAX_DIFF_PREVIEW_CHARS = 160


class PageDiffError(ValueError):
    """A safe, user-readable limit, missing page or unavailable text."""


@dataclass(frozen=True)
class PageDiff:
    page: int
    # (document number, 1-based line number, original line)
    rows: tuple[tuple[int, int, str], ...]
    total_rows: int
    first: int = 1
    last: int = 0
    fingerprint: str = ""
    # The complete opcode grouping is also bound by the fingerprint.
    opcodes: tuple[tuple[str, int, int, int, int], ...] = ()
    # Global ordinal (index + 1) -> (document, page line); hashed in order.
    candidate_positions: tuple[tuple[int, int], ...] = ()


def _page_diff_fingerprint(page, left_count, right_count, binding, left_page, right_page, codes, positions, *, check):
    """V4 byte protocol; ties block boundaries and global candidate positions."""
    digest = hashlib.sha256(b'pdfchat-two-page-line-diff-v4\0')
    for value in (str(page), str(left_count), str(right_count), str(len(binding)), *binding, left_page, right_page):
        check()
        data = value.encode('utf-8', 'surrogatepass')
        digest.update(len(data).to_bytes(8, 'big')); digest.update(data)
    digest.update(len(codes).to_bytes(4, 'big'))
    for tag, i, j, k, l in codes:
        check()
        encoded = tag.encode('ascii')
        digest.update(len(encoded).to_bytes(1, 'big')); digest.update(encoded)
        for boundary in (i, j, k, l):
            digest.update(boundary.to_bytes(4, 'big'))
    digest.update(len(positions).to_bytes(4, 'big'))
    for source, number in positions:
        check()
        digest.update(bytes((source,))); digest.update(number.to_bytes(4, 'big'))
    check()
    return digest.hexdigest()


def compare_page_details(left: str, left_count: int, right: str, right_count: int,
                         page: int, *, first: int = 1, last: int = MAX_DIFF_ROWS,
                         fingerprint: str | None = None, binding: tuple[str, ...] = (),
                         check=lambda: None, progress=lambda _s: None) -> PageDiff:
    """Literal line diff on one corresponding pair; no semantic alignment.

    Page text is taken from the loaded snapshot. Page-edge whitespace has
    already been stripped by physical_pages; internal characters are retained.
    Cancellation/record checks cannot interrupt one SequenceMatcher operation.
    """
    check()
    if (type(left_count) is not int or type(right_count) is not int or
            not 1 <= left_count <= MAX_PAGES or not 1 <= right_count <= MAX_PAGES):
        raise PageDiffError('Belge sayfa sayısı geçersiz veya 10.000 sayfa sınırını aşıyor.')
    if type(page) is not int or page < 1 or page > min(left_count,right_count):
        raise PageDiffError('Fiziksel sayfa numarası geçersiz veya iki belgede de bulunmuyor.')
    if not isinstance(left,str) or not isinstance(right,str):
        raise PageDiffError('Yüklü metin kullanılamıyor.')
    if (type(first) is not int or type(last) is not int or first<1 or last<first or last-first+1>MAX_DIFF_ROWS):
        raise PageDiffError('Fark satırı aralığı geçersiz; en fazla 20 sıra seçin.')
    if fingerprint is None and first != 1:
        raise PageDiffError('Devam için önceki rapordaki parmak izi gereklidir.')
    if fingerprint is not None and (not isinstance(fingerprint,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',fingerprint)):
        raise PageDiffError('Devam parmak izi geçersiz.')
    if not isinstance(binding, tuple) or any(not isinstance(item, str) for item in binding):
        raise PageDiffError('Belge bağı geçersiz.')
    a=physical_pages(left,left_count);check()
    b=physical_pages(right,right_count);check()
    x,y=a[page-1],b[page-1]
    if not x.strip() or not y.strip() or x.strip() in _UNAVAILABLE or y.strip() in _UNAVAILABLE:
        raise PageDiffError('Sayfa metni boş veya OCR hatalı; karşılaştırma yapılmadı.')
    if len(x)>MAX_DIFF_PAGE_CHARS or len(y)>MAX_DIFF_PAGE_CHARS:
        raise PageDiffError('Sayfa metni 30.000 karakter sınırını aşıyor; karşılaştırma yapılmadı.')
    lines_a=x.split('\n');check();lines_b=y.split('\n');check()
    if len(lines_a)>MAX_DIFF_LINES or len(lines_b)>MAX_DIFF_LINES:
        raise PageDiffError('Sayfa metni 300 satır sınırını aşıyor; karşılaştırma yapılmadı.')
    progress(f'Fiziksel sayfa {page} için yerel satır farkları hesaplanıyor');check()
    codes=tuple(SequenceMatcher(None,lines_a,lines_b,autojunk=False).get_opcodes());check()
    candidates={1:[],2:[]};order=0
    for tag,i,j,k,l in codes:
        check()
        if tag=='equal':continue
        for source, sequence, start, end in ((1,lines_a,i,j),(2,lines_b,k,l)):
            for pos in range(start,end):
                check()
                candidates[source].append((order,source,pos+1,sequence[pos]))
                order+=1
    # Build a deterministic complete order in balanced 20-row blocks. Within
    # each block retain the original SequenceMatcher order; no row is repeated.
    # This stays bounded to at most 600 changed lines (300 from each page).
    ordered=[];offset1=offset2=0
    while offset1<len(candidates[1]) or offset2<len(candidates[2]):
        check()
        remaining1=len(candidates[1])-offset1;remaining2=len(candidates[2])-offset2
        take1=min(remaining1,MAX_DIFF_ROWS//2);take2=min(remaining2,MAX_DIFF_ROWS//2)
        spare=MAX_DIFF_ROWS-take1-take2
        extra=min(spare,remaining1-take1);take1+=extra;spare-=extra
        take2+=min(spare,remaining2-take2)
        ordered.extend(sorted(candidates[1][offset1:offset1+take1]+candidates[2][offset2:offset2+take2]))
        offset1+=take1;offset2+=take2
    total=len(ordered);check()
    positions=tuple((source,number) for _,source,number,_ in ordered)
    current_fingerprint=_page_diff_fingerprint(page,left_count,right_count,binding,x,y,codes,positions,check=check);check()
    if fingerprint is not None and not hmac.compare_digest(current_fingerprint, fingerprint.lower()):
        raise PageDiffError('Önceki raporun parmak izi eşleşmiyor; iki sayfanın metni veya aday sırası değişmiş olabilir. Yeni ilk rapor alın.')
    if first>total and (total>0 or first!=1):
        raise PageDiffError('Fark satırı aralığı toplam aday sayısını aşıyor; yeni ilk rapor alın.')
    selected=ordered[first-1:min(last,total)]
    check()
    return PageDiff(page,tuple((source,number,line) for _,source,number,line in selected),total,first,min(last,total),current_fingerprint,codes,positions)


def _line_preview(line):
    shown=repr(line[:MAX_DIFF_PREVIEW_CHARS])
    return shown + (f' … [satır kısaltıldı: ilk {MAX_DIFF_PREVIEW_CHARS}/{len(line)} karakter]' if len(line)>MAX_DIFF_PREVIEW_CHARS else '')


def format_page_details(result: PageDiff, left_name: str, right_name: str) -> str:
    lines=[f'İki PDF — fiziksel sayfa {result.page} yerel satır farkı',
           f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}', '',
           'Fark satırları sıralama algoritmasının adaylarıdır; kaynakların hangisinin önceki/sonraki sürüm olduğunu göstermez.']
    if result.total_rows:
        lines.append(f'Fark adayı satır sayısı: {result.total_rows}; gösterilen sıra: {result.first}–{result.last}.')
        for position, (source,number,value) in enumerate(result.rows, result.first):
            lines.append(f'Belge {source}, satır {number}: {_line_preview(value)} [fark adayı {position}]')
            if len(value)>MAX_DIFF_PREVIEW_CHARS and result.fingerprint:
                start=MAX_DIFF_PREVIEW_CHARS+1
                end=min(start+MAX_LINE_SLICE_CHARS-1,len(value))
                lines.append(f'Satır devamı (fark adayı {position}):\nPDF fark satırı: {result.page} | {position} | {start}-{end} | {result.fingerprint}')
        if result.fingerprint:
            lines.append(f'Bir adayın aynı belgedeki çevresini görmek için aşağıdaki komutta <aday no> yerine gösterilen fark adayı numarasını yazın:\nPDF fark bağlamı: {result.page} | <aday no> | {result.fingerprint}')
            lines.append(f'İki belge için algoritmanın aynı fark bloğunu görmek için <aday no> yerine aday numarasını yazın:\nPDF fark bloğu: {result.page} | <aday no> | {result.fingerprint}')
        if len(result.rows)<result.total_rows:
            lines.append(f'Yalnız {len(result.rows)} satır gösterildi; diğer fark adayları gösterilmedi. Sıralama 20 satırlık gruplarda iki belgeye pay ayırmaya çalışır.')
        if result.last<result.total_rows:
            start=result.last+1;end=min(start+MAX_DIFF_ROWS-1,result.total_rows)
            lines.append(f'Devam komutu:\nPDF sayfa farkı: {result.page} | {start}-{end} | {result.fingerprint}')
            lines.append('Devam kodu seçili sayfa metinlerini, sayfa sayılarını ve aday sırasını kapsar; arayüzde belge yolu, adı ve bilinen yükleme kimliği de bağlanır. Kod dijital imza değildir.')
    else:
        lines.append('Yüklü sayfa metinleri sayfa kenar boşlukları hariç aynı; fark satırı yok.')
    lines.extend(['',
        'Metin satırları seçili sayfalara aittir; sayfa baş/son boşlukları ayırma sırasında kaldırılır. Satırların konumu/biçimlendirmesi veya taşınması eşleşmeyi etkileyebilir; adaylar görsel fark veya içerik doğruluğu kanıtı değildir. Fiziksel sayfalar otomatik hizalanmaz; PDF görsellerini kontrol edin.',
        'Bu yerel rapor metin alıntıları içerir ve sohbet geçmişine kaydedilebilir; sonraki normal istekte geçmiş sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


MAX_LINE_SLICE_CHARS = 2_000


@dataclass(frozen=True)
class DiffLineSlice:
    page: int
    candidate: int
    source: int
    line_number: int
    first: int
    last: int
    total_chars: int
    fragment: str
    fingerprint: str


def slice_diff_line(left: str, left_count: int, right: str, right_count: int,
                    page: int, candidate: int, first: int, last: int,
                    fingerprint: str, *, binding: tuple[str, ...] = (),
                    check=lambda: None, progress=lambda _s: None) -> DiffLineSlice:
    """Return a bound slice of one computed difference candidate line.

    Offsets are one-based Python Unicode code points, not bytes or graphemes.
    The full candidate ordering and loaded page identities are revalidated.
    """
    check()
    if type(candidate) is not int or candidate < 1:
        raise PageDiffError('Fark adayı sırası geçersiz.')
    if (type(first) is not int or type(last) is not int or first < 1 or last < first or
            last-first+1 > MAX_LINE_SLICE_CHARS):
        raise PageDiffError('Karakter aralığı geçersiz; en fazla 2.000 karakter seçin.')
    if not isinstance(fingerprint,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',fingerprint):
        raise PageDiffError('Fark adayı için geçerli parmak izi gereklidir.')
    result=compare_page_details(left,left_count,right,right_count,page,first=candidate,last=candidate,
                                fingerprint=fingerprint,binding=binding,check=check,progress=progress)
    check()
    if not result.rows:
        raise PageDiffError('Bu sırada fark adayı bulunamadı.')
    source,line_number,line=result.rows[0]
    if first > len(line):
        raise PageDiffError('Karakter aralığı satırın uzunluğunu aşıyor.')
    end=min(last,len(line))
    fragment=line[first-1:end]
    check()
    return DiffLineSlice(page,candidate,source,line_number,first,end,len(line),fragment,result.fingerprint)


def format_diff_line_slice(result: DiffLineSlice, left_name: str, right_name: str) -> str:
    lines=[f'İki PDF — fiziksel sayfa {result.page}, fark adayı {result.candidate} satır parçası',
           f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}',
           f'Belge {result.source}, yüklü metin satırı {result.line_number}; karakterler {result.first}–{result.last}/{result.total_chars}.',
           'Konumlar birden başlayan Unicode kod noktalarıdır; birleştirilmiş karakterler bölünebilir.',
           '',repr(result.fragment)]
    if result.last < result.total_chars:
        first=result.last+1;last=min(first+MAX_LINE_SLICE_CHARS-1,result.total_chars)
        lines.append(f'\nDevam komutu:\nPDF fark satırı: {result.page} | {result.candidate} | {first}-{last} | {result.fingerprint}')
    lines.extend(['', 'Metin Python gösterimiyle (tırnaklar ve gerekli kaçışlar dahil) sunulur; gösterim ham dosya veya görsel PDF düzeni değildir.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


@dataclass(frozen=True)
class DiffLineContext:
    page: int
    candidate: int
    source: int
    line_number: int
    rows: tuple[tuple[int, str], ...]
    fingerprint: str


def context_diff_line(left: str, left_count: int, right: str, right_count: int,
                      page: int, candidate: int, fingerprint: str, *,
                      binding: tuple[str, ...] = (), check=lambda: None,
                      progress=lambda _s: None) -> DiffLineContext:
    """Two neighboring loaded lines each side, not a cross-document alignment."""
    check()
    if type(candidate) is not int or candidate < 1:
        raise PageDiffError('Fark adayı sırası geçersiz.')
    if not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint):
        raise PageDiffError('Fark adayı için geçerli parmak izi gereklidir.')
    result = compare_page_details(left, left_count, right, right_count, page,
                                  first=candidate, last=candidate, fingerprint=fingerprint,
                                  binding=binding, check=check, progress=progress)
    check()
    if not result.rows:
        raise PageDiffError('Bu sırada fark adayı bulunamadı.')
    source, number, selected = result.rows[0]
    loaded = left if source == 1 else right
    count = left_count if source == 1 else right_count
    page_text = physical_pages(loaded, count)[page-1]
    check()
    lines = page_text.split('\n')
    check()
    # Defensive assertion: never publish context for a mismatched candidate.
    if number > len(lines) or lines[number-1] != selected:
        raise PageDiffError('Aday satır doğrulanamadı; yeni ilk rapor alın.')
    first, last = max(1, number-2), min(len(lines), number+2)
    rows = tuple((n, lines[n-1]) for n in range(first, last+1))
    check()
    return DiffLineContext(page, candidate, source, number, rows, result.fingerprint)


def format_diff_line_context(result: DiffLineContext, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page}, fark adayı {result.candidate} çevresi',
             f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}',
             f'Yalnız belge {result.source}, yüklü metin satırı {result.line_number} ve aynı sayfada en çok iki öncesi ve iki sonrası:', '']
    for number, value in result.rows:
        mark = ' [seçili fark adayı]' if number == result.line_number else ''
        lines.append(f'Satır {number}{mark}: {_line_preview(value)}')
        if len(value) > MAX_DIFF_PREVIEW_CHARS:
            first = MAX_DIFF_PREVIEW_CHARS + 1
            last = min(first + MAX_LINE_SLICE_CHARS - 1, len(value))
            if number == result.line_number:
                lines.append(f'Seçili satırın devamı:\nPDF fark satırı: {result.page} | {result.candidate} | {first}-{last} | {result.fingerprint}')
            else:
                lines.append(f'Komşu satırın devamı (yüklü satır {number}):\nPDF fark çevresi satırı: {result.page} | {result.candidate} | {number} | {first}-{last} | {result.fingerprint}')
    lines.extend(['',
        'Satırlar Python gösterimiyle en fazla ilk 160 Unicode kod noktası önizleme olarak sunulur. Uzun komşu satırların devamı ayrı komutla alınabilir. Satır numaraları yüklü metne aittir.',
        'Bu yalnız seçili belgedeki çevredir; diğer belgeyle otomatik hizalama, görsel doğruluk veya içerik eşitliği kanıtı değildir.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


MAX_BLOCK_ROWS_PER_DOCUMENT = 10


@dataclass(frozen=True)
class DiffCandidateBlock:
    page: int
    candidate: int
    source: int
    line_number: int
    tag: str
    left_rows: tuple[tuple[int, str], ...]
    right_rows: tuple[tuple[int, str], ...]
    left_total: int
    right_total: int
    left_start: int
    right_start: int
    fingerprint: str
    # All hash-bound candidate identities in global order, without text.
    candidate_positions: tuple[tuple[int, int], ...] = ()


def diff_candidate_block(left: str, left_count: int, right: str, right_count: int,
                         page: int, candidate: int, fingerprint: str, *,
                         binding: tuple[str, ...] = (), check=lambda: None,
                         progress=lambda _s: None) -> DiffCandidateBlock:
    """Display bounded lines of the candidate's *algorithmic* diff opcode.

    The block is not a claim of semantic alignment or document version order.
    The selected side is windowed around the candidate; the other side starts
    at its first changed line. Omitted lines and the window are always reported.
    """
    check()
    if type(candidate) is not int or candidate < 1:
        raise PageDiffError('Fark adayı sırası geçersiz.')
    if not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint):
        raise PageDiffError('Fark adayı için geçerli parmak izi gereklidir.')
    result = compare_page_details(left, left_count, right, right_count, page,
                                  first=candidate, last=candidate, fingerprint=fingerprint,
                                  binding=binding, check=check, progress=progress)
    if not result.rows:
        raise PageDiffError('Bu sırada fark adayı bulunamadı.')
    source, number, selected = result.rows[0]
    check()
    left_page = physical_pages(left, left_count)[page-1]; check()
    right_page = physical_pages(right, right_count)[page-1]; check()
    a = left_page.split('\n'); check()
    b = right_page.split('\n'); check()
    if number < 1 or number > len(a if source == 1 else b) or (a if source == 1 else b)[number-1] != selected:
        raise PageDiffError('Aday satır doğrulanamadı; yeni ilk rapor alın.')
    matches = [(tag, i, j, k, l) for tag, i, j, k, l in result.opcodes
               if tag != 'equal' and ((source == 1 and i <= number-1 < j) or
                                      (source == 2 and k <= number-1 < l))]
    check()
    if len(matches) != 1:
        raise PageDiffError('Fark bloğu doğrulanamadı; yeni ilk rapor alın.')
    tag, i, j, k, l = matches[0]

    def window(values, start, end, selected_index):
        total = end - start
        if not total:
            return (), 0, 0
        offset = 0 if selected_index is None else max(0, min(selected_index-start-MAX_BLOCK_ROWS_PER_DOCUMENT//2,
                                                            total-MAX_BLOCK_ROWS_PER_DOCUMENT))
        stop = min(total, offset+MAX_BLOCK_ROWS_PER_DOCUMENT)
        rows = tuple((p+1, values[p]) for p in range(start+offset, start+stop))
        return rows, total, offset+1

    left_rows, left_total, left_start = window(a, i, j, number-1 if source == 1 else None)
    right_rows, right_total, right_start = window(b, k, l, number-1 if source == 2 else None)
    positions = result.candidate_positions
    # Recompute V4 from the exact mapping being published, not just the
    # candidate originally selected. This prevents incorrect links if any
    # non-selected ordinal or opcode is accidentally altered in memory.
    actual = _page_diff_fingerprint(page, left_count, right_count, binding, left_page, right_page,
                                    result.opcodes, positions, check=check)
    position_set = set(positions)
    if (not hmac.compare_digest(actual, result.fingerprint) or
            len(positions) != result.total_rows or len(position_set) != len(positions) or
            candidate > len(positions) or positions[candidate-1] != (source, number) or
            any((1, p+1) not in position_set for p in range(i, j)) or
            any((2, p+1) not in position_set for p in range(k, l))):
        raise PageDiffError('Fark adayı sıralaması doğrulanamadı; yeni ilk rapor alın.')
    check()
    return DiffCandidateBlock(page, candidate, source, number, tag, left_rows, right_rows,
                              left_total, right_total, left_start, right_start, result.fingerprint, positions)


def format_diff_candidate_block(result: DiffCandidateBlock, left_name: str, right_name: str) -> str:
    ordinals = {key: n for n, key in enumerate(result.candidate_positions, 1)}
    lines = [f'İki PDF — fiziksel sayfa {result.page}, fark adayı {result.candidate} algoritmik bloğu',
             f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}',
             f'Seçili aday: belge {result.source}, yüklü metin satırı {result.line_number}; algoritma işlemi: {result.tag}.',
             'Aşağıdaki gruplama yalnız satır eşleştirme algoritmasının bir bloğudur; satırlar arasında birebir veya anlamsal eşleşme, önceki/sonraki sürüm ya da gerçek değişiklik kanıtı değildir.']
    for source, rows, total, start in ((1, result.left_rows, result.left_total, result.left_start),
                                       (2, result.right_rows, result.right_total, result.right_start)):
        lines.extend(['', f'Belge {source} — blokta {total} satır:'])
        if not rows:
            lines.append('Bu blokta satır yok.')
            continue
        if len(rows) < total:
            lines.append(f'Blok içi {start}–{start+len(rows)-1}/{total} gösteriliyor; diğer satırlar gösterilmedi.')
        else:
            lines.append('Bloktaki tüm satırlar gösteriliyor.')
        for number, value in rows:
            selected = source == result.source and number == result.line_number
            ordinal = ordinals[(source, number)]
            lines.append(f'Satır {number}{" [seçili aday]" if selected else ""}: {_line_preview(value)} [fark adayı {ordinal}]')
            if len(value) > MAX_DIFF_PREVIEW_CHARS:
                first = MAX_DIFF_PREVIEW_CHARS+1
                last = min(first+MAX_LINE_SLICE_CHARS-1, len(value))
                lines.append(f'Satır devamı (fark adayı {ordinal}):\nPDF fark satırı: {result.page} | {ordinal} | {first}-{last} | {result.fingerprint}')
        lines.extend(_block_window_commands(result.page, result.candidate, source, start,
                                            start+len(rows)-1, total, result.fingerprint))
    lines.extend(['',
        'En fazla belge başına 10 satır ve satır başına ilk 160 Unicode kod noktası gösterilir. Seçili tarafta pencere seçili satırı içerir; diğer tarafta blok başından başlanır. Satırlar Python gösterimiyle sunulur; satır numaraları yüklü metne aittir.',
        'Sayfalar otomatik hizalanmaz; çıkarım, OCR, görsel veya anlam doğruluğu kanıtlanmaz. Blok sınırları tekrar eden veya taşınmış satırlarda yanıltıcı olabilir.',
        'Bu rapor iki belgeden metin içerebilir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


def _block_window_commands(page: int, candidate: int, source: int, first: int, last: int,
                           total: int, fingerprint: str) -> list[str]:
    lines = []
    if first > 1:
        end = first - 1
        start = max(1, end-MAX_BLOCK_ROWS_PER_DOCUMENT+1)
        lines.append(f'Önceki blok satırları (belge {source}):\nPDF fark bloğu devamı: {page} | {candidate} | {source} | {start}-{end} | {fingerprint}')
    if last < total:
        start = last + 1
        end = min(total, start+MAX_BLOCK_ROWS_PER_DOCUMENT-1)
        lines.append(f'Sonraki blok satırları (belge {source}):\nPDF fark bloğu devamı: {page} | {candidate} | {source} | {start}-{end} | {fingerprint}')
    return lines


@dataclass(frozen=True)
class DiffBlockWindow:
    page: int
    candidate: int
    selected_source: int
    selected_line_number: int
    source: int
    first: int
    last: int
    total: int
    rows: tuple[tuple[int, str], ...]
    fingerprint: str
    # Ordinals correspond one-to-one to displayed rows.
    candidate_positions: tuple[int, ...] = ()


def diff_block_window(left: str, left_count: int, right: str, right_count: int,
                      page: int, candidate: int, source: int, first: int, last: int,
                      fingerprint: str, *, binding: tuple[str, ...] = (),
                      check=lambda: None, progress=lambda _s: None) -> DiffBlockWindow:
    """Return a verified one-based window of one side of an algorithmic block."""
    check()
    if type(source) is not int or source not in (1, 2):
        raise PageDiffError('Blok belgesi geçersiz; 1 veya 2 seçin.')
    if (type(first) is not int or type(last) is not int or first < 1 or last < first or
            last-first+1 > MAX_BLOCK_ROWS_PER_DOCUMENT):
        raise PageDiffError('Blok içi satır aralığı geçersiz; en fazla 10 satır seçin.')
    block = diff_candidate_block(left, left_count, right, right_count, page, candidate,
                                 fingerprint, binding=binding, check=check, progress=progress)
    check()
    rows, total, block_start = ((block.left_rows, block.left_total, block.left_start) if source == 1
                                else (block.right_rows, block.right_total, block.right_start))
    if not rows or first > total:
        raise PageDiffError('Bu belgede istenen blok içi satır aralığı yok.')
    # rows[0] is its 1-based page line, while block_start is its 1-based
    # position within the opcode. Derive and defensively validate the origin.
    page_first = rows[0][0] - block_start + 1
    page_text = physical_pages(left if source == 1 else right,
                               left_count if source == 1 else right_count)[page-1]
    check()
    page_lines = page_text.split('\n')
    check()
    if page_first < 1 or page_first+total-1 > len(page_lines):
        raise PageDiffError('Fark bloğu doğrulanamadı; yeni ilk rapor alın.')
    for index, (number, value) in enumerate(rows, block_start):
        check()
        if number != page_first+index-1 or page_lines[number-1] != value:
            raise PageDiffError('Fark bloğu doğrulanamadı; yeni ilk rapor alın.')
    end = min(last, total)
    selected = tuple((page_first+index-1, page_lines[page_first+index-2])
                     for index in range(first, end+1))
    lookup = {key: n for n, key in enumerate(block.candidate_positions, 1)}
    try:
        ordinals = tuple(lookup[(source, number)] for number, _ in selected)
    except KeyError as exc:
        raise PageDiffError('Fark adayı sıralaması doğrulanamadı; yeni ilk rapor alın.') from exc
    check()
    return DiffBlockWindow(page, candidate, block.source, block.line_number, source,
                           first, end, total, selected, block.fingerprint, ordinals)


def format_diff_block_window(result: DiffBlockWindow, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page}, fark adayı {result.candidate} blok satırları',
             f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}',
             f'Yalnız belge {result.source}: blok içi {result.first}–{result.last}/{result.total}; '
             f'asıl seçili aday belge {result.selected_source}, yüklü metin satırı {result.selected_line_number}.', '']
    if len(result.candidate_positions) != len(result.rows):
        raise PageDiffError('Fark adayı sıralaması doğrulanamadı; yeni ilk rapor alın.')
    for (number, value), ordinal in zip(result.rows, result.candidate_positions, strict=True):
        selected = result.source == result.selected_source and number == result.selected_line_number
        lines.append(f'Satır {number}{" [seçili aday]" if selected else ""}: {_line_preview(value)} [fark adayı {ordinal}]')
        if len(value) > MAX_DIFF_PREVIEW_CHARS:
            first = MAX_DIFF_PREVIEW_CHARS+1
            last = min(first+MAX_LINE_SLICE_CHARS-1, len(value))
            lines.append(f'Satır devamı (fark adayı {ordinal}):\nPDF fark satırı: {result.page} | {ordinal} | {first}-{last} | {result.fingerprint}')
    lines.extend(_block_window_commands(result.page, result.candidate, result.source,
                                        result.first, result.last, result.total, result.fingerprint))
    lines.extend(['',
        'En fazla 10 blok satırı, her satırdan ilk 160 Unicode kod noktası Python gösteriminde sunulur; satır numaraları yüklü metne aittir. Uzun fark satırlarının devam komutları yukarıdadır.',
        'Bu algoritmik fark bloğu iki sayfayı otomatik hizalamaz ve görsel, anlamsal veya gerçek sürüm değişikliğini kanıtlamaz.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


@dataclass(frozen=True)
class DiffContextLineSlice:
    page: int
    candidate: int
    source: int
    selected_line_number: int
    line_number: int
    first: int
    last: int
    total_chars: int
    fragment: str
    fingerprint: str


def slice_diff_context_line(left: str, left_count: int, right: str, right_count: int,
                            page: int, candidate: int, line_number: int, first: int, last: int,
                            fingerprint: str, *, binding: tuple[str, ...] = (),
                            check=lambda: None, progress=lambda _s: None) -> DiffContextLineSlice:
    """Slice a neighbor (not the candidate) in its validated two-line context."""
    check()
    if type(line_number) is not int or line_number < 1:
        raise PageDiffError('Komşu satır numarası geçersiz.')
    if (type(first) is not int or type(last) is not int or first < 1 or last < first or
            last-first+1 > MAX_LINE_SLICE_CHARS):
        raise PageDiffError('Karakter aralığı geçersiz; en fazla 2.000 karakter seçin.')
    context = context_diff_line(left, left_count, right, right_count, page, candidate, fingerprint,
                                binding=binding, check=check, progress=progress)
    check()
    if line_number == context.line_number:
        raise PageDiffError('Seçili aday için PDF fark satırı komutunu kullanın.')
    lines = dict(context.rows)
    if line_number not in lines:
        raise PageDiffError('Satır, seçili adayın aynı belgedeki iki satırlık çevresinde değil.')
    value = lines[line_number]
    if first > len(value):
        raise PageDiffError('Karakter aralığı komşu satırın uzunluğunu aşıyor.')
    end = min(last, len(value))
    fragment = value[first-1:end]
    check()
    return DiffContextLineSlice(page, candidate, context.source, context.line_number,
                                line_number, first, end, len(value), fragment, context.fingerprint)


def format_diff_context_line_slice(result: DiffContextLineSlice, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page}, fark adayı {result.candidate} komşu satır parçası',
             f'Belge 1: {_name(left_name)}', f'Belge 2: {_name(right_name)}',
             f'Belge {result.source}, seçili fark adayı satır {result.selected_line_number}; '
             f'komşu yüklü metin satır {result.line_number}; karakterler {result.first}–{result.last}/{result.total_chars}.',
             'Konumlar birden başlayan Unicode kod noktalarıdır; birleştirilmiş karakterler bölünebilir.',
             '', repr(result.fragment)]
    if result.last < result.total_chars:
        first = result.last+1
        last = min(first+MAX_LINE_SLICE_CHARS-1, result.total_chars)
        lines.append(f'\nDevam komutu:\nPDF fark çevresi satırı: {result.page} | {result.candidate} | {result.line_number} | {first}-{last} | {result.fingerprint}')
    lines.extend(['',
        'Bu satır aynı belgedeki komşu yüklü metindir; kendisinin fark adayı veya diğer belgeyle hizalı olduğu varsayılmaz. Metin Python gösterimiyle sunulur; PDF görseli ya da ham dosya baytları değildir.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


MAX_WINDOW_PAGE_LINES = 30_000


@dataclass(frozen=True)
class PageWindowDiff:
    page: int
    left_first: int
    left_last: int
    right_first: int
    right_last: int
    rows: tuple[tuple[int, int, str], ...]
    total_rows: int
    first: int = 1
    last: int = 0
    fingerprint: str = ''


def compare_page_windows(left: str, left_count: int, right: str, right_count: int, page: int,
                         left_first: int, left_last: int, right_first: int, right_last: int, *,
                         candidate_first: int = 1, candidate_last: int = MAX_DIFF_ROWS,
                         fingerprint: str | None = None, binding: tuple[str, ...] = (),
                         check=lambda: None, progress=lambda _s: None) -> PageWindowDiff:
    """Compare explicit loaded-line windows, with bound candidate continuation.

    Positions are loaded page line numbers, not page or PDF coordinates.
    A caller that needs document identities in the digest must supply binding.
    """
    check()
    if (type(left_count) is not int or type(right_count) is not int or
            not 1 <= left_count <= MAX_PAGES or not 1 <= right_count <= MAX_PAGES):
        raise PageDiffError('Belge sayfa sayısı geçersiz veya 10.000 sayfa sınırını aşıyor.')
    if type(page) is not int or page < 1 or page > min(left_count, right_count):
        raise PageDiffError('Fiziksel sayfa numarası iki belgede de bulunmuyor.')
    if not isinstance(left, str) or not isinstance(right, str):
        raise PageDiffError('Yüklü metin kullanılamıyor.')
    for first, last in ((left_first, left_last), (right_first, right_last)):
        if (type(first) is not int or type(last) is not int or first < 1 or last < first or
                last-first+1 > MAX_DIFF_LINES):
            raise PageDiffError('Pencere aralığı geçersiz; belge başına en fazla 300 satır seçin.')
    if (type(candidate_first) is not int or type(candidate_last) is not int or
            candidate_first < 1 or candidate_last < candidate_first or
            candidate_last-candidate_first+1 > MAX_DIFF_ROWS):
        raise PageDiffError('Aday aralığı geçersiz; en fazla 20 sıra seçin.')
    if fingerprint is None and candidate_first != 1:
        raise PageDiffError('Devam için önceki pencere raporunun parmak izi gereklidir.')
    if fingerprint is not None and (not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint)):
        raise PageDiffError('Pencere devamı parmak izi geçersiz.')
    if not isinstance(binding, tuple) or any(not isinstance(item, str) for item in binding):
        raise PageDiffError('Belge bağı geçersiz.')
    a = physical_pages(left, left_count); check()
    b = physical_pages(right, right_count); check()
    x, y = a[page-1], b[page-1]
    if not x.strip() or not y.strip() or x.strip() in _UNAVAILABLE or y.strip() in _UNAVAILABLE:
        raise PageDiffError('Sayfa metni boş veya OCR hatalı; karşılaştırma yapılmadı.')
    if len(x) > MAX_PAGE_CHARS or len(y) > MAX_PAGE_CHARS:
        raise PageDiffError('Sayfa metni 500.000 karakter sınırını aşıyor.')
    if x.count('\n')+1 > MAX_WINDOW_PAGE_LINES or y.count('\n')+1 > MAX_WINDOW_PAGE_LINES:
        raise PageDiffError('Sayfa metni 30.000 satır sınırını aşıyor.')
    check()
    all_a = x.split('\n'); check()
    all_b = y.split('\n'); check()
    if left_last > len(all_a) or right_last > len(all_b):
        raise PageDiffError(f'Pencere aralığı yüklü sayfanın satır sayısını aşıyor; belge 1: {len(all_a)}, belge 2: {len(all_b)} satır. Aralığı küçültün.')
    lines_a = all_a[left_first-1:left_last]
    lines_b = all_b[right_first-1:right_last]
    if (sum(map(len, lines_a))+len(lines_a)-1 > MAX_DIFF_PAGE_CHARS or
            sum(map(len, lines_b))+len(lines_b)-1 > MAX_DIFF_PAGE_CHARS):
        raise PageDiffError('Seçili pencere 30.000 karakter sınırını aşıyor.')
    check()
    progress(f'Fiziksel sayfa {page}: seçili satır pencereleri yerelde karşılaştırılıyor'); check()
    codes = SequenceMatcher(None, lines_a, lines_b, autojunk=False).get_opcodes(); check()
    candidates = {1: [], 2: []}; order = 0
    for tag, i, j, k, l in codes:
        check()
        if tag == 'equal':
            continue
        for source, sequence, start, stop, base in ((1, lines_a, i, j, left_first),
                                                    (2, lines_b, k, l, right_first)):
            for position in range(start, stop):
                check()
                candidates[source].append((order, source, base+position, sequence[position]))
                order += 1
    # Stable fair ordering across the entire candidate set, in 20-row blocks.
    ordered = []; offset1 = offset2 = 0
    while offset1 < len(candidates[1]) or offset2 < len(candidates[2]):
        check()
        n1, n2 = len(candidates[1])-offset1, len(candidates[2])-offset2
        take1, take2 = min(n1, MAX_DIFF_ROWS//2), min(n2, MAX_DIFF_ROWS//2)
        spare = MAX_DIFF_ROWS-take1-take2
        extra = min(spare, n1-take1); take1 += extra; spare -= extra
        take2 += min(spare, n2-take2)
        ordered.extend(sorted(candidates[1][offset1:offset1+take1]+candidates[2][offset2:offset2+take2]))
        offset1 += take1; offset2 += take2
    total = len(ordered)
    digest = hashlib.sha256(b'pdfchat-two-page-window-diff-v1\0')
    for value in (str(page), str(left_count), str(right_count), str(left_first), str(left_last),
                  str(right_first), str(right_last), str(len(binding)), *binding, x, y):
        check()
        data = value.encode('utf-8', 'surrogatepass')
        digest.update(len(data).to_bytes(8, 'big')); digest.update(data)
    digest.update(len(codes).to_bytes(4, 'big'))
    for tag, i, j, k, l in codes:
        check()
        encoded = tag.encode('ascii')
        digest.update(len(encoded).to_bytes(1, 'big')); digest.update(encoded)
        for boundary in (i, j, k, l): digest.update(boundary.to_bytes(4, 'big'))
    digest.update(total.to_bytes(4, 'big'))
    for _, source, number, _ in ordered:
        check()
        digest.update(bytes((source,))); digest.update(number.to_bytes(4, 'big'))
    current = digest.hexdigest(); check()
    if fingerprint is not None and not hmac.compare_digest(current, fingerprint.lower()):
        raise PageDiffError('Önceki pencere raporunun parmak izi eşleşmiyor; sayfa, aralık, belge bağı veya aday sırası değişmiş olabilir. Yeni rapor alın.')
    if candidate_first > total and (total > 0 or candidate_first != 1):
        raise PageDiffError('Pencere fark adayı aralığı toplam aday sayısını aşıyor; yeni rapor alın.')
    selected = ordered[candidate_first-1:min(candidate_last,total)]
    check()
    return PageWindowDiff(page, left_first, left_last, right_first, right_last,
                          tuple((source, number, value) for _, source, number, value in selected),
                          total, candidate_first, min(candidate_last,total), current)


def format_page_windows(result: PageWindowDiff, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page} seçili satır pencerelerinin yerel farkı',
             f'Belge 1: {_name(left_name)} — yüklü metin satırları {result.left_first}–{result.left_last}',
             f'Belge 2: {_name(right_name)} — yüklü metin satırları {result.right_first}–{result.right_last}', '',
             'Yalnız elle seçili pencere metinleri karşılaştırıldı; pencere dışındaki satırlar ve tüm sayfa eşitliği değerlendirilmedi.']
    if not result.total_rows:
        lines.append('Seçili pencere satırları birebir aynı; fark adayı yok.')
    else:
        lines.append(f'Fark adayı satır sayısı: {result.total_rows}; gösterilen sıra: {result.first}–{result.last} ({len(result.rows)} satır).')
        for ordinal, (source, number, value) in enumerate(result.rows, result.first):
            lines.append(f'Belge {source}, satır {number}: {_line_preview(value)} [fark adayı {ordinal}]')
            if result.fingerprint:
                lines.append(f'Aday çevresi (fark adayı {ordinal}):\nPDF pencere fark bağlamı: {result.page} | {result.left_first}-{result.left_last} | {result.right_first}-{result.right_last} | {ordinal} | {result.fingerprint}')
            if len(value) > MAX_DIFF_PREVIEW_CHARS and result.fingerprint:
                first = MAX_DIFF_PREVIEW_CHARS+1
                last = min(first+MAX_LINE_SLICE_CHARS-1, len(value))
                lines.append(f'Satır devamı (fark adayı {ordinal}):\nPDF pencere fark satırı: {result.page} | {result.left_first}-{result.left_last} | {result.right_first}-{result.right_last} | {ordinal} | {first}-{last} | {result.fingerprint}')
        if len(result.rows) < result.total_rows:
            lines.append('Diğer fark satırları gösterilmedi; daha küçük pencereler seçerek de inceleyebilirsiniz. Pencere sınırları değişince eşleştirme ve adaylar da değişebilir.')
        if result.last < result.total_rows:
            start = result.last+1
            end = min(start+MAX_DIFF_ROWS-1, result.total_rows)
            lines.append(f'Devam komutu:\nPDF sayfa pencere devamı: {result.page} | {result.left_first}-{result.left_last} | {result.right_first}-{result.right_last} | {start}-{end} | {result.fingerprint}')
    lines.extend(['',
        'Satır başına en çok ilk 160 Unicode kod noktası Python gösteriminde sunulur; uzun satırların karakter devamı için yukarıdaki ayrı satır komutunu kullanın.',
        'İki pencere elle seçilir; sayfalar otomatik hizalanmaz ve farklı aralıklar kendi başlarına içerik değişikliği, anlamsal eşitlik veya görsel/OCR doğruluğu kanıtı değildir. Satır numaraları basılı satır değil yüklü metin konumudur.',
        'Devam parmak izi iki seçili sayfanın tüm yüklü metnini, pencere aralıklarını, aday sırası ve blokları kapsar; arayüzde belge yolu/adı/bilinen kimliği de bağlanır. İmza veya atomik görüntü değildir; farklı pencereler ayrı raporlardır.',
        'Rapor alıntılar içerir ve sohbet geçmişinde kalıp sonraki normal istekte sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


@dataclass(frozen=True)
class WindowDiffLineSlice:
    page: int
    left_first: int
    left_last: int
    right_first: int
    right_last: int
    candidate: int
    source: int
    line_number: int
    first: int
    last: int
    total_chars: int
    fragment: str
    fingerprint: str


def slice_window_diff_line(left: str, left_count: int, right: str, right_count: int, page: int,
                           left_first: int, left_last: int, right_first: int, right_last: int,
                           candidate: int, first: int, last: int, fingerprint: str, *,
                           binding: tuple[str, ...] = (), check=lambda: None,
                           progress=lambda _s: None) -> WindowDiffLineSlice:
    """Read a candidate line fragment, preserving its verified page-window scope."""
    check()
    if type(candidate) is not int or candidate < 1:
        raise PageDiffError('Pencere fark adayı sırası geçersiz.')
    if (type(first) is not int or type(last) is not int or first < 1 or last < first or
            last-first+1 > MAX_LINE_SLICE_CHARS):
        raise PageDiffError('Karakter aralığı geçersiz; en fazla 2.000 karakter seçin.')
    if not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint):
        raise PageDiffError('Pencere fark adayı için geçerli parmak izi gereklidir.')
    result = compare_page_windows(left, left_count, right, right_count, page,
                                  left_first, left_last, right_first, right_last,
                                  candidate_first=candidate, candidate_last=candidate,
                                  fingerprint=fingerprint, binding=binding, check=check, progress=progress)
    check()
    if not result.rows:
        raise PageDiffError('Bu sırada pencere fark adayı bulunamadı.')
    source, line_number, value = result.rows[0]
    if first > len(value):
        raise PageDiffError('Karakter aralığı satırın uzunluğunu aşıyor.')
    end = min(last, len(value))
    fragment = value[first-1:end]
    check()
    return WindowDiffLineSlice(page, left_first, left_last, right_first, right_last, candidate,
                               source, line_number, first, end, len(value), fragment, result.fingerprint)


def format_window_diff_line_slice(result: WindowDiffLineSlice, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page}, pencere fark adayı {result.candidate} satır parçası',
             f'Belge 1: {_name(left_name)} — satırlar {result.left_first}–{result.left_last}',
             f'Belge 2: {_name(right_name)} — satırlar {result.right_first}–{result.right_last}',
             f'Belge {result.source}, yüklü metin satırı {result.line_number}; karakterler {result.first}–{result.last}/{result.total_chars}.',
             'Konumlar birden başlayan Unicode kod noktalarıdır; birleştirilmiş karakterler bölünebilir.',
             '', repr(result.fragment)]
    if result.last < result.total_chars:
        first = result.last+1
        last = min(first+MAX_LINE_SLICE_CHARS-1, result.total_chars)
        lines.append(f'\nDevam komutu:\nPDF pencere fark satırı: {result.page} | {result.left_first}-{result.left_last} | {result.right_first}-{result.right_last} | {result.candidate} | {first}-{last} | {result.fingerprint}')
    lines.extend(['',
        'Metin Python gösterimidir; tırnaklar ve kaçışlar ham PDF baytları veya görsel düzen değildir. Pencereler otomatik hizalanmaz; aday gerçek değişiklik veya OCR doğruluğu kanıtı değildir.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)


@dataclass(frozen=True)
class WindowDiffContext:
    page: int
    left_first: int
    left_last: int
    right_first: int
    right_last: int
    candidate: int
    source: int
    line_number: int
    rows: tuple[tuple[int, str], ...]
    fingerprint: str


def context_window_diff_line(left: str, left_count: int, right: str, right_count: int, page: int,
                             left_first: int, left_last: int, right_first: int, right_last: int,
                             candidate: int, fingerprint: str, *, binding: tuple[str, ...] = (),
                             check=lambda: None, progress=lambda _s: None) -> WindowDiffContext:
    """Two loaded neighbors on each side, possibly outside the selected window.

    The full selected pages and candidate mapping are verified before a single
    neighboring line is returned. No cross-document alignment is implied.
    """
    check()
    if type(candidate) is not int or candidate < 1:
        raise PageDiffError('Pencere fark adayı sırası geçersiz.')
    if not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint):
        raise PageDiffError('Pencere fark adayı için geçerli parmak izi gereklidir.')
    result = compare_page_windows(left, left_count, right, right_count, page,
                                  left_first, left_last, right_first, right_last,
                                  candidate_first=candidate, candidate_last=candidate,
                                  fingerprint=fingerprint, binding=binding, check=check, progress=progress)
    check()
    if not result.rows:
        raise PageDiffError('Bu sırada pencere fark adayı bulunamadı.')
    source, number, selected = result.rows[0]
    loaded, count = (left, left_count) if source == 1 else (right, right_count)
    page_text = physical_pages(loaded, count)[page-1]; check()
    lines = page_text.split('\n'); check()
    if number < 1 or number > len(lines) or lines[number-1] != selected:
        raise PageDiffError('Aday satır doğrulanamadı; yeni ilk rapor alın.')
    first, last = max(1, number-2), min(len(lines), number+2)
    rows = tuple((n, lines[n-1]) for n in range(first, last+1)); check()
    return WindowDiffContext(page, left_first, left_last, right_first, right_last,
                             candidate, source, number, rows, result.fingerprint)


def format_window_diff_context(result: WindowDiffContext, left_name: str, right_name: str) -> str:
    lines = [f'İki PDF — fiziksel sayfa {result.page}, pencere fark adayı {result.candidate} çevresi',
             f'Belge 1: {_name(left_name)} — pencere {result.left_first}–{result.left_last}',
             f'Belge 2: {_name(right_name)} — pencere {result.right_first}–{result.right_last}',
             f'Yalnız belge {result.source}, yüklü metin satırı {result.line_number} ve aynı sayfada en çok iki öncesi ve iki sonrası:',
             'Çevre satırları seçili pencere dışına çıkabilir; yalnız bu belgenin yüklü sayfasından alınır.', '']
    for number, value in result.rows:
        mark = ' [seçili fark adayı]' if number == result.line_number else ''
        lines.append(f'Satır {number}{mark}: {_line_preview(value)}')
        if len(value) > MAX_DIFF_PREVIEW_CHARS and number == result.line_number:
            first = MAX_DIFF_PREVIEW_CHARS+1
            last = min(first+MAX_LINE_SLICE_CHARS-1, len(value))
            lines.append(f'Seçili satırın devamı:\nPDF pencere fark satırı: {result.page} | {result.left_first}-{result.left_last} | {result.right_first}-{result.right_last} | {result.candidate} | {first}-{last} | {result.fingerprint}')
    lines.extend(['',
        'Satırlar Python gösterimiyle en fazla ilk 160 Unicode kod noktası olarak sunulur; uzun komşu satırların devamı bu raporda açılamaz. Satır numaraları yüklü metne aittir.',
        'Bu yalnız seçili belgedeki çevredir; diğer belgeyle otomatik hizalama, gerçek değişiklik veya OCR/görsel doğruluk kanıtı değildir.',
        'Bu rapor belge metni içerir ve sohbet geçmişinde saklanabilir; sonraki normal isteğin geçmişiyle sağlayıcıya gönderilebilir. Çevrimiçi istek yapılmadı.'])
    return '\n'.join(lines)
