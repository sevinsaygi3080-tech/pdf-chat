# Çevrimdışı ekstraktif yol vs çevrimiçi model — tekrar ölçümü, 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Kod değişmedi. Anahtar bu repoda yoktur.
Eski rapor: `cevrimdisi-ekstraktif-vs-cevrimici-20261215.md`.

## Kurulum ve yöntem

- PDF, sorular, çevrimiçi model ve bağlam bütçesi eskisiyle aynıdır.
- Çevrimdışı yol: `pdfchat_yerel_anlam` + BM25 (`build_offline_answer`).
- Çevrimiçi yol: Groq `openai/gpt-oss-20b`, `call_api` + `smart_context`
  (11.500 karakter bütçe).
- BM25 kurulumu bu ölçümde yaklaşık 53 saniye sürdü. Ölçüm dışıdır.
- Çevrimiçi limit hataları bekleyerek yeniden denendi. 10/10 cevap alındı.
- Kalite puanları gözle verildi. Kural aynıdır: tam doğru = 2, kısmi = 1,
  yanlış/boş = 0. Doğru cümleyi seçmek tek başına yetmez. Cümle soruyu
  gerçekten karşılamalıdır.

## Ölçüm tablosu (eski → yeni)

| Soru tipi | Soru | Algı (eski → yeni) | Yol (eski → yeni) | Çev.dışı puan (eski → yeni) | Çevrimiçi puan (eski → yeni) |
|---|---|---|---|---|---|
| nedir | Homo resiliens ne demektir? | GENEL → NEDIR | klasik → anlama | 2 → 2 | 2 → 2 |
| ne-zaman | Berlin Duvarı ne zaman yıkıldı… | NE_ZAMAN → NE_ZAMAN | anlama → anlama | 1 → 1 | 2 → 2 |
| kaç | Corriere della Sera'da kaç kez geçmiştir? | KAC → KAC | anlama → anlama | 2 → 2 | 2 → 2 |
| kim | 'kayıtsızlardan nefret ediyorum' diyen kimdir? | KIM → KIM | anlama → anlama | 1 → 1 | 2 → 2 |
| neden | Yazar dirençlilerden neden nefret ediyor? | NEDEN → NEDEN | anlama → anlama | 0 → 1 | 2 → 2 |
| nasıl | Dirençliliği nasıl bir tutum olarak görüyor? | NASIL → NASIL | anlama → anlama | 2 → 2 | 2 → 2 |
| nerede | Eleştiri hangi bölümde başlıyor? | GENEL → NEREDE | klasik → anlama | 0 → 1 | 2 → 2 |
| özet | Ana tezini özetle. | OZET → OZET | anlama → anlama | 2 → 2 | 1 → 2 |
| liste | Bölüm başlıklarını listele. | LISTE → LISTE | anlama → anlama | 1 → 1 | 1 → 1 |
| genel (kontrol) | dirençlilik | GENEL → GENEL | klasik → klasik | 1 → 1 | 2 → 2 |
| **Toplam** | | | | **12/20 → 14/20** | **18/20 → 19/20** |

## Hız (saniye)

| Yol | Eski ort. | Yeni ort. | Eski aralık | Yeni aralık |
|---|---|---|---|---|
| Çevrimdışı | 0,16 | 0,13 | 0,01-0,46 | 0,03-0,46 |
| Çevrimiçi | 3,4 | 3,3 | 0,7-6,8 | 0,8-7,3 |

- Çevrimdışı yol hâlâ yaklaşık 25 kat hızlıdır. İnternet ve anahtar gerekmez.
- Çevrimiçi hız ölçümü ağ ve limit beklemesine bağlıdır. Küçük fark anlamlı değildir.

## Ne değişti

- **Algı düzeltmeleri çalıştı.** "ne demektir" NEDIR sayıldı. "hangi bölümünde"
  NEREDE sayıldı. İki soru da artık anlama yolundan geçti.
- **Nedir: 2 → 2.** Klasik yol zaten iyiydi. Anlama yolu da tanım cümlesini buldu.
- **Nerede: 0 → 1.** Anlama yolu artık devreye giriyor. Cevap hâlâ kısmi:
  eleştirinin başladığı bölümü net söylemiyor. Ama odaklı ve ilişkili cümleler verdi.
- **Neden: 0 → 1.** Algı aynıydı. Kazanç okunaklılık düzeltmelerinden geldi:
  kısa artıklar gitti, sayfa etiketi her cümlede var. Liste hâlâ gürültülü.
  Birkaç ilişkili cümle içeriyor. Nedeni tek başına açıklamıyor.
- **Diğer tipler aynı kaldı.** Ne-zaman 1, kim 1, liste 1, genel 1.
- **Özet (çevrimiçi): 1 → 2.** Bu kez model doğru bir özet verdi. Çevrimiçi
  puanı +1 oldu. Çevrimdışı özet yine 2.

## Sonuç

- Toplam: çevrimdışı 12/20 → 14/20. Çevrimiçi 18/20 → 19/20.
- İyileştirme puan olarak +2 oldu. Bunun +1'i neden/nerede algısının
  düzelmesinden değil, okunaklılık ve yol seçiminden geldi. Asıl kazanç
  algıda: iki soru artık doğru yoldan geçiyor.
- Neden ve nerede hâlâ çevrimiçi modelin gerisinde. Bu, ekstraktif yolun
  sınırıdır: cümle seçer, neden kuramaz.
- Çevrimdışı yol saniyenin altında cevap verir. İnternet istemez.
- Bu sonuç tek PDF ve 10 soru içindir. Başka PDF'te farklı olabilir.
