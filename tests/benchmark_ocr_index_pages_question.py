"""Offline target-page Q&A probe; does not print OCR, question or PDF text.

Usage: python tests/benchmark_ocr_index_pages_question.py /document.pdf /data 22 24 'soru'
Uses an existing OCR cache and a fake provider. No new OCR or network request.
"""
import os
import sys
import time
import socket
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr

if len(sys.argv)!=6:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_index_pages_question.py /belge.pdf /veri ilk son "soru"')
path,data,first,last,question=sys.argv[1:]
try:first,last=int(first),int(last)
except ValueError:raise SystemExit('Sayfalar sayı olmalıdır.')
with fitz.open(path) as doc:count=len(doc)
physical='\f'.join(f'--- Sayfa {i} ---\n[deneme]' for i in range(1,count+1))
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
calls=[]
def mock(provider,key,model,q,system,cancelled,**kw):
    calls.append(1);return 'SAHTE YANIT.\nKAYNAKLAR: Yok','stop'
app._call_economic_summary_once=mock
start=time.monotonic()
out,sources,confidence,online=app._answer_ocr_index_pages_question('mock',question,first,last,physical,Path(path).name,
                    count,'mock','ollama',path,data)
print('Saniye:',round(time.monotonic()-start,3),'sahte sağlayıcı çağrısı:',len(calls),'gerçek ağ ve yeni OCR: 0')
if not online:print('Deneme istek aşamasına ulaşmadı:',out)
else:print('Kapsam:',out.split('**OCR ve kapsam uyarısı:**',1)[1].split('\n\n',1)[0].strip())
