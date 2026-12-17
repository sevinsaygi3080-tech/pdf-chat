# aday-186 — Türkçe-güçlü embedding fizibilitesi (e5-large vs MiniLM)

**Tarih:** 2026-12-17 · **Kapsam:** Fizibilite (repo-kodu değişmedi) · **Karar:**
kalite-EVET, tam-swap-ŞİMDİLİK-HAYIR; takip-adayı: quantize-ONNX + havuz-yeniden-sıralama

## Soru

`paraphrase-multilingual-MiniLM-L12-v2` yerine fastembed-listesindeki tek
Türkçe-güçlü aday `intfloat/multilingual-e5-large`, havuz-kanalındaki çapa-
sıralamasını iyileştirir mi? İyileştirirse maliyeti ne?

## Yöntem

Gerçek altın set (93 çift / 9 kitap) üzerinden iki faz:

1. **Faz-1 (yakalama):** `PDFCHAT_HAVUZ_VEKTOR=1` ile gerçek `hizala_cevap`
   yolunu koştum; `ya._vektorle` dikişini sarmalayıp her çiftin semantic-
   havuz kesitlerini + MiniLM vektörlerini yakaladım (87/93 çiftte havuz
   oluştu; 6 çiftte havuz boş). Çapa, havuz kesitleri içinde
   normalize-kapsamayla bulundu; MiniLM sırası kaydedildi.
2. **Faz-2 (kıyas):** Aynı sorgu + kesitler e5-large ile gömüldü
   (sorguya `query: `, cümleye `passage: ` öneki — **fastembed 0.7.4 bu
   önekleri EKLEMİYOR; swap olursa uygulama-katmanında eklenmeli**).
   Çapa-sıralaması e5 ile yeniden hesaplandı.

Araçlar: `/home/elma/e5_indir/faz1_yakala.py`, `faz2_kiyasla.py`
(ham veri: `veri.json`, `sonuc.json` — aynı dizin, depo-dışı).

## Faz-1 bulgusu (mini-bağımsız): 26 çiftte çapa havuza hiç girmemiş

87 havuzlu çiftin 26'sında çapa, havuz kesitlerinin hiçbirinde yok.
Bu çiftlerde HİÇBİR gömme-modeli kurtaramaz — sorun sıralama-katmanında
değil, havuz-seçimindedir. (aday-179'ın "sözcüksel-boşluk" teşhisinin
havuz-kanalındaki devamı; ayrı iş.)

## Faz-2 sonuç — e5 belirgin daha iyi (çapa havuzda olan 61 çift)

| metrik | MiniLM | e5-large |
|---|---|---|
| top1 | 19 (%31) | **36 (%59)** |
| top3 | 32 (%52) | **53 (%87)** |
| mean-rank | 4,41 | **2,02** |
| medyan-rank | 3 | **1** |

Çift-bazlı: e5 **37 kazandı / 7 kaybetti / 17 berabere** (kazanma %84).

**İlk-atıf-kaçıran alt-küme (ilk==0, 44 çift):** MiniLM top1 2/18 → e5
top1 6/18, mean 5,17→3,28. İyileşme gerçek ama bu alt-kümeyi çözmiyor —
oradaki ana engel hâlâ havuz-seçimi ve hizalama-katmanı.

## Maliyet (tam-swap'ı bugün engelleyen taraflar)

