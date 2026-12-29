"""Kitap Çevir için tarama kalitesi ve OCR ön kapısı.

Taranmış PDF'te OCR'ı çalıştırmadan önce görüntü kalitesi ölçülür (çözünürlük,
bulanıklık, kontrast, eğim, arka plan düzensizliği). Düşük kaliteli taramada
OCR'ın doğru olması beklenmez; kullanıcı yeniden taramaya yönlendirilir.
OCR çalıştırıldıktan sonra güven ve sayfa kapsamı ölçülür; çeviri ancak bu
kapı geçilirse başlatılır.

Modül ağa çıkmaz; OCR yalnız yerel Tesseract ile yapılır.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

try:  # numpy/PIL görüntü ölçümleri için gerekli
    import numpy as _np
except Exception:  # pragma: no cover - kurulumsuz ortamda net hata verilir
    _np = None

# Kalibrasyon eşikleri (sentetik ve gerçek tarama örnekleriyle ayarlandı).
_BLUR_IYI = 600.0
_BLUR_ORTA = 250.0
_BLUR_KOTU = 80.0
_EGIM_ORTA = 3.0
_EGIM_KOTU = 6.0
_EGIM_HASSAS = 1.5
_ARKA_PLAN_ORTA = 4.0
_ARKA_PLAN_KOTU = 8.0
_CONTRAST_IYI = 100.0
_CONTRAST_ORTA = 70.0
_CONTRAST_KOTU = 40.0


class TaramaHatasi(RuntimeError):
    """PDF okunamadı veya görüntü işlenemedi."""


@dataclass(frozen=True)
class SayfaTarama:
    page: int
    dpi: float | None
    blur: float
    contrast: float
    brightness: float
    skew: float
    bg_noise: float
    score: int
    status: str  # iyi / orta / dusuk
    issues: tuple[str, ...]


@dataclass(frozen=True)
class TaramaRaporu:
    pages: tuple[SayfaTarama, ...]
    score: int
    status: str
    advice: str
    scanned_pages: tuple[int, ...]
    total_pages: int


@dataclass(frozen=True)
class SayfaOcr:
    page: int
    text: str
    confidence: float
    visible: int
    candidates: int
    error: str = ""

    @property
    def bos(self) -> bool:
        return not self.text.strip()


@dataclass(frozen=True)
class OcrRaporu:
    pages: tuple[SayfaOcr, ...]
    hedef_sayfa: int
    ok_sayfa: int
    bos_sayfa: int
    hata_sayfa: int
    ortalama_guven: float
    kapsama: float
    durum: str  # iyi / orta / dusuk
    uyarilar: tuple[str, ...]


def _durum(score: int) -> str:
    if score >= 82:
        return "iyi"
    if score >= 60:
        return "orta"
    return "dusuk"


def _gri_dizi(gri: Any) -> Any:
    if _np is None:
        raise TaramaHatasi("Görüntü analizi için numpy gerekli.")
    return _np.asarray(gri, dtype=_np.float32)


def _olcekle(gri: Any, genislik: int = 800) -> Any:
    from PIL import Image
    im = Image.fromarray(gri.astype("uint8"), mode="L")
    oran = genislik / max(1, im.width)
    if abs(oran - 1.0) < 0.01:
        return _np.asarray(im, dtype=_np.float32)
    im = im.resize((genislik, max(1, int(im.height * oran))), Image.Resampling.LANCZOS)
    return _np.asarray(im, dtype=_np.float32)


def goruntu_analiz(gri: Any, dpi: float | None = None, *, page: int = 1) -> SayfaTarama:
    """Gri tonlu sayfa dizisinden kalite metrikleri ve risk skoru üretir."""
    arr = _gri_dizi(gri)
    if arr.ndim == 3:
        arr = arr.mean(axis=2)
    if arr.size == 0:
        raise TaramaHatasi("Boş sayfa görüntüsü.")
    g = _olcekle(arr)
    lap = (-4 * g + _np.roll(g, 1, 0) + _np.roll(g, -1, 0)
           + _np.roll(g, 1, 1) + _np.roll(g, -1, 1))
    blur = float(lap[1:-1, 1:-1].var()) if g.shape[0] > 2 and g.shape[1] > 2 else 0.0
    contrast = float(_np.percentile(g, 95) - _np.percentile(g, 5))
    brightness = float(g.mean())

    from PIL import Image, ImageFilter
    kucuk = Image.fromarray(g.astype("uint8"), mode="L")
    med = kucuk.filter(ImageFilter.MedianFilter(size=15))
    bg_noise = float(_np.asarray(med, dtype=_np.float32).std())

    egim = 0.0
    if g.min() < g.max():
        esik = (float(_np.percentile(g, 10)) + float(g.mean())) / 2
        bin_img = Image.fromarray(((g < esik) * 255).astype("uint8"), mode="L")
        bin_img.thumbnail((400, 700), Image.Resampling.LANCZOS)
        en_iyi = -1.0
        for aci in _np.arange(-7.0, 7.01, 0.5):
            donmus = bin_img.rotate(float(aci), resample=Image.Resampling.BILINEAR,
                                    fillcolor=0)
            satirlar = _np.asarray(donmus, dtype=_np.float32).sum(axis=1)
            deger = float(satirlar.var())
            if deger > en_iyi:
                en_iyi = deger
                egim = float(aci)

    issues: list[str] = []
    score = 100
    if dpi is not None:
        if dpi < 150:
            score -= 35
            issues.append(f"Çözünürlük çok düşük (~{dpi:.0f} DPI)")
        elif dpi < 200:
            score -= 20
            issues.append(f"Çözünürlük düşük (~{dpi:.0f} DPI)")
        elif dpi < 300:
            score -= 8
            issues.append(f"Çözünürlük önerilenin altında (~{dpi:.0f} DPI)")
    if blur < _BLUR_KOTU:
        score -= 30
        issues.append("Sayfa belirgin biçimde bulanık")
    elif blur < _BLUR_ORTA:
        score -= 15
        issues.append("Hafif bulanıklık var")
    elif blur < _BLUR_IYI:
        score -= 6
    if contrast < _CONTRAST_KOTU:
        score -= 30
        issues.append("Kontrast çok düşük")
    elif contrast < _CONTRAST_ORTA:
        score -= 15
        issues.append("Kontrast düşük")
    elif contrast < _CONTRAST_IYI:
        score -= 6
    if brightness < 50 or brightness > 245:
        score -= 15
        issues.append("Parlaklık aşırı (çok koyu veya çok açık)")
    elif brightness < 80 or brightness > 235:
        score -= 6
    if abs(egim) > _EGIM_KOTU:
        score -= 25
        issues.append(f"Sayfa ciddi eğik (~{abs(egim):.1f}°)")
    elif abs(egim) > _EGIM_ORTA:
        score -= 12
        issues.append(f"Sayfa eğik (~{abs(egim):.1f}°)")
    elif abs(egim) > _EGIM_HASSAS:
        score -= 4
    if bg_noise > _ARKA_PLAN_KOTU:
        score -= 20
        issues.append("Arka plan gürültüsü/bleed-through belirtisi güçlü")
    elif bg_noise > _ARKA_PLAN_ORTA:
        score -= 10
        issues.append("Arka plan düzensizliği var (leke/bleed-through olabilir)")
    elif bg_noise > 2.0:
        score -= 4
    score = max(0, min(100, int(score)))
    return SayfaTarama(page=page, dpi=dpi, blur=round(blur, 1),
                       contrast=round(contrast, 1), brightness=round(brightness, 1),
                       skew=round(egim, 1), bg_noise=round(bg_noise, 2),
                       score=score, status=_durum(score), issues=tuple(issues))


def _gomulu_dpi(doc: Any, page: Any) -> float | None:
    sayfa_alani = max(1.0, page.rect.width * page.rect.height)
    degerler: list[float] = []
    try:
        for bilgi in page.get_images(full=True):
            xref, gen, yuk = bilgi[0], bilgi[2], bilgi[3]
            if gen <= 1 or yuk <= 1:
                continue
            for rect in page.get_image_rects(xref):
                alan = rect.width * rect.height
                if alan < sayfa_alani * 0.25:
                    continue
                dx = gen / max(0.01, rect.width / 72.0)
                dy = yuk / max(0.01, rect.height / 72.0)
                degerler.append(min(dx, dy))
    except Exception:
        return None
    return round(max(degerler), 1) if degerler else None


def sayfa_tarama(pdf_path: str | Path, page_no: int, *, dpi: int = 110) -> SayfaTarama:
    """PDF'nin tek fiziksel sayfasını değerlendirir (1-tabanlı sayfa)."""
    if _np is None:
        raise TaramaHatasi("Görüntü analizi için numpy gerekli.")
    import fitz
    try:
        with fitz.open(str(pdf_path)) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                raise TaramaHatasi("Dosya PDF değil veya şifreli.")
            if page_no < 1 or page_no > len(doc):
                raise TaramaHatasi(f"Geçersiz fiziksel sayfa: {page_no}.")
            page = doc[page_no - 1]
            gomulu = _gomulu_dpi(doc, page)
            mat = fitz.Matrix(dpi / 72.0, dpi / 72.0)
            pix = page.get_pixmap(matrix=mat, colorspace=fitz.csGRAY, alpha=False)
            arr = _np.frombuffer(pix.samples, dtype=_np.uint8).reshape(
                pix.height, pix.width).copy()
            return goruntu_analiz(arr, dpi=gomulu, page=page_no)
    except TaramaHatasi:
        raise
    except Exception as exc:
        raise TaramaHatasi(f"Sayfa görüntüsü değerlendirilemedi: {exc}") from exc


