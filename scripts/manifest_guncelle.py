#!/usr/bin/env python3
"""MANIFEST.sha256 dosya-adıyla güncelle — satır numarası yok.

Kullanım:
    python3 scripts/manifest_guncelle.py [DOSYA ...]   # belirtilenler
    python3 scripts/manifest_guncelle.py --hepsi       # tüm girdiler
    python3 scripts/manifest_guncelle.py --degisenler  # git'te değişenler

Davranış:
- Var olan dosyanın hash'i yerine yazar (satır yeri değişmez).
- Yeni dosya, yol sıralamasında doğru yere eklenir (append yok).
- Silinen dosya listeden çıkarılır.
- Çıktı her zaman yol-sıralı (path < path) yazılır; yinelenen yol hata.
- MANIFEST.sha256'nın kendi satırı gövde-hash'i olarak tazelenir
  (doğrulayıcıya göre öz-satır atlanır; burada tutarlılık için yazılır).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _sha256(dosya: Path) -> str:
    ozet = hashlib.sha256()
    with dosya.open("rb") as fh:
        for blok in iter(lambda: fh.read(65536), b""):
            ozet.update(blok)
    return ozet.hexdigest()


def _oku(manifest: Path) -> dict[str, str]:
    """MANIFEST → {yol: hash}. Bozuk satırda ValueError fırlatır."""
    girdiler: dict[str, str] = {}
    for ham in manifest.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if not satir:
            continue
        ozet, ayirici, yol = satir.partition("  ")
        if not ayirici or len(ozet) != 64:
            raise ValueError(f"MANIFEST satırı bozuk: {satir[:60]}")
        if yol in girdiler:
            raise ValueError(f"MANIFEST'te yinelenen yol: {yol}")
        girdiler[yol] = ozet
    return girdiler


def _status_yollari(kok: Path, metin: str) -> set[str]:
    """`git status --porcelain=v1 -z` çıktısındaki yeni/eski yolları çıkar."""
    yollar: set[str] = set()
    parcalar = metin.split("\0")
    i = 0
    while i < len(parcalar):
        parca = parcalar[i]
        i += 1
        if len(parca) < 4:
            continue
        durum, yol = parca[:2], parca[3:]
        if durum[0] in "RC" or durum[1] in "RC":
            if i < len(parcalar) and parcalar[i]:
                yollar.add(parcalar[i])
                i += 1
        hedef = kok / yol
        if durum == "??" and hedef.is_dir():
            for dosya in hedef.rglob("*"):
                if dosya.is_file():
                    yollar.add(dosya.relative_to(kok).as_posix())
        else:
            yollar.add(yol)
    return yollar


def _degisenler(kok: Path) -> list[str]:
    """Git'te değişen/yeni/silinen yollar (repoya göreli)."""
    yollar: set[str] = set()
    git = shutil.which("git") or "git"
    try:
        durum = subprocess.run(
            [git, "status", "--porcelain=v1", "-z"], cwd=kok,
            capture_output=True, text=True, timeout=30)
        if durum.returncode == 0:
            yollar.update(_status_yollari(kok, durum.stdout))
    except Exception:
        pass
    try:
        fark = subprocess.run(
            [git, "diff", "--name-only", "HEAD"], cwd=kok,
            capture_output=True, text=True, timeout=30)
        if fark.returncode == 0:
            yollar.update(s.strip() for s in fark.stdout.splitlines()
                          if s.strip())
    except Exception:
        pass
    # MANIFEST'in kendisi sonuç kümesindeyse çıkar (öz-hash aşağıda).
    yollar.discard("MANIFEST.sha256")
    return sorted(yollar)


def guncelle(kok: Path, secilen: list[str] | None = None,
             hepsi: bool = False) -> list[str]:
    """Belirtilen (veya hepsi) yolların hash'lerini tazeler.

    Dönen: değiştirilen yollar. Sıralama her zaman yol-sıralı yazılır.
    """
    manifest = kok / "MANIFEST.sha256"
    girdiler = _oku(manifest) if manifest.is_file() else {}
    if hepsi or secilen is None:
        yollar = list(girdiler)
    else:
        yollar = list(secilen)
        for yol in yollar:
            if (kok / yol).is_file() and yol not in girdiler:
                girdiler[yol] = ""  # yeni girdi bu adımla eklenecek
    degisen: list[str] = []
    cikarilacak: list[str] = []
    for yol in yollar:
        hedef = kok / yol
        if not hedef.is_file():
            if yol in girdiler:
                cikarilacak.append(yol)
            continue
        yeni = _sha256(hedef)
        if girdiler.get(yol) != yeni:
            girdiler[yol] = yeni
            if yol != "MANIFEST.sha256":
                degisen.append(yol)
    for yol in cikarilacak:
        del girdiler[yol]
    # Yeni dosyalar: secilen listesinde olup girdide olmayanlar (yukarıda).
    tum = sorted(girdiler)
    govde = "".join(f"{girdiler[y]}  {y}\n" for y in tum
                    if y != "MANIFEST.sha256")
    oz_hash = hashlib.sha256(govde.encode("utf-8")).hexdigest()
    if "MANIFEST.sha256" in girdiler:
        girdiler["MANIFEST.sha256"] = oz_hash
    else:
        girdiler["MANIFEST.sha256"] = oz_hash
        tum = sorted(girdiler)
    metin = "".join(f"{girdiler[y]}  {y}\n" for y in tum)
    gecici = manifest.with_name(f".{manifest.name}.{os.getpid()}.tmp")
    try:
        gecici.write_text(metin, encoding="utf-8")
        os.replace(gecici, manifest)
    finally:
        if gecici.exists():
            gecici.unlink()
    return degisen


def main(argv: list[str]) -> int:
    kok = Path(__file__).resolve().parent.parent
    args = argv[1:]
    try:
        if "--hepsi" in args:
            degisen = guncelle(kok, hepsi=True)
            print(f"MANIFEST güncellendi (hepsi): {len(degisen)} girdi değişti")
        elif "--degisenler" in args:
            yollar = _degisenler(kok)
            degisen = guncelle(kok, yollar)
            print(f"MANIFEST güncellendi (değişenler): "
                  f"{len(degisen)} girdi değişti")
        else:
            yollar = [a for a in args if not a.startswith("-")]
            if not yollar:
                print("kullanım: manifest_guncelle.py [DOSYA ...] | "
                      "--hepsi | --degisenler", file=sys.stderr)
                return 2
            degisen = guncelle(kok, yollar)
            print(f"MANIFEST güncellendi: {len(degisen)} girdi değişti")
        for yol in degisen:
            print(f"  {yol}")
    except (ValueError, OSError) as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
