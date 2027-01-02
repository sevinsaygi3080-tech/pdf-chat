"""Lisans bildirimi üreticisi: geçişli bağımlılık, isteğe bağlı ve yedek lisans."""
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lisans_bildirimi_uret as mod  # noqa: E402


class _Meta(dict):
    def get_all(self, key, failobj=None):
        deger = self.get(key)
        if deger is None:
            return failobj
        return deger if isinstance(deger, list) else [deger]


class _Dist:
    def __init__(self, ad, surum, lisans="", ifade="", siniflar=(),
                 gereksinimler=()):
        self.metadata = _Meta({
            "Name": ad,
            "License": lisans,
            "License-Expression": ifade,
            "Classifier": list(siniflar),
        })
        self.version = surum
        self.requires = list(gereksinimler)


def _kurulum(tmp_path):
    (tmp_path / "requirements.txt").write_text("kok>=1\n", encoding="utf-8")
    (tmp_path / "requirements-optional.txt").write_text(
        "-r requirements.txt\nopsiyonel>=1\nfpdf2>=2\n", encoding="utf-8")
    dag = {
        "kok": _Dist(
            "kok", "1.0", ifade="MIT",
            gereksinimler=[
                'ara>=1; python_version >= "3.0"',
                'winpak; sys_platform == "win32"',
                'ekstra; extra == "x"',
            ]),
        "ara": _Dist("ara", "2.0", lisans="BSD-3-Clause"),
        "opsiyonel": _Dist("opsiyonel", "3.0", lisans="Apache-2.0",
                           gereksinimler=["opsiyonel-alt>=1"]),
        "opsiyonel-alt": _Dist("opsiyonel-alt", "4.0", ifade="ISC"),
    }

    def dist_fn(ad):
        try:
            return dag[ad]
        except KeyError as hata:
            raise metadata.PackageNotFoundError(ad) from hata

    return dist_fn


def test_icerik_gecisli_bagimliligi_ve_windows_bagimliligi_icerir(tmp_path):
    metin = mod.icerik_uret(tmp_path, _kurulum(tmp_path))
    zorunlu, istege = metin.split("## İsteğe bağlı", 1)
    assert "| kok | MIT |" in zorunlu
    assert "| ara | BSD-3-Clause |" in zorunlu
    assert "| winpak | (meta-verisi-boş) |" in zorunlu
    assert "ekstra" not in zorunlu
    assert "AGPL" not in zorunlu
    assert "| opsiyonel | Apache-2.0 |" in istege
    assert "| opsiyonel-alt | ISC |" in istege
    assert "| fpdf2 | LGPL-3.0-only |" in istege
    assert "| fonttools | MIT |" in istege
    assert "AGPL NOTU" in istege and "pymupdf4llm" in istege


def test_hucre_aktif_markdown_baglantilarini_kacirir(tmp_path):
    (tmp_path / "requirements.txt").write_text("kotu>=1\n", encoding="utf-8")
    (tmp_path / "requirements-optional.txt").write_text("", encoding="utf-8")
    dag = {
        "kotu": _Dist(
            "kotu", "1.0",
            lisans="[fishing](https://ornek.invalid) <img src=x> `x` *a*"),
    }

    def dist_fn(ad):
        try:
            return dag[ad]
        except KeyError as hata:
            raise metadata.PackageNotFoundError(ad) from hata

    metin = mod.icerik_uret(tmp_path, dist_fn)
    assert "[fishing]" not in metin
    assert "<img" not in metin
    assert "&#91;fishing&#93;" in metin
    assert "&lt;img" in metin


def test_kontrol_bayat_dosyayi_reddeder(tmp_path):
    dist_fn = _kurulum(tmp_path)
    (tmp_path / "THIRD_PARTY_NOTICES.md").write_text("eski", encoding="utf-8")
    uygun, fark = mod.kontrol(tmp_path, dist_fn)
    assert not uygun
    assert "eski" in fark
    (tmp_path / "THIRD_PARTY_NOTICES.md").write_text(
        mod.icerik_uret(tmp_path, dist_fn), encoding="utf-8")
    uygun, fark = mod.kontrol(tmp_path, dist_fn)
    assert uygun and fark == ""


def test_siniflandirici_geri_donusu_tum_etiketleri_korur(tmp_path):
    (tmp_path / "requirements.txt").write_text("coklu>=1\n", encoding="utf-8")
    (tmp_path / "requirements-optional.txt").write_text("", encoding="utf-8")
    dag = {
        "coklu": _Dist("coklu", "1.0", siniflar=[
            "License :: OSI Approved :: Apache Software License",
            "License :: OSI Approved :: GNU General Public License (GPL)",
            "License :: OSI Approved :: GNU Library or Lesser General Public License (LGPL)",
        ]),
    }

    def dist_fn(ad):
        try:
            return dag[ad]
        except KeyError as hata:
            raise metadata.PackageNotFoundError(ad) from hata

    metin = mod.icerik_uret(tmp_path, dist_fn)
    assert ("| coklu | Apache Software License, GNU General Public License (GPL), "
            "GNU Library or Lesser General Public License (LGPL) |") in metin
