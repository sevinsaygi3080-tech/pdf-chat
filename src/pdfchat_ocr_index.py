"""Explicit offline, resumable OCR page cache and literal search.

Separate from the normal BM25/FastEmbed index. Explicit OCR question commands
may send selected cached text to the chosen provider. SQLite stores sensitive
OCR text under the application's user cache directory.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from pathlib import Path
import hashlib
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import fcntl
from urllib.parse import quote
from pdfchat_ocr_compare import _stat, DPI, MAX_PIXELS, MAX_EDGE, TIMEOUT
from pdfchat_ocr_filtre import sayfa_ocr_netlestir  # aday-86: filtreli-sayfa-OCR

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()
# aday-86: build_index'in sayfa-OCR'ı filtreli sürümden geçer. Ad-uyumluluğu
# bilinçli: tests/test_ocr_index.py setup_fake, ix.compare_page'i monkeypatch
# ederek sahte-sayfa-OCR takar — o-sözleşme bu-ad üzerinden korunur (fake'ler
# Comparison(.ocr) döndürür; NetlestirSonuc da .ocr yüzeyi verir).
compare_page = sayfa_ocr_netlestir
from pdfchat_ocr_search import _search_text

log = logging.getLogger("pdfchat")  # aday-66 (dr9-S1)

SCHEMA='ocr-index-v1'
MAX_PAGES=5000
MAX_PAGE_CHARS=100_000
MAX_TOTAL_CHARS=20_000_000
MAX_RESULTS=20

@dataclass(frozen=True)
class Identity:
    pdf_hash:str
    stat:tuple
    pages:int

@dataclass(frozen=True)
class RangePageState:
    page:int
    status:str
    truncated:bool
    preexisting:bool

@dataclass(frozen=True)
class RangeBuildInfo:
    first:int
    last:int
    attempts:int
    pages:tuple[RangePageState,...]

@dataclass(frozen=True)
class BuildResult:
    count:int
    empty:int
    failed:int
    pending:int
    truncated:int
    total:int
    state:str
    detail:str
    reused:int
    scope:RangeBuildInfo | None = None
    identity_known:bool = True
    supheli:int = 0  # aday-86c sarı bayrak: bu koşumda şüpheli alan toplamı

@dataclass(frozen=True)
class SearchResult:
    count:int
    empty:int
    failed:int
    pending:int
    truncated:int
    total:int
    matching_pages:int
    hits:int
    rows:tuple
    query:str
    signature_state:str
    identity_known:bool=True


def _hash_file(path,cancelled=lambda:False):
    before=_stat(path);h=hashlib.sha256()
    with open(path,'rb') as f:
        while True:
            if cancelled():raise InterruptedError('İşlem iptal edildi.')
            block=f.read(1024*1024)
            if not block:break
            h.update(block)
    if _stat(path)!=before:raise RuntimeError('Dosya hesaplama sırasında değişti.')
    return h.hexdigest()


class _LoadedIdentityError(ValueError, RuntimeError):
    """Identity failures must not be downgraded to unavailable OCR fallback."""


def _guard_loaded_identity(loaded_pdf_sha256, snapshot_current, identity=None):
    if loaded_pdf_sha256 is not None and (not isinstance(loaded_pdf_sha256,str) or
                                           not re.fullmatch(r'[0-9a-f]{64}',loaded_pdf_sha256)):
        raise _LoadedIdentityError('PDF yükleme kimliği geçersiz; belgeyi yeniden açın.')
    try:ok=bool(snapshot_current())
    except Exception:ok=False
    if not ok:raise _LoadedIdentityError('Yüklü PDF kaydı değişti; belgeyi yeniden açın.')
    if identity is not None and loaded_pdf_sha256 is not None and identity.pdf_hash!=loaded_pdf_sha256:
        raise _LoadedIdentityError('PDF yüklemeden sonra değişti; belgeyi yeniden açın.')



def _guard_reset_identity(loaded_pdf_sha256,snapshot_current,identity=None,require_loaded_identity=False):
    if require_loaded_identity and loaded_pdf_sha256 is None:
        raise ValueError('PDF yükleme kimliği bilinmiyor; belgeyi yeniden açın. Hiçbir kayıt sıfırlanmadı.')
    _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,identity)


def identify_pdf(path,expected,cancelled=lambda:False):
    if not path or not Path(path).is_file():raise ValueError('Etkin PDF dosyasına erişilemiyor.')
    if expected<=0 or expected>MAX_PAGES:raise ValueError('Fiziksel sayfa sayısı bilinmiyor veya 5.000 sayfa sınırını aşıyor.')
    import fitz
    before=_stat(path)
    with fitz.open(path) as doc:
        if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:raise ValueError('PDF açılamadı veya şifreli.')
        if len(doc)!=expected:raise ValueError('PDF ile yüklü metnin sayfa sayısı uyuşmuyor; belgeyi yeniden açın.')
    digest=_hash_file(path,cancelled)
    if _stat(path)!=before:raise RuntimeError('PDF tanımlama sırasında değişti; belgeyi yeniden açın.')
    return Identity(digest,before,expected)


def engine_signature():
    """Include binary, language files, renderer and configuration in cache key."""
    import fitz
    exe=shutil.which('tesseract')
    if not exe:raise ValueError('Tesseract bulunamadı; Türkçe ve İngilizce dil verileriyle kurun.')
    env=os.environ.copy();env['OMP_THREAD_LIMIT']='1'
    try:
        v=subprocess.run([exe,'--version'],capture_output=True,timeout=10,env=env,check=True)
        l=subprocess.run([exe,'--list-langs'],capture_output=True,timeout=10,env=env,check=True)
    except (OSError,subprocess.SubprocessError):raise ValueError('Tesseract sürümü veya dil listesi okunamadı.') from None
    version=(v.stdout+v.stderr).decode('utf-8','replace')[:4000]
    listing=(l.stdout+l.stderr).decode('utf-8','replace')
    m=re.search(r'List of available languages in\s+"([^"]+)"',listing)
    dirs=[Path(m.group(1))] if m else []
    if env.get('TESSDATA_PREFIX'):dirs.append(Path(env['TESSDATA_PREFIX']))
    data=next((p for p in dirs if (p/'tur.traineddata').is_file() and (p/'eng.traineddata').is_file()),None)
    if data is None:raise ValueError('Tesseract Türkçe ve İngilizce dil dosyaları bulunamadı.')
    try:
        binary=_hash_file(exe);tur=_hash_file(data/'tur.traineddata');eng=_hash_file(data/'eng.traineddata')
    except (OSError,RuntimeError):raise ValueError('OCR motoru veya dil verisi okunamadı/değişti.') from None
    components='|'.join((SCHEMA,version,binary,tur,eng,str(getattr(fitz,'VersionBind','?')),
                         str(DPI),str(MAX_PIXELS),str(MAX_EDGE),str(TIMEOUT),str(MAX_PAGE_CHARS),str(MAX_TOTAL_CHARS),'tur+eng|oem3|psm3',
                         'aday86-ocr-filtre-v1|min50|otomatik'))  # aday-86: filtre-portu önbelleği AYRI dosya (eski-saglam)
    return hashlib.sha256(components.encode('utf-8')).hexdigest(),version.splitlines()[0][:120]


def _folder(data_dir,create=False):
    if not data_dir:raise ValueError('Uygulama kullanıcı veri dizini bilinmiyor.')
    path=Path(data_dir)/'cache'/'ocr_indexes'
    if create:
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        try:os.chmod(path,0o700)
        except OSError as _exc:log.warning('OCR dizin izni 0700 uygulanamadı (%s): %s', path, _exc)  # aday-66 (dr9-S1)
    return path


def _db_path(data_dir,pdfhash,engine):return _folder(data_dir)/f'{pdfhash}-{engine}.sqlite3'


def _locked(data_dir,pdfhash,shared=False):
    """One lock per PDF prevents reads, builds and deletions from racing."""
    folder=_folder(data_dir,not shared)
    flags=(os.O_RDONLY if shared else os.O_CREAT|os.O_RDWR)|os.O_NOFOLLOW
    fd=os.open(folder/(pdfhash+'.lock'),flags,0o600)
    try:
        fcntl.flock(fd,(fcntl.LOCK_SH if shared else fcntl.LOCK_EX)|fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd);raise ValueError('Bu PDF için başka bir OCR dizin işlemi çalışıyor.') from None
    except OSError:
        os.close(fd);raise
    return fd


def _open_write(path,pdfhash,engine,pages,version):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);os.close(fd)
    try:os.chmod(path,0o600)
    except OSError as _exc:log.warning('OCR dosya izni 0600 uygulanamadı (%s): %s', path, _exc)  # aday-66 (dr9-S1)
    con=sqlite3.connect(path,timeout=5)
    try:
        con.execute('PRAGMA journal_mode=DELETE');con.execute('PRAGMA secure_delete=ON')
        con.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS pages (page INTEGER PRIMARY KEY, status TEXT NOT NULL, text TEXT NOT NULL, truncated INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT "")')
        expected={'schema':SCHEMA,'pdf_hash':pdfhash,'engine':engine,'pages':str(pages),'version':version}
        existing=dict(con.execute('SELECT key,value FROM meta'))
        if existing and any(existing.get(k)!=v for k,v in expected.items()):
            raise ValueError('OCR dizini üstverisi uyuşmuyor; dizini silip yeniden oluşturun.')
        if not existing:
            con.executemany('INSERT INTO meta VALUES (?,?)',expected.items());con.commit()
        _validate_rows(con,pages)
        return con
    except Exception:
        con.close();raise


def _validate_rows(con,pages):
    bad=con.execute("SELECT COUNT(*) FROM pages WHERE page<1 OR page>? OR status NOT IN ('ok','empty','failed') OR truncated NOT IN (0,1) OR LENGTH(text)>? OR INSTR(text,CHAR(0))>0 OR (status!='ok' AND LENGTH(text)!=0)",(pages,MAX_PAGE_CHARS)).fetchone()[0]
    total=con.execute("SELECT COALESCE(SUM(LENGTH(text)),0) FROM pages").fetchone()[0]
    if bad or total > MAX_TOTAL_CHARS:
        raise ValueError('OCR dizinindeki sayfa kayıtları geçersiz; dizini silip yeniden oluşturun.')


def _open_read(path,pdfhash,pages):
    # Opening read-only must not create missing databases.
    con=sqlite3.connect('file:'+quote(str(path),safe='/')+'?mode=ro',uri=True,timeout=5)
    try:
        meta=dict(con.execute('SELECT key,value FROM meta'))
        if (meta.get('schema')!=SCHEMA or meta.get('pdf_hash')!=pdfhash or meta.get('pages')!=str(pages)
                or not re.fullmatch(r'[0-9a-f]{64}',meta.get('engine',''))
                or path.name!=f"{pdfhash}-{meta.get('engine')}.sqlite3"):
            raise ValueError('OCR dizini üstverisi uyuşmuyor; yeniden oluşturun.')
        _validate_rows(con,pages)
        return con,meta
    except Exception:
        con.close();raise


def _counts(con,total):
    rows=con.execute('SELECT status,COUNT(*),SUM(truncated) FROM pages GROUP BY status').fetchall()
    count={name:(n,t or 0) for name,n,t in rows}
    ok=count.get('ok',(0,0))[0];empty=count.get('empty',(0,0))[0];failed=count.get('failed',(0,0))[0]
    truncated=count.get('ok',(0,0))[1]
    return ok,empty,failed,max(0,total-ok-empty-failed),truncated


class _CommitOutcomeUnknown(RuntimeError):
    """SQLite commit raised; callers must not claim which rows persisted."""


def _verify_build_identity(path,ident,signature):
    # Check before publishing each newly OCR'd page, as well as on exit.
    # PDF, OCR engine and SQLite are distinct resources and not atomic together.
    if _stat(path)!=ident.stat or _hash_file(path)!=ident.pdf_hash or _stat(path)!=ident.stat:
        raise RuntimeError('PDF dizinleme sırasında değişti.')
    try:current,_=engine_signature()
    except ValueError:raise RuntimeError('OCR motoru/dil verisi dizinleme sırasında değişti veya doğrulanamadı.') from None
    if current!=signature:raise RuntimeError('OCR motoru/dil verisi dizinleme sırasında değişti.')


def _commit_build_page(con,number,status,text,cut,error,*,before_commit=lambda:None):
    con.execute('INSERT INTO pages VALUES (?,?,?,?,?)',(number,status,text,cut,error))
    try:before_commit()
    except Exception:
        try:con.rollback()
        except Exception as rollback_error:
            raise _CommitOutcomeUnknown('Son sayfanın kayıt sonucu doğrulanamadı; OCR dizin haritasını kontrol edin.') from rollback_error
        raise
    try:con.commit()
    except Exception as exc:
        raise _CommitOutcomeUnknown('Son sayfanın kayıt sonucu doğrulanamadı; OCR dizin haritasını kontrol edin.') from exc


def build_index(path,pages,data_dir,cancelled=lambda:False,progress=lambda *a:None,*,target_range=None,
                loaded_pdf_sha256=None,snapshot_current=lambda:True,require_loaded_identity=False):
    """Explicit build; optionally process only 1–3 selected physical pages."""
    if target_range is not None:
        if (not isinstance(target_range,(tuple,list)) or len(target_range)!=2 or
            not all(isinstance(v,int) and not isinstance(v,bool) for v in target_range)):
            return None,'Geçersiz fiziksel sayfa aralığı; çevrimiçi istek yapılmadı.'
        first,last=target_range
        if first<1 or last<first or last>len(pages):
            return None,f'Geçersiz fiziksel sayfa aralığı; belge {len(pages)} sayfa. Çevrimiçi istek yapılmadı.'
        if last-first+1>3:return None,'Tek işlemde en fazla 3 fiziksel sayfa seçilebilir; çevrimiçi istek yapılmadı.'
    else:first,last=1,len(pages)
    lock=None;con=None;cache=None;committed=0
    try:
        if cancelled():raise InterruptedError('İşlem iptal edildi.')
        if require_loaded_identity and loaded_pdf_sha256 is None:
            raise ValueError('PDF yükleme kimliği bilinmiyor; belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF parmak izi ve OCR motoru kontrol ediliyor')
        if cancelled():raise InterruptedError('İşlem iptal edildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem iptal edildi.')
        signature,version=engine_signature()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem iptal edildi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF dizinleme sırasında değişti.')
        lock=_locked(data_dir,ident.pdf_hash)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem iptal edildi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF dizinleme sırasında değişti.')
        cache=_db_path(data_dir,ident.pdf_hash,signature)
        con=_open_write(cache,ident.pdf_hash,signature,len(pages),version)
        def before_commit():
            if cancelled():raise InterruptedError('İşlem iptal edildi; son sayfa kaydedilmedi.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF dizinleme sırasında değişti.')
        def commit_page(number,status,text,cut,error):
            nonlocal committed
            _commit_build_page(con,number,status,text,cut,error,before_commit=before_commit)
            committed+=1
        existing={r[0] for r in con.execute('SELECT page FROM pages')};reused=len(existing)
        if target_range is not None:
            for _number,status,text in con.execute('SELECT page,status,text FROM pages WHERE page BETWEEN ? AND ?', (first,last)):
                if not isinstance(text,str) or (status=='ok' and not text.strip()):
                    raise ValueError('Seçili OCR dizin kaydı geçersiz; işlem yapılmadı.')
        char_total=con.execute('SELECT COALESCE(SUM(LENGTH(text)),0) FROM pages').fetchone()[0]
        state='completed';detail='';attempts=0;supheli_toplam=0
        for number in range(first,last+1):
            if cancelled():state='cancelled';detail='Durduruldu; daha önce kaydedilen sayfalar korunur.';break
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if number in existing:continue
            if _stat(path)!=ident.stat:raise RuntimeError('PDF dizinleme sırasında değişti.')
            progress(f'OCR dizini: fiziksel sayfa {number}/{len(pages)}; önceki sayfalar kaydedildi')
            if cancelled():state='cancelled';detail='Durduruldu; daha önce kaydedilen sayfalar korunur.';break
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF dizinleme sırasında değişti.')
            attempts+=1
            # aday-86: compare_page artık sayfa_ocr_netlestir'e bağlı (üstteki
            # ad-uyumluluk-notu); hata-sözleşmesi-aynı, test-fake'leri-geçerli.
            result,error=compare_page(path,pages,number)
            supheli=0
            if getattr(result, 'gorunen_n', None) is not None:
                supheli = getattr(result, 'supheli', 0) or 0
                progress(f'Sayfa {number} filtre: {result.gorunen_n}/{result.aday_n} '
                         f"OCR adayı ({result.rapor.get('effective_scope', '?')})"
                         + (f"; DOĞRULAMA: {supheli} şüpheli alan" if supheli else ""))
            if _stat(path)!=ident.stat or 'işlem sırasında değişti' in error:
                raise RuntimeError('PDF dizinleme sırasında değişti.')
            if cancelled():state='cancelled';detail='Durduruldu; son OCR sonucu kaydedilmedi.';break
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            _verify_build_identity(path,ident,signature)
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if cancelled():state='cancelled';detail='Durduruldu; son OCR sonucu kaydedilmedi.';break
            if error:
                if 'metin üretmedi' in error:
                    commit_page(number,'empty','',0,error[:250]);continue
                if 'boyut sınırını' in error:
                    commit_page(number,'failed','',0,error[:250]);continue
                # Store a page-specific failure and stop; the next build skips it,
                # so later pages can still be processed. System-wide dependency
                # failures are not saved, allowing a clean retry after install.
                if 'Tesseract OCR çalışamadı' not in error and 'Tesseract veya etkin PDF bulunamadı' not in error:
                    commit_page(number,'failed','',0,error[:250])
                state='error';detail=f'Fiziksel sayfa {number}: {error} İşlem durdu.';break
            if not result.ocr.strip():
                commit_page(number,'empty','',0,'OCR metin üretmedi.');continue
            if "\x00" in result.ocr:
                commit_page(number,'failed','',0,'OCR metninde geçersiz NUL karakteri var.')
                state='error';detail=f'Fiziksel sayfa {number}: geçersiz OCR metni; işlem durdu.';break
            text=result.ocr[:MAX_PAGE_CHARS];truncated=int(len(result.ocr)>MAX_PAGE_CHARS)
            if char_total+len(text)>MAX_TOTAL_CHARS:
                state='limit';detail='20 milyon OCR karakteri sınırına ulaşıldı; kalan sayfalar işlenmedi.';break
            commit_page(number,'ok',text,truncated,'');supheli_toplam+=supheli;char_total+=len(text)
        _verify_build_identity(path,ident,signature)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled() and state!='cancelled':
            state='cancelled';detail='Durdurma istendi; kaydedilmiş sayfalar korunur.'
        ok,empty,failed,pending,trunc=_counts(con,len(pages))
        scope=None
        if target_range is not None:
            rows={n:(status,bool(cut)) for n,status,cut in con.execute(
                'SELECT page,status,truncated FROM pages WHERE page BETWEEN ? AND ?',(first,last))}
            scope=RangeBuildInfo(first,last,attempts,tuple(
                RangePageState(n,rows.get(n,('pending',False))[0],rows.get(n,('pending',False))[1],n in existing)
                for n in range(first,last+1)))
        return BuildResult(ok,empty,failed,pending,trunc,len(pages),state,detail,reused,scope,supheli=supheli_toplam),''
    except InterruptedError:
        return None,f'İşlem iptal edildi; bu işlemde bilinen kaydedilmiş sayfa: {committed}. Önceden kaydedilen sayfalar korunur. Çevrimiçi istek yapılmadı.'
    except _CommitOutcomeUnknown as exc:
        return None,str(exc)+' Çevrimiçi istek yapılmadı.'
    except RuntimeError as exc:
        # Do not delete the cache: rows from before this build and pages whose
        # per-page identity checks succeeded remain. The PDF and engine are
        # external to SQLite, so their checks cannot be atomic with commit.
        return None,str(exc)+f' Önceki dizin silinmedi; bu işlemde bilinen kaydedilmiş sayfa: {committed}. Kaynak kimliğini ve dizin durumunu kontrol edin. Çevrimiçi istek yapılmadı.'
    except (OSError,ValueError,sqlite3.Error) as exc:
        return None,'OCR dizini oluşturulamadı: '+str(exc)[:240]+f' Bu işlemde bilinen kaydedilmiş sayfa: {committed}; dizin durumunu kontrol edin. Çevrimiçi istek yapılmadı.'
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def _find_cache(data_dir,ident):
    folder=_folder(data_dir)
    if not folder.exists():return None,'Daha önce oluşturulmuş OCR dizini bulunamadı.'
    matches=[p for p in folder.glob(ident.pdf_hash+'-*.sqlite3') if p.is_file() and not p.is_symlink()]
    if not matches:return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
    try:
        sig,_=engine_signature()
        exact=_db_path(data_dir,ident.pdf_hash,sig)
        if exact in matches:return exact,'mevcut OCR motoru ile aynı'
        return None,'OCR motoru/dil verisi değişmiş; yeni dizin oluşturun. Eski dizin silinmedi.'
    except ValueError:
        if len(matches)==1:return matches[0],'OCR motoru şu an doğrulanamadı; önceki kaydedilmiş dizin kullanıldı'
        return None,'OCR motoru doğrulanamadı ve birden çok eski dizin var; seçim yapılmadı.'


def search_index(path,pages,data_dir,query,*,cancelled=lambda:False,progress=lambda _:None,
                 loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if not query or len(query)>100 or any(ord(c)<32 or ord(c)==127 for c in query):return None,'Aranan ifade 1–100 karakter ve tek satır olmalıdır.'
    con=None;lock=None
    try:
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        cache,version_info=_find_cache(data_dir,ident)
        if not cache:return None,version_info
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        con,_meta=_open_read(cache,ident.pdf_hash,len(pages))
        con.execute('BEGIN')  # consistent page counts and rows, even with another process
        count,empty,failed,pending,truncated=_counts(con,len(pages));hits=0;matching=0;rows=[]
        for page,text,cut in con.execute("SELECT page,text,truncated FROM pages WHERE status='ok' ORDER BY page"):
            if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
            if not isinstance(text,str) or not text.strip():raise ValueError('OCR dizininde geçersiz sayfa metni var.')
            progress(f'OCR dizini araması: fiziksel sayfa {page}/{len(pages)}')
            if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
            r=_search_text(text,query,page)
            if cut and not r.truncated:r=replace(r,truncated=True)
            if r.count:
                matching+=1;hits+=r.count
                if len(rows)<MAX_RESULTS:rows.append(r)
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
        progress('PDF kimliği son kez doğrulanıyor')
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError('Arama durduruldu; kısmi sonuç gösterilmedi.')
        return SearchResult(count,empty,failed,pending,truncated,len(pages),matching,hits,tuple(rows),query,version_info,loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'OCR dizini aranamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


@dataclass(frozen=True)
class CachedPage:
    page:int
    status:str
    text:str
    truncated:bool

@dataclass(frozen=True)
class CachedSelection:
    pdf_hash:str
    pdf_stat:tuple
    signature_state:str
    pages:tuple[CachedPage,...]


def read_cached_pages(path,pages,data_dir,first,last,*,cancelled=lambda:False,progress=lambda _:None):
    """Read 1–3 requested physical pages under the same PDF/cache identity.

    Missing/failed/empty pages are represented explicitly; no OCR is run and
    the caller must decide whether its operation permits incomplete selections.
    """
    if first<1 or last<first or last>len(pages):
        return None,f'Geçersiz fiziksel sayfa aralığı; belge {len(pages)} sayfa.'
    if last-first+1>3:return None,'Tek istekte en fazla 3 fiziksel sayfa seçilebilir.'
    con=lock=None
    try:
        progress('PDF kimliği ve kayıtlı OCR sayfaları doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        cache,state=_find_cache(data_dir,ident)
        if not cache:return None,state
        con,_=_open_read(cache,ident.pdf_hash,len(pages));con.execute('BEGIN')
        selected=[]
        for number in range(first,last+1):
            if cancelled():raise InterruptedError('İşlem durduruldu; OCR sayfaları kullanılmadı.')
            if _stat(path)!=ident.stat:raise RuntimeError('PDF okuma sırasında değişti; sonuçlar reddedildi.')
            row=con.execute('SELECT status,text,truncated FROM pages WHERE page=?',(number,)).fetchone()
            status,text,cut=row if row else ('pending','',0)
            if not isinstance(text,str) or (status=='ok' and not text.strip()):
                raise ValueError('OCR dizininde geçersiz sayfa metni var.')
            selected.append(CachedPage(number,status,text,bool(cut)))
        if cancelled():raise InterruptedError('İşlem durduruldu; OCR sayfaları kullanılmadı.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF okuma sırasında değişti; sonuçlar reddedildi.')
        return CachedSelection(ident.pdf_hash,ident.stat,state,tuple(selected)),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'Kayıtlı OCR sayfaları okunamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def status_index(path,pages,data_dir,*,cancelled=lambda:False,progress=lambda _:None,
                 loaded_pdf_sha256=None,snapshot_current=lambda:True):
    """Read a consistent index status bound to the loaded PDF where known."""
    con=None;lock=None
    try:
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi durum gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi durum gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        cache,version_info=_find_cache(data_dir,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi durum gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if not cache:return None,version_info
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        con,_meta=_open_read(cache,ident.pdf_hash,len(pages));con.execute('BEGIN')
        count,empty,failed,pending,truncated=_counts(con,len(pages))
        progress('PDF kimliği yeniden doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi durum gösterilmedi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat(path)!=ident.stat or _hash_file(path,cancelled)!=ident.pdf_hash or _stat(path)!=ident.stat:
            raise RuntimeError('PDF durum okunurken değişti; sonuç reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi durum gösterilmedi.')
        return BuildResult(count,empty,failed,pending,truncated,len(pages),'status',
                           'Dizin durumu; '+version_info+'.',0,identity_known=loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:
        return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'OCR dizini okunamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def reset_failed(path,pages,data_dir,*,cancelled=lambda:False,progress=lambda _:None,
                 loaded_pdf_sha256=None,snapshot_current=lambda:True,require_loaded_identity=False):
    """Transactionally forget failed/no-text rows, after verifying PDF/session identity."""
    con=None;lock=None;committing=False
    try:
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,require_loaded_identity=require_loaded_identity)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        lock=_locked(data_dir,ident.pdf_hash)
        cache,version_info=_find_cache(data_dir,ident)
        if not cache:return 0,version_info
        reader,meta=_open_read(cache,ident.pdf_hash,len(pages));reader.close()
        con=_open_write(cache,ident.pdf_hash,meta['engine'],len(pages),meta['version'])
        con.execute('BEGIN IMMEDIATE')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF işlem sırasında değişti; kayıtlar sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        progress('Boş/hatalı kayıtlar işlem içinde hazırlanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        cur=con.execute("DELETE FROM pages WHERE status IN ('failed','empty')")
        count=cur.rowcount
        progress('Değişiklik kaydedilmeden önce PDF kimliği yeniden doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        if _stat(path)!=ident.stat or _hash_file(path,cancelled)!=ident.pdf_hash or _stat(path)!=ident.stat:
            raise RuntimeError('PDF işlem sırasında değişti; kayıtlar sıfırlanmadı.')
        _guard_reset_identity(loaded_pdf_sha256,snapshot_current,ident,require_loaded_identity)
        if cancelled():raise InterruptedError('İşlem durduruldu; hiçbir kayıt sıfırlanmadı.')
        committing=True
        con.commit()
        return count,''
    except InterruptedError:
        if con is not None:
            try:con.rollback()
            except sqlite3.Error:return 0,'Durdurma sonrası işlem sonucu doğrulanamadı; OCR dizin haritasını kontrol edin.'
        return 0,'İşlem durduruldu; hiçbir kayıt sıfırlanmadı.'
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        if con is not None:
            try:con.rollback()
            except sqlite3.Error:return 0,'Geri alma tamamlanamadı; işlem sonucu doğrulanamadı, OCR dizin haritasını kontrol edin.'
        if committing:return 0,'Kayıt işlemi tamamlanamadı; sonuç doğrulanamadı, OCR dizin haritasını kontrol edin.'
        return 0,'OCR hataları sıfırlanamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def clear_index(path,pages,data_dir,*,cancelled=lambda:False,progress=lambda _:None,
                loaded_pdf_sha256=None,snapshot_current=lambda:True,require_loaded_identity=False):
    """Delete this PDF's cache files; partial multi-file deletion cannot roll back."""
    lock=None;count=0;attempted=False
    try:
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        if require_loaded_identity and loaded_pdf_sha256 is None:
            raise ValueError('PDF yükleme kimliği bilinmiyor; belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve OCR dizini kontrol ediliyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        lock=_locked(data_dir,ident.pdf_hash)
        folder=_folder(data_dir)
        files=sorted(folder.glob(ident.pdf_hash+'-*.sqlite3'))
        progress('Dizin silinmeden önce PDF kimliği yeniden doğrulanıyor')
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        if _stat(path)!=ident.stat or _hash_file(path,cancelled)!=ident.pdf_hash or _stat(path)!=ident.stat:
            raise RuntimeError('PDF işlem sırasında değişti; belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        progress('OCR dizin dosyaları siliniyor; silinen dosyalar geri alınamaz')
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat(path)!=ident.stat:raise RuntimeError('PDF silme sırasında değişti; belgeyi yeniden açın.')
        for file in files:
            if cancelled():raise InterruptedError('İşlem durduruldu.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF silme sırasında değişti; belgeyi yeniden açın.')
            attempted=True
            file.unlink()
            count+=1
            Path(str(file)+'-journal').unlink(missing_ok=True)
        return count,''
    except Exception as exc:
        if attempted:
            detail=(f'En az {count} yerel OCR dizini silindi.' if count else 'Bilinen silinen dizin sayısı: 0.')
            return count,(detail+' Silme tamamlanamadı: '+str(exc)[:180]+'. Son dosyanın durumu belirsiz olabilir; '
                          'kalan dizinleri kontrol edin. Silinen dosyalar geri alınamaz.')
        if isinstance(exc,InterruptedError):
            return 0,'İşlem durduruldu; hiçbir OCR dizini silinmedi.'
        return 0,'OCR dizini silinemedi: '+str(exc)[:220]+'. Henüz hiçbir OCR dizini silinmedi.'
    finally:
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def format_build(result,error):
    if error:return 'Yerel OCR dizini işlemi tamamlanamadı: '+error,()
    if result.scope is not None:
        scope=result.scope
        names={'ok':'OCR metni kayıtlı','empty':'OCR metin üretmemiş','failed':'OCR hatalı/atlanan','pending':'henüz işlenmemiş'}
        details=[]
        for p in scope.pages:
            detail=f'{p.page}: {names[p.status]}'
            if p.preexisting:detail+=' [önceki kayıt korundu]'
            if p.truncated:detail+=' [kayıt kısaltıldı]'
            details.append(detail)
        lines=['**Seçili sayfalarda yerel OCR dizini — 0 API çağrısı**',
               f'İstenen fiziksel sayfalar: {scope.first}–{scope.last}; bu işlemde OCR denemesi: {scope.attempts}. '
               'Sayfa durumları: '+ '; '.join(details)+'.',
               f'Belge genelinde: {result.total} fiziksel sayfa; kayıtlı OCR metni {result.count}; '
               f'boş {result.empty}; hatalı {result.failed}; işlenmemiş {result.pending}; kısaltılmış kayıt {result.truncated}.',
               result.detail or 'Seçilen sayfaların işlenebilenleri tamamlandı.',
               (f'⚠ Sarı bayrak: bu koşumda {result.supheli} şüpheli alan bulundu; görüntüden doğrulayın.' if getattr(result,'supheli',0) else 'Sarı bayrak: şüpheli alan yok.'),
               'Yalnız seçilen, önceden işlenmemiş sayfalarda yeni OCR denendi. Önceden kayıtlı boş veya hatalı sayfaları yeniden denemek için '
               'önce “OCR dizini hatalarını sıfırla: 2-3” gibi seçili aralık komutunu kullanın; metni kayıtlı sayfalar yeniden OCR edilmez.',
               'OCR metni yerel önbelleğe şifrelenmeden kaydedilir; yanlış veya eksik olabilir. '
               'Yeni API isteği yapılmadı. PDF ve yüklü metin değiştirilmedi; görüntüden doğrulayın.']
        return '\n\n'.join(lines),()
    lines=['**Yerel OCR dizini — 0 API çağrısı**',
           f'Fiziksel sayfa: {result.total}; OCR metni kaydedilen: {result.count}; metin üretmeyen: {result.empty}; '
           f'hatalı/atlanan: {result.failed}; henüz işlenmeyen: {result.pending}; metni kısaltılan: {result.truncated}.',
           ((f'Önceki dizinden korunan sayfa: {result.reused}. ' if result.state!='status' else '')+
            (result.detail or 'İşlenebilen sayfalar tamamlandı.')),
           'OCR metni kullanıcı veri klasöründeki yerel önbelleğe yazılır; adaydır ve yanlış/eksik olabilir. '
           'Belge, yüklü metin, BM25/FastEmbed ve model bağlamı değiştirilmez. '
           'Boş/hatalı/kısaltılmış sayfalar kapsam eksikliğidir; sonuç yokluğu kanıt değildir. '
           'Aramak için “OCR dizininde ara: ifade”; silmek için “OCR dizinini sil”.']
    if result.state=='status':
        lines.append('Bu durum okuması yeni OCR çalıştırmaz ve OCR dizinini değiştirmez. Çevrimiçi istek yapılmadı.')
    elif getattr(result,'supheli',0):
        lines.append(f'⚠ Sarı bayrak: bu koşumda {result.supheli} şüpheli alan bulundu; görüntüden doğrulayın.')
    else:
        lines.append('Sarı bayrak: şüpheli alan yok.')
    if result.state=='status' and not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return '\n\n'.join(lines),()


def format_search(result,error):
    if error:return 'Yerel OCR dizini aranamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    lines=['**Yerel OCR dizini araması — 0 API çağrısı**',f'Aranan ifade: {result.query}',
           f'Fiziksel sayfa {result.total}; OCR metni aranan {result.count}; metin üretmeyen {result.empty}; '
           f'hatalı/atlanan {result.failed}; işlenmeyen {result.pending}; kısaltılmış {result.truncated}. '
           f'Motor: {result.signature_state}.',
           f'OCR metninde {result.hits} eşleşme, {result.matching_pages} sayfa; ilk {MAX_RESULTS} eşleşen sayfa gösterilir. '
           'Türkçe I/İ ayrımlı casefold sonrası alt dize aramasıdır; kök, anlamsal veya yaklaşık arama yapılmaz. '
           'Satır sonları boşluk sayılmaz. OCR hatalı/eksik olabilir; PDF görselini kontrol edin. '
           'Bu dizin normal soru-cevap bağlamına veya BM25/FastEmbed indeksine eklenmez.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; OCR dizinindeki PDF’nin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=[]
    for r in result.rows:
        sources.append(r.page)
        lines.append(f'Fiziksel sayfa {r.page}: {r.count} eşleşme.'+(' [OCR metni kısaltıldı]' if r.truncated else '')+'\n'+'\n'.join('│ '+s for s in r.snippets))
    if result.empty or result.failed or result.pending or result.truncated:
        lines.append('**Kapsam uyarısı:** OCR dizini tüm belge metnini kapsamayabilir; sonuç yokluğu kanıt değildir.')
    else:
        lines.append('OCR tamamlanmış olsa da tanıma hataları olabilir; sonuç yokluğu kanıt değildir.')
    return '\n\n'.join(lines),tuple(sources)
