# İlk-madde kalitesi — aday-177 (2026-12-16)

## Sorun

Öğrenen puanlayıcı ölçümü (aynı gün, `puanlayici-gercek-katki-20261216.md`)
puanlayıcıdan bağımsız bir taban zayıflığı gösterdi: extractive cevabın
İLK maddesi yalnız **%40,9** vakada kanıt çapasını içeriyor.

## Teşhis (93 çift, kategori dağılımı)

| Kategori | Adet | Anlam |
|---|---|---|
| ok | 38 | ilk madde çapayı zaten içeriyor |
| **sıralama** | **25** | çapa cümlesi aday kümesinde ama geride — düzeltilebilir |
| aday-kümesi-dışı | 15 | kanıt sayfa geldi ama çapa cümlesi adaylarda yok |
| çapa-sınır | 10 | çapa iki cümleye bölünüyor (madde-dışı) |
| NEDEN-filtresi | 5 | neden-işaretsiz çapa cümlesi süzüldü (bilinçli davranış) |
| aday-yok | 0 | kanıt sayfa top-40 parça'da hep var — getirme darboğaz değil |

Sıralama-sınıfı kök-nedeni: sorudaki genel kökler (`gör`, `iki`,
`kitab`, `bölümü`) dağıtıcı cümlelerle de eşleşiyor; çapanın
ayırt-edici içeriği soruda geçmediği için kök-örtüşmesi onu öne
alamıyor. Ayrıca soru-tipi özellikleri eğitilmiş modelde NEGATİF
ağırlıklıydı (sentetik-2-kitap artefaktı).

## aday-177 (src/pdfchat_yerel_anlam.py)

1. **Ayırt-edici kök sıralaması**: aday kümesi ≥8 iken bileşik skor
   = kurallı skor + 3·(aday-kümesi-üstü IDF ağırlıklı örtüşme oranı)
   + 2,5·(tırnak içi deyim hit'i, en çok 2). Ağırlık log2(1+N/(1+df));
   nadir kök ('bertalanffy') baskın, genel kök ('gör') zayıf. Kurallı
   skor özellik olarak KORUNUR (puanlayıcı girdisi değişmez).
2. **Tırnak-deyim bonusu**: sorudaki 'kapalı sistem' gibi tırnaklı
   deyimlerin tüm kelimeleri cümlede 5-önek ile geçiyorsa +2,5.
3. **Puanlayıcı kovalaması**: model p'si 0,2-kovalara kovulanır;
   kova içi ayırt-edici sıra korunur. Gerekçe: model gerçek sette
   iki ölçümde nötr-negatif çıktı; küçük p farkları kurallı sırayı
   bozmasın. Gelecekteki iyi bir model kovalar-arası sıralamayı
   yine de yönetir.

## Sonuç (93 çift, gerçek altın set)

| Metrik | önce | sonra (KAPALI) |
|---|---|---|
| Kanıt sayfa hit@1 (atıf listesi) | %66,7 | **%72,0 (+5,4)** |
| Kanıt sayfa MRR | 0,762 | **0,803 (+4,1)** |
| Çapa-madde hit@1 | %40,9 | **%43,0 (+2,1)** |
| Çapa-madde MRR | 0,477 | **0,505 (+2,9)** |

Puanlayıcı AÇIK (uygulamanın bugünkü hali) KAPALI'yı kovala sayesinde
 büyük ölçüde koruyor: 93 çiftte yalnız 2 sıra farkı, kaynak-MRR
0,795 (−0,8 puan — önceki −0,4'ün gürültü bandında).

**Hedef %60'a ulaşılamadı**: kalan sıralama-kaçıntıları sözcüksel
boşluk sınıfı — dağıtıcılar sorunun genel köklerini paylaşıyor,
çapanın ayırt-edici içeriği soruda yok. Bu sınıfa sözcük-düzeyi
sinyal yetmez; sıradaki aday: cümle-seviyesi semantic aday
(FastEmbed sorgu-cümle benzerliği, fusion altyapısı hazır).

## Doğrulama

- `tests/test_yerel_anlam.py`: 28 passed, 2 skipped (pinler yeşil).
- ci_yerel duman: ruff ✓, collect ✓, duman-batch ✓ (25 sn),
  beş benchmark kapısı ✓ (151 sn; sentetik-QA/soru-tipi/OCR-gürültü/
  gerçek-derlem/fusion GATE OK). Tek KIRMIZI: AppImage-dumanı —
  gömülü kod bayat (paralel oturumun src/ commit'leri; bu işle ilgisi yok).
- Ölçüm altyapısı kalıcı: `tests/benchmark_puanlayici.py --gate`
  (KAPALI/AÇIK kıyası, 0,05 gerileme-marjı).

## Kalan sınıflar ve adaylar

- aday-kümesi-dışı (15): cevap cümlesi soru köklerini hiç yansıtmıyor
  (`ortus==0` eleniyor). Aday: kanıt sayfa geldiğinde skor-0 cümleleri
  düşük-öncelikli aday olarak tutmak — cevap-şekli riski, ölçerek.
- çapa-sınır (10): çapa iki cümleye bölünüyor. Aday: komşu cümle
  birleştirme seçeneği.
- NEDEN-filtresi (5): bilinçli davranış (pinned test) — dokunulmadı.
