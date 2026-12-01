"""aday-86 (86a+86b): sayfa-başı OCR netleştirme + Sürüm-2.2 filtre portu.

Kullanıcı-sorusu (2026-11-15): "belli bir sayfada yahut ilgili tabloyu göstermek
için sadece ilgili sayfayı OCR ile netleştirmek mümkün olur mu". Kaynak:
Drive "Sürüm 2.2 - OCR Filtresi" klasöründeki ocr_filter.py (başka uygulama;
Haskell/PDFium-element girdisi) — burada saf-Python portuna uyarlandı:
adaylar tesseract TSV'den (image_to_data eşleniği, CLI: `... tsv`), yerel
çapa kutuları PyMuPDF `get_text("words")`'ten gelir. Koordinatlar px→PDF-punto
(scale=dpi/72; iki-kaynak-da y-başa-doğru → düz-bölme yeterli).

İlkeler (Sürüm 2.2'den aynen): filtre SEZGİSELDIR — yanlış-pozitif ve gizlenen
gerçek-metin mümkündür; ham-adaylar saklanır; "Otomatik" kapsam yeterli-yerel-
eşleşme yoksa sessizce-veri-kaybetmek yerine tüm-sayfaya döner ve uyarır.

Entegrasyon: pdfchat_ocr_index.build_index sayfa-başı metni buradan alır
(hata-mesajları compare_page sözleşmesiyle aynı: 'metin üretmedi',
'boyut sınırını', 'Tesseract OCR çalışamadı', 'Tesseract veya etkin PDF
bulunamadı' — build_index hata-sınıflandırması bozulmaz). 86a: tek-sayfa
netleştirme = build_index target_range yolunda zaten sayfa-başına çağrı.
86c: belge-doğrulama katmanı (IBAN mod-97 / TCKN iki-mod-10 / tutar-biçim /
tarih-mantığı) — YALNIZ-bayrak: metin DEĞİŞMEZ, sessiz-düzeltme-yok;
fallback_filtrele ile yükleme-zamanı tarama-OCR da filtrelenir (best-effort,
her-sorunda ham-metin-korunur — asla-daha-kötü-değil).
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from math import floor, isfinite
from pathlib import Path
from typing import Any

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

SCOPE_AUTO = "Otomatik"
SCOPE_NATIVE = "PDF metin alanları"
SCOPE_ALL = "Tüm sayfa"
SCOPES = (SCOPE_AUTO, SCOPE_NATIVE, SCOPE_ALL)
DEFAULT_CONFIDENCE = 50
AUTO_MATCH_RATIO = 0.50
AUTO_MIN_MATCHES = 2
FILTER_VERSION = "pdfchat-ocr-filtre-v1"
REASON_LABELS = {
    "low_confidence": "Güven eşiğinin altında",
    "symbol_only": "Yalnızca sembollerden oluşuyor",
    "outside_pdf_text": "PDF metin alanıyla eşleşmiyor",
    "invalid_bbox": "Koordinat kutusu geçersiz",
    "manual_hide": "Kullanıcı tarafından gizlendi",
}

# v44/pdfchat_errors ile aynı logger-adı; bu yaprak-modül yalnız 86c raporlarında
# ve filtre-best-effort günlüklerinde kullanır.
log = logging.getLogger("pdfchat")


def _box(value: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        result = tuple(float(part) for part in value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not all(isfinite(part) and abs(part) < 1.0e9 for part in result):
        return None
    if result[0] >= result[2] or result[1] >= result[3]:
        return None
    return result


def _area(box: tuple[float, float, float, float]) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


class _TextIndex:
    """Metin kutuları için küçük mekânsal dizin (Sürüm-2.2-portu)."""

    CELL = 32.0
    MAX_CELLS = 2048

    def __init__(self, page: dict):
        page_box = _box(page.get("page_bbox_pdf"))
        max_area = _area(page_box) * 0.25 if page_box else None
        self.anchors: list[dict] = []
        self.grid: dict[tuple[int, int], list[int]] = {}
        self.large: list[int] = []
        self.skipped_large = 0
        for element in page.get("elements", []):
            if element.get("kind") != "text":
                continue
            content = element.get("text")
            if isinstance(content, str) and not content.strip():
                continue
            bounds = _box(element.get("bbox_pdf"))
            if bounds is None:
                continue
            if max_area is not None and _area(bounds) > max_area:
                self.skipped_large += 1
                continue
            left, bottom, right, top = bounds
            expanded = (left - 1.0, bottom - 2.0, right + 1.0, top + 2.0)
            index = len(self.anchors)
            self.anchors.append({"id": str(element.get("id", "")), "box": bounds, "expanded": expanded})
            cells = self._cells(expanded)
            if cells is None:
                self.large.append(index)
            else:
                for cell in cells:
                    self.grid.setdefault(cell, []).append(index)

    @classmethod
    def _cells(cls, bounds: tuple[float, float, float, float]):
        left, bottom, right, top = (floor(part / cls.CELL) for part in bounds)
        count = (right - left + 1) * (top - bottom + 1)
        if count > cls.MAX_CELLS:
            return None
        return ((x, y) for x in range(left, right + 1) for y in range(bottom, top + 1))

    def best_match(self, bounds: tuple[float, float, float, float]) -> tuple[str | None, float]:
        cells = self._cells(bounds)
        if cells is None:
            # Aşırı büyük OCR kutusunu bir metin satırına zorla eşleştirme.
            return None, 0.0
        indices = set(self.large)
        for cell in cells:
            indices.update(self.grid.get(cell, ()))
        best_id, best_score = None, 0.0
        candidate_area = _area(bounds)
        candidate_height = bounds[3] - bounds[1]
        for idx in sorted(indices):
            anchor = self.anchors[idx]
            native = anchor["box"]
            native_height = native[3] - native[1]
            if candidate_height > 2.2 * native_height + 1.0:
                continue
            left, bottom, right, top = anchor["expanded"]
            overlap = (max(0.0, min(bounds[2], right) - max(bounds[0], left))
                       * max(0.0, min(bounds[3], top) - max(bounds[1], bottom)))
            score = overlap / candidate_area
            if score > best_score:
                best_id, best_score = anchor["id"], score
        return (best_id, best_score) if best_score >= 0.30 else (None, best_score)


def filter_candidates(page: dict, candidates: list[dict], scope: str = SCOPE_AUTO,
                      min_confidence: float = DEFAULT_CONFIDENCE,
                      hide_symbol_only: bool = True) -> tuple[list[dict], list[dict], dict]:
    """(gösterilenler, gizlenenler, filtre raporu) döndür; girdileri değiştirmez."""
    if scope not in SCOPES:
        raise ValueError("Bilinmeyen OCR filtre kapsamı.")
    try:
        threshold = float(min_confidence)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("OCR güven eşiği 0 ile 100 arasında olmalı.") from exc
    if not isfinite(threshold) or not 0 <= threshold <= 100:
        raise ValueError("OCR güven eşiği 0 ile 100 arasında olmalı.")

    index = _TextIndex(page)
    matches = []
    for word in candidates:
        bounds = _box(word.get("bbox_pdf"))
        matched_id, coverage = index.best_match(bounds) if bounds else (None, 0.0)
        matches.append((bounds, matched_id, coverage))
    matched_count = sum(matched_id is not None for _, matched_id, _ in matches)
    enough_native = (len(index.anchors) > 0 and matched_count >= AUTO_MIN_MATCHES
                     and matched_count >= len(candidates) * AUTO_MATCH_RATIO)
    if scope == SCOPE_NATIVE or (scope == SCOPE_AUTO and enough_native):
        effective = "pdf_text"
    else:
        effective = "whole_page"

    warnings = ["OCR filtresi sezgiseldir; grafikleri yazı sanabilir veya gerçek yazıları gizleyebilir."]
    if scope == SCOPE_AUTO and effective == "whole_page":
        warnings.append("Yeterli PDF metin eşleşmesi bulunamadı; otomatik olarak tüm sayfa OCR adayları kullanıldı.")
    if scope == SCOPE_NATIVE and not index.anchors:
        warnings.append("PDF metin kutusu bulunmadı; bu filtre tüm OCR adaylarını gizleyebilir. Tüm sayfa seçeneğini deneyin.")
    elif effective == "pdf_text" and matched_count < len(candidates):
        warnings.append("PDF metin alanları dışındaki gerçek yazılar da gizlenebilir. "
                        "OCR adayları (tümü) listesini kontrol edin veya Tüm sayfa kapsamını seçin.")
    if index.skipped_large:
        warnings.append(f"Çok büyük {index.skipped_large} PDF metin kutusu güvenilir çapa sayılmadı.")

    visible, hidden = [], []
    for word, (bounds, matched_id, coverage) in zip(candidates, matches, strict=False):
        item = dict(word)
        reasons = []
        if bounds is None:
            reasons.append("invalid_bbox")
        try:
            confidence = float(item.get("confidence"))
            if not isfinite(confidence):
                confidence = -1
        except (TypeError, ValueError, OverflowError):
            confidence = -1
        if confidence < threshold:
            reasons.append("low_confidence")
        if hide_symbol_only and not any(char.isalnum() for char in str(item.get("text") or "")):
            reasons.append("symbol_only")
        if effective == "pdf_text" and matched_id is None:
            reasons.append("outside_pdf_text")
        manual = item.get("ocr_manual") if item.get("ocr_manual") in ("show", "hide") else None
        if manual == "hide":
            reasons.append("manual_hide")
        shown = manual == "show" or (manual != "hide" and not reasons)
        item.update({"ocr_visible": shown, "ocr_manual": manual, "ocr_filter_reasons": reasons,
                     "ocr_native_text_id": matched_id, "ocr_native_overlap": round(coverage, 4)})
        (visible if shown else hidden).append(item)

    report = {
        "version": FILTER_VERSION, "requested_scope": scope, "effective_scope": effective,
        "auto_match_ratio": AUTO_MATCH_RATIO, "auto_min_matches": AUTO_MIN_MATCHES,
        "min_confidence": threshold, "hide_symbol_only": bool(hide_symbol_only),
        "native_text_boxes": len(index.anchors), "native_matched_candidates": matched_count,
        "candidate_count": len(candidates), "visible_count": len(visible), "hidden_count": len(hidden),
        "warnings": warnings,
    }
    return visible, hidden, report


def tsv_oku(tsv: str | bytes, scale: float) -> list[dict]:
    """Tesseract TSV (seviye-5 satırları) → filtre-adayları (bbox_pdf punto)."""
    kelimeler: list[dict] = []
    sayac = 0
    satirlar = (tsv.decode("utf-8", "replace") if isinstance(tsv, (bytes, bytearray))
                else str(tsv)).splitlines()
    for satir in satirlar[1:]:
        parcalar = satir.split("\t")
        if len(parcalar) < 12 or parcalar[0] != "5":
            continue
        metin = parcalar[11].strip()
        if not metin:
            continue
        try:
            sol, ust, gen, yuk = (float(parcalar[i]) for i in range(6, 10))
            guven = float(parcalar[10])
        except (TypeError, ValueError, IndexError):
            continue
        if not (isfinite(sol) and isfinite(ust) and isfinite(gen) and isfinite(yuk)):
            continue
        sayac += 1
        kelimeler.append({
            "id": f"ocr:{sayac}", "kind": "ocr_text", "origin": "tesseract_ocr",
            "text": metin, "confidence": guven,
            "bbox_px": [sol, ust, gen, yuk],
            # px→punto: y-başa-doğru iki-kaynakta-aynı → düz-bölme.
            "bbox_pdf": [sol / scale, ust / scale, (sol + gen) / scale, (ust + yuk) / scale],
            "block": int(parcalar[2]) if parcalar[2].isdigit() else 0,
            "par": int(parcalar[3]) if parcalar[3].isdigit() else 0,
            "line": int(parcalar[4]) if parcalar[4].isdigit() else 0,
        })
    return kelimeler


def metin_uret(gorunen: list[dict]) -> str:
    """Görünen adayları (block,par,line) sırasıyla satır-satır birleştir."""
    sirali = sorted(gorunen, key=lambda k: (k.get("block", 0), k.get("par", 0), k.get("line", 0)))
    satirlar: list[str] = []
    anahtar = None
    parca: list[str] = []
    for kelime in sirali:
        k = (kelime.get("block", 0), kelime.get("par", 0), kelime.get("line", 0))
        if anahtar is not None and k != anahtar:
            satirlar.append(" ".join(parca))
            parca = []
        anahtar = k
        parca.append(str(kelime.get("text", "")))
    if parca:
        satirlar.append(" ".join(parca))
    return "\n".join(satirlar).strip()


# ══════════════════════════════════════════════════════════════════
#  86c: BELGE-DOĞRULAMA KATMANI — yalnız-bayrak, sessiz-düzeltme-yok
# ══════════════════════════════════════════════════════════════════
IBAN_YAKALA = re.compile(r'\bTR[ ]?[0-9]{2}(?:[ ]?[0-9]{4}){4,6}[ ]?[0-9]{0,2}\b')
TCKN_YAKALA = re.compile(r'\b[1-9][0-9]{10}\b')
TCKN_BAGLAM = re.compile(r'(?:T\.?\s?C\.?|TCKN|Kimlik\s*No|Vergi)', re.IGNORECASE)
PARA_YAKALA = re.compile(r'\b[0-9][0-9.,]{1,20}[0-9]\b')
TARIH_YAKALA = re.compile(
    r'\b(?:0?[1-9]|[12][0-9]|3[01])[./](?:0?[1-9]|1[0-2])[./](?:19|20)[0-9]{2}\b')
AY_GUNLERI = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30,
              7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def iban_gecerli(aday: str) -> tuple[bool, str]:
    """IBAN mod-97 (ISO 13616); TR için 26-karakter kuralı da uygulanır."""
    s = aday.replace(" ", "").upper()
    if not re.fullmatch(r'[A-Z]{2}[0-9]{2}[0-9A-Z]{11,30}', s):
        return False, "IBAN biçimi tanınamadı"
    if s.startswith("TR") and len(s) != 26:
        return False, f"TR IBAN 26 karakter olmalı ({len(s)})"
    yer = s[4:] + s[:4]
    try:
        sayi = int("".join(str(int(ch, 36)) for ch in yer))
    except ValueError:
        return False, "IBAN karakterleri çözülemedi"
    if sayi % 97 == 1:
        return True, ""
    return False, "mod-97 kontrol hanesi uymuyor"


def tckn_gecerli(aday: str) -> tuple[bool, str]:
    """TCKN: 11 hane, ilk hane 0 değil, 10./11. hane mod-10 kontrolleri."""
    if not re.fullmatch(r'[1-9][0-9]{10}', aday):
        return False, "11 haneli olmalı ve 0 ile başlamamalı"
    d = [int(c) for c in aday]
    if (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10 != d[9]:
        return False, "10. hane kontrolü uymuyor"
    if sum(d[:10]) % 10 != d[10]:
        return False, "11. hane kontrolü uymuyor"
    return True, ""


def _tutar_durumu(aday: str) -> tuple[str, str]:
    """Para-biçimi: TR (1.250,00) ve EN (1,250.00) geçerli; karışık/uydurma şüpheli."""
    nokta, virgul = aday.count("."), aday.count(",")
    if nokta and virgul:
        if aday.rfind(",") > aday.rfind("."):
            ond = aday.rsplit(",", 1)[1]
        else:
            ond = aday.rsplit(".", 1)[1]
        if len(ond) <= 2:
            return "ok", ""
        return "şüpheli", f"ondalık uzunluk anormal ({len(ond)})"
    if virgul > 1:
        son = aday.rsplit(",", 1)[1]
        if len(son) == 2:
            return "şüpheli", "virgül-gruplamadan sonra ondalık-artığı"
        return "şüpheli", "birden çok virgül ve ondalık-yok"
    if nokta > 1:
        son = aday.rsplit(".", 1)[1]
        if len(son) == 3:
            return "ok", ""  # 1.250.000 → binlik
        if len(son) == 2:
            return "şüpheli", "nokta-gruplamadan sonra ondalık-artığı"
        return "şüpheli", "grup uzunluğu anormal"
    if virgul == 1:
        ond = aday.split(",", 1)[1]
        if len(ond) <= 2:
            return "ok", ""
        return "şüpheli", f"ondalık uzunluk anormal ({len(ond)})"
    if nokta == 1:
        ond = aday.split(".", 1)[1]
        if len(ond) <= 3:
            return "ok", ""
        return "şüpheli", f"ondalık uzunluk anormal ({len(ond)})"
    return "ok", ""


def _tarih_durumu(aday: str) -> tuple[str, str]:
    parcalar = aday.replace("/", ".").split(".")
    try:
        gun, ay, yil = (int(p) for p in parcalar)
    except ValueError:
        return "şüpheli", "tarih parçaları çözülemedi"
    if not 1900 <= yil <= 2100:
        return "şüpheli", f"yıl aralık-dışı ({yil})"
    if not 1 <= ay <= 12:
        return "şüpheli", f"ay aralık-dışı ({ay})"
    sinir = AY_GUNLERI[ay]
    if ay == 2 and (yil % 4 == 0 and (yil % 100 != 0 or yil % 400 == 0)):
        sinir = 29
    if not 1 <= gun <= sinir:
        return "şüpheli", f"gün ay için geçersiz ({gun}.{ay})"
    return "ok", ""


def belge_dogrula(metin: str, kayit_siniri: int = 50) -> dict:
    """OCR-metnindeki kritik-alanları doğrular — YALNIZ-bayrak (86c).

    Sessiz-düzeltme-YOK: metin değişmez; şüpheliler raporda listelenir.
    TCKN yalnız bağlam-satırında (TC/TCKN/Kimlik/Vergi) yakalanır — sıradan
    11-haneli numaralar gürültü olmasın. TUTAR/TARİH yalnız şüpheli-kayıt
    tutar (geçerliler gürültü). Sezgiseldir; eksik/yanıltıcı olabilir.
    """
    kayitlar: list[dict] = []
    supheli = 0

    def ekle(tur: str, deger: str, durum: str, neden: str, satir: int) -> None:
        nonlocal supheli
        if durum == "şüpheli":
            supheli += 1
        if len(kayitlar) < kayit_siniri:
            kayitlar.append({"tür": tur, "değer": deger, "durum": durum,
                             "neden": neden, "satır": satir})

    for i, satir in enumerate(metin.splitlines(), 1):
        for m in IBAN_YAKALA.finditer(satir):
            ok, neden = iban_gecerli(m.group())
            ekle("IBAN", m.group(), "ok" if ok else "şüpheli", neden, i)
        if TCKN_BAGLAM.search(satir):
            for m in TCKN_YAKALA.finditer(satir):
                ok, neden = tckn_gecerli(m.group())
                ekle("TCKN", m.group(), "ok" if ok else "şüpheli", neden, i)
        for m in PARA_YAKALA.finditer(satir):
            if TARIH_YAKALA.fullmatch(m.group()):
                continue  # tarih, tutar-scanında sahte-alarm olur
            durum, neden = _tutar_durumu(m.group())
            if durum == "şüpheli":
                ekle("TUTAR", m.group(), durum, neden, i)
        for m in TARIH_YAKALA.finditer(satir):
            durum, neden = _tarih_durumu(m.group())
            if durum == "şüpheli":
                ekle("TARİH", m.group(), durum, neden, i)
    return {"toplam": len(kayitlar), "şüpheli": supheli, "kayitlar": kayitlar}


@dataclass
class NetlestirSonuc:
    """compare_page.Comparison-uyumlu yüzey (.ocr alanı build_index'i bozmaz)."""
    number: int
    original: str
    metin: str
    rapor: dict = field(default_factory=dict)
    gorunen_n: int = 0
    aday_n: int = 0
    supheli: int = 0  # aday-86c: belge_dogrula şüpheli-sayısı (yalnız-bayrak)
    dogrulama: dict = field(default_factory=dict)
    width: int = 0
    height: int = 0
    elapsed: float = 0.0

    @property
    def ocr(self) -> str:
        return self.metin


def sayfa_ocr_netlestir(path: str, pages: list[str], number: int, *,
                        dpi: int | None = None, kapsam: str = SCOPE_AUTO,
                        min_guven: float = DEFAULT_CONFIDENCE) -> tuple[NetlestirSonuc | None, str]:
    """Tek sayfayı raster+TSV-OCR + filtre ile netleştir (86a+86b).

    Hata-mesajları pdfchat_ocr_compare.compare_page sözleşmesiyle aynıdır;
    build_index'in hata-sınıflandırması ('metin üretmedi', 'boyut sınırını',
    'Tesseract OCR çalışamadı', 'Tesseract veya etkin PDF bulunamadı')
    değişmeden çalışır.
    """
    from pdfchat_ocr_compare import DPI, MAX_EDGE, MAX_PIXELS, TIMEOUT  # yaprak-ekonomisi

    etkili_dpi = int(dpi) if dpi else DPI
    if not path or not Path(path).is_file():
        return None, 'Etkin PDF dosyasına erişilemiyor.'
    if number < 1 or number > len(pages):
        return None, f'Geçersiz fiziksel sayfa. Belge {len(pages)} sayfa.'
    try:
        import fitz
        before = os.stat(path)
        start = time.monotonic()
        with fitz.open(path) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return None, 'Dosya PDF değil veya şifreli; OCR yapılamadı.'
            if len(doc) != len(pages):
                return None, 'PDF ile yüklü metnin fiziksel sayfa sayısı uyuşmuyor; belgeyi yeniden açın.'
            page = doc[number - 1]
            rect = page.rect
            scale = etkili_dpi / 72
            width = int(rect.width * scale + 1)
            height = int(rect.height * scale + 1)
            if (width <= 1 or height <= 1 or width > MAX_EDGE or height > MAX_EDGE
                    or width * height > MAX_PIXELS):
                return None, (f'Fiziksel sayfa {number}: {etkili_dpi} DPI görüntü, '
                              'güvenli boyut sınırını aşıyor veya geçersiz.')
            # 86b yerel-çapa: yerel metin kutuları (punto; y-başa-doğru).
            yerel = [{"id": f"nat:{i}", "kind": "text",
                      "bbox_pdf": [w[0], w[1], w[2], w[3]], "text": w[4]}
                     for i, w in enumerate(page.get_text("words"))]
            page_dict = {"page_bbox_pdf": [0.0, 0.0, rect.width, rect.height],
                         "elements": yerel, "counts": {}, "warnings": []}
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale),
                                  colorspace=fitz.csRGB, alpha=False)
            width, height = pix.width, pix.height
            pix.set_dpi(etkili_dpi, etkili_dpi)
            image = pix.tobytes('png')
            del pix
        env = os.environ.copy()
        env['OMP_THREAD_LIMIT'] = '1'
        tesseract = shutil.which('tesseract') or 'tesseract'
        run = subprocess.run([tesseract, 'stdin', 'stdout', '-l', 'tur+eng',
                              '--oem', '3', '--psm', '3', 'tsv'],
                             input=image, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             timeout=TIMEOUT, env=env, check=False)
        if os.stat(path) != before:
            return None, 'PDF işlem sırasında değişti; sonuç kullanılmadı. Belgeyi yeniden açın.'
        if run.returncode:
            return None, ('Tesseract OCR çalışamadı. Tesseract ile Türkçe ve İngilizce '
                          'dil verilerini kontrol edin.')
        adaylar = tsv_oku(run.stdout, scale)
        gorunen, gizlenen, rapor = filter_candidates(page_dict, adaylar, kapsam, min_guven)
        metin = metin_uret(gorunen)
        if not metin:
            return None, 'OCR bu sayfada metin üretmedi; içerik bulunmadığı anlamına gelmez.'
        # aday-86c: doğrulama YALNIZ-bayrak — metin değişmez (sessiz-düzeltme-yok).
        dogrulama = belge_dogrula(metin)
        sonuc = NetlestirSonuc(number=number, original=pages[number - 1], metin=metin,
                               rapor=rapor, gorunen_n=len(gorunen), aday_n=len(adaylar),
                               supheli=dogrulama["şüpheli"], dogrulama=dogrulama,
                               width=width, height=height,
                               elapsed=time.monotonic() - start)
        return sonuc, ''
    except FileNotFoundError:
        return None, ('Tesseract veya etkin PDF bulunamadı. OCR için Tesseract ve '
                      'Türkçe/İngilizce dil verileri kurulmalıdır.')
    except subprocess.TimeoutExpired:
        return None, f'Tesseract {TIMEOUT} saniyede tamamlanmadı; kısmi çıktı kullanılmadı.'
    except Exception:
        return None, 'PDF görüntüsü veya OCR okunamadı; belgeyi ve yerel OCR kurulumunu kontrol edin.'


