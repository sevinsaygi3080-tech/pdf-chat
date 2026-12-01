"""Bounded, temporary local OCR cache test; does not print document excerpts."""
import os,sys,re,tempfile,time
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
import fitz
from pdfchat_ocr_index import build_index,search_index
if len(sys.argv)!=4:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_index.py /yol/belge.pdf İLK_N_SAYFA İFADE')
path=sys.argv[1];limit=int(sys.argv[2]);query=sys.argv[3]
if not 1<=limit<=100:raise SystemExit('Test için 1–100 sayfa sınırı seçin.')
with fitz.open(path) as doc:pages=['']*len(doc)
stop=[False]
def progress(message):
    m=re.search(r'sayfa (\d+)/',message)
    if m and int(m.group(1))>limit:stop[0]=True
with tempfile.TemporaryDirectory(prefix='ocr-index-test-') as cache:
    start=time.monotonic();r,e=build_index(path,pages,cache,cancelled=lambda:stop[0],progress=progress)
    print('Dizin sonucu:',r,'Hata:',e,'saniye:',round(time.monotonic()-start,2))
    if e:raise SystemExit(1)
    start=time.monotonic();r,e=search_index(path,pages,cache,query)
    if e:raise SystemExit(e)
    print('Eşleşme:',r.hits,'Eşleşen sayfalar:',[x.page for x in r.rows],
          'İşlenmeyen:',r.pending,'Eksik sayfalar:',r.empty+r.failed+r.truncated,
          'arama saniyesi:',round(time.monotonic()-start,2))
