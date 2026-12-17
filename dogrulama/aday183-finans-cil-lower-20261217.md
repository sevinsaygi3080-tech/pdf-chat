# aday-183 — finans_dogrulama çıl-lower onarımı

**Tarih:** 2026-12-17 · **Karar: KABUL — 2 nokta modül-kuralına alındı**

## Görev

aday-182 envanterinin kayıtta kalan-risk maddesi: `pdfchat_finans_dogrulama`
modülünde 2 çıl-lower noktası. Modülün kendi İ-güvenli yardımcısı `_kucuk`
(satır 44; 'İ'→'i' önceden-çevir + .lower()) zaten 100/245. satırlarda
kullanılıyordu — iki kalan nokta aynı kurala alındı.

## Kanıt

`_taksit_kontrol` (satır 278): `"taksit" not in satir.lower()` — 'TAKSİT'
yüzeyi Python-.lower() ile 'taksi̇t'e (i + U+0307, 2 kr) bölündüğünden
anahtar-sözcük kaçıyor ve **taksit-kontrolü hiç ateşlemiyor**:

```
["AYLIK TAKSİT 1.250,00 TL — 4 ay", "GENEL TOPLAM 5.000,00 TL"]
öncesi:  []                              (sessiz-kaçırma)
sonrası: [{'kural': 'Taksit', 'durum': 'geçti',
           'detay': '1.250,00 TL × 4 = 5.000,00 TL (belge: 5.000,00 TL)'}]
karışık-yüzey kontrolü ('Taksit'): değişmedi (geçti)
```

`_kdv_kontrol` (satır 159): `"kdv" in satir.lower()` — 'kdv' ASCII anahtar,
İ-kuralı eşleşme-kümesini değiştiremez (İ→'i̇'/'i' farkı yalnız İ içeren
dizgelerde davranış üretir; 'kdv' alt-dizesi iki yolda da aynı) →
**davranış-değişmez**, kural-tutarlılığı için `_kucuk`'a alındı (battery-pin'i:
6 örnek dizgede `'kdv' in _kucuk(s) == 'kdv' in s.lower()`).

351. satır (`kw_sayisi`) güvenliydi — `metin.replace("İ","i")` ön-işlemi var.

## Pin'ler

`tests/test_aday183.py` (4 pin, hepsi geçti; aday-182 pinleriyle birlikte
11 passed): `_kucuk` İ-güvenliliği, TAKSİT-yüzey ateşleme + detay-pin'i,
karışık-yüzey değişmezliği, kdv davranış-değişmezliği. ruff temiz.

## Dosyalar

- `src/pdfchat_finans_dogrulama.py` — satır 159 + 278 → `_kucuk` (aday-183)
- `tests/test_aday183.py` — 4 pin
- `dogrulama/aday183-finans-cil-lower-20261217.md` — bu kayıt

Tokenleştirme-tutarlılık denetiminin (aday-182) kalan-risk maddesi kapatıldı;
7 noktanın tamamı artık tek-kural (tr_lower / _kucuk / OCR_KATLAMA boru-hattı).
