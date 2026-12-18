# aday-199 — Gerçek-derlem altın-seti genişletme (93 → 152 çift)

**Tarih:** 2026-12-18
**Amaç:** `tests/gercek_altin_set.toml` altın-setini 93 çiftten 152 çifte çıkarmak — "gerçek-derlem doğrulaması" dedik ama somut araç yoktu; parametre-ayarlarının (İzmir b=0,5, k1/b, fusion ağırlıkları, öğrenen puanlayıcı) engelini kaldıracak ölçek.

## Usul (madencilik)
- 8 kitap için 9'ar aday cümle, cümle-sınırları + anahtar-kelime madenciliğiyle seçildi (`/tmp/aday199_madenci.log`); kitap2 (8-sayfalık örnek, 7/8 sayfa zaten sette) genişletilmedi.
- Adaylar parafraz-soru + harfiyen-çapa'ya çevrildi; **her çapa kanıt-sayfada `_metin_duz` eşitiyle doğrulanmadan TOML'a girmedi** (`/tmp/aday199_ekle.py` + ekler). 59 adaydan 59'u doğrulandı ve eklendi.

## Sonuç (benchmark_gercek_derlem.py --gate, USB kitaplar takılı)

| Metrik | 93 çift (önce) | 152 çift (sonra) | Kapı |
|---|---|---|---|
| pair@1 | %67,7 | **%67,1** | ≥%60 |
| pair@5 | %90,3 | **%92,8** | ≥%85 |
| MRR | 0,783 | **0,781** | ≥0,70 |

GATE OK. Kitap-başına: deprem n=15 (%66,7/93,3/0,783), egilmez n=15 (%53,3/93,3/0,701), goswami n=17 (%64,7/94,1/0,774), kahneman n=15 (%73,3/86,7/0,794), kitap1 n=35 (%65,7/97,1/0,784), kitap2 n=7 (%85,7/100/0,929), orgut n=16 (%68,8/93,8/0,785), sengor n=18 (%72,2/88,9/0,820), sinirlar n=14 (%64,3/85,7/0,726).

pair@1 0,6 puan düştü, pair@5 2,5 puan yükseldi — genişleme dengeli; eşiklerin tamamı rahat.

## @5 kaçıranlar (6 çift — iyileştirme hedefi)
kitap1 s.46 (rank 6, Foucault/kavram), kahneman s.7 (rank yok, doktor-tanı), kahneman s.511 (rank 6, bulunabilirlik), sinirlar s.259 (rank yok, öfke), sinirlar s.280 (rank 6, güç-almak), goswami s.133 (rank 8, Aspect-paradoks). Kalıbı: soyut-tanımlı sorular; parafraz-zinciri kısa kalıyor.

## Kitap-ağırlığı notu
kitap1 26→35 çift oldu (toplamın %23'ü, 500+ sayfalık en-büyük kitap) — kabul-edilebilir ama yeni-eklemelerde kitap1'e öncelik verme.

## Uygulama-tuzakları (kayıt)
- Soru-alanındaki `"` TOML'da `\"` OLMALI; `""` (ikiye-katla) `"""` blok-dizgesi yanılgısına düşürüyor — iki satır bozuk-doğdu, düzeltildi.
- Çapalar OCR-artifaktlarını BİREBİR taşımak zorunda: yumuşak-tire ('ve­ ya', 'lit­ re'), ligatür ('ﬁkir', 'keşiﬂerinden'), OCR-rakam ('l 937'). Doğrulama-geçmeyenler elle düzeltilmedi; sayfa/günlük-metninden yeniden kopyalandı.
- Madenci-günlüğü kitap-başına farklı önek-biçimi kullanıyor (`s.NN: --- Sayfa NN ---` yalnız bazılarında); regex-kitap-çakışması (deprem s.72 vs sinirlar s.72) için benzersiz-anahtar-kelime araması kullan.

## Aynı seti kullanan diğer kapılar (152-sorgu koşumları, hepsi GATE OK)
- **fusion** (`benchmark_fusion.py --gate`, PDFCHAT_EMBED_ISLEM=yerel): "GATE OK — fusion katmanı taban korumasında." Kitap-başı bm25/semantic/fusion pair@1: deprem 67/40/87, egilmez 53/40/73, goswami 65/59/82, kahneman 73/47/87, kitap1 66/43/63, kitap2 86/71/100, orgut 69/62/88, sengor 72/50/78, sinirlar 64/43/71 — fusion 9 kitabın 8'inde bm25'i yukarı çekiyor (tek istisna kitap1: 66→63).
- **havuz_vektor** (`benchmark_havuz_vektor.py --gate`): "GATE OK — açık bacak taban korumasında; kapalı bacak mutlak tabanda." (152 çift; kanal adet=10, taban=0,3, kesit=8; süre 102,1s/53,7s)
- **anlam_semantik** (`benchmark_anlam_semantik.py --gate`): "GATE OK — semantic-sinyal açık hali taban korumasında." Sinyal-etkisi: kaynak-MRR +3,8 puan, ilk-madde +3,3 puan; 29 çiftte hâlâ ilk-atıf-kaçırma (iyileştirme-hedefi).
- Koşum-süresi notu: fusion 152-sorgu ~62dk (gömme-kurulumu baskın); bu set büyüdükçe CI-süresi izlenmeli.

## Etki
İzmir-kararı (b=0,5, n=2), k1/b-ayarları, fusion-ağırlıkları ve puanlayıcı-yenileme artık gerçek-veri 152-sorgu-sunumunda doğrulanabilir; sentetik-2-vaka-overfit'ine en büyük panzehir bu setin ölçeğidir.
