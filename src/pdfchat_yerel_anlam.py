"""Çevrimdışı mini anlama motoru (Zeyrek + spaCy, işlik: v1 tam zincir).

2026-11-09 ölçümleriyle şekillendi: Zeyrek ekli Türkçeyi kök+tür düzeyinde
çözer (``kitabımızdakilerden → kitap``, ~4 ms/kelime), ``xx_sent_ud_sm``
yalnız cümle bölümleme verir (``senter``; kısaltmada hata yapabilir). Bu
ikisiyle yazılan şey bir üretken dil modeli DEĞİL, deterministik bir NLU
katmanıdır: soru-tipi + slot çıkarma + kök-tabanlı hizalama ile belgeden
cümle seçer. Seçki üretmez; "teknik iyi, edebi değil" sınırı çeviri
işliğindekiyle aynıdır.

Tasarım sabitleri:
- Ağ erişimi YOKTUR; indirme yoktur; data klasörüne yazmaz (kod-only).
- Zeyrek/spaCy isteğe bağlıdır: lemmatizer gelmezse ek-soyma yedeği,
  spaCy gelmezse regex bölümleyici çalışır — motor asla çökmez.
- Zeyrek sorgu için önbellekli kullanılır (10-30 kelime → ~50 ms); belge
  cümlelerinde puanlama ucuz önek-eşleşmesiyledir (yumuşama varyantlarıyla),
  Zeyrek yalnız önek-aday token'lara, token başına bir kez ve ≤400 çağrı
  tavanıyla iner (aday 10; kitabımızdakilerden → kitap artık tam kök bulur).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from enum import Enum

from pdfchat_extract_summary import physical_pages

try:
    # Aday 10: Türkçe küçültme tek kaynaktan (İ/ı-i eşleşmesi).
    from merged_auxiliary_modules import tr_lower
except ImportError:  # tek başına çalıştırma yedeği
    def tr_lower(t: str) -> str:
        return (t or '').replace('\u0130', 'i').replace('I', '\u0131').lower().replace('i\u0307', 'i')

# ── Soru tipleri ────────────────────────────────────────────────────

class SoruTipi(str, Enum):
    NEDIR = "nedir"        # ne / nedir / ne demek / hangi
    KIM = "kim"            # kim / kimler
    NE_ZAMAN = "ne-zaman"  # ne zaman / hangi yıl / hangi tarih
    NEREDE = "nerede"      # nerede / hangi bölümde / hangi sayfada
    KAC = "kaç"            # kaç / ne kadar / yüzdesi / sayısı
    NASIL = "nasıl"        # nasıl / nasıl yapılır
    NEDEN = "neden"        # neden / niçin / nasıl olmuş da
    LISTE = "liste"        # listele / say / hangi ... hangi ...
    OZET = "özet"          # özetle / özeti
    GENEL = "genel"


_SORU_DESENLERI: tuple[tuple[SoruTipi, tuple[str, ...]], ...] = (
    (SoruTipi.OZET, (r"\bözet(le|ini)?\b", r"\bsummary\b")),
    (SoruTipi.NE_ZAMAN, (r"\bne\s+zaman\b", r"\bhangi\s+(yıl|tarih|dönem|ay)(da|de|ta|te|nın|nin|ın|in|ında|ünde)?\b",
                         r"\bkaç(ncı)?\s+yıl(da)?\b", r"\byılında\b", r"\bhangi\s+tarihte\b")),
    (SoruTipi.KAC, (r"\bkaç\b", r"\bne\s+kadar\b", r"\byüzdes[ii]\b", r"\bsayısı\b",
                    r"\btoplam\s+(sayısı|miktarı)\b", r"\boran[ıi]\b",
                    r"\bkaçıncı\s+(?!bölümde|bölümünde|sayfada|kısımda)\w+\b")),
    (SoruTipi.KIM, (r"\bkim(dir|ler)?\b", r"\bhangi\s+(kişi|yazar|araştırmacı)\b", r"\bkime\b", r"\bkimin\b")),
    (SoruTipi.NEREDE, (r"\bnerede\b", r"\bneresinde\b", r"\bhangi\s+(bölümde|bölümünde|sayfada|kısımda|bölümde)\b", r"\bkaçıncı\s+(bölümde|sayfada|kısımda)\b", r"\bnere\s+aratır\b")),
    (SoruTipi.NEDEN, (r"\bneden\b", r"\bnedeni\b", r"\bni[çc]in\b", r"\bhangi\s+nedenle\b", r"\bsebebi\b", r"\bne\s+sebeple\b")),
    (SoruTipi.NASIL, (r"\bnasıl\b", r"\bhangi\s+(yöntem|şekilde|yolla)\b")),
    (SoruTipi.LISTE, (r"\blistele\b", r"\bsay\s+bakalım\b", r"\bingele?\b", r"\bhangi\s+\w+\s+hangi\b",
                      r"\bsırala\b", r"\bliste\b")),
    (SoruTipi.NEDIR, (r"\bned[ii]r\b", r"\bne\s+demek(tir)?\b", r"\bne\s+anlama\s+gelir\b", r"\bkavram[ıi]\b")),
)


def soru_tipi(sorgu: str) -> SoruTipi:
    """Skorlu desen eşleşmesi: en çok imza bulan tip kazanır, eşitlikte öncelik sırası."""
    metin = tr_lower(sorgu or "")
    en_iyi, en_skor = SoruTipi.GENEL, 0
    for tip, desenler in _SORU_DESENLERI:
        skor = sum(1 for d in desenler if re.search(d, metin))
        if skor > en_skor:
            en_iyi, en_skor = tip, skor
    return en_iyi


# ── Slot çıkarma ────────────────────────────────────────────────────

_TARIH = re.compile(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b")
_YIL = re.compile(r"\b(19|20)\d{2}\b")
_YUZDE = re.compile(r"%\s*\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?\s*(?:yüzde|oran)\b")
_SAYI = re.compile(r"\b\d+(?:[.,]\d+)?\b")
# Düz kesme (') Türkçede ek ayırıcıdır (2020'de) — tırnak sınırı SAYILMAZ;
# yalnız çift tırnak ve kıvrık tek tırnak çiftleri eşleşir.
_TIRNAKLI = re.compile(r'["“]([^"“”]{2,120})["”]|‘([^’]{2,120})’')


def slotlar(sorgu: str) -> dict[str, list[str]]:
    """Sorgudaki sayılabilir bilgi parçaları: tarih, yıl, yüzde, sayı, tırnaklı."""
    metin = sorgu or ""
    return {
        "tarihler": _TARIH.findall(metin),
        "yillar": [m.group(0) for m in _YIL.finditer(metin)],
        "yuzdeler": [m.group(0).strip() for m in _YUZDE.finditer(metin)],
        "sayilar": [m.group(0) for m in _SAYI.finditer(metin)],
        "tirnakli": [(m.group(1) or m.group(2)).strip()
                     for m in _TIRNAKLI.finditer(metin)],
    }


# ── Kısaltma-koruyucu cümle bölümleme ───────────────────────────────

_KISALTMALAR = (
    "Dr", "Prof", "Doç", "Doc", "Av", "Müh", "Op", "Prş", "Cağ",
    "vb", "vs", "bkz", "say", "s", "çev", "der", "ed", "yay", "no",
    "Mr", "Mrs", "St", "Fig", "Eq", "approx",
)
# Maske = NOKTAYI SİLMEK (yabancı bir maske karakteri spaCy senter'da sınır
# sanılıyordu — 2026-11-09). Aday 10: bölme bitince maskelenen kısaltmanın
# ÖZGÜN metni (nokta + harf durumu) yer tutucudan geri konur; noktasız
# yazılan kısaltmaya dokunulmaz ('no 5' 'no. 5'e çevrilmez).
_ALT = "|".join(sorted((re.escape(k) for k in _KISALTMALAR), key=len, reverse=True))
# Aday 10: geri-yükleme yer-tutuculudur — eski desen her eşleşmeye nokta
# ekliyordu ('Tablo no 5'→'no. 5', '10 s'→'10 s.') ve re.I/re.U uyumsuzluğu
# 'NO.'un noktasını YUTUYORDU. Artık yalnız maskelenen özgün metin geri konur.
_YER_TUTUCU_RE = re.compile("\\ue000(\\d+)\\ue001")
_MASK_RE = re.compile(r"\b(" + _ALT + r")\.", re.I)
_CUMLE_BOL_REGEX = re.compile(r"(?<=[.!?…])\s+(?=[\"“'''(]?[A-ZÇĞİÖŞÜ0-9])")


def cumlelere_bol(metin: str, spacy_nlp=None) -> list[str]:
    """Cümle bölümleme; kısaltma noktaları silinerek korunur (spaCy
    'Dr.'i bölüyordu). Noktasız bölme sonrası noktalar geri eklenir."""
    metin = (metin or "").strip()
    if not metin:
        return []

    kayit: list[str] = []

    def _mask(icerik: str) -> str:
        def _yer_tutucuya(m):
            kayit.append(m.group(0))  # özgün biçim (nokta + harf durumu)
            return "\ue000" + str(len(kayit) - 1) + "\ue001"
        return _MASK_RE.sub(_yer_tutucuya, icerik)

    def _unmask(parcalar):
        return [_YER_TUTUCU_RE.sub(lambda m: kayit[int(m.group(1))], p).strip()
                for p in parcalar if p.strip()]

    if spacy_nlp is not None:
        try:
            doc = spacy_nlp(_mask(metin))
            return _unmask([s.text for s in doc.sents])
        except Exception:
            pass  # spaCy yedeği: regex bölücü
    return _unmask(_CUMLE_BOL_REGEX.split(_mask(metin)))


# ── Kök çıkarma (Zeyrek isteğe bağlı) ───────────────────────────────

_DURAK = frozenset(
    "ve veya ile için gibi ama fakat ancak daha çok az en bir bu şu o mi mı mu mü "
    "de da ki ne nasıl neden niçin kim nerede hangi kaç nedir the of in to a an and or "
    "is are was were what when where who how why".split()
)
# Aday 10: tek-harf ekler ve mükerrer daki/deki çıkarıldı (kitabı→kitab
# bozumu vardı); yumuşama kardeşleri _cumle_skoru tarafında eşleştirilir.
_EKLER = ("nın", "nin", "nun", "nün", "ları", "leri", "daki", "deki",
          "lardan", "lerden", "dan", "den", "tan", "ten", "ta", "te",
          "lar", "ler")


def _soyma(kelime: str) -> str:
    """Zeyrek yoksa kaba ek-soyma (yalnız sorgu hizalaması için yeterli)."""
    kok = kelime
    for _ in range(2):
        for ek in _EKLER:
            if len(kok) > 4 and kok.endswith(ek):
                kok = kok[: -len(ek)]
                break
    return kok


def kokleri_cikar(sorgu: str, lemmatizer=None, sozluk: dict[str, str] | None = None) -> list[str]:
    """Sorgu kökleri: stopword'süz; lemmatizer varsa Zeyrek (önbellekli)."""
    on_bellek = sozluk if sozluk is not None else {}
    kokler: list[str] = []
    for ham in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+", sorgu or ""):
        w = tr_lower(ham)
        if w in _DURAK or w.isdigit():
            continue
        if w in on_bellek:
            kok = on_bellek[w]
        else:
            try:
                kok = lemmatizer.get_stem(w) if lemmatizer is not None else _soyma(w)
            except Exception:
                kok = _soyma(w)
            kok = tr_lower(kok or w)
            on_bellek[w] = kok
        if kok not in kokler:
            kokler.append(kok)
    return kokler


