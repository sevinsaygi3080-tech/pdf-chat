"""PDF HTML görüntüleyici testleri (görüntüleme denetimi işliği).

Dönüştürücü: her fiziksel sayfa HTML'de yer alır (boş sayfa yer tutucuyla),
sayfa çapaları ve "Sayfa N / M" başlıkları bulunur, metin HTML-escape edilir.
Görüntüleyici: tkinterweb find_text tabanlı Bul/İleri-Geri ve Sayfaya-git
(Xvfb altında gerçek mekanizma testi; ekransız koşumda atlanır).
"""
import os
from pathlib import Path

import pytest

import pdfchat_pdf_html as ph

ROOT = Path(__file__).resolve().parent.parent


def _ornek_pdf(yol: Path) -> None:
    """2 sayfalık gerçek PDF: sayfa 1 metinli (HTML özel karakterli), sayfa 2 boş."""
    import fitz

    doc = fitz.open()
    sayfa1 = doc.new_page()
    sayfa1.insert_text((72, 72), "Merhaba dünya & <özel> karakterler")
    doc.new_page()  # metin katmanı yok (taranmış benzetimi)
    doc.save(str(yol))
    doc.close()


def test_converter_anchors_bos_sayfa_ve_escape(tmp_path):
    pdf = tmp_path / "ornek.pdf"
    _ornek_pdf(pdf)
    html_yol = tmp_path / "cikti.html"
    ok, hata, sayfa = ph.convert_pdf_to_html(str(pdf), str(html_yol))
    assert ok and hata == "" and sayfa == 2
    html = html_yol.read_text(encoding="utf-8")
    assert "id='sayfa-1'" in html and "id='sayfa-2'" in html
    assert "Sayfa 1 / 2" in html and "Sayfa 2 / 2" in html
    # Metinli sayfa: escape doğru (& < >)
    assert "Merhaba dünya &amp; &lt;özel&gt; karakterler" in html
    # Boş sayfa düşürülmez — yer tutucu notu görüntülenir
    assert ph.EMPTY_PAGE_NOTICE in html
    assert html.count("class='page-empty-note'") == 1


def test_converter_olmayan_dosya_ve_hata_yolu(tmp_path):
    ok, hata, sayfa = ph.convert_pdf_to_html(str(tmp_path / "yok.pdf"), str(tmp_path / "x.html"))
    assert not ok and sayfa == 0 and "bulunamadı" in hata
    bozuk = tmp_path / "bozuk.pdf"
    bozuk.write_bytes(b"%PDF-bozuk-icerik")
    ok2, hata2, _ = ph.convert_pdf_to_html(str(bozuk), str(tmp_path / "y.html"))
    assert not ok2 and hata2


def test_app_converter_delegasyonu_ve_sayfa_sayisi(tmp_path):
    """App metodu modüle delege eder ve sayfa sayısını saklar."""
    import pdf_chat_app_v44 as v44

    assert v44._convert_pdf_to_html_file is ph.convert_pdf_to_html
    src = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "self._last_html_page_count = page_count" in src
    assert "_convert_pdf_to_html_file(pdf_path, html_path)" in src


def test_app_goruntuleyici_kaynak_duzeyinde():
    src = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # Bul: regex-escape + vurgu + select kaydırma + boş kalıp temizliği
    assert "_re.escape(sorgu)" in src
    assert "highlight_all=True" in src
    assert 'html_frame.find_text("")' in src
    from pdfchat_ui_text import METINLER
    assert METINLER["eslesme_konum"]["tr"].startswith("{adet} eşleşme · ")
    assert '"eslesme_konum"' in src
    # Sayfaya git: "Sayfa N / M" başlığı üzerinden, clamp'li
    # aday-69: çift-desen fallback (Sayfa / SAYFA) — eski tek-desen pini
    # güncellendi (arayüz değişti; davranış testi test_aday69'da)
    assert 'f"Sayfa {hedef} / {toplam_sayfa}", f"SAYFA {hedef} / {toplam_sayfa}"' in src
    assert METINLER["sayfa_izi_aralik"]["tr"] == "1..{toplam} arası"
    assert '"sayfa_izi_aralik"' in src
    # Klavye: Ctrl+F bul çubuğuna odaklanır
    assert 'win.bind("<Control-f>", _ctrl_f)' in src
    assert 'win.bind("<Control-F>", _ctrl_f)' in src
    # Boş sayfa düşürülmez kuralı görüntüleyicide de geçerli (modül sabiti)
    modul = (ROOT / "src" / "pdfchat_pdf_html.py").read_text(encoding="utf-8")
    assert "metin katmanı yok" in modul


def test_htmlframe_find_mekanizmasi_xvfb():
    """Gerçek tkinterweb find_text: sayım + seçerek kaydırma + temizleme.

    Ekransız koşumda atlanır; Xvfb zincirinde koşar.
    """
    if not os.environ.get("DISPLAY"):
        pytest.skip("DISPLAY yok (ekransız koşum)")
    try:
        import tkinter as tk

        from tkinterweb import HtmlFrame
        root = tk.Tk()
        root.withdraw()
    except Exception:
        pytest.skip("Tk/tkinterweb başlatılamadı")
    frame = None
    try:
        frame = HtmlFrame(root)
        frame.load_html(
            "<p>Merhaba dünya</p>"
            "<div class='page-header'>Sayfa 2 / 2</div>"
            "<p>deniz deniz deniz</p>"
        )
        for _ in range(10):
            root.update()
        assert frame.find_text("merhaba", select=1, highlight_all=True) == 1
        assert frame.find_text("deniz", select=1, highlight_all=True) == 3
        assert frame.find_text(r"Sayfa 2 / 2", select=1, highlight_all=False) == 1
        assert frame.find_text("yokki-boyle-bir-kelime", select=1) == 0
        assert frame.find_text("") == 0  # vurguları temizle
    finally:
        try:
            if frame is not None:
                frame.destroy()
            root.destroy()
        except Exception:
            pass
