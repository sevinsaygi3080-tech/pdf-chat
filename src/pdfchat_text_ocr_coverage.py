"""Read-only PDF text-layer and OCR-index coverage triage by physical page.

No OCR, network, model, text correction, or document/cache modification.
Short/empty text layers are diagnostic candidates, not proof of image scans or
bad OCR. The OCR snapshot is optional, separate, and never treated as pending
when the index is inaccessible.
"""
from __future__ import annotations
from dataclasses import dataclass
from pdfchat_ocr_index import identify_pdf, _guard_loaded_identity, _LoadedIdentityError

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

# Aday 10: iptal, mesaj-metni kokuşmadan değil tek sabitten taşınır; raise ve
# tespit aynı kaynaktan beslenir (ileti değişirse tespit sessizce bozulmaz).
IPTAL_ILETISI = 'İşlem durduruldu; kısmi harita gösterilmedi.'
from pdfchat_ocr_compare import _stat
import pdfchat_ocr_index_map as index_map

MAX_RANGE_PAGES=50
MAX_PAGE_CHARS=100_000
MAX_TOTAL_CHARS=20_000_000
SHORT_NONSPACE=50

@dataclass(frozen=True)
class Page:
    page:int
    state:str  # complete, partial, error, skipped
    chars:int
    nonspace:int

@dataclass(frozen=True)
class NativeCoverage:
    pdf_hash:str
    pdf_stat:tuple
    total:int
    first:int
    last:int
    chars:int
    pages:tuple[Page,...]

@dataclass(frozen=True)
class Coverage:
    native:NativeCoverage
    ocr:index_map.CoverageMap|None
    ocr_error:str
    identity_known:bool=True