# ── Hizalama ve cevap kompozisyonu ──────────────────────────────────

# Aday 10: ünsüz yumuşaması kardeşleri (kitap↔kitab). Yalnız ≥5 harflik
# öneklerde uygulanır; kısa köklerde at/ad karışmasını önler.
_YUMUSAT = str.maketrans("pçtk", "bcdğ")
_SERTLESTIR = str.maketrans("bcdğg", "pçtkk")


def _onek_kardesleri(onek: str) -> list[str]:
    """Önekin yumuşama/sertleşme varyantları; sıralı → deterministik."""
    kardesler = {onek, onek[:-1] + onek[-1:].translate(_YUMUSAT),
                 onek[:-1] + onek[-1:].translate(_SERTLESTIR)}
    return sorted(k for k in kardesler if k)


_BELGE_KOK_BUTCESI = 400  # belge tarafı Zeyrek çağrısı tavanı (maliyet sınırı)


def _belge_koku(token: str, lemmatizer, onbellek: dict, butce: list[int]) -> str:
    """Belge token'ının kökü — token başına bir kez, bütçe bitince yüzey formu."""
    hazir = onbellek.get(token)
    if hazir is not None:
        return hazir
    kok = token
    if butce[0] > 0:
        butce[0] -= 1
        try:
            kok = tr_lower(lemmatizer.get_stem(token) or token)
        except Exception:
            kok = token  # işçi sözleşmesi: her koşulda string döner
    onbellek[token] = kok
    return kok

@dataclass
class Anlam:
    sorgu: str
    tip: SoruTipi
    kokler: list[str]
    slot: dict = field(default_factory=dict)
    cumleler: list[str] = field(default_factory=list)


def anla(sorgu: str, lemmatizer=None, spacy_nlp=None,
         sozluk: dict[str, str] | None = None) -> Anlam:
    """Sorguyu yapısal çözümler: tip + kökler + slotlar + cümleler."""
    return Anlam(
        sorgu=sorgu or "",
        tip=soru_tipi(sorgu),
        kokler=kokleri_cikar(sorgu, lemmatizer=lemmatizer, sozluk=sozluk),
        slot=slotlar(sorgu),
        cumleler=cumlelere_bol(sorgu or "", spacy_nlp),
    )


# ── Okunaklı cümle seçimi (2026-12-15) ───────────────────────────
# Kısa gürültü parçaları (başlık artığı, içindekiler satırı) cevabı uzatır.
# Tek eşik: en az 4 kelime. Filtre hiç cümle bırakmazsa seçim filtresiz
# yapılır (kısa belgede davranış korunur). Skorlama değişmez.

_EN_AZ_KELIME = 4
_AYIRICI = "[…]"  # cümle-içi kırpma işareti (BM25 parça sınırı artığı)


def _cumle_temizle(cumle: str) -> str:
    """Cümleyi tek satır yapar; iç kırpma işaretini ve fazla boşluğu siler."""
    temiz = (cumle or "").replace(_AYIRICI, " ")
    return re.sub(r"\s+", " ", temiz).strip()


def _cumle_uygun_mu(cumle: str) -> bool:
    """Başlık artığı filtresi: en az 4 kelimeli cümle geçer."""
    return len(re.findall(r"\w+", cumle)) >= _EN_AZ_KELIME


_NEDEN_ISARETI = re.compile(r"\b(bu\s+yüzden|bu\s+nedenle|çünkü|nedeniyle|sebebiyle|dolayı|kaynaklı|yüzünden)\b")


def _cumle_skoru(cumle: str, anlam: Anlam, lemmatizer=None,
                 belge_kokleri: dict | None = None, butce: list[int] | None = None) -> float:
    """Kök-örüşü + tip-bonusu (ucuz: altı-cümle token'larıyla önek eşleşmesi).

    Aday 10: önek eşleşmesi ünsüz yumuşaması varyantlarıyla yapılır
    (kitabımızdakilerden ↔ kitap); aday token belge-önbellekli Zeyrek ile
    tam kök eşleşmesine yükselir (1.0), bütçe bitince/bulunamazsa 0.6 kalır.
    """
    dusuk = tr_lower(cumle)
    tokenlar = set(re.findall(r"[a-zçğıöşü0-9]+", dusuk))
    ortus = 0.0
    for kok in anlam.kokler:
        if kok in tokenlar:
            ortus += 1.0
            continue
        if len(kok) < 5:
            continue
        # Ekli belge biçimi: yumuşama kardeşi önekler üzerinden taranır (sıralı → deterministik).
        eslesme = 0.0
        for onek in _onek_kardesleri(kok[:5]):
            adaylar = sorted(t for t in tokenlar if t.startswith(onek))
            if not adaylar:
                continue
            eslesme = 0.6  # ekli biçim (sayfa/sayfalarındaki)
            if lemmatizer is not None:
                onbellek = belge_kokleri if belge_kokleri is not None else {}
                b = butce if butce is not None else [_BELGE_KOK_BUTCESI]
                for aday in adaylar:  # ilk tam kök eşleşmesi kazanır
                    if _belge_koku(aday, lemmatizer, onbellek, b) == kok:
                        eslesme = 1.0
                        break
            break
        ortus += eslesme
    if ortus == 0:
        return 0.0
    skor = ortus
    if anlam.tip is SoruTipi.NE_ZAMAN and (_TARIH.search(cumle) or _YIL.search(cumle)):
        skor += 3.0
    if anlam.tip is SoruTipi.KAC and (_YUZDE.search(cumle) or _SAYI.search(cumle)):
        skor += 2.5
    if anlam.tip is SoruTipi.NEDEN and _NEDEN_ISARETI.search(dusuk):
        # Neden işareti kök puanını ikiye katlar; tek başına puan vermez.
        # Böylece ilgisiz "çünkü" cümlesi ilgili cümlenin üstüne çıkamaz.
        skor += ortus
    if anlam.tip is SoruTipi.KIM and re.search(r"\b(Dr|Prof|Doç|Av|Müh)\.?\s+[A-ZÇĞİÖŞÜ]", cumle):
        skor += 2.0
    if anlam.tip is SoruTipi.NEDIR and re.search(r"\bbir\b[^.!?]{2,60}\b(dir|dır|tir|tır|dur|dür)\b", dusuk):
        skor += 1.5
    return skor


# ── Öğrenen puanlayıcı (varsa) ─────────────────────────────────────
# Model dosyası yoksa kurallı skor kullanılır. Dosya yenilenirse
# ortam değişkeni PDFCHAT_PUANLAYICI yolu gösterir; varsayılan
# bu modülün yanındaki pdfchat_puanlayici.json'dur.
try:
    from pdfchat_ogrenen_puanlayici import Puanlayici as _Puanlayici
    from pdfchat_ogrenen_puanlayici import erken_sayfa_ozelligi as _erken_sayfa
    from pdfchat_ogrenen_puanlayici import ozellikler as _ozellikler
except Exception:  # modül yoksa motor kurallı çalışır
    _Puanlayici = None  # type: ignore[assignment]

import os as _os
from pathlib import Path as _Path


def _puanlayici_yukle():
    if _Puanlayici is None:
        return None
    yol = _os.environ.get("PDFCHAT_PUANLAYICI")
    if not yol:
        yol = str(_Path(__file__).with_name("pdfchat_puanlayici.json"))
    return _Puanlayici.yukle(yol)


_PUANLAYICI = _puanlayici_yukle()


