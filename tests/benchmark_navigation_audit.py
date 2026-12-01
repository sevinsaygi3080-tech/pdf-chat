"""Inspect explicit PDF navigation data locally (not an accuracy benchmark).

Example: python tests/benchmark_navigation_audit.py /path/document.pdf [links]
Never follows a link or uploads/changes the PDF. Output contains excerpts.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pdfchat_navigation_audit import scan_navigation,format_navigation

if __name__=='__main__':
    if not 2<=len(sys.argv)<=3:raise SystemExit(__doc__)
    r,error=scan_navigation(sys.argv[1])
    print(format_navigation(r,error,'links' if len(sys.argv)==3 and sys.argv[2]=='links' else 'contents')[0])
    if error:raise SystemExit(1)
