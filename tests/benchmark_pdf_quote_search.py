"""Offline PDF text-layer quote search benchmark.

Usage: python tests/benchmark_pdf_quote_search.py /belge.pdf 'alıntı'
No query, PDF name, excerpts or document text are printed. The test disables
network and OCR, and verifies that the source PDF has not been modified.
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
import pdfchat_pdf_quote_search as ps
if len(sys.argv)!=3:raise SystemExit('Kullanım: python tests/benchmark_pdf_quote_search.py /belge.pdf "alıntı"')
path,quote=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
before=hashlib.sha256(Path(path).read_bytes()).digest()
def no_ocr(*a,**k):raise RuntimeError('Bu denemede OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr;ix.read_cached_pages=no_ocr
start=time.monotonic();result,error=ps.search(path,pages,quote)
if error:raise SystemExit('Arama tamamlanamadı; PDF kimliğini ve sınırları kontrol edin.')
assert hashlib.sha256(Path(path).read_bytes()).digest()==before
print('Toplam/taranan/boş/hatalı/kısaltılmış/atlanan:',result.total,result.scanned_pages,len(result.empty_pages),len(result.error_pages),len(result.truncated_pages),len(result.skipped_pages))
print('Taranan karakter:',result.scanned_chars,'eşleşen sayfa:',len(result.matching_pages),'birebir/esnek geçiş:',result.exact_hits,result.flexible_hits,'gösterilen sayfa:',len(result.pages))
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR/OCR dizini: 0; PDF değişmedi.')
