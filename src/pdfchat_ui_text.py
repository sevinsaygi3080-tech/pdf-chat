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
    "keyring_bos": {
        "tr": "Keyring kilitli veya bos; anahtarlar guvenli depoda saklanamaz.",
        "en": "Keyring is locked or empty; keys cannot be kept in secure storage.",
    },
    "dogrulama_yaniti_anlasilmadi": {
        "tr": "⚠ Doğrulama yanıtı anlaşılmadı",
        "en": "⚠ The verification response was not understood",
    },
    "dogrulama_yapilamadi": {
        "tr": "⚠ {etiket} doğrulama yapılamadı (HTTP {kod})",
        "en": "⚠ {etiket} verification failed (HTTP {kod})",
    },
    "dogrulanamadi_ag": {
        "tr": "⚠ Doğrulanamadı: ağ bağlantısını kontrol edin",
        "en": "⚠ Could not verify: check your network connection",
    },
    "anahtar_gecerli": {
        "tr": "✓ {etiket} anahtarı geçerli",
        "en": "✓ {etiket} key is valid",
    },
    "anahtar_402_ipucu": {"tr": " — ollama.com/plans", "en": " — ollama.com/plans"},
    "anahtar_etiketli_yaniti": {
        "tr": "⚠ {etiket} doğrulama yanıtı anlaşılmadı",
        "en": "⚠ The {etiket} verification response was not understood",
    },
    "anahtar_etiketli_gecerli": {
        "tr": "✓ {etiket} anahtarı geçerli",
        "en": "✓ {etiket} key is valid",
    },
    "anahtar_etiketli_yapilamadi": {
        "tr": "⚠ {etiket} doğrulama yapılamadı (HTTP {kod})",
        "en": "⚠ {etiket} verification failed (HTTP {kod})",
    },
    "anahtar_etiketli_dogrulanamadi": {
        "tr": "⚠ {etiket} doğrulanamadı: ağ bağlantısını kontrol edin",
        "en": "⚠ {etiket} could not be verified: check your network connection",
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
    "api_anahtari_basligi": {"tr": "{etiket} API KEY", "en": "{etiket} API KEY"},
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
    "istatistik_sayfa": {"tr": "Sayfa", "en": "Page"},
    "istatistik_kelime": {"tr": "Kelime", "en": "Word"},
    "istatistik_karakter": {"tr": "Karakter", "en": "Character"},
    "istatistik_mesaj": {"tr": "Mesaj", "en": "Message"},
}