def _ortusme_vektor(cumle: str, anlam: Anlam) -> float:
    """Özellik için kök örtüşme adedi (lehçesiz, önekli; ucuz yol)."""
    dusuk = tr_lower(cumle)
    tokenlar = set(re.findall(r"[a-zçğıöşü0-9]+", dusuk))
    ortus = 0.0
    for kok in anlam.kokler:
        if kok in tokenlar:
            ortus += 1.0
            continue
        if len(kok) < 5:
            continue
        for onek in _onek_kardesleri(kok[:5]):
            if any(t.startswith(onek) for t in tokenlar):
                ortus += 0.6
                break
    return ortus


# ── aday-177: ayırt-edici kök sıralaması ────────────────────────────
# Gerçek-set teşhisi (dogrulama/puanlayici-gercek-katki-20261216.md):
# 25 çiftte çapa cümlesi aday kümesinde ama geride sıralanıyor; sorudaki
# genel kökler ('gör', 'iki', 'kitab') sıramayı bulandırıyor. Çözüm:
# nadir kökler ağırlıklanır (aday kümesi-üstü IDF), tırnak içi deyim
# ('kapalı sistem') ayrıca ödüllendirilir. Kurallı skor özellik olarak
# KORUNUR (puanlayıcı girdisi değişmez); yalnız sıra değişir.

_TIRNAK = re.compile(r"[\"'“”‘’]([^\"'“”‘’]{3,})[\"'“”‘’]")


def _kok_cumlede_mi(tokenlar: set[str], kok: str) -> bool:
    """Kök cümlede geçiyor mu (ucuz yol: birebir veya 5-önek kardeşi)."""
    if kok in tokenlar:
        return True
    if len(kok) < 5:
        return False
    for onek in _onek_kardesleri(kok[:5]):
        if any(t.startswith(onek) for t in tokenlar):
            return True
    return False


def _komsu_cumle_istek() -> bool:
    """Komşu cümle birleştirme kapısı (varsayılan AÇIK; ölçüm destekli).

    176 çiftlik gerçek sette semantik açık/kapalı ikisinde de ilk-madde
    kazancı doğrulandı (bkz. commit notu); ``PDFCHAT_ANLAM_KOMSU_CUMLE=0``
    ile kapatılır.
    """
    ham = _os.environ.get("PDFCHAT_ANLAM_KOMSU_CUMLE", "").strip().lower()
    return ham not in ("0", "false", "off", "no", "hayır", "hayir")


# ── aday-203: komşu-parça sınır birleşikleri ──
# 62 çapa-dışı çiftin sınıflandırmasında en büyük adreslenebilir sınıf çapanın
# PARÇA (paragraf) sınırını aşması: parça-içi komşu birleştirme aynı parçadaki
# ardışık cümleleri birleştirir, parça sınırını göremez. Kanal: top-40 parçasının
# aynı sayfadaki fiziksel komşu parçasıyla sınır cümleleri de birleşik aday olur
# (skor>0 şartıyla). 176-çift ölçümü: BASE %50,6 → AB %54,0 (+3,4 pn, her
# metrik iyileşti). Varsayılan AÇIK.
_KOMSU_PARCA_VARSAYILAN = True


def _komsu_parca_istek() -> bool:
    """PDFCHAT_KOMSU_PARCA: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_KOMSU_PARCA", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _KOMSU_PARCA_VARSAYILAN


# ── aday-203: uzatmalı bastırma ──
# Seçimde aynı sayfada "seçilen ⊂ yeni aday" yönü de bastırılıyordu: kısa
# bileşen önce seçildiğinde çapayı taşıyan uzun birleşik aday düşüyordu
# (biat s.20: birleşik skor=7,6, tam çapa EVET, ama bastırıldı). Uzatma kanalı
# yeni adayı düşürmek yerine seçileni YERİNDE uzatır (bütçe izin verirse).
# 176-çift ölçümü: BASE %50,6 → AB %54,0. Varsayılan AÇIK.
_UZAT_VARSAYILAN = True


def _uzat_istek() -> bool:
    """PDFCHAT_BASTIRMA_UZAT: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_BASTIRMA_UZAT", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _UZAT_VARSAYILAN


def _sira_bonusu_agirligi() -> float:
    """Deneysel aday-sırası bonusu ağırlığı (varsayılan 2).

    BM25 parça sırası (adayların geliş sırası) bileşiğe küçük azalan bir
    öncelik olarak eklenir: ``bonus / (1 + aday_sirasi)``. Env ile
    ``PDFCHAT_ANLAM_SIRA_BONUSU`` ile üstüne yazılabilir; 0 eski sırayı döner.
    Semantik açık (üretim yolu) ve kapalı ikisinde de hit@1/MRR kazancı
    doğrulandı; ilk-madde oranı değişmez.
    """
    try:
        return max(0.0, float(_os.environ.get("PDFCHAT_ANLAM_SIRA_BONUSU") or 2.0))
    except (TypeError, ValueError):
        return 2.0


def _ayirt_edici_sirala(adaylar: list[tuple[float, str, int]],
                        anlam: Anlam,
                        benzerlikler: list[float] | None = None
                        ) -> list[tuple[float, str, int]]:
    """Nadir kökleri ağırlıklandırıp adayları bileşik skorla sıralar.

    Bileşik = kurallı skor + 3·(ağırlıklı örtüşme oranı) + 2,5·tırnak-deyim
    (en çok 2 deyim) + aday-178'de W·semantic-benzerlik (verilirse).
    Ağırlık = log2(1 + N/(1+df)); df = kökün aday kümesindeki görülme
    adedi. Tamamen yerel ve deterministiktir; eşitlik bozumu sayfa
    numarasıdır (eski düzende olduğu gibi).
    """
    kokler = [k for k in anlam.kokler if len(k) >= 3]
    tokenlar_listesi = [
        set(re.findall(r"[a-zçğıöşü0-9]+", tr_lower(cumle)))
        for _skor, cumle, _sayfa in adaylar
    ]
    if not kokler:
        adaylar.sort(key=lambda x: (-x[0], x[2]))
        return adaylar
    adet = len(adaylar)
    agirliklar = []
    for kok in kokler:
        df = sum(1 for tk in tokenlar_listesi if _kok_cumlede_mi(tk, kok))
        agirliklar.append(math.log2(1.0 + adet / (1.0 + df)))
    toplam_agirlik = sum(agirliklar) or 1.0
    deyimler = []
    for ham in _TIRNAK.findall(anlam.sorgu):
        kelimeler = [w for w in re.findall(r"[a-zçğıöşü0-9]+", tr_lower(ham))
                     if len(w) >= 3]
        if kelimeler:
            deyimler.append(kelimeler)
    yenilenen: list[tuple[float, int, float, str]] = []
    w = _tip_w(anlam)  # aday-181: tip-koşullu sinyal ağırlığı
    for i, ((skor, cumle, sayfa_no), tokenlar) in enumerate(
            zip(adaylar, tokenlar_listesi, strict=True)):
        agirlikli = 0.0
        for kok, agirlik in zip(kokler, agirliklar, strict=True):
            if _kok_cumlede_mi(tokenlar, kok):
                agirlikli += agirlik
        deyim = 0
        for kelimeler in deyimler:
            if all(any(t.startswith(k[:5]) for t in tokenlar)
                   for k in kelimeler):
                deyim += 1
        bilesik = skor + 3.0 * (agirlikli / toplam_agirlik) + 2.5 * min(deyim, 2)
        if benzerlikler is not None:
            bilesik += w * benzerlikler[i]
        # Deneysel: BM25 parça sırası (adayların geliş sırası) bileşiğe küçük
        # azalan bir öncelik olarak katılabilir; varsayılan ağırlık 2'dir.
        bilesik += _sira_bonusu_agirligi() / (1.0 + i)
        yenilenen.append((bilesik, sayfa_no, skor, cumle))
    yenilenen.sort(key=lambda x: (-x[0], x[1]))
    return [(skor, cumle, sayfa) for _bilesik, sayfa, skor, cumle in yenilenen]


# ── aday-178: cümle-seviyesi semantic benzerlik (yerel, env-kapılı) ──
# Gerçek-set teşhisi (dogrulama/ilk-madde-aday177-20261216.md): kalan
# sıralama-kaçıntıları sözcüksel-boşluk sınıfı — çapanın ayırt-edici
# içeriği soruda geçmediği için kök-örtüşmesi onu öne alamıyor. Sinyal:
# soru ↔ aday-cümle kosinüsü (yerel MiniLM; motor embedding havuzundan
# paylaşılır). Model gelmezse/bozulursa sıralama bugünkü hâliyle birebir
# sürer (aday-66 ruhu). Ölçüm: tests/benchmark_anlam_semantik.py
# (KAPALI/AÇIK, 93 çiftlik gerçek altın set); ağırlık ölçümle sabitlendi.

_SEMANTIK_AGIRLIK = 4.0  # bileşiğe eklenen W·kosinüs (tarama: 4-5 eş-en-iyi, ≥8 geriliyor)
_SEMANTIK_VARSAYILAN = True  # ölçüm: tüm metrikler kesin-iyi, sıcak 0,06 sn/sorgu
_SEMANTIK_EN_COK = 12  # en çok ilk N adaya sinyal (gecikme-kesiti; None=tümü)

