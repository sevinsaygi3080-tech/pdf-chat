"""Bounded document-wide literal quote search over a saved OCR index.

No new OCR, PDF text-layer extraction, API calls or modifications occur. All
indexed text is scanned page-by-page in physical order in a read transaction;
partial OCR coverage and the result display cap are always reported.
"""
from __future__ import annotations
from dataclasses import dataclass
import fcntl
import os
import sqlite3
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index_compare import _guard_loaded_identity
from pdfchat_ocr_index import identify_pdf, _find_cache, _folder, _locked, _open_read, _counts
from pdfchat_ocr_quote_audit import _valid_quote, _search, _display, Match

MAX_SHOWN_PAGES=20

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
    indexed:int
    empty:int
    failed:int
    pending:int
    truncated:int
    matching_pages:int
    matched_pages:tuple[int,...]
    exact_pages:int
    exact_hits:int
    flexible_hits:int
    scanned_chars:int
    engine_state:str
    pages:tuple[QuotePage,...]
    identity_known:bool=True


def search(path,pages,data_dir,quote,*,cancelled=lambda:False,progress=lambda _:None,
           loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if not _valid_quote(quote):return None,'Alıntı tek satırda 1–500 karakter olmalıdır.'
    lock=con=None
    try:
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve kayıtlı OCR dizini doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        cache,state=_find_cache(data_dir,ident)
        if not cache:return None,state
        con,_=_open_read(cache,ident.pdf_hash,len(pages));con.execute('BEGIN')
        indexed,empty,failed,pending,truncated=_counts(con,len(pages))
        matching_pages=exact_pages=exact_hits=flexible_hits=scanned_chars=0
        shown=[];matched_pages=[]
        for page,text,cut in con.execute("SELECT page,text,truncated FROM pages WHERE status='ok' ORDER BY page"):
            if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
            if not isinstance(text,str) or not text.strip():raise ValueError('OCR dizininde geçersiz sayfa metni var.')
            progress(f'OCR alıntı araması: fiziksel sayfa {page}/{len(pages)}')
            r=_search(text,quote,bool(cut),cancelled)
            scanned_chars+=r.scanned;exact_hits+=r.exact_count;flexible_hits+=r.flexible_count
            if r.exact_count:exact_pages+=1
            if r.flexible_count:
                matching_pages+=1;matched_pages.append(page)
                if len(shown)<MAX_SHOWN_PAGES:
                    hit=r.exact[0] if r.exact else r.flexible[0]
                    shown.append(QuotePage(page,r.exact_count,r.flexible_count,bool(cut),hit,
                                           'birebir' if r.exact else 'yalnız boşluk esnek'))
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        progress('PDF kimliği yeniden kontrol ediliyor')
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        return QuoteSearch(ident.pdf_hash,ident.stat,len(pages),indexed,empty,failed,pending,truncated,matching_pages,tuple(matched_pages),exact_pages,
                           exact_hits,flexible_hits,scanned_chars,state,tuple(shown),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'OCR alıntı araması tamamlanamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def _page_ranges(pages):
    """Compress only consecutive physical numbers; never invent missing pages."""
    if not pages:return 'yok'
    runs=[];start=prev=pages[0]
    for number in pages[1:]:
        if number==prev+1:prev=number;continue
        runs.append(str(start) if start==prev else f'{start}–{prev}')
        start=prev=number
    runs.append(str(start) if start==prev else f'{start}–{prev}')
    return ', '.join(runs)


def format_result(result,error):
    if error:return 'Yerel OCR alıntı araması yapılamadı: '+error+' Yeni OCR ve çevrimiçi istek yapılmadı.',()
    lines=['**Belge genelinde kayıtlı OCR alıntı araması — 0 API çağrısı**',
           f'Fiziksel sayfa {result.total}; kayıtlı OCR metni {result.indexed}; boş {result.empty}; '
           f'hatalı/atlanan {result.failed}; henüz işlenmemiş {result.pending}; kısaltılmış kayıt {result.truncated}. '
           f'Taranan kayıtlı OCR karakteri: {result.scanned_chars}. Motor: {result.engine_state}.',
           f'Birebir eşleşen sayfa {result.exact_pages}, eşleşme {result.exact_hits}; '
           f'boşluk esnek eşleşen sayfa {result.matching_pages}, eşleşme {result.flexible_hits}. '
           f'Tüm kayıtlı metinler fiziksel sayfa sırasıyla tarandı; ilk {MAX_SHOWN_PAGES} eşleşen sayfa ve her sayfada bir aday gösterilir.',
           'Birebir alt dize araması büyük/küçük harf ve noktalama duyarlıdır. Boşluk esnek arama yalnız '
           'ardışık Unicode boşluklarını (satır sonu dahil) tek boşluğa indirger; sözcük içini de eşleştirebilir. '
           'Çakışan eşleşmeler sayılır; sayfalar birleştirilmez ve iki eşleşme sayımı birbirinden bağımsızdır.',
           'Eşleşme OCR, alıntı, atıf veya bağlam doğruluğu kanıtı değildir; PDF görselini kontrol edin. '
           'Boş, işlenmemiş, hatalı veya kısaltılmış sayfalarda yokluk çıkarılamaz. '
           'PDF metin katmanı bu aramada incelenmez; yeni OCR veya çevrimiçi istek yapılmadı. '
           'Sorgu ve adaylar sohbet geçmişine kaydedilebilir, sonraki normal isteğe eklenebilir. '
           'Karakter aralığı sıfır tabanlı ve sonu hariçtir; “│ ” ve [U+…] yalnız gösterim işaretleridir.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    if result.matched_pages:
        lines.append('**Boşluk esnek eşleşen tüm fiziksel sayfalar:** '+_page_ranges(result.matched_pages)+'.')
    else:
        lines.append('Taranan kayıtlı OCR metinlerinde eşleşme bulunmadı; bu, belgede yokluk kanıtı değildir.')
    for p in result.pages:
        h=p.match
        lines.append(f'**Fiziksel sayfa {p.page}:** birebir {p.exact_count}, boşluk esnek {p.flexible_count} eşleşme; '
                     f'gösterilen {p.match_kind} aday, kayıtlı OCR karakterleri {h.start}–{h.end}'+
                     (' [OCR kaydı kısaltılmış]' if p.truncated else '')+'.\n\n```\n'+_display(h.excerpt)+'\n```')
    if result.matching_pages>len(result.pages):
        lines.append(f'Gösterilmeyen eşleşen sayfa: {result.matching_pages-len(result.pages)}; '
                     'bu sayfaların dökümü sınırlama nedeniyle bu raporda yoktur.')
    lines.append('Adayı PDF metin katmanıyla da yerel karşılaştırmak için “OCR alıntısını denetle: 22 | alıntı” kullanın.')
    return '\n\n'.join(lines),tuple(p.page for p in result.pages)
