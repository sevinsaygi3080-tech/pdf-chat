"""Çevrimdışı quiz üretici (2026-11-09, aday 4).

Belge metninden TAMAMEN BELİRLEYİCİ (deterministik) çoktan-seçmeli sorular
üretir: cümlelerden en uzun durak-dışı sözcük maskelenir, çeldiriciler aynı
belgeden sözlük sırasına göre seçilir; doğrunun konumu soru sırasına göre
döndürülür (i % 4). Rastgelelik YOK — aynı belge her zaman aynı quiz'i verir.
Ekstraktif yanıt yollarına dokunmaz; LLM/paket gerektirmez.
"""
import re

VARSAYILAN_ADET = 5
SORU_SINIRI = 20
MIN_METIN_KARAKTER = 300
SECENEK_SAYISI = 4
_MASKE = "______"

_DURAK = frozenset(
    "olarak olduğu olduğu gibi hakkında ayrıca ancak çünkü yani ama veya"
    " ile için daha çok en bir bu şu o da de ki mi ne ise olarak birçok"
    " bazı hep zaten böyle şöyle nasıl neden niçin while which their there"
    " these those about other where after before under above between because"
    " through during against without within along across behind beyond"
    " olmuş olmuştur olmaktadır sayılabilir görülmektedir bulunmaktadır"
    " edilmektedir yapılmıştır gerçekleşmiştir tamamlanmıştır denmektedir".split())

_KELIME_DESENI = re.compile(r"(?u)\b[^\W\d_]{5,}\b", re.UNICODE)
_CUMLE_AYIR = re.compile(r"(?<=[.!?…])\s+")


def cumleler(metin: str) -> list:
    """Metni cümlelere ayırır; 40–300 karakter arası adayları döndürür."""
    if not metin:
        return []
    adaylar = []
    for parca in _CUMLE_AYIR.split(metin.replace("\n", " ")):
        c = parca.strip()
        if 40 <= len(c) <= 300 and _KELIME_DESENI.search(c):
            adaylar.append(c)
    return adaylar


def _maskelenecek_kelime(cumle: str):
    """Cümleden maskelenecek en uzun durak-dışı sözcüğü döndürür (yoksa None)."""
    adaylar = [w for w in _KELIME_DESENI.findall(cumle)
               if w.casefold() not in _DURAK]
    if not adaylar:
        return None
    return max(sorted(adaylar), key=len)


def _kelime_havuzu(sayfa_metinleri: list) -> list:
    """Belgedeki durak-dışı (≥5 harf) sözcükler; ÖZGÜN harfli, tekil, sıralı.

    Türkçe İ/i̇ casefold eşitsizliği (İ→i+U+0307, iki kod noktası) nedeniyle
    tekil alma casefold üzerinden, saklama ise özgün harfle yapılır.
    """
    metin = " ".join(m for _n, m in sayfa_metinleri)
    gorulen = set()
    havuz = []
    for w in sorted(_KELIME_DESENI.findall(metin)):
        anahtar = w.casefold()
        if anahtar in _DURAK or anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        havuz.append(w)
    return havuz


def _celdiriciler(dogru: str, havuz: list) -> list:
    """Belirleyici çeldiriciler: aynı harfle başlayanlar, sonra aynı boy
    aralığındakiler; alfabetik sıra. 3 adet bulunamazsa kısa döner."""
    harf = dogru[0].casefold()
    ayni_harf = [w for w in havuz if w != dogru
                 and w[0].casefold() == harf]
    ayni_boy = [w for w in havuz
                if w != dogru and w[0].casefold() != harf
                and abs(len(w) - len(dogru)) <= 3]
    return (ayni_harf + ayni_boy)[:SECENEK_SAYISI - 1]


def quiz_uret(sayfa_metinleri: list, adet: int = VARSAYILAN_ADET) -> list:
    """[(sayfa_no, metin)] → soru sözlükleri listesi.

    Soru: {'soru': maskeli cümle, 'secenekler': [4 adet], 'dogru': index,
    'sayfa': sayfa_no}. Deterministiktir: aynı girdi → aynı çıktı.
    """
    adet = max(1, min(int(adet or VARSAYILAN_ADET), SORU_SINIRI))
    havuz = _kelime_havuzu(sayfa_metinleri)
    if not havuz:
        return []
    kullanilan = set()
    secilen = []
    for sayfa_no, metin in sayfa_metinleri:
        for c in cumleler(metin):
            kelime = _maskelenecek_kelime(c)
            if kelime is None:
                continue
            anahtar = kelime.casefold()
            if anahtar in kullanilan:
                continue
            celdirici = _celdiriciler(kelime, havuz)
            if len(celdirici) < SECENEK_SAYISI - 1:
                continue
            kullanilan.add(anahtar)
            secilen.append((sayfa_no, c, kelime, celdirici))
            if len(secilen) >= adet:
                break
        if len(secilen) >= adet:
            break
    sorular = []
    for i, (sayfa_no, c, kelime, celdirici) in enumerate(secilen):
        maske = re.sub(
            rf"(?iu)\b{re.escape(kelime)}\b", _MASKE, c, count=1)
        secenekler = [kelime] + list(celdirici)
        dogru = i % SECENEK_SAYISI  # belirleyici konum döndürme
        secenekler = secenekler[dogru:] + secenekler[:dogru]
        sorular.append({"soru": maske, "secenekler": secenekler,
                        "dogru": dogru, "sayfa": sayfa_no})
    return sorular
