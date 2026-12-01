"""Offline OCR triage benchmark, without PDF/OCR text or file names.

Usage: python tests/benchmark_ocr_triage.py /belge.pdf /veri
Network and new OCR are disabled; input PDF and existing OCR DB are unchanged.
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
import pdfchat_ocr_triage as triage
if len(sys.argv)!=3:raise SystemExit('Kullanım: python tests/benchmark_ocr_triage.py /belge.pdf /veri')
path,data=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
pages=['[deneme]']*count
ident=ix.identify_pdf(path,count);cache,_=ix._find_cache(data,ident)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).digest()
before_pdf=sha(path);before_db=sha(cache) if cache else None
def no_ocr(*a,**k):raise RuntimeError('Bu denemede yeni OCR yasaktır.')
ix.compare_page=no_ocr;ocr.compare_page=no_ocr
start=time.monotonic();result,error=triage.triage(path,pages,data)
if error:raise SystemExit('Aday denemesi tamamlanamadı; PDF kimliğini ve sınırları kontrol edin.')
assert sha(path)==before_pdf and (not cache or sha(cache)==before_db)
print('PDF fiziksel sayfa:',count,'PDF kapsam dışı/kısmi/hatalı sayfa:',sum(p.state!='complete' for p in result.coverage.native.pages))
if result.total_candidates is None:
 print('OCR durumu bilinmiyor; OCR aday sayısı varsayılmadı.')
 print('Yalnız PDF metninden görsel inceleme sayfaları/gösterilen:',result.total_visual,len(result.visual_candidates))
else:print('İşlenmemiş boş/kısa aday toplamı/gösterilen:',result.total_candidates,len(result.candidates))
print('Seçili adaylarda görüntü yerleşimi okunabilen/bilinmeyen:',sum(c.state=='ok' for c in result.image_cues),sum(c.state!='ok' for c in result.image_cues))
print('Saniye:',round(time.monotonic()-start,3),'; gerçek ağ/yeni OCR: 0; PDF ve mevcut OCR dizini değişmedi.')
