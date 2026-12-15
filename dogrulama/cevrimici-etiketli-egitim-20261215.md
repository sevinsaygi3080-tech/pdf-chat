# Çevrimiçi etiketli eğitim — 2026-12-15

Bu rapor canlı ölçümün kaydıdır. Ürün kodu değişmedi.
Varsayılan model dosyası `src/pdfchat_puanlayici.json` değişmedi.
Bu ölçümde kurulan aday modeller repoya girmedi.
Anahtarlar repoya girmedi. Rapor yalnız bu dosyadır.

## Yöntem

- Yeni PDF'ler:
  `ikideniz - Kur’an’da Geçen Gruplar_ Grup Dinamiği, Ruhsal Yapı ve Düşünme Biçimleri Üzerine Bir İnceleme.pdf`
  (8 sayfa) ve
  `ikideniz - Kur’an Kıssalarında Grup Dinamiği_ Psikanalitik, Bilişsel ve Sosyolojik Bir İnceleme.pdf`
  (12 sayfa).
  Metinler PyMuPDF ile çıkarıldı (`/tmp/pdf3.txt`, `/tmp/pdf4.txt`).
- Dışarıda bırakıldı:
  `Kitap-Banka_Muhasebesi_s.new_2.pdf` (metin katmanı bozuk yazıdır),
  `KGS2OTURUM2_1.pdf` (deneme sınavı metnidir, kitap sorusu kurulamadı),
  `dekont.pdf` (tek sayfalık havale belgesidir).
- Her yeni PDF için 8 soru kuruldu. Toplam 16 soru.
- Her soru için kural puanıyla ilk 12 aday cümle seçildi.
  Toplam aday: 169. Çevrimiçi model her soruda yalnız en çok
  3 cümleyi seçti. Pozitif etiket: 34.
  Bir soruda (`Kuranda hangi kavimler zikredilir`) model
  hiç cümle seçmedi. O soru yalnız negatif örnek verdi.
- Çevrimiçi işaret: Groq `openai/gpt-oss-20b`
  (bazı sorularda `openai/gpt-oss-120b`, son soruda `allam-2-7b`).
  Sıcaklık 0. Model cevap üretmedi. Yalnız numara seçti.
- Aynı 11 özellik kullanıldı. Özellik kodu değişmedi.
- Üç yapılandırma eğitildi:
  eski (118 örnek, kural etiketli), online-only (169 örnek),
  birleşik (118 + 169 = 287 örnek).
- Eğitim doğruluğu: eski 111/118 = %94,
  online-only 142/169 = %84, birleşik 226/287 = %79.
- Uçtan uca ölçüm aynı iki eski PDF ve aynı 10'ar soruyla yapıldı.
  Liste `/tmp/offline_learn.py` içindeki Q1 ve Q2 ile bire bir aynıdır.
- Puan kuralı: tam doğru = 2, kısmi = 1, yanlış/boş = 0.
  Puanlar yalnız gövdedeki `•` cümlelerinden gözle verildi.
  Eski yapılandırma PDF 1'de 13/20 ve PDF 2'de 9/20 verdi.
  Bu değerler `ogrenen-puanlayici-20261215.md` ile aynıdır.

## Sonuç

| Yapılandırma | PDF 1 | PDF 2 | Toplam |
|---|---|---|---|
| Eski model (varsayılan dosya) | **13/20** | **9/20** | 22/40 |
| Online-only | **11/20** | **10/20** | 21/40 |
| Birleşik | **11/20** | **10/20** | 21/40 |

Kurallı yol (öğrenen kapalı) PDF 1'de 14/20 ve PDF 2'de 9/20 dir.
Kaynak: `ogrenen-puanlayici-20261215.md` ve
`cevrimdisi-ekstraktif-ikinci-pdf-20261215.md`.

Değişen cevap sayısı (eski modele göre):
PDF 1: online-only 9/10, birleşik 7/10.
PDF 2: her ikisi de 8/10.

Hız (ortalama, saniye):

| Yapılandırma | PDF 1 | PDF 2 |
|---|---|---|
| Eski | 0,13 | 0,14 |
| Online-only | 0,17 | 0,14 |
| Birleşik | 0,12 | 0,14 |

## Gözlemler

