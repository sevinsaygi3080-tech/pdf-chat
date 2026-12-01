"""Inspect already prepared PDF text locally; outputs statistics, not page text."""
import os,sys,time,hashlib
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_text_quality import scan_pages,warning
if len(sys.argv)<2:
    raise SystemExit('Kullanım: python tests/benchmark_text_quality.py /yol/belge.pdf [...]')
for path in sys.argv[1:]:
    h=hashlib.sha256(open(path,'rb').read()).hexdigest()
    start=time.perf_counter();raw,n=app.read_pdf_cached(path);text=app.App._prepare_structured_pdf_text(path,raw,n)
    prep=time.perf_counter()-start;pages=physical_pages(text,n)
    start=time.perf_counter();r=scan_pages(pages,examples=False);scan=time.perf_counter()-start
    start=time.perf_counter();w=app._scope_notice(text,n,False);scope=time.perf_counter()-start
    counts=[sum(getattr(p,k) for p in r.pages) for k in ('word_private','isolated_private','replacement')]
    assert hashlib.sha256(open(path,'rb').read()).hexdigest()==h
    print(f'{os.path.basename(path)} sha256={h} pages={n} chars={r.chars} scanned={r.scanned} blank={r.empty} skipped={r.skipped} word_pua={counts[0]} other_pua={counts[1]} replacement={counts[2]} affected={len([p for p in r.pages if p.word_private or p.replacement])} flagged={bool(warning(r))} prepare_s={prep:.3f} scan_s={scan:.3f} scope_s={scope:.3f}',flush=True)
