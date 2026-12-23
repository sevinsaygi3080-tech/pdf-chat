# aday-203: ilk-madde-çapa teşhisi ve hedefli kaldıraçlar (2026-12-22/23)

**Hedef:** ilk-madde-çapa %60 (mevcut taban **%50,6** = 89/176; kaynak hit@1
%85,2, MRR 0,893; puanlayıcı kapalı/açık ilk-madde aynı).

Ölçüm aracı: `tests/benchmark_puanlayici.py` (176 çift, gerçek altın set;
`hizala_cevap` gerçek çağrılır). Teşhis sondaları (`/tmp/opencode/` altında
geçici, ölçüm amaçlı): `capa_siniflandir.py`, `secim_sira_teshis.py`,
`kismi_capa_teshis.py`.

## 1. Kör pilotlar (hepsi çürütüldü, üretim kodu değişmedi)

| Deneme | ilk-madde | kaynak hit@1 / MRR | Karar |
|---|---|---|---|
| Taban (komşu-cümle AÇIK) | %50,6 | %85,2 / 0,893 | — |
| `PDFCHAT_ANLAM_KOMSU_CUMLE=0` | %47,7 | %85,8 / 0,898 | AÇIK kalır (mevcut kazanç doğrulandı) |
| `PDFCHAT_HAVUZ_VEKTOR=1` | %49,4 | %83,5 / 0,885 | **GEÇERSİZ** (bkz. not) |
| `VEKTOR=1` + `HAVUZ_SKOR0=1` | %50,0 | %83,5 / 0,884 | **GEÇERSİZ** |
| `PDFCHAT_HAVUZ_SAYFA_CAPA=1` (kural-B) | %50,6 | %84,7 / 0,891 | **GEÇERSİZ** |
| Kör sayfa-bonusu taslağı | %44,9 | %73,3 / 0,807 | **GEÇERSİZ** (kod geri alındı) |

> **Ölçüm-geçerliliği notu (2026-12-23):** 2026-12-22 11:37'de eşzamanlı
> benchmark koşumları `tests/.anlam_vektor_cache/vektorler.npz` dosyasını
> bozdu (`BadZipFile: Bad CRC-32`). `_semantik_benzerlikler` bu hatayı sessizce
> yuttuğundan 11:37 sonrası yukarıdaki dört pilot ve ilk sweep BASE satırı
> **semantik sinyal KAPALI** koşuldu → rakamlar karşılaştırma için geçersiz.
> Bozuk önbellek silindi, `_kutu_kaydet` atomik (`tmp + os.replace`) ve
> `_kutu_yukle` `BadZipFile`-dayanıklı hale getirildi; tüm pilotlar ve
> aday-203 sweep temiz önbellekle, sıralı koşumda yeniden ölçülüyor.
> Aşağıdaki sınıflandırma sondaları doğrudan `_vektorle` (önbellek sarmalayıcısı
> olmadan) kullandığından **geçerlidir**.

## 2. Çapa-dışı-madde sınıflandırması (62/176 çift)

Top-200 BM25 parça taraması + `_cumle_skoru` ile (kurallı yol; açıkla ilk-madde
aynı):

| Sınıf | Çift | Oran | Anlam |
|---|---|---|---|
| `secim-sira` | 26 | %42 | çapa cümlesi havuzda POZİTİF ama yanıta hiç seçilmiyor |
| `top40-disi` | 23 | %37 | çapa-parçası top-200'de bile yok (4e'deki sözcüksel boşluk, yapısal) |
| `cumle-bolme` | 7 | %11 | çapa cümle-parça sınırında bölünmüş/normalize farkı |
| `sayfa-siniri` | 3 | %5 | çapa önceki sayfa + kanıt sayfasını birleştiriyor |
| `skor0` | 3 | %5 | çapa cümleleri top-40'ta ama tümü skor=0 |

**`secim-sira` mekanizma teşhisi** (seçim döngüsü enstrümante edilerek):

| Mekanizma | Çift | Anlam |
|---|---|---|
| `kismi-capa` | 22 | çapanın ilk 40 kr SEÇİLMİŞ maddede var, tam çapa hiçbir adayda yok |
| `havuzda-degil` | 28 | tam çapa sıralı adaylarda yok (top40-disi / NEDEN filtresi / skor0) |
| `bastirma` | 6 | aynı sayfada kısa seçilen cümle, uzun çapa-taşıyan adayı bastırdı |
| `butce` | 3 | 2400 kr bütçe dolmadan aday sıraya giremedi |

