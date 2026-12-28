#!/usr/bin/env python3
"""Release eklerini üretir: SHA256SUMS, CycloneDX SBOM ve provenance.

Kullanım:
    python3 scripts/release_belgeleri_uret.py <sürüm> <etiket> <dizin>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
_ISTEK = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)([<>=!~].*)?$")


def _sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as fh:
        for parca in iter(lambda: fh.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def _git_commit(kok: Path) -> str:
    r = subprocess.run(
        [shutil.which("git") or "git", "-C", str(kok), "rev-parse", "HEAD"],
        capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else os.environ.get("GITHUB_SHA", "")


def _paketler() -> list[tuple[str, str]]:
    paketler: dict[str, str] = {}
    for ad in ("requirements.txt", "requirements-optional.txt"):
        yol = KOK / ad
        if not yol.is_file():
            continue
        for satir in yol.read_text(encoding="utf-8").splitlines():
            satir = satir.split("#", 1)[0].strip()
            if not satir or satir.startswith("-"):
                continue
            eslesme = _ISTEK.match(satir)
            if not eslesme:
                continue
            ad_paket, belirtec = eslesme.groups()
            try:
                surum = metadata.version(ad_paket)
            except metadata.PackageNotFoundError:
                surum = (belirtec or "unspecified").lstrip("<>=!~")
            paketler.setdefault(ad_paket, surum)
    return sorted(paketler.items())


def _sbom(surum: str, commit: str) -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "pdf-chat",
                "version": surum,
            },
            "properties": [
                {"name": "source.commit", "value": commit},
            ],
        },
        "components": [
            {
                "type": "library",
                "name": ad,
                "version": paket_surumu,
                "purl": f"pkg:pypi/{ad}@{paket_surumu}",
            }
            for ad, paket_surumu in _paketler()
        ],
    }


def _provenance(surum: str, etiket: str, commit: str,
                varliklar: dict[str, str]) -> dict:
    return {
        "schema": 1,
        "project": "pdf-chat",
        "version": surum,
        "tag": etiket,
        "source_commit": commit,
        "workflow_run": (
            f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}"
            f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
        ),
        "assets": [
            {"name": ad, "sha256": ozet}
            for ad, ozet in sorted(varliklar.items())
        ],
    }


def uret(surum: str, etiket: str, dizin: Path) -> list[Path]:
    dizin = Path(dizin)
    if not dizin.is_dir():
        raise SystemExit(f"HATA: dizin yok: {dizin}")
    mevcut = sorted(
        p for p in dizin.iterdir()
        if p.is_file() and p.name not in {
            "SHA256SUMS", f"pdf-chat-{surum}-sbom.cdx.json",
            f"pdf-chat-{surum}-provenance.json",
        }
    )
    if not mevcut:
        raise SystemExit("HATA: release dosyası yok")
    commit = _git_commit(KOK)
    sbom_yolu = dizin / f"pdf-chat-{surum}-sbom.cdx.json"
    provenance_yolu = dizin / f"pdf-chat-{surum}-provenance.json"
    sbom_yolu.write_text(
        json.dumps(_sbom(surum, commit), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    varliklar = {p.name: _sha256(p) for p in mevcut + [sbom_yolu]}
    provenance_yolu.write_text(
        json.dumps(_provenance(surum, etiket, commit, varliklar),
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    tum = mevcut + [sbom_yolu, provenance_yolu]
    (dizin / "SHA256SUMS").write_text(
        "".join(f"{_sha256(p)}  {p.name}\n" for p in sorted(tum)),
        encoding="utf-8")
    print(f"Release belgeleri üretildi: {sbom_yolu.name}, "
          f"{provenance_yolu.name}, SHA256SUMS")
    return [sbom_yolu, provenance_yolu, dizin / "SHA256SUMS"]


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("surum")
    ayar.add_argument("etiket")
    ayar.add_argument("dizin", type=Path)
    secenek = ayar.parse_args(argv)
    try:
        uret(secenek.surum, secenek.etiket, secenek.dizin)
    except OSError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
