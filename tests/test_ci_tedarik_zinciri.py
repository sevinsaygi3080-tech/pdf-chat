import re
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parents[1]


def _komutlar(adimlar):
    for adim in adimlar:
        if not isinstance(adim, dict):
            continue
        komut = adim.get("run")
        if isinstance(komut, str):
            yield komut
        elif isinstance(komut, dict):
            yield komut.get("command", "")


def test_circleci_imaji_digest_ile_sabit_ve_araclar_pinli():
    ayar = yaml.safe_load(
        (KOK / ".circleci" / "config.yml").read_text(encoding="utf-8"))
    isler = ayar["jobs"]
    imaj = isler["checks"]["docker"][0]["image"]
    assert re.fullmatch(r"cimg/python:3\.13@sha256:[0-9a-f]{64}", imaj)
    komutlar = list(_komutlar(isler["checks"]["steps"]))
    assert any(
        "pip install --quiet --requirement requirements-ci.txt" in k
        for k in komutlar)
    assert not any("pip install --quiet ruff" in k for k in komutlar)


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
        assert re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][A-Za-z0-9.+!_-]*", satir), satir
        paketler.add(satir.split("==", 1)[0].lower())
    assert {"pytest", "pyyaml", "ruff"} <= paketler


def test_github_ci_pinli_arac_dosyasini_kullanir():
    ayar = yaml.safe_load(
        (KOK / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"))
    adimlar = ayar["jobs"]["validate"]["steps"]
    komutlar = list(_komutlar(adimlar))
    assert any("scripts/ci_yerel.sh duman" in k for k in komutlar)
    ci_yerel = (KOK / "scripts" / "ci_yerel.sh").read_text(encoding="utf-8")
    assert (
        "pip install -q --ignore-installed --requirement requirements-ci.txt"
        in ci_yerel
    )
    assert "pip install -q --ignore-installed ruff" not in ci_yerel


def test_github_ci_lisans_bildirimi_kapisi():
    ayar = yaml.safe_load(
        (KOK / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"))
    komutlar = list(_komutlar(ayar["jobs"]["validate"]["steps"]))
    satirlar = [satir.strip() for k in komutlar for satir in k.splitlines()]
    assert ".venv/bin/python scripts/lisans_bildirimi_uret.py --kontrol" in satirlar
