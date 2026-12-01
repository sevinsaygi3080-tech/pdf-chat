"""
VNLP Patch — vngrs-nlp Entegrasyonu
PDF Chat v3.8.9

Koşullu aktivasyon:
  - Taranmış PDF (boş sayfa oranı > %40)
  - Arapça/Osmanlıca karakter içeren metin
  - ASCII Türkçe (özel karakter yok ama Türkçe kelimeler var)

Bu projede yazı sistemi tespiti kullanılır ve harici paket gerektirmez.
Normalizer ve NER için ayrıca uyumlu vngrs-nlp gerekir; bunlar varsayılan
Docker imajında etkin değildir ve belge/sorguya otomatik uygulanmaz.

Kullanım (pdf_chat_app-v44.py başına):
    try:
        import vnlp_patch
        VNLP_PATCH_AVAILABLE = True
    except ImportError:
        VNLP_PATCH_AVAILABLE = False
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("pdfchat.vnlp_patch")

# ── VNLP import (lazy — ilk kullanımda yüklenir) ──────────────────
_vnlp_normalizer = None
_vnlp_ner = None
_vnlp_loaded = False
_vnlp_available = False


def _ensure_vnlp() -> bool:
    """VNLP'yi lazy yükle. Başarılıysa True döner."""
    global _vnlp_normalizer, _vnlp_ner, _vnlp_loaded, _vnlp_available
    if _vnlp_loaded:
        return _vnlp_available
    _vnlp_loaded = True
    try:
        from vnlp import Normalizer, NamedEntityRecognizer
        _vnlp_normalizer = Normalizer()
        _vnlp_ner = NamedEntityRecognizer()
        _vnlp_available = True
        log.info("VNLP yüklendi: Normalizer + NER aktif")
    except Exception as e:
        _vnlp_available = False
        log.warning("VNLP yüklenemedi: %s", e, exc_info=True)  # aday-66: traceback-koru
    return _vnlp_available


# ══════════════════════════════════════════════════════════════════
#  1. AKILLI TESPİT — ne zaman aktif olsun?
# ══════════════════════════════════════════════════════════════════

# Arapça / Osmanlıca Unicode aralıkları
_ARABIC_RANGES = [
    (0x0600, 0x06FF),   # Temel Arapça
    (0x0750, 0x077F),   # Arapça Ek
    (0x08A0, 0x08FF),   # Arapça Genişletilmiş-A
    (0xFB50, 0xFDFF),   # Arapça Sunum Formları-A
    (0xFE70, 0xFEFF),   # Arapça Sunum Formları-B
]

# CJK (Çince, Japonca, Korece) Unicode aralıkları
_CJK_RANGES = [
    (0x4E00, 0x9FFF),   # CJK Unified Ideographs
    (0x3400, 0x4DBF),   # CJK Unified Ideographs Extension A
    (0x3040, 0x309F),   # Hiragana
    (0x30A0, 0x30FF),   # Katakana
    (0xAC00, 0xD7AF),   # Hangul Syllables
    (0x1100, 0x11FF),   # Hangul Jamo
]

_TURKISH_STOPS = {
    "ve", "bir", "bu", "ile", "icin", "için", "olan", "ama",
    "da", "de", "ki", "mi", "var", "yok", "ne", "en", "ya",
    "gibi", "daha", "ise", "hem", "diye", "nasil", "nasıl",
}

_SPECIAL_TR = set("çğışöüÇĞİŞÖÜ")


def has_arabic_chars(text: str, sample_size: int = 2000) -> bool:
    """
    Metinde Arapça veya Osmanlıca karakter var mı?
    Tam metin yerine ilk sample_size karaktere bakar (performans).
    """
    sample = text[:sample_size]
    for ch in sample:
        cp = ord(ch)
        for start, end in _ARABIC_RANGES:
            if start <= cp <= end:
                return True
    return False


