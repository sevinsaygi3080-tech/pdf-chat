"""Real, local targeted OCR into a disposable cache; no excerpts printed.

Usage: python tests/benchmark_ocr_index_build_range.py /belge.pdf 22 24
This runs Tesseract; it can be slow. A temporary, unencrypted OCR index is
created and deleted on normal exit. Storage remnants are not securely erased.
It never modifies the original PDF or the application's existing OCR index.
"""
import os,sys,socket,tempfile,time
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
if len(sys.argv)!=4:raise SystemExit('Kullanım: python tests/benchmark_ocr_index_build_range.py /belge.pdf ilk son')
path,first,last=sys.argv[1:];first,last=int(first),int(last)
with fitz.open(path) as doc:count=len(doc)
before=ix._hash_file(path)
with tempfile.TemporaryDirectory(prefix='pdfchat-target-ocr-') as temp:
    start=time.monotonic();result,error=ix.build_index(path,['']*count,temp,target_range=(first,last))
    out,_=ix.format_build(result,error)
    print('Saniye:',round(time.monotonic()-start,2),'; geçici OCR dizini; gerçek ağ yok.')
    print(out)
    assert ix._hash_file(path)==before,'Kaynak PDF değişti.'
    if error:raise SystemExit(1)