def fallback_filtrele(path: str, idx: int, image: Any, dpi: int, ham: str) -> str:
    """aday-86c: yükleme-zamanı tarama-OCR metnine filtre+doğrulama (best-effort).

    v44._try_ocr_fallback'ten çağrılır: ham metin image_to_string'ten gelir
    (değişmez davranış); burada İKİNCİ geçiş TSV (image_to_data) ile filtreli
    metin üretir. Kurallar:
    - Herhangi bir adım hata verirse çağıran ham metni korur (biz fırlatmayız;
      yine de fonksiyon hiçbir durumda ham'dan az alfanumerikli metin dönmez —
      %-60-oran-guard'ı).
    - 'Otomatik' kapsam: yerel-çapa-yetersizse tüm-sayfaya döner (sessiz-kayıp-yok).
    - Doğrulama YALNIZ-bayrak: log'a gider, metne dokunmaz.
    İkinci-OCR maliyeti yalnız seyrek-sayfalarda (ilk ≤200 sayfa) ödenir.
    """
    if not ham or not ham.strip():
        return ham
    import fitz
    import pytesseract

    with fitz.open(path) as doc:
        if idx < 0 or idx >= len(doc):
            return ham
        sayfa = doc[idx]
        yerel = [{"id": f"nat:{i}", "kind": "text",
                  "bbox_pdf": [w[0], w[1], w[2], w[3]], "text": w[4]}
                 for i, w in enumerate(sayfa.get_text("words"))]
        page_dict = {"page_bbox_pdf": [0.0, 0.0, sayfa.rect.width, sayfa.rect.height],
                     "elements": yerel, "counts": {}, "warnings": []}
    tsv = pytesseract.image_to_data(image, lang="tur+eng", timeout=30,
                                    config="--oem 3 --psm 6",
                                    output_type=pytesseract.Output.STRING)
    adaylar = tsv_oku(tsv, dpi / 72.0)
    gorunen, _gizlenen, rapor = filter_candidates(page_dict, adaylar)
    filtreli = metin_uret(gorunen)
    if not filtreli.strip():
        log.info("aday-86c filtre (sayfa %d): görünen-aday-yok; ham korunuyor", idx + 1)
        return ham
    ham_alnum = sum(c.isalnum() for c in ham)
    filtreli_alnum = sum(c.isalnum() for c in filtreli)
    if ham_alnum and filtreli_alnum < 0.6 * ham_alnum:
        log.warning("aday-86c filtre aşırı gizledi (ham %d → filtreli %d alfanumerik); "
                    "ham metin korunuyor", ham_alnum, filtreli_alnum)
        return ham
    dogrulama = belge_dogrula(filtreli)
    if dogrulama["şüpheli"]:
        ornek = [(k["tür"], k["değer"], k["neden"]) for k in dogrulama["kayitlar"]
                 if k["durum"] == "şüpheli"][:5]
        log.warning("aday-86c OCR doğrulama (sayfa %d): %d şüpheli alan; örnek=%s",
                    idx + 1, dogrulama["şüpheli"], ornek)
    else:
        log.info("aday-86c filtre (sayfa %d): %d/%d aday (%s); şüpheli-yok",
                 idx + 1, len(gorunen), len(adaylar), rapor.get("effective_scope", "?"))
    return filtreli