def detect_script_type(text: str, sample_size: int = 2000) -> str:
    """
    Metnin script tipini tespit eder.
    
    Döner:
        "latin" - Latin alfabesi (Türkçe, İngilizce vb.)
        "arabic" - Arapça/Osmanlıca
        "cjk" - Çince, Japonca, Korece
        "mixed" - Karışık
        "unknown" - Bilinmiyor
    """
    sample = text[:sample_size]
    has_arabic = False
    has_cjk = False
    has_latin = False
    
    for ch in sample:
        cp = ord(ch)
        
        # Latin kontrolü
        if not has_latin and (0x0020 <= cp <= 0x007F or 0x00C0 <= cp <= 0x024F):
            has_latin = True
        
        # Arapça kontrolü
        if not has_arabic:
            for start, end in _ARABIC_RANGES:
                if start <= cp <= end:
                    has_arabic = True
                    break
        
        # CJK kontrolü
        if not has_cjk:
            for start, end in _CJK_RANGES:
                if start <= cp <= end:
                    has_cjk = True
                    break
        
        # Hepsi bulunduysa dur
        if has_arabic and has_cjk and has_latin:
            break
    
    if has_arabic and has_cjk:
        return "mixed"
    elif has_arabic:
        return "arabic"
    elif has_cjk:
        return "cjk"
    elif has_latin:
        return "latin"
    else:
        return "unknown"


def is_scanned_pdf(text: str, min_ratio: float = 0.40) -> bool:
    """
    Taranmış PDF tespiti.
    Sayfaların min_ratio oranı boşsa (< 50 karakter) taranmış sayılır.
    """
    pages = re.split(r"--- Sayfa \d+ ---", text)
    pages = [p.strip() for p in pages if p.strip()]
    if not pages:
        return False
    empty_count = sum(1 for p in pages if len(p) < 50)
    ratio = empty_count / len(pages)
    result = ratio >= min_ratio
    if result:
        log.info(
            "Taranmış PDF tespit edildi: %d/%d sayfa boş (oran: %.0f%%)",
            empty_count, len(pages), ratio * 100
        )
    return result


def is_ascii_turkish(text: str, min_words: int = 15) -> bool:
    """
    ASCII Türkçe tespiti.
    Türkçe kelimeler var ama ö/ü/ı/ş/ç/ğ karakterleri yok.
    OCR hatası veya deasciify edilmemiş metin belirteci.
    """
    words = text.lower().split()
    if len(words) < min_words:
        return False
    # Özel Türkçe karakter var mı?
    if any(c in text for c in _SPECIAL_TR):
        return False
    # Türkçe stopword eşleşmesi
    stops_found = sum(1 for w in words if w in _TURKISH_STOPS)
    if stops_found < 2:
        return False
    # Neredeyse tamamen ASCII mi?
    ascii_ratio = sum(1 for c in text if ord(c) < 128) / max(len(text), 1)
    return ascii_ratio > 0.95


class VNLPActivationResult:
    """Tespit sonucu — neyin aktif olduğunu ve nedenini taşır."""

    def __init__(self):
        self.should_activate = False
        self.reasons: list[str] = []
        self.use_deasciifier = False
        self.use_normalizer = False
        self.use_ner = True  # NER her zaman faydalı

    def __bool__(self):
        return self.should_activate

    def __repr__(self):
        return f"VNLPActivation(active={self.should_activate}, reasons={self.reasons})"


def detect_activation(
    text: str,
    user_query: str = "",
    force: bool = False,
) -> VNLPActivationResult:
    """
    PDF metni ve kullanıcı sorgusuna göre VNLP'nin aktif olup olmayacağını belirler.

    Aktivasyon koşulları (herhangi biri yeterliyse):
      1. Taranmış PDF → Deasciifier + Normalizer
      2. Arapça/Osmanlıca karakter → Deasciifier
      3. ASCII Türkçe metin → Deasciifier + Normalizer
      4. Kullanıcı sorgusunda ASCII Türkçe → Normalizer
      5. force=True → her şey aktif
    """
    result = VNLPActivationResult()

    if force:
        result.should_activate = True
        result.use_deasciifier = True
        result.use_normalizer = True
        result.reasons.append("force=True")
        return result

    # Koşul 1: Taranmış PDF
    if is_scanned_pdf(text):
        result.should_activate = True
        result.use_deasciifier = True
        result.use_normalizer = True
        result.reasons.append("taranmış_pdf")

    # Koşul 2: Arapça/Osmanlıca
    if has_arabic_chars(text):
        result.should_activate = True
        result.use_deasciifier = True
        result.reasons.append("arapça_osmanlıca")

    # Koşul 3: ASCII Türkçe metin
    if is_ascii_turkish(text):
        result.should_activate = True
        result.use_deasciifier = True
        result.use_normalizer = True
        result.reasons.append("ascii_türkçe_metin")

    # Koşul 4: Kullanıcı sorusunda ASCII Türkçe
    if user_query and is_ascii_turkish(user_query, min_words=3):
        result.should_activate = True
        result.use_normalizer = True
        result.reasons.append("ascii_türkçe_sorgu")

    if result.should_activate:
        log.info("VNLP aktifleşti — nedenler: %s", result.reasons)

    return result


