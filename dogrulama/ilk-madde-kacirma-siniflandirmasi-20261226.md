# 176 çift: ilk-madde kaçırmalarının güncel sınıflandırması (2026-12-26)

Ölçüm aracı: `scripts/ilkmadde_kacirma_siniflandir.py --json …`
(gerçek `ya.hizala_cevap`, aktif puanlayıcı, anlam-semantik önbellek;
`ya._ayirt_edici_sirala` enstrümante edilerek sıralı aday havuzu kaydedildi).
Tekrar üretilebilir; üretim kodu değiştirilmedi.

## Doğrulama

- 176 çift, **ilk-madde-çapa 122/176 = %69,3** (WORKLOG’daki aday-208 üretim
  sonucuyla birebir); kaynak-sayfa hit@1 149/176 = %84,7, MRR 0,887.
- Kaçırma toplamı **54**: 31 çapa hiçbir maddede yok, 23 çapa 2.+ maddede.
- Eski `/tmp/opencode/capa_siniflandir.py` sondası silinmişti; bu betik kalıcı
  ikame olarak eklendi ve aday-208 **sonrası** yığını ölçer (eskisi aday-203
  öncesi ölçümdü, doğrudan karşılaştırılamaz).

## Sınıflar

| Sınıf | Çift | Tüm kaçırmalar | Anlam |
|---|---:|---:|---|
| `sirada_sonraki_madde` | **23** | %42,6 | tam çapa seçilen gövdede var ama ilk madde değil (madde 2: 14, madde 3: 5, madde 4: 2, 7: 1, 8: 1; ort. sıra 2,87) |
| `capa_disi / adayda_var_sira≥20` | **11** | %20,4 | tam çapayı taşıyan skorlu aday sıralı havuzda var, ancak sırası 20–172 → bütçe/kesit/sıralama |
| `capa_disi / tek_parcada_aday_yok` | **10** | %18,5 | tam çapa tek bir top-40 parçasının gövdesinde var, fakat hiçbir cümle/pencere adayı tam çapayı kapsamıyor |
| `capa_disi / top40_disi` | **9** | %16,7 | çapa BM25 top-40 parçada hiç yok (yapısal sözcüksel boşluk) |
| `capa_disi / kismi_capa_govdede` | **1** | %1,9 | çapanın başı ve sonu seçilen gövdede, arası bölünmüş |

Aday sıraları (11 çift): 20, 25, 26, 29, 33, 39, 67, 79, 106, 124, 172 —
**hiçbiri ilk 20’de değil**, yani darboğaz seçim hatası değil, havuz
sıralaması/kesit bütçesi. `skor0` ve `sayfa_siniri` sınıfları güncel yığında
**0 çift** (aday-203/206/208 kanalları bunları absorbe etti).

## Kitap bazlı dağılım

| Kitap | çapa_disi | sonraki_madde | Kitap | çapa_disi | sonraki_madde |
|---|---:|---:|---|---:|---:|
| kitap1 | 8 | 3 | egilmez | 3 | 1 |
| sengor | 5 | 2 | orgut | 3 | 4 |
| sinirlar | 5 | 2 | deprem | 1 | 3 |
| kitap2 | 2 | 0 | karar | 1 | 2 |
| biat | 1 | 0 | kahneman | 1 | 5 |
| goswami | 1 | 1 | | | |

`kitap1` tek başına 11 kaçırmayla en yoğun kitap; `kahneman` 6 kaçırmanın 5’i
sonraki-madde sınıfında.

## Öncelik çıkarımı (başlanmadı)

1. **En büyük ve en ucuz hedef: `sirada_sonraki_madde` (23 çift, +13 pn tavan).**
   Çapa zaten gövdede; ilk maddeye taşınması için seçilen maddeler arasında
   “tam çapa kapsama / çapa-bütünlüğü” sinyali veya başlık-sırası düzeltmesi
   denenebilir. Sayfa-sırası bonusu ve tip-W ağırlıklarının bu sınıftaki etkisi
   ayrıca ölçülmeli.
