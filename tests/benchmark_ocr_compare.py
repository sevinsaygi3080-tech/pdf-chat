"""One real local page; output includes the document's text. Never sends it online."""
import os,sys
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_ocr_compare import compare_page,format_comparison
if len(sys.argv)!=3:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_compare.py /yol/belge.pdf FİZİKSEL_SAYFA')
path=sys.argv[1];number=int(sys.argv[2]);raw,count=app.read_pdf_cached(path)
text=app.App._prepare_structured_pdf_text(path,raw,count)
result,error=compare_page(path,physical_pages(text,count),number)
report,sources=format_comparison(result,error)
print(report)
if result:print(f'\nSüre: {result.seconds:.2f} saniye; kaynaklar: {sources}')
else:raise SystemExit(1)
