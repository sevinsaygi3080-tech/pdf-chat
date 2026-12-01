"""Optional synthetic comparison for the lexical supplement (no API calls).

Example: PDFCHAT_AUTO_DOWNLOAD=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    python tests/benchmark_surface_evidence.py
Requires a locally installed FastEmbed model; synthetic templated data does not
measure real-document or generated-answer accuracy.
"""
import os,sys,random
from pathlib import Path
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD','0')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pdf_chat_app_v44 as a
scenarios=[
 ('sürdürülebilirliğin','elektrik üretiminde','rüzgar santralinde elektrik üretimi','elektrikli araç boyası'),
 ('mikroplastiklerin','deniz canlılarına','deniz canlılarının sindirimine','denizcilik tarihi'),
 ('ormanlaştırmanın','toprak nemine','toprak neminin korunmasına','toplumsal sanat'),
 ('demiryollarının','yük taşımacılığındaki','yük taşımacılığı verimliliğine','yükseklik ölçümüne'),
 ('kuraklıkların','buğday verimine','buğday verimindeki azalmaya','buğday rengindeki değişime'),
 ('aşılamanın','bulaşıcı hastalıklara','bulaşıcı hastalıkların yayılmasına','bulaşık makinesine'),
 ('astronomların','yıldız ışığına','yıldız ışığı gözlemlerine','yıldırım gözlemlerine'),
 ('kütüphanelerin','çocuk okuryazarlığına','çocuk okuryazarlığını geliştirmeye','çocuk oyunlarına'),
 ('nehirlerdeki','kirletici maddelere','kirletici maddelerin izlenmesine','kiralık araçlara'),
 ('elektrikli','batarya ömrüne','batarya ömrünü uzatmaya','batarya imalatındaki renklere'),
 ('arkeologların','seramik buluntulara','seramik buluntuların tarihlendirilmesine','seramik kapların satışına'),
 ('meteorolojinin','yağış tahminine','yağış tahminlerinin doğruluğuna','yayın takvimine'),
 ('ekonomistlerin','enflasyon oranlarına','enflasyon oranlarının ölçülmesine','enerji tüketimine'),
 ('sporcuların','kas dayanıklılığına','kas dayanıklılığı gelişimine','kasa çeşitlerine'),
 ('hayvancılığın','metan salımına','metan salımının azaltılmasına','metal levhalara'),
 ('yazılımcıların','güvenlik açıklarına','güvenlik açıklarının saptanmasına','güvenlik kartlarının rengine'),
 ('mikroskopların','hücre görüntülerine','hücre görüntülerinin netliğine','hükümet raporlarına'),
 ('belediyelerin','atık yönetimine','atık yönetiminin verimliliğine','atletizm yarışlarına'),
 ('psikologların','uyku kalitesine','uyku kalitesi ile bellek ilişkisine','uydu görüntülerine'),
 ('eczacıların','ilaç etkileşimine','ilaç etkileşiminin azaltılmasına','ilahi şarkılara'),
]
random.seed(41);documents=[];questions=[]
for i,(anchor,subject,relevant,misleading) in enumerate(scenarios):
 marker=f'uzman_{i:02d}_sonuç'
 target=f'{anchor.capitalize()} {relevant} dair bir araştırma yapılmıştır. Bu çalışmayı yürüten araştırmacı {marker} olarak kaydedilmiştir.'
 decoy=f'{anchor.capitalize()} {misleading} ilişkin başka bir metindir. Bu bölüm ilgili araştırmacının kim olduğunu söylemez.'
 documents.extend([(target,marker),(decoy,None)])
 questions.append((f'{anchor.capitalize()} {subject} etkisini hangi araştırmacı incelemiştir?',marker))
for i in range(15):documents.append((f'Genel bölüm {i}. Bu sayfada gündelik eğitim ve toplumsal gözlemler anlatılmaktadır.',None))
random.shuffle(documents);text='\f'.join(f'--- Sayfa {n} ---\n{body}' for n,(body,_) in enumerate(documents,1));n=len(documents)
a._lemmatizer._ensure_loaded();bm=a.BM25PageIndex(a._lemmatizer);bm.build(text);sem=a.SemanticIndex();sem.build(text);e=a.ChatEngine('ollama','','m')
assert bm.is_ready and sem.is_ready
helper=a._conjunctive_surface_candidate
for budget in (1500,3000,6000):
 prior=after=0;changes=[]
 for q,marker in questions:
  a._conjunctive_surface_candidate=lambda *args:None;old=e.smart_context(q,budget,text,bm,sem)
  a._conjunctive_surface_candidate=helper;new=e.smart_context(q,budget,text,bm,sem)
  aa=marker in old.lower();bb=marker in new.lower();prior+=aa;after+=bb
  if aa!=bb:changes.append([marker,aa,bb])
 print('SYNTHETIC',n,'pages',len(questions),'queries',budget,'BEFORE',prior,'AFTER',after,'CHANGES',changes,flush=True)
a._conjunctive_surface_candidate=helper
