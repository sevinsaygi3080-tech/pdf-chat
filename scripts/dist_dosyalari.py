"""Dist paketi tanıma yardımcıları (tek yer)."""
from __future__ import annotations

from pathlib import Path

APPIMAGE_KALIBI = "pdf-chat-*-x86_64.AppImage"
VARSAYILAN_EXE = "pdfchat_exe"
ISARITICI = (".builder-stamp/*.sha256", ".pdf-chat-cache/*")


def _dist_root(kok: Path) -> Path | None:
    """dist/ kökü; kok zaten dist dizini ise onu ver."""
    kok = Path(kok)
    if (kok / "dist").is_dir():
        return kok / "dist"
    if kok.name == "dist" and kok.is_dir():
        return kok
    return None


def dist_paket_dosyalari(kok: Path) -> list[Path]:
    """dist/'taki paket dosyaları: AppImage, EXE ve bu paketlerin yan dosyaları."""
    dist = _dist_root(kok)
    if dist is None:
        return []
    adaylar = [p for p in dist.glob(APPIMAGE_KALIBI)
               if p.is_file() or (p / "pdf-chat.exe").is_file()]
    exe_kok = dist / VARSAYILAN_EXE
    if (exe_kok / "pdf-chat.exe").is_file():
        adaylar.append(exe_kok / "pdf-chat.exe")
    yollar: list[Path] = []
    for aday in adaylar:
        yollar.append(aday)
        yollar.extend(dist.glob(aday.name + ".*"))
        if aday.parent == exe_kok:
            yollar.extend(exe_kok.rglob("*"))
    return [yol for yol in yollar if yol.is_file()]


def taninan_dist_dosyalari(kok: Path) -> set[str]:
    """dist/'taki 'tanınabilir' dosyanın dist ile göreli yolu."""
    dist = _dist_root(kok)
    if dist is None:
        return set()
    # İşaretçi dosyaları ve derleme önbelleği; derleme sırasında yanlarında durur.
    bellek = {str(yol.relative_to(dist))
              for desen in ISARITICI
              for yol in dist.glob(desen) if yol.is_file()}
    # EXE paketinin tamamı (_internal dahil) beklenen içeriktir.
    exe_kok = dist / VARSAYILAN_EXE
    paketler = {str(yol.relative_to(dist))
                for yol in dist_paket_dosyalari(kok)}
    if exe_kok.is_dir():
        paketler.update(str(yol.relative_to(dist))
                       for yol in exe_kok.rglob("*") if yol.is_file())
    return paketler | bellek