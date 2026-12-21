"""Artefakt betiklerinin ortak parçaları: git çağrısı, meta okuma, paket yolu."""
from __future__ import annotations

import shutil
import subprocess
import tomllib
from pathlib import Path

from dist_dosyalari import APPIMAGE_KALIBI

VARSAYILAN_META = Path("dogrulama") / "derleme-meta.toml"
ARTEFAKTLAR = ("appimage", "exe")
VARSAYILAN_EXE = Path("dist") / "pdfchat_exe"
_GIT = shutil.which("git") or "git"


def git(kok: Path, *arguman: str,
        timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *arguman],
        capture_output=True, text=True, check=False, timeout=timeout,
    )


def git_deposu_mu(kok: Path) -> bool:
    """Kök bir git çalışma ağacı içinde mi?"""
    return git(kok, "rev-parse", "--is-inside-work-tree").returncode == 0


def head_oku(kok: Path) -> tuple[str | None, str | None]:
    """(HEAD özeti, hata metni) döndürür.

    Git deposu yoksa (None, None): commit kontrolleri atlanır. Depo var
    ama HEAD çözülemiyorsa (None, hata) döner.
    """
    sonuc = git(kok, "rev-parse", "--verify", "--quiet", "HEAD")
    if sonuc.returncode == 0:
        return sonuc.stdout.strip(), None
    if git_deposu_mu(kok):
        return None, "HEAD çözülemiyor"
    return None, None


def meta_ham_oku(meta_yolu: Path) -> dict[str, object]:
    """Meta dosyasını TOML sözlüğü olarak okur; hatalıysa ValueError."""
    try:
        return tomllib.loads(Path(meta_yolu).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as hata:
        raise ValueError(f"meta okunamadı ({meta_yolu}): {hata}") from hata


def appimage_yolu(kok: Path) -> Path | None:
    """En yeni AppImage paketinin yolu; yoksa None."""
    adaylar = sorted(
        (Path(kok) / "dist").glob(APPIMAGE_KALIBI),
        key=lambda p: p.stat().st_mtime,
    )
    return adaylar[-1] if adaylar else None


def paket_yolu(kok: Path, ad: str) -> Path | None:
    """Meta'nın beklediği paketin dosya yolu; yoksa None."""
    if ad == "appimage":
        return appimage_yolu(kok)
    return Path(kok) / VARSAYILAN_EXE
