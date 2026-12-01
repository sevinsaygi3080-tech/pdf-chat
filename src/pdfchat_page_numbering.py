"""Local-only physical / PDF logical / printed-number candidate inventory.

No offsets are extrapolated. A text-layer candidate is never an assertion
about the visual page. Nothing here changes navigation or a model context.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from bisect import bisect_right
import math
import re
import time
from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, Identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_MAX_PAGES = 5000
_MAX_LINES = 5000
_MAX_EDGE_CANDIDATES = 20
_MAX_RULES = 1000
_MAX_LABEL_LEN = 200
_MAX_LISTED = 30
_ARABIC = re.compile(r'^[0-9]{1,6}$')
_ROMAN = re.compile(r'^(?=[IVXLCDMivxlcdm]+$)(?:[IVXLCDM]+|[ivxlcdm]+)$')
_ROMAN_PARTS = ((1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I'))


@dataclass(frozen=True)
class NumberCandidate:
    text: str
    value: int
    style: str
    region: str


@dataclass(frozen=True)
class NumberedPage:
    physical: int
    label: str | None
    printed: tuple[NumberCandidate, ...]
    printed_status: str  # ok, rotation, overflow, error
    supported: bool = False


@dataclass(frozen=True)
class Numbering:
    pages: tuple[NumberedPage, ...]
    logical_state: str  # absent, available, unavailable, error
    elapsed: float = 0.0
    identity_known: bool = True


def _roman_value(s: str):
    if len(s) > 15 or not _ROMAN.fullmatch(s):
        return None
    u=s.upper(); values={'I':1,'V':5,'X':10,'L':50,'C':100,'D':500,'M':1000}
    total=sum((-values[c] if i+1<len(u) and values[c]<values[u[i+1]] else values[c]) for i,c in enumerate(u))
    if not 1<=total<=3999:
        return None
    n=total;parts=[]
    for number,letter in _ROMAN_PARTS:
        times,n=divmod(n,number);parts.append(letter*times)
    return total if ''.join(parts)==u else None


def _candidate(s: str, region: str):
    if _ARABIC.fullmatch(s):
        return NumberCandidate(s,int(s),'decimal',region)
    number=_roman_value(s)
    if number is not None:
        return NumberCandidate(s,number,'roman-lower' if s.islower() else 'roman-upper',region)
    return None


def _lines(page):
    import fitz
    if page.rotation % 360:
        return [], 'rotation'
    rect=page.rect
    if not rect.width or not rect.height:
        return [], 'error'
    all_lines=[]
    for block in page.get_text('dict', flags=fitz.TEXTFLAGS_TEXT).get('blocks', []):
        for line in block.get('lines', []):
            spans=line.get('spans',[])
            text=' '.join(''.join(x.get('text','') for x in spans).split())
            coords=line.get('bbox',())
            if not text:
                continue
            if len(coords)!=4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in coords):
                return [], 'error'
            x0,y0,x1,y1=coords
            if x1<=x0 or y1<=y0:
                continue
            if y0 <= rect.y0+.08*rect.height or y1 >= rect.y1-.08*rect.height:
                all_lines.append((text,(x0,y0,x1,y1)))
                if len(all_lines)>_MAX_LINES:
                    return [], 'overflow'
    possible=[]
    for text,(x0,y0,x1,y1) in all_lines:
        region='üst' if y0 <= rect.y0+.08*rect.height else 'alt'
        candidate=_candidate(text,region)
        if candidate and x1-x0 <= .1*rect.width and y1-y0 <= .05*rect.height:
            possible.append((candidate,(x0,y0,x1,y1)))
            if len(possible)>_MAX_EDGE_CANDIDATES:
                return [], 'overflow'
    out=[]
    for candidate,(x0,y0,x1,y1) in possible:
        # A narrow number adjacent to another item on its text baseline may be
        # a table cell, list item or a TOC value, not an isolated page number.
        nearby=False
        for _,(ax0,ay0,ax1,ay1) in all_lines:
            if (ax0,ay0,ax1,ay1)==(x0,y0,x1,y1):
                continue
            overlap=min(y1,ay1)-max(y0,ay0)
            gap=max(ax0-x1,x0-ax1,0)
            if overlap > .35*min(y1-y0,ay1-ay0) and gap <= 20:
                nearby=True;break
        if not nearby:
            out.append(candidate)
    return out, 'ok'


def _logical_labels(doc, path):
    """Read/validate explicit PDF label rules without guessing missing labels.

    pypdf parses the real PDF string objects (including UTF-16 and slashes).
    Invalid trees and unsupported/ambiguous values fail closed. We avoid
    pypdf's page-label API because it can silently fall back to physical page
    numbers for malformed rules. No inferred or repaired labels are returned.
    """
    try:
        kind,_=doc.xref_get_key(doc.pdf_catalog(), 'PageLabels')
        if kind=='null':
            return [None]*len(doc), 'absent'
    except Exception:
        return [None]*len(doc), 'error'
    try:
        from pypdf import PdfReader
        from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
        with open(path,'rb') as stream:
            reader=PdfReader(stream,strict=False)
            if reader.is_encrypted or len(reader.pages)!=len(doc):
                return [None]*len(doc), 'error'
            root=reader.trailer['/Root'].get_object()
            tree=root.get('/PageLabels')
            if tree is None:
                return [None]*len(doc), 'error'
            pending=[tree];seen=set();rules=[]
            while pending:
                ref=pending.pop()
                key=((ref.idnum,ref.generation) if isinstance(ref,IndirectObject) else id(ref))
                if key in seen or len(seen)>=_MAX_RULES*2:
                    return [None]*len(doc), 'error'
                seen.add(key)
                node=ref.get_object() if hasattr(ref,'get_object') else ref
                if not isinstance(node,DictionaryObject):
                    return [None]*len(doc), 'error'
                kids=node.get('/Kids');nums=node.get('/Nums')
                if (kids is None)==(nums is None):
                    return [None]*len(doc), 'error'
                if kids is not None:
                    kids=kids.get_object() if hasattr(kids,'get_object') else kids
                    if not isinstance(kids,ArrayObject) or not kids or len(pending)+len(kids)>_MAX_RULES*2:
                        return [None]*len(doc), 'error'
                    pending.extend(reversed(kids));continue
                nums=nums.get_object() if hasattr(nums,'get_object') else nums
                if not isinstance(nums,ArrayObject) or len(nums)%2 or not nums:
                    return [None]*len(doc), 'error'
                for j in range(0,len(nums),2):
                    start=nums[j].get_object() if hasattr(nums[j],'get_object') else nums[j]
                    rule=nums[j+1].get_object() if hasattr(nums[j+1],'get_object') else nums[j+1]
                    if not isinstance(start,int) or not 0<=start<len(doc) or not isinstance(rule,DictionaryObject):
                        return [None]*len(doc), 'error'
                    def resolve(value):
                        return value.get_object() if hasattr(value,'get_object') else value
                    style=resolve(rule.get('/S'))
                    prefix=resolve(rule.get('/P',''))
                    first=resolve(rule.get('/St',1))
                    if (style not in (None,'/D','/r','/R','/a','/A') or
                        not isinstance(prefix,str) or len(prefix)>_MAX_LABEL_LEN or '\x00' in prefix or
                        not isinstance(first,int) or not 1<=first<=100000):
                        return [None]*len(doc), 'error'
                    rules.append((start,style,prefix,first))
                    if len(rules)>_MAX_RULES:
                        return [None]*len(doc), 'error'
            starts=[r[0] for r in rules]
            if not starts or starts[0]!=0 or starts!=sorted(set(starts)):
                return [None]*len(doc), 'error'
            labels=[]
            for page_index in range(len(doc)):
                start,style,prefix,first=rules[bisect_right(starts,page_index)-1]
                number=first+page_index-start
                suffix=''
                if style=='/D':
                    suffix=str(number)
                elif style in ('/R','/r'):
                    if not 1<=number<=3999:
                        labels.append(None);continue
                    remaining=number;parts=[]
                    for val,letter in _ROMAN_PARTS:
                        n,remaining=divmod(remaining,val);parts.append(letter*n)
                    suffix=''.join(parts)
                    if style=='/r':suffix=suffix.lower()
                elif style in ('/A','/a'):
                    repeat,idx=divmod(number-1,26)
                    if repeat+1>_MAX_LABEL_LEN:
                        labels.append(None);continue
                    suffix=chr(ord('A')+idx)*(repeat+1)
                    if style=='/a':suffix=suffix.lower()
                label=prefix+suffix
                labels.append(label if len(label)<=_MAX_LABEL_LEN else None)
        return labels,'available'
    except ImportError:
        return [None]*len(doc),'unavailable'
    except Exception:
        return [None]*len(doc),'error'


def _with_support(pages):
    from dataclasses import replace
    supported=set()
    for i in range(len(pages)-2):
        triple=pages[i:i+3]
        if any(p.printed_status!='ok' or len(p.printed)!=1 for p in triple):
            continue
        a,b,c=(p.printed[0] for p in triple)
        if a.style==b.style==c.style and b.value==a.value+1 and c.value==b.value+1:
            supported.update((i,i+1,i+2))
    return tuple(replace(row,supported=i in supported) for i,row in enumerate(pages))


# Aday 10: _stat ile birebir aynıydı; tek kaynak pdfchat_ocr_compare._stat.
from pdfchat_ocr_compare import _stat as _stat_key


def scan_pdf(path: str, expected_pages: int = 0, *, cancelled=lambda:False,progress=lambda _:None,
             loaded_pdf_sha256=None,snapshot_current=lambda:True):
    started=time.monotonic()
    if not path or not Path(path).is_file():
        return None,'Etkin PDF dosyasına erişilemiyor; sayfa eşleştirmesi yapılmadı.'
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği sayfa eşleştirmesinden önce doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        before=_stat_key(path)
        digest=_hash_file(path,cancelled)
        if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
        ident=Identity(digest,before,expected_pages)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError()
        import fitz
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return None,'Dosya PDF değil veya şifreli; sayfa eşleştirmesi yapılmadı.'
            if expected_pages and len(doc)!=expected_pages:
                return None,'PDF ve yüklenmiş belgenin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            if len(doc)>_MAX_PAGES:
                return None,'5.000 sayfa sınırı aşıldı; eşleştirme yapılmadı.'
            progress('PDF mantıksal sayfa etiketleri okunuyor')
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            labels,state=_logical_labels(doc,path)
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
            pages=[]
            for i in range(len(doc)):
                if cancelled():raise InterruptedError()
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
                progress(f'Sayfa eşleştirmesi: fiziksel sayfa {i+1}/{len(doc)}')
                if cancelled():raise InterruptedError()
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                try:
                    printed,status=_lines(doc[i])
                except Exception:
                    printed,status=[],'error'
                pages.append(NumberedPage(i+1,labels[i],tuple(printed),status))
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        progress('PDF kimliği sayfa eşleştirmesi sonrasında yeniden doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat_key(path)!=before or _hash_file(path,cancelled)!=digest or _stat_key(path)!=before:
            raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError()
        supported=_with_support(pages)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
        if cancelled():raise InterruptedError()
        return Numbering(supported,state,time.monotonic()-started,loaded_pdf_sha256 is not None),''
    except InterruptedError:
        return None,'İşlem durduruldu; kısmi sayfa eşleştirmesi gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:
        return None,str(exc)[:220]+' Sayfa eşleştirmesi gösterilmedi.'
    except Exception as exc:
        return None,f'PDF yerel olarak okunamadı ({type(exc).__name__}); eşleştirme yapılmadı.'


def _runs(pages):
    runs=[];current=[]
    for p in pages:
        if p.supported:
            c=p.printed[0]
            if current and (p.physical!=current[-1].physical+1 or c.style!=current[-1].printed[0].style or c.value!=current[-1].printed[0].value+1):
                runs.append(current);current=[]
            current.append(p)
        elif current:
            runs.append(current);current=[]
    if current:runs.append(current)
    return runs


def format_numbering(result, error='', mode='inventory', query=''):
    title='**Sayfa numarası adayları — 0 API çağrısı**\n\n'
    if error:
        return title+error,()
    if result is None:
        return title+'Sayfa envanteri oluşturulamadı.',()
    pages=result.pages
    lines=[f'Fiziksel sayfa: {len(pages)}; yerel tarama: {result.elapsed:.1f} sn.',
           'Fiziksel sıra, PDF etiketleri ve sayfa kenarında görülen metin numaraları ayrı kaynaklardır. '
           'PDF etiketleri pypdf ile PDF üstverisinden okunur; görselde basılan numara ile aynı olmaları '
           'garanti değildir. Basılı numara görsel olarak doğrulanmadı. '
           'Hiçbir aday otomatik hedef sayfa veya modele bağlam yapılmaz.',
           'Basılı numara adayı: sayfa üst/alt kenarında yalıtılmış tek sayı/Roma sayısı; '
           'ardışık destek, üç komşu fiziksel sayfada numaraların birer artmasıdır. '
           'Bu da gerçek sayfa numarası olduğunu kanıtlamaz. OCR kullanılmaz; sayfa numarası '
           'görsel, kesilmiş, döndürülmüş veya farklı biçimdeyse kaçabilir. '
           'PDF yükleme öncesinde değişmiş olabilir.']
    if result.logical_state=='absent':lines.append('PDF’de okunabilir mantıksal etiket kuralı yok; fiziksel numaralar etiket olarak uydurulmadı.')
    elif result.logical_state=='unavailable':lines.append('pypdf kurulu değil; PDF mantıksal etiketleri okunmadı. Bağımlılıkları yeniden kurun.')
    elif result.logical_state=='error':lines.append('PDF mantıksal etiketleri okunamadı, geçersiz veya sınırı aştı; etiketler kullanılmadı.')
    else:
        lines.append('PDF mantıksal etiketleri pypdf ile okundu; basılı numaralarla uyumu doğrulanmadı.')
        missing_labels=[p.physical for p in pages if p.label is None]
        if missing_labels:
            lines.append(f'{len(missing_labels)} fiziksel sayfanın etiketi sayı/uzunluk sınırları nedeniyle okunamadı; ilk sayfalar: '
                         + ', '.join(map(str,missing_labels[:_MAX_LISTED])) + '.')
    count_multi=sum(len(p.printed)>1 for p in pages)
    failed=[p for p in pages if p.printed_status!='ok']
    overview_sources=set()
    if mode=='printed':
        hits=[p for p in pages if any(c.text==query for c in p.printed)]
        lines.append(f'Basılı numara metni {query!r}: {len(hits)} fiziksel sayfada aday.')
        if len(hits)>1:lines.append('Aynı metin birden fazla sayfada bulundu; tek sayfa seçilmedi.')
        if not hits:lines.append('Aday bulunmadı; numaranın belgede olmadığı anlamına gelmez.')
    elif mode=='label':
        hits=[p for p in pages if p.label is not None and p.label==query]
        lines.append(f'PDF etiketi {query!r}: {len(hits)} fiziksel sayfada bulundu (tam ve büyük/küçük harfe duyarlı eşleşme).')
        if len(hits)>1:lines.append('Aynı etiket birden fazla sayfada bulundu; tek sayfa seçilmedi.')
        if not hits:lines.append('Eşleşme bulunmadı; etiket yokluğu veya okunamayan ön ekler nedeniyle kaçmış olabilir.')
    else:
        hits=[]
        supported=[p for p in pages if p.supported]
        runs=_runs(pages)
        lines.append(f'Ardışık destekli basılı numara adayları: {len(supported)} sayfa; '
                     f'birden fazla kenar adayı olan: {count_multi}; kenarı incelenemeyen: {len(failed)}.')
        for run in runs[:_MAX_LISTED]:
            a,b=run[0],run[-1]
            overview_sources.update((a.physical,b.physical))
            lines.append(f'- Fiziksel sayfa {a.physical}–{b.physical}: basılı aday {a.printed[0].text}–{b.printed[0].text} '
                         f'({len(run)} sayfa; yalnız ardışık destek).')
        if len(runs)>_MAX_LISTED:lines.append(f'İlk {_MAX_LISTED}/{len(runs)} dizi gösterildi.')
        if not runs:lines.append('Ardışık destekli basılı numara dizisi bulunamadı.')
        singles=[p for p in pages if p.printed and not p.supported]
        if singles:
            lines.append('Desteksiz veya belirsiz kenar adayları (ilk 30):')
            for p in singles[:_MAX_LISTED]:
                overview_sources.add(p.physical)
                lines.append(f'- Fiziksel sayfa {p.physical}: '+', '.join(repr(c.text) for c in p.printed)+'.')
            if len(singles)>_MAX_LISTED:lines.append(f'İlk {_MAX_LISTED}/{len(singles)} sayfa gösterildi.')
        if result.logical_state=='available':
            present=[p for p in pages if p.label is not None]
            lines.append('PDF etiketi örnekleri (ilk 12 okunabilen sayfa):')
            for p in present[:12]:
                overview_sources.add(p.physical)
                lines.append(f'- Fiziksel sayfa {p.physical}: {p.label!r}.')
    if mode in ('printed','label'):
        for p in hits[:_MAX_LISTED]:
            printed=', '.join(f'{c.text!r} ({c.region})' for c in p.printed) or 'bulunamadı'
            note=('ardışık destekli' if p.supported else 'ardışık destek yok veya belirsiz')
            label=repr(p.label) if p.label is not None else 'bulunamadı/okunamadı'
            lines.append(f'- Fiziksel sayfa {p.physical}: basılı aday {printed} — {note}; PDF etiketi {label}.')
        if len(hits)>_MAX_LISTED:lines.append(f'İlk {_MAX_LISTED}/{len(hits)} eşleşme gösterildi.')
    if failed:
        lines.append('Kenar incelemesi yapılamayan ilk fiziksel sayfalar: '+', '.join(str(p.physical) for p in failed[:_MAX_LISTED])+(' …' if len(failed)>_MAX_LISTED else '')+'.')
    lines.append('Kontrol için ilgili fiziksel sayfayı PDF görüntüsünde açın. '
                 'Örneğin “12. sayfayı göster” halen 12. fiziksel sayfayı gösterir; '
                 'çıkarılan basılı numaraya göre sessizce değiştirilmez.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    sources=(tuple(p.physical for p in hits[:_MAX_LISTED]) if mode in ('printed','label')
             else tuple(sorted(overview_sources)[:_MAX_LISTED]))
    return title+'\n\n'.join(lines),sources
