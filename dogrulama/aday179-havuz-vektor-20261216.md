# aday-179: havuza vektör-kanalı — ÇÜRÜTÜLDÜ (2026-12-16)

4e teşhisi sözcüksel-boşluk sınıfını kapatmak için hizala_cevap aday-havuzuna
soru↔parça kosinüsüyle vektör-kanalı eklendi ve gerçek altın sette (93 çift,
9 kitap) ölçüldü. Sonuç: kanal **her metrikte geriliyor, sıfır çift düzeltiyor**.
Kod env-kapılı (PDFCHAT_HAVUZ_VEKTOR; varsayılan KAPALI) korunur — ölçüm
aracı `tests/benchmark_havuz_vektor.py` (yeniden-ölçüm kapısı `--gate`).

## Uygulama (ölçülen yapı)

- `_vektor_parcalar(indeks, anlam)`: indeksin tüm parçaları bir kez gömülür
  (indeks-nesnesine memo; motor yoksa memo yazılmaz), soru↔parça kosinüsüyle
  en-yakın `_VEKTOR_PARCA_ADEDI=10` parça (taban 0,30) havuza cümleleriyle
  girer; skor=0 kabul, sırayı aday-178 sinyali (W=4,0) taşır; dedupe
  (sayfa+temiz-cümle, BM25 lehine).
- Sinyal-kesiti önceliği: BM25 ilk-12 + kanal ilk-8 (`_semantik_benzerlikler`
  `oncelik` parametresi) — aksi hâlde kanal adayları kesit dışı kalırdı.
- Ağ-yok sözleşmesi: `_yerel_model_var` kapısı; motor yoksa kanal sessizce
  kapalı, sıralama bugünkü hâliyle birebir.

## Karar-testi (kahneman, korpus 3985 parça)

| çift | çapa-parçasının vektör-sırası | kanal top-10 | kaynak-sırası |
|---|---|---|---|
| kahneman s.511 (sözcüksel-boşluk) | **3318/3985 (benz=0,383)** | çapa yok | None→6 (yan-etki) |
| kahneman s.79 (kontrol) | 483/3985 (benz=0,783) | **1. sırada** | 1 (bozulmadı) |

Hedef sınıf için vektör-modeli (paraphrase-multilingual-MiniLM-L12-v2) çapa-
parçasını korpusun alt-çeyreğine koyuyor — kanal top-10'u onu hiç göremiyor.
Kontrol çiftinde kanal çapayı 1. sıradan getiriyor (mekanizma çalışıyor).

## Gerçek-set ölçümü (93 çift, sıcak kasa 17.342 vektör)

| koşum | hit@1 | hit@2 | MRR | ilk-madde |
|---|---|---|---|---|
| KAPALI (aday-178 yolu) | %74,2 | %88,2 | 0,830 | %45,2 |
| AÇIK (kanal) | %69,9 | %86,0 | 0,803 | %44,1 |

Süpürme: (adet×taban) ∈ {5,10,20}×{0,20;0,30;0,40} altı noktanın **hepsi
birebir aynı** (0,803 / %69,9 / %44,1) — kanal adaylarının etkisi ayardan
bağımsız.

Kanalın bozduğu çiftler (kapalı-düzgün → açık-kaçak): egilmez s.62 (1→2),
goswami s.91 (1→2), kitap2 s.7 (1→2), sengor s.19 (1→3). Düzelttiği çift:
**yok**.

## Neden zarar veriyor

Yarı-ilgili parçalar benz 0,6-0,8 bandında yoğunlaşıyor; W·benz bileşeni
(W=4,0) bunları zayıf kurallı skorlu gerçek çapa-cümlelerinin önüne geçirip
ilk maddeden indiriyor. Sözcüksel-boşluk çapalarını ise (bu derlemde OCR'lı
Türkçe kitaplar) soru↔parça modeli zaten ayırt edemiyor (benz 0,38 — alt
çeyrek). Kısacası: **sayfa-seviyesinde fusion kazancı (aday: fusion pair@1
%77,4) cümle-seviyesi madde-seçkisine transfer olmuyor.** 4e'nin "yapısal
kaldıraç" hipotezinin vektör-kolu budur ve ölçüyle çüründü.

## Yöntem notları (tekrar-edilmesin)

- Korpus gömme bu makinede ~3,3-5 vektör/sn (4 CPU, paralel oturum yüküyle);
  12.860 parça ≈ 60-75 dk → kasa-önce ön-ısıtma şart (17.342 vektör kalıcı).
- Kanal-testinin ilk koşusu script-değişkeni gölgelemesiyle çöktü ve kasasız
  gömme (20 dk) yok oldu: **önce kalıcı kasaya bağla, sonra ölç.**
- `_birim_vektor` artık liste-girdiye dayanıklı (np.asarray) — sahte motorlar
  ve sıra-dışı dikişler için.

## Sonuç ve sıradaki aday

aday-179 kapatıldı: vektör-kanalı havuz-admission mekanizması olarak zararlı,
varsayılan KAPALI. Kalan ilk-madde kaldıracı (4e kaydıyla uyumlu):
**skor-0 koşu cümlelerinin tutulması** (7 çift; `_cumle_skoru > 0` şartı koşu
cümlelerini havuza sokmuyor) ve/veya **tip-koşullu W** (aday-178 kaydındaki
kahneman/sinirlar gerilemeleri). Vektör-yolu yalnız parça-sıralamasında
(fusion benchmark katmanı) değer üretiyor; madde-seçkisine girmeden kalmalı.
