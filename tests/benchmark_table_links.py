#!/usr/bin/env python3
"""Local, no-provider table-link inspection on a user-supplied PDF.

Usage: PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_table_links.py file.pdf
Reports candidates, not precision, recall, or answer accuracy. It never uploads
or modifies the PDF. Some other PDF models may initialize on app import.
"""
import os
import sys
from pathlib import Path
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_table_evidence import audit_table_links

if len(sys.argv)!=2:
    raise SystemExit('Kullanım: python tests/benchmark_table_links.py belge.pdf')
path=sys.argv[1]
raw,total=app.read_pdf_cached(path)
structured=app.App._prepare_structured_pdf_text(path,raw,total)
report,_=audit_table_links(path,physical_pages(structured,total))
print(report)
