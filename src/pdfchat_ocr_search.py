"""Explicit, bounded search of OCR candidate text for up to three PDF pages.

No OCR text is cached, inserted into the indexes, or used as model context.
"""
from __future__ import annotations
from array import array
from dataclasses import dataclass
from pdfchat_ocr_compare import compare_page, _stat, _SPECIAL

MAX_PAGES=3
MAX_SEARCH_CHARS=100_000
MAX_SNIPPETS=5

@dataclass(frozen=True)
class PageSearch:
    page:int
    count:int
    snippets:tuple[str,...]
    truncated:bool

@dataclass(frozen=True)
class SearchResult:
    first:int
    last:int
    query:str
    pages:tuple[PageSearch,...]
    error_page:int|None
    error:str
    identity_known:bool=True


def _fold(s):return s.translate(str.maketrans({'I':'ı','İ':'i'})).casefold()


def _fold_with_offsets(s):
    pieces=[];offsets=array('I')
    for i,ch in enumerate(s):
        lower=_fold(ch);pieces.append(lower);offsets.extend([i]*len(lower))
    return ''.join(pieces),offsets


def _search_text(text,query,page):
    truncated=len(text)>MAX_SEARCH_CHARS
    text=text[:MAX_SEARCH_CHARS]
    folded,offsets=_fold_with_offsets(text)
    needle=_fold(query);position=0;count=0;snippets=[]
    while True:
        at=folded.find(needle,position)
        if at<0:break
        end=at+len(needle)
        first=offsets[at];last=offsets[end-1]+1
        # Case folding can expand a character (e.g. ß -> ss); a partial
        # expansion is not a literal match and must not be presented as one.
        if _fold(text[first:last])==needle:
            count+=1
            if len(snippets)<MAX_SNIPPETS:
                lo=max(0,first-85);hi=min(len(text),last+85)
                s=' '.join(text[lo:hi].split())
                s=_SPECIAL.sub(lambda m:'['+f'U+{ord(m.group()):04X}'+']',s)
                snippets.append(('…' if lo else '')+s+('…' if hi<len(text) else ''))
            position=end
        else:
            position=at+1
    return PageSearch(page,count,tuple(snippets),truncated)


def search_pages(path,pages,first,last,query,*,cancelled=lambda:False,progress=lambda _:None,
                 loaded_pdf_sha256=None,snapshot_current=lambda:True):
    from pdfchat_ocr_index import identify_pdf, _guard_loaded_identity
    if not query or len(query)>100 or any(ord(c)<32 or ord(c)==127 for c in query):
        return None,'Aranan ifade 1–100 karakterli, tek satırlı metin olmalıdır.'
    if first<1 or last<first or last>len(pages):
        return None,f'Geçersiz fiziksel sayfa aralığı; belge {len(pages)} sayfa.'
    if last-first+1>MAX_PAGES:
        return None,f'Tek komutta en fazla {MAX_PAGES} fiziksel sayfa OCR ile aranabilir.'
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği OCR araması öncesinde doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        rows=[];error_page=None;error=''
        for number in range(first,last+1):
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; bütün sonuçlar reddedildi. Belgeyi yeniden açın.')
            progress(f'OCR araması: fiziksel sayfa {number}/{len(pages)}')
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            result,error=compare_page(path,pages,number)
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat(path)!=ident.stat or ('işlem sırasında değişti' in error):
                raise RuntimeError('PDF arama sırasında değişti; bütün sonuçlar reddedildi. Belgeyi yeniden açın.')
            if error:
                error_page=number
                break  # Systemic OCR errors stop, but verified earlier pages remain a partial report.
            rows.append(_search_text(result.ocr,query,number))
        progress('PDF kimliği OCR aramasından sonra yeniden doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF arama sırasında değişti; bütün sonuçlar reddedildi. Belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError()
        return SearchResult(first,last,query,tuple(rows),error_page,error,loaded_pdf_sha256 is not None),''
    except InterruptedError:
        return None,'İşlem durduruldu; bütün OCR arama sonuçları reddedildi.'
    except (OSError,ValueError,RuntimeError) as exc:
        return None,str(exc)[:220]+' OCR arama sonuçları gösterilmedi.'


def format_search(result,error):
    if error:return 'Yerel OCR araması yapılamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    parts=[f'**Yerel OCR araması — fiziksel sayfa {result.first}–{result.last}; 0 API çağrısı**',
           f'Aranan ifade: {result.query}',
           'Yalnız seçilen sayfaların görseli OCR ile okundu; yeni OCR her komutta çalışır. '
           'Türkçe I/İ ayrımıyla büyük/küçük harf dönüşümü sonrası alt dize aramasıdır; '
           'Unicode casefold bazı harfleri birden çok harfe eşleyebilir. Sözcük kökü veya '
           'yaklaşık eşleşme aranmaz; satır sonları boşluk sayılmaz. '
           'OCR tahmindir; karakterleri veya sıralamayı değiştirebilir, atlayabilir ve yanlış eşleşme üretebilir. '
           'Sonucu PDF görselinde doğrulayın. PDF, yüklü metin, indeks ve API bağlamı değiştirilmedi.']
    sources=[]
    for row in result.pages:
        parts.append(f'Fiziksel sayfa {row.page}: OCR metninde {row.count} eşleşme'+
                     ('; yalnız ilk 100.000 OCR karakteri tarandı [eksik tarama].' if row.truncated else '.')+
                     (f' İlk {MAX_SNIPPETS} çevre örneği:' if row.count else ' Eşleşme olmaması ifadeyi sayfada olmadığı şeklinde kanıtlamaz.'))
        if row.snippets:
            sources.append(row.page)
            parts.append('\n'.join('│ '+s for s in row.snippets))
    if result.error_page is not None:
        parts.append(f'Fiziksel sayfa {result.error_page}: {result.error} '
                     f'Arama durduruldu; {result.error_page}–{result.last}. sayfalarda sonuç yok, kapsam eksiktir.')
    if not result.identity_known:
        parts.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return '\n\n'.join(parts),tuple(sources)
