"""Offline read-only coverage-map probe; never prints PDF/OCR text.

Usage: python tests/benchmark_ocr_index_map.py /belge.pdf /app/data [first last]
Uses an already-created OCR index; neither builds OCR nor connects to network.
"""
import os,sys,socket,time
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_compare as ocr
import pdfchat_ocr_index as ix
import pdfchat_ocr_index_map as mp

def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
if len(sys.argv) not in (3,5):raise SystemExit('Kullanım: python tests/benchmark_ocr_index_map.py /belge.pdf /veri [ilk son]')
path,data=sys.argv[1:3]
first,last=map(int,sys.argv[3:]) if len(sys.argv)==5 else (None,None)
with fitz.open(path) as doc:count=len(doc)
start=time.monotonic();result,error=mp.coverage(path,['']*count,data,first,last)
out,_=mp.format_result(result,error)
print('Saniye:',round(time.monotonic()-start,3));print(out)
if error:raise SystemExit(1)
