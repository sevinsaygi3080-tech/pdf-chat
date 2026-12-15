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
}