# ── aday-181: tip-koşullu W ──
# Tip-süpürmesi (4 koşum: off/W=2/4/6; tip-başına bağımsız — tipler çiftleri
# böler): sinyalin bazı tiplerde çektiği görüldü. KAC: sayı-bonusu (+2,5)
# sayı-taşıyan cümlelerin gürültülü benzerliğiyle çekişiyor → sinyal
# ilk-maddedeyi %70→%60 geriliyor (W=0 döndürüyor). KIM: unvan-deseni
# bonusu (+2,0) benzer çekişme giriyor (n=1; mekanizma-notlu). NASIL:
# W=4 ilk-maddedeyi %38→%25 geriliyor, W=2 ilk'i koruyup MRR +0,03.
# Diğer tiplerde W=4 en-iyisi (GENEL/NEDIR/NEDEN/LISTE/NE_ZAMAN).
_SEMANTIK_W_TIPI: dict = {
    SoruTipi.KAC: 0.0,
    SoruTipi.KIM: 0.0,
    SoruTipi.NASIL: 2.0,
}


def _tip_w(anlam: Anlam) -> float:
    """Tip-koşullu sinyal ağırlığı; tablo kapalıysa/bozuksa global W."""
    if not _tipi_w_istek():
        return _SEMANTIK_AGIRLIK
    try:
        return float(_SEMANTIK_W_TIPI.get(anlam.tip, _SEMANTIK_AGIRLIK))
    except Exception:
        return _SEMANTIK_AGIRLIK


def _tipi_w_istek() -> bool:
    """PDFCHAT_TIPI_W: açıkça 0 ise tablo kapalı (hepsi global W)."""
    ham = _os.environ.get("PDFCHAT_TIPI_W", "").strip().lower()
    return ham not in ("0", "false", "off", "no", "hayır", "hayir")

# ── aday-179: havuza vektör-kanalı ──
# 4e teşhisi: kalan ilk-madde kaçıntılarının kök-nedeni sözcüksel boşluk.
# Kanal: soru ↔ parça kosinüsü (yerel MiniLM, BM25'in ASLA görmediği parçaları
# aday havuzuna sokar) + cümle-seviyesi aday-178 sinyali sıralamayı taşır.
# aday-204: varsayılan AÇIK; yalnız BM25 top-40 sayfaları HARIÇ arar,
# yüksek taban (0.45) ile gürültü engellenir. top40-disi 23 çifti hedefler.
_HAVUZ_VEKTOR_VARSAYILAN = True
_VEKTOR_PARCA_ADEDI = 10
_VEKTOR_PARCA_BENZ_TABANI = 0.45
_VEKTOR_CUMLE_KESITI = 8

# ── aday-180: skor-0 tamamlama (kural-A) ──
# 4e teşhisinin kosu-tumu-elisti sınıfı (7 çift): çapa-parçası top-40'ta AMA
# çapayı oluşturan cümlelerin tamamı skor=0 — `skor > 0` şartı onları havuza
# sokmuyor. Kural-A: sorgu parçayı sözcüksel olarak bulduysa (parçada ≥1
# pozitif cümle), o parçanın skor-0 cümleleri de aday olur; sırayı aday-178
# sinyali taşır. Aday-179 dersi: ilgisiz parçalardan gelen skor-0 adaylar
# zarar veriyor — burada parça zaten sorguya sözcüksel olarak yakın.
_HAVUZ_SKOR0_VARSAYILAN = False  # ölçüm (benchmark_skor0_tamamla) sonrası sabitlenir
_SKOR0_CUMLE_KESITI = 8       # sinyal kesitine eklenen en fazla skor-0 cümle

# ── aday-187: sayfa-çapa kuyruğu (kural-B) ──
# aday186 EK-2/EK-3 ölçümü: 26 havuz-kaçağının 16'sında gold sayfa BM25
# sayfa-sırasında önde (12'si 1-16.) ama gold parçanın cümleleri tümüyle
# skor=0 — kural-A (≥1 pozitif-cümle şartı) hiç tetiklenmiyor; ayrıca
# get_top_chunks parça-düzeyi seçtiğinden gold parça top-40 dışında
# kalabiliyor. Kural-B: üst parçaların açtığı sayfalara ait, top-40'a
# girmemiş parçaların uygun cümleleri de skor-0 kuyruğa girsin.
# Varsayılan KAPALI: EK-3, skor-0 adayların sıralama-sinyalini zayıf buldu
# (mean-rank 4,41→4,69); değer ancak güçlü bir sıralayıcıyla (e5-rerank)
# birleşince beklenir.
_HAVUZ_SAYFA_CAPA_VARSAYILAN = False
_SAYFA_CAPA_SAYFA_ADEDI = 10   # üst parçaların ilk kaç sayfası açılır
_SAYFA_CAPA_CUMLE_KESITI = 8   # sinyal kesitine eklenen en fazla cümle

def _havuz_sayfa_capa_istek() -> bool:
    """PDFCHAT_HAVUZ_SAYFA_CAPA: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_HAVUZ_SAYFA_CAPA", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _HAVUZ_SAYFA_CAPA_VARSAYILAN


# ── aday-188: havuz-rerank (e5-large) ──
# faz-2 kanıtı (aday186 kaydı): aynı havuzda e5-large, MiniLM'in üst-10
# kesitini yeniden sıralayınca çapa-top1 %31→%59, mean-rank 4,4→2,0;
# maliyet yalnız üst-K gömme (1/40 tam-swap). Uygulama: puanlayıcı
# sonrası ilk-K uygun aday e5-kosinüsüyle yeniden sıralanır; kalan sıra
# korunur. Varsayılan KAPALI — model 2,24 GB, ~2,7 vektör/sn (pre-AVX2
# CPU); yerel model yoksa kanal sessizce devre dışı (ağ ASLA başlamaz).
_HAVUZ_RERANK_VARSAYILAN = False
_RERANK_KESIT_ADEDI = 5   # aday-190 süpürmesi: K=5, K=10'un sayfa-kazanımını
                          # aynen korur, ilk-madde bedelini yarıya indirir
                          # (44,1→46,2; taban 47,3) ve çapa-MRR'ı tabanın
                          # üstüne çıkarır (0,530>0,528). K=3 ilk-maddeyi
                          # aşar (48,4) ama hit@2 kazancını yitirir.
_E5_MODEL_ADI = "intfloat/multilingual-e5-large"
_E5_RERANK_KUTUSU: list = [None, "denenmedi"]   # [motor, durum]
_E5_OZBELLEK: dict[str, list[float]] = {}

# aday-190 kalıcı önbellek: e5 gömmeleri npz'de saklanır (MiniLM kasasıyla
# aynı desen; yer: model kasasının yanı). Anahtar düz metin — süreç-içi
# _E5_OZBELLEK'in tek-namespace davranışıyla aynı (sorgu ve passage aynı
# havuzda; aynı metin iki rolde kullanılmazsa çakışma yok). 'model' alanı
# uyuşmazsa önbellek tamamen yok sayılır. Hata her adımda sessiz-yok-sayar:
# önbellek hiçbir durumda rerank'ı bozamaz.
_E5_DISK_INDEKS: dict[str, int] = {}
_E5_DISK_V = None                       # np.ndarray (N, boyut) float32 | None
_E5_DISK_KUTUSU: list = [False, False]  # [yüklendi, kirli]


def _e5_onbellek_istek() -> bool:
    """PDFCHAT_E5_ONBELLEK: açıkça kapatılmadıysa açık (aday-190)."""
    ham = _os.environ.get("PDFCHAT_E5_ONBELLEK", "").strip().lower()
    return ham not in ("0", "false", "off", "no", "hayır", "hayir")


def _e5_onbellek_yolu() -> _Path:
    """Önbellek npz yolu: env yolu, yoksa model kasasının yanı."""
    yol = _os.environ.get("PDFCHAT_E5_ONBELLEK", "").strip()
    if yol and yol.lower() not in ("1", "true", "on", "evet"):
        return _Path(yol)
    return _Path(_e5_kasa_yolu()) / "goromme-onbellek-e5.npz"


def _e5_onbellek_yukle() -> None:
    """Disk önbelleğini süreç başına bir kez yükler; uyumsuzsa yok sayar."""
    if _E5_DISK_KUTUSU[0] or not _e5_onbellek_istek():
        return
    _E5_DISK_KUTUSU[0] = True
    global _E5_DISK_V
    try:
        import numpy as np
        yol = _e5_onbellek_yolu()
        if not yol.is_file():
            return
        kayit = np.load(yol, allow_pickle=False)
        if str(kayit["model"]) != _E5_MODEL_ADI:
            return
        vektorler = kayit["vektorler"]
        anahtarlar = kayit["anahtarlar"]
        if vektorler.ndim != 2 or len(anahtarlar) != len(vektorler):
            return
        _E5_DISK_V = vektorler.astype(np.float32)
        _E5_DISK_INDEKS.clear()
        for i, anahtar in enumerate(anahtarlar):
            _E5_DISK_INDEKS[str(anahtar)] = i
    except Exception:
        _E5_DISK_INDEKS.clear()
        _E5_DISK_V = None


def _e5_onbellek_kaydet() -> None:
    """Kirli önbelleği atomik yazar (tmp + replace); hata sessiz-yok-sayar."""
    if not _E5_DISK_KUTUSU[1] or not _e5_onbellek_istek():
        return
    if _E5_DISK_V is None or len(_E5_DISK_INDEKS) != len(_E5_DISK_V):
        return
    try:
        import numpy as np
        yol = _e5_onbellek_yolu()
        yol.parent.mkdir(parents=True, exist_ok=True)
        anahtarlar = np.array(list(_E5_DISK_INDEKS.keys()), dtype="U512")
        tmp = yol.with_name(yol.name + ".tmp")
        with open(tmp, "wb") as akis:   # np.savez yol-son-ekine güvenilmez
            np.savez(akis, model=np.array(_E5_MODEL_ADI),
                     anahtarlar=anahtarlar, vektorler=_E5_DISK_V)
        tmp.replace(yol)
        _E5_DISK_KUTUSU[1] = False
    except Exception:
        pass  # önbellek-yazımı isteğe-bağlı hız; disk-hatası skorlamayı etkilemez (aday-190)


def _e5_disk_ekle(ciftler: list[tuple[str, list[float]]]) -> None:
    """(metin, vektör) çiftlerini kalıcı katmana ekler ve kaydeder."""
    global _E5_DISK_V
    if not _e5_onbellek_istek() or not ciftler:
        return
    try:
        import numpy as np
        _e5_onbellek_yukle()
        yeni_metinler: list[str] = []
        yeni_satirlar: list = []
        for metin, v in ciftler:
            if metin in _E5_DISK_INDEKS or metin in yeni_metinler:
                continue
            yeni_metinler.append(metin)
            yeni_satirlar.append(np.asarray(v, dtype=np.float32))
        if not yeni_metinler:
            return
        blok = np.vstack(yeni_satirlar)
        onceki = 0 if _E5_DISK_V is None else _E5_DISK_V.shape[0]
        if _E5_DISK_V is None:
            _E5_DISK_V = blok
        elif blok.shape[1] == _E5_DISK_V.shape[1]:
            _E5_DISK_V = np.vstack((_E5_DISK_V, blok))
        else:
            return   # boyut uyuşmazlığı — önbellek yazılmaz
        for j, metin in enumerate(yeni_metinler):
            _E5_DISK_INDEKS[metin] = onceki + j
        _E5_DISK_KUTUSU[1] = True
        _e5_onbellek_kaydet()
    except Exception:
        pass  # önbelleğe-ekleme başarısız olsa da bu çağrının vektörleri hesaplandı (aday-190)

def _havuz_rerank_istek() -> bool:
    """PDFCHAT_HAVUZ_RERANK: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_HAVUZ_RERANK", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _HAVUZ_RERANK_VARSAYILAN

