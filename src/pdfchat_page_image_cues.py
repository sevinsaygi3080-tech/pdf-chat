"""Read-only embedded-image placement cues, not rendered visual coverage.

Examine at most three physical pages. PyMuPDF image bboxes are axis-aligned;
clipping, masks, transparency, occlusion, annotation and vector content are
not evaluated. No images, pixels or document text are returned or saved.
"""
from dataclasses import dataclass
import math
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_index import identify_pdf

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

MAX_PAGES=3
MAX_IMAGES=512

@dataclass(frozen=True)
class ImageCue:
    page:int
    state:str  # ok, limit, unknown
    count:int|None
    largest_percent:float|None


def _page_info(page,number):
    try:
        import fitz
        # Image bboxes use unrotated crop-relative coordinates. page.rect is
        # rotation-aware, so derotate its bound before intersecting rectangles.
        frame=page.rect*page.derotation_matrix
        values=(frame.x0,frame.y0,frame.x1,frame.y1)
        if not all(math.isfinite(x) for x in values) or frame.width<=0 or frame.height<=0:
            return ImageCue(number,'unknown',None,None)
        area=frame.width*frame.height
        if not math.isfinite(area) or area<=0:return ImageCue(number,'unknown',None,None)
        images=page.get_image_info(hashes=False,xrefs=False)
        if not isinstance(images,list):return ImageCue(number,'unknown',None,None)
        if len(images)>MAX_IMAGES:return ImageCue(number,'limit',None,None)
        largest=0.0
        for info in images:
            coords=info.get('bbox') if isinstance(info,dict) else None
            if not isinstance(coords,(tuple,list)) or len(coords)!=4:
                return ImageCue(number,'unknown',None,None)
            try:coords=tuple(float(x) for x in coords)
            except (ValueError,TypeError,OverflowError):return ImageCue(number,'unknown',None,None)
            if not all(math.isfinite(x) for x in coords) or coords[2]<coords[0] or coords[3]<coords[1]:
                return ImageCue(number,'unknown',None,None)
            box=fitz.Rect(coords)&frame
            clipped=max(0,box.width)*max(0,box.height) if not box.is_empty else 0.0
            if not math.isfinite(clipped):return ImageCue(number,'unknown',None,None)
            largest=max(largest,clipped)
        return ImageCue(number,'ok',len(images),round(min(100.0,100.0*largest/area),1))
    except (InterruptedError,MemoryError):raise
    except Exception:
        # A malformed/unsupported page is never turned into zero image count.
        return ImageCue(number,'unknown',None,None)


def inspect_images(path,native,page_numbers,*,cancelled=lambda:False,progress=lambda _:None):
    """Return cues only if the PDF still matches the text coverage snapshot."""
    ids=tuple(page_numbers)
    if len(ids)>MAX_PAGES or len(set(ids))!=len(ids) or any(type(n) is not int or n<native.first or n>native.last for n in ids):
        return None,'Görüntü inceleme sayfaları doğrulanamadı; kısmi sonuç gösterilmedi.'
    if not ids:return (),''
    try:
        import fitz
        if cancelled():raise InterruptedError()
        if _stat(path)!=native.pdf_stat:raise RuntimeError('PDF inceleme sırasında değişti.')
        out=[]
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass or len(doc)!=native.total:
                raise ValueError('PDF veya fiziksel sayfa sınırları doğrulanamadı.')
            for number in ids:
                if cancelled():raise InterruptedError()
                if _stat(path)!=native.pdf_stat:raise RuntimeError('PDF inceleme sırasında değişti.')
                progress(f'PDF görüntü yerleşimleri inceleniyor: fiziksel sayfa {number}/{native.total}')
                if cancelled():raise InterruptedError()
                out.append(_page_info(doc[number-1],number))
                if cancelled():raise InterruptedError()
        progress('PDF kimliği yeniden kontrol ediliyor')
        current=identify_pdf(path,native.total,cancelled)
        if current.pdf_hash!=native.pdf_hash or current.stat!=native.pdf_stat:
            raise RuntimeError('PDF inceleme sırasında değişti.')
        if cancelled():raise InterruptedError()
        return tuple(out),''
    except InterruptedError:return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
    except MemoryError:return None,'Görüntü yerleşimi okunurken bellek yetersiz; kısmi sonuç gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:
        return None,'Görüntü yerleşimi incelenemedi: '+str(exc)[:200]+' Kısmi sonuç gösterilmedi.'
