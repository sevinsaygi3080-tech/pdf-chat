"""Offline, document-wide, bounded literal quote search in the PDF text layer.

No OCR, local index, external models, network, or document modifications.
Page extraction happens in physical order and incomplete coverage is explicit.
"""
from __future__ import annotations
from dataclasses import dataclass
from pdfchat_ocr_index import identify_pdf
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index_compare import _guard_loaded_identity
from pdfchat_ocr_quote_audit import _valid_quote, _search, _display, Match
from pdfchat_ocr_quote_search import _page_ranges

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

MAX_SHOWN_PAGES=20
MAX_PAGE_CHARS=100_000
MAX_TOTAL_CHARS=20_000_000

@dataclass(frozen=True)
class QuotePage:
    page:int
    exact_count:int
    flexible_count:int
    truncated:bool
    match:Match
    match_kind:str

@dataclass(frozen=True)
class QuoteSearch:
    pdf_hash:str
    pdf_stat:tuple
    total:int
    scanned_pages:int
    scanned_chars:int
    empty_pages:tuple[int,...]
    error_pages:tuple[int,...]
    truncated_pages:tuple[int,...]
    skipped_pages:tuple[int,...]
    matching_pages:tuple[int,...]
    exact_pages:int
    exact_hits:int
    flexible_hits:int
    pages:tuple[QuotePage,...]
    identity_known:bool=True