def _e5_yerel_mi() -> bool:
    """e5 modeli yerel kasada mı? (fastembed indirme denemesin — ağ-yok sözleşmesi)"""
    kasa = _os.environ.get("PDFCHAT_E5_KASA", "").strip()
    if not kasa:
        try:
            from pdfchat_models import system_dir
            kasa = str(system_dir() / "models" / "fastembed-e5")
        except Exception:
            kasa = str(_Path.home() / ".local/share/pdf-chat/data/system/models/fastembed-e5")
    kok = _Path(kasa)
    if not kok.is_dir():
        return False
    for snap in kok.glob("models--*/snapshots/*"):
        if (snap / "model.onnx").is_file():
            return True
    return False

def _e5_kasa_yolu() -> str:
    kasa = _os.environ.get("PDFCHAT_E5_KASA", "").strip()
    if kasa:
        return kasa
    try:
        from pdfchat_models import system_dir
        return str(system_dir() / "models" / "fastembed-e5")
    except Exception:
        return str(_Path.home() / ".local/share/pdf-chat/data/system/models/fastembed-e5")

def _e5_motoru():
    """e5-large fastembed motoru; bir kez kurulur, sonra asılır. Yoksa None."""
    if _E5_RERANK_KUTUSU[0] is not None:
        return _E5_RERANK_KUTUSU[0]
    if _E5_RERANK_KUTUSU[1] == "yok":
        return None
    try:
        if not _e5_yerel_mi():
            _E5_RERANK_KUTUSU[1] = "yok"
            return None
        from fastembed import TextEmbedding
        motor = TextEmbedding(model_name=_E5_MODEL_ADI,
                              cache_dir=_e5_kasa_yolu(), threads=4)
        _E5_RERANK_KUTUSU[0] = motor
        return motor
    except Exception:
        _E5_RERANK_KUTUSU[1] = "yok"   # bu süreçte yeniden denenmez
        return None

def _e5_benzerlikler(sorgu: str, cumleler: list[str]) -> list[float] | None:
    """Soru ↔ cümle e5-kosinüsleri. Önekler ZORUNLU — fastembed 0.7.4
    e5 öneklerini eklemediği için elle eklenir (aday186 EK bulgusu).
    aday-190: gömmeler kalıcı npz-önbelleğine de yazılır/okunur — sıcak
    koşumda motor-çağrısı kalmaz (yalnız kosinüs)."""
    motor = _e5_motoru()
    if motor is None or not cumleler:
        return None
    try:
        import numpy as np
        _e5_onbellek_yukle()

        def _al(metin: str):
            v = _E5_OZBELLEK.get(metin)
            if v is not None:
                return np.asarray(v, dtype=float)
            i = _E5_DISK_INDEKS.get(metin)
            if i is not None and _E5_DISK_V is not None and i < len(_E5_DISK_V):
                return _E5_DISK_V[i].astype(float)
            return None

        eksik_sorgu = _al(sorgu) is None
        eksikler = [c for c in cumleler if _al(c) is None]
        if eksik_sorgu:
            qv = list(motor.query_embed(["query: " + sorgu]))[0]
            _E5_OZBELLEK[sorgu] = [float(x) for x in qv]
        if eksikler:
            pv = list(motor.passage_embed(["passage: " + c for c in eksikler]))
            for c, v in zip(eksikler, pv, strict=True):
                _E5_OZBELLEK[c] = [float(x) for x in v]
        # aday-190: yenileri kalıcı katmana (hata burada sessiz-yok-sayar)
        yeni_ciftler: list[tuple[str, list[float]]] = []
        if eksik_sorgu and sorgu in _E5_OZBELLEK:
            yeni_ciftler.append((sorgu, _E5_OZBELLEK[sorgu]))
        for c in eksikler:
            v = _E5_OZBELLEK.get(c)
            if v is not None:
                yeni_ciftler.append((c, v))
        _e5_disk_ekle(yeni_ciftler)

        q = _al(sorgu)
        if q is None:
            return None
        q = q / (np.linalg.norm(q) or 1)
        sonuc: list[float] = []
        for c in cumleler:
            v = _al(c)
            if v is None:
                sonuc.append(0.0)   # olmamalı — eksikler üstte hesaplandı
                continue
            v = v / (np.linalg.norm(v) or 1)
            sonuc.append(float(q @ v))
        return sonuc
    except Exception:
        return None


def _havuz_skor0_istek() -> bool:
    """PDFCHAT_HAVUZ_SKOR0: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_HAVUZ_SKOR0", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _HAVUZ_SKOR0_VARSAYILAN


def _havuz_vektor_istek() -> bool:
    """PDFCHAT_HAVUZ_VEKTOR: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_HAVUZ_VEKTOR", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _HAVUZ_VEKTOR_VARSAYILAN


def _parca_vektorleri(indeks) -> tuple[list[str], object] | None:
    """İndeksin tüm parça-vektörleri; indeks-nesnesine bir kez hesaplanıp asılır.

    Kanal BM25 indeksinin kendi parça-korpusunu (_chunks/_page_map) kullanır —
    böylece parça-metni, BM25'in sıraladığı metinle birebir aynıdır. Motor
    yoksa None döner ve memo YAZILMAZ (model semantic indeks tarafından
    sonra yüklenirse kanal aynı oturumda devreye girebilsin).
    """
    ozet = getattr(indeks, "_aday179_parca_vektor_ozeti", None)
    if ozet is not None:
        return ozet
    chunklar = list(getattr(indeks, "_chunks", None) or [])
    if not chunklar:
        ozet: tuple[list[str], object] | None = ([], None)
        try:
            indeks._aday179_parca_vektor_ozeti = ozet
        except Exception:
            pass  # hatırlatıcı-ataşı kozmetik; boş-özet zaten döndü (aday-188)
        return ozet
    motor = _semantik_olcer()
    if motor is None:
        return None
    try:
        import numpy as np
        ham_vektorler = _vektorle(motor, chunklar)
        matris = np.stack([_birim_vektor(v) for v in ham_vektorler])
    except Exception:
        # Motor bayatlamış olabilir (havuz boşaltması): kutuyu boşalt; memo
        # yazılmadı — bir sonraki çağrı yeniden dener, bu çağrı kanalsız sürer.
        _OLCER_KUTUSU[0] = None
        _OLCER_KUTUSU[1] = False
        return None
    ozet = (chunklar, matris)
    try:
        indeks._aday179_parca_vektor_ozeti = ozet
    except Exception:
        pass  # hatırlatıcı-ataşı kozmetik; ozet zaten hesaplandı ve dönüyor (aday-188)
    return ozet


def _vektor_parcalar(indeks, anlam: Anlam,
                     adet: int = _VEKTOR_PARCA_ADEDI,
                     taban: float = _VEKTOR_PARCA_BENZ_TABANI,
                      exclude_pages: set[int] | None = None) -> list[tuple[float, int, str]]:
    """Soru ↔ tüm-parça kosinüsü ile en-yakın parçalar (BM25'ten bağımsız kanal).

    Dönüş: [(parça-benzerliği, 0-tabanlı-sayfa, parça-metni)] — benzerlik
    azalan; tabanın altındakiler elenir. Indeks parça-korpusu taşımiyorsa
    veya motor yoksa boş liste (kurallı yol aynen sürer).
    """
    ozet = _parca_vektorleri(indeks)
    if not ozet:
        return []
    chunklar, matris = ozet
    if not chunklar or matris is None:
        return []
    motor = _semantik_olcer()
    if motor is None:
        return []
    try:
        import numpy as np
        sorgu_v = _birim_vektor(_vektorle(motor, [anlam.sorgu])[0])
        benzerlikler = matris @ sorgu_v
        sayfa_map = getattr(indeks, "_page_map", None) or []
        adet = max(0, min(int(adet), len(chunklar)))
        en_iyiler = np.argsort(-benzerlikler)[:adet]
        sonuc: list[tuple[float, int, str]] = []
        for i in en_iyiler:
            i = int(i)
            benz = float(benzerlikler[i])
            if benz < taban:
                continue
            sayfa0 = int(sayfa_map[i]) if i < len(sayfa_map) else 0
            if exclude_pages and (sayfa0 + 1) in exclude_pages:
                continue
            sonuc.append((benz, sayfa0, chunklar[i]))
        return sonuc
    except Exception:
        return []


