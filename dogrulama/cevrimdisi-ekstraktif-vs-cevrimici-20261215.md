# Çevrimdışı ekstraktif yol vs çevrimiçi model — 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Kod değişmedi. Anahtar bu repoda yoktur.

## Kurulum ve yöntem

- PDF: `Dirençlilikten Nefret Ediyorum.pdf` (Diego Fusaro). 61 sayfa, 298.152 karakter.
- Çevrimdışı yol: `pdfchat_yerel_anlam` + BM25 (`build_offline_answer`).
  Soru tipli sorularda önce anlama motoru çalışır; olmazsa klasik seçki çalışır.
- Çevrimiçi yol: Groq `openai/gpt-oss-20b`, uygulamanın `call_api` ve
  `smart_context` (11.500 karakter bütçe, BM25) yolu.
- Aynı 10 soru iki yola da soruldu. Her soru tipinden bir soru + 1 kontrol.
- BM25 kurulumu 68 saniye sürdü (bir kez). Ölçüm dışıdır.
- Çevrimiçi limit hataları bekleyerek yeniden denendi; 10/10 cevap alındı.
- Kalite puanları gözle verildi. Kural: tam doğru = 2, kısmi = 1, yanlış/boş = 0.
  Doğru cümleyi seçmek tek başına yetmez. Cümle soruyu gerçekten karşılamalıdır.

## Ölçüm tablosu

| Soru tipi | Soru | Çev.dışı yol | Çev.dışı puan | Çevrimiçi puan |
|---|---|---|---|---|
| nedir | Homo resiliens ne demektir? | klasik (GENEL algılandı) | 2 | 2 |
| ne-zaman | Berlin Duvarı ne zaman yıkıldı… | anlama | 1 | 2 |
| kaç | Corriere della Sera'da kaç kez geçmiştir? | anlama | 2 | 2 |
| kim | 'kayıtsızlardan nefret ediyorum' diyen kimdir? | anlama | 1 | 2 |
| neden | Yazar dirençlilerden neden nefret ediyor? | anlama | 0 | 2 |
| nasıl | Dirençliliği nasıl bir tutum olarak görüyor? | anlama | 2 | 2 |
| nerede | Eleştiri hangi bölümde başlıyor? | klasik (GENEL algılandı) | 0 | 2 |
| özet | Ana tezini özetle. | anlama | 2 | 1 |
| liste | Bölüm başlıklarını listele. | anlama | 1 | 1 |
| genel (kontrol) | dirençlilik | klasik | 1 | 2 |
| **Toplam** | | | **12 / 20** | **18 / 20** |

## Hız

- Çevrimdışı: 0,01-0,46 saniye. Ortalama 0,16 saniye.
- Çevrimiçi: 0,7-6,8 saniye. Ortalama 3,4 saniye.
- Çevrimdışı yol yaklaşık 20 kat hızlıdır. İnternet ve anahtar gerekmez.

## Hangi tipte iyi

- **Kaç (miktar, puan 2/2):** "72 kez" cümlesini ilk sıraya koydu. Çevrimiçi ile eşit.
- **Nasıl (yöntem, 2/2):** "Ana Fikir Özeti" cümlelerini buldu. Çevrimiçi ile eşit.
- **Özet (2/2, çevrimiçiden iyi):** En iyi cümleler kitabın "Ana Fikir Özeti"
  özetinden geldi. Çevrimiçi model ters yönlü ve bozuk bir özet verdi.
- **Nedir (2/2):** GENEL algılandı ama klasik yol iyi çalıştı. Çevrimiçi ile eşit.
- **Ne zaman (1/2):** Tarihi bulan cümleleri buldu ama kafa karıştırıcı cümleler
  de ekledi.

## Hangi tipte zayıf

- **Neden (0/2):** En zayıf tip. Soruyla ilgili cümle bulamadı. İlgisiz cümleler verdi.
- **Nerede (0/2):** "hangi bölümünde" sorusu GENEL algılandı. Anlama yolu çalışmadı.
  Klasik yol soruyu karşılayan cümle vermedi.
- **Kim (1/2):** Cevabı buldu ama gürültülü liste verdi. İlk cümle doğruydu.
- **Liste (1/2):** Başlıkları düzgün çıkaramadı. Çevrimiçi de zayıftı (1/2).
- **Genel (1/2):** Konu cümleleri verdi ama yapı kuramadı.

## Gözlemler

- Çevrimdışı yol cümleyi bulur ama cümle kuramaz. Sentez, nedensel açıklama ve
  birden çok bilgiyi birleştirme işlerinde zayıftır.
- Sorunun kökü belgede aynen geçiyorsa yol iyidir: tarih, sayı, tanım, özet cümlesi.
- Sorunun cevabı belgede dağınık ise yol zayıftır: neden, nerede, liste.
- Soru tipi algısı soruyu yanlış anlarsa anlama yolu devreye girmez:
  "hangi bölümünde" GENEL sayıldı, "ne demektir" GENEL sayıldı.
- Çevrimiçi model de kusursuz değildir. Özet sorusunda ters yönlü özet verdi.
  Liste sorusunda eksik başlık verdi. Ama diğer tiplerde hep 2 puan aldı.

## Sonuç

- Toplam: çevrimdışı 12/20, çevrimiçi 18/20.
- Çevrimdışı yol; tarih, sayı, tanım, özet ve yöntem sorularında kullanılabilir.
- Neden, nerede ve liste sorularında çevrimiçi model gerekir.
- Çevrimdışı yol saniyenin altında cevap verir. İnternet istemez.
- Bu sonuç tek PDF ve 10 soru içindir. Başka PDF'te farklı olabilir.
