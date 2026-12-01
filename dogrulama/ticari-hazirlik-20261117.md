# Ticari-hazirlik değerlendirmesi (2026-11-17; soru: "pdf-chat gerçek ticari kullanımda hayatta kalabilir mi?")

**Kanıt-başlıkları-(repo-içi):** 2683 test + 19-grup-GUI-suit; her-yamada
kanıt→koşum→dis-rapor-kültürü; requirements-aralık-pinli; telemetri/
oto-güncelleme-YOK; API-yüzeyi-modüler-(50+ `pdfchat_*`-modül).

## Üç-senaryo-verdik

| Senaryo | Cevap | Şart |
|---|---|---|
| (a) Bireysel/niş masaüstü-aracı (BYOK, Türkiye-odaklı, on-prem-Ollama) | **Evet, şartlı-hayatta-kalır** | E1-lisans-yolu + E2-LICENSE + anahtar-fallback-opt-out-(90t-ile-TAMAM) |
| (b) Kapalı-kaynak ticari-dağıtım | **Hayır (E1-çözülmeden)** | E1-AGPL-çıkışı-(yol-haritası-belgesi) + E2 |
| (c) SaaS/çok-kullanıcılı | **Hayır** | farklı-mimari-ürün; bu-kodu-o-yola-sürmeyin |

## Sert-engeller

- **E1 — PyMuPDF = AGPL-3.0:** requirements'ta-+src'de-26-çağrı-noktası.
  Kapalı-dağıtım-icin-Artifex-ticari-lisans-YA-DA-AGPL-tümleştirme-(kaynağı-
  açmak). Kaçış-yolu-piksellendi: `dogrulama/agpl-pypdfium2-yol-haritasi-20261117.md`
  (pypdfium2-Apache/BSD; aday-82-render-deseni + fitz_compat-katmanı-hazır).
- **E2 — LICENSE-dosyası-yok:** dağıtım-hukuki-durumu-tanımsız. Karar
  kullanıcıya-aittir-(AGPL-eşleme / kapalı-(E1-bitişinde)-/ açık-permissive).
- **E3 — masaüstü-tek-kullanıcı:** Tk/tek-kiracı/kalıcı-iş-kuyruğu-yok.
  Bu-ürünün-ticari-kişiliği: BYOK-bireysel-profesyonel-aracı.

## Önemli-ama-çözülebilir

- **Anahtar-fallback-(90t-TAMAM):** keyring-düşünce-düz-metin-kayıt
  artık-kapatılabilir: `PDFCHAT_ALLOW_PLAINTEXT_KEYS=0` → anahtar-sadece-
  oturum-(bellek); dosyaya-yazılmaz; eski-düz-metin-değer-düşer. Varsayılan-
  davranış-değişmedi (A5-uyarısı-yerinde). test_aday90t-7-test.
- **Gizlilik/KVKK:** PDF-içeriği-varsayılan-Groq/Cohere'e-gidiyor
  (system-prompt-`<<<PDF_CONTENT_BEGIN>>>`). Kurumsal-satış-icin-rıza-metni +
  Ollama-on-prem-vurgusu-önerilir-(yama-değil; pazarlama/belge-işi).
- **İlk-açılış oto-indirm default=1:** offline-imajda-`PDFCHAT_AUTO_DOWNLOAD=0`
  gerekli-(belgeli; default-değişikliği-duran-karar-—-veto-hakki-saklı).
- **Platform:** hedef-Debian-13; Windows/macOS-denememiş.

## Bilinçli-kalacaklar (duran-kararlar)

TPM-8000-default-(env'li); keyring-yok→settings-(aday-63-taşıma-yolu);
map_reduce-kapalı; test_font; test-kırıcı-üç-isim-(SemanticSearchEngine/
load_pdf_session/_groq_server_size_limit).

## Önerilen-sıra (onay-bekler)

1. LICENSE-kararı-(kullanıcı) → LICENSE-dosyası.
2. AGPL-yol-haritası-fazları-(F1→F6; her-faz-ayrı-aday-turu).
3. Gizlilik-rıza-metni-(belge-işi; yama-değil).
