"""Compare PDF heading placement and evidence selection; no generative API.

    PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_heading_order.py /path/wiki.pdf

Requires the exact Turkish Wikipedia PDF snapshot documented in README and a
locally available FastEmbed model. The before and after runs are separate
processes to avoid loading two models together. Both question groups refer to
this same PDF and partially shared evidence; they measure selected context,
not answer correctness. Runs can be slow and do not measure user hardware.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SHA='f0f5c796fdf39b8bb65685f3f428d250e4f1a63d47dbfbc159489df40f979055'
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from solar_system_evidence_questions import questions, additional


def run_phase(pdf,phase,output):
    import pdf_chat_app_v44 as app
    import pdfchat_layout_repair as repair
    if phase=='old':
        repair.repair_pdf_heading_order=lambda path,pages:(pages,0)
    raw,n=app.read_pdf_cached(pdf)
    text=app.App._prepare_structured_pdf_text(pdf,raw,n)
    pages=app._physical_pdf_pages(text)
    assert n==18 and len(pages)==18
    for question,page,pattern in questions+additional:
        if not re.search(pattern,pages[page-1],re.I|re.S):
            raise RuntimeError(f'Source evidence missing on page {page}: {question}')
    app._lemmatizer._ensure_loaded()
    bm=app.BM25PageIndex(app._lemmatizer);bm.build(text)
    sem=app.SemanticIndex();sem.build(text)
    if not bm.is_ready or not sem.is_ready:
        raise RuntimeError('Both indexes must be ready; check local FastEmbed and dependencies.')
    heading=[]
    for page,chunk,meta in zip(sem._page_map,sem._chunks,sem._chunk_metadata):
        if page==9 and 'Giuseppe Piazzi' in chunk.split('\n[...]')[0]:
            heading=list(meta.get('headings',()))
    print('PHASE',phase,'chunks',len(sem._chunks),'Ceres headings',heading,flush=True)
    engine=app.ChatEngine('ollama','','test')
    results={}
    for name,items in [('first',questions),('additional',additional)]:
        for budget in (2000,3000,4000,6000,8000):
            found=[]
            for q,page,pattern in items:
                context=engine.smart_context(q,budget,text,bm,sem)
                assert len(context)<=int(budget*.95)
                marks=list(re.finditer(r'--- Sayfa (\d+) ---',context))
                section={int(m.group(1)):context[m.end():marks[i+1].start() if i+1<len(marks) else len(context)]
                         for i,m in enumerate(marks)}
                found.append(bool(re.search(pattern,section.get(page,''),re.I|re.S)))
            results[f'{name}:{budget}']=found
            print('PHASE',phase,name,budget,sum(found),'/',len(found),flush=True)
    Path(output).write_text(json.dumps(results),encoding='utf-8')


def main():
    if len(sys.argv)==5 and sys.argv[1]=='--phase':
        run_phase(sys.argv[3],sys.argv[2],sys.argv[4]);return
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python tests/benchmark_heading_order.py /path/to/exact-wiki.pdf')
    pdf=str(Path(sys.argv[1]).resolve())
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest()!=SHA:
        raise SystemExit('PDF differs from the exact tested snapshot; recorded results are not comparable.')
    with tempfile.TemporaryDirectory(prefix='pdfchat-benchmark-') as tmp:
        outputs=[]
        for phase in ('old','new'):
            target=str(Path(tmp)/f'{phase}.json')
            subprocess.run([sys.executable,__file__,'--phase',phase,pdf,target],check=True)
            outputs.append(json.loads(Path(target).read_text(encoding='utf-8')))
        old,new=outputs
        for key,vals in old.items():
            items=questions if key.startswith('first:') else additional
            changes=[(items[i][0],a,b) for i,(a,b) in enumerate(zip(vals,new[key])) if a!=b]
            print('COMPARE',key,sum(vals),'->',sum(new[key]),'changes',changes,flush=True)


if __name__=='__main__':main()