**`kismi-capa` alt-nedeni** (baş/son 40 kr'ın top-40 parça içindeki konumu):

| Alt-neden | Çift | Anlam |
|---|---|---|
| `tek-taraf` | 25 | çapanın yalnız bir ucu top-40 parçada; diğer ucu komşu paragrafta |
| `farkli-parca` | 9 | iki uç top-40'ta ama farklı parçalarda (paragraf sınırı aşılıyor) |
| `ayni-parca-komsu` | 1 | biat s.20: birleşik aday VAR (skor 7,6, tam çapa EVET) ama bastırıldı |

**Kök-neden özeti:** mevcut komşu-cümle birleştirmesi yalnızca **parça-içi**
ardışık cümleleri birleştirir. 62 çapa-dışı çiftin ~34'ü çapanın **paragraf
sınırını** aşması, ~6'sı ise **bastırmanın seçilen ⊂ aday yönü** nedeniyle
kaçıyor. `top40-disi` (23) yapısal sözcüksel boşluk — BM25 derinliği ve
komşu birleştirme bu sınıfa dokunmuyor.

## 3. Hedefli kaldıraçlar (aday-203, kapılı)

1. **`PDFCHAT_KOMSU_PARCA`** (`_komsu_parca_istek`, varsayılan KAPALI):
   top-40 parçasının aynı sayfadaki **fiziksel komşu parçasıyla** sınır
   cümlelerini birleşik aday olarak havuza ekler (`_chunks` / `_page_map`,
   `b_skor > 0`, (sayfa, metin) ile dedup, hata sessiz-yok-sayar).
2. **`PDFCHAT_BASTIRMA_UZAT`** (`_uzat_istek`, varsayılan KAPALI):
   seçimde `temiz ⊆ seçilen` yönü eskisi gibi saf yinelenme sayılıp elemlenir;
   `seçilen ⊆ temiz` yönünde yeni adayı düşürmek yerine **seçileni yerinde
   uzatır** (bütçe izin verirse; içine düşen diğer aynı-sayfa maddeleri atılır).
   Kapalıyken eski simetrik bastırma birebir sürer.

Birim testleri: `tests/test_aday203.py` (4 test — kapı ayrıştırması + iki
kanalın davranış kanıtı). Varsayılan kapalı davranışta `test_yerel_anlam` +
`test_aday201` 62 test geçer, ruff temiz.

## 4. 176-çift ölçüm sonuçları (temiz önbellek, sıralı koşum, 2026-12-23)

| Konfigürasyon | ilk-madde | kaynak hit@1 / MRR | çapa hit@2 / MRR | çapa-dışı |
|---|---|---|---|---|
| **BASE** (iki kapalı) | %50,6 | %85,2 / 0,893 | %57,4 / 0,552 | 63 |
| **A** (`KOMSU_PARCA=1`) | %50,6 | **%86,4 / 0,902** | %58,0 / 0,556 | 61 |
| **B** (`BASTIRMA_UZAT=1`) | %51,7 | %85,2 / 0,891 | %58,5 / 0,565 | 62 |
| **AB** (ikisi açık) | **%54,0** | %86,4 / 0,900 | **%59,1 / 0,579** | 61 |

AB, BASE'e göre **her metrikte** iyileşme sağlar: ilk-madde +3,4 pn (+6 çift),
kaynak hit@1 +1,2 pn, çapa-MRR +0,027, çapa-dışı 63→61. Puanlayıcı kapalı ve
açıkta ilk-madde aynı (%54,0); puanlayıcı kaynak MRR'ı 0,900→0,892 (−0,8 pn,
CI kapısı marjı 0,05 içinde).

Önbellek-dayanıklılık onarımı (`tests/benchmark_anlam_semantik.py`): bozuk npz
silindi, `_kutu_yukle` `zipfile.BadZipFile` yakalar, `_kutu_kaydet` pid-özel
tmp + `os.replace` ile atomik yazar. Böylece paralel koşumlar semantik sinyali
sessizce kapatamaz.