def _yerel_model_var() -> bool:
    """Yerel embedding modeli indirilebilir mi? Ağ-erişimi ASLA başlatmaz.

    Kapı: fastembed önbelleğinde models--* dizini veya AppImage gömülü
    kopyası. Yoksa motor hiç kurulmaz — offline yolun ağ-yok sözleşmesi
    korunur (fastembed'in sessiz-indirme denemesi devreye girmez).
    """
    try:
        if _os.environ.get("PDFCHAT_BUNDLED_FASTEMBED"):
            return True
        from pdfchat_models import fastembed_dir
        return any(fastembed_dir().glob("models--*"))
    except Exception:
        return False

_OLCER_KUTUSU: list = [None, False]  # [paylaşımlı motor|None, denendi-mi]


def _semantik_istek() -> bool:
    """PDFCHAT_ANLAM_SEMANTIK: açıkça 0 ise kapalı, 1 ise açık, unset → varsayılan."""
    ham = _os.environ.get("PDFCHAT_ANLAM_SEMANTIK", "").strip().lower()
    if ham in ("0", "false", "off", "no", "hayır", "hayir"):
        return False
    if ham in ("1", "true", "on", "evet"):
        return True
    return _SEMANTIK_VARSAYILAN


def _semantik_olcer():
    """Paylaşımlı yerel embedding motoru; kurulamazsa None (tembel, tek kurulum).

    Kapı her çağrıda yeniden bakılır (ucuz stat): model semantic indeks
    tarafından SONRA yüklenirse sinyal o oturumda da devreye girer. Kurulum
    başarısızlığı (paket yok vb.) bir kez önbelleklenir — sorgu başına
    yeniden-deneme fırtınası olmaz.
    """
    if not _semantik_istek() or not _yerel_model_var():
        return None
    if _OLCER_KUTUSU[1]:
        return _OLCER_KUTUSU[0]
    _OLCER_KUTUSU[1] = True
    try:
        from pdfchat_models import fastembed_kwargs
        from pdfchat_embedding_pool import acquire_embedding
        from pdfchat_semantic_compat import embedding_identity
        from fastembed import TextEmbedding

        # Uygulama yüklüyse aynı thread ayarı → aynı havuz anahtarı →
        # semantic indeksle TEK model kopyası paylaşılır.
        threads = None
        try:
            from pdf_chat_app_v44 import _embedding_settings
            threads = _embedding_settings()[0]
        except Exception:
            threads = None
        motor, _kimlik = acquire_embedding(
            TextEmbedding, fastembed_kwargs(threads=threads),
            lambda m: embedding_identity(m, recipe_source="aday178-anlam"))
        _OLCER_KUTUSU[0] = motor
    except Exception:
        _OLCER_KUTUSU[0] = None  # fastembed yok/bozuk: kurallı yol sessizce sürer
    return _OLCER_KUTUSU[0]


def _vektorle(motor, metinler: list[str]) -> list:
    """Motorun toplu gömmesi; test dikişi (benchmark disk-önbelleği sarar)."""
    return list(motor.embed(metinler))


def _birim_vektor(v):
    import numpy as np
    v = np.asarray(v, dtype=float)  # dikiş liste döndürse de çalışsın
    d = float(np.linalg.norm(v))
    return v / d if d > 0.0 else v


def _semantik_benzerlikler(sorgu: str, cumleler: list[str],
                           oncelik: list[int] | None = None) -> list[float] | None:
    """Soru ↔ cümle kosinüsleri (0'a kırpılmış); motor yoksa/bozuksa None.

    Gecikme-kesiti: öncelik verilmedikçe yalnız ilk _SEMANTIK_EN_COK aday
    gömülür (kalanlar 0 alır — sıralamada etiketsiz kalır, öne çıkmaz).
    aday-179: ``oncelik`` verilirse kesit o indekslerden seçilir (havuza
    vektör-kanalının adayları havuz-sırasının sonunda olduklarından ilk-N
    kesiti onları hiç göremezdi); dönen liste yine girdi-sırasıyla hizalı.
    Sinyal başlığı düzeltir; kuyruğa model-yükü bindirmez.
    """
    if not cumleler:
        return None
    motor = _semantik_olcer()
    if motor is None:
        return None
    try:
        sinir = (len(cumleler) if _SEMANTIK_EN_COK is None
                 else min(_SEMANTIK_EN_COK, len(cumleler)))
        if oncelik is None:
            kesit_i = list(range(sinir))
        else:
            kesit_i = [i for i in oncelik
                       if isinstance(i, int) and 0 <= i < len(cumleler)]
            kesit_i = list(dict.fromkeys(kesit_i))  # yinelenen gömme yapma
        vektorler = _vektorle(motor, [sorgu] + [cumleler[i] for i in kesit_i])
        sorgu_v = _birim_vektor(vektorler[0])
        sonuc = [0.0] * len(cumleler)
        for j, v in enumerate(vektorler[1:]):
            benzerlik = float(_birim_vektor(v) @ sorgu_v)
            sonuc[kesit_i[j]] = benzerlik if benzerlik > 0.0 else 0.0
        return sonuc
    except Exception:
        # Motor bayatlamış olabilir (havuz boşaltması): kutuyu boşalt; bir
        # sonraki çağrı yeniden kursun. Bu çağrı kurallı sırayla sürer.
        _OLCER_KUTUSU[0] = None
        _OLCER_KUTUSU[1] = False
        return None


