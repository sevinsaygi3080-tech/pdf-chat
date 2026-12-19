#!/usr/bin/env python3
"""Derleme meta commit'ini derlenmiş paketlerin BUILD-COMMIT'lerine eşler.

AppImage ve EXE paketlerinin içindeki BUILD-COMMIT değerleri okunur
(scripts/artefakt_commit.py). `dogrulama/derleme-meta.toml` içinde ilgili
`[bolum]` altındaki `commit = "..."` satırı güncellenir; diğer satırlar ve
yorumlar korunur. Dosya önce aynı klasörde geçici bir dosyaya yazılır,
sonra `os.replace` ile tek adımda yerine konur.

Kullanım: python3 scripts/derleme_meta_guncelle.py [--repo KOK] [--meta YOL]
         [--dry-run]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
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


def _commit_head_atasi_mi(kok: Path, commit: str) -> str | None:
    """Commit gerçek ve HEAD'in atası mı? Değilse hata metni döner."""
    varlik = _git(kok, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
    if varlik.returncode != 0:
        return f"{commit} gerçek bir git commit değil"
    ata = _git(kok, "merge-base", "--is-ancestor", commit, "HEAD")
    if ata.returncode != 0:
        return f"{commit} HEAD'in atası değil"
    return None


def _paket_yolu(kok: Path, ad: str) -> Path | None:
    if ad == "appimage":
        adaylar = sorted(
            (kok / "dist").glob(VARSAYILAN_APPIMAGE_KALIBI),
            key=lambda p: p.stat().st_mtime,
        )
        return adaylar[-1] if adaylar else None
    return kok / VARSAYILAN_EXE


def _paket_commit(paket: Path, ad: str) -> str | None:
    if ad == "appimage":
        return appimage_gomulu_commit(paket)
    return exe_gomulu_commit(paket)


def meta_oku(meta_yolu: Path) -> dict[str, object]:
    """meta dosyasını TOML olarak okur; hatalıysa ValueError."""
    try:
        veri = tomllib.loads(meta_yolu.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as hata:
        raise ValueError(f"meta okunamadı ({meta_yolu}): {hata}") from hata
    return veri


def _commit_satirlarini_degistir(metin: str,
                                 yeni_commitler: dict[str, str]) -> str:
    """Değişen bölümlerin `commit = "..."` satırını metin içinde günceller."""
    satirlar = metin.splitlines(keepends=True)
    bolum: str | None = None
    for i, satir in enumerate(satirlar):
        temiz = satir.strip()
        if temiz.startswith("[") and temiz.endswith("]"):
            bolum = temiz[1:-1].strip()
            continue
        if bolum not in yeni_commitler:
            continue
        esit = satir.find("=")
        if not temiz.startswith("commit") or esit < 0:
            continue
        satirlar[i] = f'{satir[:esit + 1]} "{yeni_commitler[bolum]}"\n'
        bolum = None
    return "".join(satirlar)


def _yeni_metayi_dogrula(yeni_metin: str,
                         beklenen: dict[str, str]) -> None:
    """Yeniden yazılan metni TOML olarak çöz ve hedef commit'leri denetle."""
    try:
        veri = tomllib.loads(yeni_metin)
    except tomllib.TOMLDecodeError as hata:
        raise ValueError(f"yeni meta geçerli TOML değil: {hata}") from hata
    for ad, commit in beklenen.items():
        bolum = veri.get(ad)
        if not isinstance(bolum, dict) or bolum.get("commit") != commit:
            raise ValueError(
                f"yeni meta doğrulanamadı: [{ad}].commit {commit} değil")


def _guvenli_yaz(meta_yolu: Path, yeni_icerik: str) -> None:
    """Aynı klasörde geçici dosyaya yazıp os.replace ile yerine koyar."""
    gecici: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=meta_yolu.parent,
            prefix=meta_yolu.name + ".", suffix=".tmp", delete=False,
        ) as fh:
            gecici = fh.name
            fh.write(yeni_icerik)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(gecici, meta_yolu)
        gecici = None
    finally:
        if gecici is not None:
            try:
                os.unlink(gecici)
            except OSError:
                pass


def guncelle(kok: Path, meta_yolu: Path | None = None,
             kuru: bool = False) -> list[str]:
    """Meta commit'lerini paketlerdeki BUILD-COMMIT'lere eşler.

    Hata listesi döner (boş değilse dosya yazılmaz) veya tek satırlık
    sonuç mesajı döner. `kuru=True` iken dosya yazılmaz; değişecek
    commit'ler satır satır döner.
    """
    kok = Path(kok)
    meta_yolu = meta_yolu or (kok / VARSAYILAN_META)
    meta = meta_oku(meta_yolu)
    hatalar: list[str] = []
    yeni_commitler: dict[str, str] = {}

    for ad in ARTEFAKTLAR:
        bolum = meta.get(ad)
        if not isinstance(bolum, dict):
            hatalar.append(f"meta bölümü eksik: [{ad}]")
            continue
        mevcut = bolum.get("commit")
        if not isinstance(mevcut, str) or not mevcut.strip():
            hatalar.append(f"[{ad}].commit boş veya metin değil")
            continue
        paket = _paket_yolu(kok, ad)
        if paket is None or not paket.exists():
            continue  # paket yoksa bu artefaktı atla
        gomulu = _paket_commit(paket, ad)
        if gomulu is None:
            hatalar.append(
                f"{ad}: pakette BUILD-COMMIT yok — commit güncellenemedi"
            )
            continue
        sorun = _commit_head_atasi_mi(kok, gomulu)
        if sorun is not None:
            hatalar.append(
                f"{ad}: paketteki gömülü commit geçersiz — {sorun}; "
                "paketi geçerli bir commit'ten yeniden derleyin"
            )
            continue
        if gomulu != mevcut.strip():
            yeni_commitler[ad] = gomulu

    if hatalar:
        return hatalar

    if not yeni_commitler:
        return [f"{VARSAYILAN_META} zaten güncel"]

    eski_metin = meta_yolu.read_text(encoding="utf-8")
    yeni_metin = _commit_satirlarini_degistir(eski_metin, yeni_commitler)
    beklenen = {
        ad: yeni_commitler.get(ad, meta[ad]["commit"])
        for ad in ARTEFAKTLAR
    }
    _yeni_metayi_dogrula(yeni_metin, beklenen)
    if kuru:
        return [
            f"{ad}: {meta[ad]['commit'].strip()} -> {yeni_commitler[ad]}"
            for ad in ARTEFAKTLAR if ad in yeni_commitler
        ]
    _guvenli_yaz(meta_yolu, yeni_metin)

    ozet = ", ".join(
        f"{ad}={yeni_commitler.get(ad, meta[ad]['commit'])}"
        for ad in ARTEFAKTLAR
    )
    return [f"{VARSAYILAN_META} güncellendi: {ozet}"]


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--meta", type=Path, default=None)
    ayar.add_argument("--dry-run", dest="kuru", action="store_true",
                      help="değişecek commit'leri yazdır, dosyayı değiştirme")
    secenek = ayar.parse_args(argv)

    try:
        sonuc = guncelle(secenek.repo, secenek.meta, kuru=secenek.kuru)
    except (OSError, ValueError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1

    for satir in sonuc:
        print(satir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
