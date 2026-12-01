"""Bounded, local lexical anchors for selected cached OCR pages.

The output is only offsets and counts; callers retain the immutable OCR snapshot.
This is a heuristic, not a claim that a relevant passage has been found.
"""
from collections import Counter
from dataclasses import dataclass
import math
import re
from pdfchat_ocr_rank import (_chunks, _terms, WORD, MAX_QUERY_TERMS,
                              MAX_WORD_CHARS)
from merged_auxiliary_modules import tr_lower

# Ignore explicit question framing, not ordinary topic words such as "kitap".
_PAGE_NUMBER = re.compile(r'\b(?:\d+\s*(?:[-–—]\s*\d+)?\s*\.?\s*(?:sayfa\w*|page\w*)|(?:sayfa\w*|page\w*)\s*(?:no\.?\s*)?\d+(?:\s*[-–—]\s*\d+)?)',re.I)

_FRAME = frozenset(('bu','şu','su','ne','neler','nedir','nelerdir','var','yok',
                   'anlat','anlatıyor','anlatılıyor','anlatilir','anlatılıyorlar',
                   'özetle','ozetle','karşılaştır','karsilastir','hakkında','hakkinda',
                   'what','which','how','does','describe','summarize','summarise'))

@dataclass(frozen=True)
class Anchors:
    offsets: tuple[int | None, ...]  # one character offset per requested page
    chunks: int
    matched: int
    ignored: int
    reason: str



def requested_position(question):
    """Recognize only explicit page/paragraph start and end requests."""
    q=question.translate(str.maketrans({'I':'ı','İ':'i'})).lower()
    start=bool(re.search(r'(?:sayfa\w*\s+(?:en\s+)?(?:başı|basi|başlangıc|baslangic|ilk\s+(?:paragraf|satır|satir|cümle|cumle)))|(?:ilk\s+(?:paragraf|satır|satir|cümle|cumle))|(?:beginning|start)\s+of\s+(?:the\s+)?(?:page|pages)|(?:first\s+(?:paragraph|line|sentence))',q))
    end=bool(re.search(r'(?:sayfa\w*\s+(?:en\s+)?(?:sonu|son\s+(?:paragraf|satır|satir|cümle|cumle)))|(?:son\s+(?:paragraf|satır|satir|cümle|cumle))|(?:end)\s+of\s+(?:the\s+)?(?:page|pages)|(?:last\s+(?:paragraph|line|sentence))',q))
    return 'both' if start and end else 'start' if start else 'end' if end else None

def choose_anchors(pages, question, lemmatizer, *, cancelled=lambda:False, progress=lambda _:None):
    """Rank page-local chunks with Zeyrek and BM25; never access disk or network.

    Missing lexical matches get a None anchor (caller uses a disclosed prefix).
    Query stems must include a substantive, non-framing term.
    """
    if not lemmatizer or not getattr(lemmatizer,'is_active',False):
        return Anchors((None,)*len(pages),0,0,0,'Zeyrek hazır değil; başlangıç kullanıldı')
    if cancelled():raise InterruptedError('İşlem durduruldu; çevrimiçi istek yapılmadı.')
    memo={};query=set();ignored=0
    page_number_spans=[m.span() for m in _PAGE_NUMBER.finditer(question)]
    for m in WORD.finditer(question):
        raw=tr_lower(m.group())
        if raw.isdecimal() and any(a<=m.start() and m.end()<=b for a,b in page_number_spans):continue
        if len(raw)>MAX_WORD_CHARS:
            return Anchors((None,)*len(pages),0,0,1,'soruda çok uzun sözcük var; başlangıç kullanıldı')
        if raw in _FRAME:continue
        terms=list(_terms(raw,lemmatizer,memo,cancelled))
        for term in terms:
            if term and term not in ('sayfa','page','pages'):query.add(term)
    if not query:
        return Anchors((None,)*len(pages),0,0,0,'ayırt edici arama kökü bulunmadı; başlangıç kullanıldı')
    if len(query)>MAX_QUERY_TERMS:
        return Anchors((None,)*len(pages),0,0,0,'soru 32 arama kökünü aşıyor; başlangıç kullanıldı')
    docs=[];df=Counter();n_docs=length_sum=0
    for pindex,row in enumerate(pages):
        if cancelled():raise InterruptedError('İşlem durduruldu; çevrimiçi istek yapılmadı.')
        progress(f'Seçili OCR metninde yerel kanıt taranıyor: fiziksel sayfa {row.page}')
        text=row.text
        for start,end,chunk in _chunks(text):
            if cancelled():raise InterruptedError('İşlem durduruldu; çevrimiçi istek yapılmadı.')
            counts=Counter();length=0;first_match=None
            isword=lambda c:c.isalnum() or c=='_'
            leading=start>0 and isword(text[start-1]) and isword(text[start])
            trailing=end<len(text) and isword(text[end-1]) and isword(text[end])
            for j,m in enumerate(WORD.finditer(chunk)):
                if j%128==0 and cancelled():raise InterruptedError('İşlem durduruldu; çevrimiçi istek yapılmadı.')
                if (leading and m.start()==0) or (trailing and m.end()==len(chunk)):
                    ignored+=1;continue
                word=m.group()
                if len(word)>MAX_WORD_CHARS:ignored+=1;continue
                terms=_terms(word,lemmatizer,memo,cancelled)
                for term in terms:
                    if not term:continue
                    length+=1
                    if term in query:
                        counts[term]+=1
                        if first_match is None:first_match=start+(m.start()+m.end())//2
            if not length:continue
            n_docs+=1;length_sum+=length
            if counts:
                df.update(counts.keys());docs.append((pindex,start,length,counts,first_match))
    avg=length_sum/n_docs if n_docs else 0
    best={}
    for pindex,start,length,counts,anchor in docs:
        score=sum(math.log(1+(n_docs-df[t]+.5)/(df[t]+.5))*
                  (freq*2.2)/(freq+1.2*(.25+.75*length/avg)) for t,freq in counts.items())
        if pindex not in best or score>best[pindex][0]:best[pindex]=(score,start,anchor)
    if cancelled():raise InterruptedError('İşlem durduruldu; çevrimiçi istek yapılmadı.')
    return Anchors(tuple(best[i][2] if i in best else None for i in range(len(pages))),
                   n_docs,len(docs),ignored,'Zeyrek + sözcüksel BM25')