- **Toplam puan yükselmedi.** Online-only ve birleşik 21/40 verdi.
  Eski model 22/40 verdi. Kurallı yol 23/40 verdi.
- **PDF 1 düştü: 13 → 11.** İki kayıp vardır:
  - NASIL: eski 2 → online-only 1, birleşik 1.
    Online-only listesi daha dar ve doğru cümlelerle başlıyor (s. 26).
    Ama listenin kalanı zayıftır. Eski liste daha doludur.
    Birleşik liste s. 41'de yarım cümleyle başlar.
  - OZET: eski 2 → online-only 1, birleşik 1.
    Eski model özet cümlelerini (s. 1) ilk sıraya koydu.
    Yeni modeller tez cümlelerini (s. 28) ilk sıraya koydu.
    Özet cümleleri listede geriye düştü (online-only 7-8. sıra).
- **PDF 2 yükseldi: 9 → 10.** Tek puan farkı NEDIR sorusundadır.
  - NEDIR: eski 1 → online-only 2, birleşik 2.
    Yeni modellerde ilk cümle tanım cümlesidir (s. 40).
    Eski ilk cümle içindekiler bloğuydu.
    PDF 2 raporundaki "tanım arkada kalıyor" sorunu giderildi.
- Diğer sorularda puan değişmedi:
  KIM 1 → 1/1 (birleşikte ilk cümle Ferenczi cümlesi oldu),
  NEDEN 1 → 1/1, NE_ZAMAN 0 → 0/0, KAC 0 → 0/0,
  NASIL 2 → 2/2, NEREDE 1 → 1/1, OZET 2 → 2/2,
  LISTE 0 → 0/0, GENEL 1 → 1/1.
- **NEDEN aynı kaldı: 1/2.** İlgili "bu yüzden" / "çünkü"
  cümlesi her modelde ilk sırada kaldı.
- **NE_ZAMAN, KAC, NEREDE, GENEL aynı kaldı.**

### Puan farkı (soru soru)

PDF 1 (eski → online-only / birleşik):
NEDIR 1 → 1/1, NE_ZAMAN 1 → 1/1, KAC 2 → 2/2, KIM 1 → 1/1,
NEDEN 1 → 1/1, NASIL 2 → 1/1, NEREDE 1 → 1/1,
OZET 2 → 1/1, LISTE 1 → 1/1, GENEL 1 → 1/1.
Toplam farkı: NASIL −1, OZET −1.

PDF 2 (eski → online-only / birleşik):
NEDIR 1 → 2/2, NE_ZAMAN 0 → 0/0, KAC 0 → 0/0, KIM 1 → 1/1,
NEDEN 1 → 1/1, NASIL 2 → 2/2, NEREDE 1 → 1/1,
OZET 2 → 2/2, LISTE 0 → 0/0, GENEL 1 → 1/1.
Toplam farkı: NEDIR +1.

## Sonuç

- Çevrimiçi etiket toplam puanı yükseltmedi.
  PDF 1'de 2 puan kaybedildi. PDF 2'de 1 puan kazanıldı.
- Kazanç gerçek ama dardır: PDF 2 NEDIR ilk sırası düzeldi.
  Eski hata (ön sayfa blokları tanımı gömer) bu soruda giderildi.
- Kayıp da gerçektir: PDF 1 NASIL ve OZET eski modele göre zayıfladı.
  Yeni etiketler OZET ve NASIL tiplerinde geriye düştü.
- Nedeni: yeni etiketler yalnız 16 sorudadır.
  OZET ve NASIL örnekleri azdır.
  Puanlayıcı ayrıca erken_sayfa özelliğini öğrenir.
  Yeni PDF'ler kısadır (8 ve 12 sayfa).
  Erken sayfa ağırlığı PDF 1'e taşınır.
  Bu da OZET ve NASIL sıralamasını bozar.
- **Varsayılan model değiştirilmedi.** Eski model dosyası kalır.
  Yeni modeller yalnız `/tmp` içinde kaldı.
- Gerçek kazanç için: daha çok PDF, her soru tipinden
  dengeli örnek ve anlam benzerliği özelliği gerekir.
  Çevrimiçi işaret yolu çalışır durumda kanıtlandı.
  Etiket sayısı 169 adaya çıktı. Ama kalite puanı artmadı.
  Veri çeşitliliği sorunu çözülmedi.
