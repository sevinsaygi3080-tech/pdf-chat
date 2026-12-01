# KVKK veri-akış değerlendirmesi — pdf-chat (2026-11-17)

**Yöntem:** Kod-kanıtlı envanter (grep/AST; tahmin-yok). Tarama tabanı: aday-91
F8 teslimi (zip SHA-256 `ec9e78d2803520b23a2d9da927ed682080ff1e08f35779397ef93894138054d4`).
Tüm dosya/satır referansları `src/` altındaki güncel kaynaktır. Bu belge yasal
danışmanlık değildir; bağlayıcılığı teknik-bulgu-kaydıdır.

## A. Ağ-çıkış-envanteri (src içindeki TÜM URL'ler)

### A1. Kullanıcı-verisi GÖNDEREN uçlar (belge-içeriği çıkabilir)

| # | Uç | Kod | Gönderilen | Tetikleyici |
|---|---|---|---|---|
| 1 | `api.groq.com/openai/v1/chat/completions` | v44:6391 (POST; payload v44:6370-çevresi: `system + messages`) | Sistem-istemi + belge-parçaları (chunk) + kullanıcı-sorusu | Kullanıcı sohbet-isteği + Groq-anahtarı kurulu (Provider.GROQ) |
| 2 | `api.cohere.com/v2/chat` | v44:6370 (POST; aynı payload-şeması) | Aynı | Provider.COHERE seçili + Cohere-anahtarı. **NOT: Sağlayıcı 2026-11-16-dış-analizinde deprecated bulundu** |
| 3 | Ollama-tabanı: env `PDFCHAT_OLLAMA_BASE_URL` > config `ollama_base_url` > **`ollama.com`** | v44:5652-5663; usage-kontrol v44:4228 | Aynı chat-payload yapısı | Provider.OLLAMA + anahtar. **`ollama.com` varsayılanı CLOUD'tur**; yerel için `http://localhost:11434` açıkça ayarlanmalı |

Anahtar-depolama: OS-keyring (aday-63; v44:3354+ — settings'e düz-metin
YAZILMAZ; keyring-yoksa A5-uyarısıyla yerinde kalır, aday-90t opt-out).

### A2. Yalnız İNDİRME yapan uçlar (kullanıcı-verisi GÖNDERMEZ; GET)

| # | Uç | Kod | Ne indirilir |
|---|---|---|---|
| 4 | `raw.githubusercontent.com/nltk/nltk_data/...` | pdfchat_models.py | `punkt_tab.zip`, `stopwords.zip` (NLTK derlemleri) |
| 5 | `openaipublic.blob.core.windows.net/...cl100k_base.tiktoken` | pdfchat_models.py | tiktoken sözlüğü |
| 6 | `argos-net.com/v1/...argosmodel` ×4 | pdfchat_translate.py:47-68 | Argos çeviri paketleri — **yalnız kullanıcı onayıyla** data/system/translate altına |
| 7 | `drive.usercontent.google.com/download?id=…` ×7 | pdfchat_ayna.py, pdfchat_models.py:76,297,306, pdfchat_translate.py | Ayna-yedekleri (tiktoken/spaCy/çeviri) — indirme-kapası `pdfchat_ayna` |
| 8 | Sağlayıcı model-listeleri: `api.groq.com/openai/v1/models`, `api.cohere.com/v1/models` | v44 | GET; kullanıcı-verisi göndermez |

Üçüncü-taraf-kütüphane-çıkışları (bu-envanterin-dışında; bilgi): fastembed/
spaCy model-kurulumu kendi CDN'lerinden GET yapabilir — içerik-göndermez.

## B. Yerelde-tutulan veriler

- **Data-kökü:** `PDFCHAT_DATA_ROOT` değiştirir; varsayılan `~/pdf-chat-data` (aday-77 ritüeli). İçindekiler: ayarlar, BM25/embedding-indeksleri, diskcache, çeviri-paketleri, loglar.
- **Ayarlar dosyası:** anahtarlar keyring'e taşınır ve settings'ten SİLİNİR (Y1/Y2 ilkesi; v44:3354-3367).
- **İndeks/işlem:** BM25 (rank-bm25/bm25s), semantik-indeks, OCR — tümü yerel (pypdfium2/pymupdf, tesseract, spaCy, fastembed, ctranslate2). OCR-raster geçicisi bellek-içi PIL + pytesseract'ın kendi OS-temp dosyası (bkz. D4).
- **Loglar:** içerik-dökümü-taraması YAPILDI: log satırları yalnız uzunluk/sayı-metaları taşır (`len(text)`, `+%s chunk` — merged_auxiliary_modules:1462,1951,2004,2319,2335); belge-içeriği loglanmıyor (0-bulgu).

