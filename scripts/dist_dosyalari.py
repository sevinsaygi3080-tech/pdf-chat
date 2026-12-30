"""Dist paketi tanıma yardımcıları (tek yer)."""
from __future__ import annotations

from pathlib import Path

APPIMAGE_KALIBI = "pdf-chat-*-x86_64.AppImage"
ISARITICI = (".builder-stamp/*.sha256", ".pdf-chat-cache/*")


def _dist_root(kok: Path) -> Path | None:
    """dist/ kökü; kok zaten dist dizini ise onu ver."""
    kok = Path(kok)
    return kok / "dist" if (kok / "dist").is_dir() else kok


def taninan_dist_dosyalari(kok: Path) -> set[str]:
    """dist/'taki 'tanınabilir' dosyanın dist ile göreli yolu."""
    dist = _dist_root(kok)
    if not dist.is_dir():
        return set()
    # İşaretçi dosyaları ve derleme önbelleği; derleme sırasında yanlarında durur.
    bellek = {str(yol.relative_to(dist))
              for desen in ISARITICI
              for yol in dist.glob(desen) if yol.is_file()}
    # AppImage'lar, EXE ve EXE'nin tamamı (_internal dahil) beklenen içeriktir.
    paketler = set()
    for desen in (APPIMAGE_KALIBI, "pdfchat_exe/**/*"):
        paketler.update(str(yol.relative_to(dist))
                       for yol in dist.glob(desen) if yol.is_file())
    # AppImage yan dosyaları (.sha256 ve .commit) de tanınır.
    paketler.update(str(yol.relative_to(dist))
                   for aday in dist.glob(APPIMAGE_KALIBI)
                   if aday.is_file()
                   for yol in dist.glob(aday.name + ".*") if yol.is_file())
    return paketler | bellek
