# aday-214: havuz-rerank (aday-188) güncel 188-çift yığında yeniden ölçüm (2026-12-26/27)

## Bağlam

aday-202 (176 çift, aday-208 **öncesi**) havuz-rerank’ı gerileme ile
çürütmuştu (ilk-madde %54,0→%52,8). O tarihten bu yana aday-206/207/208/210/211
çalışmaları aday havuzunu ve pencere oluşumunu köklü değiştirdi; eski kararın
güncelliği kalmadı. Yeni 188-çift sette (aday-214 ölçümü) yeniden ölçüldü.

## Sonuç (188 çift, üretim yolu, sıcak e5 npz-önbelleği)

| Konfigürasyon | puanlayıcı | ilk-madde | çapa-dışı | çapa hit@2 / MRR | kaynak hit@1 / MRR |
|---|---|---:|---:|---:|---:|
| BASE (`PDFCHAT_HAVUZ_RERANK=0`) | açık | **128 (%68,1)** | 33 | 0,761 / 0,738 | 0,840 / 0,883 |
| **RERANK (`=1`, K=5)** | açık | **137 (%72,9)** | 33 | 0,782 / 0,766 | 0,851 / 0,889 |
| BASE | kapalı | 129 (%68,6) | 34 | 0,766 / 0,741 | 0,856 / 0,894 |
| RERANK | kapalı | 138 (%73,4) | 34 | 0,782 / 0,768 | 0,867 / 0,900 |

- İlk-madde **her iki bacakta da +9 çift (+4,8 pn)**; 27 çift değişti
  (18 kazanç / 9 kayıp).
- Kaynak-sayfa hit@1 +1,1/+1,1 pn, MRR +0,6 pn; çapa-MRR +2,8 pn —
  **hiçbir metrik gerilemedi** (aday-202’nin tersine).
- `rerank_kapali` (puanlayıcı kapalı) 138/188 = %73,4 ile koşumun en yüksek
  noktası: e5 rerank’ı puanlayıcı etkisinden bağımsız katkı veriyor.

## İstatistiksel değerlendirme

- McNemar exact (18/9 uyumsuz çift): **p ≈ 0,122** — tek başına %5 seviyesinde
  anlamlı değil; %95 yaklaşık CI fark için [−0,006, +0,102].
- Güçlü yan: iki bağımsız bacakta (puanlayıcı açık/kapalı) aynı yönlü +9 çift;
  tüm ikincil metrikler de aynı yönde. Sahte-kazanç olasılığı düşük, kesin kanıt
  değil.

## Maliyet ve koşullar

- e5-large motoru bu makinede çalışıyor (ilgili/alakasız kosinüs 0,896/0,761 —
  motor sessiz kapanmıyor). Soğuk koşumda sorgu başına ~5 passage gömmesi
  (~1 vektör/sn bu CPU’da) ≈ ~5 sn ek gecikme; npz önbelleği (13,3 MB,
  ~1.650 vektör) sıcakken ek maliyet yok.
- fastembed 0.7.4 + `_model_rol_metni` ön ekleri (aday-186/210b) rerank
  yolunda zaten doğru; ölçüm geçerliliği için önce motor-canary yapıldı.

## Karar

- Varsayılan **KAPALI kalır** (`test_aday188`/`test_aday190` pinleri korunur):
  tek-ölçüm + p≈0,12 ile davranış-değişikliği onayı verilmez.
- Kaldıraç **aday** durumuna yükseldi: ikinci bağımsız koşum (aynı protokol,
  temiz önbellek) ve/veya altın setin bir sonraki genişlemesinde (188+ çift)
  kazanç tekrarlanırsa varsayılan AÇIK önerilir.
- Sınıflandırma bağlamı: rerank’ın kazandırdığı 18 çift büyük ölçüde
  `sirada_sonraki_madde` ve `adayda_var_sira≥20` sınıflarındandır —
  sıralama-darboğazı bulgusuyla tutarlı.
