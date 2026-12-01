#!/usr/bin/env python3
"""aday-100: WiX-burn-kapsayıcısından-MSI-ayıklama (python-vc_redist-exe'leri).

python.org installer ve vc_redist 'burn' kapsayıcıdır: 7z yalnız İLK-cab'i
görür; payload ek-sabit-stream'dedir. Bu betik MSCF imzalarını karver eder,
her-cab'i 7z ile açar ve MSI-dosyalarını-toplar (aynı-Subject'ten-İLK'ü-tutulur
— burn çift-stream yazar). Debian'da: apt install p7zip-full file.
"""
from __future__ import annotations

import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

_FILE = shutil.which("file") or "/usr/bin/file"
_SEVENZIP = shutil.which("7z") or "/usr/bin/7z"


def _mscf_karver(veri: bytes, cikti: Path) -> list[Path]:
    poz, i = [], veri.find(b"MSCF")
    while i != -1:
        poz.append(i)
        i = veri.find(b"MSCF", i + 1)
    cabs: list[Path] = []
    cikti.mkdir(parents=True, exist_ok=True)
    for n, p in enumerate(poz):
        if p + 16 > len(veri):
            continue
        boy = struct.unpack_from("<I", veri, p + 8)[0]
        if boy < 512 or p + boy > len(veri):
            continue
        hedef = cikti / f"cab_{n:02d}.cab"
        hedef.write_bytes(veri[p:p + boy])
        cabs.append(hedef)
    return cabs


def _subject(yol: Path) -> str:
    try:
        out = subprocess.run([_FILE, "-b", str(yol)], capture_output=True,
                             text=True, timeout=30).stdout
    except Exception:
        return ""
    m = re.search(r"Subject: ([^,]*)", out)
    return (m.group(1).strip() if m else "")


def msi_cikar(exe_yolu: str, cikti_dizini: str) -> list[str]:
    """exe → MSI-listesi (her-Subject'in-İLK-kopyası; sıra-istikrarlı)."""
    veri = Path(exe_yolu).read_bytes()
    with tempfile.TemporaryDirectory() as td:
        cabs = _mscf_karver(veri, Path(td))
        acik = Path(td) / "acik"
        acik.mkdir(exist_ok=True)
        for cab in cabs:
            subprocess.run([_SEVENZIP, "x", "-y", f"-o{acik}", str(cab)],
                           capture_output=True, timeout=300)
        secim: dict[str, Path] = {}
        for f in sorted(acik.iterdir()):
            s = _subject(f)
            if not s:
                continue
            secim.setdefault(s, f)
        # KOPYALAMA with-içinde (tempdir-yaşam-döngüsü; aday-100-dersi)
        cikti = Path(cikti_dizini)
        cikti.mkdir(parents=True, exist_ok=True)
        ciktilar: list[str] = []
        for s, f in sorted(secim.items()):
            hedef = cikti / (f.name + ".msi")   # Dockerfile *.msi-ile-toplar
            hedef.write_bytes(f.read_bytes())
            ciktilar.append(str(hedef))
            print(f"MSI: {f.name} — {s}")
        return ciktilar
    return []


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("kullanım: msi_cikar.py <installer.exe> <çıktı-dizini>")
        raise SystemExit(2)
    msi_cikar(sys.argv[1], sys.argv[2])
