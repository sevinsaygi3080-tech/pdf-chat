import re
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def test_circleci_imaji_digest_ile_sabit_ve_araclar_pinli():
    metin = (KOK / ".circleci" / "config.yml").read_text(encoding="utf-8")
    assert re.search(
        r"image:\s*cimg/python:3\.13@sha256:[0-9a-f]{64}", metin)
    assert "pip install --quiet --requirement requirements-ci.txt" in metin
    assert "pip install --quiet ruff" not in metin


def test_ci_araclari_tam_surumlu():
    satirlar = [
        satir.strip()
        for satir in (KOK / "requirements-ci.txt").read_text(
            encoding="utf-8").splitlines()
        if satir.strip() and not satir.lstrip().startswith("#")
    ]
    assert satirlar
    paketler = set()
    for satir in satirlar:
        assert re.fullmatch(r"[A-Za-z0-9_.-]+==[^\s]+", satir), satir
        paketler.add(satir.split("==", 1)[0].lower())
    assert {"pytest", "pyyaml", "ruff"} <= paketler


def test_github_ci_pinli_arac_dosyasini_kullanir():
    metin = (KOK / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8")
    assert ".venv/bin/python -m pip install --requirement requirements-ci.txt" in metin
    assert ".venv/bin/python -m pip install pytest ruff" not in metin
