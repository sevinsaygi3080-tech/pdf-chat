"""Offline quote audit benchmark using an existing OCR cache.

Usage: python tests/benchmark_ocr_quote_audit.py /belge.pdf /data 22 24 'alıntı'
No OCR/quote snippets, query, PDF name, or OCR cache contents are printed.
The Python process cannot contact the network and is not allowed to run OCR.
"""
import os,sys,socket,time,hashlib
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_quote_audit as qa
if len(sys.argv)!=6:raise SystemExit('Kullanım: python tests/benchmark_ocr_quote_audit.py /belge.pdf /veri ilk son "alıntı"')
path,data,first,last,quote=sys.argv[1:];first,last=int(first),int(last)
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
identity=ix.identify_pdf(path,count);cache,_=ix._find_cache(data,identity)
if not cache:raise SystemExit('Eşleşen OCR dizini bulunamadı.')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).digest()
before_pdf=sha(path);before_db=sha(cache)
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
start=time.monotonic();result,error=qa.audit(path,pages,data,first,last,quote)
if error:raise SystemExit('Denetim tamamlanamadı; seçimi ve kayıtlı OCR dizinini kontrol edin.')
assert sha(path)==before_pdf and sha(cache)==before_db
for p in result.pages:
    print('Fiziksel sayfa:',p.page,'OCR durumu:',p.ocr_status,
          'OCR birebir/esnek:',(p.ocr.exact_count,p.ocr.flexible_count) if p.ocr else 'taranmadı',
          'PDF birebir/esnek:',(p.native.exact_count,p.native.flexible_count) if p.native else 'okunamadı',
          'OCR/PDF kapsam eksik:',(p.ocr.truncated if p.ocr else None,p.native.truncated if p.native else None))
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR: 0; PDF ve OCR dizini değişmedi.')