def _tavsiye(status: str) -> str:
    if status == "iyi":
        return "Tarama kalitesi iyi; OCR güvenilir olma eğilimindedir."
    if status == "orta":
        return ("Tarama kalitesi orta. OCR sonrası düşük güvenli sayfaları gözden geçirin; "
                "mümkünse 300 DPI gri tonlamalı yeniden tarayın.")
    return ("Tarama kalitesi düşük. 300 DPI gri tonlamalı yeniden tarama, eğim düzeltme "
            "ve kontrast iyileştirme önerilir; OCR hatalı olabilir.")


def tarama_raporu(pdf_path: str | Path, pages: list[int] | None = None,
                  *, max_pages: int = 6) -> TaramaRaporu:
    """Örnek sayfalardan toplu tarama kalitesi raporu üretir."""
    import fitz
    with fitz.open(str(pdf_path)) as doc:
        toplam = len(doc)
    if toplam == 0:
        raise TaramaHatasi("PDF boş.")
    if pages:
        secilen = sorted({int(p) for p in pages if 1 <= int(p) <= toplam})[:max_pages]
    else:
        if toplam <= max_pages:
            secilen = list(range(1, toplam + 1))
        else:
            adim = (toplam - 1) / (max_pages - 1)
            secilen = sorted({int(round(1 + i * adim)) for i in range(max_pages)})
    sonuclar = tuple(sayfa_tarama(pdf_path, p) for p in secilen)
    en_kotu = min(sonuclar, key=lambda s: s.score) if sonuclar else None
    score = en_kotu.score if en_kotu else 0
    status = _durum(score)
    return TaramaRaporu(pages=sonuclar, score=score, status=status,
                        advice=_tavsiye(status), scanned_pages=tuple(secilen),
                        total_pages=toplam)