| kalem | MiniLM (bugün) | e5-large |
|---|---|---|
| model boyutu | ~120 MB | **2,24 GB** (ONNX fp32) |
| vektör boyutu | 384 | **1024** (indeks RAM'i ~2,7×) |
| gömme hızı (bu CPU, 4 iş-parça) | ~100+/s | **~2,7/s** (1657 cümle / 4400 s) |
| 1000-sayfalık derlem indeks-süresi | dakikalar | **~3 saat** |

Sıcak-kasa (`tests/.anlam_vektor_cache`) ile her kesit yalnız bir kez
gömülür, ama ilk-indeksleme maliyeti kullanıcı-yoğunlu bir gecikme.

## Karar ve takip-adayları

- **Tam-swap şimdilik HAYIR.** Kalite-kazancı (+28 puan top1, medyan 1)
  gerçek ama gömme-hızı ve model-boyutu bugünkü dağıtım (Windows-EXE,
  AppImage) bütçesine uymuyor.
- **Takip 1 — quantize-ONNX denemesi:** qdrant deposunun
  `model_optimized.onnx`'u (int8) fp32'den ~3-4× hızlı olabilir; hız
  10/s üstüne çıkarsa indeksleme ~30 dk'ya iner ve swap yeniden
  değerlendirilir.
- **Takip 2 — havuz-yeniden-sıralama (rerank) modeli:** MiniLM indekslemede
  kalır; e5 yalnız her sorgunun üst-K havuz kesitlerini yeniden sıralar.
  Sorgu-başına ~20-40 kesit ≈ 8-15 sn — etkileşimli-süre dışı, ama
  "artalan-zenginleştirme" olarak önbellekli kullanılabilir.
- **Takip 3 (bağımsız, belki daha değerli):** 26 çiftlik havuz-kaçırma
  kümesi — çapa havuza girmeden hiçbir model kurtaramaz.

## Kanıt

- faz-1: 87/93 havuz, MiniLM top1 19/61, mean 4,41
- faz-2: e5 top1 36/61, mean 2,02; kazandı/kaybetti 37/7
- ortam: fastembed 0.7.4, ONNX fp32, 4 thread; indirme 2,24 GB
  (HF, 8-paralel aralık-indirme — ağ takılmalarına karşı)
- süresi: faz-1 (soğuk kasa) ~54 dk, faz-2 ~77 dk

## EK (takip-1/2, aynı gün): rerank-K simülasyonu + quantize denemesi

### Rerank-K (faz-2 verisinden, çevrimdışı hesap) — takip-2'nin kanıtı

Senaryo: MiniLM indekslemede kalır; her sorgunun MiniLM-üst-K havuz-kesiti
e5 ile yeniden sıralanır. Faz-2 verisi üstünde simülasyon (61 çift):

- MiniLM-üst-K içinde çapa varken e5'in onu K-dışına atması: **K=5'te 1
  çift, K=10 ve K=20'de 0 çift** → K=10 güvenli.
- MiniLM'in kaçırdığı 42 çiftten **20'si e5-top1'e geliyor**; rerank-10 ile
  beklenen top1 ≈ (19 − 3 e5-kırılan) + 20 = **36/61 (%59)** — tam-swap ile
  aynı kalite, sorgu-başına ~40 kesit yerine **10 kesit** gömme (~3,7 sn
  artalan, önbellekli).
- e5'in kaybettiği 7 çift küçük gerilemeler (1-2 → 2-6); hiçbiri çapa
  kaybı değil (e5-rank ≤ 6).

**Sonuç:** havuz-rerank, tam-swap'ın kalitesini 1/40 gömme-maliyetiyle
verir. Uygulama taslağı: hizala_cevap havuzunu MiniLM sırasına göre K=10
kesite indir → e5 (`passage: ` öneki) ile yeniden sırala → önbelleğe yaz
(aynı metin-SHA kasası).

### int8 quantize denemesi — ortam-kısıtıyla durdu

- qdrant reposunda quantize varyant yok (yalnız fp32 model.onnx+data).
- Yerinde `quantize_dynamic` (onnxruntime 1.32 + onnx 1.23) üç denemede de
  **uygulama-yeniden-başlatması** süreç öldürdü (quantize 10-20 dk
  kesintisiz istiyor; bu oturumda 4 yeniden-başlatma oldu). Ayrıca 7,9 GB
  RAM'de 2,2 GB proto + ara-kopya sınırda; TMPDIR=/home gerekti
  (/tmp tmpfs 2,4 GB'e taşınca Errno 28).
- CPU: i5-2430M (2 çekirdek/4 iş-parça, **pre-AVX2**) — int8 hızlanması bu
  kuşakta beklenen ~1,3-2×; 5,4 vektör/sn'de bile 1000-sayfa indeksleme
  ~1,5 saat → tam-swap kararını çevirmez. Quantize-yeniden-deneme daha
  güçlü/AVX2 makinede tek-oturumluk iş.
- CPU-notu: faz-2'nin 2,7 vektör/sn'i 4 iş-parçada zaten doygun
  (nproc=4) — thread-ayarı kazanım yok.

## EK-2 (havuz-kaçırma teşhisi, 26 çift) — takip-3'ün kova-ayrımı

Yöntem: kaçan her çift için (a) havuz-kesitleriyle en-yakın token-F1,
(b) çapanın 8'li-düz-şinglolarının kitap-metninde birebir arama,
(c) gold-sayfanın soruyla BM25 sayfa-sırası. Veri:
`/home/elma/e5_indir/kacirma_teshis.json` (+ `kacirma_26.json`).

| kova | adet | tanım |
|---|---|---|
| C — kitapta yok | **0** | hiçbiri değil: tüm çapalar kitap-kopyada birebir mevcut |
| B-derinlik | **10** | gold sayfa BM25'te >40. sırada ya da hiç (sözcüksel-boşluk) |
| B-havuz-kapasmiyor | **16** | gold sayfa BM25'te önde (12'si ≤16, 4'ü 1-2. sırada!) ama çapa havuz-kesitlerinde yok |

B-havuz-kapasmiyor'un alt-tipi: 26 kaçanın 5'inde en-yakın havuz-kesiti
**`[...]` elision'lu** — kesit metni kırpılmış olduğundan çapa kapsama ile
bulunamıyor (ölçüm-düzeltmesi kolay; uygulama-tarafı sıralama kesit-içinde
çalışmaya devam eder).

**Teşhis:** etki-sırası (1) sayfa→kesit akışında sızıntı — doğru sayfa
giriyor, çapanın kesiti girmiyor (12 çift; kesit-seçim derinliği/elision),
(2) sözcüksel-boşluk ile BM25-derinlik (10 çift — aday-179 sınıfı; semantic
kanalın derin-sayfadan kesit çekmesi gerekiyor), (3) elision-kapsaması
(5 çift; ölçüm-araçlarında bulanık-kapsama).

**Onarım-adayları:** (i) kesit-elision'lu kapsama yerine bulanık-kapsama
(benchmark/harness'ta hemen), (ii) havuz kanalında sayfa-başı kesit-dengesi —
BM25-üst sayfanın kesitlerini kanal-top-N'ünde dışlamasın, (iii) derin-sayfa
için semantic-kanalın kesit-adetini artırma (aday-179 sweep değerleriyle).

## EK-3 (A/B ölçümü): PDFCHAT_HAVUZ_SKOR0=1 kaçakları kurtarmıyor

Ölçüm: aynı faz-1 yakalama, tek fark `PDFCHAT_HAVUZ_SKOR0=1`
(`veri_skor0.json`; sıcak kasa 71 sn). Sonuç (93 çift):

- Kurtarılan kaçak: **1/26** (günde kırk-altı km çifti; MiniLM-rank 20)
- Geriye-düşüş (önce çapa-havuzdaydı): **0**
- ilk-madde oranı: %47,3 → %47,3 (değişmez)
- Ortak-çapalı 61 çiftte MiniLM: top1 19→19, mean 4,41→**4,69** (hafif kötü)
- havuzlu çift 87→86 (1 çiftte havuz boşalmış — kuyruk büyümesi yan-etkisi)

**Kök-nedeni kod-doğrulamalı:** kural-A (aday-180) yalnız **≥1 pozitif
cümlesi olan** parçanın skor-0 cümlelerini alır; 16'lık B-havuz-kapasmiyor
grubunda gold parçanın cümlelerinin TAMAMI skor=0 — kural hiç tetiklenmiyor.
(Ek boyut: bm25_rank sayfa-düzeyi; get_top_chunks parça-düzeyi seçiyor —
gold sayfanın parçası top-40 parça-dışında kalabilir.)

**Karar:** `_HAVUZ_SKOR0_VARSAYILAN` KAPALI kalır (ölçüm desteklemiyor).
Kalan kaçaklar için gerçek onarım **kural-B (sayfa-çapa)** olurdu: BM25
sayfa-sırası üst-N'de olan sayfanın tümü-skor-0 parçalarına da havuz-adağı.
Beklenti düşük-tutan not: eklenen skor-0 adayların sıralama-sinyali zayıf
(aynı MiniLM-cümle-sinyali bunları öne taşımıyor — mean-rank bozuldu).
Sayfa-çapa ancak e5-rerank ile birleşince değer üretebilir (havuza gir
ama sıralamayı e5 taşı).

## EK-4 (aday-187): kural-B uygulandı (env-kapılı, varsayılan KAPALI) — v1 ölçümü

Uygulama: `src/pdfchat_yerel_anlam.py` — `PDFCHAT_HAVUZ_SAYFA_CAPA=1` ile
hizala_cevap, üst parçaların ilk 10 sayfasına ait top-40-dışı parçaların
uygun cümlelerini skor-0 kuyruğa ekler (`_SAYFA_CAPA_SAYFA_ADEDI=10`,
`_SAYFA_CAPA_CUMLE_KESITI=8`); aday-178 sinyal kuyruğuna üçüncü grup olarak
katılır. Pinler: `tests/test_aday187.py` (3 test). Varsayılan kapalı —
env-unset davranışı değişmez.

Ölçüm (faz-5; `veri_sayfacapa.json`): kurtarılan kaçak **1/26**; geriye-
düşüş 0; ilk-madde %47,3→%47,3; ortak-çapalı 61 çiftte MiniLM top1 19→19,
mean 4,41→4,74. Kapılar: `benchmark_havuz_vektor --gate` GATE OK
(75,3/86,0/0,831 — baseline birebir); ruff temiz; 3 pin geçti.

**v1'in yetersizlik-teşhisi (v2 tasarımı için):** kural-B v1 mihneği
yanlış — üst **parçaların** sayfalarını açıyor; oysa gold sayfa **parça-
düzeyi** top-40'ta yok (sayfa-bulgu, sayfa-düzeyi toplam skordan geliyor:
üst-300 parçanın sayfa-başı toplamı, `benchmark_gercek_derlem._sayfa_siralamasi`
mantığı). **v2:** sayfa-çapa sayfa-düzeyi toplam-skordan açmalı
(get_top_chunks(sorgu, 120) → sayfa-başı toplam → üst-10 sayfa) ve
kuyruk-kesiti (ilk-8) sayfa-çapa için büyütülmeli; sıralamayı ise e5-rerank
taşımali. Bu birleşim (kural-B v2 + e5-rerank) aday-187'nin kalan işi.

## EK-5 (aday-187 devam): kural-B v2 ölçüldü — hat ölçümsel-ölü, kapatıldı

v2 uygulandı (mihnek: get_top_chunks(sorgu, 120) → sayfa-başı toplam →
üst-10 sayfa). İki koşum:

| varyant | kurtarılan kaçak | ort. havuz-boyu | ilk-madde | MiniLM mean-rank (ortak 61) |
|---|---|---|---|---|
| v1 (parça-sayfa mihnek, kesit 8) | 1/26 | 21→ | %47,3 | 4,74 |
| v2 (sayfa-toplam mihnek, kesit 8) | **0/26** | 19→27 | %47,3 | 4,72 |
| v2 + kesit 32 | 1/26 | 19→**50** | %47,3 | **5,11** |

Havuz şişerken mean-rank bozuluyor, ilk-madde hiç oynamıyor. **Neden-sonuç:**
kaçakların çapa cümlesi, açılan sayfaların kuyruğunda olsa bile skorlanabilir
havuza (aday-178 sinyal penceresi) giremiyor; girdiği tek durumda da MiniLM
sıralaması onu öne taşımıyor. Rerank havuz-IÇİ sıralar — çapa havuzda
yokken rerank etkisiz; havuzu 50'ye büyütmek ise rerank'ın 1/40 maliyet
avantajını yok eder (50 kesit × 2,7/s ≈ 18+ sn/sorgu).

**Kapanış kararı (aday-187):** kural-B hattı kendi başına ölçümsel-ölü.
Kod, env-kapılı ve varsayılan-KAPALI olarak depoda kalır (v2 mihnek +
kesit 8; davranış-değişmez gate'le doğrulandı). Kaçak 26'lık kümenin
onarımı bu mimaride değil: ya sayfa-düzeyi doğrudan e5-taraması (ayrı,
maliyetli fizibilite) ya da gold-set dışı bir çapa-eşleme onarımı.
Havuz-rerank, MiniLM-üst-10 havuzuyla sınırlı kalarak (faz-2'de kanıtlı
~%59 top1 potansiyeli) ayrı ve temiz bir iş olarak duruyor.

## EK-6 (aday-188): havuz-rerank uygulandı ve kontrollü A/B ile ölçüldü

Uygulama: `src/pdfchat_yerel_anlam.py` — `PDFCHAT_HAVUZ_RERANK=1` ile
hizala_cevap (ortak yol, vektör-kanalından bağımsız) ilk-10 **uygun** adayı
e5-large kosinüsüyle yeniden sıralar, kalan sıra korunur. Ağ-yok kapılı:
motor `PDFCHAT_E5_KASA` veya `system_dir()/models/fastembed-e5` kasasında
bir kez kurulur, yoksa süreç-içi "yok" sabitlenir ve sessizce pas geçilir
(üretim davranışı değişmez). Model kalıcı kasaya kopyalandı
(`~/.local/share/pdf-chat/data/system/models/fastembed-e5`, 2,1 GB).
Süreç-içi `_E5_OZBELLEK` sorgu+passage gömmelerini önbellekler. Pinler:
`tests/test_aday188.py` (5 test; 187+188 = 8 passed), ruff temiz.

**Ölçüm tasarımı:** aynı kod, tek-değişken iki koşum (93 çift, sıcak MiniLM
npz-kasa). Dikkat: benchmark yalnız `PDFCHAT_HAVUZ_VEKTOR`'u bacak-başına
ayarlar; rerank ortak-yolda olduğundan AÇIK-koşumda her iki bacakta da
aktifti — karşılaştırma temiz-koşumla yapıldı.

| koşum | hit@1 | hit@2 | MRR | ilk-madde | çapa-madde | ilk-atıf-kaçırma |
|---|---|---|---|---|---|---|
| temiz, vektör-kapalı | %75,3 | %86,0 | 0,831 | %47,3 | %47,3 / 0,528 | 23 |
| **rerank**, vektör-kapalı | **%77,4** | **%90,3** | **0,851** | %44,1 | %44,1 / 0,522 | 21 |
| temiz, vektör-açık | %72,0 | %84,9 | 0,812 | %47,3 | %47,3 / 0,528 | 26 |
| rerank, vektör-açık | **%77,4** | **%90,3** | **0,850** | %44,1 | %44,1 / 0,520 | 21 |

Bulgular:

1. **Sayfa-düzeyi gerçek kazanım** (aday-181'den beri en büyük tek-adım):
   vektör-kapalı bacakta hit@1 +2,1, hit@2 +4,3, MRR +0,020; vektör-açıkta
   +5,4/+5,4/+0,038. İlk-atıf-kaçırma 23→21 / 26→21.
2. **Cümle-seviyesi ve ilk-madde geriliyor**: çapa-madde hit@1 47,3→44,1,
   ilk-madde 47,3→44,1 (−3,2 her ikisi). Mekanizma: e5, sorguya semantik
   yakın ama çapa-cümlesini içermeyen (aynı sayfa komşusu) maddeleri
   çapa-maddesinin önüne alıyor — sayfa metrikleri yükselirken madde
   düzeyi düşüyor. Kullanıcı-görünür ilk madde için net bedel.
3. **Vektör-kanalının sıralama katkısını emiyor**: rerank açıkken
   kapalı≈açık (0,851/0,850). Temiz koşumda kanal semantic-üstünde yine
   negatif (75,3→72,0) — aday-179'un "düzelttiği çift: yok" bulgusu güncel
   yığınla aynen geçerli; kanal zaten varsayılan-kapalı, değişiklik yok.
4. **Maliyet ölçüldü**: soğuk koşum 1775 sn/93 çift ≈ **19 sn/çift**
   (~1,7 sn/gömme; fizibilite-raporundaki 2,7 gömme/sn kısa cümle-kesitleri
   içindi, uzun madde-metinlerinde 4-6 kat yavaş). Süreç-içi özbellekle
   sıcak koşum 1,3 sn/çift'e düşüyor ama geçiş-uzayı büyük. Üretimde
   sorgu-başına ilk-10 kesit soğuk ~17-19 sn → etkileşimli akışa uygun
   değil.
5. Faz-2'deki %59-top1 potansiyeli tam gerçekleşmedi: uygulama
   puanlayıcı-sonrası ilk-10'u sıralıyor; faz-2'nin havuz-kesitiyle küme
   birebir aynı değil.

**Karar:** varsayılan KAPALI kalır (`PDFCHAT_HAVUZ_RERANK` unset → bugünkü
davranış). Kazanım sayfa-düzeyinde gerçek ama (a) ilk-madde/çapa gerilemesi
kullanıcı-görünür, (b) gecikme etkileşim-dışı. Takip-adayları: (i) kalıcı
e5-önbellek (npz, madde-metni-SHA anahtarlı), (ii) seçici-rerank — yalnız
ilk-atıf-kaçıran durumlarda ikinci-tur (~21-26 çift), (iii) küçük-kesit
süpürmesi (K=3/5), (iv) faz-2-tarzı doğrudan havuz-kesit-rerank deneyi.

Kanıt: `/home/elma/e5_indir/havuz_rerank187.txt` (rerank-açık;
süre 1775,1s/118,0s), `/home/elma/e5_indir/havuz_temel_norerank.txt`
(temiz; 6,1s/5,6s).
