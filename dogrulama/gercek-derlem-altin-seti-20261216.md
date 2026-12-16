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

- **v0 (33 çift):** kitap1 26 (s.3-58, bölümlere yayılmış), kitap2 7
  (s.2-8, sayfa başına 1).
- **v1 (+60 çift, aynı gün 2. tur — kullanıcı Ventoy-USB derlemini
  gösterdi):** 7 kitap daha — kahneman (10), sinirlar (8), goswami (9),
  egilmez (8), sengor (9), deprem (8), orgut (8). Kaynak konumları
  TOML'un `[kaynak.*]` tablosunda: uygulama dizini + USB kökü
  (`/media/elma/Ventoy/.../Document-reader/pdf`, 67 PDF/1,5 GB içinden
  doğal-metinli 7 kitap seçildi; çıkarma 0,2-4 s, 783-4761 krk/sayfa).
- Her çiftin `capa` alanı kanıt sayfadan harfiyen alıntıdır;
  `tests/benchmark_gercek_derlem.py` koşum başında **tüm çapaları canlı
  çıkarıma karşı doğrular** (93/93 geçti) — altın set kendi kendini
  kanıtlar, etiket-kayması KIRMIZI verir.
- Soru tipi karışık: nedir/ne, kaç, hangi, nasıl, neden, ne zaman, liste,
  özetle; rakamsal bilgi, kavram tanımı, isim ve liste içeren sayfalar
  yeğlendi. Yazarlar: altin-yazar alt-ajanları (33 + 27 + 33), bağımsız
  çapa-doğrulamaları 0 hata; ikinci doğrulama canlı harnes koşumunda.

## Taban çizgileri — backend=bm25s 0.2.14 (`.venv`, pymupdf 1.28.2)

**v0 (33 çift):** Genel %69,7 pair@1 / %97,0 pair@5 / MRR 0,814
(kitap1 %65,4/%96,2 — kitap2 %85,7/%100).

**v1 (93 çift, 9 kitap):**

| Kitap     | n  | pair@1 | pair@5 | MRR   |
|-----------|----|--------|--------|-------|
| kitap1    | 26 | %65,4  | %96,2  | 0,783 |
| kitap2    | 7  | %85,7  | %100,0 | 0,929 |
| kahneman  | 10 | %80,0  | %80,0  | 0,817 |
| sinirlar  | 8  | %62,5  | %75,0  | 0,708 |
| goswami   | 9  | %66,7  | %88,9  | 0,758 |
| egilmez   | 8  | %62,5  | %87,5  | 0,731 |
| sengor    | 9  | %66,7  | %88,9  | 0,790 |
| deprem    | 8  | %50,0  | %100,0 | 0,719 |
| orgut     | 8  | %75,0  | %87,5  | 0,826 |
| **Genel** | **93** | **%67,7** | **%90,3** | **0,783** |

- Genişleme pair@1'i 2 puan düşürdü (%69,7→%67,7), pair@5'i 6,7 puan
  (%97,0→%90,3): büyük kitaplarda (kahneman 617 s., sinirlar 321 s.)
  konu-tekrarlı bölümler sayfa-düzeyi ayırt etmeyi zorlaştırıyor —
  gerçek kullanımın görüntüsü, sentetik süitlerde bu boşluk görünmez.
- @5 dışı 9 çiftin dağılımı: kahneman 2, sinirlar 2, goswami/egilmez/
  sengor/orgut 1'er, kitap1 1. İzmir-vakası tipi OCR kaçağı yok.
- Yalnız BM25 yolu ölçülür; fusion/öğrenen puanlayıcı etkisi ayrı aday
  (listenin 4 numarası) için bekler.

## Kapı kararı

Çift sayısı 93 → **50-100 eşiği geçildi, kapı bağlandı**:
`benchmark_gercek_derlem.py --gate` → `ci_yerel.sh` [4/5] dördüncü kapı.
Eşikler tabanın güvenli altında (tek-kaçak kırılganlığı olmasın):
`overall_pair_at_1 ≥ 0,60`, `overall_pair_at_5 ≥ 0,85`, `overall_mrr ≥ 0,70`.
USB takılı değilse ölçülen kitap kalmaz → ATLANDI (CI-serbest).

## Ortam-notu ve kısıtlar

- System-python3 (pymupdf **2.1**) ile canlı çıkarım farklı metin
  üretir (v0'da 3 çapa farklı sayfaya düşer/doğrulamaz). Referans ortam
  `.venv` (pymupdf 1.28.2 — CI aynı); başka ortamda çapa KIRMIZI'sı
  çıkarım farkıdır, altın-set hatası değil. Çıkarımın sürüm-duyarlılığı
  listenin 6. maddesinin (tutarlılık denetimi) kanıtıdır.
- USB bağımlılığı bilinçli: kitaplar depoya kopyalanmadı (telif +
  kullanıcı kütüphanesi değişmesin); kayıp kitabın çiftleri ölçülmez,
  kapı ölçülen kitaplarla değerlenir.
