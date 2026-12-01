"""Read-only physical page coverage map for an existing OCR index.

No OCR excerpts, errors, page contents or PDF text are returned.  The snapshot
is protected by the shared index lock, checked against PDF and engine identity,
and discarded entirely on cancellation or detected mutation.
"""
from dataclasses import dataclass
import fcntl
import os
import sqlite3
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index import identify_pdf, _hash_file, _find_cache, _locked, _open_read, _folder, _guard_loaded_identity, _LoadedIdentityError

MAX_RANGE_PAGES = 50
MAX_DISPLAY_RANGES = 30

@dataclass(frozen=True)
class CoverageMap:
    pdf_hash:str
    pdf_stat:tuple
    total:int
    first:int
    last:int
    statuses:tuple[str,...]
    truncated:tuple[int,...]
    signature_state:str
    selected_range:bool
    identity_known:bool = True


def coverage(path,pages,data_dir,first=None,last=None,*,cancelled=lambda:False,progress=lambda _:None,
             loaded_pdf_sha256=None,snapshot_current=lambda:True,propagate_identity_errors=False):
    """Snapshot statuses for the whole document or a bounded physical range."""
    total=len(pages);selected=first is not None or last is not None
    if selected:
        if not isinstance(first,int) or not isinstance(last,int) or first<1 or last<first or last>total:
            return None,f'Geçersiz fiziksel sayfa aralığı; belge {total} sayfa.'
        if last-first+1>MAX_RANGE_PAGES:return None,f'Aralık görünümü en fazla {MAX_RANGE_PAGES} fiziksel sayfa içerebilir.'
    else:first,last=1,total
    lock=con=None
    try:
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,total,cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        cache,state=_find_cache(data_dir,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if not cache:return None,state
        con,_=_open_read(cache,ident.pdf_hash,total);con.execute('BEGIN')
        records={};truncated=[]
        for i,(number,status,text,cut) in enumerate(con.execute(
            'SELECT page,status,text,truncated FROM pages WHERE page BETWEEN ? AND ? ORDER BY page',(first,last))):
            if i%50==0:
                if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                if _stat(path)!=ident.stat:raise RuntimeError('PDF harita hazırlanırken değişti; sonuç reddedildi.')
                progress(f'OCR dizin kayıtları taranıyor: fiziksel sayfa {number}/{total}')
            if not isinstance(text,str) or (status=='ok' and not text.strip()):
                raise ValueError('OCR dizininde geçersiz sayfa metni var; harita oluşturulmadı.')
            records[number]=status
            if status=='ok' and cut:truncated.append(number)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        statuses=tuple(records.get(number,'pending') for number in range(first,last+1))
        progress('PDF kimliği yeniden doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat(path)!=ident.stat or _hash_file(path,cancelled)!=ident.pdf_hash or _stat(path)!=ident.stat:
            raise RuntimeError('PDF harita hazırlanırken değişti; sonuç reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi harita gösterilmedi.')
        return CoverageMap(ident.pdf_hash,ident.stat,total,first,last,statuses,tuple(truncated),state,selected,loaded_pdf_sha256 is not None),''
    except InterruptedError:
        return None,'İşlem durduruldu; kısmi harita gösterilmedi.'
    except _LoadedIdentityError as exc:
        if propagate_identity_errors:raise
        return None,'OCR dizin haritası hazırlanamadı: '+str(exc)[:220]
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'OCR dizin haritası hazırlanamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def _ranges(numbers):
    result=[]
    for n in numbers:
        if result and result[-1][1]+1==n:result[-1]=(result[-1][0],n)
        else:result.append((n,n))
    return result


def _render_ranges(numbers):
    ranges=_ranges(numbers);visible=ranges[:MAX_DISPLAY_RANGES]
    s=', '.join(str(a) if a==b else f'{a}–{b}' for a,b in visible) or 'yok'
    if len(ranges)>len(visible):
        omitted=ranges[len(visible):]
        s+=f' … ({len(omitted)} aralıkta {sum(b-a+1 for a,b in omitted)} sayfa gösterilmedi)'
    return s


def format_result(result,error):
    if error:return 'OCR dizin haritası oluşturulamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    ids={status:[] for status in ('ok','empty','failed','pending')}
    for number,status in enumerate(result.statuses,result.first):ids[status].append(number)
    scope=(f'Fiziksel {result.first}–{result.last}; kapsamda {len(result.statuses)} / belgede {result.total} sayfa.'
           if result.selected_range else f'Belgenin tüm {result.total} fiziksel sayfası kapsandı.')
    labels=[('ok','OCR metni kayıtlı'),('empty','OCR metin üretmemiş'),('failed','OCR hatalı/atlanan'),('pending','Dizinde henüz işlenmemiş')]
    lines=['**Kayıtlı OCR sayfa haritası — 0 API çağrısı**',scope]
    for key,label in labels:lines.append(f'**{label}: {len(ids[key])}** — {_render_ranges(ids[key])}')
    lines.append(f'**Önceden kısaltılmış OCR kaydı: {len(result.truncated)}** — {_render_ranges(result.truncated)} (metni kayıtlı sayfaların alt kümesi; tekrar sayılmaz).')
    lines.append('Her listede en fazla 30 ardışık aralık gösterilir; gösterilmeyen aralık ve sayfa sayısı varsa belirtilir. '
                 'Ayrıntı için “OCR dizin haritası: 1-50” gibi en fazla 50 sayfalık aralık kullanın. '
                 'Sayılar basılı sayfa veya PDF etiketi değil, fiziksel sayfa sırasıdır.')
    lines.append(f'Motor: {result.signature_state}. Yeni OCR veya çevrimiçi istek yapılmadı; PDF ve OCR dizini değiştirilmedi. '
                 'Kayıtlı metin bulunması, OCR doğruluğunu veya eksiksizliğini kanıtlamaz. '
                 'Bu sayfa durumları sohbet geçmişine kaydedilebilir ve daha sonraki çevrimiçi isteklere dahil edilebilir.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return '\n\n'.join(lines),()
