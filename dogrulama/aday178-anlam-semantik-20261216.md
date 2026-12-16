# Aday-178: cümle-seviyesi semantic sinyal — hizalama sıralaması (2026-12-16)

## Sorun (aday-177 kaydından devir)

İlk-madde %43,0'da tıkanmıştı; kalan sıralama-kaçıntıları **sözcüksel-boşluk**
sınıfı: çapanın ayırt-edici içeriği soruda geçmediği için kök-örtüşmesi onu
öne alamıyor. "Bu sınıfa sözcük-düzeyi sinyal yetmez; sıradaki aday:
cümle-seviyesi semantic" teşhisi konmuştu.

## aday-178 (src/pdfchat_yerel_anlam.py)

`hizala_cevap` adaylarına **soru ↔ aday-cümle kosinüsü** sinyali:

1. **Sinyal**: yerel MiniLM (havuz-paylaşımlı `acquire_embedding`); bileşiğe
   `W·kosinüs` eklenir (aday-177 bileşiğinin devamında, puanlayıcıdan ÖNCE).
   Yalnız SIRA değişir; puanlayıcı özellikleri korunur.
2. **Kesit (`_SEMANTIK_EN_COK=12`)**: yalnız ilk 12 aday gömülür; kuyruk 0
   alır (etiketsiz kalır). Süpürme: M=12, tam-gömmeden HER ölçümde iyi —
   kuyruk-dizginleme başlığı netleştiriyor (aşağıda tablo).
3. **Ağırlık (`_SEMANTIK_AGIRLIK=4.0`)**: süpürme 4-5 eş-en-iyi, ≥8 geriliyor.
4. **Ağ-yok sözleşmesi**: `_yerel_model_var()` kapısı — fastembed önbelleğinde
   `models--*` yoksa/AppImage gömülü kopyası yoksa motor hiç kurulmaz;
   `acquire_embedding` yerel dosyayla çalışır, indirme başlamaz.
5. **Dayanıklılık**: motor yok/bozuk/istisna → bugünkü kurallı sırayla birebir
   sürer (aday-66 ruhu); uzunluk-uyuşmazlığı savunması; test dikişi
   `_vektorle` + `_semantik_benzerlikler` monkeypatch noktaları.
6. **Varsayılan AÇIK** (`PDFCHAT_ANLAM_SEMANTIK=0` ile kapanır); kapı her
   çağrıda ucuz stat ile yeniden bakılır — model sonradan yüklenirse oturumda
   da devreye girer.

## Ölçüm (93 çift, gerçek altın set; tests/benchmark_anlam_semantik.py)

| Metrik | KAPALI | AÇIK (W=4, M=12) |
|---|---|---|
| Kanıt sayfa hit@1 | %71,0 | **%74,2 (+3,2)** |
| Kanıt sayfa hit@2 | %80,6 | **%88,2 (+7,6)** |
| Kanıt sayfa MRR | 0,795 | **0,830 (+3,5)** |
| İlk-madde çapa | %43,0 | **%45,2 (+2,2)** |
| Çapa-madde MRR | 0,500 | 0,514 (+1,4) |

Kitap bazlı sayfa-MRR: deprem +18,0, orgut +10,5, goswami +7,4, sengor +7,4,
kitap1 +1,2; kahneman −5,8, sinirlar −1,3 (2 gerileme, 6 iyileşme, 1 düz).
Gecikme: sıcak **0,06-0,13 sn/sorgu** (13 vektör); model-yükleme süreçte bir kez.

### Süpürme bulguları (kayıp-dersler)

- **Top-M kesiti kaliteyi ARTTIRDI**: M=None → MRR 0,813/ilk 43,0;
  M=12 → 0,830/45,2. Kuyruğun 0'lanması, semantik-zayıf derin adayların
  seçkiye girişini kesiyor.
- **Puanlayıcı kovası engelleyici DEĞİL**: kova 0,2→0,3/0,5/tam-yetki
  süpürmesi ilk-maddede SIFIR değişim → kova bağlaşımı geri alındı (0,2 sabit).
  Kalan sıralama sınıfı için çapa cümlesi semantic olarak da "soruya en
  yakın" değil — MiniLM yetenek sınırı; sıradaki kaldıraç komşu-cümle
  birleştirme (çapa-sınır 10) veya skor-0 adayların tutulması
  (aday-kümesi-dışı 15).
- W≥8 ilk-maddeyi GERİLETİYOR (%41,9) — aşırı-çekiş riski gerçek.

## Doğrulama

- `tests/test_yerel_anlam.py`: **36 passed, 2 skipped** — 8 yeni pin:
  env-kapalı çağrı-yokluğu, varsayılan-AÇIK, sahte-ölçer sıralama,
  motor-bozuk→kurallı-birebir, uzunluk-uyuşmazlığı-yok-sayılır,
  bileşik-eği-direkt, vektörle-dikişi, ağ-yok-kapısı (boş önbellek).
- `benchmark_anlam_semantik.py --gate --gate-onbellek-ister`: GATE OK
  (kapsama-marker deseni: koşum-bitişi marker'ı; W-gömme-kümesinden bağımsız).
- `benchmark_puanlayici.py --gate`: GATE OK (iki kol da sinyalli; kıyas geçerli).
- ci_yerel [4/5]'e 6. kapı bağlandı (`--gate-onbellek-ister`).

## Kalan

- kahneman/sinirlar gerilemeleri: soru-tipi-kısa sorularda semantic çekiş —
  tip-koşullu W denenebilir (tek-ölçüm, düşük-öncelik).
- İlk-madde kalanı: komşu-cümle birleştirme + skor-0 aday-tutma adayları
  (WORKLOG 4e).
