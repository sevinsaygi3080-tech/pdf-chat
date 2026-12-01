"""Offline PDF text and saved OCR status benchmark, without source contents.

Usage: python tests/benchmark_text_ocr_coverage.py /belge.pdf /veri
Network and new OCR are disabled; source and existing OCR DB are unchanged.
"""
import os,sys,socket,time,hashlib
from pathlib import Path
os.environ['PDFCHAT_AUTO_DOWNLOAD']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def no_network(*a,**k):raise RuntimeError('Bu denemede ağ yasaktır.')
socket.socket.connect=no_network;socket.socket.connect_ex=no_network;socket.create_connection=no_network
import fitz
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
import pdfchat_text_ocr_coverage as cov
if len(sys.argv)!=3:raise SystemExit('Kullanım: python tests/benchmark_text_ocr_coverage.py /belge.pdf /veri')
path,data=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
ident=ix.identify_pdf(path,count);cache,_=ix._find_cache(data,ident)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).digest()
before_pdf=sha(path);before_db=sha(cache) if cache else None
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
start=time.monotonic();result,error=cov.coverage(path,pages,data)
if error:raise SystemExit('Kapsam haritası tamamlanamadı; PDF kimliğini ve sınırları kontrol edin.')
assert sha(path)==before_pdf and (not cache or sha(cache)==before_db)
p=result.native;o=result.ocr
print('PDF toplam/boş/kısa/uzun/kısaltılmış/hatalı/atlanan:',p.total,
      sum(x.state=='complete' and x.nonspace==0 for x in p.pages),
      sum(x.state=='complete' and 1<=x.nonspace<=cov.SHORT_NONSPACE for x in p.pages),
      sum(x.state=='complete' and x.nonspace>cov.SHORT_NONSPACE for x in p.pages),
      sum(x.state=='partial' for x in p.pages),sum(x.state=='error' for x in p.pages),sum(x.state=='skipped' for x in p.pages))
if o:print('OCR kayıtlı/boş/hatalı/işlenmemiş/kısaltılmış:',*(o.statuses.count(x) for x in ('ok','empty','failed','pending')),len(o.truncated))
else:print('Kayıtlı OCR durumu bilinmiyor.')
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR: 0; PDF ve mevcut OCR dizini değişmedi.')
