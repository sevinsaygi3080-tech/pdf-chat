"""Local literal cross-reference inspection, not a correctness benchmark.

Examples:
  python tests/benchmark_crossrefs.py /path/document.pdf
  python tests/benchmark_crossrefs.py /path/document.pdf 'Şekil 1-3a'
Prints excerpts; never changes or uploads the PDF, opens URLs, or runs OCR.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pdfchat_crossrefs import parse_query,scan_pdf,format_crossrefs

if __name__=='__main__':
    if not 2<=len(sys.argv)<=3:raise SystemExit(__doc__)
    value=sys.argv[2] if len(sys.argv)==3 else ''
    query=parse_query(value) if value else None
    if value and query is None:raise SystemExit('Tam etiket biçimi gerekli: Şekil 1-3a veya Fig. 1.2')
    result,error=scan_pdf(sys.argv[1],query=query)
    print(format_crossrefs(result,error,value)[0])
    if error:raise SystemExit(1)
