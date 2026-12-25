#!/usr/bin/env python3
"""Komut / kullanıcı-isteki ayrıştırıcıları ve desen sabitleri (aday-210).

`pdf_chat_app_v44.py`'den birebir taşınan yaprak modül: çeviri, belge çeviri,
sağlık, notlar, kütüphane, quiz, yedek, im ve terim komutlarının ayrıştırıcıları.
Harici bağımlılık yalnızca `re`, `merged_auxiliary_modules.tr_lower` ve
v44 tarafından enjekte edilen `_lemmatizer` globalidir.
"""
from __future__ import annotations

import re

try:
    # Tek kaynak: tr_lower merged_auxiliary_modules'ta yaşar; v44 ile aynı yedek.
    from merged_auxiliary_modules import tr_lower
except ImportError:  # merged yüklenemediyse yerel yedek (v44 ile birebir)
    from functools import lru_cache

    def _ham_tr_kucult(text: str) -> str:
        return (text or "").replace('İ', 'i').replace('I', 'ı').lower().replace('i̇', 'i')

    @lru_cache(maxsize=4096)
    def _tr_lower_onbellekli(text: str) -> str:
        return _ham_tr_kucult(text)

    def tr_lower(text: str) -> str:
        if len(text or "") > 1024:
            return _ham_tr_kucult(text)
        return _tr_lower_onbellekli(text)


# Global lemmatizer: v44, TurkishLemmatizer() örneğini import sonrası enjekte eder.
_lemmatizer = None


_TRANSLATION_LANGUAGE_ALIASES = {
    "türkçe": "Türkçe", "turkce": "Türkçe", "turkish": "Türkçe",
    "türkçeye": "Türkçe", "turkceye": "Türkçe",
    "türkçeden": "Türkçe", "turkceden": "Türkçe",
    "ingilizce": "İngilizce", "ingilizceye": "İngilizce", "english": "İngilizce",
    "ingilizceden": "İngilizce",
    "almanca": "Almanca", "almancaya": "Almanca", "german": "Almanca", "deutsch": "Almanca",
    "almancadan": "Almanca",
    "fransızca": "Fransızca", "fransizca": "Fransızca", "french": "Fransızca",
    "fransızcaya": "Fransızca", "fransizcaya": "Fransızca",
    "fransızcadan": "Fransızca", "fransizcadan": "Fransızca",
    "italyanca": "İtalyanca", "italian": "İtalyanca",
    "italyancaya": "İtalyanca", "italyancadan": "İtalyanca",
    "ispanyolca": "İspanyolca", "spanish": "İspanyolca",
    "ispanyolcaya": "İspanyolca", "ispanyolcadan": "İspanyolca",
    "arapça": "Arapça", "arapca": "Arapça", "arabic": "Arapça",
    "arapçaya": "Arapça", "arapcaya": "Arapça",
    "arapçadan": "Arapça", "arapcadan": "Arapça",
    "rusça": "Rusça", "rusca": "Rusça", "russian": "Rusça",
    "rusçaya": "Rusça", "ruscaya": "Rusça",
    "rusçadan": "Rusça", "ruscadan": "Rusça",
}


# Aday-31 (kullanıcı isteği): 'ingilizce sonrası çevir/yaz kelime kökleri AYNI
# işlem' — literal '\b(çevir|translate)\b' kaçırdığı çekimli biçimler (çevirir,
# yazmalı, yazarak, çevrilmiş...) Zeyrek köküyle tanınır. 'yaz' kökü belge-
# artifact nesnesi olmadan çeviri SANILMAZ ('ingilizce kelimeleri yaz').
_CEVRIM_FIIL_KOKLERI = frozenset({"çevir", "yaz", "tercüme", "aktar"})
# Nesne-hâl (belirtme) biçimleri şart: 'sayfa 5\'teki' bir KONUM belirtir,
# çeviri-nesnesi değildir ('sayfa 5'teki ingilizce kelimeleri yaz' çeviri değildir).
_DOKUMAN_NESNESI_DESENI = re.compile(
    r"(?is)\b(metn(?:in|i|ini|leri|lerini)?|sayfay[ıi]|belgeyi|d[oö]k[uü]man[ıi]|"
    r"paragraf[ıi]|tamam[ıi]n[ıi])\b")
_DIL_ADI_DESENI = re.compile(
    r"\b(?:" + "|".join(sorted((re.escape(w) for w in _TRANSLATION_LANGUAGE_ALIASES),
                               key=len, reverse=True)) + r")\b")


def _ceviri_fiili_koku(lowered: str) -> str | None:
    """Dil adı SONRASINDAKI fiillerin Zeyrek kökünü çöz; çeviri fiiliyse kökü döndür.

    Dil adı yoksa maliyet sıfırdır (get_stem çağrılmaz). Yalnız SON dil adından
    sonraki en çok 6 alfabetik token köklenir; Zeyrek yoksa lemmatizer'in
    suffix fallback'i devreye girer. Dönüş: kök ('çevir'|'yaz'|'tercüme'|'aktar')
    ya da None — çağıran 'yaz' için nesne-koruma uygular.
    """
    if not lowered:
        return None
    if re.search(r"\b(çevir|translate)\b", lowered):
        return "çevir"
    en_son = None
    for m in _DIL_ADI_DESENI.finditer(lowered):
        en_son = m.end()
    if en_son is None:
        return None
    for token in re.findall(r"[a-zçğıöşüâîû]+", lowered[en_son:])[:6]:
        if len(token) < 3:
            continue
        kok = _lemmatizer.get_stem(token)
        if kok in _CEVRIM_FIIL_KOKLERI:
            return kok
    return None


