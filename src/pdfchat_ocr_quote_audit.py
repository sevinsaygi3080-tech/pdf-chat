"""Local, literal quote lookup on selected OCR pages and PDF text layers.

Matches are candidates, not semantic, attribution, OCR, or visual validation.
The two sources remain separate and no content is modified or sent.
"""
from __future__ import annotations
from dataclasses import dataclass
from array import array
import unicodedata
from pdfchat_ocr_index import read_cached_pages, identify_pdf
from pdfchat_ocr_index_compare import _guard_loaded_identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

MAX_PAGES=3
MAX_NATIVE_CHARS=100_000
MAX_QUOTE_CHARS=500
MAX_EXAMPLES=3
CONTEXT=65

@dataclass(frozen=True)
class Match:
    start:int
    end:int
    excerpt:str

@dataclass(frozen=True)
class Search:
    exact_count:int
    flexible_count:int
    exact:tuple[Match,...]
    flexible:tuple[Match,...]
    scanned:int
    truncated:bool

@dataclass(frozen=True)
class PageAudit:
    page:int
    ocr_status:str
    ocr:Search|None
    native:Search|None
    native_error:bool

@dataclass(frozen=True)
class Audit:
    first:int
    last:int
    total:int
    engine_state:str
    pages:tuple[PageAudit,...]
    identity_known:bool=True


def _valid_quote(quote):
    return (isinstance(quote,str) and 1<=len(quote)<=MAX_QUOTE_CHARS and bool(quote.strip()) and
            not any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in quote))


def _normalize(text,cancelled=lambda:False):
    """Collapse every Unicode whitespace run to one ASCII space with exact offsets."""
    chars=[];starts=array('I');ends=array('I');i=0
    while i<len(text):
        if i%4096==0 and cancelled():raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        begin=i
        if text[i].isspace():
            i+=1
            while i<len(text) and text[i].isspace():i+=1
            chars.append(' ')
        else:
            chars.append(text[i]);i+=1
        starts.append(begin);ends.append(i)
    return ''.join(chars),starts,ends


def _find(text,needle,starts=None,ends=None,cancelled=lambda:False):
    pos=0;count=0;hits=[]
    while True:
        if count%4096==0 and cancelled():raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        at=text.find(needle,pos)
        if at<0:break
        begin=at if starts is None else starts[at]
        end=at+len(needle) if ends is None else ends[at+len(needle)-1]
        count+=1
        if len(hits)<MAX_EXAMPLES:hits.append((begin,end))
        pos=at+1  # count overlapping occurrences, unlike non-overlapping str.count
    return count,hits


def _search(text,quote,truncated=False,cancelled=lambda:False):
    exact_count,exact=_find(text,quote,cancelled=cancelled)
    normalized,starts,ends=_normalize(text,cancelled)
    needle,_,_=_normalize(quote,cancelled)
    flexible_count,flexible=_find(normalized,needle,starts,ends,cancelled)
    def examples(hits):
        return tuple(Match(a,b,('…' if a>CONTEXT else '')+text[max(0,a-CONTEXT):min(len(text),b+CONTEXT)]+('…' if b+CONTEXT<len(text) else '')) for a,b in hits)
    return Search(exact_count,flexible_count,examples(exact),examples(flexible),len(text),bool(truncated))


