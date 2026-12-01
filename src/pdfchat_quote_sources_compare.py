"""Compare document-wide quote presence candidates in native PDF and saved OCR.

Independent bounded searches; no new OCR, models, network, or document changes.
Page-set differences are not absence, attribution, OCR-accuracy or semantic proof.
"""
from __future__ import annotations
from dataclasses import dataclass
from pdfchat_ocr_index import identify_pdf

# Aday 10: iptal iletisi tek sabit; raise ve tespit aynı kaynaktan beslenir.
_IPTAL_ILETISI = 'İşlem durduruldu; kısmi sonuç gösterilmedi.'
from pdfchat_ocr_index_compare import _guard_loaded_identity
from pdfchat_ocr_compare import _stat
from pdfchat_ocr_quote_audit import _valid_quote
from pdfchat_ocr_quote_search import _page_ranges
import pdfchat_ocr_quote_search as ocr_search
import pdfchat_pdf_quote_search as pdf_search

MAX_SOURCE_BUTTONS=20

@dataclass(frozen=True)
class Comparison:
    pdf:pdf_search.QuoteSearch
    ocr:ocr_search.QuoteSearch|None
    ocr_error:str
    both:tuple[int,...]
    pdf_not_ocr:tuple[int,...]
    ocr_not_pdf:tuple[int,...]
    identity_known:bool=True


