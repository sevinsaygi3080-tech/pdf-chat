"""Offline comparison of prefix vs local lexical selection, no OCR text printed.

Usage: python tests/benchmark_ocr_page_windows.py /belge.pdf /uygulama/veri 22 24 "soru"
Requires an existing cache. Two separate Q&A calls use an in-process fake
provider, never network, and only report coverage metadata, not content.
"""
import os,sys,time,socket,re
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
import pdfchat_ocr_page_windows as win
from pdfchat_ocr_rank import _terms, WORD
from merged_auxiliary_modules import tr_lower

if len(sys.argv)!=6:raise SystemExit('Kullanım: python tests/benchmark_ocr_page_windows.py /belge.pdf /veri ilk son "soru"')
path,data,first,last,question=sys.argv[1:]
first,last=int(first),int(last)
with fitz.open(path) as doc:count=len(doc)
physical='\f'.join(f'--- Sayfa {i} ---\n[deneme]' for i in range(1,count+1))
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
app._ZEYREK_BACKENDS[:]=[zeyrek_combined]
if not app._lemmatizer._ensure_loaded():raise SystemExit('Yerleşik Zeyrek yüklenemedi.')
memo={}
query_terms=set()
for m in WORD.finditer(question):
    word=tr_lower(m.group())
    if word not in win._FRAME:
        query_terms.update(t for t in _terms(word,app._lemmatizer,memo,lambda:False) if t and t not in ('sayfa','page','pages'))
calls=[]
def mock(provider,key,model,q,system,cancelled,**kw):
    calls.append(system);return 'SAHTE YANIT.\nKAYNAKLAR: Yok','stop'
app._call_economic_summary_once=mock
for name,lemma in [('Başlangıç',None),('Zeyrek/BM25',app._lemmatizer)]:
    start=time.monotonic()
    out,sources,confidence,online=app._answer_ocr_index_pages_question('mock',question,first,last,physical,Path(path).name,
                        count,'mock','ollama',path,data,lemmatizer=lemma)
    print(name,':',round(time.monotonic()-start,3),'saniye; sahte istek:',len(calls),'; gerçek ağ ve yeni OCR: 0')
    if not online:print('İstek yapılmadı:',out)
    else:
        print('Kapsam:',out.split('**OCR ve kapsam uyarısı:**',1)[1].split('\n\n',1)[0].strip())
        context=calls[0].split('<<<PDF_CONTENT_BEGIN>>>\n',1)[1].split('\n<<<PDF_CONTENT_END>>>',1)[0]
        parts=re.split(r'--- Sayfa (\d+) ---\n\[OCR [^\n]*\]\n',context)
        ratios=[]
        for i in range(1,len(parts)-1,2):
            stems=set(t for t in _terms(parts[i+1],app._lemmatizer,memo,lambda:False) if t)
            ratios.append((int(parts[i]),len(stems & query_terms),len(query_terms)))
        print('Gönderilen parçada bulunan farklı soru kökü / toplamı (fiziksel sayfa, sayı, toplam):',ratios,
              '; bu sayım anlamsal uygunluğu veya doğru cevabı kanıtlamaz.')
    calls.clear()
