#!/usr/bin/env python3
"""Artefakt tazeliği: AppImage/EXE derleme meta verisi ile kaynak uyumu.

`dogrulama/derleme-meta.toml` içindeki her artefakt için:
- meta commit'i HEAD'in atası mı?
- meta commit'ten sonra HEAD'de kaynak yolunda değişiklik var mı?
- çalışma ağacında (izlenmemiş dahil) kaynak yolunda değişiklik var mı?
- AppImage paketi (`dist/pdf-chat-*-x86_64.AppImage`) varsa, paketteki
  BUILD-COMMIT meta `[appimage].commit` ile aynı mı?
- EXE paketi (`dist/pdfchat_exe`) varsa, paketteki BUILD-COMMIT meta
  `[exe].commit` ile aynı mı?

Herhangi biri varsa artefakt bayat sayılır ve betik exit 1 döner.
Kullanım: python3 scripts/artefakt_tazelik.py [--repo KOK] [--meta YOL]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

_KOK_SCRIPTS = Path(__file__).resolve().parent
if str(_KOK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_KOK_SCRIPTS))
from artefakt_commit import appimage_gomulu_commit, exe_gomulu_commit  # noqa: E402

VARSAYILAN_META = Path("dogrulama") / "derleme-meta.toml"
ARTEFAKTLAR = ("appimage", "exe")
VARSAYILAN_EXE = Path("dist") / "pdfchat_exe"
VARSAYILAN_APPIMAGE_KALIBI = "pdf-chat-*-x86_64.AppImage"
_GIT = shutil.which("git") or "git"


def _git(kok: Path, *arguman: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *arguman],
        capture_output=True, text=True, check=False,
    )


def meta_oku(meta_yolu: Path) -> dict[str, tuple[str, list[str]]]:
    """{artefakt: (commit, kaynak yolları)} döndürür; hatalıysa ValueError."""
    try:
        veri = tomllib.loads(meta_yolu.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as hata:
        raise ValueError(f"meta okunamadı ({meta_yolu}): {hata}") from hata
    sonuc: dict[str, tuple[str, list[str]]] = {}
    for ad in ARTEFAKTLAR:
        bolum = veri.get(ad)
        if not isinstance(bolum, dict):
            raise ValueError(f"meta bölümü eksik: [{ad}]")
        commit = bolum.get("commit")
        kaynak = bolum.get("kaynak")
        if not isinstance(commit, str) or not commit.strip():
            raise ValueError(f"[{ad}].commit boş veya metin değil")
        if (not isinstance(kaynak, list) or not kaynak
                or not all(isinstance(y, str) and y.strip() for y in kaynak)):
            raise ValueError(f"[{ad}].kaynak boş olmayan metin listesi değil")
        sonuc[ad] = (commit.strip(), list(kaynak))
    return sonuc


def _satirlar(metin: str) -> list[str]:
    return [s.strip() for s in metin.splitlines() if s.strip()]


def _appimage_yolu(kok: Path) -> Path | None:
    """En yeni AppImage paketinin yolu; yoksa None."""
    adaylar = sorted(
        (kok / "dist").glob(VARSAYILAN_APPIMAGE_KALIBI),
        key=lambda p: p.stat().st_mtime,)
    return adaylar[-1] if adaylar else None


def kontrol(kok: Path, meta_yolu: Path | None = None) -> list[str]:
    """Tazelik hatalarının listesi; boşsa tüm artefaktlar güncel."""
    kok = Path(kok)
    meta_yolu = meta_yolu or (kok / VARSAYILAN_META)
    try:
        meta = meta_oku(meta_yolu)
    except ValueError as hata:
        return [str(hata)]
    hatalar: list[str] = []
    head = _git(kok, "rev-parse", "--verify", "--quiet", "HEAD")
    if head.returncode != 0:
        return [f"git HEAD yok ({kok})"]
    head_kisa = head.stdout.strip()
    for ad, (commit, kaynak) in meta.items():
        varlik = _git(kok, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
        if varlik.returncode != 0:
            hatalar.append(f"{ad}: meta commit bulunamadı: {commit}")
            continue
        ata = _git(kok, "merge-base", "--is-ancestor", commit, "HEAD")
        if ata.returncode != 0:
            hatalar.append(
                f"{ad}: meta commit {commit} HEAD ({head_kisa}) içinde değil")
            continue
        degisen = _satirlar(_git(
            kok, "diff", "--name-only", commit, "HEAD", "--", *kaynak).stdout)
        if degisen:
            hatalar.append(
                f"{ad}: {commit} sonrası derlenmemiş kaynak commit'i var: "
                + ", ".join(degisen[:8])
                + (" …" if len(degisen) > 8 else ""))
        # Porcelain satırındaki baştaki durum sütunu korunmalı (strip path'i bozar).
        durum = [s for s in _git(
            kok, "status", "--porcelain", "--untracked-files=all", "--", *kaynak
        ).stdout.splitlines() if s.strip()]
        if durum:
            yollar = [s[2:].lstrip() if len(s) > 2 else s for s in durum]
            hatalar.append(
                f"{ad}: çalışma ağacında kaydedilmemiş kaynak değişikliği var: "
                + ", ".join(yollar[:8])
                + (" …" if len(yollar) > 8 else ""))
    appimage = _appimage_yolu(kok)
    if appimage is not None:
        commit = meta["appimage"][0]
        gomulu = appimage_gomulu_commit(appimage)
        if gomulu is None:
            hatalar.append(
                f"appimage: pakette BUILD-COMMIT yok veya geçersiz "
                f"({appimage})")
        elif not (gomulu.startswith(commit) or commit.startswith(gomulu)):
            hatalar.append(
                f"appimage: meta commit {commit} ile paketteki gömülü "
                f"commit {gomulu} uyuşmuyor")
    exe_klasor = kok / VARSAYILAN_EXE
    if exe_klasor.exists():
        commit = meta["exe"][0]
        gomulu = exe_gomulu_commit(exe_klasor)
        if gomulu is None:
            hatalar.append(
                f"exe: pakette BUILD-COMMIT yok veya geçersiz ({exe_klasor})")
        elif not (gomulu.startswith(commit) or commit.startswith(gomulu)):
            hatalar.append(
                f"exe: meta commit {commit} ile paketteki gömülü "
                f"commit {gomulu} uyuşmuyor")
    return hatalar


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--meta", type=Path, default=None)
    secenek = ayar.parse_args(argv)
    meta_yolu = secenek.meta or (secenek.repo / VARSAYILAN_META)
    hatalar = kontrol(secenek.repo, meta_yolu)
    if hatalar:
        for hata in hatalar:
            print(f"HATA: {hata}", file=sys.stderr)
        print("Artefakt tazeliği KIRMIZI: AppImage/EXE'yi yeniden derleyin "
              "veya dogrulama/derleme-meta.toml commit'ini güncelleyin.",
              file=sys.stderr)
        return 1
    meta = meta_oku(meta_yolu)
    ozet = ", ".join(f"{ad}={commit}" for ad, (commit, _) in meta.items())
    print(f"Artefakt tazeliği OK: {ozet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
