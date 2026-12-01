"""Offline document-wide quote search over an existing OCR index.

Usage: python tests/benchmark_ocr_quote_search.py /belge.pdf /data 'alıntı'
No query, PDF name, OCR excerpts, or document text are printed. Actual network
and OCR are disabled; result counts refer only to currently cached OCR text.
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
import pdfchat_ocr_quote_search as qs
if len(sys.argv)!=4:raise SystemExit('Kullanım: python tests/benchmark_ocr_quote_search.py /belge.pdf /veri "alıntı"')
path,data,quote=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
identity=ix.identify_pdf(path,count);cache,_=ix._find_cache(data,identity)
if not cache:raise SystemExit('Eşleşen OCR dizini bulunamadı.')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).digest()
before_pdf=sha(path);before_db=sha(cache)
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
fitz.Page.get_text=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('Bu denemede PDF metin katmanı okunmaz.'))
start=time.monotonic();result,error=qs.search(path,pages,data,quote)
if error:raise SystemExit('Arama tamamlanamadı; OCR dizinini ve PDF kimliğini kontrol edin.')
assert sha(path)==before_pdf and sha(cache)==before_db
print('Toplam/kayıtlı/boş/hatalı/bekleyen/kısaltılmış:',result.total,result.indexed,result.empty,result.failed,result.pending,result.truncated)
print('Taranan karakter:',result.scanned_chars,'eşleşen sayfa:',result.matching_pages,'birebir/esnek geçiş:',result.exact_hits,result.flexible_hits,'gösterilen sayfa:',len(result.pages))
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR/PDF metin çıkarımı: 0; PDF ve dizin değişmedi.')
