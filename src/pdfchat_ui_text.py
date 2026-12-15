"""Arayüz metinleri (aday-165): tr varsayılan, en isteğe bağlı."""

from __future__ import annotations


def ui_dil_oku(deger: object) -> str:
    """Ayar değerini geçerli dile çevir; bilinmeyen tr olur."""
    if isinstance(deger, str):
        dil = deger.strip().lower()
        if dil.startswith("en"):
            return "en"
    return "tr"


def metin(dil: str, anahtar: str) -> str:
    """Sözlükten metni döndür; yoksa anahtarı aynen döndür."""
    dil = ui_dil_oku(dil)
    satir = METINLER.get(anahtar, {})
    return satir.get(dil) or satir.get("tr") or anahtar


METINLER: dict[str, dict[str, str]] = {
    "yalnız_yerel": {
        "tr": "Yalnız-yerel modu (belge-içerik ağa-gönderilmez)",
        "en": "Local-only mode (document content is not sent to the network)",
    },
    "rozet_local": {"tr": "🛡 yalnız-yerel", "en": "🛡 local-only"},
    "sıralama_göster": {
        "tr": "Sağlayıcı sırasını göster",
        "en": "Show provider order",
    },
    "sıralama_gizle": {
        "tr": "Sağlayıcı sırasını gizle",
        "en": "Hide provider order",
    },
    "kontrol": {"tr": "Kontrol", "en": "Check"},
    "tümü": {"tr": "Tümü", "en": "All"},
    "ayarlar": {"tr": "Ayarlar", "en": "Settings"},
    "kapat": {"tr": "Kapat", "en": "Close"},
    "dil": {"tr": "Dil", "en": "Language"},
    "genel": {"tr": "Genel", "en": "General"},
    "sağlayıcılar": {"tr": "Sağlayıcılar", "en": "Providers"},
    "araçlar": {"tr": "Araçlar", "en": "Tools"},
    "hakkında": {"tr": "Hakkında", "en": "About"},
    "sürüm": {"tr": "Sürüm", "en": "Version"},
    "derleme": {"tr": "Derleme", "en": "Build"},
    "python": {"tr": "Python", "en": "Python"},
    "veri_klasörü": {"tr": "Veri klasörü", "en": "Data folder"},
    "dil_notu": {
        "tr": "Dil değişimi görünür metinlere hemen yansır ve kalıcı kaydedilir.",
        "en": "Language changes apply to visible text at once and are saved.",
    },
    "dil_kayit_hatasi": {
        "tr": "⚠ Dil ayarı kaydedilemedi; önceki değer korundu.",
        "en": "⚠ Language setting could not be saved; your previous value was kept.",
    },
    # Kenar çubuğu durum ve hata metinleri (aday-168)
    "baglanti_bekleniyor": {
        "tr": "○ Bağlantı bekleniyor...",
        "en": "○ Waiting for connection...",
    },
    "anahtar_yuklendi": {"tr": "● Anahtar yüklendi", "en": "● Key loaded"},
    "anahtar_girin": {
        "tr": "○ {etiket} anahtarı girin",
        "en": "○ Enter your {etiket} key",
    },
    "anahtar_degisti": {
        "tr": "○ Anahtar değişti; alanı terk edin veya Kontrol'e basın",
        "en": "○ Key changed; leave the field or press Check",
    },
    "anahtar_kontrol_ediliyor": {
        "tr": "◔ {etiket} anahtarı kontrol ediliyor...",
        "en": "◔ Checking your {etiket} key...",
    },
    "anahtar_kayit_hatasi": {
        "tr": "⚠ Anahtar ayarları kaydedilemedi; dosya izinlerini kontrol edin",
        "en": "⚠ Key settings could not be saved; check file permissions",
    },
    "anahtar_oturumda": {
        "tr": "● Anahtar yalnız bu oturumda saklanıyor (kalıcı kayıt kapalı: PDFCHAT_ALLOW_PLAINTEXT_KEYS=0)",
        "en": "● Key is kept only for this session (permanent storage is off: PDFCHAT_ALLOW_PLAINTEXT_KEYS=0)",
    },
    "anahtar_duz_metin": {
        "tr": "● Anahtar kaydedildi (keyring yok — ayar dosyasında düz metin)",
        "en": "● Key saved (no keyring — plain text in the settings file)",
    },
    "anahtar_kaydedildi": {"tr": "● Anahtar kaydedildi", "en": "● Key saved"},
    "anahtar_silindi": {"tr": "○ Anahtar silindi", "en": "○ Key deleted"},
    "keyring_yok": {
        "tr": "Keyring kilitli veya yok; anahtarlar güvenli depoda saklanamaz.",
        "en": "Keyring is locked or missing; keys cannot be kept in secure storage.",
    },
    "dogrulama_yapilamadi": {
        "tr": "⚠ {etiket} doğrulama yapılamadı (HTTP {kod})",
        "en": "⚠ {etiket} verification failed (HTTP {kod})",
    },
    "anahtar_gecerli": {
        "tr": "✓ {etiket} anahtarı geçerli",
        "en": "✓ {etiket} key is valid",
    },
    "anahtar_401": {
        "tr": "✗ {etiket} anahtarı geçersiz veya süresi dolmuş (401)",
        "en": "✗ The {etiket} key is invalid or expired (401)",
    },
    "anahtar_402": {
        "tr": "✗ {etiket} anahtarı geçerli ancak kullanım kredisi/abonelik gerekli (402)",
        "en": "✗ The {etiket} key is valid, but usage credit or a subscription is required (402)",
    },
    "anahtar_403": {
        "tr": "⚠ {etiket} doğrulama erişimi reddedildi (403)",
        "en": "⚠ {etiket} verification access was denied (403)",
    },
    "anahtar_429": {
        "tr": "⚠ {etiket} doğrulama sınırı; sonra tekrar deneyin",
        "en": "⚠ {etiket} verification limit reached; try again later",
    },
    "bilinmeyen_saglayici": {
        "tr": "⚠ Bilinmeyen sağlayıcı",
        "en": "⚠ Unknown provider",
    },
    "nvidia_katalog_modeli_yok": {
        "tr": "⚠ NVIDIA doğrulama yapılamadı: katalogda deneme modeli bulunamadı",
        "en": "⚠ NVIDIA verification failed: no trial model was found in the catalog",
    },
    "kalan_kredi": {"tr": "kalan ${miktar}", "en": "remaining ${miktar}"},
    "bugun_kullanim": {"tr": "bugun ${miktar}", "en": "today ${miktar}"},
    "yalniz_yerel_kayit_hatasi": {
        "tr": "⚠ Yalnız-yerel ayarı kaydedilemedi; önceki değer geri yüklendi.",
        "en": "⚠ Local-only setting could not be saved; your previous value was restored.",
    },
    "yalniz_yerel_aktif_metni": {
        "tr": "🛡 Yalnız-yerel modu aktif — belge-içerik ağa-gönderilmez",
        "en": "🛡 Local-only mode is on — document content is not sent to the network",
    },
    "yalniz_yerel_kapali_metni": {
        "tr": "☁ Yalnız-yerel kapalı — belge-içerik sağlayıcıya gidebilir",
        "en": "☁ Local-only is off — document content may go to the provider",
    },
    "env_kilit_aciklamasi": {
        "tr": "⚠ {kaynak} etkin değeri config.toml ayarını geçersiz kılıyor; yalnız-yerel düğmesi kilitlendi.",
        "en": "⚠ The {kaynak} effective value overrides the config.toml setting; the local-only button is locked.",
    },
    "capraz_iki_pdf_gerekli": {
        "tr": "⚠ Çapraz mod için en az 2 PDF gerekli",
        "en": "⚠ Cross mode needs at least 2 PDFs",
    },
    "capraz_mod_aktif": {
        "tr": "⚡ Çapraz mod aktif — {sayi} PDF",
        "en": "⚡ Cross mode is on — {sayi} PDF",
    },
    "tek_pdf_modu": {"tr": "● Tek PDF modu", "en": "● Single PDF mode"},
    "map_reduce_tek_istek": {
        "tr": "⚠ Map-reduce kapalı: tek istek tercihi etkin",
        "en": "⚠ Map-reduce is off: single-request preference is active",
    },
    "map_reduce_arkaplan": {
        "tr": "⚠ Map-reduce kapalı (arkaplan işlemi sürüyor)",
        "en": "⚠ Map-reduce is off (background work is running)",
    },
    "mesaj_silinemez": {
        "tr": "⚠ Bu mesaj silinemez (eşleşen soru/yanıt yok)",
        "en": "⚠ This message cannot be deleted (no matching question/answer)",
    },
    "cift_silindi": {
        "tr": "✓ 1 soru-yanıt çifti silindi",
        "en": "✓ 1 question-answer pair deleted",
    },
    "yalniz_son_yanit": {
        "tr": "⚠ Yalnızca son yanıt yeniden üretilebilir",
        "en": "⚠ Only the last answer can be regenerated",
    },
    "arama_raporu_kopyalandi": {
        "tr": "Arama raporu panoya kopyalandı",
        "en": "Search report copied to the clipboard",
    },
    "yukleme_iptal": {
        "tr": "⚠ Yükleme iptal edildi",
        "en": "⚠ Loading cancelled",
    },
    "model_bilgisi_kapatildi": {
        "tr": "⚠ Bu Groq sistemi 21.09.2026 tarihinde kapatıldı; başka model seçin.",
        "en": "⚠ This Groq system was shut down on 21.09.2026; choose another model.",
    },
    "model_bilgisi_eski": {
        "tr": "⚠ Eski model: ücretsiz/Developer erişimi kapatıldı; bazı Enterprise hesaplar istisna olabilir.",
        "en": "⚠ Old model: free/Developer access is closed; some Enterprise accounts may be exceptions.",
    },
    "model_bilgisi_kaldirildi": {
        "tr": "⚠ Bu model Groq tarafından 16.08.2026'da kaldırıldı; ayarlardan güncel bir model seçin (öneri: openai/gpt-oss-20b, openai/gpt-oss-120b, qwen/qwen3.8-27b).",
        "en": "⚠ This model was removed by Groq on 16.08.2026; choose a current model in settings (suggested: openai/gpt-oss-20b, openai/gpt-oss-120b, qwen/qwen3.8-27b).",
    },
    "model_bilgisi_onizleme_enterprise": {
        "tr": "⚠ Önizleme/Enterprise; koşul onayı veya ek erişim gerekebilir.",
        "en": "⚠ Preview/Enterprise; terms approval or extra access may be required.",
    },
    "model_bilgisi_onizleme": {
        "tr": "⚠ Önizleme modeli; erişim hesaba bağlıdır ve model kaldırılabilir.",
        "en": "⚠ Preview model; access depends on your account and the model may be removed.",
    },
    "model_bilgisi_uretim": {
        "tr": "ℹ Üretim modeli; erişim ve kota Groq hesabınıza bağlıdır.",
        "en": "ℹ Production model; access and quota depend on your Groq account.",
    },
    "model_bilgisi_kayitli_yok": {
        "tr": "⚠ Kayıtlı model güncel listede yok; Groq hesabınızda erişimini kontrol edin.",
        "en": "⚠ The saved model is not in the current list; check access in your Groq account.",
    },
    "sira_metni": {"tr": "Sıra: ", "en": "Order: "},
    "sira_anahtarsiz": {"tr": " (anahtarsız)", "en": " (no key)"},
    "saglayici_basligi": {"tr": "AI SAĞLAYICI", "en": "AI PROVIDER"},
    "capraz_pdf_modu": {"tr": "Çapraz PDF modu", "en": "Cross PDF mode"},
    "map_reduce_modu": {
        "tr": "Map-reduce (tek istek tercihiyle kapalı)",
        "en": "Map-reduce (off by single-request preference)",
    },
    "pdf_dosyalari": {"tr": "PDF DOSYALARI", "en": "PDF FILES"},
    "pdf_ekle": {"tr": "+ Ekle", "en": "+ Add"},
    "pdf_kutuphane": {"tr": "☰ Kütüphane", "en": "☰ Library"},
    "pdf_okunuyor": {"tr": "PDF okunuyor...", "en": "Reading PDF..."},
    "token_ozeti": {
        "tr": "≡ PDF tamamı: ~{token} token (istek değil) | Seçim bütçesi: {butce} karakter{ek}",
        "en": "≡ Whole PDF: ~{token} tokens (not a request) | Selection budget: {butce} characters{ek}",
    },
    "token_tpm_eki": {
        "tr": " | TPM bütçesi: {limit}/dk",
        "en": " | TPM budget: {limit}/min",
    },
    "anahtar_yer_tutucu": {
        "tr": "API anahtarınız...",
        "en": "Your API key...",
    },
    "yukleniyor": {"tr": "Yükleniyor...", "en": "Loading..."},
    "dogrulama_yaniti": {
        "tr": "⚠ {etiket} doğrulama yanıtı anlaşılmadı",
        "en": "⚠ The {etiket} verification response was not understood",
    },
    "dogrulanamadi": {
        "tr": "⚠ {etiket} doğrulanamadı: ağ bağlantısını kontrol edin",
        "en": "⚠ {etiket} could not be verified: check your network connection",
    },
    "sayfa": {"tr": "Sayfa", "en": "Page"},
    "kelime": {"tr": "Kelime", "en": "Word"},
    "karakter": {"tr": "Karakter", "en": "Character"},
    "mesaj": {"tr": "Mesaj", "en": "Message"},
    # Sohbet alanı durum metinleri (aday-171)
    "ui_hatasi": {"tr": "⚠ UI hatası", "en": "⚠ UI error"},
    "sayfa_cevriliyor_tek": {"tr": "Sayfa {span} {dil} diline çevriliyor (tek istek)...", "en": "Translating page {span} into {dil} (single request)..."},
    "ceviri_basarisiz_sohbet": {"tr": "Çeviri başarısız; ayrıntıyı sohbette kontrol edin", "en": "Translation failed; check the details in the chat"},
    "sayfa_cevrildi": {"tr": "Sayfa {span} {dil} diline çevrildi", "en": "Page {span} translated into {dil}"},
    "sayfa_yerel_cevriliyor": {"tr": "Sayfa {span} yerel motorla {dil} diline çevriliyor...", "en": "Translating page {span} into {dil} with the local engine..."},
    "sayfa_yerel_cevrildi": {"tr": "Sayfa {span} yerel motorla {dil} diline çevrildi", "en": "Page {span} translated into {dil} with the local engine"},
    "yerel_ceviri_basarisiz": {"tr": "Yerel çeviri başarısız; ayrıntıyı sohbette kontrol edin", "en": "Local translation failed; check the details in the chat"},
    "ceviri_paketi_indiriliyor": {"tr": "Çeviri paketi indiriliyor: {cift}...", "en": "Downloading translation pack: {cift}..."},
    "cumle_yerel_cevriliyor": {"tr": "Cümle yerel motorla {dil} diline çevriliyor...", "en": "Translating the sentence into {dil} with the local engine..."},
    "cumle_yerel_cevrildi": {"tr": "Cümle yerel motorla {dil} diline çevrildi", "en": "Sentence translated into {dil} with the local engine"},
    "serbest_ceviri_basarisiz": {"tr": "Serbest çeviri başarısız; ayrıntıyı sohbette kontrol edin", "en": "Free translation failed; check the details in the chat"},
    "belge_ceviriliyor": {"tr": "Belge çeviriliyor: 0/{toplam} sayfa...", "en": "Translating document: 0/{toplam} pages..."},
    "belge_ceviri_tamam": {"tr": "✓ Belge çevirisi tamamlandı", "en": "✓ Document translation complete"},
    "belge_ceviri_iptal": {"tr": "⏹ Belge çevirisi iptal edildi", "en": "⏹ Document translation cancelled"},
    "belge_ceviri_basarisiz": {"tr": "Belge çevirisi başarısız; ayrıntıyı sohbette kontrol edin", "en": "Document translation failed; check the details in the chat"},
    "notlar_ceviriliyor": {"tr": "Notlar çeviriliyor: 0/{toplam}…", "en": "Translating notes: 0/{toplam}…"},
    "not_ceviri_tamam": {"tr": "✓ Not çevirisi tamamlandı", "en": "✓ Note translation complete"},
    "not_ceviri_basarisiz": {"tr": "Not çevirisi başarısız; sohbette ayrıntı", "en": "Note translation failed; see details in the chat"},
    "quiz_once_pdf": {"tr": "✗ Quiz için önce bir PDF yükleyin", "en": "✗ Load a PDF first for the quiz"},
    "desteklenmeyen_dosya": {"tr": "⚠ Desteklenmeyen dosya: {dosyalar}", "en": "⚠ Unsupported file: {dosyalar}"},
    "dosya_yukleniyor": {"tr": "⇓ {n} dosya yükleniyor…", "en": "⇓ Loading {n} files…"},
    "birakilan_icerik_yok": {"tr": "⚠ Bırakılan içerikte yüklenebilir dosya yok", "en": "⚠ The dropped content has no loadable file"},
    "istek_devam_pdf_degismez": {"tr": "⚠ İstek devam ederken PDF değiştirilemez", "en": "⚠ The PDF cannot be changed while a request is running"},
    "dosya_donusturulemedi": {"tr": "✗ {ext} dönüştürülemedi", "en": "✗ {ext} could not be converted"},
    "pdf_bos": {"tr": "✗ PDF boş", "en": "✗ The PDF is empty"},
    "pdf_yuklenemedi": {"tr": "✗ PDF yüklenemedi", "en": "✗ The PDF could not be loaded"},
    "soru_sayisi": {"tr": "{n} soru", "en": "{n} questions"},
    "once_pdf_yukleyin": {"tr": "✗ Önce bir PDF yükleyin", "en": "✗ Load a PDF first"},
    "ceviri_once_pdf": {"tr": "✗ Çeviri için önce bir PDF yükleyin", "en": "✗ Load a PDF first for translation"},
    "yerel_senaryo_hazirlaniyor": {"tr": "Yerel senaryo yanıtı hazırlanıyor (ağ isteği yok)", "en": "Preparing the local script answer (no network request)"},
    "cevrimdisi_hazirlaniyor": {"tr": "Çevrimdışı ekstraktif yanıt hazırlanıyor (ağ isteği yok)", "en": "Preparing the offline extractive answer (no network request)"},
    "cevrimdisi_uretielemedi": {"tr": "✗ Çevrimdışı yanıt üretilemedi", "en": "✗ The offline answer could not be produced"},
    "yerel_senaryo_verildi": {"tr": "◉ Yerel senaryo yanıtı verildi", "en": "◉ Local script answer given"},
    "cevrimdisi_verildi": {"tr": "◉ Çevrimdışı ekstraktif yanıt verildi", "en": "◉ Offline extractive answer given"},
    "durdurma_ag_bekleniyor": {"tr": "Durdurma istendi; varsa etkin ağ isteği bekleniyor", "en": "Stop requested; waiting for the active network request, if any"},
    "butce_kontrol": {"tr": "Sayfa ve güvenlikli token bütçesi kontrol ediliyor", "en": "Checking the page and safe token budget"},
    "ozet_olusamadi": {"tr": "Özet oluşturulamadı", "en": "The summary could not be created"},
    "ozet_hazir": {"tr": "Özet hazır; kapsamı inceleyin", "en": "Summary ready; check its scope"},
    "ocr_durdurma_sar": {"tr": "Durdurma istendi; etkin OCR sayfası tamamlanınca duracak", "en": "Stop requested; it will stop when the active OCR page ends"},
    "ocr_kaydediliyor": {"tr": "OCR metni yerel diske kaydediliyor; çevrimiçi istek yapılmıyor", "en": "Saving OCR text to the local disk; no online request is made"},
    "sari_bayrak": {"tr": "⚠ Sarı bayrak: {n} şüpheli alan — görüntüyü doğrulayın", "en": "⚠ Yellow flag: {n} suspect fields — verify the image"},
    "ocr_dizin_sona": {"tr": "Yerel OCR dizin işlemi sona erdi; raporu kontrol edin", "en": "Local OCR index job finished; check the report"},
    "yerel_onizleme_dur": {"tr": "Yerel önizleme durduruluyor", "en": "Stopping the local preview"},
    "ocr_durdurma_acil": {"tr": "Durdurma istendi; başlamış ağ isteği hemen durdurulamaz", "en": "Stop requested; a started network request cannot stop at once"},
    "ocr_baglam_onizleme": {"tr": "OCR bağlamı yerelde önizleniyor; çevrimiçi istek yapılmıyor", "en": "Previewing OCR context locally; no online request is made"},
    "ocr_baglam_hazirlik": {"tr": "Kayıtlı OCR yerelde hazırlanıyor; seçilen içerik tek istekte gönderilecek", "en": "Preparing saved OCR locally; the selected content will be sent in one request"},
    "ocr_onizleme_sona": {"tr": "OCR önizlemesi sona erdi; kapsam ve gizlilik uyarısını kontrol edin", "en": "OCR preview finished; check the scope and privacy warning"},
    "ocr_dizin_sona_qa": {"tr": "OCR dizini soru-cevap sona erdi; kapsam uyarısını kontrol edin", "en": "OCR index question-answer finished; check the scope warning"},
    "ocr_kontrol": {"tr": "PDF kimliği ve OCR kontrol ediliyor; ardından sayfa metni sağlayıcıya gönderilecek", "en": "Checking the PDF identity and OCR; then page text will be sent to the provider"},
    "ocr_qa_tamam": {"tr": "OCR soru-cevap tamamlandı", "en": "OCR question-answer complete"},
    "ocr_qa_eksik": {"tr": "OCR soru-cevap tamamlanamadı", "en": "OCR question-answer could not be completed"},
    "yerel_kars_dur": {"tr": "Yerel karşılaştırma durduruluyor", "en": "Stopping the local comparison"},
    "iki_pdf_kars": {"tr": "İki PDF'nin yüklü metinleri yerelde karşılaştırılıyor", "en": "Comparing the loaded texts of two PDFs locally"},
    "yerel_kars_sona": {"tr": "Yerel karşılaştırma sona erdi; kapsamı kontrol edin", "en": "Local comparison finished; check the scope"},
    "yerel_islem_dur": {"tr": "Yerel işlem durduruluyor", "en": "Stopping the local job"},
    "yerel_islem_yapiliyor": {"tr": "Yerel işlem yapılıyor; çevrimiçine gönderilmiyor", "en": "Running a local job; nothing is sent online"},
    "yerel_islem_basarisiz": {"tr": "Yerel işlem başarısız; çevrimiçine gönderilmedi", "en": "The local job failed; nothing was sent online"},
    "yerel_islem_sona": {"tr": "Yerel işlem sona erdi; raporu kontrol edin", "en": "Local job finished; check the report"},
    "yerel_islem_tamam": {"tr": "Yerel işlem tamamlandı; çevrimiçine gönderilmedi", "en": "Local job complete; nothing was sent online"},
    "hazir": {"tr": "Hazır", "en": "Ready"},
    "pdf_kimligi_dogrulanamadi": {"tr": "⚠ PDF kimliği doğrulanamadı", "en": "⚠ The PDF identity could not be verified"},
    "hata_kodu": {"tr": "✗ {kod}", "en": "✗ {kod}"},
    "yanit_hazir_arka": {"tr": "✓ {kisa} yanıtı hazır (arka planda)", "en": "✓ {kisa} answer ready (in the background)"},
    "islem_durduruldu": {"tr": "■ İşlem durduruldu.", "en": "■ Job stopped."},
    "sayfa_gosterildi": {"tr": "Sayfa gösterildi", "en": "Page shown"},
    "eski_veriler_kopyalandi": {"tr": "Eski veriler kopyalandı: PDF {n}, anahtar {a}", "en": "Old data copied: PDF {n}, key {a}"},
    "gecmis_acildi": {"tr": "✓ Geçmiş penceresi açıldı", "en": "✓ History window opened"},
    "sorgu_alindi": {"tr": "Sorgu düzenlemek için giriş kutusuna alındı; düzenleyip gönderin.", "en": "Moved to the input box for editing; edit and send it."},
    "kaynak_once_pdf": {"tr": "Kaynak sayfa için önce bir PDF yükleyin", "en": "Load a PDF first for the source page"},
    "goruntuleyici_acilamadi": {"tr": "Görüntüleyici açılamadı", "en": "The viewer could not be opened"},
    "kaynak_sinir_disi": {"tr": "Kaynak sayfa sınır dışında: 1..{toplam} arası olmalı", "en": "Source page is out of range: it must be 1..{toplam}"},
    "kaynak_acildi": {"tr": "✓ Kaynak sayfa {sayfa} görüntüleyicide açıldı", "en": "✓ Source page {sayfa} opened in the viewer"},
    "sayfa_basligi_yok": {"tr": "Sayfa {sayfa} başlığı görüntüleyicide bulunamadı (görüntüleyiciyi yeniden açmayı deneyin)", "en": "Page {sayfa} heading was not found in the viewer (try opening the viewer again)"},
    "yer_imi_eklendi": {"tr": "✓ Yer imi eklendi (s.{sayfa}): {etiket}", "en": "✓ Bookmark added (p.{sayfa}): {etiket}"},
    "not_eklendi": {"tr": "✓ Not eklendi (s.{sayfa})", "en": "✓ Note added (p.{sayfa})"},
    "not_silindi": {"tr": "✓ Not silindi", "en": "✓ Note deleted"},
    "tum_notlar_silindi": {"tr": "✓ Tüm notlar silindi", "en": "✓ All notes deleted"},
    "gor_ceviri_basarisiz": {"tr": "Görüntüleyici çevirisi başarısız", "en": "Viewer translation failed"},
    "sayfa_cevrildi_kisa": {"tr": "Sayfa {sayfa} çevrimdışı çevrildi", "en": "Page {sayfa} translated offline"},
    "istek_devam_temizlenemez": {"tr": "⚠ İstek devam ederken temizlenemez", "en": "⚠ Cannot clear while a request is running"},
    "yeni_oturum": {"tr": "Yeni oturum: {oid}...", "en": "New session: {oid}..."},
    "disa_aktarildi": {"tr": "Dışa aktarıldı: {adi}", "en": "Exported: {adi}"},
    "panoya_kopyalandi": {"tr": "● Panoya kopyalandı", "en": "● Copied to the clipboard"},
    "baslangic_uyari": {"tr": "Başlangıç sağlık-kontrolü: {n} uyarı — log'a bakın", "en": "Startup health check: {n} warnings — see the log"},
    "oturum_yuklendi": {"tr": "Oturum yüklendi: {oid}...", "en": "Session loaded: {oid}..."},
    "yuklendi_ozet": {"tr": "Yüklendi — {n} PDF, {t} mesaj", "en": "Loaded — {n} PDFs, {t} messages"},
    "yerel_token_etiket": {"tr": "≡ Yerel işlem — token tahmini güncellenmedi", "en": "≡ Local job — token estimate not updated"},
}
