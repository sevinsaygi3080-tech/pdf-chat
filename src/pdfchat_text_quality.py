"""Bounded diagnostics for extraction characters; never infer replacements.

Private-use characters can be legitimate glyphs (including math and bullets).
U+FFFD can be literal or an extraction substitute. Source text is unchanged.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import re

MAX_PAGES=5000
MAX_PAGE_CHARS=500_000
MAX_TOTAL_CHARS=10_000_000
MAX_CODES=12
MAX_SHOWN=20
_SPECIAL=re.compile('[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd\ufffd]')

@dataclass(frozen=True)
class PageQuality:
    page:int
    word_private:int
    isolated_private:int
    replacement:int
    codes:tuple[tuple[str,int],...]
    other_codes:int
    sample:str

@dataclass(frozen=True)
class Quality:
    total:int
    scanned:int
    skipped:int
    first_skipped:tuple[int,...]
    empty:int
    first_empty:tuple[int,...]
    pages:tuple[PageQuality,...]
    chars:int


def _code(ch):return f'U+{ord(ch):04X}'


def _context(s,pos):
    a=max(0,pos-32);b=min(len(s),pos+33)
    sample=' '.join(s[a:b].split())
    # Make otherwise invisible/ambiguous code points explicit, only in the
    # report excerpt; no mutation of the PDF or loaded/indexed text occurs.
    sample=_SPECIAL.sub(lambda m:'['+_code(m.group())+']',sample)
    return ('…' if a else '')+sample+('…' if b<len(s) else '')


def scan_pages(pages:list[str],examples=True,*,check=lambda:None,progress=lambda _:None):
    scanned=0;skipped=0;first_skipped=[];empty=0;first_empty=[];chars=0;result=[]
    for page_no,page in enumerate(pages,1):
        check();progress(f'Karakter denetimi: fiziksel sayfa {page_no}/{len(pages)}');check()
        if (page_no>MAX_PAGES or len(page)>MAX_PAGE_CHARS or chars+len(page)>MAX_TOTAL_CHARS):
            skipped+=1
            if len(first_skipped)<30:first_skipped.append(page_no)
            continue
        if not page.strip() or page.strip() in ('[OCR hatası]','[boş sayfa]'):
            empty+=1
            if len(first_empty)<30:first_empty.append(page_no)
            continue
        chars+=len(page);scanned+=1
        word=isolated=replacement=other=0;codes=Counter();sample='';fallback=''
        for index,m in enumerate(_SPECIAL.finditer(page)):
            if index%64==0:check()
            ch=m.group();pos=m.start()
            adjacent=(pos>0 and page[pos-1].isalnum()) or (pos+1<len(page) and page[pos+1].isalnum())
            if ch=='\ufffd':replacement+=1;important=True
            elif adjacent:word+=1;important=True
            else:isolated+=1;important=False
            if examples:
                code=_code(ch)
                if code in codes or len(codes)<MAX_CODES:codes[code]+=1
                else:other+=1
                if important and not sample:sample=_context(page,pos)
                elif not fallback:fallback=_context(page,pos)
        if word or isolated or replacement:
            result.append(PageQuality(page_no,word,isolated,replacement,
                                      tuple(codes.most_common()),other,sample or fallback))
    check()
    return Quality(len(pages),scanned,skipped,tuple(first_skipped),empty,tuple(first_empty),tuple(result),chars)


def warning(result:Quality):
    affected=[p for p in result.pages if p.word_private or p.replacement]
    if not affected and not result.skipped:return ''
    parts=[]
    if affected:
        names=', '.join(str(p.page) for p in affected[:20])
        more=f' ve {len(affected)-20} sayfa daha' if len(affected)>20 else ''
        wp=sum(p.word_private for p in affected);rep=sum(p.replacement for p in affected)
        parts.append(f'{len(affected)} fiziksel sayfanın yüklü metninde '
                     f'sözcüğe/sayıya bitişik {wp} özel kullanım kodu ve {rep} U+FFFD karakteri '
                     f'bulundu (ilk sayfalar: {names}{more}). Bu karakterler bazı aramaları veya '
                     'yanıtları etkileyebilir; simge veya matematikte meşru da olabilir. '
                     'Otomatik karakter düzeltmesi yapılmadı; PDF görselini kontrol edin.')
    if result.skipped:
        parts.append(f'Karakter taraması {result.skipped} sayfada boyut/sayfa sınırı nedeniyle yapılamadı; '
                     'eksik tarama kusursuz metin anlamına gelmez.')
    return '**Karakter uyarısı:** '+' '.join(parts)


def format_quality(result:Quality, *, check=lambda:None):
    check()
    parts=['**Yerel karakter denetimi — 0 API çağrısı**',
           'Kaynak yalnız uygulamada yüklü metindir; disk PDF dosyasının mevcut durumu bu işlemde kontrol edilmez.',
           f'Fiziksel sayfa: {result.total}; metni taranan: {result.scanned}; boş/OCR hatalı: {result.empty}; sınır nedeniyle atlanan: {result.skipped}.',
           'Bu rapor yüklü çıkarılmış/OCR metnindeki U+FFFD ve özel kullanım alanı (PUA) karakterlerini sayar. '
           'PUA geçerli simge, yazı tipi glifi veya matematik olabilir; U+FFFD de özellikle yazılmış olabilir. '
           'Herhangi bir karakterin gerçek karşılığı veya hata olduğu otomatik varsayılmaz; metin değiştirilmez.',
           'Sözcük/sayı bitişikliği yalnız yakın karakterlere bakar; görsel PDF, font eşlemesi veya OCR doğrulaması değildir. '
           'Bu karakterler aramada ve API yanıtlarında kayıp/karışıklık yaratabilir. Sonuç yokluğu eksiksiz metin veya doğru sıra kanıtı değildir.']
    if result.empty:
        parts.append('Boş veya OCR hatalı ilk fiziksel sayfalar: '+', '.join(map(str,result.first_empty))+'.')
    if result.skipped:
        parts.append('Sınır nedeniyle atlanan ilk fiziksel sayfalar: '+', '.join(map(str,result.first_skipped))+'.')
    word=isolated=replacement=0
    for index,p in enumerate(result.pages):
        if index%64==0:check()
        word+=p.word_private;isolated+=p.isolated_private;replacement+=p.replacement
    parts.append(f'Taranan metinde sözcüğe/sayıya bitişik PUA: {word}; '
                 f'diğer PUA: {isolated}; '
                 f'U+FFFD: {replacement}. '
                 f'Özel kullanım veya U+FFFD adayı bulunan sayfa: {len(result.pages)} (ilk {MAX_SHOWN}).')
    sources=[]
    for p in result.pages[:MAX_SHOWN]:
        sources.append(p.page)
        code=', '.join(f'{name}: {count}' for name,count in p.codes)
        if p.other_codes:code+=f'; başka kodların {p.other_codes} geçişi'
        parts.append(f'- Fiziksel sayfa {p.page}: sözcüğe/sayıya bitişik PUA {p.word_private}, '
                     f'diğer PUA {p.isolated_private}, U+FFFD {p.replacement}. Kodlar: {code or "belirtilmedi"}.'+
                     (f' Örnek çevre: {p.sample}' if p.sample else ''))
    check()
    return '\n\n'.join(parts),tuple(sources)