def _parse_translation_request(query: str, page_count: int) -> tuple[int, int, str] | None:
    """'çevir 12' / '12. sayfayı türkçeye çevir' / '3-5 ingilizce çevir' isteğini çözümle.

    'çevir|translate' anahtar sözcüğü ve en az bir sayfa numarası şart; hedef dil
    belirtilmezse Türkçe varsayılır (sonekli biçimler de: ingilizceye, almancaya...).
    Sayfa sınırları doğrulanır; uymazsa None döner ve sorgu normal yanıta bırakılır.
    """
    if not query:
        return None
    lowered = tr_lower(query)
    fiil_koku = _ceviri_fiili_koku(lowered)
    if fiil_koku == "yaz" and not _DOKUMAN_NESNESI_DESENI.search(lowered):
        # 'ingilizce kelimeleri yaz' gibi arama-benzeri istekler kök-düzeyinde de çeviri SANILMAZ.
        return None
    if fiil_koku is None:
        # 'sayfa 55 metnini ingilizce yaz' — çeviri fiili OLMADAN dil adı +
        # yazım fiiliyle hedef dilli sayfa isteği (2026-11-09 bildirimi: bu
        # ifade tanınmıyor, ekstraktif seçkiye düşüyordu). Yapı dar
        # fullmatch ile sınırlandırılır: arama benzeri istekler ('5.teki
        # ingilizce kelimeleri yaz') çeviri sanılmaz.
        dil_kelimeleri = "|".join(sorted(
            (re.escape(w) for w in _TRANSLATION_LANGUAGE_ALIASES), key=len, reverse=True))
        yazim = (rf"\s*(?:sayfa\s*)?(\d{{1,4}})(?:\s*[-–—]\s*(\d{{1,4}}))?\.?\s*"
                 rf"(?:['’][a-zçğıöşü]{{1,4}})?\s*"
                 rf"(?:sayfa(?:nın|sının|nin|sinin)?\s+)?(?:metn(?:ini|lerini)|tamamını)?\s*"
                 rf"(?:{dil_kelimeleri})\s*(?:diline|olarak)?\s*(?:buraya\s+)?"
                 rf"(?:metin\s+olarak\s+)?(?:yaz|ver|göster|getir|aktar|kopyala)\s*[.!]?\s*$")
        if not re.match(yazim, lowered):
            return None
    numbers = re.findall(r"(?<!\d)(\d{1,4})(?!\d)", query)
    if not numbers:
        return None
    first = int(numbers[0])
    last = int(numbers[1]) if len(numbers) > 1 else first
    if first > last:
        first, last = last, first
    if first < 1 or (page_count and last > page_count) or (not page_count and last > 5000):
        return None
    best = None
    for word, language in _TRANSLATION_LANGUAGE_ALIASES.items():
        match = re.search(rf"\b{re.escape(word)}\b", lowered)
        if match and (best is None or match.start() > best[0]):
            best = (match.start(), language)
    return (first, last, best[1] if best else "Türkçe")


def _parse_translation_request_yerel(query: str, page_count: int,
                                     aktif_sayfa: int = 1
                                     ) -> tuple[int, int, str, str | None] | None:
    """Numarasız çeviri isteğini YEREL motor için çözümle.

    'sayfayı ingilizce çevir' / 'İtalyancaya çevir' gibi sayfa numarası
    İÇERMEYEN istekler tek sayfaya (görüntüleyicide son gezinilen sayfa,
    yoksa 1) uygulanır ve çevrimdışı Argos motoruna gider — ekstraktif
    yanıta (sayfa numaralı kaynak cümleler) düşmez. Dönüş:
    (ilk_sayfa, son_sayfa, hedef_dil_adı, kaynak_dil_adı|None).
    Sayfa numarası içeren istekler yalnız _parse_translation_request'te
    çözümlenir; 'çevir|translate' anahtar sözcüğü şarttır. Birden çok dil
    adı varsa ilki kaynak, sonuncusu hedef sayılır
    ('Türkçeden İngilizceye çevir'); tek dil adı hedef kabul edilir.
    """
    if not query:
        return None
    lowered = tr_lower(query)
    if not re.search(r"\b(çevir|translate)\b", lowered):
        # aday-31/32: literal kapı dışındaki fiiller Zeyrek köküyle aranır;
        # çekimli fiil yalnız belge-nesnesiyle sayfa-çevirisidir — cümle-nesneli
        # ya da nesnesiz çekimli istekler serbest-çözücüye/AI'a bırakılır (F1).
        fiil_koku = _ceviri_fiili_koku(lowered)
        if fiil_koku is None or not _DOKUMAN_NESNESI_DESENI.search(lowered):
            return None
    elif (_SERBEST_CEVIRI_NESNE_DESENI.search(lowered)
          and not _DOKUMAN_NESNESI_DESENI.search(lowered)
          and not re.search(r"(?<!\d)\d{1,4}(?!\d)", lowered)):
        # aday-32 F1 (vaka): cümle-nesneli (cümle/bunu/şunu/onu), sayfasız ve
        # numarasız istek sayfa-çevirisi DEĞİLDİR — yer tutucuyla yazılan
        # 'ingilizce cümle buraya" ingilizceye çevir' belge/sayfa-1 çevirmez.
        return None
    if re.search(r"(?<!\d)(\d{1,4})(?!\d)", query):
        return None  # numaralı biçim yalnız ana çözümleyicidedir
    eslesmeler: list[tuple[int, str]] = []
    for word, language in _TRANSLATION_LANGUAGE_ALIASES.items():
        match = re.search(rf"\b{re.escape(word)}\b", lowered)
        if match:
            eslesmeler.append((match.start(), language))
    eslesmeler.sort()
    if eslesmeler:
        hedef = eslesmeler[-1][1]
        kaynak = (eslesmeler[0][1]
                  if len(eslesmeler) > 1 and eslesmeler[0][1] != hedef else None)
    else:
        hedef, kaynak = "Türkçe", None
    sayfa = max(1, int(aktif_sayfa or 1))
    if page_count:
        sayfa = min(sayfa, int(page_count))
    return (sayfa, sayfa, hedef, kaynak)


