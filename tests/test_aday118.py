# aday-118 pinleri — non-ASCII-yol hükmü + ASCII-kuralı (A/B kanıtlı).
# Ders-uyumu: yalnız docs-dosyaları; wrap-dayanıklı normalize.
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_readme_ascii_kurali():
    readme = (KOK / "README.md").read_text(encoding="utf-8")
    duz = " ".join(readme.split())
    assert "## aday-118" in readme
    assert "yalnız ASCII yolda çalıştır" in duz
    assert "pdfchat-bin" in duz


def test_dis_rapor_kanit_matrisi():
    rapor = (KOK / "dogrulama" / "dis-rapor-8-dogrulamasi-20261112.md").read_text(
        encoding="utf-8"
    )
    duz = " ".join(rapor.split())
    assert "aday-118" in duz
    assert "/tmp/nkdist" in duz
    assert "2.41-12+deb13u4" in duz
    assert "upstream-rapor" in duz
