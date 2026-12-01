"""Audit an existing OCR index offline without printing PDF or number values.

Usage: python tests/benchmark_ocr_index_audit.py /document.pdf /app/data
No OCR or network requests are made.
"""
import os
import sys
import time
import socket
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**kw):raise RuntimeError('Bu testte ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
from pdfchat_ocr_index_audit import audit

if len(sys.argv)!=3:raise SystemExit('Kullanım: python tests/benchmark_ocr_index_audit.py /belge.pdf /veri_klasörü')
path,data=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
ix.compare_page=lambda *a,**kw: (_ for _ in ()).throw(RuntimeError('Yeni OCR yasak'))
start=time.monotonic();r,e=audit(path,['']*count,data)
if e:raise SystemExit(e)
print('Saniye:',round(time.monotonic()-start,3),'toplam:',r.total,'OCR metinli:',r.indexed,
      'OCR boş:',r.empty,'OCR hatalı:',r.failed,'OCR işlenmeyen:',r.pending,
      'karşılaştırılan:',r.compared,'PDF metin kısmı boş:',len(r.native_empty),
      'PDF metin hatası:',len(r.extraction_errors),'sınırdan atlanan:',len(r.limit_skipped),
      'PDF/OCR kısaltılmış:',f'{r.native_cut}/{r.ocr_cut}')
print('Sayı dizgisi farkı sayfaları:',len(r.differences),'ilk:',[p.page for p in r.differences[:30]])
print('PUA/U+FFFD bulunan sayfalar:',len(r.unusual),'ilk:',[p.page for p in r.unusual[:30]],'API ve yeni OCR: 0')
