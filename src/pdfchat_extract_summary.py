"""Deterministic offline, page-balanced extractive summary (no generative model)."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import math
import re

_STOP=set('ve veya ile bir bu şu o da de için ama ancak gibi daha çok olan olarak kadar sonra önce ise ne mi mı mü mu ya hem ki en tüm bütün belge kitap sayfa özet özetle özeti özetini çıkar çıkarır ver anlat hakkında konusu ana temel önemli nedir neler nelerdir the and for with from this that are was were have has is of in on a an to it its as by at or be not'.split())
_WORD=re.compile(r'[^\W\d_]{3,}',re.UNICODE)
_SENT=re.compile(r'(?<=[.!?])\s+|\n{2,}')

@dataclass(frozen=True)
class Selection:
    entries: tuple[tuple[int,str], ...]
    represented: tuple[int, ...]
    omitted: tuple[int, ...]
    empty: tuple[int, ...]
    total_pages: int
    original_chars: int
    selection_chars: int
    scoring: str
    dropped_long: int
    @property
    def context(self):
        return '\n\n'.join(f'[Sayfa {page}] {text}' for page,text in self.entries)


def physical_pages(text: str, expected: int) -> list[str]:
    if expected<=0: raise ValueError('Fiziksel sayfa sayısı bilinmiyor.')
    marks=list(re.finditer(r'--- Sayfa (\d+) ---',text))
    if marks:
        if text[:marks[0].start()].strip() or [int(m.group(1)) for m in marks] != list(range(1,expected+1)):
            raise ValueError('Fiziksel sayfa sınırları doğrulanamadı; yanlış kaynak gösterilmedi.')
        return [text[m.end():marks[i+1].start() if i+1<len(marks) else len(text)].strip(' \t\r\n\f') for i,m in enumerate(marks)]
    pages=text.split('\f') if '\f' in text else [text]
    if len(pages)!=expected: raise ValueError('Fiziksel sayfa sınırları doğrulanamadı; yanlış kaynak gösterilmedi.')
    return [p.strip() for p in pages]


def _noop(*_args):
    pass


def _checked(items,check):
    if check is _noop:
        yield from items
        return
    for index,item in enumerate(items):
        if index%128==0:check()
        yield item


def _tokens(s, *, check=_noop):
    text=s.translate(str.maketrans({'I':'ı','İ':'i'})).lower()
    if check is _noop:
        return [w for w in _WORD.findall(text) if w not in _STOP]
    return [m.group() for m in _checked(_WORD.finditer(text),check) if m.group() not in _STOP]


def select_summary(pages: list[str], max_chars: int, query: str='', bm25_index=None, spacy_nlp=None,
                   *, check=_noop, progress=_noop) -> Selection:
    check()
    if not pages or max_chars<500: raise ValueError('Özet bütçesi veya sayfa verisi geçersiz.')
    empty=tuple(i+1 for i,p in _checked(enumerate(pages),check) if not p.strip() or p.strip()=='[OCR hatası]')
    empty_set=set(empty);words=Counter()
    for i,p in enumerate(pages):
        check();progress(f'Yerel özet sözcük sıklığı: fiziksel sayfa {i+1}/{len(pages)}');check()
        if i+1 not in empty_set:words.update(_tokens(p,check=check))
    check()
    if not words: raise ValueError('Özetlenecek çıkarılmış metin yok; OCR gerekebilir.')
    highest=max(words.values()); query_words=set(_tokens(query,check=check)); candidates={}; dropped_long=0
    pseudo=' '.join(w for w,_ in words.most_common(16))
    ranked=[]; scorer='yerel kelime sıklığı'
    if bm25_index is not None and hasattr(bm25_index,'get_top_chunks'):
        try:
            ranked=bm25_index.get_top_chunks(' '.join(query_words) or pseudo, top_k=200) or []
            check()
            if ranked: scorer='BM25 ve yerel kelime sıklığı'
        except Exception:
            check()
            ranked=[]
    # Existing ready paragraph index can boost a sentence; it never excludes pages.
    bm_text={}
    for row in _checked(ranked,check):
        if len(row)>=4:
            try: p=int(row[1])+1; bm_text.setdefault(p,[]).append(str(row[3]).lower())
            except (ValueError,TypeError): continue
    spacy_used=False
    for i,p in enumerate(pages):
        check();progress(f'Yerel özet cümle seçimi: fiziksel sayfa {i+1}/{len(pages)}');check()
        if i+1 in empty_set: continue
        rows=[]
        sentences=None
        if spacy_nlp is not None:
            try:
                doc=spacy_nlp(p);check()
                sentences=[part for sent in _checked(doc.sents,check) for part in re.split(r'\n{2,}',sent.text)]
                check();spacy_used=True
            except Exception:
                check()
                sentences=None
        if sentences is None: sentences=_SENT.split(p)
        for order,s in _checked(enumerate(sentences),check):
            s=' '.join(s.split()).strip()
            s=re.sub(r'^#{1,6}\s*','',s)
            if len(s)<35 or len(_tokens(s,check=check))<3: continue
            if len(s)>750: dropped_long+=1; continue
            ts=_tokens(s,check=check)
            if not ts: continue
            freq=sum(math.log1p(words[w])/math.log1p(highest) for w in set(ts))/math.sqrt(len(set(ts)))
            relevance=sum(1 for w in set(ts) if w in query_words)
            boost=1.2 if any(s.lower() in chunk for chunk in bm_text.get(i+1,[])) else 0
            score=freq+relevance*2+boost+(0.25 if order==0 else 0)
            rows.append((score,order,s))
        if rows: candidates[i+1]=sorted(rows,key=lambda x:(-x[0],x[1]))
        check()
    if not candidates: raise ValueError('Yeterli uzunlukta çıkarılmış cümle bulunamadı; OCR veya sayfa gösterimi denenebilir.')
    if spacy_used: scorer += ' + spaCy cümleleri'
    # Balanced first pass through uniformly distributed page slots, then fill.
    all_pages=sorted(candidates)
    slots=max(1,min(len(all_pages),max_chars//220))
    if slots==1:
        indices=[len(all_pages)//2]
    else:
        indices=sorted(set(round(j*(len(all_pages)-1)/(slots-1)) for j in range(slots)))
    # Visiting sorted slots exhausts the budget on the beginning of documents
    # when real sentences are longer than the assumed 220 characters. Visit
    # endpoints first, then recursively subdivide gaps breadth-first instead.
    if len(indices) > 1:
        from collections import deque
        positions=[0,len(indices)-1]
        pending=deque([(0,len(indices)-1)])
        while pending:
            check()
            left,right=pending.popleft()
            mid=(left+right)//2
            if mid<=left or mid>=right:
                continue
            positions.append(mid)
            pending.append((left,mid));pending.append((mid,right))
        indices=[indices[i] for i in positions]
    selected_pages={all_pages[j] for j in indices}
    order=[all_pages[j] for j in indices]+[p for p in _checked(all_pages,check) if p not in selected_pages]
    selected=[]; seen=set(); used=0; taken=Counter()
    for _rank in (0,1):
        for p in _checked(order,check):
            rows=candidates[p]
            for _,position,s in _checked(rows,check):
                fingerprint=' '.join(s.casefold().split())
                item_len=len(s)+len(str(p))+12
                if not fingerprint or fingerprint in seen or used+item_len>max_chars: continue
                selected.append((p,position,s)); seen.add(fingerprint); used+=item_len; taken[p]+=1
                break
    check()
    selected.sort(key=lambda x:(x[0],x[1]))
    if not selected: raise ValueError('Bütçeye sığan cümle bulunamadı.')
    represented=tuple(sorted(taken)); omitted=tuple(i for i in _checked(range(1,len(pages)+1),check) if i not in taken and i not in empty_set)
    entries=tuple((p,s) for p,_,s in selected)
    check()
    return Selection(entries,represented,omitted,empty,len(pages),sum(len(p) for p in _checked(pages,check)),sum(len(s) for _,s in entries),scorer,dropped_long)


def ranges(seq):
    seq=sorted(set(seq))
    if not seq:return 'yok'
    out=[]; a=b=seq[0]
    for n in seq[1:]:
        if n==b+1:b=n
        else:out.append(str(a) if a==b else f'{a}-{b}');a=b=n
    out.append(str(a) if a==b else f'{a}-{b}')
    return ', '.join(out)


def scope_text(s: Selection) -> str:
    result=(f'**Seçilen cümlelerle temsil edilen sayfalar:** {ranges(s.represented)} ({len(s.represented)}/{s.total_pages}).\n\n'
            f'**Seçim bulunmayan sayfalar:** {ranges(s.omitted)}. **Boş/metni çıkarılamayan sayfalar:** {ranges(s.empty)}.\n\n'
            f'**Seçilen metin:** {s.selection_chars:,} / {s.original_chars:,} çıkarılmış karakter; yöntem: {s.scoring}.')
    if s.dropped_long: result+=f' Çok uzun {s.dropped_long} cümle adayı seçime alınmadı.'
    return result+'\n\nSayfa temsil edilse bile yalnız seçilmiş cümleler kullanıldı; tüm bilgi veya doğruluk garanti edilmez.'
