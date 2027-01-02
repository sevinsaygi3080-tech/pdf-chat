"""pypdfium2 shim: sıfır argümanlı fitz.open() ile yeni PDF oluşturma."""
from __future__ import annotations

import pytest

pytest.importorskip("pypdfium2")

import pdfchat_pdfium_compat as shim


def test_yeni_dokuman_metinle_kaydedilir_ve_yeniden_okunur(tmp_path):
    yol = tmp_path / "yeni.pdf"
    belge = shim.open()
    sayfa = belge.new_page(width=420, height=300)
    sayfa.insert_text((40, 60), "Merhaba Türkçe şığ çöğ", fontsize=12)
    sayfa.insert_text((40, 90), "Second line", fontsize=12, fontname="hebo")
    belge.save(str(yol))
    belge.close()

    okunan = shim.open(str(yol))
    assert len(okunan) == 1
    metin = okunan[0].get_text("text")
    assert "Merhaba Türkçe şığ çöğ" in metin
    assert "Second line" in metin
    assert okunan[0].search_for("Türkçe")
    okunan.close()


def test_yeni_dokuman_varsayilan_sayfa_boyutu_ve_kapali_hata(tmp_path):
    belge = shim.open()
    sayfa = belge.new_page()
    assert sayfa.rect.width == 595.0
    assert sayfa.rect.height == 842.0
    belge.save(str(tmp_path / "bos.pdf"))
    belge.close()
    with pytest.raises(ValueError):
        belge.new_page()
