"""Opt-in, offline lexical evidence candidates over a saved OCR index.

Query-only BM25 scoring keeps the working set bounded: each record holds only
query-term frequencies and offsets, never a separate full-document index.
No OCR text is sent to a service or mixed into normal retrieval.
"""
from collections import Counter
from dataclasses import dataclass
import fcntl
import math
import os
import re
import sqlite3
from pdfchat_ocr_compare import _stat, _SPECIAL
from pdfchat_ocr_index import (identify_pdf, _find_cache, _locked, _open_read,
                               _counts, _folder, _guard_loaded_identity)
from merged_auxiliary_modules import tr_lower, BM25PageIndexFast

MAX_QUERY_CHARS = 500
MAX_QUERY_TERMS = 32
CHUNK_CHARS = 900
MAX_WORD_CHARS = 128
MAX_CANDIDATES = 10
MAX_PER_PAGE = 2
STOP_STEMS = BM25PageIndexFast._STOP_STEMS
WORD = re.compile(r'\b\w+\b')

@dataclass(frozen=True)
class Candidate:
    page: int
    start: int
    end: int
    score: float
    text: str
    truncated: bool

@dataclass(frozen=True)
class Ranked:
    query: str
    pdf_hash: str
    pdf_stat: tuple
    total: int
    count: int
    empty: int
    failed: int
    pending: int
    truncated: int
    signature_state: str
    chunks: int
    matched_chunks: int
    ignored_long_words: int
    results: tuple[Candidate, ...]
    identity_known: bool = True


def _chunks(text):
    """Non-overlapping, ordered literal spans; never join physical pages."""
    start = 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text) and not text[end].isspace():
            cut = max(text.rfind(' ', start, end), text.rfind('\n', start, end), text.rfind('\t', start, end))
            if cut > start:
                end = cut + 1
        yield start, end, text[start:end]
        start = end


def _terms(text, lemma, memo, cancelled, *, leading_fragment=False, trailing_fragment=False):
    for j, m in enumerate(WORD.finditer(text)):
        if j % 128 == 0 and cancelled():
            raise InterruptedError('Yerel arama durduruldu; kısmi sonuç gösterilmedi.')
        # A hard cut can bisect a single pathological word; neither fragment
        # represents an independent searchable word.
        if (leading_fragment and m.start()==0) or (trailing_fragment and m.end()==len(text)):
            yield None
            continue
        word = tr_lower(m.group())
        if len(word) < 2:
            continue
        if len(word) > MAX_WORD_CHARS:
            yield None
            continue
        stem = memo.get(word)
        if stem is None:
            stem = word if word.isdecimal() else lemma.get_stem(word)
            if not isinstance(stem,str):
                raise ValueError('Türkçe kök analizi geçersiz sonuç verdi.')
            if len(memo) < 100_000:
                memo[word] = stem
        if stem not in STOP_STEMS and stem:
            yield stem


