"""aday-91 F1: pypdfium2-arka-yüklü fitz-uyum-katmanı (AGPL-göçü).

Yol-haritası: dogrulama/agpl-pypdfium2-yol-haritasi-20261117.md. Kapı:
pdfchat_fitz_compat.uygula() — PDFCHAT_PDF_ENGINE=pypdfium2 iken
``sys.modules['fitz']`` BU modüle bağlanır (varsayılan: pymupdf; duran-
davranış). Seçenek-kapalıyken BU modül yüklenmez.

F1-kapsam (bu-faz): open-parite + Doküman-nesne-modeli — fitz.open (yol/
bytes/akış; with-blok), len(doc), doc.page_count, doc[i].number, doc.is_
encrypted/needs_pass, close/__enter__/__exit__, istisna-paritesi
(EmptyFileError/FileDataError hiyerarşisi pymupdf birebir: Empty→FileData→
RuntimeError). Sabitler kurulu-pymupdf'ten-okundu (DEHYPHENATE=16,
TEXTFLAGS_TEXT=195, LINK_NAMED=4).

F1-DEĞİL (açık-sınır — NotImplementedError + faz-işareti):
- get_text/search_for → F2 (metin-çekirdeği; DEHYPHENATE-karşılığı-yok)
- get_pixmap: F3'te GELDİ (REND_KILIDI; set_dpi→PNG-pHYs; alpha-parite)
- koordinat-geometri-paritesi (y-flip) → F4 (Rect iskeleti F1'de-var)
Şifreli-PDF: pdfium parolasız-AÇMAZ (pymupdf-lazy) → _Kilitli doküman
(is_encrypted=True, sayfa-erişimi-ValueError) — parity-name-düzeyi-F1.

F5: kilit-orkestrasyonu — tüm ham-PDFium-çağrı-kesitleri tek-REND_KILIDI'de
(@_kilitli; v44-OCR-yolu nested-alır: v44→shim-sırası) + kapalı-belge-
paritesi (_Belge→ValueError 'document closed'; _Sayfa→AssertionError
'page is None'; pymupdf-probe-kanıtlı). DEHYPHENATE F2-sapması-kalır.
"""
from __future__ import annotations

import ctypes
import functools
import io
import os
import pathlib
import threading

import pypdfium2 as pdfium

_STANDART_FONT_ADLARI = {
    "helv": "Helvetica",
    "hebo": "Helvetica-Bold",
    "heit": "Helvetica-Oblique",
    "hebi": "Helvetica-BoldOblique",
    "tiro": "Times-Roman",
    "tibo": "Times-Bold",
    "tiit": "Times-Italic",
    "tibi": "Times-BoldItalic",
    "cour": "Courier",
    "cobo": "Courier-Bold",
    "coit": "Courier-Oblique",
    "cobi": "Courier-BoldOblique",
}

_FONT_DOSYALARI = {
    "Helvetica": ("DejaVuSans.ttf", "arial.ttf"),
    "Helvetica-Bold": ("DejaVuSans-Bold.ttf", "arialbd.ttf"),
    "Helvetica-Oblique": ("DejaVuSans-Oblique.ttf", "ariali.ttf"),
    "Helvetica-BoldOblique": ("DejaVuSans-BoldOblique.ttf", "arialbi.ttf"),
    "Times-Roman": ("DejaVuSerif.ttf", "times.ttf"),
    "Times-Bold": ("DejaVuSerif-Bold.ttf", "timesbd.ttf"),
    "Times-Italic": ("DejaVuSerif-Italic.ttf", "timesi.ttf"),
    "Times-BoldItalic": ("DejaVuSerif-BoldItalic.ttf", "timesbi.ttf"),
    "Courier": ("DejaVuSansMono.ttf", "cour.ttf"),
    "Courier-Bold": ("DejaVuSansMono-Bold.ttf", "courbd.ttf"),
    "Courier-Oblique": ("DejaVuSansMono-Oblique.ttf", "couri.ttf"),
    "Courier-BoldOblique": ("DejaVuSansMono-BoldOblique.ttf", "courbi.ttf"),
}

_FONT_KOKLERI = (
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/TTF",
    r"C:\Windows\Fonts",
    "/System/Library/Fonts/Supplemental",
    "/Library/Fonts",
)


def _unicode_font_adaylari(ad: str) -> list[pathlib.Path]:
    dosyalar = _FONT_DOSYALARI.get(ad, ())
    if not dosyalar:
        return []
    kokler: list[pathlib.Path] = []
    appdir = os.environ.get("APPDIR")
    if appdir:
        kokler.append(pathlib.Path(appdir) / "usr/share/fonts/truetype/dejavu")
        kokler.append(pathlib.Path(appdir) / "usr/share/fonts/TTF")
    kokler.extend(pathlib.Path(kok) for kok in _FONT_KOKLERI)
    adaylar: list[pathlib.Path] = []
    for kok in kokler:
        for dosya in dosyalar:
            aday = kok / dosya
            if aday not in adaylar:
                adaylar.append(aday)
    return adaylar

