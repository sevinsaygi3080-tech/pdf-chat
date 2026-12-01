"""aday-56: dış-rapor-5 A10 düzeltmesi (analist-itirazı kanıtlandı).

`.stem + '.pdf'` (dizin-sız göreli ad) → `.with_suffix('.pdf')` (dizinli):
CWD'de aynı-adlı PDF varsa yanlış-belge yükleniyordu; dönüşüm CWD'ye
düşüyordu; _to_absolute_path göreliyi DATA_DIR'e bağladığından iki-katmanlı
yanlışlık oluşuyordu. 2 site: _convert_file_to_pdf_background (v44:16276)
ve _set_active_pdf (v44:16811). merged:969 (EPUB) bilinçli-dokunulmadı:
output_dir-default zaten dizinli/güvenli.
"""
import os
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app

ROOT = Path(__file__).resolve().parent.parent


def test_a10_kaynak_pini_tehlikeli_desen_sifir():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert kaynak.count(".stem + '.pdf'") == 0
    assert kaynak.count("with_suffix('.pdf'))  # aday-56 (A10)") == 2
    assert 'def _convert_file_to_pdf_background' in kaynak
    assert 'def _set_active_pdf' in kaynak
    # merged:969 bilinçli-dokunulmadı (output_dir-default güvenli)
    merged_kaynak = (ROOT / 'src' / 'merged_auxiliary_modules.py').read_text(
        encoding='utf-8')
    assert "str(Path(output_dir) / (Path(epub_path).stem + '.pdf'))" in merged_kaynak
    assert 'if output_dir is None:' in merged_kaynak


def test_a10_dizinli_ad_kaynak_dizininde(tmp_path, monkeypatch):
    kaynak = tmp_path / "belgeler"
    kaynak.mkdir()
    (kaynak / "rapor.epub").write_text("e")
    (kaynak / "rapor.pdf").write_bytes(b"%PDF-kaynak")
    cwd = tmp_path / "farkli-cwd"
    cwd.mkdir()
    (cwd / "rapor.pdf").write_bytes(b"%PDF-CWD")  # eski-davranış bunu alırdı
    monkeypatch.chdir(cwd)
    eski_ad = Path(str(kaynak / "rapor.epub")).stem + ".pdf"
    yeni_ad = str(Path(kaynak / "rapor.epub").with_suffix(".pdf"))
    assert Path(eski_ad).resolve() == (cwd / "rapor.pdf").resolve()  # eski-YANLIŞ
    assert Path(yeni_ad) == kaynak / "rapor.pdf"                     # yeni-DOĞRU
    assert Path(yeni_ad).read_bytes() == b"%PDF-kaynak"


def test_a10_stem_semantigi_korunur():
    assert Path("/a/b/kitap.epub").with_suffix(".pdf") == Path("/a/b/kitap.pdf")
    assert Path("/a/b/uzantisiz").with_suffix(".pdf") == Path("/a/b/uzantisiz.pdf")
    assert Path("/a/b/v1.2.epub").with_suffix(".pdf") == Path("/a/b/v1.2.pdf")


def test_a10_A3_ile_uyum_mutlak_pdf_serbest(tmp_path):
    aday56_yolu = str(tmp_path / "belgeler" / "kitap.pdf")  # with_suffix-çıktısı
    assert app._to_absolute_path(aday56_yolu) == aday56_yolu  # mutlak-.pdf geçer