def search(path, pages, data_dir, question, lemmatizer, *, cancelled=lambda:False, progress=lambda _:None,
           loaded_pdf_sha256=None, snapshot_current=lambda:True, verify_final=True):
    if not question or len(question)>MAX_QUERY_CHARS or any(ord(c)<32 or ord(c)==127 for c in question):
        return None, 'Soru tek satırda 1–500 karakter olmalıdır.'
    if lemmatizer is None or not getattr(lemmatizer, 'is_active', False):
        return None, 'Zeyrek henüz hazır değil veya kullanılamıyor; başlatılmasını bekleyip yeniden deneyin.'
    lock=con=None
    try:
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        memo={}
        qwords=list(_terms(question,lemmatizer,memo,cancelled))
        if None in qwords:raise ValueError('Sorudaki bir sözcük 128 karakteri aşıyor; kısaltın.')
        query_terms=set(qwords)
        if not query_terms:raise ValueError('Aranabilir sözcük bulunamadı; daha belirgin bir soru yazın.')
        if len(query_terms)>MAX_QUERY_TERMS:raise ValueError('En fazla 32 farklı aranabilir kök kullanın; soruyu kısaltın.')
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        cache,state=_find_cache(data_dir,ident)
        if not cache:return None,state
        con,_=_open_read(cache,ident.pdf_hash,len(pages));con.execute('BEGIN')
        count,empty,failed,pending,truncated=_counts(con,len(pages))
        docs=[];df=Counter();length_sum=0;n_docs=0;ignored=0
        for page,text,cut in con.execute("SELECT page,text,truncated FROM pages WHERE status='ok' ORDER BY page"):
            if cancelled():raise InterruptedError('Yerel arama durduruldu; kısmi sonuç gösterilmedi.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
            if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
            if not isinstance(text,str):raise ValueError('OCR dizininde geçersiz metin kaydı var.')
            progress(f'OCR kanıt araması: fiziksel sayfa {page}/{len(pages)}')
            for start,end,chunk in _chunks(text):
                counts=Counter();length=0
                isword=lambda c: c.isalnum() or c=='_'
                leading=start>0 and isword(text[start-1]) and isword(text[start])
                trailing=end<len(text) and isword(text[end-1]) and isword(text[end])
                for term in _terms(chunk,lemmatizer,memo,cancelled,leading_fragment=leading,trailing_fragment=trailing):
                    if term is None:ignored+=1;continue
                    length+=1
                    if term in query_terms:counts[term]+=1
                if not length:continue
                n_docs+=1;length_sum+=length
                if counts:
                    df.update(counts.keys());docs.append((page,start,end,length,counts,bool(cut)))
        avg=length_sum/n_docs if n_docs else 0
        scored=[]
        for page,start,end,length,counts,cut in docs:
            score=sum(math.log(1+(n_docs-df[t]+0.5)/(df[t]+0.5)) *
                      (freq*2.2)/(freq+1.2*(0.25+0.75*length/avg)) for t,freq in counts.items())
            scored.append((score,page,start,end,cut))
        scored.sort(key=lambda x:(-x[0],x[1],x[2]))
        selected=[];per_page=Counter()
        for score,page,start,end,cut in scored:
            if per_page[page]>=MAX_PER_PAGE:continue
            row=con.execute('SELECT text FROM pages WHERE page=? AND status=\'ok\'',(page,)).fetchone()
            if not row or not isinstance(row[0],str):raise ValueError('OCR sayfa kaydı değişti.')
            selected.append(Candidate(page,start,end,score,row[0][start:end],cut));per_page[page]+=1
            if len(selected)>=MAX_CANDIDATES:break
        if cancelled():raise InterruptedError('Yerel arama durduruldu; kısmi sonuç gösterilmedi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
        if verify_final:
            progress('PDF kimliği son kez doğrulanıyor')
            current=identify_pdf(path,len(pages),cancelled)
            if current.pdf_hash!=ident.pdf_hash or current.stat!=ident.stat:
                raise RuntimeError('PDF arama sırasında değişti; sonuçlar reddedildi.')
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,current)
        else:
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        if cancelled():raise InterruptedError('Yerel arama durduruldu; kısmi sonuç gösterilmedi.')
        return Ranked(question,ident.pdf_hash,ident.stat,len(pages),count,empty,failed,pending,truncated,state,n_docs,len(docs),ignored,tuple(selected),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:
        return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'OCR kanıt araması yapılamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def format_result(result,error):
    if error:return 'Yerel OCR kanıt araması tamamlanamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    lines=['**Yerel OCR kanıt adayları — 0 API çağrısı**',
           f'Soru: {result.query}',
           f'Fiziksel sayfa {result.total}; OCR metni taranan {result.count}; boş {result.empty}; hatalı {result.failed}; işlenmeyen {result.pending}; kısaltılmış {result.truncated}. Motor: {result.signature_state}.',
           f'{result.chunks} OCR parçası tarandı; {result.matched_chunks} parçada en az bir soru kökü eşleşti. En fazla {MAX_CANDIDATES} parça, sayfa başına {MAX_PER_PAGE} gösterilir.',
           'Sıralama Zeyrek kök analizi ve sözcüksel BM25 ile yapılır; anlamsal arama veya üretilmiş yanıt değildir. Kök belirsizliği ve OCR hatası yanlış adaylara yol açabilir. Parçalar fiziksel sayfa içinde kesilir; cümle/tablo bütünlüğü garanti edilmez. PDF görselini kontrol edin.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; OCR dizinindeki PDF’nin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=[]
    for i,r in enumerate(result.results,1):
        if r.page not in sources:sources.append(r.page)
        safe=_SPECIAL.sub(lambda m:'['+f'U+{ord(m.group()):04X}'+']',r.text)
        lines.append(f'**Aday {i} — fiziksel sayfa {r.page}**'+(' [OCR metni kısaltıldı]' if r.truncated else '')+'\n'+'\n'.join('│ '+line for line in safe.splitlines()))
    if result.ignored_long_words:
        lines.append(f'{result.ignored_long_words} uzun sözcük veya uzun sözcük parçası çözümleme dışında bırakıldı (128 karakter sınırı).')
    lines.append('**Kapsam uyarısı:** OCR hatalı/eksik olabilir; eşleşme bulunmaması içerik yokluğunu kanıtlamaz. Yalnız kaydedilmiş OCR tarandı; normal PDF araması, BM25/FastEmbed ve API bağlamı değiştirilmedi. Rapor alıntıları sohbet geçmişinde kalabilir.')
    return '\n\n'.join(lines),tuple(sources)