def hizala_cevap(anlam: Anlam, pdf_text: str, total_pages: int, *,
                bm25_index=None, max_chars: int = 2400, lemmatizer=None
                ) -> tuple[str, list[int]] | None:
    """Soru-tipine göre hizalanmış cümle seçkisi; boş belge/ortuşte None.

    BM25 varsa en benzer paragraflardan, yoksa tüm sayfalardan cümle
    taranır; seçim tamamen yerel ve deterministiktir. Aday 10: belge
    tarafı kökü YALNIZ önek-aday token'lar için, ≤400 Zeyrek çağrısı
    tavanıyla ve token başına bir kez yapılır (maliyet eski 'yalnız
    sorgu' düzeniyle aynı mertebede kalır).
    """
    belge_kokleri: dict = {}
    belge_butcesi = [_BELGE_KOK_BUTCESI]
    metin = (pdf_text or "").strip()
    if not metin or not anlam.kokler:
        return None
    budce = max(400, int(max_chars))
    adaylar: list[tuple[float, str, int]] = []  # (skor, cümle, sayfa_no)
    skor0_baslangic = 0
    skor0_aday_adedi = 0
    if bm25_index is not None:
        try:
            satirlar = bm25_index.get_top_chunks(anlam.sorgu, 40)
        except Exception:
            satirlar = []
        # aday-180: kural-A — parça-bazlı skor-0 toplama (kuyruğa eklenecek)
        skor0_toplanan: list[tuple[float, str, int]] = []
        komsu_adaylar: list[tuple[float, str, int]] = []
        for satir in satirlar:
            sayfa_no = int(satir[1]) + 1  # 0-tabanlı sayfa indeksi → fiziksel no
            pozitif_var = False
            parca_skor0: list[tuple[float, str, int]] = []
            parca_cumleler = list(cumlelere_bol(str(satir[3])))
            for sira, cumle in enumerate(parca_cumleler):
                skor = _cumle_skoru(cumle, anlam, lemmatizer, belge_kokleri, belge_butcesi)
                if skor > 0:
                    adaylar.append((skor, cumle, sayfa_no))
                    pozitif_var = True
                elif _havuz_skor0_istek() and _cumle_uygun_mu(_cumle_temizle(cumle)):
                    parca_skor0.append((skor, cumle, sayfa_no))
                # Çapa-sınır sınıfı: çapa iki ardışık cümleye bölünmüşse birleşik
                # aday tek maddede çapayı taşır. Birleşikler tek cümlelerin
                # sırasını bozmayacak şekilde kuyruğa toplanır; kapı kapalıyken
                # davranış aynıdır.
                if _komsu_cumle_istek() and sira + 1 < len(parca_cumleler):
                    birlesik = cumle + " " + parca_cumleler[sira + 1]
                    b_skor = _cumle_skoru(birlesik, anlam, lemmatizer,
                                          belge_kokleri, belge_butcesi)
                    if b_skor > 0:
                        komsu_adaylar.append((b_skor, birlesik, sayfa_no))
                        pozitif_var = True
                # aday-206: üçlü pencere — pencere teşhisinde 21 skorlu-ama-
                # oluşmamış çapanın çoğu üç ardışık cümleye yayılmıştı;
                # ikili pencere bunlara erişmiyor.
                if _komsu_cumle_istek() and sira + 2 < len(parca_cumleler):
                    uclu = (cumle + " " + parca_cumleler[sira + 1]
                            + " " + parca_cumleler[sira + 2])
                    u_skor = _cumle_skoru(uclu, anlam, lemmatizer,
                                          belge_kokleri, belge_butcesi)
                    if u_skor > 0:
                        komsu_adaylar.append((u_skor, uclu, sayfa_no))
                        pozitif_var = True
            if pozitif_var:
                skor0_toplanan.extend(parca_skor0)
        # aday-203: komşu-parça sınır birleşikleri — çapa paragraf sınırını
        # aştığında (parça-içi birleştirmenin erişemediği sınıf) aynı sayfadaki
        # fiziksel komşu parçaların sınır cümleleri de tek aday olur.
        if _komsu_parca_istek():
            try:
                page_map = list(getattr(bm25_index, "_page_map", None) or [])
                chunklar = list(getattr(bm25_index, "_chunks", None) or [])
                if page_map and chunklar:
                    gorunen = {(s, _cumle_temizle(c2)) for _x, c2, s in adaylar}
                    gorunen |= {(s, _cumle_temizle(c2)) for _x, c2, s in komsu_adaylar}
                    top_idx = sorted({int(satir[0]) for satir in satirlar})
                    for i in top_idx:
                        for j in (i - 1, i + 1):
                            if not (0 <= j < len(page_map)) or page_map[j] != page_map[i]:
                                continue
                            a, b = (i, j) if j == i + 1 else (j, i)
                            if a >= len(chunklar) or b >= len(chunklar):
                                continue
                            a_cumleler = list(cumlelere_bol(str(chunklar[a])))
                            b_cumleler = list(cumlelere_bol(str(chunklar[b])))
                            if not a_cumleler or not b_cumleler:
                                continue
                            # aday-206: 2+1 / 1+2 sınır pencereleri de dene
                            # (çapa sınırın iki yanında 2+1 ya da 1+2 dağılabilir)
                            sinir_pencereleri = [a_cumleler[-1] + " " + b_cumleler[0]]
                            if len(a_cumleler) >= 2:
                                sinir_pencereleri.append(
                                    a_cumleler[-2] + " " + a_cumleler[-1]
                                    + " " + b_cumleler[0])
                            if len(b_cumleler) >= 2:
                                sinir_pencereleri.append(
                                    a_cumleler[-1] + " " + b_cumleler[0]
                                    + " " + b_cumleler[1])
                            sayfa_b = int(page_map[b]) + 1
                            for birlesik in sinir_pencereleri:
                                anahtar = (sayfa_b, _cumle_temizle(birlesik))
                                if anahtar in gorunen:
                                    continue
                                b_skor = _cumle_skoru(birlesik, anlam, lemmatizer,
                                                      belge_kokleri, belge_butcesi)
                                if b_skor > 0:
                                    komsu_adaylar.append((b_skor, birlesik, sayfa_b))
                                    gorunen.add(anahtar)
            except Exception:
                pass  # kanal asla hizalamayı çökertmez (skor0/vektör kanallarıyla aynı)
        adaylar.extend(komsu_adaylar)
        if skor0_toplanan:
            gorunen = {(sayfa, _cumle_temizle(c)) for _s, c, sayfa in adaylar}
            skor0_baslangic = len(adaylar)
            for skor, cumle, sayfa_no in skor0_toplanan:
                if (sayfa_no, _cumle_temizle(cumle)) in gorunen:
                    continue  # parça-içi yinelenen cümle tek aday
                gorunen.add((sayfa_no, _cumle_temizle(cumle)))
                adaylar.append((skor, cumle, sayfa_no))
                skor0_aday_adedi += 1
    # aday-179: havuza vektör-kanalı — BM25'in sıralayamadığı sözcüksel-
    # boşluk parçalarını soru↔parça kosinüsüyle havuza sokar. BM25 adayları
    # önce puanlanır (bütçe-sırası korunur); kanal adayları skor=0 ile de
    # girer, sırayı aday-178 sinyali (W·kosinüs) taşır. Yinelenen cümleler
    # (aynı sayfa+metin) BM25 lehine elenir.
    vektor_aday_adedi = 0
    vektor_baslangic = len(adaylar)
    if bm25_index is not None and _havuz_vektor_istek():
        try:
            # BM25 top-40 sayfalarını hariç tut (dilüvasyon engelleme)
            bm25_sayfalar = {int(satir[1]) + 1 for satir in satirlar}
            vektor_parcalar = _vektor_parcalar(bm25_index, anlam, exclude_pages=bm25_sayfalar)
        except Exception:
            vektor_parcalar = []
        if vektor_parcalar:
            gorunen = {(int(satir[1]) + 1, _cumle_temizle(cumle))
                       for satir in satirlar for cumle in cumlelere_bol(str(satir[3]))}
            for _parca_benz, sayfa0, parca in vektor_parcalar:
                sayfa_no = int(sayfa0) + 1
                for cumle in cumlelere_bol(str(parca)):
                    if (sayfa_no, _cumle_temizle(cumle)) in gorunen:
                        continue
                    gorunen.add((sayfa_no, _cumle_temizle(cumle)))
                    skor = _cumle_skoru(cumle, anlam, lemmatizer, belge_kokleri, belge_butcesi)
                    adaylar.append((skor, cumle, sayfa_no))
                    vektor_aday_adedi += 1
    # aday-187: sayfa-çapa kuyruğu (kural-B) — üst parçaların açtığı
    # sayfalara ait, top-40'a girmemiş parçaların uygun cümleleri skor-0
    # kuyruğa girer (tümü-skor-0 gold-parça sınıfı; aday186 EK-2/EK-3).
    # Yinelenen cümleler (aynı sayfa+metin) elenir; blok yalnız kapı
    # açıkken çalışır, varsayılan KAPALI.
    sayfa_capa_adedi = 0
    sayfa_capa_baslangic = len(adaylar)
    if bm25_index is not None and _havuz_sayfa_capa_istek() and satirlar:
        try:
            # v2: mihnek sayfa-düzeyi toplam skor — geniş parça-listesi
            # (üst-120) sayfa-başı toplanır; en-yüksek toplamlı ilk-10 sayfa
            # açılır (gold sayfa parça-düzeyi top-40'ta olmasa da görünür;
            # aday186 EK-2'deki sayfa-bulgu bu toplam skordandır).
            genis = bm25_index.get_top_chunks(anlam.sorgu, 120)
            sayfa_skor: dict[int, float] = {}
            for satir in genis:
                s0 = int(satir[1])
                skor = float(satir[2]) if len(satir) > 2 else 0.0
                sayfa_skor[s0] = sayfa_skor.get(s0, 0.0) + skor
            ust_sayfalar = [s0 for s0, _ts in
                            sorted(sayfa_skor.items(),
                                   key=lambda kv: (-kv[1], kv[0]))
                            ][:_SAYFA_CAPA_SAYFA_ADEDI]
            ust_kume = set(ust_sayfalar)
            page_map = getattr(bm25_index, "_page_map", None) or []
            chunklar = list(getattr(bm25_index, "_chunks", None) or [])
            top40_parca = {(int(satir[1]), str(satir[3])) for satir in satirlar}
            gorunen = {(int(satir[1]) + 1, _cumle_temizle(c))
                       for satir in satirlar for c in cumlelere_bol(str(satir[3]))}
            gorunen |= {(s, _cumle_temizle(c)) for _sk, c, s in adaylar}
            for i, sayfa0 in enumerate(page_map):
                if sayfa0 not in ust_kume:
                    continue
                parca = str(chunklar[i]) if i < len(chunklar) else ""
                if (sayfa0, parca) in top40_parca:
                    continue  # top-40'taki parçalar zaten işlendi
                for cumle in cumlelere_bol(parca):
                    if (int(sayfa0) + 1, _cumle_temizle(cumle)) in gorunen:
                        continue
                    gorunen.add((int(sayfa0) + 1, _cumle_temizle(cumle)))
                    if _cumle_skoru(cumle, anlam, lemmatizer,
                                    belge_kokleri, belge_butcesi) > 0:
                        continue  # pozitifler zaten genel akışta aday
                    if not _cumle_uygun_mu(_cumle_temizle(cumle)):
                        continue
                    adaylar.append((0, cumle, int(sayfa0) + 1))
                    sayfa_capa_adedi += 1
        except Exception:
            sayfa_capa_adedi = 0  # kanal asla hizalamayı çökertmez
    if not adaylar:
        try:
            sayfalar = physical_pages(metin, total_pages)
        except Exception:
            sayfalar = metin.split("\f")
        for no, sayfa in enumerate(sayfalar, start=1):
            for cumle in cumlelere_bol(sayfa):
                skor = _cumle_skoru(cumle, anlam, lemmatizer, belge_kokleri, belge_butcesi)
                if skor > 0:
                    adaylar.append((skor, cumle, no))
    if not adaylar:
        return None
    if anlam.tip is SoruTipi.NEDEN:
        # Neden cevabı kısa olmalı: yalnız neden işaretli cümleler kalır.
        # Filtre puandan bağımsızdır; öğrenen puanlama bundan sonra
        # yalnız bu küme içinde sıralar. İşaretli yoksa filtre geri alınır.
        ilgili = [a for a in adaylar if _NEDEN_ISARETI.search(tr_lower(a[1]))]
        if ilgili:
            adaylar = ilgili
    # aday-178: cümle-seviyesi semantic sinyal (env-kapılı; motor yoksa
    # None → sıralama bugünkü hâliyle birebir). aday-177 ile aynı ilke:
    # yalnız SIRA değişir, puanlayıcı özellikleri korunur.
    benzerlikler = None
    if _semantik_istek():
        try:
            # aday-179/180: kuyruk-kanalı adayları (skor-0 tamamlama, vektör-
            # kanalı) havuzun sonunda; ilk-N kesiti onları hiç göremezdi →
            # kesit önceliği: pozitif ilk-N + her kuyruk-grubundan ilk-K.
            oncelik = None
            kuyruk_gruplari = []
            if _havuz_skor0_istek() and skor0_aday_adedi:
                kuyruk_gruplari.append((skor0_baslangic, skor0_aday_adedi,
                                        _SKOR0_CUMLE_KESITI))
            if _havuz_vektor_istek() and vektor_aday_adedi:
                kuyruk_gruplari.append((vektor_baslangic, vektor_aday_adedi,
                                        _VEKTOR_CUMLE_KESITI))
            if _havuz_sayfa_capa_istek() and sayfa_capa_adedi:
                kuyruk_gruplari.append((sayfa_capa_baslangic, sayfa_capa_adedi,
                                        _SAYFA_CAPA_CUMLE_KESITI))
            if kuyruk_gruplari:
                pozitif_toplam = len(adaylar) - (skor0_aday_adedi + vektor_aday_adedi
                                                 + sayfa_capa_adedi)
                oncelik = list(range(min(_SEMANTIK_EN_COK
                                         if _SEMANTIK_EN_COK is not None
                                         else pozitif_toplam, pozitif_toplam)))
                for bas, adet, kesit in kuyruk_gruplari:
                    oncelik += list(range(bas, bas + adet))[:kesit]
            benzerlikler = _semantik_benzerlikler(
                anlam.sorgu, [_cumle_temizle(a[1]) for a in adaylar],
                oncelik=oncelik)
        except Exception:
            benzerlikler = None  # sinyal katmanı asla hizalamayı çökertmez
        if benzerlikler is not None and len(benzerlikler) != len(adaylar):
            benzerlikler = None  # savunma: uzunluk uyuşmazsa sinyal yok
    # aday-177: aday kümesi yeterince büyükse (≥8) ayırt-edici kök
    # sıralaması uygulanır; küçük derlemlerde eski kuralı sıra korunur.
    if len(adaylar) >= 8 and len(anlam.kokler) >= 2:
        adaylar = _ayirt_edici_sirala(adaylar, anlam, benzerlikler)
    elif benzerlikler is not None:
        w_kucuk = _tip_w(anlam)  # aday-181: tip-koşullu sinyal ağırlığı
        sira_agirlik = _sira_bonusu_agirligi()
        esli = [(skor + w_kucuk * benz + sira_agirlik / (1.0 + i), sayfa_no, cumle)
                for i, ((skor, cumle, sayfa_no), benz)
                in enumerate(zip(adaylar, benzerlikler, strict=True))]
        esli.sort(key=lambda x: (-x[0], x[1]))
        adaylar = [(skor, cumle, sayfa_no)
                   for skor, sayfa_no, cumle in esli]
    else:
        adaylar.sort(key=lambda x: (-x[0], x[2]))
    if _PUANLAYICI is not None and _ozellikler is not None:
        # Öğrenen puanlayıcı aday sırasını yeniden kurar; kurallı skor
        # özellik olarak kalır. Puanlayıcı bozuksa sıra değişmez.
        # aday-177: p 0,2-kovalara kovulanır; kova içi ayırt-edici sıra
        # korunur — gerçek-set ölçümü modeli nötr bulduğu için küçük p
        # farklarının kurallı sırayı bozması engellenir.
        # aday-178 süpürmesi: kova gevşetme (0,3/0,5/tam-yetki) ölçüldü —
        # hiçbir kova ilk-maddeyi kımıldatmadı → 0,2 sabitine dönüldü.
        try:
            tarih_re = _TARIH.search
            yil_re = _YIL.search
            yeniden: list[tuple[float, str, int, int]] = []
            for bileşik_sira, (skor, cumle, sayfa_no) in enumerate(adaylar):
                ortus = _ortusme_vektor(cumle, anlam)
                v = _ozellikler(
                    cumle, anlam, skor, ortus,
                    tarih_var=bool(tarih_re(cumle) or yil_re(cumle)))
                v = _erken_sayfa(v, sayfa_no)
                p = _PUANLAYICI.puan(v)
                yeniden.append((p, cumle, sayfa_no, bileşik_sira))
            yeniden.sort(key=lambda x: (-int(x[0] * 5), x[3]))
            adaylar = [(p, cumle, sayfa_no)
                       for p, cumle, sayfa_no, _sira in yeniden]
        except Exception:
            pass  # puanlayıcı bozuksa adaylar ham skorla devam eder (aday-66)
    secilen: list[tuple[str, int]] = []  # (temiz_cümle, sayfa_no)
    kaynak: list[int] = []
    uzunluk = 0
    # Önce yalnız uygun cümleler; hiçbiri geçemezse filtre geri alınır
    # (kısa belgede/testte davranış korunur).
    kalan = [a for a in adaylar if _cumle_uygun_mu(_cumle_temizle(a[1]))] or adaylar
    # aday-188: havuz-rerank — ilk-K uygun adayı e5-kosinüsüyle yeniden
    # sıralar; kalan sıra korunur. faz-2 kanıtı: K=10'da çapa-top1
    # %31→%59. Motor yoksa/soru GENEL ise None → sıra aynen korunur.
    if _havuz_rerank_istek() and len(kalan) > 1:
        try:
            kesit_k = min(_RERANK_KESIT_ADEDI, len(kalan))
            ust = kalan[:kesit_k]
            benler = _e5_benzerlikler(anlam.sorgu,
                                      [_cumle_temizle(c) for _s, c, _p in ust])
            if benler is not None and len(benler) == kesit_k:
                esli = sorted(range(kesit_k), key=lambda i: (-benler[i], i))
                kalan = [ust[i] for i in esli] + kalan[kesit_k:]
        except Exception:
            pass  # rerank asla hizalamayı çökertmez
    for _skor, cumle, sayfa_no in kalan:
        if cumle in [c for c, _ in secilen]:
            continue
        temiz = _cumle_temizle(cumle)
        if not temiz:
            continue
        # Birleşik (komşu) aday, bileşen cümlesini de seçtirmesin: aynı sayfada
        # alt-dizge ilişkisi varsa yinelenen içerik ikinci kez yazılmaz.
        # aday-203: seçilen ⊂ yeni aday yönünde uzatma kapısı açıksa yeni adayı
        # elemek yerine seçileni YERİNDE uzat (kısa bileşen, çapayı taşıyan
        # uzun birleşiği bastırmasın); kapalıyken eski simetrik bastırma sürer.
        bastirildi = False
        for k2, (secilen_temiz, sayfa2) in enumerate(secilen):
            if sayfa2 != sayfa_no:
                continue
            if temiz in secilen_temiz:
                bastirildi = True
                break
            if secilen_temiz in temiz:
                if _uzat_istek():
                    delta = len(temiz) - len(secilen_temiz)
                    cikar = [len(t2) for k3, (t2, s2) in enumerate(secilen)
                             if k3 != k2 and s2 == sayfa_no and t2 in temiz]
                    if uzunluk + delta - sum(cikar) <= budce:
                        secilen = [
                            (temiz, sayfa_no) if k3 == k2 else (t2, s2)
                            for k3, (t2, s2) in enumerate(secilen)
                            if k3 == k2 or not (s2 == sayfa_no and t2 in temiz)
                        ]
                        uzunluk += delta - sum(cikar)
                        bastirildi = True
                        break
                bastirildi = True
                break
        if bastirildi:
            continue
        if uzunluk + len(temiz) > budce:
            continue  # aday 10: sığmayan uzun cümle sonraki kısa adayları engellemez
        secilen.append((temiz, sayfa_no))
        if sayfa_no not in kaynak:
            kaynak.append(sayfa_no)
        uzunluk += len(temiz)
    if not secilen:
        return None
    govde = "\n\n".join(f"• (s. {sayfa_no}) {c}" for c, sayfa_no in secilen)
    return govde, kaynak