_SERBEST_CEVIRI_SON_DESEN = re.compile(
    r"(?is)^\s*(?P<metin>.+?)\s*[,:;]?\s*"
    r"(?:(?:ingilizce|english|t\u00fcrk\u00e7e|turkce|italyanca|italian|almanca|frans\u0131zca|ispanyolca)\s+)?"
    r"(?:c[\u00fcu]mle(?:yi|si|siyi|sini)?\s*|met(?:ni|in)(?:i|ni)?\s*|paragraf(?:\u0131|i)?\s*|bunu\s*|\u015funu\s*|onu\s*)*"
    r"(?P<tetik>t[\u00fcu]rk[\u00e7c]e(?:ye|sini)|ing(?:ilizce)?(?:ye|cesini))\s+"
    r"(?:[\u00e7c]evir|cevir|[yv]az|aktar|getir)\s*[.!?]*$"
)
_SERBEST_CEVIRI_IKIPCT_DESEN = re.compile(
    r"(?is)^\s*(?P<on>.+?)\s*(?:[\u00e7c]evir|cevir|[yv]az|aktar|[\u00e7c]evirisi|t[\u00fcu]rk[\u00e7c]esi|ingilizcesi)\s*[:\uff1a]\s*(?P<metin>.+?)\s*$"
)
_SERBEST_CEVIRI_GOSTERGE = re.compile(
    r"(?is)^(?:verilen|a\u015fa\u011f\u0131daki|asagidaki|\u015fu|su|bu|yukar\u0131daki|yukaridaki|given|following)\s+"
    r"(?:(?:ingilizce|english|t\u00fcrk\u00e7e|turkce|italyanca|italian)\s+)?"
    r"(?:c[\u00fcu]mle(?:yi|si|siyi|sini)?|met(?:ni|in)(?:i|ni)?|paragraf(?:\u0131|i)?)\s*[.:;]?\s*$"
)
_SERBEST_CEVIRI_SAYFA_RED = re.compile(
    r"(?is)(?:\b(?:sayfa|sf\.?|page)\s*\d+|\b\d{1,4}\s*\.?\s*sayfa)"
)
_SERBEST_CEVIRI_DIL_ONCEKI = re.compile(
    r"(?is)^(?:ingilizce|english|t\u00fcrk\u00e7e|turkce|italyanca|italian)\s+"
)


# aday-32 F1 (kullanıcı vakası: 'ingilizce cümle buraya" ingilizceye çevir' →
# belge/sayfa-1 çevirisi düşüyordu): çekimli-fiil serbest-çeviri biçimleri.
# Literal tetikli SON_DESEN 'çevirir misin'/'çevirmek istiyorum' kuyruklarını
# kapsamaz; bu biçimler Zeyrek kökü + cümle-nesnesi şartıyla çözülür.
_SERBEST_CEVIRI_KOK_TETIK = re.compile(
    r"(?is)^(?P<metin>.+?)\s*[,:;]?\s*"
    r"(?P<ara>(?:c[\u00fcu]mle(?:yi|si|siyi|sini)?|met(?:ni|in)(?:i|ni)?|paragraf(?:[\u0131i])?|bunu|\u015funu|onu)\s*)*"
    r"(?P<tetik>t[\u00fcu]rk[\u00e7c]e(?:ye|sini)|ing(?:ilizce)?(?:ye|cesini))\s+"
    r"(?P<kuyruk>[a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00e2\u00ee\u00fb]+(?:\s+[a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00e2\u00ee\u00fb]+){0,3})\s*[.!?]*$")
_SERBEST_CEVIRI_NESNE_DESENI = re.compile(
    r"(?is)\b(?:c[\u00fcu]mle(?:yi|si|siyi|sini)?|met(?:ni|in)(?:i|ni)?|paragraf(?:[\u0131i])?|bunu|\u015funu|onu)\b")
# Yer tutucu/gösterge kelimeleri: metin adayı bunlardan ibaretse içerik yoktur.
_SERBEST_YER_TUTUCU = frozenset({
    "verilen", "aşağıdaki", "asagidaki", "şu", "su", "bu", "yukarıdaki", "yukaridaki",
    "given", "following", "cümle", "cümleyi", "cümlesi", "cümlenin", "metin", "metni",
    "metnin", "metnini", "paragraf", "paragrafı", "bunu", "şunu", "onu",
    "ingilizce", "ingilizceye", "ingilizcesini", "english", "türkçe", "türkçeye",
    "türkçesini", "turkce", "turkceye", "italyanca", "italyancaya", "almanca",
    "almancaya", "fransızca", "ispanyolca", "the", "a", "an",
})


def _kok_ceviri_fiili_var(tokenler: list[str]) -> bool:
    """Tokenlarda Zeyrek köküyle çeviri-fiili var mı (aday-32 F1)."""
    for token in tokenler:
        if _lemmatizer.get_stem(token) in _CEVRIM_FIIL_KOKLERI:
            return True
    return False