def _native(path,pages,first,last,*,cancelled=lambda:False,progress=lambda _:None,
            loaded_pdf_sha256=None,snapshot_current=lambda:True):
    try:
        if cancelled():raise InterruptedError(IPTAL_ILETISI)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve fiziksel sayfalar doğrulanıyor')
        if cancelled():raise InterruptedError(IPTAL_ILETISI)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        import fitz
        rows=[];used=0
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass or len(doc)!=len(pages):
                raise ValueError('PDF veya fiziksel sayfa sınırları doğrulanamadı.')
            for n in range(first,last+1):
                if cancelled():raise InterruptedError(IPTAL_ILETISI)
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                if _stat(path)!=ident.stat:raise RuntimeError('PDF işlem sırasında değişti; sonuç reddedildi.')
                if used>=MAX_TOTAL_CHARS:
                    rows.extend(Page(i,'skipped',0,0) for i in range(n,last+1));break
                progress(f'PDF metin kapsamı: fiziksel sayfa {n}/{len(pages)}')
                if cancelled():raise InterruptedError(IPTAL_ILETISI)
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                try:
                    raw=doc[n-1].get_text('text',sort=False)
                    if not isinstance(raw,str):raise ValueError('Geçersiz PDF metni')
                except (InterruptedError,MemoryError):raise
                except Exception:
                    if cancelled():raise InterruptedError(IPTAL_ILETISI) from None
                    if _stat(path)!=ident.stat:raise RuntimeError('PDF işlem sırasında değişti; sonuç reddedildi.') from None
                    rows.append(Page(n,'error',0,0));continue
                if cancelled():raise InterruptedError(IPTAL_ILETISI)
                quota=min(MAX_PAGE_CHARS,MAX_TOTAL_CHARS-used)
                text=raw[:quota];cut=len(raw)>len(text);del raw
                used+=len(text)
                nonspace=sum(not c.isspace() for c in text)
                rows.append(Page(n,'partial' if cut else 'complete',len(text),nonspace))
        if cancelled():raise InterruptedError(IPTAL_ILETISI)
        progress('PDF kimliği yeniden kontrol ediliyor')
        if cancelled():raise InterruptedError(IPTAL_ILETISI)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        current=identify_pdf(path,len(pages),cancelled)
        if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
            raise RuntimeError('PDF işlem sırasında değişti; sonuç reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        if cancelled():raise InterruptedError(IPTAL_ILETISI)
        return NativeCoverage(ident.pdf_hash,ident.stat,len(pages),first,last,used,tuple(rows)),''
    except InterruptedError:return None,IPTAL_ILETISI
    except MemoryError:return None,'PDF metni okunurken bellek yetersiz; kısmi harita gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:return None,'PDF metin kapsamı okunamadı: '+str(exc)[:220]


def coverage(path,pages,data_dir,first=None,last=None,*,cancelled=lambda:False,progress=lambda _:None,
             loaded_pdf_sha256=None,snapshot_current=lambda:True):
    total=len(pages);selected=first is not None or last is not None
    if selected:
        if not isinstance(first,int) or not isinstance(last,int) or first<1 or last<first or last>total:
            return None,f'Geçersiz fiziksel sayfa aralığı; belge {total} sayfa.'
        if last-first+1>MAX_RANGE_PAGES:return None,f'Aralık en fazla {MAX_RANGE_PAGES} fiziksel sayfa içerebilir.'
    else:first,last=1,total
    if cancelled():return None,IPTAL_ILETISI
    lost=[False]
    def checked_snapshot():
        try:ok=bool(snapshot_current())
        except Exception:ok=False
        if not ok:lost[0]=True
        return ok and not lost[0]
    native,error=_native(path,pages,first,last,cancelled=cancelled,progress=progress,
                         loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=checked_snapshot)
    if error or native is None:return None,error or 'PDF metin kapsamı okunamadı.'
    if cancelled():return None,IPTAL_ILETISI
    try:
        _guard_loaded_identity(loaded_pdf_sha256,checked_snapshot,native)
        progress('Kayıtlı OCR dizin durumu yerelde kontrol ediliyor')
        if cancelled():return None,IPTAL_ILETISI
        _guard_loaded_identity(loaded_pdf_sha256,checked_snapshot,native)
        args=(first,last) if selected else ()
        ocr,error=index_map.coverage(path,pages,data_dir,*args,cancelled=cancelled,progress=progress,
                 loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=checked_snapshot,propagate_identity_errors=True)
        _guard_loaded_identity(loaded_pdf_sha256,checked_snapshot,native)
        # Aday 10: birincil tespit sabit-öneki; 'iptal' yedeği yabancı üreticiler için kalır.
        if cancelled() or (error and (error.startswith(IPTAL_ILETISI) or 'durduruldu' in error.lower() or 'iptal' in error.lower())):
            return None,IPTAL_ILETISI

        if ocr is None:
            current=identify_pdf(path,total,cancelled)
            if current.pdf_hash!=native.pdf_hash or current.stat!=native.pdf_stat:
                return None,'PDF kaynak kontrolleri arasında değişti; kısmi harita gösterilmedi.'
        elif (native.pdf_hash!=ocr.pdf_hash or native.pdf_stat!=ocr.pdf_stat or _stat(path)!=native.pdf_stat):
            return None,'PDF kaynak kontrolleri arasında değişti; kısmi harita gösterilmedi.'
        elif (ocr.total!=total or ocr.first!=first or ocr.last!=last or len(ocr.statuses)!=len(native.pages) or
              any(s not in ('ok','empty','failed','pending') for s in ocr.statuses)):
            return None,'OCR sayfa sınırları doğrulanamadı; kısmi harita gösterilmedi.'
        _guard_loaded_identity(loaded_pdf_sha256,checked_snapshot,native)
        if cancelled():return None,IPTAL_ILETISI
    except InterruptedError:return None,IPTAL_ILETISI
    except _LoadedIdentityError as exc:return None,str(exc)+' Kısmi harita gösterilmedi.'
    except (OSError,ValueError,RuntimeError):return None,'PDF kimliği doğrulanamadı veya değişti; kısmi harita gösterilmedi.'
    return Coverage(native,ocr,error or '',loaded_pdf_sha256 is not None),''


def format_result(result,error):
    if error:return 'Yerel PDF/OCR kapsam haritası yapılamadı: '+error+' Yeni OCR ve çevrimiçi istek yapılmadı.',()
    n=result.native;o=result.ocr
    complete=[p for p in n.pages if p.state=='complete']
    empty=[p.page for p in complete if p.nonspace==0]
    short=[p.page for p in complete if 1<=p.nonspace<=SHORT_NONSPACE]
    regular=[p.page for p in complete if p.nonspace>SHORT_NONSPACE]
    partial=[p.page for p in n.pages if p.state=='partial']
    errors=[p.page for p in n.pages if p.state=='error']
    skipped=[p.page for p in n.pages if p.state=='skipped']
    lines=['**PDF metin katmanı ve kayıtlı OCR kapsam haritası — 0 API çağrısı**',
           f'Fiziksel {n.first}–{n.last}; kapsamda {len(n.pages)} / belgede {n.total} sayfa. '
           f'Taranan PDF metni: {n.chars} karakter; sınır sayfa başına {MAX_PAGE_CHARS:,}, toplam {MAX_TOTAL_CHARS:,}.'.replace(',','.'),
           f'**Tam okunan ve boş PDF metni: {len(empty)}** — {index_map._render_ranges(empty)}',
           f'**Tam okunan ve kısa PDF metni (1–{SHORT_NONSPACE} boşluk dışı karakter): {len(short)}** — {index_map._render_ranges(short)}',
           f'**Tam okunan ve {SHORT_NONSPACE} boşluk dışı karakterden uzun PDF metni: {len(regular)}** — {index_map._render_ranges(regular)}',
           f'**PDF metni kısaltılmış: {len(partial)}** — {index_map._render_ranges(partial)}',
           f'**PDF metni okunamayan: {len(errors)}** — {index_map._render_ranges(errors)}',
           f'**Toplam sınır nedeniyle atlanan: {len(skipped)}** — {index_map._render_ranges(skipped)}']
    if o is None:
        lines.append('**OCR dizin durumu bilinmiyor:** '+(result.ocr_error or 'Dizin okunamadı.')+
                     ' OCR sayfalarını işlenmemiş, boş veya hatalı varsaymayın.')
    else:
        states={name:[] for name in ('ok','empty','failed','pending')}
        for page,status in zip(n.pages,o.statuses,strict=True):states[status].append(page.page)
        lines.append(f'**OCR durumu:** kayıtlı {len(states["ok"])}; boş {len(states["empty"])}; '
                     f'hatalı {len(states["failed"])}; işlenmemiş {len(states["pending"])}; '
                     f'kısaltılmış kayıt {len(o.truncated)}. Motor: {o.signature_state}.')
        for label,numbers in [('Boş PDF metni',empty),('Kısa PDF metni',short)]:
            lookup=set(numbers)
            for state,desc in [('pending','OCR işlenmemiş'),('empty','OCR metin üretmemiş'),
                               ('failed','OCR hatalı/atlanan'),('ok','OCR metni kayıtlı')]:
                group=[x for x in states[state] if x in lookup]
                lines.append(f'**{label} + {desc}: {len(group)}** — {index_map._render_ranges(group)}')
    lines.append('**Sınır ve yorum:** Boş/kısa durum yalnız çıkarılmış PDF metin katmanı içindir; '
                 'sayfanın tarama, hatalı veya önemsiz olduğunu kanıtlamaz. Kısaltılmış, okunamayan veya atlanan '
                 'sayfalar boş/kısa gruplarına sokulmaz. Kayıtlı OCR doğru veya eksiksiz olmak zorunda değildir; '
                 'PDF görselini kontrol edin. Yeni OCR, model veya çevrimiçi istek yapılmadı. '
                 'Durum ve sayfa istatistikleri sohbet geçmişine kaydedilebilir ve sonraki normal isteğe eklenebilir; '
                 'kaynak metin gösterilmez.')
    lines.append('Her listede en fazla 30 ardışık aralık gösterilir; daha çok varsa eksik aralık ve sayfa sayısı bildirilir. '
                 'Ayrıntı için “PDF OCR kapsamı: 1-50” gibi en fazla 50 sayfa seçin. '
                 'PDF metni PyMuPDF ile önce çıkarılır, sonra sınır uygulanır; karmaşık sayfalarda süre/bellek ve iptal gecikmesi garanti edilmez.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return '\n\n'.join(lines),()
