# aday-130 — "Yalnız-yerel" kalıcı kilit + gönderim-öncesi şeffaflık (TASARIM — yama-onay-bekler)

Kaynak: analist-3 M3 (K-9, 2026-11-29). Hüküm: gizlilik-ifadesi-GERÇEK;
yerel-lever-ŞU-AN-env-seviyesinde-VAR (PDFCHAT_YEREL_SENARYO, default-1:
yerel-senaryo-eşleşirse ağ-isteği-GÖNDERİLMEZ — src:6648/19584) AMA
(a) UI'da kalıcı-düğme YOK, (b) ilk-çevrimiçi-gönderimde açık-ifade/onay YOK.
Bu belge 120b-kuralı-sırasıyla: tasarım-ÖNCE, yama-AYRI-onay.

## 1. Mevcut-zemin (kanıt)
- Lever: `PDFCHAT_YEREL_SENARYO` (env; default "1") — 0 yapılmazsa yerel-koruma.
- 19584: yerel-senaryo-eşleşmesi + pdf_txt-varsa ağ-isteği-GÖNDERİLMEZ.
- 6644: yerel-yol-yetersizse gerçek-cevap için sağlayıcı-anahtarı-ŞART
  (genel-sorular-hijack-edilmez; lever-0 → hijack-open).
- Sağlayıcılar: Groq/OpenRouter/… (config-seçili; 4-buton-row0-col3).

## 2. Tasarım (önerilen; Seçenek-A)
1. **Kalıcı-ayar:** config.toml `[gizlilik] yalniz_yerel = true|false`
   (default **true** — analist-önerisiyle-uyumlu; mevcut-env-lever-davranışıyla
   aynı-semantik: true ⇔ env-1/ayarlanmamış; false ⇔ env-0).
   Geri-uyum: env-lever KALIR ve config-değerini-EZER (CI/test/otomasyon
   için env-bağlantısı-kopmaz; dokümantasyonda-öncelik-sırası-belgelenir).
2. **UI:** sağlayıcı-sekmesine-tek-toggle: "Yalnız-yerel modu (belge-içerik
   ağa-gönderilmez)" — state=config; değişimde-anında-kaydet + toast.
3. **Şeffaf-onay (tek-sefer):** yalniz_yerel=true iken kullanıcı-cevabı-yerel-
   yoldan-ALAMAZSA ve sağlayıcı-anahtarı-KURULU-ise: açık-diyalog —
   "Bu soru yerelde-yetersiz; belge-bölümü {n}-paragraf, {sağlayıcı}'ya
   gidecek. [Bu-sohbet-için-izin-ver] [Bu-belge-için-hatırla] [İptal]".
   (İptal → mevcut-yerel-davranış; sessiz-gönderim-YOK. KVKK-D-zincirinin
   ruhuna-uyum: bilinçli-onay-izleri.)
4. **Görsel-durum:** chat-başlığında-küçük-rozet: "🛡 yalnız-yerel" /
   "☁ {sağlayıcı}" — kullanıcı-istek-başına-neyin-olacağını-görür.
5. **Red-detayı (Seçenek-B kalıcı-tam-yasak):** "anahtar-varsa-her-istek-
   gitsin"-tipi-kalıcı-kaba-izni-RED (hassas-belge-farkındalığı-kaybolur).

## 3. Ölçüm-şartı (yama-ÖNCE)
- Ölçüm-1: Xvfb-grup: toggle-değişimi → config.toml-yazısı <50ms (tek-yazı;
  debounce-gereksizlik-ölçümü resize-yamalarındaki-dersten-öğrenildi).
- Ölçüm-2: onay-diyaloğu-yolları: izin-ver/hatırla/iptal üç-dalı-davranış-
  testi (sıra-flake'i-GUI-pin-dersleriyle: hedef-dışı-worker-stub).

## 4. Kabul-kriterleri (yama-sonrası)
- K1: default-kurulumda-belge-içerikli-ilk-soru → ağa-GİTMEDEN-onay-diyaloğu
  (log-satırı-kanıtı; satır-etiketli).
- K2: config yalniz_yerel=true + env-0 → env-kazanır (öncelik-belgeli).
- K3: iptal-yolunda-ağ-çağrı-YOK (mock-socket-kanıtı).
- K4: ×3+Xvfb-aritmetiği-aryan (pin-ekleriyle-artış-raporlanır).

## 5. Pin-planı
- config-okuma/yazma + üç-dal-onay + rozet-durumu → tests/test_aday130.py
  (GUI-pin'ler test_kutuphane-_kur-deseni; headless-ler stub-config).

## 6. Durum
Tasarım-sunuldu → **yama-onay-bekliyor**. İlgili-bağlam: analist-3-M3 (K-9);
KVKK-veri-akış-değerlendirmesi-2026-11-17.