def pdf_sayfa_dokumu(pdf_path: str | Path, *, min_chars: int = 50
                     ) -> tuple[int, list[str], list[int]]:
    """(toplam sayfa, sayfa metinleri, taranmış sayfa numaraları).

    Metin katmanı çok kısa olan sayfalar taranmış adayı sayılır. Bu bir tanı
    çıkarımıdır; gerçek görüntü tabanlı sayfada yanlış pozitif olabilir.
    """
    import fitz
    try:
        with fitz.open(str(pdf_path)) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                raise TaramaHatasi("Dosya PDF değil veya şifreli.")
            metinler: list[str] = []
            taranmis: list[int] = []
            for sira, page in enumerate(doc, 1):
                metin = page.get_text("text") or ""
                metinler.append(metin)
                if len("".join(metin.split())) < min_chars:
                    taranmis.append(sira)
            return len(doc), metinler, taranmis
    except TaramaHatasi:
        raise
    except Exception as exc:
        raise TaramaHatasi(f"PDF metni okunamadı: {exc}") from exc


# ── OCR kapısı ─────────────────────────────────────────────────────


def ocr_sayfa(pdf_path: str | Path, page_no: int, *, dpi: int = 250,
              dil: str = "tur+eng", min_guven: float = 50.0,
              zaman_asimi: int = 90) -> SayfaOcr:
    """Tek fiziksel sayfayı Tesseract TSV ile okur; güven ve kapsama döndürür."""
    import fitz
    from pdfchat_ocr_compare import MAX_EDGE, MAX_PIXELS
    from pdfchat_ocr_filtre import SCOPE_ALL, filter_candidates, metin_uret, tsv_oku

    def _hata(mesaj: str) -> SayfaOcr:
        return SayfaOcr(page=page_no, text="", confidence=0.0, visible=0,
                        candidates=0, error=mesaj)

    try:
        with fitz.open(str(pdf_path)) as doc:
            if not doc.is_pdf or doc.is_encrypted or doc.needs_pass:
                return _hata("Dosya PDF değil veya şifreli; OCR yapılamadı.")
            if page_no < 1 or page_no > len(doc):
                return _hata(f"Geçersiz fiziksel sayfa: {page_no}.")
            page = doc[page_no - 1]
            rect = page.rect
            scale = dpi / 72.0
            gen = int(rect.width * scale + 1)
            yuk = int(rect.height * scale + 1)
            if gen <= 1 or yuk <= 1 or gen > MAX_EDGE or yuk > MAX_EDGE or gen * yuk > MAX_PIXELS:
                return _hata(f"Fiziksel sayfa {page_no}: {dpi} DPI görüntü güvenli sınırı aşıyor.")
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale),
                                  colorspace=fitz.csRGB, alpha=False)
            pix.set_dpi(dpi, dpi)
            goruntu = pix.tobytes("png")
            del pix
    except Exception as exc:
        return _hata(f"PDF görüntüsü okunamadı: {exc}")

    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    tesseract = shutil.which("tesseract") or "tesseract"
    try:
        calisma = subprocess.run(
            [tesseract, "stdin", "stdout", "-l", dil, "--oem", "3", "--psm", "3", "tsv"],
            input=goruntu, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=zaman_asimi, env=env, check=False)
    except FileNotFoundError:
        return _hata("Tesseract kurulu değil; yerel OCR yapılamadı.")
    except subprocess.TimeoutExpired:
        return _hata(f"Tesseract {zaman_asimi} saniyede tamamlanmadı.")
    except Exception as exc:
        return _hata(f"Tesseract çalıştırılamadı: {exc}")
    if calisma.returncode:
        return _hata("Tesseract OCR çalışamadı; dil verilerini kontrol edin.")

    try:
        adaylar = tsv_oku(calisma.stdout, scale)
        page_dict = {"page_bbox_pdf": [0.0, 0.0, rect.width, rect.height],
                     "elements": [], "counts": {}, "warnings": []}
        gorunen, _gizlenen, _rapor = filter_candidates(
            page_dict, adaylar, SCOPE_ALL, min_guven)
        metin = metin_uret(gorunen)
    except Exception as exc:
        return _hata(f"OCR sonucu ayrıştırılamadı: {exc}")
    if not metin.strip():
        return SayfaOcr(page=page_no, text="", confidence=0.0, visible=0,
                        candidates=len(adaylar), error="OCR bu sayfada metin üretmedi.")
    guvenler = []
    for kelime in gorunen:
        try:
            guvenler.append(float(kelime.get("confidence", 0.0)))
        except (TypeError, ValueError):
            pass  # bozuk güven alanı ortalamayı düşürmez
    ort = sum(guvenler) / len(guvenler) if guvenler else 0.0
    return SayfaOcr(page=page_no, text=metin.strip(), confidence=round(ort, 1),
                    visible=len(gorunen), candidates=len(adaylar))


