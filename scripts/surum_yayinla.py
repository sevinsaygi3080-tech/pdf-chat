#!/usr/bin/env python3
"""Tek komutluk sürüm yayını.

Sürümü günceller, MANIFEST'i tazeler, sürüm commit'ini ve meta commit'ini
oluşturur, etiketi bu commit'e koyar. Varsayılan mod dal + etiketi origin'e
iter; `main` korumalı olduğundan bu dalda doğrudan push reddedilir. `--pr`
modu sürüm dalını main'den oluşturur, dalı push eder ve etiketi PR
birleştikten sonra push edilmek üzere yerelde bırakır.

Kullanım:
    python3 scripts/surum_yayinla.py v3.17.0 [--dry-run] [--no-push]
    python3 scripts/surum_yayinla.py v3.17.0 --pr
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

_KOK_SCRIPTS = Path(__file__).resolve().parent
if str(_KOK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_KOK_SCRIPTS))

import manifest_guncelle  # noqa: E402
import surum_etiketle  # noqa: E402

VERSIYON_DOSYASI = Path("src") / "pdfchat_version.py"
_APP_SURUM = re.compile(r'^APP_VERSION\s*=\s*"([^"]+)"', re.M)
_SURUM_DESEN = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+[0-9A-Za-z._-]*$")
_GIT = shutil.which("git") or "git"


def _git(kok: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *args], capture_output=True, text=True,
        check=False,
    )


def _mevcut_surum(kok: Path) -> str:
    eslesme = _APP_SURUM.search(
        (kok / VERSIYON_DOSYASI).read_text(encoding="utf-8"))
    if not eslesme:
        raise ValueError(f"{VERSIYON_DOSYASI} içinde APP_VERSION bulunamadı")
    return eslesme.group(1)


def _dal_adi(kok: Path) -> str:
    return _git(kok, "symbolic-ref", "--short", "HEAD").stdout.strip()


def yayinla(kok: Path, surum: str, *, dry_run: bool = False,
            push: bool = True, pr: bool = False) -> int:
    kok = Path(kok).resolve()
    surum = surum[1:] if surum.startswith("v") else surum
    etiket = f"v{surum}"
    if not _SURUM_DESEN.match(surum):
        print(f"HATA: geçersiz sürüm: {surum}", file=sys.stderr)
        return 1
    if _git(kok, "rev-parse", "--is-inside-work-tree").returncode != 0:
        print(f"HATA: git deposu değil: {kok}", file=sys.stderr)
        return 1
    if _git(kok, "rev-parse", "--verify", "--quiet", f"refs/tags/{etiket}").returncode == 0:
        print(f"HATA: etiket zaten var: {etiket}", file=sys.stderr)
        return 1
    if _git(kok, "status", "--porcelain").stdout.strip():
        print("HATA: çalışma ağacı temiz değil; önce değişiklikleri "
              "commit'leyin veya temizleyin.", file=sys.stderr)
        return 1
    dal = _dal_adi(kok)
    if (push or pr) and not dal:
        print("HATA: --pr veya push için bir dalda olunmalı (detached HEAD değil).",
              file=sys.stderr)
        return 1
    if push and not pr and dal == "main":
        print("HATA: 'main' korumalı; doğrudan push yapılamaz. "
              "Sürüm dalı için --pr kullanın veya --no-push ile hazırlayın.",
              file=sys.stderr)
        return 1
    try:
        mevcut = _mevcut_surum(kok)
    except (OSError, ValueError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    if surum == mevcut:
        print(f"HATA: sürüm zaten {surum}; yeni bir sürüm verin.", file=sys.stderr)
        return 1

    if dry_run:
        print(f"dry-run: sürüm {mevcut} -> {surum}")
        if pr:
            hedef_dal = f"surum/{etiket}" if dal == "main" else dal
            print(f"dry-run: dal {hedef_dal}, {VERSIYON_DOSYASI}, MANIFEST, "
                  f"meta commit, tag {etiket}; yalnız dal push edilecek")
        else:
            print(f"dry-run: {VERSIYON_DOSYASI}, MANIFEST, meta commit, tag {etiket}"
                  + (", push ve release tetikleme" if push else ""))
        return 0

    if pr and dal == "main":
        hedef_dal = f"surum/{etiket}"
        if _git(kok, "rev-parse", "--verify", "--quiet",
                f"refs/heads/{hedef_dal}").returncode == 0:
            print(f"HATA: sürüm dalı zaten var: {hedef_dal}", file=sys.stderr)
            return 1
        gecis = _git(kok, "switch", "-c", hedef_dal)
        if gecis.returncode != 0:
            print(f"HATA: sürüm dalı oluşturulamadı: "
                  f"{(gecis.stderr or gecis.stdout).strip()}", file=sys.stderr)
            return 1
        print(f"sürüm dalı: {hedef_dal}")

    versiyon_yolu = kok / VERSIYON_DOSYASI
    eski_metin = versiyon_yolu.read_text(encoding="utf-8")
    yeni_metin = _APP_SURUM.sub(f'APP_VERSION = "{surum}"', eski_metin, count=1)
    versiyon_yolu.write_text(yeni_metin, encoding="utf-8")
    manifest_guncelle.guncelle(kok, [str(VERSIYON_DOSYASI)])
    _git(kok, "add", str(VERSIYON_DOSYASI), "MANIFEST.sha256")
    commit = _git(kok, "commit", "-m", f"surum: {surum}")
    if commit.returncode != 0:
        print(f"HATA: sürüm commit'i oluşturulamadı: "
              f"{(commit.stderr or commit.stdout).strip()}", file=sys.stderr)
        return 1
    print(f"sürüm commit'i: {_git(kok, 'rev-parse', '--short', 'HEAD').stdout.strip()}")

    sonuc = surum_etiketle.etiketle(kok, etiket, push=push and not pr)
    if sonuc != 0:
        return sonuc
    if pr:
        dal = _dal_adi(kok)
        it = _git(kok, "push", "-u", "origin", dal)
        if it.returncode != 0:
            print(f"HATA: sürüm dalı itilemedi: "
                  f"{(it.stderr or it.stdout).strip()}", file=sys.stderr)
            return 1
        print(f"sürüm dalı push edildi: {dal}")
        print("PR açmak için: gh pr create --fill --base main")
        print(f"PR birleştikten sonra etiketi tetikleyin: git push origin {etiket}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("surum", help="Yeni sürüm (ör. v3.17.0 veya 3.17.0)")
    ayar.add_argument("--repo", type=Path,
                      default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--dry-run", action="store_true",
                      help="Hiçbir şeyi değiştirmeden planı göster")
    gruplu = ayar.add_mutually_exclusive_group()
    gruplu.add_argument("--no-push", action="store_true",
                        help="Commit ve etiketi oluştur, origin'e itme")
    gruplu.add_argument("--pr", action="store_true",
                        help="Sürüm dalı oluştur, dalı push et; etiketi PR sonrasına bırak")
    secenek = ayar.parse_args(argv)
    return yayinla(secenek.repo, secenek.surum,
                   dry_run=secenek.dry_run, push=not secenek.no_push,
                   pr=secenek.pr)


if __name__ == "__main__":
    raise SystemExit(main())