def compare(path,pages,data_dir,quote,*,cancelled=lambda:False,progress=lambda _:None,
            loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if not _valid_quote(quote):return None,'Alıntı tek satırda 1–500 karakter olmalıdır.'
    if cancelled():return None,_IPTAL_ILETISI
    try:_guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
    except (ValueError,RuntimeError) as exc:return None,str(exc)
    progress('PDF metin katmanında yerel alıntı araması başlıyor')
    native,error=pdf_search.search(path,pages,quote,cancelled=cancelled,progress=progress)
    if error or native is None:return None,'PDF metin katmanı taranamadı: '+(error or 'Bilinmeyen hata.')
    try:_guard_loaded_identity(loaded_pdf_sha256,snapshot_current,native)
    except (ValueError,RuntimeError) as exc:return None,str(exc)
    if cancelled():return None,_IPTAL_ILETISI
    progress('Kayıtlı OCR dizininde yerel alıntı araması başlıyor')
    ocr,error=ocr_search.search(path,pages,data_dir,quote,cancelled=cancelled,progress=progress)
    if cancelled() or (error and (error.startswith(_IPTAL_ILETISI) or 'durduruldu' in error.lower() or 'iptal' in error.lower())):
        return None,_IPTAL_ILETISI
    try:
        if ocr is None:
            # No OCR identity is returned on errors; independently revalidate the
            # complete PDF identity before allowing a native-only report.
            current=identify_pdf(path,len(pages),cancelled)
            if current.pdf_hash!=native.pdf_hash or current.stat!=native.pdf_stat:
                return None,'PDF kaynak aramaları arasında değişti; kısmi sonuç gösterilmedi.'
        elif (native.pdf_hash!=ocr.pdf_hash or native.pdf_stat!=ocr.pdf_stat or _stat(path)!=native.pdf_stat):
            return None,'PDF kaynak aramaları arasında değişti; kısmi sonuç gösterilmedi.'
        if cancelled():return None,_IPTAL_ILETISI
    except InterruptedError:
        return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
    except (OSError,ValueError,RuntimeError):
        return None,'PDF kimliği doğrulanamadı veya değişti; kısmi sonuç gösterilmedi.'
    try:_guard_loaded_identity(loaded_pdf_sha256,snapshot_current,native)
    except (ValueError,RuntimeError) as exc:return None,str(exc)
    left=set(native.matching_pages);right=set(ocr.matched_pages) if ocr is not None else set()
    return Comparison(native,ocr,error or '',tuple(sorted(left&right)),
                      tuple(sorted(left-right)) if ocr else (),tuple(sorted(right-left)) if ocr else (),
                      loaded_pdf_sha256 is not None),''


def format_result(result,error):
    if error:return 'Yerel alıntı kaynak karşılaştırması yapılamadı: '+error+' Yeni OCR ve çevrimiçi istek yapılmadı.',()
    p=result.pdf;o=result.ocr
    lines=['**PDF metni ve kayıtlı OCR alıntı adayları — 0 API çağrısı**',
           f'Fiziksel sayfa {p.total}. PDF metni: taranan {p.scanned_pages}; taranan bölümü boş {len(p.empty_pages)}; '
           f'okunamayan {len(p.error_pages)}; kısaltılan {len(p.truncated_pages)}; toplam sınır nedeniyle atlanan {len(p.skipped_pages)}; '
           f'taranan karakter {p.scanned_chars}.',
           f'PDF metni: birebir {p.exact_hits}, yalnız boşlukları esneten aramada {p.flexible_hits} eşleşme; '
           f'boşluk esnek eşleşen {len(p.matching_pages)} fiziksel sayfa: {_page_ranges(p.matching_pages)}.',
           'Birebir alt dize büyük/küçük harf ve noktalama duyarlıdır. Boşluk esnek arama yalnız '
           'Unicode boşluk dizilerini tek boşluğa indirger; sözcük içi ve çakışan eşleşmeler olabilir. '
           'İki sayım bağımsızdır ve sayfalar birleştirilmez.']
    for label,values in [('PDF taranan bölümü boş',p.empty_pages),('PDF okunamayan',p.error_pages),
                         ('PDF kısaltılan',p.truncated_pages),('PDF toplam sınır nedeniyle atlanan',p.skipped_pages)]:
        if values:lines.append(f'**{label} fiziksel sayfalar:** {_page_ranges(values)}.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=list(p.matching_pages)
    if o is None:
        lines.append('**Kayıtlı OCR kullanılamadı:** '+(result.ocr_error or 'Dizin okunamadı.')+
                     ' Geçerli OCR arama sonucu elde edilmedi; PDF eşleşmesi OCR’da yok demek değildir.')
    else:
        lines.append(f'Kayıtlı OCR: metinli {o.indexed}; boş {o.empty}; hatalı {o.failed}; '
                     f'henüz işlenmemiş {o.pending}; kısaltılmış {o.truncated}; taranan karakter {o.scanned_chars}. '
                     f'Motor: {o.engine_state}.')
        lines.append(f'OCR: birebir {o.exact_hits}, yalnız boşlukları esneten aramada {o.flexible_hits} eşleşme; '
                     f'boşluk esnek eşleşen {o.matching_pages} fiziksel sayfa: {_page_ranges(o.matched_pages)}.')
        lines.append(f'**Her iki kaynakta aday bulunan sayfalar:** {_page_ranges(result.both)}.')
        lines.append(f'**PDF aday listesinde olup OCR aday listesinde olmayan sayfalar:** {_page_ranges(result.pdf_not_ocr)}. '
                     'OCR kaydı eksik, boş, hatalı veya kısaltılmış olabilir; bu OCR’da yokluk kanıtı değildir.')
        lines.append(f'**OCR aday listesinde olup PDF aday listesinde olmayan sayfalar:** {_page_ranges(result.ocr_not_pdf)}. '
                     'PDF metni boş, okunamayan, kısaltılmış veya atlanmış olabilir; bu PDF’de yokluk kanıtı değildir.')
        sources.extend(o.matched_pages)
    lines.append('**Yorum ve gizlilik:** Sayfa kümeleri yalnız boşluk esnek aramada ayrı kaynaklarda bulunan alt dize adaylarını karşılaştırır; '
                 'aynı sayfadaki iki adayın aynı alıntı veya bağlam olduğu doğrulanmaz. OCR ve PDF metni eksik/hatalı olabilir; '
                 'hiçbir eşleşme alıntının, atfın, sayı veya tablo ilişkisinin doğruluğunu kanıtlamaz. PDF görselini kontrol edin. '
                 'Yeni OCR, model veya çevrimiçi istek yapılmadı. Sorgu ve sayfa istatistikleri sohbet geçmişinde saklanabilir '
                 've sonraki normal isteğe eklenebilir. Bu özet kaynak metin alıntısı göstermez.')
    lines.append('Ayrıntılı alıntı ve karakter aralıkları için “PDF metninde alıntı ara: alıntı”, '
                 '“OCR dizininde alıntı ara: alıntı” veya “OCR alıntısını denetle: 22 | alıntı” kullanın. '
                 f'Kaynak düğmeleri ilk {MAX_SOURCE_BUTTONS} eşleşen fiziksel sayfayla sınırlıdır.')
    return '\n\n'.join(lines),tuple(sorted(set(sources))[:MAX_SOURCE_BUTTONS])
