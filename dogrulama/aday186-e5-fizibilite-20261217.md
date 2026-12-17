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
