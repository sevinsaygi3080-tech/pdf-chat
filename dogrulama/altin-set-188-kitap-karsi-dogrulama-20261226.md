# Gerçek altın seti 176 → 188 çift + kitap-bazlı çapraz doğrulama (2026-12-26)

## Yeni kitap: `fiten`

- Kaynak: `Kitab'ul Fiten-türkçe.pdf` (USB, 565 sayfa, temiz Türkçe nesir;
  Arapça metin bloklarıyla karışık yapı sayesinde gürültüye dayanıklı bir
  getirme sınaması sunar).
- 12 çift, 12 farklı sayfa (40, 80, 120, 160, 200, 240, 300, 340, 400, 460,
  500, 540). Her çapanın **12/12'si** `benchmark_gercek_derlem._kanit_penceresi`
  üzerinde harfiyen doğrulandı (`HATA: 0`).
- `tests/benchmark_gercek_derlem.py --gate` (188 çift): **GATE OK**.
- `tests/benchmark_puanlayici.py --gate` (188 çift): **GATE OK**.
- Mevcut 9 kitabın eğitim/test bölme pinleri değişmedi
  (`tests/test_bm25_k1b.py::test_eski_kitaplarin_bolmesi_pinli` sözleşmesi korundu).

## 188-çift taban (ÜRETİM YOLU)

| Metrik | puanlayıcı kapalı | puanlayıcı açık (varsayılan) |
|---|---:|---:|
| İlk-madde-çapa | **%68,6** (129/188) | **%68,1** (128/188) |
| Çapayı içeren madde hit@2 / MRR | — | %76,1 / 0,738 |
| Kaynak-sayfa hit@1 / MRR | %85,6 / 0,894 | %84,0 / 0,883 |
| Çapa-dışı / sonraki-madde | — | 33 / 27 |

Eski 176 çifte göre (%69,9 / %69,3) ~−1,2 pn düşüş, yeni kitabın daha zor
olmasından kaynaklanır; bu, önceki ayarların kısmen mevcut kitaplara uyumlu
olduğunu gösteren sağlıklı bir genelleşme sinyalidir.

## Kitap-bazlı çapraz doğrulama (leave-one-book-out görünümü)

Her kitap, diğer 12 kitaptan bağımsız bir "görülmemiş veri" bloğu olarak
okunabilir (ayar/pencere/eşik kararları hiçbir kitaba özel değil):

| Kitap | n | ilk-madde | oran | çapa-dışı | sonraki-madde |
|---|---:|---:|---:|---:|---:|
| biat | 12 | 11 | %91,7 | 1 | 0 |
| goswami | 17 | 15 | %88,2 | 1 | 1 |
| karar | 12 | 9 | %75,0 | 1 | 2 |
| deprem | 15 | 11 | %73,3 | 1 | 3 |
| egilmez | 15 | 11 | %73,3 | 3 | 1 |
| kitap2 | 7 | 5 | %71,4 | 2 | 0 |
| kitap1 | 35 | 24 | %68,6 | 8 | 3 |
| sengor | 18 | 11 | %61,1 | 5 | 2 |
| kahneman | 15 | 9 | %60,0 | 1 | 5 |
| orgut | 16 | 9 | %56,2 | 3 | 4 |
| **fiten (yeni)** | **12** | **6** | **%50,0** | **2** | **4** |
| sinirlar | 14 | 7 | %50,0 | 5 | 2 |

Dağılım %50,0–%91,7 arası (ort. %68,1) — tek kitap ortalamayı ~±18 pn
sallayabiliyor. Bu yüzden 188 çift, 176 çifte göre daha güvenli A/B zeminidir;
yine de tek kitapta %5–10 pn kazanç elde eden bir ayarın genelleştiği
kabul edilmemelidir.

## Yeni kitabın bağımsız sınıflandırma kanıtı

`scripts/ilkmadde_kacirma_siniflandir.py` (188 çift; üretim yolu):
fiten'in 6 kaçırması şöyle dağılıyor:

- `sirada_sonraki_madde`: **4** (madde 2, 3, 3, 6)
- `capa_disi / adayda_var_sira70–71`: **2** (tam çapa aday havuzunda var,
  sırası 70/71)
- `top40_disi`: **0**, `tek_parcada_aday_yok`: **0**, `skor0`: **0**

Yani ayarlanmamış yeni kitapta **sözcüksel boşluk ve pencere oluşumu sorunu
yok**; darboğaz tamamen **sıralama/seçim sırası**. Bu, 176 çiftte çıkarılan
"sırada_sonraki_madde en büyük adreslenebilir sınıf" sonucunu bağımsız veriyle
doğrular; aday-211'deki kosinüs-rerank çürütmesinin ardından doğru yönün
*genel benzerlik* değil *yapısal/kanıt-bütünlüğü sinyali* olduğunu da destekler.

## Sonuç ve sınır

- Altın set artık **13 kitap / 188 çift**; tüm çapalar harfiyen doğrulanmış.
- Yeni kitap, model/eşik A/B'leri ve sıralama kaldıraçları için sızıntısız
  dış doğrulama bloğu sağlar.
- Üretim kodu değişmedi; AppImage/EXE (`2bee68f`) taze kaldı.
