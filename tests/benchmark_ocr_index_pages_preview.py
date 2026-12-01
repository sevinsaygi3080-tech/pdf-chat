"""Offline preview/actual-plan parity against an existing OCR cache.

Usage: python tests/benchmark_ocr_index_pages_preview.py /belge.pdf /data 22 24 'soru'
A fake provider records one in-process context for comparison; no network or
new OCR occurs.  Neither OCR snippets nor the question are printed.
"""
import os,sys,socket,unicodedata,time
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdf_chat_app_v44 as app
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import zeyrek_combined
if len(sys.argv)!=6:raise SystemExit('Kullanım: python tests/benchmark_ocr_index_pages_preview.py /belge.pdf /veri ilk son "soru"')
path,data,first,last,q=sys.argv[1:];first,last=int(first),int(last)
with fitz.open(path) as doc:count=len(doc)
physical='\f'.join(f'--- Sayfa {i} ---\n[deneme]' for i in range(1,count+1))
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
app._ZEYREK_BACKENDS[:]=[zeyrek_combined]
if not app._lemmatizer._ensure_loaded():raise SystemExit('Yerleşik Zeyrek yüklenemedi.')
calls=[]
def fake(provider,key,model,question,system,cancelled,**kw):calls.append(system);return 'SAHTE YANIT.\nKAYNAKLAR: Yok','stop'
app._call_economic_summary_once=fake
args=('mock',q,first,last,physical,Path(path).name,count,'mock','ollama',path,data)
start=time.monotonic();out,sources,_,online=app._answer_ocr_index_pages_question(*args,lemmatizer=app._lemmatizer,preview=True)
assert not online and not calls
if '**Aday OCR bağlamı:**' not in out:raise SystemExit('Önizleme tamamlanamadı: '+out)
shown=out.split('\n```\n',1)[1].split('\n```\n',1)[0]
shown='\n'.join(line[2:] for line in shown.split('\n'))
_,_,_,online=app._answer_ocr_index_pages_question(*args,lemmatizer=app._lemmatizer)
assert online and len(calls)==1
actual=calls[0].split('<<<PDF_CONTENT_BEGIN>>>\n',1)[1].split('\n<<<PDF_CONTENT_END>>>',1)[0]
shown_actual=''.join(f'[U+{ord(c):04X}]' if c!='\n' and unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') else c for c in actual)
assert shown==shown_actual
print('Saniye:',round(time.monotonic()-start,3),'gösterilen fiziksel sayfalar:',sources,
      'gösterim dönüşümleriyle bağlam eşleşmesi: evet; önizleme API: 0; sahte karşılaştırma çağrısı: 1; gerçek ağ/yeni OCR: 0.')