def search(path,pages,quote,*,cancelled=lambda:False,progress=lambda _:None,
           loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if not _valid_quote(quote):return None,'Alıntı tek satırda 1–500 karakter olmalıdır.'
    try:
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve fiziksel sayfalar doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        import fitz
        scanned=used=exact_pages=exact_hits=flexible_hits=0
        empty=[];errors=[];truncated=[];skipped=[];matching=[];shown=[]
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass or len(doc)!=len(pages):
                raise ValueError('PDF veya sayfa sınırları doğrulanamadı.')
            for number in range(1,len(pages)+1):
                if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
                if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
                if used>=MAX_TOTAL_CHARS:
                    skipped.extend(range(number,len(pages)+1));break
                progress(f'PDF metninde alıntı araması: fiziksel sayfa {number}/{len(pages)}')
                if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
                try:
                    raw=doc[number-1].get_text('text',sort=False)
                    if not isinstance(raw,str):raise ValueError('PDF metin katmanı geçersiz')
                except (InterruptedError,MemoryError):raise
                except Exception:
                    if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.') from None
                    if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.') from None
                    errors.append(number);continue
                if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
                quota=min(MAX_PAGE_CHARS,MAX_TOTAL_CHARS-used)
                text=raw[:quota];cut=len(raw)>len(text);del raw
                used+=len(text);scanned+=1
                if cut:truncated.append(number)
                if not text.strip():empty.append(number)
                r=_search(text,quote,cut,cancelled)
                exact_hits+=r.exact_count;flexible_hits+=r.flexible_count
                if r.exact_count:exact_pages+=1
                if r.flexible_count:
                    matching.append(number)
                    if len(shown)<MAX_SHOWN_PAGES:
                        hit=r.exact[0] if r.exact else r.flexible[0]
                        shown.append(QuotePage(number,r.exact_count,r.flexible_count,cut,hit,
                                               'birebir' if r.exact else 'yalnız boşluk esnek'))
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        progress('PDF kimliği yeniden kontrol ediliyor')
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        return QuoteSearch(ident.pdf_hash,ident.stat,len(pages),scanned,used,tuple(empty),tuple(errors),tuple(truncated),tuple(skipped),
                           tuple(matching),exact_pages,exact_hits,flexible_hits,tuple(shown),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError) as exc:
        return None,'PDF metninde alıntı araması tamamlanamadı: '+str(exc)[:220]


def format_result(result,error):
    if error:return 'Yerel PDF alıntı araması yapılamadı: '+error+' OCR ve çevrimiçi istek yapılmadı.',()
    lines=['**Belge genelinde PDF metin katmanında alıntı araması — 0 API çağrısı**',
           f'Fiziksel sayfa {result.total}; metni okunup taranan {result.scanned_pages}; '
           f'taranan bölümü boş {len(result.empty_pages)}; metni okunamayan {len(result.error_pages)}; '
           f'kısaltılmış {len(result.truncated_pages)}; toplam karakter sınırında atlanan {len(result.skipped_pages)}. '
           f'Taranan karakter: {result.scanned_chars}. Sayfa başına en çok {MAX_PAGE_CHARS:,}, '
           f'toplam en çok {MAX_TOTAL_CHARS:,} karakter.'.replace(',','.'),
           f'Birebir eşleşen sayfa {result.exact_pages}, eşleşme {result.exact_hits}; '
           f'boşluk esnek eşleşen sayfa {len(result.matching_pages)}, eşleşme {result.flexible_hits}. '
           f'Taranabilen metinler fiziksel sayfa sırasıyla incelendi; ilk {MAX_SHOWN_PAGES} eşleşen sayfada birer örnek gösterilir.',
           'Birebir alt dize araması büyük/küçük harf ve noktalama duyarlıdır. Boşluk esnek arama yalnız '
           'ardışık Unicode boşluklarını (satır sonu dahil) tek boşluğa indirger; sözcük içini de eşleştirebilir. '
           'Çakışan eşleşmeler sayılır; sayfalar birleştirilmez ve iki sayım birbirinden bağımsızdır.',
           'PDF metin katmanı görünümden veya yüklü yapılandırılmış metinden farklı, hatalı ya da eksik olabilir. '
           'Eşleşme alıntı, atıf veya bağlam doğruluğu kanıtı değildir. Boş, okunamayan, kısaltılmış veya atlanan '
           'kısımlarda ve taranmış görsellerde yokluk çıkarılamaz; PDF görselini kontrol edin. '
           'OCR, OCR dizini ve çevrimiçi istek kullanılmadı. Sorgu ve adaylar sohbet geçmişine kaydedilebilir '
           've sonraki normal isteğe eklenebilir. Karakter aralığı sıfır tabanlı ve sonu hariçtir; '
           '“│ ” ve [U+…] yalnız gösterim işaretleridir.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    for label,values in [('Taranan bölümü boş fiziksel sayfalar',result.empty_pages),
                         ('Metni okunamayan fiziksel sayfalar',result.error_pages),
                         ('Kısaltılmış fiziksel sayfalar',result.truncated_pages),
                         ('Toplam sınır nedeniyle atlanan fiziksel sayfalar',result.skipped_pages)]:
        if values:lines.append(f'**{label}:** {_page_ranges(values)}.')
    if result.matching_pages:
        lines.append('**Boşluk esnek eşleşen tüm fiziksel sayfalar:** '+_page_ranges(result.matching_pages)+'.')
    else:lines.append('Taranan PDF metin katmanında eşleşme bulunmadı; bu, belgede yokluk kanıtı değildir.')
    for p in result.pages:
        h=p.match
        lines.append(f'**Fiziksel sayfa {p.page}:** birebir {p.exact_count}, boşluk esnek {p.flexible_count} eşleşme; '
                     f'gösterilen {p.match_kind} aday, PDF metin katmanı karakterleri {h.start}–{h.end}'+
                     (' [sayfa metni kısaltılmış]' if p.truncated else '')+'.\n\n```\n'+_display(h.excerpt)+'\n```')
    if len(result.matching_pages)>len(result.pages):
        lines.append(f'Örnek gösterilmeyen eşleşen sayfa: {len(result.matching_pages)-len(result.pages)}.')
    lines.append('Kayıtlı OCR üzerinde ayrıca “OCR dizininde alıntı ara: alıntı” veya seçili sayfalar için '
                 '“OCR alıntısını denetle: 22 | alıntı” kullanılabilir.')
    return '\n\n'.join(lines),tuple(p.page for p in result.pages)
