#!/usr/bin/env python3
"""Inspect numbering on a user-supplied PDF locally; no API or file edits.

Examples:
  python tests/benchmark_page_numbering.py document.pdf
  python tests/benchmark_page_numbering.py document.pdf --printed 207
  python tests/benchmark_page_numbering.py document.pdf --label ' Long Label - 11'

These are candidate reports, not a precision/recall benchmark. Printed
numbers need visual ground truth, and metadata labels can intentionally differ.
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from pdfchat_page_numbering import scan_pdf,format_numbering

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('pdf')
group=parser.add_mutually_exclusive_group()
group.add_argument('--printed',default=None)
group.add_argument('--label',default=None)
args=parser.parse_args()
result,error=scan_pdf(args.pdf)
mode='printed' if args.printed is not None else 'label' if args.label is not None else 'inventory'
query=args.printed if args.printed is not None else args.label if args.label is not None else ''
text,_=format_numbering(result,error,mode,query)
print(text)
if error:
    raise SystemExit(1)