# ══════════════════════════════════════════════════════════════════
#  2. DEASCIIFIER — ASCII → Türkçe karakter düzeltme
# ══════════════════════════════════════════════════════════════════

def deasciify_text(text: str) -> str:
    """
    ASCII Türkçe metni gerçek Türkçe karakterlere dönüştürür.
    VNLP Normalizer'ın deasciify özelliğini kullanır.
    VNLP yoksa metni değiştirmeden döner.
    """
    if not _ensure_vnlp() or _vnlp_normalizer is None:
        return text

    try:
        # VNLP Normalizer deasciify metodunu kullan
        result = _vnlp_normalizer.deasciify(text)
        if result != text:
            log.debug("Deasciify: %d karakter dönüştürüldü", _count_diff(text, result))
        return result
    except Exception as e:
        log.warning("Deasciify hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return text


# ══════════════════════════════════════════════════════════════════
#  3. NORMALIZER — yazım düzeltme
# ══════════════════════════════════════════════════════════════════

def normalize_text(text: str, max_length: int = 500) -> str:
    """
    Yazım hatalarını düzeltir.
    Uzun metinler için ilk max_length kelimeye uygular (performans).
    VNLP yoksa metni değiştirmeden döner.
    """
    if not _ensure_vnlp() or _vnlp_normalizer is None:
        return text

    try:
        words = text.split()
        if len(words) > max_length:
            # Uzun metin: sadece kullanıcı sorusu gibi kısa metinlere uygula
            log.debug("Normalize: metin çok uzun (%d kelime), atlanıyor", len(words))
            return text

        result = _vnlp_normalizer.correct_typos(text)
        if result != text:
            log.info("Normalize: '%s' → '%s'", text[:60], result[:60])
        return result
    except Exception as e:
        log.warning("Normalize hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return text


# ══════════════════════════════════════════════════════════════════
#  4. NER — sorgu zenginleştirme
# ══════════════════════════════════════════════════════════════════

def extract_named_entities(query: str) -> dict[str, list[str]]:
    """
    Kullanıcı sorgusundaki adlandırılmış varlıkları tespit eder.

    Döner:
        {
          "PERSON": ["Gelenbevi", "Abdünnafi"],
          "LOCATION": ["İstanbul", "Manisa"],
          "ORGANIZATION": ["Maarif Nezareti"]
        }

    VNLP yoksa boş dict döner.
    """
    if not _ensure_vnlp() or _vnlp_ner is None:
        return {}

    try:
        entities: dict[str, list[str]] = {}
        ner_result = _vnlp_ner.predict(query)

        for token, label in ner_result:
            if label == "O":
                continue
            # BIO format: "B-PERSON", "I-PERSON" → "PERSON"
            entity_type = label.split("-")[-1]
            if entity_type not in entities:
                entities[entity_type] = []
            # Sadece B- etiketli token'ları al (varlık başlangıcı)
            if label.startswith("B-"):
                entities[entity_type].append(token)

        if entities:
            log.info("NER: %s", entities)
        return entities

    except Exception as e:
        log.warning("NER hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return {}


# ══════════════════════════════════════════════════════════════════
#  5. ANA ENTEGRASYON FONKSİYONLARI
# ══════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════
#  YARDIMCI
# ══════════════════════════════════════════════════════════════════

def _count_diff(a: str, b: str) -> int:
    """İki string arasındaki farklı karakter sayısı."""
    return sum(1 for x, y in zip(a, b, strict=False) if x != y) + abs(len(a) - len(b))  # uzunluk farkı abs-terimde