# aday-91 F3: shim-render/text kilidi (aday-82 deseni: PDFium global-de
# thread-güvenli DEĞİL). v44'ün _PDFIUM_REND_KILIDI'si AYRI bir Lock'tur
# (82-pini-literal-için-dokunulmadı); kesişim-farkı yol-haritası-F5'te.
# RLock: dict-yolu _karakterler→_line_rect_top NESTED edinme yapar.
REND_KILIDI = threading.RLock()

# ── aday-91 F5 KİLİT-KARARI: tek-global-kilit ──
# v44-OCR-yolu (_PDFIUM_REND_KILIDI altında) BU kilidi de NESTED alır
# (sıra: v44→shim; tek-sıra → kilitlenmez) ve shim'in tüm ham-PDFium-
# çağrı-kesitleri @_kilitli ile REND_KILIDI altındadır → motor=shim iken
# OCR-thread ↔ ana-thread dışlaması tamam (iki-kilit-kesişimi kapandı).


def _kilitli(fn):
    """aday-91 F5: ham-PDFium-çağrı-kesiti → global-REND_KILIDI (RLock)."""

    @functools.wraps(fn)
    def sarmal(*args: object, **kwargs: object):
        with REND_KILIDI:
            return fn(*args, **kwargs)

    return sarmal


__all__ = ["open", "Matrix", "Rect", "Colorspace", "FileDataError",
           "EmptyFileError", "csRGB", "REND_KILIDI"]

# ── sabitler (pymupdf-parite; kurulu-libten-okundu 2026-11-17) ──
TEXT_PRESERVE_LIGATURES = 1
TEXT_PRESERVE_WHITESPACE = 2
TEXT_INHIBIT_SPACES = 4
TEXT_DEHYPHENATE = 16
TEXTFLAGS_TEXT = 195

LINK_NONE = 0
LINK_GOTO = 1
LINK_URI = 2
LINK_LAUNCH = 3
LINK_NAMED = 4


class FileDataError(RuntimeError):
    """pymupdf-parite: bozuk/okunamaz PDF."""


class EmptyFileError(FileDataError):
    """pymupdf-parite: 0-baytlık belge (FileDataError-alt-sınıf)."""


class Colorspace:
    """Sentinel (pymupdf Colorspace-parite-name; kullanım-F3)."""

    def __init__(self, ad: str, n: int = 3) -> None:
        self.name = ad
        self.n = n

    def __repr__(self) -> str:
        return f"Colorspace({self.name})"


csRGB = Colorspace("CS_RGB")


class Matrix:
    """fitz.Matrix-parite iskeleti (kullanım: zoom-render F3).

    Matrix(2, 2) → (a=2, b=0, c=0, d=2, e=0, f=0) — pymupdf-parite.
    """

    def __init__(self, *args: float) -> None:
        if len(args) == 2:  # ölçek-kısayolu
            self.a = float(args[0]); self.b = 0.0
            self.c = 0.0;         self.d = float(args[1])
            self.e = 0.0;         self.f = 0.0
        elif len(args) == 6:
            self.a, self.b, self.c, self.d, self.e, self.f = map(float, args)
        elif len(args) == 0:
            self.a = self.d = 1.0; self.b = self.c = self.e = self.f = 0.0
        else:
            raise TypeError("Matrix: 0, 2 veya 6 argüman")

    def __iter__(self):
        return iter((self.a, self.b, self.c, self.d, self.e, self.f))

    def __repr__(self) -> str:
        return "Matrix" + repr(tuple(self))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Matrix):
            return tuple(self) == tuple(other)
        if isinstance(other, tuple):
            return tuple(self) == other
        return NotImplemented


class Rect:
    """fitz.Rect-parite iskeleti (geometri-PARİTESİ-F4'te).

    Kabul-edilen-kurucular: 4-sayı; diziden-(4'lü); Rect-kopyası;
    dict{x0,y0,x1,y1}. __and__ = kesişim (ayrık→is_empty).
    """

    def __init__(self, *args: object) -> None:
        if len(args) == 4:
            self.x0, self.y0, self.x1, self.y1 = map(float, args)
        elif len(args) == 1:
            kaynak = args[0]
            if isinstance(kaynak, Rect):
                self.x0, self.y0, self.x1, self.y1 = (
                    kaynak.x0, kaynak.y0, kaynak.x1, kaynak.y1)
            elif isinstance(kaynak, dict):
                if "from" in kaynak:  # pymupdf-parite: get_links-'from'-sarmalı
                    kaynak = kaynak["from"]
                    if isinstance(kaynak, Rect):
                        self.x0, self.y0, self.x1, self.y1 = (
                            kaynak.x0, kaynak.y0, kaynak.x1, kaynak.y1)
                    else:
                        d0, d1, d2, d3 = kaynak
                        self.x0, self.y0, self.x1, self.y1 = map(
                            float, (d0, d1, d2, d3))
                else:
                    self.x0 = float(kaynak["x0"]); self.y0 = float(kaynak["y0"])
                    self.x1 = float(kaynak["x1"]); self.y1 = float(kaynak["y1"])
            else:
                d0, d1, d2, d3 = kaynak  # sequence-of-4
                self.x0, self.y0, self.x1, self.y1 = map(float, (d0, d1, d2, d3))
        else:
            raise TypeError("Rect: 4 sayı veya tek-kaynak")
        if self.x1 < self.x0 or self.y1 < self.y0:
            self.normalize()

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def is_empty(self) -> bool:
        return self.x1 <= self.x0 or self.y1 <= self.y0

    def normalize(self) -> "Rect":
        if self.x1 < self.x0:
            self.x0, self.x1 = self.x1, self.x0
        if self.y1 < self.y0:
            self.y0, self.y1 = self.y1, self.y0
        return self

    def __iter__(self):
        """pymupdf-parite: Rect 4-lü-geometri olarak İTERABLE (x0,y0,x1,y1)
        — navigation_audit 'all(math.isfinite(v) for v in rect)'-yolu."""
        return iter((self.x0, self.y0, self.x1, self.y1))

    @property
    def is_infinite(self) -> bool:
        """pymupdf-parite: en-az-bir-değer-sonsuz → is_infinite."""
        return not (self.x0 < float("inf") and self.y0 < float("inf")
                    and self.x1 < float("inf") and self.y1 < float("inf"))

    def __and__(self, other: "Rect") -> "Rect":
        r = Rect(max(self.x0, other.x0), max(self.y0, other.y0),
                 min(self.x1, other.x1), min(self.y1, other.y1))
        return r

    def get_area(self) -> float:
        """pymupdf-parite: alan (PdfVisualViewer seçim-testi kullanır)."""
        return self.width * self.height

    def __repr__(self) -> str:
        return "Rect" + repr((self.x0, self.y0, self.x1, self.y1))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Rect):
            return (self.x0, self.y0, self.x1, self.y1) == (
                other.x0, other.y0, other.x1, other.y1)
        if isinstance(other, (tuple, list)) and len(other) == 4:
            return (self.x0, self.y0, self.x1, self.y1) == tuple(map(float, other))
        return NotImplemented


