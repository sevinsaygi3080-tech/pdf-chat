"""Document-wide, read-only triage of saved OCR vs native PDF text.

No numbers, text or invented corrections are stored or sent to an API. Page
statistics are not OCR accuracy estimates or evidence of table relationships.
"""
from __future__ import annotations
from dataclasses import dataclass
import fcntl
import os
import sqlite3
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index import identify_pdf, _find_cache, _folder, _locked, _open_read, _counts
from pdfchat_ocr_index_compare import _numbers, _characters, MAX_NATIVE_CHARS, _guard_loaded_identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

MAX_TOTAL_NATIVE_CHARS=20_000_000
MAX_SHOWN=30

@dataclass(frozen=True)
class PageAudit:
    page:int
    native_extra:int
    ocr_extra:int
    native_pua:int
    ocr_pua:int
    native_replacement:int
    ocr_replacement:int
    native_cut:bool
    ocr_cut:bool
    ignored_numbers:int

@dataclass(frozen=True)
class AuditResult:
    total:int
    indexed:int
    empty:int
    failed:int
    pending:int
    indexed_truncated:int
    compared:int
    native_empty:tuple[int,...]
    extraction_errors:tuple[int,...]
    limit_skipped:tuple[int,...]
    native_cut:int
    ocr_cut:int
    ignored_numbers:int
    chars:int
    signature_state:str
    differences:tuple[PageAudit,...]
    unusual:tuple[PageAudit,...]
    identity_known:bool=True


