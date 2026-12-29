"""Dokümanlardaki workflow, betik ve komut bayrağı referanslarını doğrular."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_DOCLAR = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
_WORKFLOW_YOLU = re.compile(r"\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml")
_BETIK_YOLU = re.compile(r"scripts/[A-Za-z0-9_]+\.py")
_WORKFLOW_ADI = re.compile(r"gh workflow run\s+['\"]([^'\"]+)['\"]")
_KOMUT = re.compile(
    r"^\s*(?:GITHUB_TOKEN=\S+\s+)?(?:python3?|\.venv/bin/python)\s+"
    r"(scripts/[A-Za-z0-9_]+\.py)\b(.*)$")
_BAYRAK = re.compile(r"--[A-Za-z0-9][A-Za-z0-9-]*")


def _workflow_adlari() -> set[str]:
    import yaml

    adlar = set()
    for yol in (ROOT / ".github" / "workflows").glob("*.y*ml"):
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
        if isinstance(veri, dict):
            adlar.add(veri.get("name") or yol.stem)
    return adlar


def test_dokuman_workflow_ve_betik_yollari_vardir():
    eksik = []
    for dokuman in _DOCLAR:
        metin = dokuman.read_text(encoding="utf-8")
        for yol in _WORKFLOW_YOLU.findall(metin):
            if not (ROOT / yol).is_file():
                eksik.append(f"{dokuman.relative_to(ROOT)}: {yol}")
        for yol in _BETIK_YOLU.findall(metin):
            if not (ROOT / yol).is_file():
                eksik.append(f"{dokuman.relative_to(ROOT)}: {yol}")
    assert not eksik, "Dokümanlarda eksik referanslar:\n" + "\n".join(eksik)


def test_dokuman_workflow_adlari_mevcuttur():
    adlar = _workflow_adlari()
    eksik = []
    for dokuman in _DOCLAR:
        for ad in _WORKFLOW_ADI.findall(dokuman.read_text(encoding="utf-8")):
            if ad not in adlar:
                eksik.append(f"{dokuman.relative_to(ROOT)}: {ad}")
    assert not eksik, "Dokümanlarda bilinmeyen workflow adları:\n" + "\n".join(eksik)


def test_dokuman_betik_bayraklari_vardir():
    eksik = []
    for dokuman in _DOCLAR:
        for satir in dokuman.read_text(encoding="utf-8").splitlines():
            eslesme = _KOMUT.match(satir)
            if not eslesme:
                continue
            betik, kalan = eslesme.groups()
            kaynak = (ROOT / betik).read_text(encoding="utf-8")
            for bayrak in _BAYRAK.findall(kalan):
                if re.search(rf"['\"]{re.escape(bayrak)}['\"]", kaynak) is None:
                    eksik.append(
                        f"{dokuman.relative_to(ROOT)}: {betik} {bayrak}")
    assert not eksik, "Dokümanlarda bilinmeyen betik bayrakları:\n" + "\n".join(eksik)