def _ocr_durumu(hedef: int, ok: int, ortalama: float, kapsama: float,
                hata: int, bos: int) -> tuple[str, tuple[str, ...]]:
    uyarilar: list[str] = []
    if hedef == 0:
        return "iyi", ()
    if ok == 0:
        return "dusuk", ("Hiçbir taranmış sayfadan metin üretilemedi.",)
    if kapsama < 0.5:
        uyarilar.append(f"Taranmış sayfaların yalnız {kapsama * 100:.0f}%'inden metin üretildi.")
    if ortalama < 45:
        uyarilar.append(f"Ortalama OCR güveni çok düşük ({ortalama:.0f}/100).")
    if bos:
        uyarilar.append(f"{bos} sayfa boş OCR sonucu verdi.")
    if hata:
        uyarilar.append(f"{hata} sayfada OCR hatası oluştu.")
    if ok == 0 or kapsama < 0.5 or ortalama < 45:
        return "dusuk", tuple(uyarilar)
    if kapsama < 0.85 or ortalama < 65 or hata > 0 or bos > 0:
        return "orta", tuple(uyarilar)
    return "iyi", tuple(uyarilar)


def ocr_ve_metin_birlestir(
    pdf_path: str | Path,
    sayfa_metinleri: list[str],
    taranmis_sayfalar: list[int],
    *,
    progress: Callable[[int, int], None] | None = None,
    iptal: Callable[[], bool] | None = None,
    dpi: int = 250,
    min_guven: float = 50.0,
) -> tuple[str, OcrRaporu]:
    """Taranmış sayfaları OCR'lar ve tüm sayfa metinlerini birleştirir."""
    hedef = list(taranmis_sayfalar)
    toplam_sayfa = len(sayfa_metinleri)
    sonuclar: dict[int, SayfaOcr] = {}
    for sira, sayfa in enumerate(hedef, 1):
        if iptal is not None and iptal():
            break
        sonuclar[sayfa] = ocr_sayfa(pdf_path, sayfa, dpi=dpi, min_guven=min_guven)
        if progress is not None:
            progress(sira, len(hedef))
    ham_metin: list[str] = []
    for sira in range(1, toplam_sayfa + 1):
        if sira in sonuclar and not sonuclar[sira].bos:
            metin = sonuclar[sira].text
        else:
            metin = sayfa_metinleri[sira - 1] if sira - 1 < len(sayfa_metinleri) else ""
        if metin.strip():
            ham_metin.append(metin.strip())
    birlesik = "\n\n".join(ham_metin)
    sonuc_listesi = tuple(sonuclar[p] for p in hedef if p in sonuclar)
    ok = [s for s in sonuc_listesi if not s.bos]
    bos = sum(1 for s in sonuc_listesi if s.bos and not s.error)
    hata = sum(1 for s in sonuc_listesi if s.error and s.bos)
    ortalama = (sum(s.confidence for s in ok) / len(ok)) if ok else 0.0
    kapsama = (len(ok) / len(hedef)) if hedef else 1.0
    durum, uyarilar = _ocr_durumu(len(hedef), len(ok), ortalama, kapsama, hata, bos)
    return birlesik, OcrRaporu(
        pages=sonuc_listesi, hedef_sayfa=len(hedef), ok_sayfa=len(ok),
        bos_sayfa=bos, hata_sayfa=hata, ortalama_guven=round(ortalama, 1),
        kapsama=round(kapsama, 3), durum=durum, uyarilar=uyarilar)
