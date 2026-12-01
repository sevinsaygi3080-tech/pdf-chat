"""Read-only literal figure/table reference and caption-line candidates.

No images/tables are reconstructed, no source text or retrieval context is
modified, no PDF destination or semantic relationship is inferred as fact.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import time
from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, _LoadedIdentityError, Identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_MAX_PAGES=5000
_MAX_CHARS=500000
_MAX_LINES=50000
_MAX_PAGE_HITS=1000
_MAX_ITEMS=5000
_SHOW_CAPTIONS=12
_SHOW_REFS=5
_KIND=r'(?:Şekil|Sekil|Figure|Fig\.?|Tablo|Çizelge|Table|Grafik|Chart)'
_NUMBER=r'[0-9]{1,4}(?:[.\-–][0-9]{1,4}){0,4}(?:[a-z])?'
_MENTION=re.compile(r'(?<!\w)('+_KIND+r')\s+('+_NUMBER+r')(?![\w]|[.\-–][0-9])',re.I)
_CAPTION=re.compile(r'^\s*('+_KIND+r')\s+('+_NUMBER+r')(?![\w]|[.\-–][0-9])(?:[.:]\s+|\s+)([^\n]{4,})$',re.I)
_LEADER=re.compile(r'(?:\.\s*){4,}|[…\.]{4,}')

@dataclass(frozen=True)
class Hit:
    key:tuple[str,str]
    page:int
    text:str
    kind:str  # caption | reference

@dataclass(frozen=True)
class CrossReferences:
    total:int
    captions:tuple[Hit,...]
    references:tuple[Hit,...]
    skipped:tuple[int,...]
    overflow_caption:int
    overflow_reference:int
    leader_lines:int
    elapsed:float
    identity_known:bool=True


def _kind(s):
    k=s.rstrip('.').casefold().replace('i\u0307','i')
    return 'figure' if k in ('fig','figure') else k


def _key(m):return (_kind(m.group(1)),m.group(2).casefold())


def parse_query(value):
    m=_MENTION.fullmatch(value.strip())
    return _key(m) if m else None


def _short(s,n=250):
    s=' '.join(s.split())
    return s[:n]+('… [kısaltıldı]' if len(s)>n else '')


def _scan_page(raw,page,query,*,check=lambda:None):
    if len(raw)>_MAX_CHARS or raw.count('\n')>_MAX_LINES:raise ValueError('page limit')
    caps=[];refs=[];leaders=0;total=0
    for index,line in enumerate(raw.splitlines()):
        if index%64==0:check()
        if _LEADER.search(line):
            # A dotted-leader line may be a list entry or an unrelated ellipsis.
            # It is suppressed from both categories, not asserted to be a list.
            if any(query is None or _key(hit)==query for hit in _MENTION.finditer(line)):leaders+=1
            continue
        m=_CAPTION.fullmatch(line)
        if m and m.group(3).lstrip()[:1].isupper():
            k=_key(m)
            if query is None or k==query:
                caps.append(Hit(k,page,_short(line),'caption'));total+=1
        else:
            for m in _MENTION.finditer(line):
                k=_key(m)
                if query is not None and k!=query:continue
                lo=max(0,m.start()-100);hi=min(len(line),m.end()+100)
                snippet=('…' if lo else '')+_short(line[lo:hi],230)+('…' if hi<len(line) else '')
                refs.append(Hit(k,page,snippet,'reference'));total+=1
                if total>_MAX_PAGE_HITS:raise ValueError('page hit limit')
        if total>_MAX_PAGE_HITS:raise ValueError('page hit limit')
    return caps,refs,leaders


def scan_pdf(path,expected=0,query=None,*,cancelled=lambda:False,progress=lambda _:None,
             loaded_pdf_sha256=None,snapshot_current=lambda:True):
    start=time.monotonic()
    if not path or not Path(path).is_file():return None,'Etkin PDF dosyasına erişilemiyor.'
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği gönderme taramasından önce doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        import fitz
        from pdfchat_page_numbering import _stat_key
        before=_stat_key(path);digest=_hash_file(path,cancelled)
        if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; adaylar kullanılmadı. Belgeyi yeniden açın.')
        ident=Identity(digest,before,expected)
        def check():
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        check();caps=[];refs=[];skipped=[];oc=orr=leaders=0
        with fitz.open(path) as doc:
            total=len(doc)
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:return None,'PDF açılamadı veya şifreli.'
            if not total or total>_MAX_PAGES:return None,'Belge boş veya 5.000 sayfa sınırını aşıyor.'
            if expected and total!=expected:return None,'PDF ve yüklü metnin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            for i in range(total):
                check()
                if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; adaylar kullanılmadı. Belgeyi yeniden açın.')
                progress(f'Gönderme taraması: fiziksel sayfa {i+1}/{total}')
                check()
                try:
                    text=doc[i].get_text('text') or ''
                    check()
                    if not text.strip():
                        skipped.append(i+1);continue
                    a,b,count=_scan_page(text,i+1,query,check=check);leaders+=count
                    check()
                except (InterruptedError,_LoadedIdentityError):raise
                except Exception:
                    skipped.append(i+1);continue
                for x in a:
                    if len(caps)<_MAX_ITEMS:caps.append(x)
                    else:oc+=1
                for x in b:
                    if len(refs)<_MAX_ITEMS:refs.append(x)
                    else:orr+=1
        check()
        progress('PDF kimliği gönderme taraması sonrasında yeniden doğrulanıyor')
        check()
        if _stat_key(path)!=before or _hash_file(path,cancelled)!=digest or _stat_key(path)!=before:
            raise RuntimeError('PDF tarama sırasında değişti; adaylar kullanılmadı. Belgeyi yeniden açın.')
        check()
        return CrossReferences(total,tuple(caps),tuple(refs),tuple(skipped),oc,orr,leaders,time.monotonic()-start,loaded_pdf_sha256 is not None),''
    except InterruptedError:return None,'İşlem durduruldu; kısmi gönderme raporu gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:return None,str(exc)[:220]+' Gönderme adayları gösterilmedi.'
    except Exception as exc:return None,f'Yerel gönderme taraması yapılamadı ({type(exc).__name__}).'


def format_crossrefs(result,error='',query_text=''):
    title='**Şekil/tablo gönderme adayları — 0 API çağrısı**\n\n'
    if error:return title+error,()
    if result is None:return title+'Yerel tarama yapılamadı.',()
    caps=defaultdict(list);refs=defaultdict(list)
    for x in result.captions:caps[x.key].append(x)
    for x in result.references:refs[x.key].append(x)
    sources=set();lines=[f'Fiziksel sayfa: {result.total}; yerel tarama: {result.elapsed:.1f} sn.'+
                       (f' Tam etiket süzgeci: {_short(query_text,100)}.' if query_text else ''),
       'Bu bir metin katmanı desen taramasıdır. Etiket satırı, şekil/tablo varlığını veya doğruluğunu kanıtlamaz. '
       'Aynı tür ve numaralı metin geçişleri gönderme olabilir; ilişki, aynı belge bölümü ve içerik doğrulanmadı. '
       'Tekillik yalnızca tespit edilen adaylar arasında geçerlidir.\n'
       'Figure ve Fig. aynı İngilizce tür kabul edilir; diller arası tür eşlenmez. '
       'Numaranın harf eki ve ayraçları korunur; 1.2, 1.20, 1-2 ve 1.2a farklıdır. '
       'Çizgili, çizgisiz, görsel veya çok sayfalı tablolar/şekiller yeniden kurulmaz; yeni OCR yapılmaz.']
    if result.skipped:
        lines.append(f'Boş veya taranamayan sayfa: {len(result.skipped)}; ilk sayfalar: '+', '.join(map(str,result.skipped[:30]))+'.')
    if result.overflow_caption or result.overflow_reference:
        lines.append(f'Aday sınırı nedeniyle saklanamayan etiket: {result.overflow_caption}; metin geçişi: {result.overflow_reference}.')
    if result.leader_lines:
        lines.append(f'Noktalı çizgi içeren ve göz ardı edilen etiket/geçiş satırı: {result.leader_lines}; bunlar içindekiler veya gerçek gönderme olabilir.')
    inhibit=bool(result.skipped or result.overflow_caption)
    if inhibit:lines.append('Eksik taranan sayfa veya etiket sınırı nedeniyle tekillik varsayılmadı; geçişler etiketlere bağlanmadı.')
    lines.append(f'Metin geçişi adayı: {len(result.references)} (saklanan). İlk {_SHOW_CAPTIONS} etiket ve en fazla {_SHOW_REFS} ilişkili geçiş gösterilir; diğerleri tam etiket süzgeciyle aranabilir.')
    lines.append(f'Etiket satırı adayı: {len(result.captions)} (saklanan; ilk {_SHOW_CAPTIONS}).')
    for c in result.captions[:_SHOW_CAPTIONS]:
        sources.add(c.page);lines.append(f'- Fiziksel sayfa {c.page}: {c.text}')
        if len(caps[c.key])!=1:
            lines.append('  Aynı tür ve numarada birden fazla etiket adayı var; geçişler bağlanmadı.')
        elif inhibit:
            lines.append('  Tekillik değerlendirilemedi; geçişler bağlanmadı.')
        elif c.key in refs:
            lines.append(f'  Aynı tür ve numarada metin geçiş adayları: {len(refs[c.key])} (saklanan; ilk {_SHOW_REFS}):')
            for r in refs[c.key][:_SHOW_REFS]:
                sources.add(r.page);lines.append(f'  - Fiziksel sayfa {r.page}: {r.text}')
        else:lines.append('  Aynı tür ve numarada metin geçişi adayı bulunmadı.')
    # Separate unlinked reference list preserves evidence even when captions are
    # duplicated, the page was skipped, or no caption was recognized.
    dangling=[r for r in result.references if inhibit or len(caps[r.key])!=1]
    lines.append(f'Eşleştirilmemiş metin geçişi adayı: {len(dangling)} (ilk {_SHOW_CAPTIONS}); eşleşmemesi hedefin olmadığı anlamına gelmez.')
    for r in dangling[:_SHOW_CAPTIONS]:
        sources.add(r.page);lines.append(f'- Fiziksel sayfa {r.page}: {r.text}')
    lines.append('Satır başındaki normal cümle veya liste girdisi etiket, kaynakça geçişi gönderme sanılabilir. '
                 'Bölüm sınırları, çok satırlı etiketler, farklı numara biçimleri ve görüntü içindeki yazılar kaçabilir. '
                 'PDF yükleme öncesinde değişmiş olabilir. Hiç aday çıkmaması belge içinde şekil/tablo bulunmadığı anlamına gelmez.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return title+'\n\n'.join(lines),tuple(sorted(sources))
