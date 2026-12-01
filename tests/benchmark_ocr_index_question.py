"""Offline, mock-provider test of indexed OCR question selection, no excerpts.

Usage: python tests/benchmark_ocr_index_question.py /document.pdf /app/data 'soru'
Requires an existing OCR cache and the bundled Zeyrek. No network request is made.
"""
import os
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import fitz
import socket
# Fail closed before importing the application or loading the language backend.
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ bağlantısı yasaktır.')
socket.socket.connect=no_network
socket.socket.connect_ex=no_network
socket.create_connection=no_network
import zeyrek_combined
import pdf_chat_app_v44 as app

if len(sys.argv)!=4:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_index_question.py /belge.pdf /veri_klasörü "soru"')
path,data,question=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
# This probe has no GUI-loaded text; placeholders exercise boundary checking,
# whereas production uses the real in-memory page text.
physical='\f'.join(f'--- Sayfa {i} ---\n[deneme]' for i in range(1,count+1))
app._ZEYREK_BACKENDS[:]=[zeyrek_combined]
if not app._lemmatizer._ensure_loaded():raise SystemExit('Yerleşik Zeyrek yüklenemedi.')
calls=[]
def mock(provider,key,model,q,system,cancelled,**kwargs):
    calls.append((len(system.encode('utf-8')),kwargs['context_limit']))
    return 'SAHTE YANIT.\nKAYNAKLAR: Yok','stop'
app._call_economic_summary_once=mock
start=time.monotonic()
out,sources,confidence,online=app._answer_ocr_index_question('mock',question,physical,Path(path).name,count,
                    'mock','ollama',path,data,app._lemmatizer)
print('Saniye:',round(time.monotonic()-start,2),'sahte sağlayıcı çağrısı:',len(calls),
      'gerçek ağ çağrısı: 0')
if not online:
    print('Deneme istek aşamasına ulaşmadı:',out)
else:
    # The diagnostic scope note has counts/pages only; no OCR quotations.
    note=out.split('**OCR ve kapsam uyarısı:**',1)[1].split('\n\n',1)[0]
    print('Kapsam:',note.strip())