def _serbest_ceviri_kok_eslesmesi(lowered: str, kaynak_dizge: str) -> tuple[str, str] | None:
    """Çekimli-fiil serbest-çeviri isteklerini çöz (aday-32 F1).

    • kuyruk: '<metin> bunu/cümleyi… ingilizceye çevirir misin'
    • colon:  'verilen cümleyi ingilizceye çevirmek istiyorum: <metin>'
    Sayfa numarası içeren colon-formu None döner (sayfa-yoluna aittir); metin
    adayı yalnız yer-tutucu kelimelerden oluşuyorsa kuyruk-formu None döner
    (yerel sayfa-yolu veya AI karar verir). Dönüş: (hedef_kodu, ham_metin).
    """
    kuyruk = _SERBEST_CEVIRI_KOK_TETIK.match(lowered)
    if kuyruk:
        icerik = [t for t in re.findall(r"[a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00e2\u00ee\u00fb]+",
                                        kuyruk.group("metin"))
                  if t not in _SERBEST_YER_TUTUCU]
        if ((kuyruk.group("ara") or "").strip() and icerik
                and _kok_ceviri_fiili_var(
                    re.findall(r"[a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00e2\u00ee\u00fb]+",
                               kuyruk.group("kuyruk")))):
            hedef = "en" if kuyruk.group("tetik").startswith("ing") else "tr"
            return hedef, kaynak_dizge[kuyruk.start("metin"):kuyruk.end("metin")]
        return None
    colon = re.match(r"(?is)^(?P<on>.+?)\s*[:\uff1a]\s*(?P<metin>.+?)\s*$", lowered)
    if colon:
        if re.search(r"(?<!\d)\d{1,4}(?!\d)", lowered):
            return None  # numaralı biçim sayfa-yoluna aittir
        on_part = colon.group("on")
        tokenler = re.findall(r"[a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00e2\u00ee\u00fb]+", on_part)
        nesne = (_SERBEST_CEVIRI_NESNE_DESENI.search(on_part)
                 or _DIL_ADI_DESENI.search(on_part))
        if nesne and tokenler and _kok_ceviri_fiili_var(tokenler[-4:]):
            hedef = "tr" if re.search(r"t[\u00fcu]rk", on_part) else "en"
            return hedef, kaynak_dizge[colon.start("metin"):colon.end("metin")]
    return None


def _parse_serbest_ceviri_istegi(query: str) -> tuple[str | None, str] | None:
    """Sohbete yazılan serbest cümle çevirisi isteğini çözümle.

    'verilen ingilizce cümleyi türkçeye çevir' istekleri yerel sayfa-çeviri
    çözümleyicisine ya da çevrimdışı ekstraktif seçkiye düşüyordu (yanıtta
    belgeden Türkçe cümleler). Bu çözümleyici iki biçimi tanır:
      • son-tetik: '<metin> türkçeye çevir' / '"..." türkçesini yaz'
      • ikili nokta: 'ingilizce cümleyi türkçeye çevir: <metin>'
    Dönüş (metin|None, hedef_kodu): metin None ise istek çeviri ama cümle
    verilmemiştir — çağıran sohbete nasıl yazılacağını söyler. Sayfa
    numarası içeren istekler None döner (önceki çözümleyicilere ait).
    """
    if not query or len(query) > 4000:
        return None
    lowered = tr_lower(query)
    kaynak_dizge = query if len(lowered) == len(query) else lowered

    eslesme = _SERBEST_CEVIRI_SON_DESEN.match(lowered)
    if eslesme:
        hedef = "en" if eslesme.group("tetik").startswith("ing") else "tr"
        metin_ham = kaynak_dizge[eslesme.start("metin"):eslesme.end("metin")]
    else:
        ikinci = _SERBEST_CEVIRI_IKIPCT_DESEN.match(lowered)
        if ikinci:
            hedef = "tr" if re.search(r"t[\u00fcu]rk", ikinci.group("on")) else "en"
            metin_ham = kaynak_dizge[ikinci.start("metin"):ikinci.end("metin")]
        else:
            # aday-32 F1: çekimli-fiil biçimleri ('çevirir misin',
            # 'çevirmek istiyorum: …') — Zeyrek köküyle.
            kok_sonuc = _serbest_ceviri_kok_eslesmesi(lowered, kaynak_dizge)
            if kok_sonuc is None:
                return None
            hedef, metin_ham = kok_sonuc

    metin = metin_ham.strip().strip("\"\u201c\u201d\u2018\u2019\u00ab\u00bb").strip()
    onceki = None
    while onceki != metin:
        onceki = metin
        metin = _SERBEST_CEVIRI_GOSTERGE.sub("", metin).strip()
        metin = _SERBEST_CEVIRI_DIL_ONCEKI.sub("", metin).strip()
        metin = re.sub(
            r"(?is)^(?:c[\u00fcu]mle(?:yi|si|siyi|sini)?|met(?:ni|in)(?:i|ni)?|paragraf(?:\u0131|i)?|bunu|\u015funu|onu)(?:\s+|$)",
            "", metin).strip()
    if _SERBEST_CEVIRI_SAYFA_RED.search(metin):
        return None
    if not metin:
        return (None, hedef)
    # Tembel eşleşme gösterge/tek-isim kalıntısı bırakabilir ('verilen',
    # 'şu', 'cümleyi'...): bunlar cümle değil, cümle verilmemiş demektir.
    if len(metin.split()) == 1 and re.fullmatch(
            r"(?is)(?:verilen|a\u015fa\u011f\u0131daki|asagidaki|\u015fu|su|bu|yukar\u0131daki|yukaridaki"
            r"|given|following|c[\u00fcu]mle(?:yi|si)?|met(?:ni|in)(?:i)?|paragraf(?:\u0131|i)?"
            r"|ingilizce|english|t\u00fcrk\u00e7e|turkce|italyanca|italian)",
            metin):
        return (None, hedef)
    return (metin, hedef)


_BELGE_CEVIRI_SIMDI = re.compile(
    r"(?is)\b(?:belge|dok[u\u00fc]man|dosya|pdf)"
    r"(?:y\u0131|yi|s\u0131|si|n\u0131n|nin|['\u2019]?[\u0131iu\u00fc])?(?![a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc])")
_BELGE_CEVIRI_SAYFA_RED = re.compile(
    r"(?is)\b(?:sayfa|sf\.?|page)\b|\b(?:tablo|\u015fekil|liste|resim)\w*")
_BELGE_CEVIRI_IPTAL_DESEN = re.compile(r"(?is)[\u00e7c]eviri\w*\s+(?:iptal|durdur)\w*")