_TIP_ADI = {
    SoruTipi.NEDIR: "tanım", SoruTipi.KIM: "kişi", SoruTipi.NE_ZAMAN: "zaman",
    SoruTipi.NEREDE: "yer", SoruTipi.KAC: "miktar", SoruTipi.NASIL: "yöntem",
    SoruTipi.NEDEN: "neden", SoruTipi.LISTE: "liste", SoruTipi.OZET: "özet",
    SoruTipi.GENEL: "genel",
}


def cevapla(sorgu: str, pdf_text: str, total_pages: int, *, lemmatizer=None,
            spacy_nlp=None, bm25_index=None, max_chars: int = 2400,
            reason: str = "") -> str | None:
    """Akıllı çevrimdışı yanıt; hizalama boşsa None (çağıran eski yola döner).

    GENEL tip (soru imzası taşımayan, örn. tek-terim aramalar) bilinçli
    olarak eski sayfa-dengeli seçkiye bırakılır: o sözleşmenin
    kapsam/sayfa-temsil garantileri vardır.
    """
    anlam = anla(sorgu, lemmatizer=lemmatizer, spacy_nlp=spacy_nlp)
    if anlam.tip is SoruTipi.GENEL:
        return None
    hizali = hizala_cevap(anlam, pdf_text, total_pages,
                          bm25_index=bm25_index, max_chars=max_chars,
                          lemmatizer=lemmatizer)
    if not hizali:
        return None
    govde, kaynak = hizali
    baslik = (f"◉ Çevrimdışı anlama yanıtı (soru-tipi={_TIP_ADI[anlam.tip]}"
              f"{f'; {reason}' if reason else ''}).\n"
              "Belgeden seçilen cümleler aşağıdadır. Her cümlenin sayfa "
              "numarası baştadır. Üretken model çağrılmadı.")
    return baslik + "\n\n" + govde + "\n\nKaynak sayfa(lar): " + ", ".join(map(str, kaynak))
