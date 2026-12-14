"""ci_ozet.py: ci-olaylar.log son-sonuç okuyucusu."""
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "ci_ozet.py"
CI_YEREL = (KOK / "scripts" / "ci_yerel.sh").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ci_ozet", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _yaz(tmp_path, metin):
    yol = tmp_path / "ci-olaylar.log"
    yol.write_text(metin, encoding="utf-8")
    return yol


def test_son_satir_kazanir(mod, tmp_path):
    yol = _yaz(
        tmp_path,
        "2026-12-14 10:00:00\ttam\t0\t300\n"
        "2026-12-14 10:09:00\ttam\t1\t531\n",
    )
    son, bozuk = mod.oku(yol)
    assert bozuk == 0
    assert son["tam"] == ("2026-12-14 10:09:00", "1", 531)


def test_bozuk_satirlar_sayilir(mod, tmp_path):
    yol = _yaz(
        tmp_path,
        "2026-12-14 10:00:00\truff\t0\t3\n"
        "bozuk\n"
        "2026-12-14 10:00:10\tduman\tx\t65\n"
        "\n",
    )
    son, bozuk = mod.oku(yol)
    assert bozuk == 2
    assert list(son) == ["ruff"]


def test_ozet_bicimi(mod):
    satirlar = mod.ozetle({
        "ruff": ("2026-12-14 10:00:00", "0", 3),
        "tam": ("2026-12-14 10:09:00", "1", 531),
    })
    assert any(s.startswith("ruff") and "OK" in s and "3s" in s for s in satirlar)
    assert any(s.startswith("tam") and "KIRMIZI (1)" in s and "8dk51s" in s
               for s in satirlar)


def test_yoksa_exit_1(mod, tmp_path):
    assert mod.main(["ci_ozet.py", str(tmp_path / "yok.log")]) == 1


def test_varsayilan_yol_ve_ci_ciktisi(mod, tmp_path, monkeypatch):
    assert mod._VARSAYILAN == Path("ci-sonuclari/ci-olaylar.log")
    assert "scripts/ci_ozet.py" in CI_YEREL


def test_kendini_dene(mod):
    assert mod.main(["ci_ozet.py", "--kendini-dene"]) == 0