def audit(path,pages,data_dir,*,cancelled=lambda:False,progress=lambda _:None,
          loaded_pdf_sha256=None,snapshot_current=lambda:True):
    lock=con=None
    try:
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
        indexed,empty,failed,pending,indexed_truncated=_counts(con,len(pages))
        import fitz
        differences=[];unusual=[];native_empty=[];extraction_errors=[];limit_skipped=[]
        compared=native_cut=ocr_cut=ignored_numbers=used=0
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or len(doc)!=len(pages):
                raise ValueError('PDF sayfa sınırları doğrulanamadı.')
            cursor=con.execute("SELECT page,text,truncated FROM pages WHERE status='ok' ORDER BY page")
            for number,text,cut in cursor:
                if cancelled():raise InterruptedError('Denetim durduruldu; kısmi rapor gösterilmedi.')
                if _stat(path)!=ident.stat:raise RuntimeError('PDF denetim sırasında değişti; sonuçlar reddedildi.')
                if not isinstance(text,str) or not text.strip():raise ValueError('OCR dizininde geçersiz sayfa metni var.')
                progress(f'OCR dizin denetimi: fiziksel sayfa {number}/{len(pages)}')
                if used>=MAX_TOTAL_NATIVE_CHARS:
                    limit_skipped.append(number);continue
                try:
                    raw=doc[number-1].get_text('text',sort=False)
                    if not isinstance(raw,str):raise ValueError('Geçersiz metin')
                except MemoryError:
                    raise
                except Exception:
                    if cancelled():raise InterruptedError('Denetim durduruldu; kısmi rapor gösterilmedi.') from None
                    if _stat(path)!=ident.stat:raise RuntimeError('PDF denetim sırasında değişti; sonuçlar reddedildi.') from None
                    extraction_errors.append(number);continue
                if cancelled():raise InterruptedError('Denetim durduruldu; kısmi rapor gösterilmedi.')
                native=raw[:MAX_NATIVE_CHARS];is_cut=len(raw)>MAX_NATIVE_CHARS
                if not native.strip():native_empty.append(number);continue
                if used+len(native)>MAX_TOTAL_NATIVE_CHARS:
                    limit_skipped.append(number);continue
                used+=len(native);native_cut+=int(is_cut);ocr_cut+=int(cut)
                left,li=_numbers(native);right,ri=_numbers(text)
                lp,lr=_characters(native);rp,rr=_characters(text)
                page=PageAudit(number,sum((left-right).values()),sum((right-left).values()),
                               lp,rp,lr,rr,is_cut,bool(cut),li+ri)
                compared+=1;ignored_numbers+=li+ri
                if page.native_extra or page.ocr_extra:differences.append(page)
                if lp or rp or lr or rr:unusual.append(page)
        if cancelled():raise InterruptedError('Denetim durduruldu; kısmi rapor gösterilmedi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF denetim sırasında değişti; sonuçlar reddedildi.')
        progress('PDF kimliği son kez doğrulanıyor')
        final=identify_pdf(path,len(pages),cancelled)
        if final.pdf_hash!=ident.pdf_hash or final.stat!=ident.stat:
            raise RuntimeError('PDF denetim sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,final)
        if cancelled():raise InterruptedError('Denetim durduruldu; kısmi rapor gösterilmedi.')
        return AuditResult(len(pages),indexed,empty,failed,pending,indexed_truncated,compared,
                           tuple(native_empty),tuple(extraction_errors),tuple(limit_skipped),native_cut,
                           ocr_cut,ignored_numbers,used,state,tuple(differences),tuple(unusual),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:return None,'OCR dizin denetimi yapılamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def _page_list(values):
    result=', '.join(map(str,values[:MAX_SHOWN]))
    return result+(f' ve {len(values)-MAX_SHOWN} sayfa daha' if len(values)>MAX_SHOWN else '')


def format_result(result,error):
    if error:return 'Yerel OCR dizin denetimi tamamlanamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    lines=['**Belge genelinde OCR dizin denetimi — 0 API çağrısı**',
           f'Fiziksel sayfa {result.total}; kayıtlı OCR metni {result.indexed}; OCR metni üretmeyen {result.empty}; '
           f'OCR hatalı/atlanan {result.failed}; dizinde henüz işlenmemiş {result.pending}; '
           f'dizinde kısaltılmış {result.indexed_truncated}. Motor: {result.signature_state}.',
           f'İki metni karşılaştırılan {result.compared} sayfa; PDF metninin taranan kısmı boş {len(result.native_empty)}; '
           f'PDF metin çıkarma hatası {len(result.extraction_errors)}; toplam karakter sınırı nedeniyle atlanan {len(result.limit_skipped)}. '
           f'Karşılaştırılanlarda PDF metni kısaltılmış {result.native_cut}; OCR metni kısaltılmış {result.ocr_cut}; '
           f'64 karakterden uzun sayı dizgisi atlanan geçiş {result.ignored_numbers}.',
           f'Karşılaştırılan PDF metni {result.chars} karakter; PDF sayfa başına sınır {MAX_NATIVE_CHARS}, '
           f'toplam sınır {MAX_TOTAL_NATIVE_CHARS} karakterdir.',
           'Kaydedilmiş OCR ile bu PDF dosyasından yeniden çıkarılan PyMuPDF metin katmanı karşılaştırılır; '
           'bu katman uygulamada yüklü metinden farklı olabilir. Yeni OCR veya çevrimiçi istek yapılmaz.',
           'Sayı farkları yalnız aynı sayfadaki sayı dizgilerinin sıklık farkıdır; sayfa numarası, tarihler, dipnotlar ve '
           'grafikler fark yaratabilir. İşaret, birim, bilimsel gösterim, sıra veya tablo hücre ilişkileri doğrulanmaz. '
           'PUA geçerli glif/simge olabilir. Fark hata kanıtı, fark yokluğu doğruluk veya eksiksizlik kanıtı değildir.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=[]
    for label,values in [('PDF metninin taranan kısmı boş',result.native_empty),('PDF metni okunamayan',result.extraction_errors),
                         ('karakter sınırı nedeniyle atlanan',result.limit_skipped)]:
        if values:
            lines.append(f'**{label} fiziksel sayfalar:** {_page_list(values)}.')
            sources.extend(values[:MAX_SHOWN])
    lines.append(f'**Sayı dizgisi sıklığı farkı olan sayfalar:** {len(result.differences)}; ilk {MAX_SHOWN} fiziksel sırada:')
    if not result.differences:lines.append('Karşılaştırılan sayfalarda böyle bir fark sayılmadı; bu doğruluk kanıtı değildir.')
    for p in result.differences[:MAX_SHOWN]:
        sources.append(p.page)
        lines.append(f'- Fiziksel sayfa {p.page}: PDF tarafında {p.native_extra}, OCR tarafında {p.ocr_extra} fazla dizgi geçişi.'+
                     (' [Kısaltılmış metin; karşılaştırma eksik.]' if p.native_cut or p.ocr_cut else ''))
    lines.append(f'**PUA veya U+FFFD bulunan karşılaştırılmış sayfalar:** {len(result.unusual)}; ilk {MAX_SHOWN} fiziksel sırada:')
    if not result.unusual:lines.append('Karşılaştırılan sayfalarda bu karakterler sayılmadı; bu doğruluk kanıtı değildir.')
    for p in result.unusual[:MAX_SHOWN]:
        sources.append(p.page)
        lines.append(f'- Fiziksel sayfa {p.page}: PUA PDF/OCR {p.native_pua}/{p.ocr_pua}; U+FFFD PDF/OCR {p.native_replacement}/{p.ocr_replacement}.'+
                     (' [Kısaltılmış metin; karşılaştırma eksik.]' if p.native_cut or p.ocr_cut else ''))
    lines.append('**Kapsam ve gizlilik:** Sadece kayıtlı ve karşılaştırılabilir OCR sayfaları kullanıldı; eksik/kısaltılmış sayfalar sonucu sınırlar. '
                 'Her listede ilk 30 sayfa gösterilir. Kaynak metin veya sayı değerleri bu rapora yazılmaz; sayfa istatistikleri sohbet geçmişinde saklanabilir. '
                 'Ayrıntı için “OCR dizin karşılaştır: 22” yazın. PDF, yüklü metin, BM25/FastEmbed ve normal soru-cevap bağlamı değiştirilmedi.')
    return '\n\n'.join(lines),tuple(sorted(set(sources)))
