"""Dokümanlardaki workflow, betik ve komut bayrağı referanslarını doğrular."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_DOCLAR = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
_DOSYA_YOLU = re.compile(
    r"(?:\.github/workflows|scripts)/[A-Za-z0-9_./-]+\.(?:ya?ml|py|sh|ps1)")
_WORKFLOW_ADI = re.compile(r"gh workflow run\s+['\"]([^'\"]+)['\"]")
_KOMUT = re.compile(
    r"(?:GITHUB_TOKEN=\S+\s+)?(?:python3?|\.venv/bin/python)\s+"
    r"(scripts/[A-Za-z0-9_]+\.py)\b(.*)")
_BAYRAK = re.compile(r"--[A-Za-z0-9][A-Za-z0-9-]*")


def _workflow_adlari() -> set[str]:
    import yaml

    adlar = set()
    for yol in (ROOT / ".github" / "workflows").glob("*.y*ml"):
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
        if isinstance(veri, dict):
            adlar.add(veri.get("name") or yol.stem)
    return adlar


def _birlestir_satirlar(metin: str) -> str:
    satirlar = []
    tampon = ""
    for satir in metin.splitlines():
        if tampon:
            tampon += " " + satir.lstrip()
        else:
            tampon = satir
        if tampon.rstrip().endswith("\\"):
            tampon = tampon.rstrip()[:-1] + " "
            continue
        satirlar.append(tampon)
        tampon = ""
    if tampon:
        satirlar.append(tampon)
    return "\n".join(satirlar)


def _aktif_bayraklar(kaynak: str) -> set[str]:
    agac = ast.parse(kaynak)
    docstringler = set()
    for dugum in ast.walk(agac):
        if isinstance(dugum, (ast.Module, ast.FunctionDef,
                              ast.AsyncFunctionDef, ast.ClassDef)):
            if (dugum.body and isinstance(dugum.body[0], ast.Expr)
                    and isinstance(dugum.body[0].value, ast.Constant)
                    and isinstance(dugum.body[0].value.value, str)):
                docstringler.add(id(dugum.body[0].value))
    bayraklar = set()
    for dugum in ast.walk(agac):
        if (isinstance(dugum, ast.Constant)
                and isinstance(dugum.value, str)
                and dugum.value.startswith("--")
                and id(dugum) not in docstringler):
            bayraklar.add(dugum.value)
    return bayraklar


def test_dokuman_workflow_ve_betik_yollari_vardir():
    eksik = []
    for dokuman in _DOCLAR:
        metin = dokuman.read_text(encoding="utf-8")
        for yol in _DOSYA_YOLU.findall(metin):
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
        metin = _birlestir_satirlar(dokuman.read_text(encoding="utf-8"))
        for satir in metin.splitlines():
            for eslesme in _KOMUT.finditer(satir):
                betik, kalan = eslesme.groups()
                kaynak = (ROOT / betik).read_text(encoding="utf-8")
                bayraklar = _aktif_bayraklar(kaynak)
                for bayrak in _BAYRAK.findall(kalan):
                    if bayrak not in bayraklar:
                        eksik.append(
                            f"{dokuman.relative_to(ROOT)}: {betik} {bayrak}")
    assert not eksik, "Dokümanlarda bilinmeyen betik bayrakları:\n" + "\n".join(eksik)
