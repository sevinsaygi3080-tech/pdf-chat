"""Aday 22: kod-standartları denetimi düzeltmeleri — sabitleme testleri.

Denetim (2026-11-10, ruff 0.17.4) dört küçük düzeltme önermişti:
F402 (döngü değişkeni dataclasses 'field' gölgesi), B033 (frozenset'te çift
"mi"), S607 (tesseract kısmi yol — shutil.which ile çözüm), S324 (md5
önbellek-kimliği niyetinin usedforsecurity=False ile belgelenmesi) ve
kozmetik EOF-yeni-satır. Bu dosya düzeltmeleri davranış-koru koşuluyla
sabitler.
"""

from __future__ import annotations

from pathlib import Path

import merged_auxiliary_modules as merged
import pdfchat_ocr_compare as ocr_karsilastir


def test_extract_field_yeniden_adlandirma_sonrasi_davranis_korunur():
    """F402 düzeltmesi: 'field' → 'adim'; sonuç davranışı değişmemeli."""
    toml = '[request]\ntask = "write"\n[meta]\nsource = "regex"\n'
    assert merged.IntentTOMLParser.extract_field(toml, "request", "task") == "write"
    assert merged.IntentTOMLParser.extract_field(toml, "meta", "source") == "regex"
    assert merged.IntentTOMLParser.extract_field(toml, "yok", "derin") is None
    assert merged.IntentTOMLParser.extract_field("", "request") is None


def test_stop_stems_cift_ogele_sizdi():
    """B033 düzeltmesi: kümede 'mi' bir kez; 23 ham öğenin tekili 22."""
    kume = merged.TurkishNormalizer._STOP_STEMS
    assert len(kume) == 22 and "mi" in kume


def test_tesseract_tam_yolla_cozumleniyor():
    """S607 düzeltmesi: kısmi 'tesseract' yerine shutil.which çözümü."""
    kaynak = Path(ocr_karsilastir.__file__).read_text(encoding="utf-8")
    assert "shutil.which('tesseract')" in kaynak
    assert "['tesseract'," not in kaynak


def test_md5_kimlik_niyeti_belgeli():
    """S324: üç md5 çağrısı da usedforsecurity=False ile niyet belirtir."""
    kaynak = Path(merged.__file__).read_text(encoding="utf-8")
    adet = kaynak.count("hashlib.md5(")
    belgeli = kaynak.count("usedforsecurity=False")
    assert adet == 3 and belgeli == 3


def test_ana_modul_dosya_sonu_yeni_satirli():
    v44 = Path(__import__("pdf_chat_app_v44").__file__).read_text(encoding="utf-8")
    assert v44.endswith("\n")


# ═══════════ aday 26: #4 'sil' dalı — kütüphaneci prompt'u dürüst tek davranış ═══════════

import pdf_chat_app_v44 as v44

def test_kutuphaneci_promptu_yalniz_sayfa_cekme_teklif_eder():
    """Kod yalnız page-fetch yaptığından prompt artık translate/summarize/search
    teklif etmez ve kodun okumadığı request_type/context_needed alanlarını
    içermez (dış inceleme #4 'sil' kararı)."""
    motor = object.__new__(v44.ChatEngine)
    prompt = motor.build_librarian_prompt("test", "belge.pdf", 10)
    assert "page_number" in prompt and "query" in prompt
    for olmayan in ("request_type", "context_needed", "translate", "summarize", "search"):
        assert olmayan not in prompt, f"prompt'ta ölü alan kaldı: {olmayan}"


def test_librarian_parse_request_type_olmadan_calisir():
    import tomllib
    motor = object.__new__(v44.ChatEngine)
    yanit = '```toml\n[pdf_request]\npage_number = 3\nquery = "x"\n```'
    sonuc = motor.parse_librarian_request(yanit)
    assert sonuc and sonuc["pdf_request"]["page_number"] == 3
