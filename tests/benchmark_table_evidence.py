"""Same-document evidence-selection benchmark, not answer accuracy.

Run: PDFCHAT_BUNDLED_FASTEMBED=/path/to/model python tests/benchmark_table_evidence.py /path/to/economy.pdf
Uses the exact Wikipedia snapshot in README. Separate processes avoid loading
both FastEmbed models into RAM.  No PDF is uploaded and no LLM is called.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SHA = 'b6f36547c21bbe7db4eb48eb8c672fe1b2088fd3e8445fb1fe41fe5990a77c24'
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

# query, physical page, row key, value, header; fixed for this snapshot.
TABLE_QUESTIONS=[
 ('1980 yılında Türkiye enflasyon oranı tabloda kaçtır?',9,'1980','110.6','Enflasyon'),
 ('1990 yılında Türkiye enflasyonu ne kadardı?',9,'1990','60.3','Enflasyon'),
 ('1994 yılı enflasyon oranı nedir?',9,'1994','104.5','Enflasyon'),
 ('2000 yılı enflasyon oranı yüzde kaçtır?',9,'2000','55.0','Enflasyon'),
 ('2004 yılında enflasyon oranı kaçtı?',9,'2004','8.6','Enflasyon'),
 ('2007 yılında Türkiye enflasyonu hangi düzeydeydi?',9,'2007','8.8','Enflasyon'),
 ('2010 için tabloda enflasyon oranı ne gösteriliyor?',9,'2010','8.6','Enflasyon'),
 ('Türkiye İş Bankası gelir ve kârı tabloda kaç milyar dolardır?',15,'Türkiye İş Bankası','14.58','Gelir'),
 ('Garanti Bankasının gelirleri tabloda kaç milyar dolar gösterilmiş?',15,'Garanti Bankası','9.53','Gelir'),
 ('2000 yılında dolar değişimi kaç TL olarak gösterilmiş?',10,'2000','628,477.02','Dolar Değişimi'),
 ('1990 için enflasyon endeksi ne olarak yazılmıştır?',10,'1990','0.34','Enflasyon Endeksi'),
 ('1980 yılındaki toplam iç büyüme kaç gösterilmiştir?',10,'1980','5,000,000','Toplam İç Büyüme'),
]
ORDINARY=[
 ('Türkiye Merkez Bankası hangi yıl kuruldu?',3,r'1930.{0,60}Merkez Bankası'),
 ('24 Ocak kararları hangi büyüme stratejisinin uygulanmasını başlattı?',4,r'dışa açık büyüme stratejisi'),
 ('Güneydoğu Anadolu Projesi kaç hidroelektrik santral içerir?',5,r'19 hidroelektrik santrali'),
 ('Türkiye tarım toprakları kaç milyon hektardır?',5,r'26,3 milyon hektarı tarımda'),
 ('Marshall yardımları hangi sektörde makineleşmeyi hızlandırdı?',6,r'Marshall Yardımları.{0,50}tarımda makineleşme'),
 ('Türkiye ilk resmi borsası ne zaman kuruldu?',14,r'1866.{0,80}Dersaadet Tahvilat Borsası'),
 ('İstanbul Altın Borsası hangi yıl kuruldu?',14,r'İstanbul Altın Borsası 1995'),
 ('Türkiye 2023 yılında ne kadar ihracat yaptı?',16,r'2023.{0,70}255.8 milyar dolar'),
 ('MTAya göre maden çeşitliliğinde Türkiye kaçıncı sıradadır?',16,r'Maden çeşitliliğinde 10. sıradadır'),
 ('Dünya bor rezervinin yüzde kaçı Türkiye’de bulunmaktadır?',17,r'Bor varlığı.{0,80}%72'),
 ('Türkiye petrol tüketiminin ne kadarını ithalatla karşılıyor?',17,r'petrol tüketiminin yaklaşık %90'),
 ('Yenilenebilir enerjinin toplam üretimdeki oranı belgede ne kadar?',18,r'yenilenebilir enerjinin toplam enerji üretimine oranı %25-26'),
]

def sections(context):
    marks=list(re.finditer(r'--- Sayfa (\d+) ---',context))
    return {int(m.group(1)):context[m.end():marks[i+1].start() if i+1<len(marks) else len(context)]
            for i,m in enumerate(marks)}

def run(pdf,phase,target):
    import fitz
    import pdf_chat_app_v44 as app
    from pdfchat_table_evidence import index_text
    raw,n=app.read_pdf_cached(pdf);text=app.App._prepare_structured_pdf_text(pdf,raw,n)
    physical=app._physical_pdf_pages(text)
    assert n==32 and len(physical)==32
    # The source row+column relations were also visually checked on pages 9,10,15.
    with fitz.open(pdf) as doc:
        refs={9:doc[8].find_tables().tables[0].extract(),
              10:doc[9].find_tables().tables[2].extract(),
              15:doc[14].find_tables().tables[1].extract()}
    for _,p,key,value,head in TABLE_QUESTIONS:
        rows=refs[p]; cols=[i for i,v in enumerate(rows[0]) if head.casefold() in re.sub(r'\s+',' ',str(v)).casefold()]
        assert cols and any(key.casefold() in ' '.join(str(v or '') for v in row).casefold()
                            and value in str(row[cols[0]]) for row in rows[1:]), (p,key,value,head)
    for q,page,pattern in ORDINARY:
        assert re.search(pattern,physical[page-1],re.I|re.S),q
    indexed=text if phase=='old' else index_text(pdf,text)
    app._lemmatizer._ensure_loaded();bm=app.BM25PageIndex(app._lemmatizer);bm.build(indexed)
    sem=app.SemanticIndex();sem.build(indexed)
    assert bm.is_ready and sem.is_ready
    engine=app.ChatEngine('ollama','','test');result={}
    for budget in (2000,3000,4000,6000,8000):
        table=[];ordinary=[];contexts=[]
        for q,page,key,value,head in TABLE_QUESTIONS:
            context=engine.smart_context(q,budget,text,bm,sem);contexts.append(context)
            section=sections(context).get(page,'')
            norm=lambda x:re.sub(r'\s+',' ',x).casefold()
            row=bool(re.search(re.escape(norm(key))+r'.{0,170}'+re.escape(norm(value)),norm(section)))
            table.append(row and norm(head) in norm(section))
        for q,page,pattern in ORDINARY:
            context=engine.smart_context(q,budget,text,bm,sem)
            ordinary.append(bool(re.search(pattern,sections(context).get(page,''),re.I|re.S)))
        result[str(budget)]={'table':table,'ordinary':ordinary}
        if budget==6000:
            try:
                import tiktoken
                enc=tiktoken.get_encoding('cl100k_base')
                result[str(budget)]['tokens']=sum(len(enc.encode(c)) for c in contexts)
            except Exception:pass
        print(phase,budget,'table',sum(table),'/',len(table),'ordinary',sum(ordinary),'/',len(ordinary),flush=True)
    Path(target).write_text(json.dumps(result),encoding='utf-8')

def main():
    if len(sys.argv)==5 and sys.argv[1]=='--phase':run(sys.argv[3],sys.argv[2],sys.argv[4]);return
    if len(sys.argv)!=2:raise SystemExit('Usage: python tests/benchmark_table_evidence.py /path/economy.pdf')
    pdf=str(Path(sys.argv[1]).resolve())
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest()!=SHA:raise SystemExit('PDF snapshot SHA-256 differs')
    with tempfile.TemporaryDirectory(prefix='pdfchat-table-benchmark-') as tmp:
        results=[]
        for phase in ('old','new'):
            out=str(Path(tmp)/(phase+'.json'))
            subprocess.run([sys.executable,__file__,'--phase',phase,pdf,out],check=True)
            results.append(json.loads(Path(out).read_text(encoding='utf-8')))
        old,new=results
        for budget in old:
            print('COMPARE',budget,'table',sum(old[budget]['table']),'->',sum(new[budget]['table']),
                  'ordinary',sum(old[budget]['ordinary']),'->',sum(new[budget]['ordinary']),flush=True)
        print('TOKENS cl100k, 6000:',old['6000'].get('tokens'), '->',new['6000'].get('tokens'))
if __name__=='__main__':main()
