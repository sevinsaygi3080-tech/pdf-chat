#!/usr/bin/env python3
"""Sürüm etiketini derleme meta kaydıyla birlikte oluşturur.

Derlenmiş paketlerin BUILD-COMMIT değerlerini `dogrulama/derleme-meta.toml`
dosyasına yazar, meta değişikliğini commit'ler ve etiketi bu commit'e koyar.
Böylece etiketin ağaç durumu, yayımlanan artefaktların kaydını içerir.

Kullanım:
    python3 scripts/surum_etiketle.py v3.16.0 [--repo KOK]
             [--dry-run] [--push]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_KOK_SCRIPTS = Path(__file__).resolve().parent
if str(_KOK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_KOK_SCRIPTS))

import artefakt_tazelik  # noqa: E402
import derleme_meta_guncelle  # noqa: E402
import manifest_guncelle  # noqa: E402
import surum_etiketi_dogrula  # noqa: E402

META_YOLU = "dogrulama/derleme-meta.toml"
MANIFEST = "MANIFEST.sha256"
_GIT = shutil.which("git") or "git"


def _git(kok: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *args], capture_output=True, text=True,
        check=False,
    )


def _git_hata(kok: Path, *args: str) -> str:
    r = _git(kok, *args)
    return (r.stderr or r.stdout).strip()


def etiketle(kok: Path, etiket: str, *, dry_run: bool = False,
             push: bool = False) -> int:
    kok = Path(kok).resolve()
    try:
        surum = surum_etiketi_dogrula.dogrula(kok, etiket)
    except ValueError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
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

    meta_yolu = kok / META_YOLU
    onceki_meta = meta_yolu.read_text(encoding="utf-8") if meta_yolu.exists() else None
    sonuc = derleme_meta_guncelle.guncelle(kok, kuru=dry_run)
    basarili = (any("->" in s or "zaten güncel" in s for s in sonuc)
                if dry_run
                else any("güncellendi" in s or "zaten güncel" in s for s in sonuc))
    if not basarili:
        for satir in sonuc:
            print(f"HATA: {satir}", file=sys.stderr)
        return 1
    for satir in sonuc:
        print(satir)

    meta_degisti = ("->" in "\n".join(sonuc) if dry_run
                    else "güncellendi" in "\n".join(sonuc))
    if dry_run:
        if meta_degisti:
            print(f"dry-run: {META_YOLU} değişikliği commit'lenecek")
        print(f"dry-run: {etiket} etiketi HEAD'e oluşturulacak")
        return 0

    if not dry_run:
        hatalar, _uyarilar = artefakt_tazelik.denetle(kok, kaynak_only=True)
        if hatalar:
            if meta_degisti and onceki_meta is not None:
                meta_yolu.write_text(onceki_meta, encoding="utf-8")
            for hata in hatalar:
                print(f"HATA: {hata}", file=sys.stderr)
            return 1

    if meta_degisti:
        manifest_guncelle.guncelle(kok, [META_YOLU])
        _git(kok, "add", META_YOLU, MANIFEST)
        commit = _git(kok, "commit", "-m", f"derleme: {surum} meta kaydi")
        if commit.returncode != 0:
            print(f"HATA: meta commit'i oluşturulamadı: {_git_hata(kok, 'status')}",
                  file=sys.stderr)
            return 1
        print(f"meta commit'i: {_git(kok, 'rev-parse', '--short', 'HEAD').stdout.strip()}")

    tag = _git(kok, "tag", "-a", etiket, "-m", f"PDF Chat {surum}")
    if tag.returncode != 0:
        print(f"HATA: etiket oluşturulamadı: {(tag.stderr or tag.stdout).strip()}",
              file=sys.stderr)
        return 1

    if push:
        branch = _git(kok, "symbolic-ref", "--short", "HEAD").stdout.strip()
        if not branch:
            print("HATA: --push için bir dalda olunmalı (detached HEAD değil).",
                  file=sys.stderr)
            return 1
        dal = _git(kok, "push", "origin", f"HEAD:refs/heads/{branch}")
        if dal.returncode != 0:
            print(f"HATA: dal itilemedi: {(dal.stderr or dal.stdout).strip()}",
                  file=sys.stderr)
            return 1
        et = _git(kok, "push", "origin", f"refs/tags/{etiket}")
        if et.returncode != 0:
            print(f"HATA: etiket itilemedi: {(et.stderr or et.stdout).strip()}",
                  file=sys.stderr)
            return 1

    print(f"Etiket hazır: {etiket} -> {_git(kok, 'rev-parse', '--short', etiket).stdout.strip()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("etiket", help="Sürüm etiketi (ör. v3.16.0)")
    ayar.add_argument("--repo", type=Path,
                      default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--dry-run", action="store_true",
                      help="Meta değişikliğini ve etiketi yazmadan planı göster")
    ayar.add_argument("--push", action="store_true",
                      help="Meta commit'ini ve etiketi origin'e it")
    secenek = ayar.parse_args(argv)
    return etiketle(secenek.repo, secenek.etiket,
                    dry_run=secenek.dry_run, push=secenek.push)


if __name__ == "__main__":
    raise SystemExit(main())
