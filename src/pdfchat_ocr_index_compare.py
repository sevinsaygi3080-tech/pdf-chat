"""Read-only comparisons of saved OCR and fresh native text on 1–3 PDF pages.

No reconciliation or semantic table/numeric relationship claims are made.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import fcntl
import os
import re
import sqlite3
from pdfchat_ocr_compare import _stat, _SPECIAL
from pdfchat_ocr_index import identify_pdf, _find_cache, _folder, _locked, _open_read, _guard_loaded_identity

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

MAX_SELECTED_PAGES=3
MAX_NATIVE_CHARS=100_000
MAX_NUMBER_LEN=64
MAX_NUMBERS_SHOWN=12
MAX_EXCERPT=1200
NUMBER=re.compile(r'\d+(?:[.,]\d+)*')

@dataclass(frozen=True)
class PageComparison:
    page:int
    status:str
    native:str
    ocr:str
    native_truncated:bool
    ocr_truncated:bool
    native_only:tuple[tuple[str,int],...]
    ocr_only:tuple[tuple[str,int],...]
    native_extra_total:int
    ocr_extra_total:int
    native_ignored:int
    ocr_ignored:int
    native_pua:int
    ocr_pua:int
    native_replacement:int
    ocr_replacement:int

@dataclass(frozen=True)
class ComparisonResult:
    total:int
    first:int
    last:int
    signature_state:str
    pages:tuple[PageComparison,...]
    identity_known:bool=True


def _numbers(text):
    counts=Counter();ignored=0
    for m in NUMBER.finditer(text):
        # Match the whole numeric-looking span first; lookarounds alone can
        # backtrack and mistake part of "123.45abc" for a free number.
        left=text[m.start()-1] if m.start() else ''
        right=text[m.end()] if m.end()<len(text) else ''
        if (left and (left.isalnum() or left=='_')) or (right and (right.isalnum() or right=='_')):
            continue
        value=m.group()
        if len(value)>MAX_NUMBER_LEN:ignored+=1
        else:counts[value]+=1
    return counts,ignored


def _characters(text):
    pua=replacement=0
    for m in _SPECIAL.finditer(text):
        if m.group()=='\ufffd':replacement+=1
        else:pua+=1
    return pua,replacement


def compare(path,pages,data_dir,first,last,*,cancelled=lambda:False,progress=lambda _:None,
            loaded_pdf_sha256=None,snapshot_current=lambda:True):
    if first<1 or last<first or last>len(pages):
        return None,f'Geçersiz fiziksel sayfa aralığı; belge {len(pages)} sayfa.'
    if last-first+1>MAX_SELECTED_PAGES:
        return None,f'Tek komutta en fazla {MAX_SELECTED_PAGES} fiziksel sayfa karşılaştırılabilir.'
    con=lock=None
    try:
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current)
        progress('PDF kimliği ve OCR dizini doğrulanıyor')
        ident=identify_pdf(path,len(pages),cancelled)
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,ident)
        if not (_folder(data_dir)/(ident.pdf_hash+'.lock')).exists():
            return None,'Bu PDF için OCR dizini bulunamadı; önce “OCR dizini oluştur” yazın.'
        lock=_locked(data_dir,ident.pdf_hash,shared=True)
        cache,state=_find_cache(data_dir,ident)
        if not cache:return None,state
        con,_=_open_read(cache,ident.pdf_hash,len(pages));con.execute('BEGIN')
        import fitz
        result=[]
        with fitz.open(path) as doc:
            if len(doc)!=len(pages) or doc.is_encrypted or not doc.is_pdf:
                raise ValueError('PDF sayfa sınırları doğrulanamadı.')
            for number in range(first,last+1):
                if cancelled():raise InterruptedError('İşlem durduruldu; kısmi karşılaştırma gösterilmedi.')
                if _stat(path)!=ident.stat:raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar reddedildi.')
                progress(f'OCR dizin karşılaştırması: fiziksel sayfa {number}/{len(pages)}')
                record=con.execute('SELECT status,text,truncated FROM pages WHERE page=?',(number,)).fetchone()
                status,text,ocr_cut=record if record else ('pending','',0)
                if not isinstance(text,str) or (status=='ok' and not text.strip()):
                    raise ValueError('OCR dizininde geçersiz sayfa metni var.')
                raw=doc[number-1].get_text('text',sort=False)
                if not isinstance(raw,str):raise ValueError('PDF metin katmanı okunamadı.')
                native_cut=len(raw)>MAX_NATIVE_CHARS;native=raw[:MAX_NATIVE_CHARS]
                if cancelled():raise InterruptedError('İşlem durduruldu; kısmi karşılaştırma gösterilmedi.')
                left,li=_numbers(native);right,ri=_numbers(text)
                ldiff=left-right;rdiff=right-left
                npua,nrep=_characters(native);opua,orep=_characters(text)
                result.append(PageComparison(number,status,native,text,native_cut,bool(ocr_cut),
                    tuple(sorted(ldiff.items(),key=lambda x:(-x[1],x[0]))[:MAX_NUMBERS_SHOWN]),
                    tuple(sorted(rdiff.items(),key=lambda x:(-x[1],x[0]))[:MAX_NUMBERS_SHOWN]),
                    sum(ldiff.values()),sum(rdiff.values()),li,ri,npua,opua,nrep,orep))
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi karşılaştırma gösterilmedi.')
        if _stat(path)!=ident.stat:raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar reddedildi.')
        progress('PDF kimliği son kez doğrulanıyor')
        final=identify_pdf(path,len(pages),cancelled)
        if final.pdf_hash!=ident.pdf_hash or final.stat!=ident.stat:
            raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar reddedildi.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,final)
        if cancelled():raise InterruptedError('İşlem durduruldu; kısmi karşılaştırma gösterilmedi.')
        return ComparisonResult(len(pages),first,last,state,tuple(result),loaded_pdf_sha256 is not None),''
    except InterruptedError as exc:return None,str(exc)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        return None,'Karşılaştırma tamamlanamadı: '+str(exc)[:220]
    finally:
        if con is not None:con.close()
        if lock is not None:fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)


def _excerpt(text):
    source=text[:MAX_EXCERPT]
    source=_SPECIAL.sub(lambda m:'['+f'U+{ord(m.group()):04X}'+']',source)
    if not source.strip():return '│ [Metin boş veya alınamadı]'
    lines=['│ '+line for line in source.splitlines()]
    if len(text)>MAX_EXCERPT:lines.append(f'│ […] Yalnız ilk {MAX_EXCERPT} karakter gösterildi.')
    return '\n'.join(lines)


def _items(items):
    return ', '.join(f'{value} ({count})' for value,count in items) if items else 'yok'


def format_result(result,error):
    if error:return 'OCR dizin karşılaştırması yapılamadı: '+error+' Çevrimiçi istek yapılmadı.',()
    lines=['**Kayıtlı OCR / PDF metin katmanı karşılaştırması — 0 API çağrısı**',
           f'Fiziksel sayfa {result.first}–{result.last}; toplam {result.total}. Motor: {result.signature_state}. '
           'Kaydedilmiş OCR okunur; yeni OCR yapılmaz. PDF metin katmanı PyMuPDF ile bu dosyadan yeniden okunur; '
           'uygulamada yüklü/yapılandırılmış metinle aynı olmak zorunda değildir.',
           'Sayı farkları, aynı sayfadaki dizgilerin çoklu küme sayımıdır; satır, hücre, sıra veya anlam eşleşmesi değildir. '
           '1,2 ile 1.2 farklı sayılır; işaret, birim ve bilimsel gösterim çözülmez; harfe bitişik sayılar atlanır. Tarih, sayfa numarası, dipnot ve OCR hataları sonuçları etkiler. '
           'PUA meşru bir glif olabilir. Hiçbir fark gerçek hata, eşitlik de doğruluk kanıtı değildir; PDF görselini kontrol edin.']
    if not result.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; bu disk PDF’sinin yüklenmiş belgeyle aynı olduğu doğrulanamadı. Şüphede belgeyi yeniden açın.')
    sources=[]
    for p in result.pages:
        sources.append(p.page)
        if p.status!='ok':
            label={'pending':'henüz işlenmemiş','empty':'OCR metin üretmedi','failed':'OCR hatalı/atlandı'}.get(p.status,'bilinmiyor')
            lines.append(f'**Fiziksel sayfa {p.page}:** {label}; sayısal karşılaştırma yapılmadı.\nPDF metin katmanı (başlangıç):\n'+_excerpt(p.native))
            continue
        lines.append(f'**Fiziksel sayfa {p.page}:** PDF metin katmanı {len(p.native)} karakter'+
                     (' [ilk 100.000 karakter; eksik]' if p.native_truncated else '')+
                     f'; kayıtlı OCR {len(p.ocr)} karakter'+(' [OCR metni kısaltılmış; eksik]' if p.ocr_truncated else '')+'.\n'
                     f'PDF tarafında fazla sayısal dizgi geçişi: {p.native_extra_total}; örnekler: {_items(p.native_only)}.\n'
                     f'OCR tarafında fazla sayısal dizgi geçişi: {p.ocr_extra_total}; örnekler: {_items(p.ocr_only)}.\n'
                     f'PUA PDF/OCR: {p.native_pua}/{p.ocr_pua}; U+FFFD PDF/OCR: {p.native_replacement}/{p.ocr_replacement}.'+
                     (f' 64 karakterden uzun sayısal dizgi atlandı: PDF {p.native_ignored}, OCR {p.ocr_ignored}.' if p.native_ignored or p.ocr_ignored else '')+
                     '\nPDF metin katmanı (başlangıç):\n'+_excerpt(p.native)+'\nKayıtlı OCR (başlangıç):\n'+_excerpt(p.ocr))
    lines.append('**Kapsam ve gizlilik:** En fazla üç sayfa ve her metnin yalnız başlangıç alıntısı gösterilir; en fazla 12 farklı sayı adayı listelenir. '
                 'Eksik/kısaltılmış OCR karşılaştırması eksiktir. Bu rapor sohbet geçmişinde saklanabilir ve daha sonraki normal isteğe geçmiş eklenirse gönderilebilir. '
                 'Kaynak PDF, yüklü metin, BM25/FastEmbed ve normal soru-cevap bağlamı değiştirilmedi.')
    return '\n\n'.join(lines),tuple(sources)