## C. KVKK-değerlendirme

1. **Nitelik:** pdf-chat masaüstü, tek-kullanıcılı bir uygulamadır; SaaS-değildir
   (ticari-karar-E3). Kullanıcı, kendi belgelerinin veri-sorumlusudur; uygulama
   bağımsız bir veri-işleyen değil, kullanıcının talimatıyla yerel-işleme-yapan
   araçtır. Uygulama kendi-başına hiçbir kişisel veri toplamaz (telemetri-yok —
   A-envanterinde analytics-URL'si yoktur).
2. **Varsayılan-durum:** LLM-anahtarı-yokken hiçbir veri makineden çıkmez;
   PDF-ayrıştırma, OCR, embedding, çeviri yerel-motorlarla çalışır.
3. **Yurt-dışı-aktarım (m.9):** Groq/Cohere/Ollama-cloud seçilip sorgu
   gönderildiğinde belge-içeriği ABD-sunucularına iletilir. Kullanıcının
   bilgilendirilmesi/özellikle-tekrarlayarak-yapılan-işlemlerde açık-rızası
   önerilir (bkz. D2-adayı). Bu değerlendirme; kullanıcının kendi-belgesi
   senaryosu içindir — başkasına-ait belgelerde (müzvecci/kurum) ayrıca
   işlenme-amaç-uyumu-gereklidir.
4. **Hassas-veri:** Uygulama; sağlık/cinsiyet/etnik-veri kategorilerini
   ayırt-etmez; anahtar-gizliliği keyring-ilkesiyle korunur. Çocuk-verisi-
   hedefleme, elektronik-ileti-izni konuları gündem-dışıdır.

## D. Bulgular ve öneriler (yamalar ONAYSIZ YAPILMAZ — duran-kural)

- **D1.** Provider.COHERE-deprecated (2026-11-16-dış-analiz): kaldırma-veya-
  kapanma-uyarı-adayı — ayrı-aday-turu.
- **D2.** Yurt-dışı-LLM uçlarının İLK kullanımında tek-seferlik bilgilendirme-
  diyaloğu-adayı ("belge-içeriği <sağlayıcı>-a iletilecek; yerel-motor
  alternatifi: …").
- **D3.** Ollama-varsayılan-URL'nin `ollama.com` (cloud) olduğu belgelenmiş;
  yerel-tercih-dokümantasyonu (README-bölüm-adayı) — davranış-değişikliği-değil.
- **D4.** pytesseract kendi OS-temp dosyasına yazar (belge-görüntüsü kısa-süre
  diskte): TemporaryDirectory-sarma-adayı — ölçüm-sonrası-karar.
- **D5.** Log-içerik-dökümü-YOK (B-bölümü-kanıtı) — mevcut-haliyle-uyumlu;
  yeni-log-eklemede-metalar-ilkelerini-koruyan-bilinç-koruma-notu.

**Kapanış:** Bu değerlendirme F1→F8-göç-teslimiyle-ilişkisiz-bağımsız-
kapsamdır; kod-değişikliği-YAPILMADI → koşum-gerektirmez.

## E-takibi (2026-11-17; aday-92): D1+D2 YAPILDI (kullanıcı-"devam et"=onay)
- **D1 ✓** — Cohere-deprecated-uyarısı: _call_economic_summary_once-cohere-
  şeridinde-işlem-başına-bir-log.warning-(test_aday92::test_92_d1_*).
- **D2 ✓** — dış-aktarım-tek-seferlik-onay-kapısı: _dis_aktarim_onayi_iste
  (yerel-ollama-istisnası + kvkk_dis_aktarim_onayi-kalıcı-bayrak + red→istek
  ağ-öncesi-kesilir); App-diyalog-köprüsü-(işçi→ana-evre-marshalling; 600s
  -zaman-aşımı). Anahtar-doğrulama-GET'leri-kapsam-dışı-(A2-uyumlu).
- **D3/D4/D5** — hâlâ-ADAY (davranış-değişikliği-yok; onay-bekler).

## F-takibi (2026-11-17; aday-93): D3+D4+D5 KAPANDI (kullanıcı-"devam et"=onay)
- **D3 ✓** — README "Ollama: yerel vs cloud" bölümü: varsayılan ollama.com
  (cloud) + yerel-kurulum talimatı (config/env localhost:11434) + D2-ilişkisi.
- **D4 ✓ (ölçüm-kararı: yama-GEREKMEZ)** — pytesseract 0.3.13 save(): Named-
  TemporaryFile(delete=False, prefix='tess_', OS-TMPDIR) + companion '_input'
  dosyası; finally: cleanup(f.name) → iglob('{name}*') İKİSİNİ-de siler.
  Fonksiyonel-ölçüm (kontrollü-TMPDIR; tek-iş-parçacığı): KALINTI-YOK.
  Env-TMPDIR-sarma-yaması REDDEDİLDİ: iş-parçacığı-ölçeğinde-geçersiz-kılma
  (aynı-anda-çalışan save_settings tempfile'ı gibi) gerçek-riski, kanıtlanan
  kalıntı-yok-karşısında orantısız. Artık-tek-kalıntı-senaryosu: OCR-anında
  sürecin-SIGKILL'i — bounded, tek-kullanıcı, OS-yeniden-başlatmada-temizlik.
- **D5 ✓** — log-meta-ilkesi (belge-notu; kod-yok): mevcut loglar yalnız
  uzunluk/sayı-metaları taşır (B-bölümü-kanıtı); GELECEK log-yamalarında
  belge-içeriği/kişisel-veri loglanmayacak — dis-rapor-turu-içinde-notulanan
  bilinç-koruma-maddesi. (aday-66-guard'ları sessiz-except-hijyenini zaten
  pinler; bu madde içerik-düzeyi-tamamlayıcıdır.)

## F-takibi (2026-11-17; aday-95): D2-KAPSAM-TAMAMLAMA + B2 (kullanıcı-"B2+B3 şimdi, B1 ertele"=onay)
- **aday-92-D2-DÜZELTMESİ (B3 ✓):** D2-kapısı ilk-uygulamada yalnız
  `_call_economic_summary_once`'deydi; KOD-KANITIYLA 4-sohbet-çağrı-yeri
  (call_groq/call_groq_streaming/call_ollama/call_ollama_streaming) kapı-
  DIŞIYDI (kullanıcı-log: Ollama-HTTP-402-isteği-diyalogsuz-gitti). aday-95
  ile kapı 4-yere-de-eklendi (ağ-öncesi; red→RuntimeError; yerel-ollama-
  istisnası-ve-A2-anahtar-GET-istisnası-korunur). **D2-artık-TÜM-LLM-
  kullanıcı-verisi-POST-yollarını-kapsar.**
- **B2 ✓** — shim `_Belge.is_pdf=True` (table_evidence-AttributeError'ı;
  fallback-halihazırda-düzgündü).
- **B1 (ERTELENDİ; açık-bulgu):** shim-dict kelime-düzeni (satır-gruplama-
  baseline + x-sort) — HTML-görüntüleyicide-kelime-bitişikliği/sıra-karışması
  (kullanıcı-log; gerçek-tez). Sentetik-kanıt-dis-rapor-aday-95'te; kesin-
  kanıt+yama gerçek-PDF-ataçması-sonrası-aday-turu.
- Log-meta-ilkesi (aday-93 D5) korundu: yama-logları yalnız-sayı/durum-metası.

## F-takibi (2026-11-17; aday-97/98/99): senaryo-modülleri tamamen-yerel (kullanıcı-istemi)
- **aday-98/99 (finansal-doğrulama + formül-atölyesi):** her-iki-modül de
  pure-stdlib, ağ-erişimi-YOK; belge-içeriği yalnız yerelde işlenir →
  **yeni-veri-akış-uçu-YOK** (A-bölümü-envanteri-değişmedi). Yerel-öncelik
  hook'u eşleşmede LLM-isteğini TAMAMEN-önler → bulut-ağışını-azaltır.
  Loglar yalnız sayı/durum-metaları (D5-ilkesi).
- **aday-97 (Nuitka):** derleme-araç-zinciri; çalışma-zamanı-yeni-uç-yok.