def audit(path,pages,data_dir,first,last,quote,*,cancelled=lambda:False,progress=lambda _:None,
          loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if not _valid_quote(quote):return None,'Alıntı tek satırda 1–500 karakter olmalıdır.'
    if first<1 or last<first or last>len(pages):return None,f'Geçersiz fiziksel sayfa aralığı; belge {len(pages)} sayfa.'
    if last-first+1>MAX_PAGES:return None,'En fazla 3 ardışık fiziksel sayfa denetlenebilir.'
    if cancelled():return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
    try:_guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
    except (ValueError,RuntimeError) as exc:return None,str(exc)
    selected,error=read_cached_pages(path,pages,data_dir,first,last,cancelled=cancelled,progress=progress)
    if error:return None,error
    try:
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,selected)
        import fitz
        result=[]
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass or len(doc)!=len(pages):
                raise ValueError('PDF veya sayfa sınırları doğrulanamadı.')
            for row in selected.pages:
                if cancelled():raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
                progress(f'Alıntı denetimi: fiziksel sayfa {row.page}/{len(pages)}')
                ocr=_search(row.text,quote,row.truncated,cancelled) if row.status=='ok' else None
                try:
                    full=doc[row.page-1].get_text('text')
                    if not isinstance(full,str):raise ValueError('Geçersiz PDF metni')
                    native=_search(full[:MAX_NATIVE_CHARS],quote,len(full)>MAX_NATIVE_CHARS,cancelled)
                    native_error=False
                except InterruptedError:
                    raise
                except (OSError,ValueError,RuntimeError):
                    native=None;native_error=True
                result.append(PageAudit(row.page,row.status,ocr,native,native_error))
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        progress('PDF kimliği yeniden kontrol ediliyor')
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=selected.pdf_hash or current.stat!=selected.pdf_stat:
            raise RuntimeError('PDF işlem sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        return Audit(first,last,len(pages),selected.signature_state,tuple(result),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError) as exc:return None,'Alıntı denetimi tamamlanamadı: '+str(exc)[:220]


def _display(text):
    def visible(c):
        if c!='\n' and unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp'):
            return f'[U+{ord(c):04X}]'
        return c
    return '\n'.join('│ '+line for line in ''.join(visible(c) for c in text).split('\n'))


def _source(label,search):
    out=[f'{label}: {search.scanned} karakter tarandı'+(' [yalnız kayıtlı/ilk bölüm; kapsam eksik]' if search.truncated else '')+
         f'; birebir {search.exact_count}, boşluk esnek {search.flexible_count} eşleşme.']
    # Exact examples are more faithful; show flexible examples only if no exact
    # hit exists. Counts for the two methods are reported independently.
    hits=search.exact if search.exact else search.flexible
    kind='birebir' if search.exact else 'yalnız boşluk esnek'
    for h in hits:
        out.append(f'{kind} aday, kaynak karakter aralığı {h.start}–{h.end} (sıfır tabanlı, son hariç):\n\n```\n{_display(h.excerpt)}\n```')
    if (search.exact_count if search.exact else search.flexible_count)>MAX_EXAMPLES:
        out.append(f'Yalnız ilk {MAX_EXAMPLES} aday gösterildi.')
    return '\n\n'.join(out)


def format_result(result,error):
    if error:return 'Yerel alıntı denetimi yapılamadı: '+error+' Yeni OCR ve çevrimiçi istek yapılmadı.',()
    lines=['**Seçili sayfalarda yerel alıntı denetimi — 0 API çağrısı**',
           f'Fiziksel sayfa {result.first}–{result.last}; toplam {result.total}. Motor: {result.engine_state}. '
           'Kayıtlı OCR ve PDF metin katmanı ayrı incelendi; yeni OCR veya çevrimiçi istek yapılmadı.',
           'Birebir alt dize araması büyük/küçük harf ve noktalama dahil karakterleri aynen arar; sözcük içini de eşleştirebilir. '
           'Boşluk esnek arama yalnız ardışık Unicode boşluklarını tek boşluğa indirger; satır sonları dahildir, '
           'birebir eşleşmeler de bu sayımda yer alabilir. Çakışan eşleşmeler sayılır; sayfalar birleştirilmez.',
           'Bu bir doğruluk, alıntı atfı, bağlam veya tablo ilişkisi doğrulaması değildir. '
           'OCR ve PDF metin katmanı hatalı olabilir. Eksik kayıt/ilk 100.000 karakter dışı veya başka sayfalarda yokluk sonucuna varılmaz; PDF görselini kontrol edin. '
           'Aday alıntılar sohbet geçmişine kaydedilebilir ve sonraki normal isteğe eklenebilir. '
           'Satır başındaki │ gösterim önekidir; kontrol/biçim karakterleri [U+…] olarak görünür.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=[]
    for p in result.pages:
        lines.append(f'**Fiziksel sayfa {p.page}**')
        if p.ocr:
            lines.append(_source('Kayıtlı OCR',p.ocr))
        else:
            label={'pending':'henüz işlenmemiş','empty':'OCR metin üretmemiş','failed':'OCR hatalı/atlanan'}.get(p.ocr_status,'bilinmeyen durum')
            lines.append('Kayıtlı OCR: '+label+'; arama yapılmadı, yokluk çıkarılamaz.')
        if p.native is None:lines.append('PDF metin katmanı okunamadı; arama yapılmadı, yokluk çıkarılamaz.')
        elif p.native.scanned==0:lines.append('PDF metin katmanı boş; arama yapılmadı, görselde yokluk çıkarılamaz.')
        else:lines.append(_source('PDF metin katmanı',p.native))
        if (p.ocr and p.ocr.flexible_count) or (p.native and p.native.flexible_count):sources.append(p.page)
    return '\n\n'.join(lines),tuple(sources)