def _parse_belge_ceviri_istegi(query: str) -> str | None:
    """'belgeyi t\u00fcrk\u00e7eye \u00e7evir' / 't\u00fcm belgeyi \u00e7evir' \u2192 hedef dil ad\u0131.

    2026-11-09 (ask_user B se\u00e7imi): sayfa sayfa \u00e7evirmek yerine belgenin
    tamam\u0131 arka planda yerel motorla \u00e7evrilir. 'sayfa' ge\u00e7en veya sayfa
    numaral\u0131 istekler None d\u00f6ner \u2014 onlar mevcut sayfa yollar\u0131na aittir.
    Dil belirtilmezse T\u00fcrk\u00e7e varsay\u0131l\u0131r (sayfa \u00e7evirisiyle ayn\u0131 kural).
    """
    if not query or len(query) > 200:
        return None
    lowered = tr_lower(query)
    if not re.search(r"(?is)\b(?:[\u00e7c]evir|translate)\b", lowered):
        return None
    if not _BELGE_CEVIRI_SIMDI.search(lowered):
        return None
    if _BELGE_CEVIRI_SAYFA_RED.search(lowered):
        return None
    dil, poz = None, -1
    for w, ad in _TRANSLATION_LANGUAGE_ALIASES.items():
        m = re.search(rf"\b{re.escape(w)}\b", lowered)
        if m and m.start() > poz:
            dil, poz = ad, m.start()
    return dil or "T\u00fcrk\u00e7e"


def _parse_belge_ceviri_iptali(query: str) -> bool:
    """'belge \u00e7evirisini iptal et' / '\u00e7eviriyi durdur' istekleri."""
    if not query or len(query) > 200:
        return False
    lowered = tr_lower(query)
    return bool(_BELGE_CEVIRI_IPTAL_DESEN.search(lowered))


def _parse_ceviri_devam(query: str) -> bool:
    """'çeviriye devam et' / 'çeviriyi sürdür' / 'kaldığın yerden devam et'."""
    if not query or len(query) > 200:
        return False
    lowered = tr_lower(query)
    return bool(re.search(
        r"(?:çeviri(?:ye|yi)?\s+(?:devam|sürdür)|kaldığın yerden devam)",
        lowered))


# ── Sistem sa\u011fl\u0131\u011f\u0131 paneli (2026-11-09 C) ────────────────────────────────
# "sistem sa\u011fl\u0131\u011f\u0131 (g\u00f6ster)" uygulaman\u0131n KEND\u0130 bile\u015fenlerini kastedar; belge
# ba\u011flaml\u0131 sorular (so\u011futma sistemi vb.) panele d\u00fc\u015fmesin diye 'sistem+durum'
# bi\u00e7imi yaln\u0131z eylem s\u00f6zc\u00fc\u011f\u00fcyle (g\u00f6ster/a\u00e7/raporla\u2026) ve belge kelimesi
# OLMADAN e\u015fle\u015fir.
_SAGLIK_ISTEK_DESENI = re.compile(
    r"(?is)\bsistem\w*\s+sa[\u011fg]l[\u0131i][k\u011fg]\w*"   # sistem sa\u011fl\u0131\u011f\u0131(n\u0131\u2026) — yumu\u015fama k\u2192\u011f dahil
    r"|\bsa[\u011fg]l[\u0131i]k\s*panel\w*"               # sa\u011fl\u0131k paneli(ni…)
    r"|\bsistem\s*denetim\w*")                            # sistem denetimi
_SAGLIK_DURUM_DESENI = re.compile(r"(?is)\bsistem\w*\s+durum\w*")
_SAGLIK_AKSIYON_DESENI = re.compile(
    r"(?is)\b(?:goster|g\u00f6ster|listele|rapor\w*|panel\w*|denetle|a\u00e7)\b")
_SAGLIK_BELGE_DESENI = re.compile(
    r"(?is)\b(?:belge|dok[u\u00fc]man|dosya|pdf|sayfa|metin|tablo|b\u00f6l[u\u00fc]m"
    r"|ba[s\u015f]l[\u0131i]k)\b")


def _parse_saglik_istegi(query: str) -> bool:
    """'sistem sa\u011fl\u0131\u011f\u0131n\u0131 g\u00f6ster' / 'sistem durumu' / 'sa\u011fl\u0131k paneli' istekleri."""
    if not query or len(query) > 120:
        return False
    lowered = tr_lower(query)
    if _SAGLIK_ISTEK_DESENI.search(lowered):
        return True
    if _SAGLIK_DURUM_DESENI.search(lowered):
        return bool(_SAGLIK_AKSIYON_DESENI.search(lowered)) \
            and not _SAGLIK_BELGE_DESENI.search(lowered)
    return False


# ── Notlar: vurgulama + not alma (2026-11-09 E) ────────────────────────
# 'not' k\u0131sa ve yayg\u0131n bir s\u00f6zc\u00fckt\u00fcr: 'noter/nota' gibi \u00e7ekimler d\u0131\u015ftar\u0131,
# ekle/sil/\u00e7evir/yan\u0131t eylemleri g\u00f6ster yoluna D\u00dc\u015eMEZ.
_NOT_KELIME_DESENI = re.compile(
    # not + (lar) + çekim kuyruğu (en uzundan kısaya): notu/notum/notumu/
    # notun/notunuz/notumuz/notları/notlarım/notlarımı/notların/notlarınız…
    # 'noter/nota' sessiz başladığından tutmaz.
    r"(?is)\bnot(?:lar)?(?:[\u0131i\u00fcu]m[\u0131i\u00fcu]z[\u0131i\u00fcu]?|[\u0131i\u00fcu]n[\u0131i\u00fcu]z[\u0131i\u00fcu]?"
    r"|[\u0131i\u00fcu]m[\u0131i\u00fcu]|[\u0131i\u00fcu]n[\u0131i\u00fcu]|[\u0131i\u00fcu]m"
    r"|[\u0131i\u00fcu]n[\u0131i\u00fcu]z|[\u0131i\u00fcu]n|[\u0131i\u00fcu])?\b")
