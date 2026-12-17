"""pdfchat_finans_dogrulama — aday-98: dekont/fatura senaryosu (tamamen-yerel).

Amaç: banka-dekontu/fatura belgesi eklendiğinde, belgedeki rakam ifadelerini
(para birimleri, oranlar) çıkarır ve aritmetik tutarlılığı KONTROL EDER:
KDV, satır-toplamı, iskonto, taksit ve satır-içi işlemler ('a + b = c').

- Ağ-erişimi YOKTUR (yerel-öncelik; aday-99 hook'u bu raporu üretince LLM
  isteği gönderilmez). Decimal kullanılır (float-yuvarlama-hatası-yok).
- Sayı-biçimi: TR ('1.234,56' / '2.500') VE EN ('1,234.56') desteklenir.
- Log-yalnız-metalar (aday-93 D5 ilkesi): içerik-loglanmaz.
- Sınırlar (dürüst): tablo-kolon eşlemesi yapılmaz; etiket+aynı-satır
  deseni esas; 'belirsiz' durum yanlış-çağrıyı açıkça gösterir.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

__all__ = [
    "para_ayristir", "para_bul", "finansal_dogrulama_raporu",
    "rapor_metni", "senaryo_eslesme",
]

# Para/sembol envanteri (aday-98): TR + yaygın-döviz
_KUR = (r"₺|TL\b|TRY\b|lira|USD|\$|EUR|€|GBP|£|JPY|¥|INR|₹|RUB|₽|CHF")
_KUR_RE = re.compile(_KUR, re.IGNORECASE)
_PREFIX_RE = re.compile(r"(" + _KUR + r")\s*(\d[\d.,]*\d|\d)", re.IGNORECASE)
_SUFFIX_RE = re.compile(r"(\d[\d.,]*\d|\d)\s*(" + _KUR + r")", re.IGNORECASE)
_YUZDE_RE = re.compile(r"%\s*(\d[\d.,]*\d|\d)|(\d[\d.,]*\d|\d)\s*%")
_KW_RE = re.compile(
    r"fatura|dekont|banka|tutar|toplam|kdv|iskonto|indirim|taksit|ödeme|"
    r"bakiye|komisyon|faiz|gider|masraf|döviz|subnet|invoice|subtotal",
    re.IGNORECASE)
_SORU_RE = re.compile(
    r"fatura|dekont|banka|tutar|toplam|kdv|iskonto|indirim|taksit|ödeme|"
    r"bakiye|komisyon|faiz|gider|masraf|döviz|para|usd|eur|tl\b|₺|\$",
    re.IGNORECASE)

# Kontrollerin ortak toleransı: 2 kuruş + %0.2 (görsel-yuvarlama payı)
_TOL_MUTLAK = Decimal("0.02")
_TOL_ORAN = Decimal("0.002")


def _kucuk(s: str) -> str:
    """Türkçe-'İ'-güvenli-lower ('İSKONTO'.lower()='i̇skonto' — nokta-ekli —
    'iskonto'-eşleşmez; İ→i-normalizasyonu-şart)."""
    return s.replace("İ", "i").lower()


def para_ayristir(s: str) -> Decimal | None:
    """'1.234,56'/'2.500'/'12.5'/'1,234.56' → Decimal (biçim-kuralları-
    belgeli; başarısızlıkta None)."""
    s = s.strip().replace(" ", "").replace("\u00a0", "")
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):      # TR: nokta-binlik, virgül-ondalık
            s = s.replace(".", "").replace(",", ".")
        else:                                 # EN: virgül-binlik, nokta-ondalık
            s = s.replace(",", "")
    elif "," in s:
        parcalar = s.split(",")
        if len(parcalar) == 2 and len(parcalar[1]) == 3 and len(parcalar[0]) > 3:
            s = s.replace(",", "")            # EN-binlik-belirtisi ('1,234')
        else:
            s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif "." in s:
        parcalar = s.split(".")
        if len(parcalar) == 2 and len(parcalar[1]) == 3 and len(parcalar[0]) <= 3:
            s = s.replace(".", "")            # TR-binlik ('2.500' → 2500)
        elif len(parcalar) == 2:
            pass                               # ondalık ('12.50') korunur
        else:
            s = s.replace(".", "")            # çoklu-nokta = binlik
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def para_bul(metin: str) -> list[dict]:
    """Metindeki para-ifadeleri: [{"deger": Decimal, "kur": str, "poz": int}]."""
    adet: list[dict] = []
    for m in _PREFIX_RE.finditer(metin):
        d = para_ayristir(m.group(2))
        if d is not None:
            adet.append({"deger": d, "kur": m.group(1).strip().upper(), "poz": m.start()})
    for m in _SUFFIX_RE.finditer(metin):
        d = para_ayristir(m.group(1))
        if d is not None:
            adet.append({"deger": d, "kur": m.group(2).strip().upper(), "poz": m.start()})
    adet.sort(key=lambda x: x["poz"])
    return adet


def _etiketli_para(satir: str) -> tuple[str, Decimal | None, str]:
    """'KDV (%20): 200,00 TL' → ('kdv', 200.00, 'TL'). Etiket=normalize-uzun-
    satır-anahtarı; tutar=satır-içinde-İKİNCİ-öncelikli-para (ilk para
    etiket-parantez-oranında olabilir)."""
    etiket = _kucuk(satir)
    paralar = para_bul(satir)
    if not paralar:
        return "", None, ""
    ilk = paralar[0]
    # İlk-para %-ifadesi içinde mi? (örn. 'KDV (%20): 200,00' — %20 ilk-geçer)
    bolge = satir[:ilk["poz"]]
    if _YUZDE_RE.search(bolge):
        if len(paralar) > 1:
            ilk = paralar[1]
        else:
            return "", None, ""
    kur = ilk["kur"]
    for anahtar in ("ara toplam", "aratoplam", "genel toplam", "geneltoplam",
                    "toplam", "kdv", "iskonto", "indirim", "net", "brüt",
                    "brut", "taksit", "bakiye", "tutar", "ödeme"):
        if anahtar in etiket:
            return anahtar, ilk["deger"], kur
    return "", ilk["deger"], kur


def _fmt(d: Decimal, kur: str = "") -> str:
    """1.200 → '1.200,00 TL' (TR-biçimi; rapor-çıktısı)."""
    s = f"{d:,.2f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} {kur}".strip()


def _fark(iki: Decimal) -> str:
    d = abs(iki)
    return _fmt(d)


def _tolerans(base: Decimal) -> Decimal:
    return _TOL_MUTLAK + _TOL_ORAN * abs(base)


def _kdv_kontrol(satirlar: list[str]) -> list[dict]:
    """Ara-Toplam + KDV(%) ≈ Genel-Toplam; KDV-tutarı = Ara-Toplam×oran."""
    ara = genel = kdv_tutari = None
    oran: Decimal | None = None
    kur = "TL"
    for satir in satirlar:
        etiket, deger, k = _etiketli_para(satir)
        if deger is None:
            continue
        kur = k or kur
        if etiket == "ara toplam" or etiket == "aratoplam":
            ara = deger
        elif etiket == "genel toplam" or etiket == "geneltoplam":
            genel = deger
        elif etiket == "kdv":
            kdv_tutari = deger
        elif etiket == "toplam" and genel is None:
            genel = deger            # 'genel' etiketi-yoksa-ilk-'toplam'
    if genel is None or ara is None:
        return []
    # KDV-oranı: KDV-satırındaki %değer
    for satir in satirlar:
        if "kdv" in _kucuk(satir):  # aday-183: modül-kuralı — çıl .lower() değil
            y = _YUZDE_RE.search(satir)
            if y:
                ham = y.group(1) or y.group(2)
                o = para_ayristir(ham)
                if o is not None and o < 100:
                    oran = o
                    break
    if oran is not None and kdv_tutari is None:
        kdv_tutari = ara * oran / 100
    if kdv_tutari is not None:
        beklenen = ara + kdv_tutari
        if abs(beklenen - genel) <= _tolerans(ara):
            return [{"kural": "KDV", "durum": "geçti", "detay":
                     f"Ara {_fmt(ara, kur)} + KDV {_fmt(kdv_tutari, kur)} "
                     f"= {_fmt(beklenen, kur)} (belge: {_fmt(genel, kur)})"}]
        return [{"kural": "KDV", "durum": "saptandı", "detay":
                 f"beklenen {_fmt(beklenen, kur)}, belge {_fmt(genel, kur)} "
                 f"(fark {_fark(beklenen - genel)})"}]
    # oran-yok: sadece fark-bildirisi (belirsiz-değil; eşitlik-kontrolü)
    if abs(ara - genel) <= _tolerans(ara):
        return [{"kural": "KDV", "durum": "geçti", "detay":
                 f"Ara {_fmt(ara, kur)} = Genel {_fmt(genel, kur)} (KDV-yok)"}]
    return [{"kural": "KDV", "durum": "belirsiz", "detay":
             f"Ara {_fmt(ara, kur)} ≠ Genel {_fmt(genel, kur)} "
             f"(fark {_fark(genel - ara)}; KDV-oranı-okunamadı)"}]


def _satir_toplam_kontrol(satirlar: list[str]) -> list[dict]:
    """Kalem-toplamı ≈ Toplam: toplam-satırından-ÖNCEKİ segmentteki kalemler
    (etiketi toplam/kdv/indirim/net/taksit OLMAYAN para-satırı) toplanır."""
    kontroller: list[dict] = []
    segment: list[tuple[str, Decimal, str]] = []
    for satir in satirlar:
        etiket, deger, kur = _etiketli_para(satir)
        if not satir.strip():
            segment = []                     # blok-sonu
            continue
        if etiket in ("toplam", "genel toplam", "geneltoplam") and deger is not None:
            kalemler = [d for e, d, _ in segment
                        if d is not None and e in ("", "tutar", "ödeme")]
            if len(kalemler) >= 2:
                toplam = sum(kalemler, Decimal(0))
                fark = toplam - deger
                if abs(fark) <= _tolerans(deger):
                    kontroller.append({"kural": "Satır-toplamı", "durum": "geçti",
                                       "detay": f"{len(kalemler)} kalem "
                                       f"= {_fmt(toplam, kur or 'TL')} (belge: "
                                       f"{_fmt(deger, kur or 'TL')})"})
                else:
                    kontroller.append({"kural": "Satır-toplamı", "durum": "saptandı",
                                       "detay": f"{len(kalemler)} kalem toplamı "
                                       f"{_fmt(toplam, kur or 'TL')} ≠ "
                                       f"{_fmt(deger, kur or 'TL')} "
                                       f"(fark {_fark(fark)})"})
            segment = []                     # yeni-blok (ard-ardına-toplam)
            continue
        if etiket in ("ara toplam", "aratoplam") and deger is not None:
            kalemler = [d for e, d, _ in segment
                        if d is not None and e in ("", "tutar", "ödeme")]
            if len(kalemler) >= 2:
                toplam = sum(kalemler, Decimal(0))
                fark = toplam - deger
                if abs(fark) <= _tolerans(deger):
                    kontroller.append({"kural": "Satır-toplamı", "durum": "geçti",
                                       "detay": f"{len(kalemler)} kalem "
                                       f"= {_fmt(toplam, kur or 'TL')} (ara-toplam: "
                                       f"{_fmt(deger, kur or 'TL')})"})
                else:
                    kontroller.append({"kural": "Satır-toplamı", "durum": "saptandı",
                                       "detay": f"{len(kalemler)} kalem toplamı "
                                       f"{_fmt(toplam, kur or 'TL')} ≠ ara-toplam "
                                       f"{_fmt(deger, kur or 'TL')} (fark {_fark(fark)})"})
            segment = []                     # ara-toplam-sonrası yeni-blok
            continue
        if deger is not None:
            segment.append((etiket, deger, kur))
    return kontroller


def _iskonto_kontrol(satirlar: list[str]) -> list[dict]:
    """Brüt × (1 − indirim%) ≈ Net."""
    brut = net = None
    oran: Decimal | None = None
    kur = "TL"
    for satir in satirlar:
        e = _kucuk(satir)
        if "iskonto" in e or "indirim" in e:
            # %-satırı para'sız-olabilir ('İSKONTO %10') — oran-satır-bağımsız
            y = _YUZDE_RE.search(satir)
            if y:
                o = para_ayristir(y.group(1) or y.group(2))
                if o is not None and o < 100:
                    oran = o
            continue
        etiket, deger, k = _etiketli_para(satir)
        if deger is None:
            continue
        kur = k or kur
        if etiket in ("brüt", "brut"):
            brut = deger
        elif etiket == "net":
            net = deger
    if brut is None or net is None or oran is None:
        return []
    beklenen = brut * (1 - oran / 100)
    if abs(beklenen - net) <= _tolerans(brut):
        return [{"kural": "İskonto", "durum": "geçti", "detay":
                 f"Brüt {_fmt(brut, kur)} − %{oran} = {_fmt(beklenen, kur)} "
                 f"(belge: {_fmt(net, kur)})"}]
    return [{"kural": "İskonto", "durum": "saptandı", "detay":
             f"beklenen {_fmt(beklenen, kur)}, belge {_fmt(net, kur)} "
             f"(fark {_fark(beklenen - net)})"}]


def _taksit_kontrol(satirlar: list[str]) -> list[dict]:
    """Taksit-tutarı × adet ≈ Toplam (aynı/izleyen-2-satır)."""
    kontroller: list[dict] = []
    for i, satir in enumerate(satirlar):
        # aday-183: çıl .lower() 'TAKSİT' yüzeyini 'taksi̇t'e (i+U+0307)
        # bölüyor, anahtar-sözcük-kaçırma → taksit-kontrolü hiç ateşlemiyordu.
        if "taksit" not in _kucuk(satir):
            continue
        paralar = para_bul(satir)
        if not paralar:
            continue
        per = paralar[0]["deger"]
        kur = paralar[0]["kur"]
        y = re.search(r"(\d+)\s*(?:taksit|ay\b)", satir, re.IGNORECASE)
        if not y:
            continue
        adet = int(y.group(1))
        if adet <= 0 or adet > 120:
            continue
        toplam: Decimal | None = None
        for j in range(i, min(i + 3, len(satirlar))):
            e, d, k = _etiketli_para(satirlar[j])
            if d is not None and e in ("toplam", "genel toplam", "geneltoplam"):
                toplam = d
                kur = k or kur
                break
        if toplam is None:
            kalan = [p["deger"] for p in paralar[1:]]
            if kalan:
                toplam = kalan[0]
        if toplam is None:
            continue
        beklenen = per * adet
        if abs(beklenen - toplam) <= _tolerans(toplam):
            kontroller.append({"kural": "Taksit", "durum": "geçti", "detay":
                               f"{_fmt(per, kur)} × {adet} = {_fmt(beklenen, kur)} "
                               f"(belge: {_fmt(toplam, kur)})"})
        else:
            kontroller.append({"kural": "Taksit", "durum": "saptandı", "detay":
                               f"{_fmt(per, kur)} × {adet} = {_fmt(beklenen, kur)} "
                               f"≠ {_fmt(toplam, kur)} (fark {_fark(beklenen - toplam)})"})
    return kontroller


_INLINE_RE = re.compile(
    r"(\d[\d.,]*\d|\d)\s*([+×xX*\-/÷])\s*(\d[\d.,]*\d|\d)\s*=\s*(\d[\d.,]*\d|\d)")


def _inline_islem_kontrol(metin: str) -> list[dict]:
    """Satır-içi 'a + b = c' doğrulaması (para-da-olur; Decimal)."""
    kontroller: list[dict] = []
    for satir in metin.splitlines():
        for m in _INLINE_RE.finditer(satir):
            a, b, c = (para_ayristir(m.group(1)), para_ayristir(m.group(3)),
                       para_ayristir(m.group(4)))
            if a is None or b is None or c is None:
                continue
            op = m.group(2)
            try:
                hesap = a + b if op == "+" else a - b if op == "-" else \
                    a * b if op in ("×", "x", "X", "*") else \
                    a / b if op in ("/", "÷") else None
            except ZeroDivisionError:
                continue
            if hesap is None:
                continue
            durum = "geçti" if abs(hesap - c) <= _tolerans(max(abs(a), Decimal(1))) \
                else "saptandı"
            kontroller.append({"kural": "İşlem-doğrulama", "durum": durum,
                               "detay": f"{m.group(1)} {op} {m.group(3)} = "
                               f"{m.group(4)} → hesap: {hesap}"})
    return kontroller[:10]


def finansal_dogrulama_raporu(metin: str) -> dict:
    """Belge-metni → yapılandırılmış-doğrulama-raporu (tamamen-yerel)."""
    satirlar = metin.splitlines()
    paralar = para_bul(metin)
    kur_sayisi = len(_KUR_RE.findall(metin))
    kw_sayisi = len(set(m.group(0).lower()
                        for m in _KW_RE.finditer(metin.replace("İ", "i"))))
    profil = kur_sayisi >= 3 or (kur_sayisi >= 1 and kw_sayisi >= 2) or kw_sayisi >= 4
    kontroller: list[dict] = []
    kontroller += _kdv_kontrol(satirlar)
    kontroller += _satir_toplam_kontrol(satirlar)
    kontroller += _iskonto_kontrol(satirlar)
    kontroller += _taksit_kontrol(satirlar)
    kontroller += _inline_islem_kontrol(metin)
    gecti = sum(1 for k in kontroller if k["durum"] == "geçti")
    saptandi = sum(1 for k in kontroller if k["durum"] == "saptandı")
    belirsiz = sum(1 for k in kontroller if k["durum"] == "belirsiz")
    return {"profil": profil, "para-adet": len(paralar), "kur-adet": kur_sayisi,
            "anahtar-adet": kw_sayisi, "kontroller": kontroller,
            "özet": f"{len(kontroller)} kontrol: {gecti} geçti, "
                    f"{saptandi} saptandı, {belirsiz} belirsiz"}


def rapor_metni(rapor: dict) -> str:
    """Rapor → kullanıcıya-gösterilecek-Türkçe-metin (başlık: yerel-kanıt)."""
    satirlar = ["▾ Yerel finansal doğrulama raporu (ağ-isteği yok)"]
    satirlar.append(f"• Belge profili: {'finansal' if rapor['profil'] else 'belirsiz'}"
                    f" — para-ifadesi: {rapor['para-adet']}, para-symbol türü: "
                    f"{rapor['kur-adet']}, finans-anahtarı: {rapor['anahtar-adet']}")
    satirlar.append(f"• Özet: {rapor['özet']}")
    for i, k in enumerate(rapor["kontroller"], 1):
        simge = "✓" if k["durum"] == "geçti" else ("✗" if k["durum"] == "saptandı" else "?")
        ust = {"geçti": "GEÇTİ", "saptandı": "SAPTANDI",
               "belirsiz": "BELİRSİZ"}.get(k["durum"], k["durum"].upper())
        satirlar.append(f"• [{i}] {k['kural']} — {simge} {ust}: {k['detay']}")
    satirlar.append("• Not: bu doğrulama tamamen yerelde hesaplandı; belge "
                    "içeriği hiçbir sunucuya gönderilmedi.")
    return "\n".join(satirlar)


def senaryo_eslesme(soru: str, rapor: dict) -> bool:
    """Soru+profil-gate'i: finansal-belge VE soru-finans-anahtarlı → True
    (genel-sorular hijack edilmez — 'Konuları özetle' → False)."""
    if not rapor.get("profil"):
        return False
    return bool(_SORU_RE.search((soru or "").replace("İ", "i")))
