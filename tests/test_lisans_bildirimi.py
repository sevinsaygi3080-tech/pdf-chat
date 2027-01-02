"""Lisans bildirimi üreticisi: geçişli bağımlılık, isteğe bağlı ve yedek lisans."""
import sys
from importlib import metadata
from pathlib import Path

import pytest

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
                'ekstra; extra == "x"',
            ]),
        "ara": _Dist("ara", "2.0", lisans="BSD-3-Clause"),
        "opsiyonel": _Dist("opsiyonel", "3.0", lisans="Apache-2.0"),
    }

    def dist_fn(ad):
        try:
            return dag[ad]
        except KeyError as hata:
            raise metadata.PackageNotFoundError(ad) from hata

    return dist_fn


def test_icerik_gecisli_bagimliligi_ve_istege_baglilari_icerir(tmp_path):
    metin = mod.icerik_uret(tmp_path, _kurulum(tmp_path))
    zorunlu, istege = metin.split("## İsteğe bağlı", 1)
    assert "| kok | MIT |" in zorunlu
    assert "| ara | BSD-3-Clause |" in zorunlu
    assert "ekstra" not in zorunlu
    assert "AGPL" not in zorunlu
    assert "| opsiyonel | Apache-2.0 |" in istege
    assert "| fpdf2 | LGPL-3.0-only |" in istege
    assert "AGPL NOTU" in istege and "pymupdf4llm" in istege


def test_sbom_paketleri_gecisli_bagimliligi_icerir(tmp_path):
    paketler = mod.sbom_paketleri(tmp_path, _kurulum(tmp_path))
    adlar = {p["ad"] for p in paketler}
    assert {"kok", "ara", "opsiyonel"} <= adlar
    assert "ekstra" not in adlar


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


def test_yerel_bilesenler_bos_degil():
    adlar = {b["ad"] for b in mod.yerel_bilesenler()}
    assert {"python", "tcl-tk", "dejavu-fonts"} <= adlar