_NOT_AKSIYON_RED = re.compile(
    r"(?is)\b(?:\u00e7evir|translate|ekle|ekleyin|sil|temizle|t\u00fcm\u00fcn\u00fc|"
    r"\u00e7[\u0131i]kar|\u00e7[\u0131i]kart|analiz|fihrist|dizin|\u00f6zetle|kar\u015f\u0131la\u015ft\u0131r|"
    r"eksik|yaz|haz\u0131rla|export|defter)\w*")
_NOT_GOSTER_AKSIYON = re.compile(
    r"(?is)\b(?:goster|g\u00f6ster|listele|a\u00e7|g\u00f6sterir|g\u00f6sterme)\b")
_NOT_HEPSI_DESENI = re.compile(r"(?is)\b(?:t\u00fcm|tum|b\u00fct\u00fcn|hepsi|t\u00fcm\u00fc)\b")
_NOT_SAYFA_DESENI = re.compile(
    r"(?is)(?:(\d{1,4})\s*\.?\s*sayfa(?:daki|dak[i\u0131]|da)?|sayfa\s+(\d{1,4}))"
    r"\s+not\w*")
_NOT_EKLE_DESENI = re.compile(
    r"(?is)^\s*not(?:\s*ekle)?\s*[:\uff1a]\s*(\S.*?)\s*$|^\s*not\s+ekle\s+(\S.*?)\s*$")
_NOT_TEMIZLE_DESENI = re.compile(
    r"(?is)\bnot\w*\b.*\b(?:temizle|hepsini\s+sil|t\u00fcm\u00fcn\u00fc\s+sil)\b")
_NOT_CEVIR_DESENI = re.compile(r"(?is)\b(?:\u00e7evir|translate)\b")


def _parse_not_goster(query: str) -> tuple | None:
    """'notlar\u0131m' / 'notlar\u0131m\u0131 g\u00f6ster' / '3. sayfadaki notlar\u0131m' / 't\u00fcm notlar\u0131m'.

    D\u00f6n\u00fc\u015f: ("aktif"|"hepsi", sayfa|None). 'aktif' = se\u00e7ili belge,
    'hepsi' = data/user/notlar alt\u0131ndaki t\u00fcm belgeler.
    """
    if not query or len(query) > 160:
        return None
    lowered = tr_lower(query)
    if not _NOT_KELIME_DESENI.search(lowered):
        return None
    if _NOT_AKSIYON_RED.search(lowered):
        return None
    sayfa = None
    _m = _NOT_SAYFA_DESENI.search(lowered)
    if _m:
        sayfa = int(_m.group(1) or _m.group(2))
    # İyelik biçimleri ('notum/notumuz/notlarımız/notlarım') tek başına
    # yeter; çıplak 'not/notu' yeterli değildir ('notu yaz' gibi cümleler).
    notlarim = re.search(
        r"(?is)\bnot(?:lar)?(?:[\u0131i\u00fcu]m[\u0131i\u00fcu]z[\u0131i\u00fcu]?|[\u0131i\u00fcu]n[\u0131i\u00fcu]z[\u0131i\u00fcu]?"
        r"|[\u0131i\u00fcu]m[\u0131i\u00fcu]|[\u0131i\u00fcu]n[\u0131i\u00fcu]z"
        r"|[\u0131i\u00fcu]m|[\u0131i\u00fcu]n)\b|\bnotlar\b", lowered) is not None
    aksiyon = _NOT_GOSTER_AKSIYON.search(lowered) is not None
    hepsi_keli = _NOT_HEPSI_DESENI.search(lowered) is not None
    if not (sayfa or aksiyon or notlarim or hepsi_keli):
        return None
    mod = "hepsi" if (hepsi_keli and not sayfa) else "aktif"
    return (mod, sayfa)


def _parse_not_ekle(query: str) -> str | None:
    """'not ekle: <metin>' / 'not: <metin>' / 'not ekle <metin>'."""
    if not query or len(query) > 600:
        return None
    _m = _NOT_EKLE_DESENI.match(query.strip())
    if not _m:
        return None
    metin = (_m.group(1) or _m.group(2) or "").strip()
    return metin[:500] or None


def _parse_not_temizle(query: str) -> bool:
    """'notlar\u0131m\u0131 temizle' / 'notlar\u0131m\u0131 t\u00fcm\u00fcn\u00fc sil' (aktif belge)."""
    if not query or len(query) > 120:
        return False
    lowered = tr_lower(query)
    if "ekle" in lowered:
        return False
    return bool(_NOT_KELIME_DESENI.search(lowered)
                and _NOT_TEMIZLE_DESENI.search(lowered))


def _parse_not_cevir(query: str) -> str | None:
    """'notlar\u0131m\u0131 t\u00fcrk\u00e7eye \u00e7evir' \u2192 hedef dil ad\u0131 (\u00e7evrimd\u0131\u015f\u0131 motor)."""
    if not query or len(query) > 160:
        return None
    lowered = tr_lower(query)
    if not _NOT_KELIME_DESENI.search(lowered):
        return None
    if "ekle" in lowered or not _NOT_CEVIR_DESENI.search(lowered):
        return None
    dil, poz = None, -1
    for w, ad in _TRANSLATION_LANGUAGE_ALIASES.items():
        m = re.search(rf"\b{re.escape(w)}\b", lowered)
        if m and m.start() > poz:
            dil, poz = ad, m.start()
    return dil or "T\u00fcrk\u00e7e"


# ── Kütüphane paneli (2026-11-09, aday 3) ────────────────────────────────────
_KUTUPHANE_ISTEK_DESENI = re.compile(
    # 'kütüphane(m)(yi göster)(açık)' / 'belgelerim(i göster)' / 'belge listesi' …
    r"(?is)\b(?:k\u00fct\u00fcphane\w*|belgelerim\w*|belge listesi\w*|belgeleri listele)\b")
