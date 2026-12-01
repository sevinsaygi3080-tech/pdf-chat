"""Offline PDF text-layer vs saved OCR quote page-set comparison benchmark.

Usage: python tests/benchmark_quote_sources_compare.py /belge.pdf /data 'alıntı'
Never prints the query, file name, PDF/OCR text, excerpts or fingerprint. Real
network and new OCR are disabled; source files are checked for modification.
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
import pdfchat_quote_sources_compare as cmp
if len(sys.argv)!=4:raise SystemExit('Kullanım: python tests/benchmark_quote_sources_compare.py /belge.pdf /veri "alıntı"')
path,data,quote=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
ident=ix.identify_pdf(path,count);cache,_=ix._find_cache(data,ident)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).digest()
before_pdf=sha(path);before_db=sha(cache) if cache else None
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
start=time.monotonic();result,error=cmp.compare(path,pages,data,quote)
if error:raise SystemExit('Karşılaştırma tamamlanamadı; PDF kimliğini ve sınırları kontrol edin.')
assert sha(path)==before_pdf and (not cache or sha(cache)==before_db)
p=result.pdf;o=result.ocr
print('PDF toplam/taranan/boş/hatalı/kısaltılmış/atlanan:',p.total,p.scanned_pages,len(p.empty_pages),len(p.error_pages),len(p.truncated_pages),len(p.skipped_pages))
if o:
 print('OCR kayıtlı/boş/hatalı/bekleyen/kısaltılmış:',o.indexed,o.empty,o.failed,o.pending,o.truncated)
 print('PDF/OCR/iki aday listesi/kapsamlı olmayan fark sayfaları:',len(p.matching_pages),len(o.matched_pages),len(result.both),len(result.pdf_not_ocr),len(result.ocr_not_pdf))
else:print('Kayıtlı OCR kullanılamadı; OCR sayımları bilinmiyor.')
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR: 0; PDF ve mevcut OCR dizini değişmedi.')
