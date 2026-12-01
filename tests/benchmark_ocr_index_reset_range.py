"""Test range reset using a temporary COPY of one existing OCR index.

Usage: python tests/benchmark_ocr_index_reset_range.py /belge.pdf /app/data 1 10
No OCR or network; the source database is not intentionally modified.  The
copy contains private OCR and is deleted on normal exit; storage remnants are
not guaranteed erased.  Do not run if making a temporary copy is unacceptable.
"""
import os,sys,socket,tempfile,shutil,fcntl,hashlib,time
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index_reset_range as reset

def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
if len(sys.argv)!=5:raise SystemExit('Kullanım: python tests/benchmark_ocr_index_reset_range.py /belge.pdf /veri ilk son')
path,data,first,last=sys.argv[1:];first,last=int(first),int(last)
with fitz.open(path) as doc:count=len(doc)
ident=ix.identify_pdf(path,count)
if not (ix._folder(data)/(ident.pdf_hash+'.lock')).exists():raise SystemExit('Dizin kilit dosyası yok; deneme yapılmadı.')
lock=ix._locked(data,ident.pdf_hash,shared=True)
try:
    cache,state=ix._find_cache(data,ident)
    if not cache:raise SystemExit(state)
    con,_=ix._open_read(cache,ident.pdf_hash,count);con.close()
    before=hashlib.sha256(cache.read_bytes()).digest()
    with tempfile.TemporaryDirectory(prefix='pdfchat-reset-copy-') as temp:
        dest=ix._folder(temp,True)
        shutil.copy2(cache,dest/cache.name)
        shutil.copy2(ix._folder(data)/(ident.pdf_hash+'.lock'),dest/(ident.pdf_hash+'.lock'))
        start=time.monotonic();result,error=reset.reset_range(path,['']*count,temp,first,last)
        text,_=reset.format_result(result,error)
        assert hashlib.sha256(cache.read_bytes()).digest()==before,'Kaynak önbellek değişti.'
        print('Saniye:',round(time.monotonic()-start,3),'— yalnız geçici kopya değiştirildi.')
        print(text)
        if error:raise SystemExit(1)
finally:
    fcntl.flock(lock,fcntl.LOCK_UN);os.close(lock)
