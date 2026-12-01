"""Offline candidate counts for an explicitly supplied local PDF.

PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_citation_inventory.py /path/document.pdf [search-term]
Uses normal application page preparation and its cache. It does not modify or
upload the PDF; printed candidates can contain document text.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD', '0')
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_citation_inventory import scan_pages, format_inventory


def main(path, term=''):
    raw, count = app.read_pdf_cached(path)
    loaded = app.App._prepare_structured_pdf_text(path, raw, count)
    pages = physical_pages(loaded, count)
    start = time.monotonic()
    inv = scan_pages(pages)
    print('Tarama süresi:', round(time.monotonic()-start, 3), 'sn')
    print(format_inventory(inv, term)[0])


if __name__ == '__main__':
    if not 2 <= len(sys.argv) <= 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else '')
