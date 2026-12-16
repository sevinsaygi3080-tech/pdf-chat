# Gerçek-derlem altın seti — ilk ölçüm, 2026-12-16

Listenin 2 numaralı işinin başlangıcı: kullanıcının **gerçek PDF'leri**
üzerinde soru→kanıt-sayfa ölçümü. Sentetik süitler (aday-175/176) gerçek
derlemin uzunluğunu, başlık yapısını ve soru üslubunu taşımadığı için
b/k1/fusion/öğrenen-puanlayıcı kararları hep "gerçek-veride de böyle mi?"
sorusuna takılıyordu; bu set o soruyu ölçülebilir kılar.

## Madencilik bulgusu (kaynak-durumu)

- Uygulama-verisi: 6 sohbet oturumu (`sessions/*.toml.gz`) + 2 gerçek PDF
  (`pdf/`): *Dirençlilikten Nefret Ediyorum* (61 s., 304K karakter) ve
  *Kur'an'da Geçen Gruplar* (8 s., 11K karakter).
- Oturum kayıtları yalnızca soru+yanıt içerir; **hangi sayfanın kanıt
  olarak kullanıldığı kaydedilmemiş** → otomatik madencilik mümkün değil.
  Bu yüzden set, gerçek sayfa metinleri okunarak yazar-üretim yapıldı.

## Altın set (`tests/gercek_altin_set.toml`)

- 33 çift: kitap1 26 (s.3-58, bölümlere yayılmış), kitap2 7 (s.2-8,
  sayfa başına 1).
- Her çiftin `capa` alanı kanıt sayfadan harfiyen alıntıdır;
  `tests/benchmark_gercek_derlem.py` koşum başında **tüm çapaları canlı
  çıkarıma karşı doğrular** (33/33 geçti) — altın set kendi kendini
  kanıtlar, etiket-kayması KIRMIZI verir.
- Soru tipi karışık: nedir/ne, kaç, hangi, nasıl, neden, liste, özetle;
  rakamsal bilgi, kavram tanımı, isim ve liste içeren sayfalar yeğlendi.
- Yazar: altin-yazar alt-ajanı; bağımsız çapa-doğrulaması 0 hata; ikinci
  doğrulama canlı harnes koşumunda.

## Taban çizgisi — backend=bm25s 0.2.14 (`.venv`, pymupdf 1.28.2)

| Kitap  | n  | pair@1 | pair@5 | MRR   |
|--------|----|--------|--------|-------|
| kitap1 | 26 | %65,4  | %96,2  | 0,783 |
| kitap2 | 7  | %85,7  | %100,0 | 0,929 |
| **Genel** | 33 | **%69,7** | **%97,0** | **0,814** |

- @5 dışına düşen tek çift: kitap1 s.46 (rank=6) — Foucault
  "dayanıklılık çalışması" sorusu; ilk-5'te s.49/20/53/16/27 var.
- Sentetik süitle kıyas: sentetik Genel pair@5 %100 iken gerçek derlemde
  %97 — gerçek başlık/uzunluk dağılımının bedeli görünür hâle geldi.
- Yalnız BM25 yolu ölçülür; fusion/öğrenen puanlayıcı etkisi ayrı aday
  (listenin 4 numarası) için bekler.

## Ortam-notu ve kısıtlar

- System-python3 (pymupdf **2.1**) ile canlı çıkarım farklı metin
  üretir: 3 çapa farklı sayfaya düşer/doğrulamaz. Referans ortam
  `.venv` (pymupdf 1.28.2 — CI aynı); başka ortamda çapa KIRMIZI'sı
  çıkarım farkıdır, altın-set hatası değil. Bu, çıkarım-çıktısının
  sürüm-duyarlılığının ilk somut kanıtı (listenin 6. maddesiyle bağlı).
- Çift sayısı 33 — eşik yazmak için henüz küçük; 50-100'e uzatılınca
  `--gate` eklenir. PDF'ler kullanıcı-verisi olduğundan benchmark
  PDF yoksa "ATLANDI" deyip 0 ile çıkar (CI'da serbest).
