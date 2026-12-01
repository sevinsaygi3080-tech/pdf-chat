"""Explicit, atomic reset of empty/failed cached OCR pages in a small range.

Successful OCR records and pages outside the range are never deleted.  No OCR
or online request is run.  This operates on an existing validated cache only.
"""
from dataclasses import dataclass
import fcntl
import os
import sqlite3
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index import (identify_pdf,_hash_file,_folder,_find_cache,_locked,
                               _open_read,_open_write,_guard_reset_identity)

MAX_RANGE_PAGES=50

@dataclass(frozen=True)
class ResetResult:
    first:int
    last:int
    empty:tuple[int,...]
    failed:tuple[int,...]
    retained_ok:tuple[int,...]
    already_pending:tuple[int,...]
    signature_state:str
    identity_known:bool=True


def reset_range(path,pages,data_dir,first,last,*,cancelled=lambda:False,progress=lambda _:None,
                loaded_pdf_sha256=None,snapshot_current=lambda:True,require_loaded_identity=False):
    total=len(pages)
    if not isinstance(first,int) or not isinstance(last,int) or first<1 or last<first or last>total:
        return None,f'Geçersiz fiziksel sayfa aralığı; belge {total} sayfa.'
    if last-first+1>MAX_RANGE_PAGES:
        return None,f'Tek işlemde en fazla {MAX_RANGE_PAGES} fiziksel sayfa seçilebilir.'
    lock=con=None;committing=False
    try:
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,require_loaded_identity=require_loaded_identity)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        ident=identify_pdf(path,total,cancelled)
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash)
        cache,state=_find_cache(data_dir,ident)
        if not cache:return None,state
        reader,meta=_open_read(cache,ident.pdf_hash,total);reader.close()
        if not isinstance(meta.get('version'),str):raise ValueError('OCR motoru üstverisi eksik; kayıtlar sıfırlanmadı.')
        con=_open_write(cache,ident.pdf_hash,meta['engine'],total,meta['version'])
        con.execute('BEGIN IMMEDIATE')
        by_status={'ok':[],'empty':[],'failed':[]};seen=set()
        for number,status,text in con.execute('SELECT page,status,text FROM pages WHERE page BETWEEN ? AND ? ORDER BY page',(first,last)):
            if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
            if not isinstance(text,str) or (status=='ok' and not text.strip()):
                raise ValueError('OCR dizininde geçersiz sayfa metni var; kayıtlar sıfırlanmadı.')
            by_status[status].append(number);seen.add(number)
        pending=tuple(n for n in range(first,last+1) if n not in seen)
        if _stat(path)!=ident.stat:raise RuntimeError('PDF işlem sırasında değişti; kayıtlar sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        progress('Seçili boş/hatalı kayıtlar işlem içinde hazırlanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        cur=con.execute("DELETE FROM pages WHERE page BETWEEN ? AND ? AND status IN ('empty','failed')",(first,last))
        if cur.rowcount!=len(by_status['empty'])+len(by_status['failed']):
            raise RuntimeError('OCR kayıtları uyuşmadı; işlem geri alındı.')
        progress('Değişiklik kaydedilmeden önce PDF kimliği yeniden doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        if _stat(path)!=ident.stat or _hash_file(path,cancelled)!=ident.pdf_hash or _stat(path)!=ident.stat:
            raise RuntimeError('PDF işlem sırasında değişti; kayıtlar sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        committing=True
        con.commit()  # after this point cancellation cannot undo a committed reset
        return ResetResult(first,last,tuple(by_status['empty']),tuple(by_status['failed']),
                           tuple(by_status['ok']),pending,state,loaded_pdf_sha256 is not None),''
    except InterruptedError:
        if con is not None:
            try:con.rollback()
            except sqlite3.Error:return None,'Durdurma sonrası işlem sonucu doğrulanamadı; OCR dizin haritasını kontrol edin.'
        return None,'İşlem durduruldu; hiçbir kayıt sıfırlanmadı.'
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        if con is not None:
            try:con.rollback()
            except sqlite3.Error:return None,'Geri alma tamamlanamadı; işlem sonucu doğrulanamadı, OCR dizin haritasını kontrol edin.'
        if committing:return None,'Kayıt işlemi tamamlanamadı; sonuç doğrulanamadı, OCR dizin haritasını kontrol edin.'
        return None,'Seçili OCR hataları sıfırlanamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def format_result(result,error):
    if error:return 'Seçili OCR sıfırlama işlemi tamamlanamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    def ids(values):return ', '.join(map(str,values)) if values else 'yok'
    lines=['**Seçili OCR hata kayıtlarını sıfırlama — 0 API çağrısı**',
           f'Fiziksel {result.first}–{result.last}. Sıfırlanan boş: {len(result.empty)} ({ids(result.empty)}); '
           f'hatalı/atlanan: {len(result.failed)} ({ids(result.failed)}).',
           f'Metni kayıtlı olarak işaretlenmiş ve korunan: {len(result.retained_ok)} ({ids(result.retained_ok)}); '
           f'zaten işlenmemiş: {len(result.already_pending)} ({ids(result.already_pending)}). '
           'Aralık dışındaki kayıtlar ve PDF değiştirilmedi.',
           f'Motor: {result.signature_state}. Seçili boş/hatalı kayıt ve hata ayrıntıları silinerek sayfalar işlenmemiş duruma getirildi. '
           'Yeni OCR veya çevrimiçi istek yapılmadı. “OCR dizin haritası” ile durumu kontrol edin.',
           'Yeniden OCR otomatik başlamaz. “OCR dizini oluştur” tüm belgeyi sırayla sürdürür; '
           'seçim dışındaki diğer işlenmemiş sayfaları da işleyebilir. Metin kayıtlı olması OCR doğruluğunu kanıtlamaz.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı.')
    return '\n\n'.join(lines),()
