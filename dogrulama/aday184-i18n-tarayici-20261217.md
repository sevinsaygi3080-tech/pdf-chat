# aday-184 — i18n bütünlük tarayıcı (kaynak-geniş sabit-UI-metin dedektörü)

**Tarih:** 2026-12-17 · **Karar: KABUL — kapı ci_yerel duman-batch'ine bağlandı**

## Görev

"Sıradaki işler" 8: paralel oturumun "sabit durum metni yasağı" testini
(test_ui_sozluk.py P5 — yalnız v44 `_set_status`) kaynak-genişine çıkarmak.
Neden: tr/en/de sözlüğü tamamlanınca asıl risk sözlüğe geri dönen sabit
metinler; tarayıcı bunları otomatik tutar.

## Ölçüm (tarayıcı öncesi yüzey)

src/*.py ağacında 13 UI-çağrı-yöntemi (setText ailesi + mesajkutu ailesi,
text=/message=/title= kwarg'ları dahil):

- **setText/setPlainText/setToolTip ailesi: 0 ihlal** — paralel çeviri-zinciri
  (Arayuz çevirileri 1-10) widget-metinlerini eksiksiz sözlüğe taşımış.
- **Mesajkutu ailesi (showerror/showinfo/showwarning/askyesno): 32 çağrı-noktası,
  28 tekil-literal** — paralel zincirin henüz sırası gelmemiş kalanı.

## Tasarım

`tests/test_aday184.py` — AST-tarayıcı (`_tara_kaynak` + `_tara_src`):

- **Kapsam:** src/*.py; UI-çağrı yüzeyine geçen Türkçe-diyakritikli
  str-Constant argümanlar (konumsal + text=/message=/title= kwarg'ları).
- **Neden diyakritik-seçkisi:** Türkçe çekimli UI-metninde diakritik
  kaçınılmaz ('Hazır', 'Seçildi') — ASCII-yüzeyliler ('Toplam: 4 adet')
  kapsam-dışı (birim/format-dizgeleri yanlış-pozitif olurdu). `_set_status`
  için P5'in katı no-literal kuralı geçerliliğini korur.
- **Muafiyetler:** sözlük modülü (pdfchat_ui_text.py — değerler diyakritikli
  OLMALI); 28 tekil mesajkutu-literal'i İZİN-LİSTESİ (tam-eşleşme). Göç
  edilince madde etkisizleşir; metin-DEĞİŞİKLİĞİ yeni-literal sayılır →
  kırmızı (her metin-değişimi sözlükten geçmeli — bilinçli tasarım).
- **6 sentetik-snippet pin'i:** diyakritik-görme, sözlük-çağrısı-görmeme,
  ASCII-görmeme, title/kwarg-görme, izinli-muafiyet + gerçek-kaynak kapısı.

## Kapı bağlamı

`ci_yerel.sh` [3/5] duman-batch'ine **hem bu tarayıcı hem bugüne dek
duman-dışı olan `test_ui_sozluk.py` (P1-P5) ve paralel oturumun
`test_i18n_tara.py`'sı eklendi** — i18n bütünlemliliği artık her
duman-koşumunda. bash -n sözdizimi-kanıtlı.

## Paralel-oturum koordinasyonu

Bu işle eşzamanlı olarak paralel oturum da bir i18n tarayıcısı koymuş
(6670c4e, 04:16 — WORKLOG kuralının gerçek-testi). İki araç bilinçli olarak
**tamamlayıcı** bırakıldı, dosya-çakışması yok:

| | onlarınki (scripts/i18n_tara.py) | bu (tests/test_aday184.py) |
|---|---|---|
| odağı | sözlük-bütünlüğü + `_ui_metin` anahtar-kapsamı (exit-kodu) | UI-çağrı yüzeyi (13 yöntem, konumsal+kwarg, src-geniş) |
| sabit-metin | yalnız kwarg, yalnız v44, **bilgi-düzeyi** | diyakritik-seçkili, **CI-KIRMIZI** + izin-listesi |
| kapsam-dışı | mesajkutu konumsal-argümanları, diğer src dosyaları | sözlük-değer bütünlüğü, kullanılmayan-anahtar |

## Dosyalar

- `tests/test_aday184.py` — tarayıcı + 6 pin + gerçek-kaynak kapısı
- `scripts/ci_yerel.sh` — duman-batch'e 3 test dosyası eklendi
- `dogrulama/aday184-i18n-tarayici-20261217.md` — bu kayıt

Not: 28 izinli-literal'in sözlüğe göçü paralel çeviri-zincirinin işidir
(çakışma-riski nedeniyle bu oturum dokunmadı); göçler izin-listesini
kendiliğinden etkisizleştirir.