def _parola_hatasi(e: Exception) -> bool:
    metin = str(e).lower()
    return "password" in metin or "parola" in metin


class _Sayfa:
    """fitz.Page-parite iskeleti (F1: kimlik/rect; metin/render F2-F3)."""

    def __init__(self, sayfa: object, numara: int, belge: "_Belge | None" = None) -> None:
        self._sayfa = sayfa
        self.number = numara
        self._belge = belge  # aday-91 F4: get_links-dest/erişimi

    def _kapandi(self) -> None:
        """aday-91 F5: kapalı-belge-sayfası-paritesi (pymupdf: page is None)."""
        if self._belge is not None and self._belge.is_closed:
            raise AssertionError("page is None")

    @property
    def rect(self) -> Rect:
        self._kapandi()
        with REND_KILIDI:
            w, h = self._sayfa.get_size()
        return Rect(0.0, 0.0, float(w), float(h))

    # ── aday-91 F2: metin-çekirdeği ──
    # Ortak-çıkarım: karakter-dizisi (text-order) + charbox + origin + font.
    # DEHYPHENATE karşılığı YOK (pdfium ham-metni tireyi korur) → bilinçli
    # sapma; PRESERVE_WHITESPACE pdfium-çıktısında zaten-korunur.
    _DEHYPH_UYARILDI = False

    @_kilitli
    def _karakterler(self) -> tuple[str, list]:
        import ctypes
        raw = pdfium.raw
        tp = self._sayfa.get_textpage()
        n = tp.count_chars()
        metin = tp.get_text_range(0, n)
        bilgi: list[dict] = []
        for i in range(n):
            l, r_, b, t_ = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
            raw.FPDFText_GetCharBox(tp, i, ctypes.byref(l), ctypes.byref(r_),
                                    ctypes.byref(b), ctypes.byref(t_))
            ox, oy = ctypes.c_double(), ctypes.c_double()
            raw.FPDFText_GetCharOrigin(tp, i, ctypes.byref(ox), ctypes.byref(oy))
            boy = raw.FPDFText_GetFontSize(tp, i)
            # GetFontInfo KARAKTER-BAŞINA sorgulanır (run-cache YOK — dersi
            # 91-F2-1.tur: \r\n-üretilmiş-karakterleri ''-ad döndürür;
            # blind-reuse bir-sonraki-GERÇEK-karakteri boş-fonta düşürüp
            # span'i böler). Üretilmiş-karakterler gruplamada-zaten-atiyor.
            tampon = ctypes.create_string_buffer(128)
            fd = ctypes.c_int(0)
            uzun = raw.FPDFText_GetFontInfo(tp, i, tampon, 128, ctypes.byref(fd))
            ad = tampon.value[:uzun].decode("latin-1", "replace")
            bayrak = 0
            if "Bold" in ad or fd.value & (1 << 22):
                bayrak |= 16
            if "Italic" in ad or "Oblique" in ad or fd.value & (1 << 6):
                bayrak |= 2
            if "Mono" in ad or "Courier" in ad or fd.value & 1:
                bayrak |= 8
            elif "Times" in ad or "Serif" in ad or fd.value & 2:
                bayrak |= 4
            bilgi.append({"ch": metin[i], "x0": l.value, "x1": r_.value,
                          "yb": b.value, "yt": t_.value, "ox": ox.value,
                          "oy": oy.value, "size": boy, "font": ad,
                          "flags": bayrak, "i": i})
        # aday-96 B1-a: üretilmiş-boşlukların-run-katılımı — pdfium gap-
        # boşlukları font='' size=1.0 döndürür → run-key ('',1.0,0) metin-
        # run'ından AYRI → harfler span-içinde BİTİŞİK ('Ek3:Kayanların…'),
        # boşluklar ayrı-' '-span'a düşüyordu (kullanıcı-log-kanıtı: gerçek-
        # 145-sayfa-tez; HTML-görüntüleyicide-kelimeler-bitişik). Whitespace
        # -ve-font'suz charlar önceki-gerçek-charın font/size/flags'ını alır
        # (pymupdf-run-davranışı; span-metin-paritesi). Gerçek-tez-ölçümü:
        # yama-öncesi shim-HTML=7.195-kelime vs pymupdf=60.929; yama-sonrası
        # bkz. dis-rapor-aday-96.
        duzeltilmis: list[dict] = []
        son_gercek: dict | None = None
        for kb in bilgi:
            if (not kb["font"]) and kb["ch"] and kb["ch"].isspace():
                if son_gercek is not None:
                    kb = {**kb, "font": son_gercek["font"],
                          "size": son_gercek["size"],
                          "flags": son_gercek["flags"]}
                # son_gercek-yoksa-(sayfa-başı) dokunulmaz — nadir-durum
            else:
                son_gercek = kb
            duzeltilmis.append(kb)
        bilgi = duzeltilmis
        # aday-96 B1: kelime-gap sentezi — bu-tez tipinde boşluklar saklı
        # space-glyph DEĞİL konum-gap'i; pdfium GetText yalnız büyük-leader-
        # gap'lerde boşluk üretiyor → dict/words'te KELİMELER BİTİŞİK çıkıyordu
        # (kullanıcı-log-kanıtı: gerçek-145-sayfa-tez; '6.1.KronolojikAkıl…').
        # pymupdf-stext-boşluk-kararları yer-kanıtıyla ölçümlü kalibrasyon
        # (gerçek-tez 4-sayfa; 10.748-etiketli-çift): esik=0.18×size →
        # FP=7/FN=6 (%0.121 hata; 0.12→FP=128, 0.20→FN=199). Gerçek/üretilmiş
        # boşluk-ch'si VARKEN sentez-YOK (çift-boşluk-engeli); satır-geçişinde
        # sentez-yok; sentez-char index'siz (_sentez; rect-sayımı-gerçeklerle).
        bilgi2: list[dict] = []
        onceki: dict | None = None
        for kb in bilgi:
            ch = kb["ch"]
            if onceki is not None:
                pasif = (not ch) or ch in ("\r", "\n") or ch.isspace()
                o_pasif = (not onceki["ch"]) or onceki["ch"] in ("\r", "\n") \
                    or onceki["ch"].isspace()
                if not pasif and not o_pasif and \
                        abs(kb["oy"] - onceki["oy"]) <= max(2.0, 0.25 * kb["size"]):
                    esik = max(0.5, 0.18 * min(onceki["size"], kb["size"]))
                    if kb["x0"] - onceki["x1"] >= esik:
                        bilgi2.append({"ch": " ", "x0": onceki["x1"],
                                       "x1": kb["x0"], "yb": onceki["yb"],
                                       "yt": onceki["yt"], "ox": onceki["x1"],
                                       "oy": onceki["oy"], "size": onceki["size"],
                                       "font": onceki["font"],
                                       "flags": onceki["flags"], "i": onceki["i"],
                                       "_sentez": True})
            bilgi2.append(kb)
            if (not ch) or ch in ("\r", "\n") or ch.isspace():
                onceki = None      # gerçek-boşluk/satır-geçişi → sentez-döngüsü-sıfır
            else:
                onceki = kb
        return metin, bilgi2

    def _satir_gruplari(self, bilgi: list) -> list:
        # baseline-origin'e-göre (PDF-y; tolerans) grup; okuma-sırası:
        # büyük-y-önce (üst-satır); satır-içi x-artan.
        # B1 (aday-96-sonrası; kullanıcı-"sıradan devam et" 2026-12-12): eski
        # round(oy/2)-anahtarı ±1.4pt-jitter'ı yanlış-satırlara bölüyordu →
        # kelimeler karışık sırada birleşiyordu (sentetik-kanıt:
        # 'vurgulu kelime Bu cumlede...' → shim 'cumlede vurgulu ... Bu').
        # Düzeltme: oy'a göre sırala, ardışık karakterler arası oy-farkı
        # tolerans içindeyse aynı satır (zincirleme; tek-geçiş).
        satirlar: list[list] = []
        for kb in sorted((k for k in bilgi if k["ch"] not in ("\r", "\n")),
                         key=lambda k: -k["oy"]):
            if satirlar and abs(kb["oy"] - satirlar[-1][0]["oy"]) <= max(2.0, 0.25 * kb["size"]):
                satirlar[-1].append(kb)
            else:
                satirlar.append([kb])
        for satir in satirlar:
            satir.sort(key=lambda k: k["x0"])
        return satirlar

    @_kilitli
    def _line_rect_top(self, tp, ilk: int, adet: int, yuk: float) -> tuple:
        # satır-rect'i (ascender-tabanlı — fitz-parite-yakın) PDF→y-down
        try:
            adet_rect = tp.count_rects(ilk, adet)
        except Exception:
            adet_rect = 0
        if adet_rect <= 0:
            return None
        en_ust, en_alt = None, None
        for ri in range(adet_rect):
            l, b, r_, t_ = tp.get_rect(ri)
            ust = yuk - t_
            alt = yuk - b
            en_ust = ust if en_ust is None else min(en_ust, ust)
            en_alt = alt if en_alt is None else max(en_alt, alt)
        return en_ust, en_alt

    @_kilitli
    def get_text(self, *args: object, **kwargs: object) -> object:
        self._kapandi()
        mode = str(args[0]) if args else "text"
        flags = int(kwargs.get("flags", 0) or (args[1] if len(args) > 1 else 0) or 0)
        if flags & TEXT_DEHYPHENATE and not _Sayfa._DEHYPH_UYARILDI:
            import logging
            logging.getLogger("pdfchat").debug(
                "aday-91 F2: TEXT_DEHYPHENATE karşılığı yok (pdfium ham-metin) "
                "— bilinçli-sapma")
            _Sayfa._DEHYPH_UYARILDI = True
        if mode == "text":
            tp = self._sayfa.get_textpage()
            ham = tp.get_text_range(0, tp.count_chars())
            return ham.replace("\r\n", "\n").replace("\r", "\n")
        if mode == "words":
            _, bilgi = self._karakterler()
            yuk = float(self._sayfa.get_size()[1])
            sonuc: list = []
            for bi, satir in enumerate(self._satir_gruplari(bilgi)):
                kelime: list = []
                li_sayi = bi

                def _kelime_bas(no: int) -> None:
                    if kelime:
                        kx0 = min(k["x0"] for k in kelime)
                        kx1 = max(k["x1"] for k in kelime)
                        ky0 = yuk - max(k["yt"] for k in kelime)
                        ky1 = yuk - min(k["yb"] for k in kelime)
                        metin_k = "".join(k["ch"] for k in kelime)
                        sonuc.append((kx0, ky0, kx1, ky1, metin_k,
                                      bi, li_sayi, no))
                        kelime.clear()

                wno = 0
                for kb in satir:
                    if kb["ch"].isspace():
                        _kelime_bas(wno)
                        wno += 1
                    else:
                        kelime.append(kb)
                _kelime_bas(wno)
            return sonuc
        if mode == "dict":
            _, bilgi = self._karakterler()
            gen, yuk = (float(v) for v in self._sayfa.get_size())
            tp = self._sayfa.get_textpage()
            bloklar: list[dict] = []
            onceki_oy = None
            for satir in self._satir_gruplari(bilgi):
                # satır-metni + span-run'ları (font/size/flags-key)
                # B1: ardışık-aynı-run parçaları ayrı span kalır (pymupdf
                # paritesi; tüm-run'ı tek span yapmak kelime sırasını bozar)
                parcalar: list[tuple[tuple, list]] = []
                onceki_run: tuple | None = None
                for kb in satir:
                    run = (kb["font"], round(kb["size"], 1), kb["flags"])
                    if run == onceki_run and parcalar:
                        parcalar[-1][1].append(kb)
                    else:
                        parcalar.append((run, [kb]))
                        onceki_run = run
                spans: list[dict] = []
                for (font, size, bayrak), kb_listesi in parcalar:
                    metin_s = "".join(k["ch"] for k in kb_listesi)
                    # aday-96 B1: rect-sayımı yalnız-GERÇEK-charlarla (sentez
                    # -boşluklar textpage-index'siz; count_rects gerçek-aralık)
                    gercek = [k for k in kb_listesi if not k.get("_sentez")]
                    ilk, adet = gercek[0]["i"], len(gercek)
                    rect = self._line_rect_top(tp, ilk, adet, yuk)
                    x0 = min(k["x0"] for k in kb_listesi)
                    x1 = max(k["x1"] for k in kb_listesi)
                    if rect is not None:
                        y0, y1 = rect
                    else:
                        y0 = yuk - max(k["yt"] for k in kb_listesi)
                        y1 = yuk - min(k["yb"] for k in kb_listesi)
                    spans.append({"text": metin_s, "size": size,
                                  "font": font, "flags": bayrak,
                                  "bbox": (round(x0, 6), round(y0, 6),
                                           round(x1, 6), round(y1, 6)),
                                  "color": 0, "wmode": 0,
                                  "origin": (kb_listesi[0]["ox"],
                                             yuk - kb_listesi[0]["oy"]),
                                  "ascender": 0.0, "descender": 0.0})
                # B1: span'lar satırın x-sıralı karakter sırasında kurulur;
                # bbox-x sıralaması KULLANILMAZ (karışık fontlu satırda
                # aynı-run parçalarını birleştirip kelimeleri taşır).
                satir_y0 = min(s["bbox"][1] for s in spans)
                satir_y1 = max(s["bbox"][3] for s in spans)
                satir_x0 = min(s["bbox"][0] for s in spans)
                satir_x1 = max(s["bbox"][2] for s in spans)
                satir_d = {"spans": spans, "wmode": 0,
                           "dir": (1.0, 0.0),
                           "bbox": (round(satir_x0, 6), round(satir_y0, 6),
                                    round(satir_x1, 6), round(satir_y1, 6))}
                # blok-birleştirme: önceki-satır-başıyla-dikey-boşluk < 1.6×boy
                boy = max(satir_y1 - satir_y0, 1.0)
                gap = (satir_y0 - onceki_oy) if onceki_oy is not None else 0.0
                yeni_blok = not bloklar or onceki_oy is None or gap > 1.6 * boy
                if yeni_blok:
                    bloklar.append({"type": 0, "number": len(bloklar),
                                    "flags": 0,
                                    "bbox": satir_d["bbox"],
                                    "lines": [satir_d]})
                else:
                    eski_b = bloklar[-1]
                    eski_b["lines"].append(satir_d)
                    bb = eski_b["bbox"]
                    eski_b["bbox"] = (min(bb[0], satir_d["bbox"][0]),
                                      min(bb[1], satir_d["bbox"][1]),
                                      max(bb[2], satir_d["bbox"][2]),
                                      max(bb[3], satir_d["bbox"][3]))
                onceki_oy = satir_y0
            return {"width": gen, "height": yuk, "blocks": bloklar}
        raise NotImplementedError(f"aday-91 F2: get_text({mode!r}) desteklenmiyor")

    # ── aday-91 F4: bağlantılar (get_links) ──
    # PDFium-action türleri (fpdf_actiontypes.h): 1=GOTO, 2=REMOTEGOTO,
    # 3=URI, 4=LAUNCH. pymupdf-kind eşlemesi: GOTO→1(LINK_GOTO),
    # URI→2(LINK_URI); REMOTEGOTO/LAUNCH→LINK_NONE (navigation_audit
    # zaten yalnız GOTO/NAMED'i izler — dürüst-kalan-sapma). NAMED:
    # pypdfium2 ham-dest-türü-named-ayrımı-SERT → GOTO-dest yoksa
    # LINK_NONE (audit 'hedef çözülemedi' dürüst-davranışı-yerinde).
    @_kilitli
    def get_links(self) -> list:
        self._kapandi()
        import ctypes as _ct
        raw = pdfium.raw
        gen, yuk = (float(v) for v in self._sayfa.get_size())
        sonuc: list[dict] = []
        n = raw.FPDFPage_GetAnnotCount(self._sayfa.raw)
        for i in range(n):
            annot = raw.FPDFPage_GetAnnot(self._sayfa.raw, i)
            if not annot:
                continue
            try:
                link = raw.FPDFAnnot_GetLink(annot)
                if not link:
                    continue
                rc = raw.FS_RECTF()
                if not raw.FPDFAnnot_GetRect(annot, _ct.byref(rc)):
                    continue
                kutu = Rect(rc.left, yuk - rc.top, rc.right, yuk - rc.bottom)
                dest = raw.FPDFLink_GetDest(self._belge._ic.raw, link)
                if dest:
                    hedef = int(raw.FPDFDest_GetDestPageIndex(self._belge._ic.raw, dest))
                    sonuc.append({"kind": LINK_GOTO, "from": kutu,
                                  "page": hedef, "to": (0, yuk)})
                    continue
                action = raw.FPDFLink_GetAction(link)
                tur = int(raw.FPDFAction_GetType(action)) if action else 0
                if tur == 3:  # PDFium-URI
                    uzun = int(raw.FPDFAction_GetURIPath(
                        self._belge._ic.raw, action, None, 0))
                    if uzun <= 0:
                        continue
                    tampon = _ct.create_string_buffer(uzun)
                    raw.FPDFAction_GetURIPath(
                        self._belge._ic.raw, action, tampon, uzun)
                    sonuc.append({"kind": LINK_URI, "from": kutu,
                                  "uri": tampon.value.decode("latin-1", "replace")})
                # GOTO(1)-dest'siz / REMOTEGOTO(2) / LAUNCH(4) → bilinçli-
                # LINK_NONE-sapma (audit-yalnız-GOTO/NAMED-izler)
            finally:
                raw.FPDFPage_CloseAnnot(annot)
        return sonuc

    @_kilitli
    def search_for(self, metin: str, **kwargs: object) -> list:
        """fitz-parite: case-insensitive; Rect-listesi (y-down koordinat)."""
        self._kapandi()
        tp = self._sayfa.get_textpage()
        yuk = float(self._sayfa.get_size()[1])
        arayan = tp.search(metin, match_case=False, match_whole_word=False)
        kutular: list[Rect] = []
        while True:
            eslesme = arayan.get_next()
            if eslesme is None:
                break
            bas, adet = eslesme
            adet_r = tp.count_rects(bas, adet)
            for ri in range(adet_r):
                l, b, r_, t_ = tp.get_rect(ri)
                kutular.append(Rect(l, yuk - t_, r_, yuk - b))
        return kutular

    @property
    def rotation(self) -> int:
        """pymupdf-parite: page.rotation (derece; 0/90/180/270)."""
        self._kapandi()
        with REND_KILIDI:
            return int(self._sayfa.get_rotation())

    @_kilitli
    def insert_text(self, point: tuple[float, float], text: str, *,
                    fontsize: float = 11.0, fontname: str = "helv",
                    **kwargs: object) -> None:
        """fitz-parite: yeni sayfaya tek metin nesnesi ekle."""
        if kwargs:
            raise TypeError(
                f"insert_text: desteklenmeyen seçenek(ler): {', '.join(kwargs)}"
            )
        self._kapandi()
        if self._belge is None:
            raise ValueError("sayfa belgesi yok")
        raw = pdfium.raw
        font = self._belge._metin_fontu(fontname)
        if not font:
            raise RuntimeError("yazı tipi yüklenemedi")
        nesne = raw.FPDFPageObj_CreateTextObj(
            self._belge._ic.raw, font, float(fontsize)
        )
        if not nesne:
            raise RuntimeError("metin nesnesi oluşturulamadı")
        eklendi = False
        try:
            veri = (str(text) + "\0").encode("utf-16-le")
            tampon = (ctypes.c_ushort * (len(veri) // 2)).from_buffer_copy(veri)
            ayarla = raw.FPDFText_SetText(nesne, tampon)
            if ayarla is not None and not ayarla:
                raise RuntimeError("metin nesnesi ayarlanamadı")
            x, y = float(point[0]), float(point[1])
            raw.FPDFPageObj_Transform(nesne, 1, 0, 0, 1, x, self.rect.height - y)
            ekle = raw.FPDFPage_InsertObject(self._sayfa.raw, nesne)
            if ekle is not None and not ekle:
                raise RuntimeError("metin nesnesi sayfaya eklenemedi")
            eklendi = True
        finally:
            if not eklendi:
                raw.FPDFPageObj_Destroy(nesne)
        uret = raw.FPDFPage_GenerateContent(self._sayfa.raw)
        if uret is not None and not uret:
            raise RuntimeError("sayfa içeriği oluşturulamadı")

    # ── aday-91 F3: render ──
    def get_pixmap(self, matrix: "Matrix | None" = None, alpha: bool = False,
                   colorspace: "Colorspace | None" = None,
                   *args: object, **kwargs: object) -> "_Pixmap":
        """fitz-parite: sayfayı piksel-haritaya çevir (PNG-yolu).

        scale = matrix.a (Matrix(zoom, zoom)); colorspace kabul edilir-ama
        RGB-shim'dir (tüketiciler csRGB+alpha=False geçirir). REND_KILIDI
        altında (aday-82 deseni). set_dpi → PNG pHYs (tesseract-DPI-yolu).
        """
        self._kapandi()
        olcek = float(matrix.a) if matrix is not None else 1.0
        with REND_KILIDI:
            bitmap = self._sayfa.render(scale=olcek)
            resim = bitmap.to_pil().convert("RGBA" if alpha else "RGB")
        return _Pixmap(resim, alfa=alpha)

    def __repr__(self) -> str:
        return f"<pdfium-sayfa {self.number}>"


class _Kilitli:
    """pdfium parolasız-açamadı → pymupdf-parite kilitli-doküman."""

    is_encrypted = True
    needs_pass = True
    page_count = 0
    is_closed = False

    def __len__(self) -> int:
        return 0

    def __getitem__(self, _i: int) -> object:
        raise ValueError("şifreli belge: parola gerekli (aday-91 F1)")

    def close(self) -> None:
        self.is_closed = True

    def __enter__(self) -> "_Kilitli":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class _Belge:
    """fitz.Document-parite (F1): len/page_count/[i]/close/with/encrypted."""

    def __init__(self, ic: object) -> None:
        self._ic = ic
        self.is_closed = False
        self._fontlar: dict[str, tuple[object, object]] = {}

    # pymupdf-parite: açık-parolalı-yok → şifreli-DEĞİL
    is_encrypted = False
    needs_pass = False
    # aday-95 B2: shim yalnız-PDF-açar → is_pdf-paritesi (table_evidence
    # L213/L346 'doc.is_pdf' AttributeError'ı bu-bulguyla-kapandı).
    is_pdf = True

    @property
    def page_count(self) -> int:
        if self.is_closed:
            raise ValueError("document closed")
        with REND_KILIDI:
            try:
                return int(len(self._ic))
            except pdfium.PdfiumError as e:
                if self.is_closed:
                    raise ValueError("document closed") from e
                raise

    def __len__(self) -> int:
        return self.page_count

    @_kilitli
    def __getitem__(self, i: int) -> _Sayfa:
        if self.is_closed:
            raise ValueError("document closed")
        n = self.page_count
        if isinstance(i, bool) or not isinstance(i, int):
            raise TypeError("sayfa-indisi int olmalı")
        if i < 0:
            i += n
        if not (0 <= i < n):
            raise IndexError("sayfa-indisi-aralık-dışı")
        return _Sayfa(self._ic[i], i, belge=self)

    def load_page(self, i: int) -> _Sayfa:
        """pymupdf-parite: doc.load_page(i) ≡ doc[i] (aday-91 F2; pdf_html)."""
        if self.is_closed:
            # pymupdf-probe-kanıtı: load_page-kapalı → 'closed or encrypted'
            raise ValueError("document closed or encrypted")
        return self[i]

    @_kilitli
    def new_page(self, pno: int = -1, width: float = 595.0,
                 height: float = 842.0, **kwargs: object) -> _Sayfa:
        if kwargs:
            raise TypeError(
                f"new_page: desteklenmeyen seçenek(ler): {', '.join(kwargs)}"
            )
        if self.is_closed:
            raise ValueError("document closed")
        if pno == -1:
            index = None
        else:
            index = int(pno)
            if index < 0 or index > len(self._ic):
                raise RuntimeError("bad page number(s)")
        sayfa = self._ic.new_page(float(width), float(height), index=index)
        return _Sayfa(sayfa, len(self._ic) - 1 if index is None else index,
                      belge=self)

    def _metin_fontu(self, fontname: str) -> object:
        ad = _STANDART_FONT_ADLARI.get(str(fontname).lower(), "Helvetica")
        if ad in self._fontlar:
            return self._fontlar[ad][1]
        raw = pdfium.raw
        for yol in _unicode_font_adaylari(ad):
            try:
                veri = yol.read_bytes()
            except OSError:
                continue
            tampon = ctypes.create_string_buffer(veri)
            font = raw.FPDFText_LoadFont(
                self._ic.raw,
                ctypes.cast(tampon, ctypes.POINTER(ctypes.c_ubyte)),
                len(veri),
                getattr(raw, "FPDF_FONT_TRUETYPE", 2),
                1,
            )
            if font:
                self._fontlar[ad] = (tampon, font)
                return font
        font = raw.FPDFText_LoadStandardFont(self._ic.raw, ad.encode("ascii"))
        if not font:
            raise RuntimeError(f"yazı tipi yüklenemedi: {ad}")
        self._fontlar[ad] = (None, font)
        return font

    @_kilitli
    def save(self, filename: str, **kwargs: object) -> None:
        if kwargs:
            raise TypeError(
                f"save: desteklenmeyen seçenek(ler): {', '.join(kwargs)}"
            )
        if self.is_closed:
            raise ValueError("document closed")
        self._ic.save(str(filename))

    @_kilitli
    def close(self) -> None:
        if self.is_closed:
            return
        with REND_KILIDI:
            self._ic.close()
        self._fontlar.clear()
        self.is_closed = True

    def __enter__(self) -> "_Belge":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


@_kilitli
def open(*args: object, **kwargs: object) -> "_Belge | _Kilitli":  # noqa: A001
    """fitz.open-parite (F1): yol/bytes/akış → _Belge/_Kilitli.

    İstisna-paritesi: 0-bayt → EmptyFileError; %PDF-imzası-yok/bozuk →
    FileDataError; yok-yol → FileNotFoundError (doğal). pymupdf-lazy-
    açma-farkı: içerik-EAGER-okunur (F1-parite basitliği; F5-parite-süitinde
    gözden-geçirilir).
    """
    if not args and not kwargs:
        return _Belge(pdfium.PdfDocument.new())
    if len(args) == 1 and not kwargs:
        kaynak = args[0]
    elif "filename" in kwargs:
        kaynak = kwargs["filename"]
    elif "stream" in kwargs:
        kaynak = kwargs["stream"]
    else:
        raise TypeError("open: tek-kaynak (yol/bytes/akış) beklenir")
    if isinstance(kaynak, (str, os.PathLike)):
        data = pathlib.Path(kaynak).read_bytes()
    elif isinstance(kaynak, (bytes, bytearray)):
        data = bytes(kaynak)
    elif hasattr(kaynak, "read"):
        data = kaynak.read()
        if isinstance(data, str):
            data = data.encode("utf-8", "surrogateescape")
    else:
        raise TypeError("open: yol/bytes/akış beklenir")
    if not data:
        raise EmptyFileError("cannot open empty document")
    if not data.startswith(b"%PDF-"):
        raise FileDataError("cannot recognize version marker")
    try:
        ic = pdfium.PdfDocument(input=data)
    except pdfium.PdfiumError as e:
        if _parola_hatasi(e):
            return _Kilitli()
        raise FileDataError(str(e)) from e
    return _Belge(ic)


class _Pixmap:
    """fitz.Pixmap-parite iskeleti (aday-91 F3).

    Yüzey: width/height/n/alpha/set_dpi/tobytes('png'). PNG pHYs-metadata
    set_dpi'den gelir (ocr_compare/ocr_filtre tesseract-DPI-yolu).
    """

    def __init__(self, resim: object, alfa: bool = False,
                 dpi: tuple[int, int] = (72, 72)) -> None:
        self._resim = resim
        self.width = int(resim.width)
        self.height = int(resim.height)
        self.n = 4 if alfa else 3
        self.alpha = alfa
        self._dpi = dpi

    def set_dpi(self, x: int, y: int) -> None:
        self._dpi = (int(x), int(y))

    def tobytes(self, fmt: str = "png", *args: object, **kwargs: object) -> bytes:
        sekil = fmt.lower().lstrip(".")
        buf = io.BytesIO()
        if sekil in ("png",):
            self._resim.save(buf, format="PNG", dpi=self._dpi)
        elif sekil in ("jpg", "jpeg"):
            self._resim.save(buf, format="JPEG", dpi=self._dpi)
        elif sekil == "ppm":
            self._resim.save(buf, format="PPM")
        else:
            raise NotImplementedError(f"aday-91 F3: tobytes({fmt!r})")
        return buf.getvalue()

    def __repr__(self) -> str:
        return f"<pdfium-pixmap {self.width}x{self.height} n={self.n}>"