_KUTUPHANE_ISTEK_RED = re.compile(
    r"(?is)\b(?:\u00e7evir|translate|\u00f6zetle|\u00f6zet|ekle|ekleyin|sil|temizle|t\u00fcm\u00fcn\u00fc|"
    r"kar\u015f\u0131la\u015ft\u0131r|fark|analiz|\u00e7[\u0131i]kar|yaz|haz\u0131rla|oku|sor|ara|kapat|"
    r"not|sayfa \d|export|indir)\w*")


def _parse_kutuphane_istegi(sorgu: str) -> bool:
    """'kütüphane' / 'belgelerim' / 'belge listesi' → True (kütüphane paneli)."""
    if not sorgu or len(sorgu) > 120:
        return False
    lowered = tr_lower(sorgu)  # aday-90o: I→ı (tr)
    if not _KUTUPHANE_ISTEK_DESENI.search(lowered):
        return False
    if _KUTUPHANE_ISTEK_RED.search(lowered):
        return False
    return True


# ── Çevrimdışı quiz (2026-11-09, aday 4) ────────────────────────────────────
_QUIZ_KELIME = re.compile(r"(?is)\bquiz\b")
_QUIZ_ADET_DESENI = re.compile(r"(?is)(\d{1,2})\s*soru")
_QUIZ_SAYFA_DESENI = re.compile(
    r"(?is)(?:sayfa\s+(\d{1,4})|(\d{1,4})\.\s*sayfa)")
_QUIZ_ISTEK_RED = re.compile(
    r"(?is)\b(?:\u00e7evir|translate|ekle|ekleyin|sil|\u00f6zetle|\u00f6zet|"
    r"kar\u015f\u0131la\u015ft\u0131r|analiz|\u00e7[\u0131i]kar|not|temizle|kapat|"
    r"export|indir|oku)\w*")


def _parse_quiz_istegi(sorgu: str):
    """'quiz oluştur' / '5 soruluk quiz' / '3. sayfadan quiz' → (adet, sayfa).

    Diğer her şey → None. adet/sayfa belirtilmediyse (None, None) döner.
    """
    if not sorgu or len(sorgu) > 160:
        return None
    lowered = tr_lower(sorgu)  # aday-90o: I→ı (tr)
    if not _QUIZ_KELIME.search(lowered):
        return None
    if _QUIZ_ISTEK_RED.search(lowered):
        return None
    m = _QUIZ_ADET_DESENI.search(lowered)
    adet = int(m.group(1)) if m else None
    ms = _QUIZ_SAYFA_DESENI.search(lowered)
    sayfa = int(ms.group(1) or ms.group(2)) if ms else None
    return adet, sayfa


# ── Yedekleme / geri yükleme (2026-11-09, aday 5) ───────────────────────────
_YEDEK_KELIME_DESENI = re.compile(
    r"(?is)\byedek\w*\b|\bgeri\s+y\u00fc[kg]le\w*\b")
_YEDEK_ISTEK_RED = re.compile(
    r"(?is)\b(?:\u00e7evir|translate|\u00f6zetle|\u00f6zet|kar\u015f\u0131la\u015ft\u0131r|analiz|"
    r"\u00e7[\u0131i]kar|temizle|kapat|not|export|indir|ekle|ekleyin)\w*|\bsil\b")


def _parse_yedek_istegi(sorgu: str) -> bool:
    """'yedek oluştur' / 'yedekle' / 'geri yükle' → True (yedekleme paneli).

    'sil/temizle/çevir…' eylem sözcükleri isteği reddeder (yedek silme
    bu panelin kapsamı değildir).
    """
    if not sorgu or len(sorgu) > 120:
        return False
    lowered = tr_lower(sorgu)  # aday-90o: I→ı (tr)
    if not _YEDEK_KELIME_DESENI.search(lowered):
        return False
    if _YEDEK_ISTEK_RED.search(lowered):
        return False
    return True


# ── Okuma konumu + yer imleri (2026-11-09, aday 6) ──────────────────────────
_IM_BAS_DESENI = re.compile(r"(?is)^\s*(?:yer\s+im\w*|im(?:lerim)?)\b")
_IM_KOK_DESENI = re.compile(r"(?is)\b(?:yer\s+im\w*|imlerim\w*|imleri|imim)\b")
_IM_SIL_DESENI = re.compile(
    r"(?is)\b(?:yer\s+im\w*|imlerim\w*|imleri)\b"
    r".*\b(?:sil|temizle|t\u00fcm\u00fcn\u00fc)\b")
_IM_GENEL_RED = re.compile(
    r"(?is)\b(?:\u00e7evir|translate|\u00f6zetle|\u00f6zet|kar\u015f\u0131la\u015ft\u0131r|analiz|"
    r"\u00e7[\u0131i]kar|export|indir|quiz|yedek|kapat)\w*")
_NOT_ONEKI = re.compile(r"(?is)^\s*not\b")
# Kişisiz biçimler ('yer imleri', 'yer imlerini') PDF'in GÖMÜLÜ yer imlerini
# listeleyen yerel disk aracının ('toc': listele/göster) komutlarıdır; kullanıcı
# yer imleri yalnız kişi-biçimlidir ('yer imlerim', 'imlerim', 'yer imimi…').
# Sonda harf yoklaması 'imlerim/imlerinin' gibi kişi biçimlerini dışlar.
_IM_DISK_ARACI_DESENI = re.compile(
    r"(?is)\byer\s+imleri(?:ni)?\b(?![a-z\u00e7\u011f\u0131\u00f6\u015f\u00fc])")


