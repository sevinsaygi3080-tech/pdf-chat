"""Offline full JSON preview/verified-body parity against an existing OCR cache.

Usage: python tests/benchmark_ocr_index_payload_preview.py /belge.pdf /data 22 24 'soru' groq
The HTTP adapter uses one fake in-process response; real network and OCR are
blocked. Neither the OCR content, question, PDF name nor fingerprint is printed.
"""
import os,sys,socket,time,json,re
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
if len(sys.argv)!=7:raise SystemExit('Kullanım: python tests/benchmark_ocr_index_payload_preview.py /belge.pdf /veri ilk son "soru" groq|ollama|cohere')
path,data,first,last,q,provider=sys.argv[1:];first,last=int(first),int(last)
if provider not in ('groq','ollama','cohere'):raise SystemExit('Sağlayıcı groq, ollama veya cohere olmalı.')
with fitz.open(path) as doc:count=len(doc)
physical='\f'.join(f'--- Sayfa {i} ---\n[deneme]' for i in range(1,count+1))
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
app._ZEYREK_BACKENDS[:]=[zeyrek_combined]
if not app._lemmatizer._ensure_loaded():raise SystemExit('Yerleşik Zeyrek yüklenemedi.')
app._HF_TOKENIZER_CHECKED=False;app._HF_TOKENIZER=None
app._get_hf_tokenizer=lambda: (_ for _ in ()).throw(RuntimeError('Tokenleştirici indirme yasak'))
app._enforce_rate_limit=lambda *a:None
calls=[]
class Response:
    status_code=200
    def json(self):
        if provider=='groq':return {'choices':[{'message':{'content':'SAHTE YANIT.\nKAYNAKLAR: Yok'},'finish_reason':'stop'}]}
        if provider=='ollama':return {'message':{'content':'SAHTE YANIT.\nKAYNAKLAR: Yok'},'done_reason':'stop'}
        return {'message':{'content':[{'type':'text','text':'SAHTE YANIT.\nKAYNAKLAR: Yok'}]},'finish_reason':'COMPLETE'}
    def close(self):pass
app.requests.post=lambda url,**kw:(calls.append(kw['json']) or Response())
args=('mock',q,first,last,physical,Path(path).name,count,'mock',provider,path,data)
start=time.monotonic();out,sources,_,online=app._answer_ocr_index_pages_question(*args,lemmatizer=app._lemmatizer,preview=True,full_request_preview=True)
if online or calls or '**Doğrulanmış soru için tam JSON' not in out:raise SystemExit('Önizleme tamamlanamadı; ilgili OCR kayıtlarını ve kapsamı kontrol edin.')
body=out.split('\n```\n',1)[1].split('\n```\n',1)[0]
assert all(line.startswith('│ ') for line in body.split('\n'))
expected=json.loads('\n'.join(line[2:] for line in body.split('\n')))
h=re.search(r'\*\*Plan parmak izi \(SHA-256\):\*\* ([0-9a-f]{64})',out).group(1)
_,_,_,online=app._answer_ocr_index_pages_question(*args,lemmatizer=app._lemmatizer,expected_fingerprint=h)
assert online and len(calls)==1 and calls[0]==expected
print('Saniye:',round(time.monotonic()-start,3),'gösterilen fiziksel sayfalar:',sources,
      'tüm JSON değerleri eşleşmesi: evet; önizleme API: 0; sahte HTTP adaptörü: 1; gerçek ağ/yeni OCR: 0.')
