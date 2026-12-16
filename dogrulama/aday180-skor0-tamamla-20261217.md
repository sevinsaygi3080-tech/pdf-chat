# aday-180: skor-0 tamamlama (kural-A) — ÇÜRÜTÜLDÜ (2026-12-17)

4e teşhisinin `kosu-tumu-elisti` sınıfını (7 çift) kapatmak için kural-A
uygulandı ve gerçek altın sette ölçüldü: **kaynak-MRR −1,1 puan, sıfır çift
düzeltiyor**; hedef sınıftaki 7 çiftin hiçbiri kıpırdamadı. Kod env-kapılı
(PDFCHAT_HAVUZ_SKOR0; varsayılan KAPALI) korunur — ölçüm aracı
`tests/benchmark_skor0_tamamla.py` (kapı `--gate`, bağlanmadı).

## Uygulama (ölçülen yapı)

Kural-A: BM25 top-40 parçalarından **en az bir pozitif cümle üreten** parçanın
skor-0 cümleleri (≥4 kelime) aday havuzuna kuyruğa eklenir; sırayı aday-178
sinyali (W=4,0) taşır; sinyal-kesiti önceliği pozitif-ilk-12 + skor-0-ilk-8
(+ vektör-kanalı ilk-8, kapalı). Aday-179 dersi sınır olarak işledi: yalnız
sorguya sözcüksel olarak yakın parçaların içeriği tamamlanıyor.

## Ölçüm (93 çift, sıcak kasa; süre 8,3s / 54,8s)

| koşum | hit@1 | hit@2 | MRR | ilk-madde | çapa-MRR |
|---|---|---|---|---|---|
| KAPALI | %74,2 | %88,2 | 0,830 | %45,2 | 0,514 |
| AÇIK (kural-A) | %72,0 | %88,2 | 0,819 | %45,2 | 0,514 |

Bozulan: kitap2 s.7 (1→2), sengor s.19 (1→2) — aday-179'un bozduklarının
ikisi. Düzelten: **yok**. Hedef 7 çift (kitap2 s.3, sinirlar s.28/259,
goswami s.196, sengor s.43/79, deprem s.13): **hiçbiri kıpırdamadı**.

## Neden işe yaramıyor

Skor-0 cümleler havuza giriyor ama aday-178 sinyali onları çapa yapamıyor:
bu derlemde (OCR'lı Türkçe kitaplar) soru↔cümle kosinüsü çapa cümlelerini
komşularından ayırt etmiyor. Sinyalin ayırt edebildiği tek şey "yakın/uzak"
kabaca farkı — havuza yeni giren skor-0 cümleler çapa değil, çapaya
gölge çalan yarı-yakın cümleler oluyor (aynı bozulma deseni aday-179'daki
gibi: ilk-atıf 1→2). İlk-madde metriklerinin hiç kımıldamaması bunun
kanıtı: havuz genişlemesi madde-seçkisini değiştirmiyor, yalnız atıf-sırasını
kirletiyor.

## Kümülatif sonuç (4e → 179 → 180)

İlk-madde-rezidüünün (%45,2) havuz-tarafı açıklandı ve kapandı:
- derinlik (4e): sıfır etki (K=40/60/80 birebir aynı)
- komşu-birleştirme (4e): üst sınır 1-3 çift
- vektör-kanalı (179): −2,7 puan MRR, 0 düzeltme
- skor-0 tamamlama (180): −1,1 puan MRR, 0 düzeltme

Havuza kimseyi ekleyen mekanizma bu derlemede değer üretmiyor; kalan
kaldıraçlar havuz DIŞI: (1) **tip-koşullu W** (aday-178'in kahneman/sinirlar
gerilemeleri — sıralama-tarafı, havuz sabit); (2) **Türkçe-güçlü yerel
embedding modeli** (sinyalin ayırt-etme sınırı modelin kendisi); (3) belge-
bölmesi sonrası yapısal işler. Bu üçü ayrı aday olarak değerlendirilmeli.

## Yöntem notları

- Kural-A'nın mekanizması pin testleriyle kanıtlı (48 passed): pozitif-parça
  → skor-0 cümle girer; pozitifsiz-parça → girmez; yinelenen tek madde;
  env=0 birebir taban. Ölçüm-negatiflik mekanizma-değil, sinyal-sınırı.
- Süreç-içi bellek-kasası (aday-179'dan) süpürme maliyetini düşürdü:
  AÇIK koşum 54,8s (aday-179'da ~109s).
