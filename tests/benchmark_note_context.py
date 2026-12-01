"""Offline candidate inspection of a supplied PDF using production extraction.

PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_note_context.py /path/book.pdf [number]
Uses the normal app cache; prints document excerpts. Does not upload or modify
PDFs. Candidate counts are not accuracy or recall measurements.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_note_context import scan_note_context, format_note_context


def main(path,number=''):
    raw,count=app.read_pdf_cached(path)
    text=app.App._prepare_structured_pdf_text(path,raw,count)
    pages=physical_pages(text,count)
    start=time.monotonic(); result,error=scan_note_context(path,pages)
    print('Yerel tarama:',round(time.monotonic()-start,3),'sn')
    print(format_note_context(result,pages,error,number)[0])


if __name__=='__main__':
    if not 2<=len(sys.argv)<=3:raise SystemExit(__doc__)
    main(sys.argv[1],sys.argv[2] if len(sys.argv)==3 else '')
