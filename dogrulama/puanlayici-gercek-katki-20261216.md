# Öğrenen puanlayıcı — gerçek-katkı ölçümü (2026-12-16)

## Ne ölçüldü

`tests/benchmark_puanlayici.py` — öğrenen cümle puanlayıcısı
(`src/pdfchat_puanlayici.json`, 11 özellikli lojistik model) ilk kez
**gerçek veriyle** ölçüldü. Model bugüne dek yalnız İKİ kitaptan
(/tmp/pdf.txt, /tmp/pdf2.txt) kurulan sentetik çiftlerle eğitilmişti
(`scripts/egit_puanlayici.py`). Araç aynı 93 çiftlik altın seti iki
koşumda geçirir; tek fark puanlayıcı:

- KAPALI: `hizala_cevap` kurallı skor sırasıyla seçer (model yokmuş gibi)
- AÇIK: gerçek model adayları yeniden sıralar (uygulamanın bugünkü yolu)

Aday kümesi iki koşumda birebir aynıdır (puanlayıcı yalnız sıralar;
adaylar modelden önce kurulur) — kıyas tarafsız. Gerçek `hizala_cevap`
çağrılır (ayna değil); BM25 indeksi gerçek-derlem kurulumuyla aynı.

## Sonuç (93 çift, 9 kitap)

| Metrik | KAPALI | AÇIK | Fark |
|---|---|---|---|
| Kanıt sayfanın atıf-listesi MRR | 0,762 | 0,758 | **−0,4 puan** |
| Kanıt sayfa hit@1 | %66,7 | %65,6 | −1,1 puan |
| Çapa-madde MRR (cümle-seviyesi) | 0,477 | 0,478 | +0,1 puan |
| İlk maddede çapa | %40,9 | %40,9 | 0 |

**Bulgu: modelin gerçek-veri katkısı nötr — hafif negatif.** 17 çiftte
sıra değişti; kazançlar (ör. kitap1 s.3: 2→1, kitap1 s.13: 2→1) ve
kayıplar (ör. goswami s.49: 1→2, sengor s.19: 1→4) birbirini dengelledi.
İlk-madde seçiminde tek fark bile yok.

Bu, öncelik-listesindeki şüphiyi doğruluyor: modeli yenilemeyi
engelleyen gerçek-veri doğrulaması yokluğuydu; doğrulama ilk kez yapıldı
ve model sentetik-2-kitap setine overfit çıktı.

## Ağırlık teşhisi

Model ağırlıkları (src/pdfchat_puanlayici.json): sapma −2,91; pozitifler
kurallı skor 1,95, örtüşme 1,32, erken-sayfa 0,85; **sorutipi
özellikleri NEGATİF**: tip_neden −0,49, tip_kac −0,54, tip_kim −0,28.
Yani model "soru tipine uyumlu cümle"yi cezalandırıyor — 2-kitaplık
sentetik setin artefaktı. Gerçek sette bu, doğru-tipte cümlelerin
geriye itilmesine yol açıyor (sengor s.19 kaybı tipik örnek).

## Puanlayıcıdan bağımsız taban zayıflığı

**İlk-madde-çapa %40,9** — extractive cevabın İLK maddesi yarından fazla
vakada kanıt çapasını içermiyor (iki koşumda da aynı). Bu, cümle-seviyesi
seçkinin asıl açık işi: puanlayıcı yenilense bile düzelmez; aday-üretim
(`_cumle_skoru`) veya ilk-madde stratejisi gödenmeli.

## Kararlar

1. **Kapı dosyada, ci_yerel'e BAĞLANMADI:** `--gate` puanlayıcı-AÇIK
   halin KAPALI halin MRR'ının 0,05 altına düşmesini KIRMIZI yapar
   (ikisi de aynı aday kümesinden). Model sabitken sonucu değişmeyeceği
   ve BM25/fusion kapıları retrieval'ı zaten koruduğu için duman
   profiline eklenmedi; **yeniden-eğitim sonrası elle koşulacak güvenlik
   ağı** olarak durur. Koşum: `.venv/bin/python tests/benchmark_puanlayici.py --gate`.
2. **Yeniden eğitim ayrı aday** (öncelik-2'nin ikinci yarısı): gerçek
   altın set (93 çift, 9 kitap) ile eğitim-verisi kurmak mümkün —
   ancak İLK-MADDE %40,9 tabanı düzelmeden puanlayıcı yenilemenin
   getirisi sınırlı; önce aday-üretim/ilk-madde işi.
3. Model dosyası MANIFEST'te kilitli; her değişim kayıt+ölçüm gerektirir.

## Yöntem notları

- Ortam: `.venv` (pymupdf 1.28.2, bm25s) — CI ile aynı; deterministik
  lemmatizer (benchmark töresi). Puanlayıcı toggling in-process
  `pdfchat_yerel_anlam._PUANLAYICI` üzerinden.
- 35 çiftte çapa cümle sınırında bölünmüş (maddeye sığmıyor) —
  madde-metrikleri n=58'de sayılır (çapa-sırası MRR'i tüm n'de).
- JSON rapor: `--json YOL` (çift-bazlı farklar dahil).
- Ölçüm süresi ~2,5 dk (9 kitaplık BM25 kurulumu + 93×2 hizala_cevap).
