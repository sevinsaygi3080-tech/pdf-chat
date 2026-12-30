"""PDF → HTML dönüştürücü (görüntüleyici için; işlik: görüntüleme denetimi).

PDF motoru olarak PyMuPDF veya pdfchat_fitz_compat üzerinden pypdfium2
kullanılabilir. Her fiziksel sayfa bir <div class='page' id='sayfa-N'>
bloğuna çevrilir. Önemli davranışlar:
- Her fiziksel sayfa HTML'de yer alır: metin katmanı olmayan (taranmış)
  sayfalar sessizce DÜŞÜRÜLMEZ; sayfa başlığı + yer tutucu not konur.
- Sayfa başlığı "Sayfa N / M" biçimindedir; görüntüleyici "Sayfaya git"
  bu başlık üzerinden find_text ile kaydırma yapar. Başlıkta
  case-değiştiren CSS YOKTUR — find_text birebir-eşleşir.
- Metin HTML-escape edilir (& < >); paragraflar çift satırsonu ile bölünür.
- Kelime sınırları span koordinatlarına göre kurulur; font değişimiyle
  bölünmüş bir kelimeye araya gereksiz boşluk konmaz.
- PDF'teki baskın font ailesi (serif/sans/mono) HTML font yığınına yansıtılır;
  sayfa yeniden akıtıldığı için piksel-birebir kopya hedeflenmez.
- Ağ erişimi yoktur; yalnız yerel dosya okur/yazar.
"""
from __future__ import annotations

import html as _html
import unicodedata
from collections import Counter
from pathlib import Path

# Eski `fitz` import adının deprecation uyarısını tek noktadan kapat:
# bu modül tek başına kullanıldığında da sessiz olsun.
import pdfchat_fitz_compat as _fitz_compat

_fitz_compat.uygula()

__all__ = ["convert_pdf_to_html", "EMPTY_PAGE_NOTICE"]

EMPTY_PAGE_NOTICE = (
    "Bu sayfada metin katmanı yok (taranmış sayfa olabilir). "
    "OCR dizini oluşturulursa bu sayfa da aramaya katılır."
)

_LIGATURLER = str.maketrans({
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi",
    "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st",
})
_FONT_STACKS = {
    "serif": "'DejaVu Serif', 'Noto Serif', 'Liberation Serif', Georgia, serif",
    "mono": "'DejaVu Sans Mono', 'Liberation Mono', monospace",
    "sans": "'DejaVu Sans', 'Noto Sans', 'Liberation Sans', sans-serif",
}


def _normalize_text(metin: str) -> str:
    return unicodedata.normalize("NFC", metin).translate(_LIGATURLER)


def _span_kalin(span: dict) -> bool:
    flags = int(span.get("flags", 0) or 0)
    font = str(span.get("font", "")).lower()
    return bool(flags & 16) or "bold" in font or "black" in font


def _span_egik(span: dict) -> bool:
    flags = int(span.get("flags", 0) or 0)
    font = str(span.get("font", "")).lower()
    return bool(flags & 2) or "italic" in font or "oblique" in font


def _span_mono(span: dict) -> bool:
    flags = int(span.get("flags", 0) or 0)
    font = str(span.get("font", "")).lower()
    return bool(flags & 8) or "mono" in font or "courier" in font


def _span_arasi_bosluk(onceki: dict, simdiki: dict,
                       yon: tuple[float, float] = (1.0, 0.0)) -> bool:
    """İki span arasında boşluk gerekip gerekmediğini yazı yönünde ölçer."""
    a = onceki.get("bbox")
    b = simdiki.get("bbox")
    if not a or not b or len(a) < 4 or len(b) < 4:
        return True
    dx, dy = yon
    if abs(dx) >= abs(dy):
        aralik = (a[0] - b[2]) if dx < 0 else (b[0] - a[2])
    else:
        aralik = (a[1] - b[3]) if dy < 0 else (b[1] - a[3])
    boy = max(float(onceki.get("size", 0.0)), float(simdiki.get("size", 0.0)), 1.0)
    return aralik > max(0.12 * boy, 0.5)


