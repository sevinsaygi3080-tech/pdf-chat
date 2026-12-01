"""PDF → HTML dönüştürücü (görüntüleyici için; işlik: görüntüleme denetimi).

PyMuPDF ile her fiziksel sayfayı bir <div class='page' id='sayfa-N'> bloğuna
çevirir. Önemli davranışlar:
- Her fiziksel sayfa HTML'de yer alır: metin katmanı olmayan (taranmış)
  sayfalar sessizce DÜŞÜRÜLMEZ; sayfa başlığı + yer tutucu not konur.
- Sayfa başlığı "Sayfa N / M" biçimindedir; görüntüleyici "Sayfaya git"
  bu başlık üzerinden find_text ile kaydırma yapar. aday-69: başlıkta
  case-değiştiren CSS YOKTUR — find_text birebir-eşleşir.
- Metin HTML-escape edilir (& < >); paragraflar çift satırsonu ile bölünür.
- Ligatür açma (TEXT_DEHYPHENATE) ve boşluk koruma uygulanır.
- Ağ erişimi yoktur; yalnız yerel dosya okur/yazar.
"""
from __future__ import annotations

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


def convert_pdf_to_html(pdf_path: str, html_path: str) -> tuple[bool, str, int]:
    """PDF'i HTML'e çevirir. Dönüş: (başarılı, hata_mesajı, sayfa_sayısı)."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return False, "PyMuPDF kurulu değil (pip install PyMuPDF)", 0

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

    css = """
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: 'DejaVu Sans', 'Noto Sans', 'Liberation Sans', 'Georgia', 'Times New Roman', serif;
            font-size: 14px;
            line-height: 1.7;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background: #fafafa;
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
            /* aday-69: text-transform KALDIRILDI — tkinterweb find_text
               görünür metinde arar; 'Sayfa N / M' başlığı ile birebir
               eşleşmeli (kullanıcı bildirimi: sayfa-2 seçiminde sayfa-23
               kalıyordu; uppercase-render eşleşmeyi bozuyordu). */
            letter-spacing: 1px;
        }
        .paragraph {
            margin: 1em 0;
            text-align: justify;
            text-indent: 2em;
        }
        .paragraph:first-of-type {
            text-indent: 0;
        }
        /* aday-88c: gerçek-başlık-etiketleri (TkHTML h1-h4'ü CSS'siz de anlar) */
        h1, h2, h3, h4 { margin: 1.1em 0 0.5em; color: #1a1a1a; }
        h1 { font-size: 26px; }
        h2 { font-size: 22px; }
        h3 { font-size: 18px; }
        h4 { font-size: 15px; }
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
    """

    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='tr'>",
        "<head>",
        "<meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        css,
        "</head><body>",
    ]

    page_count = len(doc)
    # TEXT_PRESERVE_WHITESPACE | TEXT_DEHYPHENATE — ligatür/tire birleştirme
    text_flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE

    try:
        # aday-88c: gövde-font-boyutu (karakter-ağırlıklı-en-sık) — başlık
        # eşikleri buna GÖRELİdir (mutlak-px-eşikleri belgeler arasında tutmaz).
        from collections import Counter

        agirlik: Counter = Counter()
        for page_num in range(page_count):
            for blok in doc.load_page(page_num).get_text("dict", flags=text_flags).get("blocks", []):
                for satir in blok.get("lines", []):
                    for span in satir.get("spans", []):
                        t = span.get("text", "").strip()
                        if t:
                            agirlik[round(float(span.get("size", 12.0)), 1)] += len(t)
        govde = agirlik.most_common(1)[0][0] if agirlik else 12.0
        if govde <= 0:
            govde = 12.0

        for page_num in range(page_count):
            page = doc.load_page(page_num)
            anchor = f"id='sayfa-{page_num + 1}'"
            header = f"<div class='page-header'>Sayfa {page_num + 1} / {page_count}</div>"
            html_parts.append(f"<div class='page' {anchor}>")
            html_parts.append(header)
            parcalar: list[str] = []
            for blok in page.get_text("dict", flags=text_flags).get("blocks", []):
                satirlar: list[str] = []
                en_buyuk = 0.0
                kalin = False
                for satir in blok.get("lines", []):
                    parca = " ".join(s.get("text", "") for s in satir.get("spans", [])).strip()
                    if parca:
                        satirlar.append(parca)
                    for s in satir.get("spans", []):
                        boy = float(s.get("size", 0.0))
                        if boy > en_buyuk:
                            en_buyuk = boy
                        kalin = kalin or bool(int(s.get("flags", 0)) & 16)
                metin = " ".join(satirlar).strip()
                if not metin:
                    continue
                metin = metin.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                oran = en_buyuk / govde
                etiket = None
                if oran >= 2.0:
                    etiket = "h1"
                elif oran >= 1.6:
                    etiket = "h2"
                elif oran >= 1.3:
                    etiket = "h3"
                elif kalin and oran >= 1.12:
                    etiket = "h4"
                if etiket:
                    parcalar.append(f"<{etiket}>{metin}</{etiket}>")
                elif kalin and len(metin) <= 80:
                    parcalar.append(f"<p class='paragraph'><strong>{metin}</strong></p>")
                else:
                    parcalar.append(f"<p class='paragraph'>{metin}</p>")
            if parcalar:
                html_parts.extend(parcalar)
            else:
                html_parts.append(f"<p class='page-empty-note'>{EMPTY_PAGE_NOTICE}</p>")
            html_parts.append("</div>")
        doc.close()
    except Exception as e:  # PyMuPDF sayfa hatası — kısmi değil, açık hata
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
