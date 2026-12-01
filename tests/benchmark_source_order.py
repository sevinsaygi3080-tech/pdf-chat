"""Optional real-PDF source-order benchmark, offline after model is available.

Run with the exact locally downloaded PDF referenced in README, e.g.:
    PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_source_order.py /path/to/wiki.pdf
It builds BM25 and FastEmbed once and never calls a generative model.  The two
question sets use the same document and sometimes the same evidence. The
results measure evidence selection, not answer quality or factual correctness.

Source: Turkish Wikipedia contributors, Güneş Sistemi, revision 38207553,
https://tr.wikipedia.org/wiki/G%C3%BCne%C5%9F_Sistemi ; CC BY-SA
https://creativecommons.org/licenses/by-sa/4.0/ .  PDF is NOT distributed here.
"""
import hashlib
import os
import re
import sys
from pathlib import Path

os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD', '0')
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pdf_chat_app_v44 as app
from solar_system_evidence_questions import questions, additional

EXPECTED_SHA256='f0f5c796fdf39b8bb65685f3f428d250e4f1a63d47dbfbc159489df40f979055'
if len(sys.argv) != 2:
    raise SystemExit('Usage: python tests/benchmark_source_order.py /path/to/exact-wiki.pdf')
pdf=Path(sys.argv[1]).resolve()
if hashlib.sha256(pdf.read_bytes()).hexdigest() != EXPECTED_SHA256:
    raise SystemExit('PDF differs from the exact tested snapshot; do not compare the recorded results.')
raw,n=app.read_pdf_cached(str(pdf))
text=app.App._prepare_structured_pdf_text(str(pdf),raw,n)
pages=app._physical_pdf_pages(text)
assert n == 18 and len(pages) == n
for question,page,pattern in questions+additional:
    if not re.search(pattern,pages[page-1],re.I|re.S):
        raise RuntimeError(f'Expected evidence missing from source page {page}: {question}')
print('Validated source evidence:',len(questions),'+',len(additional),'questions',flush=True)
app._lemmatizer._ensure_loaded()
bm=app.BM25PageIndex(app._lemmatizer);bm.build(text)
sem=app.SemanticIndex();sem.build(text)
if not bm.is_ready or not sem.is_ready:
    raise SystemExit('Both indexes must be ready; install dependencies and ensure FastEmbed model is locally available.')
engine=app.ChatEngine('ollama','','test')
selector=app._select_ranked_evidence

def has_evidence(context,page,pattern):
    marks=list(re.finditer(r'--- Sayfa (\d+) ---',context))
    sections={int(m.group(1)):context[m.end():marks[i+1].start() if i+1<len(marks) else len(context)]
              for i,m in enumerate(marks)}
    return bool(re.search(pattern,sections.get(page,''),re.I|re.S))

try:
    for name,items in [('first',questions),('additional',additional)]:
        for budget in (2000,3000,4000,6000,8000):
            before=[];after=[]
            for query,page,pattern in items:
                app._select_ranked_evidence=lambda chunks,max_chars,*args,**kwargs:selector(chunks,max_chars)
                old_context=engine.smart_context(query,budget,text,bm,sem)
                app._select_ranked_evidence=selector
                context=engine.smart_context(query,budget,text,bm,sem)
                assert len(old_context)<=int(budget*.95) and len(context)<=int(budget*.95)
                before.append(has_evidence(old_context,page,pattern))
                after.append(has_evidence(context,page,pattern))
            changes=[(items[i][0],x,y) for i,(x,y) in enumerate(zip(before,after)) if x!=y]
            print(name,'budget',budget,'before',sum(before),'after',sum(after),'of',len(items),'changes',changes,flush=True)
finally:
    app._select_ranked_evidence=selector
