"""Conservative local note-list context and same-page geometry candidates.

No cross-section marker-to-note linking. Continuations and same-page pairs are
only candidates; the source PDF and the application's index are not modified.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from pathlib import Path
from collections import Counter
from bisect import bisect_left
import math
import re
import time

from pdfchat_citation_inventory import scan_pages, Item, _checked_iter

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_MAX_PAGES = 5000
_MAX_LINES = 5000
_MAX_SPANS = 20000
_MAX_PAGE_ITEMS = 200
_MAX_RESULTS = 5000
_MAX_SHOWN = 12
_SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹'
_TRANS = str.maketrans(_SUP, '0123456789')
_NUM = re.compile(r'^(?:[0-9]{1,4}|[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,4})$')
_ENTRY_NUM = re.compile(r'^\s*(?:\[([0-9]{1,4})\]|([0-9]{1,4})[.)])\s+')
_HEADING = re.compile(r'(?m)^[ \t]*#{1,6}[ \t]+([^\n]{1,160})[ \t]*$')
_HEAD_NUMBER = re.compile(r'^(?:[0-9]{1,3}[.)]|[IVXivx]{1,6}[.)])[ \t]+\S')
_NOTE_HEAD = re.compile(r'^(?:notlar|dipnotlar|sonnotlar|endnotes|notes)[ \t]*[:.]?$',re.I)
_WORD_END = re.compile(r"[^\W\d_]{3,}(?:['’][^\W\d_]+)*[\]\)\.,;:!?]*\s*$", re.UNICODE)


@dataclass(frozen=True)
class NumberedEntry:
    number: str
    item: Item


@dataclass(frozen=True)
class Continuation:
    number: str
    page: int
    next_page: int
    tail: str
    beginning: str
    ignored_footer: bool


@dataclass(frozen=True)
class NoteGroup:
    heading_page: int
    heading: str
    entries: tuple[NumberedEntry, ...]
    continuations: tuple[Continuation, ...]


@dataclass(frozen=True)
class PagePair:
    page: int
    number: str
    marker_text: str
    note_text: str


@dataclass(frozen=True)
class NoteContext:
    total: int
    groups: tuple[NoteGroup, ...]
    entries: tuple[NumberedEntry, ...]
    marks: tuple[Item, ...]
    pairs: tuple[PagePair, ...]
    skipped: tuple[int, ...]
    geometry_skipped: tuple[int, ...]
    overflow: tuple[tuple[str,int], ...]
    elapsed: float
    loaded_identity_known: bool = False


def _short(text,limit=240):
    text=' '.join(text.split())
    return text[:limit]+('… [kısaltıldı]' if len(text)>limit else '')


def _number(text):
    raw=text.strip()
    if not _NUM.fullmatch(raw):return None
    raw=raw.translate(_TRANS)
    return raw if 1<=int(raw)<=9999 else None


def _entry_number(item):
    m=_ENTRY_NUM.match(item.text)
    return (m.group(1) or m.group(2)) if m else None


def _open_bracket(text, *, check=lambda:None):
    stack=[];pairs={')':'(',']':'[','}':'{'}
    for index,ch in enumerate(text):
        if index%4096==0:check()
        if ch in '([{':stack.append(ch)
        elif ch in pairs:
            if not stack or stack[-1]!=pairs[ch]:return ''
            stack.pop()
    return {'(':')','[':']','{':'}'}.get(stack[-1], '') if stack else ''


def _cross_page(prev, nxt, pages, *, check=lambda:None):
    """Only adjacent pages, optional exact physical-number footer, and either
    no prefix or an explicit unclosed/closed bracket candidate. No joining.
    """
    if nxt.item.page != prev.item.page+1:
        return False,None
    tail=pages[prev.item.page-1][prev.item.end:].strip()
    if tail not in ('',str(prev.item.page)):
        return False,None
    prefix=pages[nxt.item.page-1][:nxt.item.start].strip()
    if not prefix:
        return (not _open_bracket(prev.item.text,check=check)),None
    closing=_open_bracket(prev.item.text,check=check)
    if (not closing or len(prefix)>800 or prefix.count('\n')>5 or re.search(r'\n[ \t]*\n',prefix) or
        closing not in prefix or _HEADING.search(prefix) or
        re.match(r'^(?:\[?[0-9]{1,4}[.)\]]\s|[0-9]{1,4}\s*$)',prefix)):
        return False,None
    candidate=Continuation(prev.number,prev.item.page,nxt.item.page,
                           _short(prev.item.text[-300:],220),_short(prefix,220),bool(tail))
    return True,candidate


def _group_entries(pages, entries, skipped, *, check=lambda:None):
    """A group starts only at an explicit nearby heading followed by 1,2.

    Carry forward only consecutive detected entries with no intervening text;
    cross-page carries require adjacent pages and conservative boundary checks.
    Headings identify the note LIST, not a verified body section.
    """
    by_page={}
    for ix,e in _checked_iter(enumerate(entries),check):by_page.setdefault(e.item.page,[]).append((ix,e))
    skip=set(skipped);anchors=[]
    for page_no,page in enumerate(pages,1):
        check()
        if page_no in skip:continue
        heads=list(_checked_iter(_HEADING.finditer(page),check))
        entries_here=by_page.get(page_no,[])
        starts=[e.item.start for _,e in entries_here]
        for j,h in _checked_iter(enumerate(heads),check):
            title=' '.join(h.group(1).split())
            if not (_HEAD_NUMBER.match(title) or _NOTE_HEAD.fullmatch(title)):continue
            limit=heads[j+1].start() if j+1<len(heads) else len(page)
            pos=bisect_left(starts,h.end())
            if pos+1>=len(entries_here) or starts[pos+1]>=limit:continue
            (i1,a),(_,b)=entries_here[pos:pos+2]
            if a.number!='1' or b.number!='2':continue
            if page[h.end():a.item.start].strip() or page[a.item.end:b.item.start].strip():continue
            anchors.append((i1,page_no,title))
    grouped=set();groups=[]
    for start,heading_page,title in _checked_iter(anchors,check):
        if start in grouped:continue
        current=[entries[start]];grouped.add(start);continuations=[]
        for ix in range(start+1,len(entries)):
            if ix%64==0:check()
            nxt,prev=entries[ix],current[-1]
            if ix in grouped or nxt.number!=str(int(prev.number)+1):break
            if nxt.item.page==prev.item.page:
                between=pages[prev.item.page-1][prev.item.end:nxt.item.start]
                if between.strip():break
            elif nxt.item.page==prev.item.page+1:
                if nxt.item.page in skip:break
                okay,cont=_cross_page(prev,nxt,pages,check=check)
                if not okay:break
                if cont:continuations.append(cont)
            else:break
            grouped.add(ix);current.append(nxt)
        if len(current)>=2:
            groups.append(NoteGroup(heading_page,title,tuple(current),tuple(continuations)))
    return tuple(groups)


def _geometry_page(page, *, check=lambda:None):
    """Candidate same-page superscript and bottom note marker pairs.

    This relies on MuPDF glyph/font geometry and can misidentify mathematical
    superscripts, layout artifacts, and non-footnote numbered items.
    """
    import fitz
    if page.rotation%360:return (), 'rotation'
    rect=page.rect
    if rect.width<=0 or rect.height<=0:return (), 'error'
    lines=[];span_count=0
    data=page.get_text('dict',flags=fitz.TEXTFLAGS_TEXT);check()
    for block in _checked_iter(data.get('blocks',[]),check):
        for line in _checked_iter(block.get('lines',[]),check):
            spans=line.get('spans',[]);box=line.get('bbox',())
            if len(box)!=4 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in box):return (), 'error'
            span_count+=len(spans)
            if len(lines)>=_MAX_LINES or span_count>_MAX_SPANS:return (), 'overflow'
            for span in _checked_iter(spans,check):
                bb=span.get('bbox',());size=span.get('size')
                if (len(bb)!=4 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in bb)
                    or not isinstance(size,(int,float)) or not math.isfinite(size) or size<=0):return (), 'error'
            lines.append((spans,box))
    marks=[];notes=[];note_lines=set()
    for j,(spans,box) in _checked_iter(enumerate(lines),check):
        if box[1] < rect.y0+.78*rect.height:continue
        non=[s for s in spans if s.get('text','').strip()]
        if len(non)<2:continue
        head=non[0];num=_number(head.get('text',''))
        head_index=next(i for i,s in enumerate(spans) if s.get('text','').strip())
        content=_short(''.join(s.get('text','') for s in spans[head_index+1:]),240)
        gap=non[1]['bbox'][0]-head['bbox'][2]
        if (not num or len(content)<10 or len(re.findall(r'[^\W\d_]',content))<6 or
            head['size']>non[1]['size']*.85 or not -2<=gap<=8):continue
        notes.append((num,box[1],content,j,box[0]));note_lines.add(j)
        if len(notes)>_MAX_PAGE_ITEMS:return (), 'overflow'
    for j,(spans,box) in _checked_iter(enumerate(lines),check):
        if j in note_lines or box[1]<rect.y0+.04*rect.height:continue
        for k,s in _checked_iter(enumerate(spans),check):
            num=_number(s.get('text',''))
            if not num:continue
            raw=s['text'].strip()
            if not (s.get('flags',0)&1 or all(c in _SUP for c in raw)):continue
            prev=[x for x in spans[:k] if x.get('text','').strip()]
            if not prev:continue
            prefix=''.join(x.get('text','') for x in spans[:k])
            if not _WORD_END.search(prefix) or s['size']>max(x['size'] for x in prev)*.85:continue
            marker=_short(''.join(x.get('text','') for x in spans),240)
            marks.append((num,box[1],marker,j,box[0]))
            if len(marks)>_MAX_PAGE_ITEMS:return (), 'overflow'
    mc=Counter(x[0] for x in marks);nc=Counter(x[0] for x in notes)
    bynum={x[0]:x for x in notes if nc[x[0]]==1}
    result=[]
    for mark in _checked_iter(marks,check):
        if mc[mark[0]]!=1 or mark[0] not in bynum:continue
        note=bynum[mark[0]]
        if mark[1]+10>=note[1] or abs(mark[4]-note[4])>min(50,rect.width*.1):continue
        result.append(PagePair(page.number+1,mark[0],mark[2],note[2]))
    return tuple(result),'ok'


def scan_note_context(path: str, pages: list[str], *, cancelled=lambda:False, progress=lambda _:None,
                      loaded_pdf_sha256=None, snapshot_current=lambda:True):
    """Compare loaded text candidates only with geometry from the same PDF."""
    from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, _LoadedIdentityError, Identity
    from pdfchat_page_numbering import _stat_key
    started=time.monotonic()
    if not pages or len(pages)>_MAX_PAGES:
        return None,'Sayfa sınırları yok veya 5.000 sayfa sınırı aşıldı.'
    if not path or not Path(path).is_file():
        return None,'Etkin PDF dosyasına erişilemiyor; dipnot adayları taranmadı.'
    try:
        identity=None
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,identity)
        def hash_cancelled():
            check()
            return False
        check();progress('PDF kimliği dipnot taramasından önce doğrulanıyor');check()
        before=_stat_key(path);digest=_hash_file(path,hash_cancelled)
        if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
        identity=Identity(digest,before,len(pages));check()
        def text_progress(msg):
            progress(msg.replace('Atıf adayları:', 'Dipnot metni:'))
        inventory=scan_pages(pages,check=check,progress=text_progress);check()
        entries=[]
        for item in _checked_iter(inventory.entries,check):
            num=_entry_number(item)
            if num is not None:entries.append(NumberedEntry(num,item))
        groups=_group_entries(pages,entries,inventory.skipped,check=check);check()
        pairs=[];geo_skipped=[];overflow=dict(inventory.overflow)
        import fitz
        with fitz.open(path) as doc:
            check()
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return None,'Dosya PDF değil veya şifreli; dipnot adayları taranmadı.'
            if len(doc)!=len(pages):
                return None,'PDF ve yüklenmiş metnin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            for i in range(len(doc)):
                check()
                if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
                progress(f'Dipnot geometrisi: fiziksel sayfa {i+1}/{len(doc)}');check()
                try:
                    found,status=_geometry_page(doc[i],check=check);check()
                except (InterruptedError,_LoadedIdentityError):raise
                except Exception:
                    found,status=(),'error'
                check()
                if status!='ok':geo_skipped.append(i+1)
                for pair in _checked_iter(found,check):
                    if len(pairs)<_MAX_RESULTS:pairs.append(pair)
                    else:overflow['geometrik eşleşme'] = overflow.get('geometrik eşleşme',0)+1
        check()
        result=NoteContext(len(pages),groups,tuple(entries),inventory.marks,tuple(pairs),
                           inventory.skipped,tuple(geo_skipped),tuple(overflow.items()),time.monotonic()-started,
                           loaded_pdf_sha256 is not None)
        progress('PDF kimliği dipnot taraması sonrasında yeniden doğrulanıyor');check()
        if _stat_key(path)!=before or _hash_file(path,hash_cancelled)!=digest or _stat_key(path)!=before:
            raise RuntimeError('PDF tarama sırasında değişti; belgeyi yeniden açın.')
        check()
        return replace(result,elapsed=time.monotonic()-started),''
    except InterruptedError:
        return None,'İşlem durduruldu; kısmi dipnot adayları ve kaynaklar gösterilmedi. Çevrimiçi istek yapılmadı.'
    except _LoadedIdentityError as exc:
        return None,str(exc)+' Çevrimiçi istek yapılmadı.'
    except RuntimeError as exc:
        if str(exc).startswith(('PDF tarama sırasında değişti','Dosya hesaplama sırasında değişti')):
            return None,'PDF tarama sırasında değişti; belgeyi yeniden açın. Kısmi adaylar gösterilmedi.'
        return None,'Yerel dipnot taraması yapılamadı (RuntimeError).'
    except Exception as exc:
        return None,f'Yerel dipnot taraması yapılamadı ({type(exc).__name__}).'


def format_note_context(result, pages, error='', number='', *, check=lambda:None):
    check()
    title='**Bölüm/not ve dipnot adayları — 0 API çağrısı**\n\n'
    if error:return title+error,()
    if result is None:return title+'Yerel tarama yapılamadı.',()
    entries=[e for e in _checked_iter(result.entries,check) if not number or e.number==number]
    marks=[m for m in _checked_iter(result.marks,check) if not number or _number(pages[m.page-1][m.start:m.end])==number]
    pairs=[p for p in _checked_iter(result.pairs,check) if not number or p.number==number]
    groups=[g for g in _checked_iter(result.groups,check) if not number or any(e.number==number for e in _checked_iter(g.entries,check))]
    continuations=[c for g in _checked_iter(groups,check) for c in _checked_iter(g.continuations,check) if not number or c.number==number]
    sources=set()
    lines=[f'Fiziksel sayfa: {result.total}; tarama: {result.elapsed:.1f} sn.' + (f' Numara süzgeci: {number}.' if number else ''),
           'Tüm sonuçlar adaydır. Not-listesi başlığı bir bölüm başlığına benzeyebilir, '
           'ancak gövdedeki bölümle aynı olduğu doğrulanmamıştır. Aynı numara farklı bölümlerde '
           'yeniden başlayabilir; metindeki üst simgeler belge sonundaki notlara otomatik bağlanmaz.',
           'Geometrik çiftler yalnız aynı fiziksel sayfada ve tespit edilebilen işaret/not adaylarında '
           'numara tekil olduğunda gösterilir. Düzen, küçük yazı, grafikler ve matematiksel üstler '
           'yanlış eşleşmelere neden olabilir; eşleşme doğrulama değildir. Yeni OCR yapılmaz.']
    if not result.loaded_identity_known:lines.append('Dosya kimliği uyarısı: Yükleme kimliği bilinmiyor; disk PDF ile yüklü metnin aynı belgeye ait olduğu doğrulanamadı. Belgeyi yeniden açın.')
    if result.skipped:lines.append(f'Yüklü metin taranamayan sayfa sayısı: {len(result.skipped)}; ilk sayfalar: '+', '.join(map(str,result.skipped[:30]))+'.')
    if result.geometry_skipped:lines.append(f'PDF geometri taraması yapılamayan sayfa sayısı: {len(result.geometry_skipped)}; ilk sayfalar: '+', '.join(map(str,result.geometry_skipped[:30]))+'.')
    if result.overflow:lines.append('Aday sınırları nedeniyle sonuçlar eksik olabilir: '+', '.join(f'{kind}: {count}' for kind,count in result.overflow)+'.')
    lines.append(f'Başlıkla başlayan ardışık not-listesi adayları: {len(groups)} (ilk {_MAX_SHOWN}).')
    for g in groups[:_MAX_SHOWN]:
        a,b=g.entries[0],g.entries[-1];sources.update((g.heading_page,a.item.page,b.item.page))
        lines.append(f'- Başlık adayı, fiziksel sayfa {g.heading_page}: {_short(g.heading,160)}; '
                     f'tespit edilen not adayları {a.number}–{b.number}, fiziksel sayfa {a.item.page}–{b.item.page}.')
    lines.append(f'Numaralı not/künye satırı adayları: {len(entries)} (ilk {_MAX_SHOWN}).')
    for e in entries[:_MAX_SHOWN]:
        sources.add(e.item.page);lines.append(f'- Fiziksel sayfa {e.item.page}, numara {e.number}: {_short(e.item.text)}')
    lines.append(f'Sayfalar arası devam adayları: {len(continuations)} (ilk {_MAX_SHOWN}); metinler otomatik birleştirilmedi.')
    for c in continuations[:_MAX_SHOWN]:
        sources.update((c.page,c.next_page))
        lines.append(f'- Not adayı {c.number}, fiziksel sayfa {c.page} sonu: {c.tail!r}\n'
                     f'  Fiziksel sayfa {c.next_page} başı, olası devam: {c.beginning!r}' +
                     (' [Sondaki tek sayının sayfa numarası olabileceği varsayıldı.]' if c.ignored_footer else ''))
    lines.append(f'Yüklü metinde üst simge sayı adayları: {len(marks)} (ilk {_MAX_SHOWN}); '
                 'sayı eşitliği tek başına belge sonundaki notla bağlantı değildir.')
    for m in marks[:_MAX_SHOWN]:
        sources.add(m.page);lines.append(f'- Fiziksel sayfa {m.page}: {_short(m.text,180)}')
    lines.append(f'Aynı fiziksel sayfada geometrik işaret–alt not çifti adayı: {len(pairs)} (ilk {_MAX_SHOWN}).')
    for p in pairs[:_MAX_SHOWN]:
        sources.add(p.page)
        lines.append(f'- Fiziksel sayfa {p.page}, numara {p.number}:\n  Metin işareti adayı: {p.marker_text}\n  Alt notun ilk satırı adayı: {p.note_text}')
    lines.append('Çok satırlı ve biçimi farklı notlar, bitişik ya da başka sayfadaki işaretler, '
                 'yinelenen numaralar ve boş veya taranmış sayfalar kaçabilir. '
                 'Notların ait olduğu eser, iddia ve doğruluk denetlenmez; web doğrulaması yapılmadı. '
                 'PDF yükleme öncesinde değişmiş olabilir. Yanılgıda görsel kaynağı inceleyin.')
    check()
    return title+'\n\n'.join(lines),tuple(sorted(sources))
