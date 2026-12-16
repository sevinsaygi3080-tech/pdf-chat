# 4e teşhisi: komşu-cümle birleştirme + havuz derinliği — ÇÜRÜTÜLDÜ (2026-12-16)

aday-178 sonrası kalan ilk-madde-çapa boşluğunun (%45,2) iki aday mekanizması
ölçüldü. Her ikisi de kanıtla çürütüldü; kalan boşluğun kök-nedeni sözcüksel
boşluk (aşağıda).

## Teşhis 1 — kapasite-sınır sınıflandırması (33 çapa-dışı madde çifti)

93 çiftlik gerçek derlemde çapa-maddesi yanıt-gövdesinde olmayan 33 çift
`_cumle_skoru` havuzunda sınıflandırıldı:

| sınıf | çift | anlam |
|---|---|---|
| parca-top40-disinda | 14 | çapa-parçası BM25 top-40'ta hiç yok |
| birlestirilebilir-1lu | 9 | çapa tek aday cümlede ama seçki/sıra dışında |
| kosu-tumu-elisti | 7 | aday koşu cümleleri skor=0 |
| kismi-1/2 | 2 | çapa parça-içi kısmi |
| birlestirilebilir-2lu | 1 | komşu iki cümle gerçekten birleşebilir |

Birleştirme mekanizmasının (4e hipotezi) teorik üst sınırı 1-3 çift → çürütüldü.

## Teşhis 2 — havuz derinliği süpürmesi (k∈{40,60,80}, 93 çift)

`hizala_cevap`'ın `bm25_index.get_top_chunks(anlam.sorgu, 40)` derinliği
monkeypatch ile büyütülüp tam boru hattı simüle edildi (semantik sinyal AÇIK,
vektör önbelleği sıcak):

| K | kaynak MRR | hit@1 | hit@2 | ilk-madde | çapa MRR |
|---|---|---|---|---|---|
| 40 | 0,830 | %74,2 | %88,2 | %45,2 | 0,514 |
| 60 | 0,831 | %74,2 | %88,2 | %45,2 | 0,516 |
| 80 | 0,830 | %74,2 | %87,1 | %45,2 | 0,516 |

K=60/80 pratikte sıfır etki (MRR +0,001; K=80'de hit@2 bir çift geriliyor).
K=40 kontrol satırı yayınlanan aday-178 değerleriyle birebir — simülasyon sadık.

Çapa-parçası konumları (top-40-dışı 14 çift): 11'i **top-100'de bile yok**;
3'ü gömülü sırada — kitap1 s.23→48, orgut s.47→66, kahneman s.511→85.

**Yöntem notu (tekrar-edilmesin):** ilk sarmalayıcı `self.i.get_top_chunks`
çağırınca instance-attr gölgelemesiyle kendini çağırdı; ~998 kare sonra
RecursionError `hizala_cevap`'ın `except Exception`'ı tarafından yutuldu ve
boru hattı sessizce tam-belge fallback'ine geçti (kanıt: 998 çağrı + boş
havuz). Düzeltilmiş sarmalayıcı gölgelemeden ÖNCE bağlı özgün yöntemi saklar;
devre-kanıtı: 1 çağrı, havuz=100. Sessiz fallback, monkeypatch ölçümlerinde
tuzak.

## Kök-neden — sözcüksel boşluk

14 çapa-dışı çiftin çoğunda sorgu ile çapa-paragrafı çevresi **0-3 ortak
lemme** içeriyor (tam 0: kahneman s.511, egilmez s.62, kitap1 s.5, kitap1 s.23,
kitap2 s.6-sınıfı; 1: sinirlar s.91, orgut s.47). BM25 bu parçaları hangi
derinlikte olursa olsun sıralayamaz. Derinlik ve birleştirme bu sınıfa
değmiyor.

## Sonuç ve sıradaki aday

4e kapandı. Kalan ilk-madde kaldıracı yapısal: **hizala_cevap aday-havuzuna
vektör-kanalı** — BM25 top-40'ın yanına fusion-benchmark'taki semantic
katmanın parça-benzerliği eklenir (aday-179 adayı). İkincil aday: skor-0 koşu
cümlelerinin tutulması (7 çift; `_cumle_skoru > 0` şartı hiçbir koşu cümlesini
havuza sokmuyor).
