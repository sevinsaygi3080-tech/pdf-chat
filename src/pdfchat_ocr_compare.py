"""Single-page, opt-in OCR comparison. Never changes PDF, indexes or context."""
from __future__ import annotations
from dataclasses import dataclass, replace
import os
import shutil
from pathlib import Path
import re
import subprocess
import time

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

DPI=250
MAX_PIXELS=12_000_000
MAX_EDGE=5000
TIMEOUT=60
MAX_DISPLAY=5000
_SPECIAL=re.compile('[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd\ufffd]')

@dataclass(frozen=True)
class Comparison:
    page:int
    loaded:str
    ocr:str
    width:int
    height:int
    seconds:float
    identity_known:bool = True


def _stat(path):
    st=Path(path).stat()
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns  # tek kaynak (aday 10; page_numbering takma adla kullanır)


def compare_page(path:str,pages:list[str],number:int):
    """Render once; OCR stdin/stdout; errors return without fabricated content."""
    if not path or not Path(path).is_file():return None,'Etkin PDF dosyasına erişilemiyor.'
    if number<1 or number>len(pages):return None,f'Geçersiz fiziksel sayfa. Belge {len(pages)} sayfa.'
    try:
        import fitz
        before=_stat(path);start=time.monotonic()
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return None,'Dosya PDF değil veya şifreli; OCR yapılamadı.'
            if len(doc)!=len(pages):
                return None,'PDF ile yüklü metnin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            page=doc[number-1];rect=page.rect;scale=DPI/72
            # Guard before allocating the pixmap, including rounding margins.
            width=int(rect.width*scale+1);height=int(rect.height*scale+1)
            if (width<=1 or height<=1 or width>MAX_EDGE or height>MAX_EDGE or width*height>MAX_PIXELS):
                return None,f'Fiziksel sayfa {number}: {DPI} DPI görüntü, güvenli boyut sınırını aşıyor veya geçersiz.'
            pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
            width,height=pix.width,pix.height
            pix.set_dpi(DPI,DPI)  # Preserve the actual raster resolution for Tesseract.
            image=pix.tobytes('png')
            del pix
        # Set CPU limit for this subprocess only; do not alter global app env.
        env=os.environ.copy();env['OMP_THREAD_LIMIT']='1'
        # Aday 22 (S607): çalıştırılabilir tam yol çözümlenir (sağlık denetimiyle tutarlı).
        tesseract = shutil.which('tesseract') or 'tesseract'
        run=subprocess.run([tesseract,'stdin','stdout','-l','tur+eng','--oem','3','--psm','3'],
                           input=image,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           timeout=TIMEOUT,env=env,check=False)
        if _stat(path)!=before:
            return None,'PDF işlem sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.'
        if run.returncode:
            return None,'Tesseract OCR çalışamadı. Tesseract ile Türkçe ve İngilizce dil verilerini kontrol edin.'
        text=run.stdout.decode('utf-8','replace').strip()
        if not text:return None,'OCR bu sayfada metin üretmedi; içerik bulunmadığı anlamına gelmez.'
        return Comparison(number,pages[number-1],text,width,height,time.monotonic()-start),''
    except FileNotFoundError:
        return None,'Tesseract veya etkin PDF bulunamadı. OCR için Tesseract ve Türkçe/İngilizce dil verileri kurulmalıdır.'
    except subprocess.TimeoutExpired:
        return None,f'Tesseract {TIMEOUT} saniyede tamamlanmadı; kısmi çıktı kullanılmadı.'
    except Exception:
        return None,'PDF görüntüsü veya OCR okunamadı; belgeyi ve yerel OCR kurulumunu kontrol edin.'


def compare_loaded_page(path,pages,number,*,cancelled=lambda:False,progress=lambda _:None,
                        loaded_pdf_sha256=None,snapshot_current=lambda:True):
    """Compare only after binding disk PDF to the loaded-session snapshot.

    Existing compare_page remains the lower-level primitive for callers that
    already manage their own identity checks (indexing and OCR question).
    """
    from pdfchat_ocr_index import identify_pdf, _guard_loaded_identity
    if number<1 or number>len(pages):return None,f'Geçersiz fiziksel sayfa. Belge {len(pages)} sayfa.'
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği OCR öncesinde doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        progress(f'Yerel OCR: fiziksel sayfa {number}/{len(pages)}')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat(path)!=ident.stat:raise RuntimeError('PDF OCR sırasında değişti; belgeyi yeniden açın.')
        result,error=compare_page(path,pages,number)
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        progress('PDF kimliği OCR sonrasında yeniden doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF OCR sırasında değişti; sonuç reddedildi. Belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError()
        return (replace(result,identity_known=loaded_pdf_sha256 is not None),error) if result is not None else (None,error)
    except InterruptedError:
        return None,'İşlem durduruldu; OCR sonucu gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:
        return None,str(exc)[:220]+' OCR sonucu gösterilmedi.'


def _excerpt(text):
    # Excerpt presentation is not used as model context or as source text.
    source=text[:MAX_DISPLAY]
    source=_SPECIAL.sub(lambda m:'['+f'U+{ord(m.group()):04X}'+']',source)
    if not source.strip():source='[Yüklü metin boş]'
    # Prefix prevents extracted PDF lines being misread as renderer tables or
    # code fences; never modifies the actual stored or indexed document.
    source='\n'.join('│ '+line for line in source.split('\n'))
    if len(text)>MAX_DISPLAY:source+='\n│ [İlk 5000 kaynak karakter gösterildi; kalan bölüm gösterilmiyor.]'
    return source


def format_comparison(result,error):
    if error:return 'Yerel OCR karşılaştırması yapılamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    header=(f'**Yerel OCR karşılaştırması — fiziksel sayfa {result.page}; 0 API çağrısı**\n\n'
            f'Yalnız bu sayfa, {DPI} DPI ({result.width}×{result.height} piksel), Türkçe+İngilizce, '
            'Tesseract otomatik sayfa düzeni ile okundu. OCR tahmindir: yazım, sayı, tablo, sütun, '
            'formül, dipnot ve satır sırası yanlış veya eksik olabilir; PDF görseliyle kontrol edin. '
            'İki metin otomatik olarak eşleştirilmedi, doğrulanmadı veya birleştirilmedi. '
            'PDF, yüklü metin, indeks ve API bağlamı değiştirilmedi. Görünümde satırlar │ ile işaretlenir; '
            'özel kullanım/U+FFFD kodları köşeli ayraçla gösterilir.')
    warning=('\n\n**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.' if not result.identity_known else '')
    return (header+warning+'\n\n**Yüklü sayfa metni (ilk bölüm):**\n'+_excerpt(result.loaded)+
            '\n\n**Sayfa görselinden OCR adayı (ilk bölüm):**\n'+_excerpt(result.ocr), (result.page,))