def _span_html(span: dict, metin: str, *, kalin_etiketi: bool = True) -> str:
    parca = _html.escape(_normalize_text(metin))
    if _span_mono(span):
        parca = f"<code>{parca}</code>"
    if kalin_etiketi and _span_kalin(span):
        parca = f"<strong>{parca}</strong>"
    if _span_egik(span):
        parca = f"<em>{parca}</em>"
    return parca


def _spanlari_birlestir(spanlar: list[dict], *, html: bool = False,
                        yon: tuple[float, float] = (1.0, 0.0),
                        kalin_etiketi: bool = True) -> str:
    parcalar: list[str] = []
    onceki: dict | None = None
    onceki_metin = ""
    for span in spanlar:
        metin = str(span.get("text", ""))
        if not metin:
            continue
        if (onceki is not None and parcalar
                and not onceki_metin[-1:].isspace()
                and not metin[:1].isspace()
                and _span_arasi_bosluk(onceki, span, yon)):
            parcalar.append(" ")
        if html:
            parcalar.append(_span_html(span, metin, kalin_etiketi=kalin_etiketi))
        else:
            parcalar.append(_normalize_text(metin))
        onceki = span
        onceki_metin = metin
    return "".join(parcalar).strip()


def convert_pdf_to_html(pdf_path: str, html_path: str) -> tuple[bool, str, int]:
    """PDF'i HTML'e çevirir. Dönüş: (başarılı, hata_mesajı, sayfa_sayısı)."""
    try:
        import fitz  # PyMuPDF veya pypdfium2 uyum katmanı
    except ImportError:
        return False, "PDF motoru kurulu değil (pip install pypdfium2)", 0

    try:
        if not Path(pdf_path).exists():
            return False, f"PDF dosyası bulunamadı: {pdf_path}", 0
    except OSError as e:
        return False, f"PDF dosyası denetlenemedi: {e}", 0

    try:
        doc = fitz.open(pdf_path)
    except (OSError, fitz.FileDataError) as e:
        # FileDataError: bozuk/şifreli içerik (OSError alt sınıfı DEĞİLDİR).
        return False, f"PDF açılamadı (bozuk veya şifreli olabilir): {e}", 0

    page_count = len(doc)
    # TEXT_PRESERVE_WHITESPACE | TEXT_DEHYPHENATE — ligatür/tire birleştirme
    text_flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE

    try:
        agirlik: Counter = Counter()
        font_agirlik: Counter = Counter()
        for page_num in range(page_count):
            for blok in doc.load_page(page_num).get_text("dict", flags=text_flags).get("blocks", []):
                for satir in blok.get("lines", []):
                    for span in satir.get("spans", []):
                        metin = _normalize_text(span.get("text", "")).strip()
                        if not metin:
                            continue
                        agirlik[round(float(span.get("size", 12.0)), 1)] += len(metin)
                        flags = int(span.get("flags", 0) or 0)
                        font = str(span.get("font", "")).lower()
                        if _span_mono(span):
                            font_agirlik["mono"] += len(metin)
                        elif (flags & 4) or "serif" in font or "times" in font:
                            font_agirlik["serif"] += len(metin)
                        else:
                            font_agirlik["sans"] += len(metin)
        govde = agirlik.most_common(1)[0][0] if agirlik else 12.0
        if govde <= 0:
            govde = 12.0
        dominant_font = font_agirlik.most_common(1)[0][0] if font_agirlik else "sans"
        font_stack = _FONT_STACKS[dominant_font]

        css = """
        <style>
            * { box-sizing: border-box; }
            body {
                font-family: __FONT_STACK__;
                font-size: 14px;
                line-height: 1.7;
                color: #333;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
                background: #fafafa;
                font-variant-ligatures: none;
            }
            .page {
                background: white;
                margin: 20px 0;
                padding: 40px 50px;
                border-radius: 4px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                page-break-after: always;
            }
            .page-header {
                color: #666;
                font-size: 12px;
                border-bottom: 1px solid #ddd;
                padding-bottom: 10px;
                margin-bottom: 20px;
                letter-spacing: 1px;
            }
            .paragraph {
                margin: 0.9em 0;
                text-align: left;
            }
            h1, h2, h3, h4 { margin: 1.1em 0 0.5em; color: #1a1a1a; }
            h1 { font-size: 26px; }
            h2 { font-size: 22px; }
            h3 { font-size: 18px; }
            h4 { font-size: 15px; }
            code {
                font-family: 'DejaVu Sans Mono', 'Liberation Mono', monospace;
                font-size: 0.9em;
            }
            .page-empty-note {
                color: #888;
                font-style: italic;
                margin: 1em 0;
            }
            @media print {
                body { background: white; }
                .page {
                    box-shadow: none;
                    margin: 0;
                    padding: 20px;
                }
            }
        </style>
        """.replace("__FONT_STACK__", font_stack)

        html_parts = [
            "<!DOCTYPE html>",
            "<html lang='tr'>",
            "<head>",
            "<meta charset='utf-8'>",
            "<meta name='viewport' content='width=device-width, initial-scale=1'>",
            css,
            "</head><body>",
        ]

        for page_num in range(page_count):
            page = doc.load_page(page_num)
            anchor = f"id='sayfa-{page_num + 1}'"
            header = f"<div class='page-header'>Sayfa {page_num + 1} / {page_count}</div>"
            html_parts.append(f"<div class='page' {anchor}>")
            html_parts.append(header)
            parcalar: list[str] = []
            for blok in page.get_text("dict", flags=text_flags).get("blocks", []):
                satirlar: list[str] = []
                satirlar_html: list[str] = []
                satirlar_baslik_html: list[str] = []
                en_buyuk = 0.0
                span_var = False
                tum_kalin = True
                for satir in blok.get("lines", []):
                    spanlar = satir.get("spans", [])
                    yon_raw = satir.get("dir") or (1.0, 0.0)
                    try:
                        yon = (float(yon_raw[0]), float(yon_raw[1]))
                    except (TypeError, ValueError, IndexError):
                        yon = (1.0, 0.0)
                    parca = _spanlari_birlestir(spanlar, yon=yon)
                    if parca:
                        satirlar.append(parca)
                        satirlar_html.append(
                            _spanlari_birlestir(spanlar, html=True, yon=yon))
                        satirlar_baslik_html.append(
                            _spanlari_birlestir(spanlar, html=True, yon=yon,
                                                kalin_etiketi=False))
                    for span in spanlar:
                        boy = float(span.get("size", 0.0))
                        if boy > en_buyuk:
                            en_buyuk = boy
                        if str(span.get("text", "")).strip():
                            span_var = True
                            if not _span_kalin(span):
                                tum_kalin = False
                tum_kalin = tum_kalin and span_var
                metin = " ".join(satirlar).strip()
                if not metin:
                    continue
                metin_html = " ".join(satirlar_html).strip()
                baslik_html = " ".join(satirlar_baslik_html).strip()
                oran = en_buyuk / govde
                etiket = None
                if oran >= 2.0:
                    etiket = "h1"
                elif oran >= 1.6:
                    etiket = "h2"
                elif oran >= 1.3:
                    etiket = "h3"
                elif tum_kalin and oran >= 1.12:
                    etiket = "h4"
                if etiket:
                    parcalar.append(f"<{etiket}>{baslik_html}</{etiket}>")
                else:
                    parcalar.append(f"<p class='paragraph'>{metin_html}</p>")
            if parcalar:
                html_parts.extend(parcalar)
            else:
                html_parts.append(f"<p class='page-empty-note'>{EMPTY_PAGE_NOTICE}</p>")
            html_parts.append("</div>")
        doc.close()
    except Exception as e:  # motor sayfa hatası — kısmi değil, açık hata
        try:
            doc.close()
        except Exception:
            pass
        return False, f"Sayfa işlenemedi: {e}", 0

    html_parts.append("</body></html>")

    try:
        Path(html_path).parent.mkdir(parents=True, exist_ok=True)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write("\n".join(html_parts))
    except OSError as e:
        return False, f"HTML dosyası yazılamadı: {e}", 0

    return True, "", page_count
