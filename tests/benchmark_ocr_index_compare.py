"""Compare an EXISTING OCR cache to the PDF text layer, without printing text.

Usage: python tests/benchmark_ocr_index_compare.py /document.pdf /app/data 22 24
No PDF, cached text or number values are written. No OCR or network request.
"""
import sys
import os
import time
import socket
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
# Deny network before importing the application modules.
def no_network(*a,**kw):raise RuntimeError('Bu testte ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
from pdfchat_ocr_index_compare import compare

if len(sys.argv)!=5:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_index_compare.py /belge.pdf /veri_klasörü ilk son')
path,data,first,last=sys.argv[1:]
try:first,last=int(first),int(last)
except ValueError:raise SystemExit('Sayfalar sayı olmalıdır.')
with fitz.open(path) as doc:count=len(doc)
# Guard against accidental new OCR; existing engine fingerprint checks remain.
ix.compare_page=lambda *a,**kw: (_ for _ in ()).throw(RuntimeError('Yeni OCR yasak'))
start=time.monotonic();result,error=compare(path,['']*count,data,first,last)
if error:raise SystemExit(error)
print('Süre (saniye):',round(time.monotonic()-start,3),'toplam sayfa:',count,
      'karşılaştırılan fiziksel sayfalar:',f'{first}-{last}','API ve yeni OCR: 0')
for page in result.pages:
    print('Fiziksel sayfa:',page.page,'OCR durumu:',page.status,
          'PDF karakter:',len(page.native),'OCR karakter:',len(page.ocr),
          'PDF/OCR PUA:',f'{page.native_pua}/{page.ocr_pua}',
          'PDF/OCR fazla sayı dizgisi:',f'{page.native_extra_total}/{page.ocr_extra_total}',
          'kısaltılmış PDF/OCR:',f'{page.native_truncated}/{page.ocr_truncated}')
