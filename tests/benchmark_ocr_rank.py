"""Measure offline evidence search against an EXISTING OCR cache; no excerpts printed.

Usage: python tests/benchmark_ocr_rank.py /path/document.pdf /app/data 'soru'
OCR text remains in the existing application cache; this script never builds it.
"""
import os
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import fitz
import pdf_chat_app_v44 as app
import zeyrek_combined
from pdfchat_ocr_rank import search

if len(sys.argv)!=4:
    raise SystemExit('Kullanım: python tests/benchmark_ocr_rank.py /belge.pdf /veri_klasörü "soru"')
path,data,question=sys.argv[1:]
with fitz.open(path) as doc:count=len(doc)
# Restrict this diagnostic to the bundled backend to avoid optional downloads.
app._ZEYREK_BACKENDS[:]=[zeyrek_combined]
if not app._lemmatizer._ensure_loaded():raise SystemExit('Yerleşik Zeyrek yüklenemedi.')
start=time.monotonic()
result,error=search(path,['']*count,data,question,app._lemmatizer)
if error:raise SystemExit(error)
print('Saniye:',round(time.monotonic()-start,2),'fiziksel sayfa:',count,'OCR metni:',result.count,
      'boş:',result.empty,'hatalı:',result.failed,'işlenmeyen:',result.pending,
      'kısaltılan:',result.truncated,'taranan parça:',result.chunks,
      'eşleşen parça:',result.matched_chunks,
      'gösterilen fiziksel sayfalar:',[row.page for row in result.results])
