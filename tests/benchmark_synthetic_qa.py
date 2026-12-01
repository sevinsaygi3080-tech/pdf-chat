import sys,time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pdf_chat_app_v44 as app
items=['güneşenerjisi','fotosentez','depremölçer','arıcılık','sismoloji','kütüphane','mikroplastik','demiryolu','biyolojik','konservasyon','toplumsal','hidroloji','ormanlaşma','nöronlar','astronomi','matematik','karbondioksit','göçmenler','radyasyon','meteoroloji']
pages=[f'--- Sayfa {p} ---\nBölüm {p}: Bu sayfada genel eğitim, toplumsal gelişme ve farklı gözlemlerden söz edilir. ' + ('Araştırma sonuçları dikkatle incelenmiş ve açıklanmıştır. '*6) for p in range(1,62)]
for i,word in enumerate(items):
 p=1+i*3; pages[p-1]+='\n\nBu çalışmanın özgün konusu '+word+' ile ilgilidir ve önemli veri içerir.'
text='\f'.join(pages)
app._lemmatizer._ensure_loaded();time.sleep(1)
idx=app.BM25PageIndex(app._lemmatizer);t=time.monotonic();idx.build(text);duration=time.monotonic()-t
found=0;first=0
for i,w in enumerate(items):
 expected=i*3; hits=idx.get_top_chunks(w,top_k=5); pages_found=[x[1] for x in hits];first+=bool(pages_found and pages_found[0]==expected);found+=expected in pages_found
print(f'61 sayfa; 20 yapay tek-kelime soru; BM25S indeksleme {duration:.2f} sn; recall@1={first}/20; recall@5={found}/20; chunks={len(idx._chunks)}; zeyrek={app._lemmatizer.is_active}')
