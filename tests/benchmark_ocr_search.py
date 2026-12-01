"""Search a bounded range of one real PDF locally; report contains document excerpts."""
import os,sys,time
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_ocr_search import search_pages,format_search
if len(sys.argv)!=5:raise SystemExit('Kullanım: python tests/benchmark_ocr_search.py /yol/belge.pdf İLK_SAYFA SON_SAYFA İFADE')
path=sys.argv[1];first=int(sys.argv[2]);last=int(sys.argv[3]);query=sys.argv[4]
raw,total=app.read_pdf_cached(path);text=app.App._prepare_structured_pdf_text(path,raw,total)
pages=physical_pages(text,total);t=time.monotonic();result,error=search_pages(path,pages,first,last,query)
out,sources=format_search(result,error);print(out);print(f'\nSüre: {time.monotonic()-t:.2f} saniye; eşleşen fiziksel sayfalar: {sources}')
if error or result.error_page is not None:raise SystemExit(1)
