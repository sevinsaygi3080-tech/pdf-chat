"""Read-only evidence for contents pages and explicitly embedded PDF links.

Nothing infers a physical page from a number printed in the contents. PDF
links and text are candidates and may be stale or wrong in the source file.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import math
import re
import time
from pdfchat_ocr_index import _hash_file, _guard_loaded_identity, _LoadedIdentityError, Identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_MAX_PAGES=5000
_MAX_TEXT=500000
_MAX_LINES=50000
_MAX_LINKS_PAGE=10000
_MAX_STORED=5000
_MAX_SHOWN=12
# Aday 10: 'İÇİNDEKİLER 1' gibi yanında sayfa numarası taşıyan başlıklar da
# yakalanır; yalnız tek-başına satır olma şartı korunur.
_HEAD=re.compile(r'^(?:içindekiler|içerik|contents|table of contents|sommaire|inhalt)[\s.:]*\d{0,4}[\s.:]*$',re.I)


def _adli_hedef_coz(dest: dict, adlar: dict):
    """LINK_NAMED hedefini belge ad-tablosundan sayfaya çevirir (0-tabanlı).

    PyMuPDF adlandırılmış bağlantılarda 'page' anahtarını çoğu zaman vermez;
    doc.resolve_names() (varsa) ad→{'page': n} tablosunu sağlar. Çözülemezse
    None — 'hedef fiziksel sayfa çözülemedi' dürüst kalır.
    """
    sayfa = dest.get("page")
    if isinstance(sayfa, int) and not isinstance(sayfa, bool):
        return sayfa
    ad = dest.get("nameddest") or dest.get("name")
    if not ad or not isinstance(adlar, dict):
        return None
    kayit = adlar.get(ad)
    if isinstance(kayit, dict):
        deger = kayit.get("page")
        if isinstance(deger, int) and not isinstance(deger, bool):
            return deger
    return None

@dataclass(frozen=True)
class ContentsPage:
    page:int
    heading:str
    lines:tuple[str,...]

@dataclass(frozen=True)
class Link:
    page:int
    target:int | None
    excerpt:str
    kind:str

@dataclass(frozen=True)
class Outline:
    depth:int
    title:str
    target:int | None

@dataclass(frozen=True)
class Navigation:
    total:int
    contents:tuple[ContentsPage,...]
    links:tuple[Link,...]
    outlines:tuple[Outline,...]
    text_skipped:tuple[int,...]
    link_skipped:tuple[int,...]
    outlines_error:bool
    overflow:int
    elapsed:float
    identity_known:bool=True
    outline_kayma:int=0  # aday 10: yer imi hedefi ↔ yazılı sayfa uyumsuzluk sayısı


def _short(s,n=240):
    s=' '.join(str(s).split())
    return s[:n]+('… [kısaltıldı]' if len(s)>n else '')


def _rectangle(words,link):
    import fitz
    try:
        rect=fitz.Rect(link['from'])
        if rect.is_empty or rect.is_infinite or not all(math.isfinite(v) for v in rect):return ''
        # Words are selected geometrically, not semantic link labels. A box
        # can include neighboring words, and partly covered words can be lost.
        return _short(' '.join(w[4] for w in words if len(w)>=5 and
                      rect.x0 <= (w[0]+w[2])/2 <= rect.x1 and
                      rect.y0 <= (w[1]+w[3])/2 <= rect.y1),160)
    except Exception:
        return ''


def scan_navigation(path, expected=0, *, cancelled=lambda:False,progress=lambda _:None,
                    loaded_pdf_sha256=None,snapshot_current=lambda:True):
    start=time.monotonic()
    if not path or not Path(path).is_file():return None,'Etkin PDF dosyasına erişilemiyor.'
    try:
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği gezinme taramasından önce doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        import fitz
        from pdfchat_page_numbering import _stat_key
        before=_stat_key(path);digest=_hash_file(path,cancelled)
        if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
        ident=Identity(digest,before,expected)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError()
        contents=[];links=[];outlines=[];text_skip=[];link_skip=[];overflow=0;outline_error=False;outline_kayma=0
        with fitz.open(path) as doc:
            n=len(doc)
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:return None,'PDF açılamadı veya şifreli.'
            if not n or n>_MAX_PAGES:return None,'Belge boş veya 5.000 sayfa sınırını aşıyor.'
            if expected and n!=expected:return None,'PDF ve yüklü metnin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            adlar={}
            _coz=getattr(doc,'resolve_names',None)
            if _coz is not None:
                try:adlar=_coz() or {}
                except Exception:adlar={}
            progress('PDF yer imleri okunuyor')
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            try:
                for offset,item in enumerate(doc.get_toc(simple=False)):
                    if offset%50==0:
                        if cancelled():raise InterruptedError()
                        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                    if len(item)<3:continue
                    depth,title,pg=item[:3]
                    if not isinstance(depth,int) or isinstance(depth,bool) or not isinstance(pg,int) or isinstance(pg,bool):continue
                    dest=item[3] if len(item)>3 and isinstance(item[3],dict) else {}
                    hedef=_adli_hedef_coz(dest,adlar) if dest.get('kind')==fitz.LINK_NAMED else dest.get('page')
                    local=dest.get('kind') in (fitz.LINK_GOTO,fitz.LINK_NAMED) and isinstance(hedef,int) and not isinstance(hedef,bool) and hedef==pg-1
                    if isinstance(hedef,int) and not isinstance(hedef,bool) and hedef!=pg-1:outline_kayma+=1
                    if len(outlines)<_MAX_STORED:outlines.append(Outline(depth,_short(title,160),pg if local and 1<=pg<=n else None))
                    else:overflow+=1
            except (InterruptedError,_LoadedIdentityError):raise
            except Exception:outline_error=True;outlines=[]
            if cancelled():raise InterruptedError()
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
            for idx in range(n):
                if cancelled():raise InterruptedError()
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                if _stat_key(path)!=before:raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
                progress(f'PDF gezinme taraması: fiziksel sayfa {idx+1}/{n}')
                if cancelled():raise InterruptedError()
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                page=doc[idx]
                try:
                    raw=page.get_text('text')
                    if len(raw)>_MAX_TEXT or raw.count('\n')>_MAX_LINES:raise ValueError('limit')
                    all_lines=raw.splitlines()
                    hits=[i for i,v in enumerate(all_lines) if _HEAD.fullmatch(v.strip())]
                    if hits:
                        pos=hits[0]
                        # Literal lines only; title/page numbers are never joined.
                        visible=tuple(_short(line,200) for line in all_lines[pos+1:] if line.strip())[:20]
                        if len(contents)<_MAX_STORED:contents.append(ContentsPage(idx+1,_short(all_lines[pos],80),visible))
                        else:overflow+=1
                except Exception:text_skip.append(idx+1)
                if cancelled():raise InterruptedError()
                _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                try:
                    candidates=page.get_links()
                    if len(candidates)>_MAX_LINKS_PAGE:raise ValueError('limit')
                    internal=[x for x in candidates if x.get('kind') in (fitz.LINK_GOTO,fitz.LINK_NAMED)]
                    words=page.get_text('words') if internal and len(links)<_MAX_STORED and not page.rotation%360 else []
                    if len(words)>30000:words=[]
                    for offset,link in enumerate(internal):
                        if offset%50==0:
                            if cancelled():raise InterruptedError()
                            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
                        kind=link.get('kind')
                        # URI, remote files, launches and executable actions are
                        # intentionally never followed or reported as internal.
                        if kind not in (fitz.LINK_GOTO,fitz.LINK_NAMED):continue
                        dst=_adli_hedef_coz(link,adlar) if link.get('kind')==fitz.LINK_NAMED else link.get('page');valid=isinstance(dst,int) and not isinstance(dst,bool) and 0<=dst<n
                        if len(links)<_MAX_STORED:
                            links.append(Link(idx+1,dst+1 if valid else None,_rectangle(words,link),
                                              'doğrudan' if kind==fitz.LINK_GOTO else 'adlandırılmış'))
                        else:overflow+=1
                except (InterruptedError,_LoadedIdentityError):raise
                except Exception:link_skip.append(idx+1)
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        progress('PDF kimliği gezinme taraması sonrasında yeniden doğrulanıyor')
        if cancelled():raise InterruptedError()
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if _stat_key(path)!=before or _hash_file(path,cancelled)!=digest or _stat_key(path)!=before:
            raise RuntimeError('PDF tarama sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if cancelled():raise InterruptedError()
        return Navigation(n,tuple(contents),tuple(links),tuple(outlines),tuple(text_skip),tuple(link_skip),outline_error,overflow,time.monotonic()-start,loaded_pdf_sha256 is not None,outline_kayma),''
    except InterruptedError:return None,'İşlem durduruldu; kısmi gezinme raporu gösterilmedi.'
    except (OSError,ValueError,RuntimeError) as exc:return None,str(exc)[:220]+' Gezinme raporu gösterilmedi.'
    except Exception as exc:return None,f'Yerel PDF gezinme taraması yapılamadı ({type(exc).__name__}).'


def format_navigation(result,error='',mode='contents'):
    title='**PDF içindekiler ve iç bağlantı adayları — 0 API çağrısı**\n\n'
    if error:return title+error,()
    if result is None:return title+'Tarama yapılamadı.',()
    sources=set();lines=[f'Fiziksel sayfa: {result.total}; yerel tarama: {result.elapsed:.1f} sn.',
        'Başlık, satır ve bağlantı çevresi PDF metin katmanından adaydır. Basılı sayfa sayıları fiziksel PDF sırası veya PDF etiketi olarak yorumlanmaz. Hiçbir hedefe otomatik gidilmez.',
        'PDF dosyasında saklanan bağlantı hedefi gösterilir; hedefin doğru, ilgili veya görünür olduğu doğrulanmaz. Bağlantı çevresi dikdörtgeni komşu satırları içerebilir. Harici bağlantılar açılmaz.']
    if result.text_skipped:lines.append(f'Metin taranamayan sayfa: {len(result.text_skipped)}; ilk: '+', '.join(map(str,result.text_skipped[:30]))+'.')
    if result.link_skipped:lines.append(f'Bağlantısı taranamayan sayfa: {len(result.link_skipped)}; ilk: '+', '.join(map(str,result.link_skipped[:30]))+'.')
    if result.outlines_error:lines.append('PDF yer imleri okunamadı.')
    if getattr(result,'outline_kayma',0):lines.append(f'{result.outline_kayma} yer imi hedef sayfası, içindekilerdeki yazılı sayfa ile tutuşmuyor; kayıt olduğu gibi gösterilir.')
    if result.overflow:lines.append(f'Aday sınırı nedeniyle en az {result.overflow} öğe saklanamadı.')
    lines.append(f'İçindekiler başlık adayı bulunan sayfa: {len(result.contents)} (ilk {_MAX_SHOWN}).')
    for c in result.contents[:_MAX_SHOWN]:
        sources.add(c.page);lines.append(f'- Fiziksel sayfa {c.page}, başlık adayı: {c.heading}'+
                ('\n  Sonraki metin satırları (ilk 8, birleştirilmedi): '+ ' | '.join(c.lines[:8]) if c.lines else ''))
    lines.append(f'PDF yer imi kaydı: {len(result.outlines)} (ilk {_MAX_SHOWN}).')
    for o in result.outlines[:_MAX_SHOWN]:
        if o.target:sources.add(o.target)
        lines.append(f'- Düzey {o.depth}: {o.title} → '+(f'PDF hedefi fiziksel sayfa {o.target}' if o.target else 'hedef fiziksel sayfa çözülemedi'))
    shown=list(result.links) if mode=='links' else [link for link in result.links if link.page in {c.page for c in result.contents}]
    lines.append(f'PDF iç veya adlandırılmış bağlantı kaydı: {len(result.links)} (saklanan); '+ ('tüm belgeden' if mode=='links' else 'yalnız başlık adayı olan sayfalardan') +f' gösterilen aday: {min(len(shown),_MAX_SHOWN)}/{len(shown)}.')
    for link in shown[:_MAX_SHOWN]:
        sources.add(link.page)
        if link.target:sources.add(link.target)
        lines.append(f'- Kaynak fiziksel sayfa {link.page}; {link.kind} bağlantı → '+
                     (f'PDF hedefi fiziksel sayfa {link.target}' if link.target else 'hedef fiziksel sayfa çözülemedi')+
                     (f'; dikdörtgen çevresindeki metin adayı: {link.excerpt}' if link.excerpt else '; metin çevresi çıkarılamadı'))
    lines.append('Boş veya taranmış sayfalar, farklı diller/biçimler, kırılmış metin ve PDF görüntüsündeki ancak metin katmanında olmayan yazılar kaçabilir. Aday yokluğu içerik veya bağlantı bulunmadığını kanıtlamaz. PDF yükleme öncesinde değişmiş olabilir.')
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return title+'\n\n'.join(lines),tuple(sorted(sources))
