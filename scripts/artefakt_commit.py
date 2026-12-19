#!/usr/bin/env python3
"""Artefakt gömülü commit okuyucuları (AppImage ve EXE için ortak yardımcı).

AppImage: paket içindeki `usr/src/BUILD-COMMIT` dosyası.
EXE (PyInstaller onedir): `_internal/BUILD-COMMIT` veya yanındaki
`BUILD-COMMIT` dosyası.
Geçerli commit 7-40 haneli hex ise küçük harfle döner; yoksa None.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

_COMMIT_DESEN = re.compile(r"^[0-9a-f]{7,40}$")


def gecerli_commit(ham: str) -> str | None:
    """Damga metnini doğrular; geçerliyse küçük harf commit, değilse None."""
    ham = ham.strip().lower()
    return ham if _COMMIT_DESEN.match(ham) else None


def _dosyadan_commit(yol: Path) -> str | None:
    try:
        ham = yol.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return gecerli_commit(ham)


def exe_gomulu_commit(exe_yolu: Path) -> str | None:
    """EXE paketindeki BUILD-COMMIT'i okur; yoksa None."""
    exe_yolu = Path(exe_yolu)
    klasor = exe_yolu if exe_yolu.is_dir() else exe_yolu.parent
    for aday in (klasor / "_internal" / "BUILD-COMMIT", klasor / "BUILD-COMMIT"):
        commit = _dosyadan_commit(aday)
        if commit:
            return commit
    return None


def appimage_gomulu_commit(appimage: Path) -> str | None:
    """AppImage içindeki usr/src/BUILD-COMMIT'i okur; yoksa None."""
    with tempfile.TemporaryDirectory(prefix="pdfchat-bc-") as calisma:
        try:
            subprocess.run(
                [str(Path(appimage).resolve()), "--appimage-extract",
                 "usr/src/BUILD-COMMIT"],
                cwd=calisma,
                capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return None
        return _dosyadan_commit(
            Path(calisma) / "squashfs-root" / "usr" / "src" / "BUILD-COMMIT")
