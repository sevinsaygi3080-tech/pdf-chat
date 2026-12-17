# Aday-190: kalıcı e5-önbellek + K-süpürmesi — rerank etkileşim-için uygulanabilir hale geldi

Tarih: 2026-12-17. Öncül: aday-188 (EK-6) rerank'ın sayfa-kazanımını
kanıtladı (+2,1 hit@1 / +0,020 MRR) ama soğuk maliyet (~19 sn/çift) ve
ilk-madde bedeli (−3,2) varsayılan-kapalı kararı getirmişti. Bu aday iki
bedeli de hedefledi.

## Uygulama

`src/pdfchat_yerel_anlam.py` — `_e5_benzerlikler` arkasına kalıcı katman:

- **Depo:** npz (MiniLM kasası deseni), varsayılan yol
  `system_dir()/models/fastembed-e5/goromme-onbellek-e5.npz` (model kasasının
  yanı); env `PDFCHAT_E5_ONBELLEK` yol verir, `0/false/...` kapatır.
- **Anahtar:** düz metin (süreç-içi `_E5_OZBELLEK`'in tek-namespace
  davranışıyla aynı); `model` alanı `_E5_MODEL_ADI` ile doğrulanır —
  uyuşmazsa önbellek tamamen yok sayılır.
- **Yazım:** yeni gömmeler her çağrıda atomik eklenir (tmp + replace);
  hata her adımda sessiz-yok-sayar — önbellek rerank'ı asla bozamaz.
- **Kapı:** önbellek yalnız rerank yolu çağırdığında etkin; rerank varsayılan
  KAPALI olduğu için unset-davranış değişmez.
- Pinler: `tests/test_aday190.py` (6 test: kapı, yol, yuvarla-yeni-süreç,
  model-invalidation, kapamada dosya-yazılmaz, kirli-bayrağı). 187+188+189+190
  = 20 pin; ruff temiz.

## Ölçüm (faz-6; `/home/elma/e5_indir/faz6_ksupurme.py`)

93 çift; her varyantın kapalı-bacağı (vektör-kanalı KAPALI + rerank AÇIK)
üretim-varsayılan yolunu temsil eder:

| varyant | hit@1 | hit@2 | MRR | ilk-madde | çapa-madde | kaçırma | süre/çift |
|---|---|---|---|---|---|---|---|
| taban (rerank off) | %75,3 | %86,0 | 0,831 | %47,3 | %47,3 / 0,528 | 23 | 0,06 sn |
| K=10 (soğuk) | %77,4 | %90,3 | 0,851 | %44,1 | %44,1 / 0,522 | 21 | **16,55 sn** |
| K=5 (sıcak) | **%77,4** | **%90,3** | **0,851** | %46,2 | %46,2 / **0,530** | 21 | **0,02 sn** |
| K=3 (sıcak) | %77,4 | %86,0 | 0,841 | **%48,4** | **%48,4 / 0,535** | 21 | 0,02 sn |

## Bulgular

1. **Kalıcı önbellek bedeli ~790× düşürdü:** soğuk koşum 1539,6 sn
   (958 benzersiz gömme diske yazıldı, 5,9 MB) → sıcak koşum 2,1 sn
   (0,02 sn/çift — yalnız kosinüs + önbellek-okuma). Süreç ölürse koşum
   kaldığı yerden devam eder (koşum ortasında dosya 2,3→4,6 MB büyüyerek
   gözlendi). Üretim sorgu-maliyeti: sıcak-kitap ~0,3-0,4 sn (yalnız sorgu-
   gömme) + kosinüs; yeni-kitap ilk sorguda ilk-K passage gömmesi.
2. **K=5 tatlı nokta:** K=10'un sayfa-kazanımını BİREBİR korur
   (77,4/90,3/0,851) ama ilk-madde bedelini yarıya indirir (−3,2→−1,1) ve
   çapa-MRR'ı tabanın üstüne çıkarır (0,530 > 0,528). Konum 6-10'un
   yeniden-sıralanması sayfa-sonucunu hiç değiştirmemiş — kazanç ilk-5'te
   yaşıyor.
3. **K=3 ilk-maddeyi AŞAR (+1,1: 48,4) ama hit@2 kazancını yitirir**
   (86,0 = taban). Sayfa-toplam koruma ile ilk-madde kalitesi ters
   gerilimde; K=5 denge noktası.
4. İlk-atıf-kaçırma tüm rerank varyantlarında 21 (taban 23) — K-bağımsız.

## Karar

- `_RERANK_KESIT_ADEDI` varsayılanı **10 → 5** (aday-188 pin'i güncellendi).
- Rerank **hâlâ env-kapılı KAPALI** (`PDFCHAT_HAVUZ_RERANK`): maliyet-engeli
  kalktı ama varsayılan-değişimi kullanıcı-kararıdır (aday-188 kararının
  ikinci yarısı: ilk-madde bedeli K=5 ile −1,1'e indi — varsayılan-açık
  tartışması artık bu bedel üzerinden yürütülür).
- Takip-adayları: (i) kitap-açılışında artalan-ısınma (tüm madde-vektörlerini
  önceden gömme → ilk sorgu bile sıcak), (ii) varsayılan-açık pilotu,
  (iii) fp16-anahtarlı depo (yarı-disk) — şimdilik gereksiz (5,9 MB).

## Kanıt

- `/home/elma/e5_indir/faz6_ksupurme.log` ve `faz6_ksupurme.json` (tam süpürme)
- `/home/elma/e5_indir/faz6_ksupurme.py` (ölçüm betiği)
- `~/.local/share/pdf-chat/data/system/models/fastembed-e5/goromme-onbellek-e5.npz`
  (kalıcı önbellek; 958 satır, 5,9 MB)