2. **Havuz sıralaması/kesiti (11 çift, +6,3 pn tavan):** adaylar var, ilk 20’nin
   dışında. `_SEMANTIK_EN_COK`, vektör-kesit önceliği ve ayırt-edici sıralama
   özellikleri hedefli A/B ile incelenebilir; BM25 derinliği artırmak bu sınıfa
   dokunmaz (aday-202’de çürütüldü).
3. **Cümle/pencere oluşumu (10 çift, +5,7 pn tavan):** parça içinde çapa var,
   aday oluşmamış. aday-206/208 sonrası kalan biçimler (noktalama/elision/
   uzun cümle) ayrıca sondalanmalı.
4. **Sözcüksel boşluk (9 çift, +5,1 pn tavan):** BM25 dışı kanal ( embedding /
   eş-anlamlı genişletme ) gerekir; model A/B’si (sıra #6) buraya yönelik.

## Denenen ve ölçümle çürütülen kaldıraç (aday-211 pilotu)

`hizala_cevap` seçim sonrasında, seçilen maddelerin sırasını yalnızca
sorgu↔madde MiniLM kosinüsüyle yeniden sıralayan env-kapılı (`PDFCHAT_MADDE_RERANK`)
iki kip denendi; içerik, bütçe ve seçilen maddeler birebir korundu. 176 çift:

| Kip | puanlayıcı | ilk-madde | çapa-dışı | çapa hit@2 / MRR | kaynak hit@1 / MRR |
|---|---|---:|---:|---:|---:|
| `0` (BASE) | açık | **122 (%69,3)** | 31 | 0,773 / 0,747 | 0,847 / 0,887 |
| `0` (BASE) | kapalı | **123 (%69,9)** | 32 | 0,778 / 0,750 | 0,864 / 0,899 |
| `sayfa` (sayfa-içi) | açık | 116 (%65,9) | 31 | 0,727 / 0,718 | 0,847 / 0,887 |
| `sayfa` | kapalı | 117 (%66,5) | 32 | 0,739 / 0,724 | 0,864 / 0,899 |
| `1` (tüm madde) | açık | 97 (%55,1) | 31 | 0,642 / 0,639 | 0,705 / 0,796 |
| `1` | kapalı | 87 (%49,4) | 32 | 0,602 / 0,602 | 0,642 / 0,759 |

**Sonuç:** her iki kip de geriledi → kod geri alındı, varsayılan değişmedi,
artefakt yenilenmesi gerekmedi. Genel sorgu↔madde kosinüsü bu 23 çift için
**yanlış sinyal**: seçilen maddeler birbirine anlamsal olarak çok yakın olduğundan
kosinüs, çapayı taşıyan uzun/ayrıntılı madde yerine kısa geniş maddeleri öne
çıkarıyor (`1` kipinde kaynak hit@1 −14,2 pn). Dolayısıyla `sirada_sonraki_madde`
sınıfı embedding benzerliğiyle değil, **etiketsiz yapısal/kanıt-bütünlüğü
sinyaliyle** (ör. sorgu-kökü kapsama yoğunluğu, sayfa+paragraf tutarlılığı,
öğrenen puanlayıcıya çapa-kapsama özelliği ekleme) ele alınmalı. Bu bulgu
model A/B'si (#6) beklentisini de daraltır: yalnız model değiştirmek bu sınıfı
çözmez.

## Çürütülmüş / kapalı sınıflar

`skor0` (0), `sayfa_siniri` (0), BM25 derinliği K=80/120, kör sayfa bonusu,
komşu-cümle kapatma, `PDFCHAT_HAVUZ_SKOR0` ve `PDFCHAT_HAVUZ_SAYFA_CAPA`:
güncel yığında ya absorbe edildi ya da ölçümle geriledi; geri açılmamalı.