def _parse_im_ekle(sorgu: str):
    """'yer imi ekle: X' / 'yer imi: X' / 'im ekle X' → etiket ('' olabilir).

    ':' YA DA 'ekle/ekleyin/al' fiili zorunludur ('yer imleri' gibi liste
    sorguları ekle sayılmaz). 'not…' önekli satırlar not akışına aittir;
    etiketin kendisi 'temizle' bile olsa ekle önceliklidir.
    """
    if not sorgu or len(sorgu) > 200:
        return None
    if (_IM_GENEL_RED.search(sorgu) or _NOT_ONEKI.match(sorgu)):
        return None
    if not _IM_BAS_DESENI.match(sorgu):
        return None
    m1 = re.match(r"(?is)^\s*(?:yer\s+im\w*|im(?:lerim)?)\s*[:：]\s*(.*)$",
                  sorgu)
    if m1:
        return " ".join(m1.group(1).split())
    m2 = re.match(r"(?is)^\s*(?:yer\s+im\w*|im(?:lerim)?)\s+"
                  r"(?:ekleyin|ekle|al)\b[:：]?\s*(.*)$", sorgu)
    if m2:
        return " ".join(m2.group(1).split())
    return None


def _parse_im_goster(sorgu: str) -> bool:
    if not sorgu or len(sorgu) > 120:
        return False
    if (_IM_GENEL_RED.search(sorgu) or _IM_SIL_DESENI.search(sorgu)
            or _NOT_ONEKI.match(sorgu)):
        return False
    if _parse_im_ekle(sorgu) is not None:
        return False
    # Kişisiz 'yer imleri / yer imlerini (+ listele/göster)' disk aracına
    # bırakılır (aday-8 zincir düzeltmesi, 2026-11-09).
    if _IM_DISK_ARACI_DESENI.search(sorgu):
        return False
    return _IM_KOK_DESENI.search(sorgu) is not None


def _parse_im_sil(sorgu: str) -> bool:
    if not sorgu or len(sorgu) > 120:
        return False
    if _IM_GENEL_RED.search(sorgu) or _parse_im_ekle(sorgu) is not None:
        return False
    # 'ekle' fiili geçiyorsa etiket 'temizle/sil' bile olsa bu EKLE'dir.
    if re.search(r"(?is)\b(?:ekle|ekleyin)\b", sorgu):
        return False
    return _IM_SIL_DESENI.search(sorgu) is not None


# ── Terim s\u00f6zl\u00fc\u011f\u00fc \u00e7\u00f6z\u00fcmleyicileri (aday 8, 2026-11-09) ──────────
_TERIM_EKLE_BAS_DESENI = re.compile(
    r"(?is)^\s*terim\w*\s+(?:ekle\w*|al)\s*[:\uff1a]?\s*(.+)$")
_TERIM_IKILI_BAS_DESENI = re.compile(r"(?is)^\s*terim\s*[:\uff1a]\s*(.+)$")
_TERIM_SIL_DESENI = re.compile(
    r"(?is)\bterim\w*\b.{0,25}?\b(?:sil\w*|temizle\w*|t\u00fcm\u00fcn\u00fc|kald\u0131r\w*)\b")
_TERIM_GOSTER_DESENI = re.compile(
    r"(?is)\bterim\w*\b.{0,25}?\b(?:g\u00f6ster\w*|listele\w*|liste\w*|neler)\b"
    r"|\bterimlerim\w*\b")
_TERIM_GENEL_RED = re.compile(
    r"(?is)\b(?:\u00e7evir\w*|\u00f6zetle\w*|quiz|yedek\w*|kapat\w*"
    r"|anlam\w*|kar\u015f\u0131la\u015ft\u0131r\w*)\b")
_TERIM_NOT_ONEKI = re.compile(r"(?is)^\s*not\b")


def _parse_terim_ekle(sorgu: str):
    """'terim ekle: X = Y' \u2192 (X, Y); yoksa None."""
    if not sorgu or len(sorgu) > 200 or _TERIM_NOT_ONEKI.match(sorgu):
        return None
    m = (_TERIM_EKLE_BAS_DESENI.match(sorgu)
         or _TERIM_IKILI_BAS_DESENI.match(sorgu))
    if not m:
        return None
    govde = m.group(1)
    if "=" not in govde:
        return None
    terim, _, karsilik = govde.partition("=")
    terim = " ".join(terim.split()).strip('"“”\'')
    karsilik = " ".join(karsilik.split()).strip('"“”\'')
    if not terim or not karsilik or len(terim) > 60 or len(karsilik) > 60:
        return None
    return terim, karsilik


def _parse_terim_goster(sorgu: str) -> bool:
    if (not sorgu or len(sorgu) > 120 or _TERIM_GENEL_RED.search(sorgu)
            or _TERIM_NOT_ONEKI.match(sorgu)
            or _parse_terim_ekle(sorgu) is not None
            or _TERIM_SIL_DESENI.search(sorgu)):
        return False
    return _TERIM_GOSTER_DESENI.search(sorgu) is not None


def _parse_terim_sil(sorgu: str):
    """'terim sil: X' \u2192 X; 'terimleri sil/temizle' \u2192 True; yoksa None."""
    if (not sorgu or len(sorgu) > 120 or _TERIM_GENEL_RED.search(sorgu)
            or _TERIM_NOT_ONEKI.match(sorgu)
            or _parse_terim_ekle(sorgu) is not None):
        return None
    if not _TERIM_SIL_DESENI.search(sorgu):
        return None
    if re.search(r"(?is)\b(?:t\u00fcm\u00fcn\u00fc|temizle)\b", sorgu):
        return True
    m = re.search(r"(?is)\bterim\w*\s+(?:sil\w*|kald\u0131r\w*)\s*[:\uff1a]?\s*(.+)$",
                  sorgu)
    if m:
        terim = " ".join(m.group(1).split()).strip('"“”\'')
        if terim:
            return terim
    return True
