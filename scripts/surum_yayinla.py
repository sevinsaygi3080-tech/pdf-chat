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
import fcntl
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


def _git(kok: Path, *args: str, timeout: float | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [_GIT, "-C", str(kok), *args], capture_output=True, text=True,
            check=False, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            [_GIT, "-C", str(kok), *args], 124, "",
            "git komutu zaman aşımına uğradı",
        )


def _kilit_al(kok: Path):
    git_dizini = _git(kok, "rev-parse", "--git-dir").stdout.strip()
    if not git_dizini:
        return None
    yol = Path(git_dizini)
    if not yol.is_absolute():
        yol = kok / yol
    kilit = open(yol / "pdfchat-release.lock", "w", encoding="utf-8")
    try:
        fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        kilit.close()
        return None
    return kilit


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
    if _git(kok, "status", "--porcelain").stdout.strip():
        print("HATA: çalışma ağacı temiz değil; önce değişiklikleri "
              "commit'leyin veya temizleyin.", file=sys.stderr)
        return 1
    dal = _dal_adi(kok)
    if pr and dal == "main":
        hedef_dal = f"surum/{etiket}"
        dal_var = _git(kok, "rev-parse", "--verify", "--quiet",
                       f"refs/heads/{hedef_dal}").returncode == 0
        etiket_var = _git(kok, "rev-parse", "--verify", "--quiet",
                          f"refs/tags/{etiket}").returncode == 0
        if dal_var and etiket_var:
            it = _git(
                kok, "-c", "push.followTags=false", "push", "-u",
                "--no-follow-tags", "origin",
                f"refs/heads/{hedef_dal}:refs/heads/{hedef_dal}", timeout=120,
            )
            if it.returncode != 0:
                print(f"HATA: sürüm dalı itilemedi: "
                      f"{(it.stderr or it.stdout).strip()}", file=sys.stderr)
                return 1
            print(f"sürüm dalı yeniden push edildi: {hedef_dal}")
            print("PR açmak için: gh pr create --fill --base main")
            print("PR'ı merge commit ile birleştirin; squash/rebase etiketi ana dala taşımaz.")
            print(f"PR birleştikten sonra etiketi tetikleyin: git push origin {etiket}")
            return 0
    if _git(kok, "rev-parse", "--verify", "--quiet", f"refs/tags/{etiket}").returncode == 0:
        print(f"HATA: etiket zaten var: {etiket}", file=sys.stderr)
        return 1
    if (push or pr) and not dal:
        print("HATA: --pr veya push için bir dalda olunmalı (detached HEAD değil).",
              file=sys.stderr)
        return 1
    if pr and dal != "main":
        print("HATA: --pr yalnızca main dalından çalıştırılmalı.", file=sys.stderr)
        return 1
    guard_error = push and not pr and dal == "main"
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
            hedef_dal = f"surum/{etiket}"
            print(f"dry-run: dal {hedef_dal}, {VERSIYON_DOSYASI}, MANIFEST, "
                  f"meta commit, tag {etiket}; yalnız dal push edilecek")
        else:
            print(f"dry-run: {VERSIYON_DOSYASI}, MANIFEST, meta commit, tag {etiket}"
                  + (", push ve release tetikleme" if push else ""))
        if guard_error:
            print("dry-run: uyarı — main'e doğrudan push korumalı dalda reddedilir.")
        return 0

    if guard_error:
        print("HATA: 'main' korumalı; doğrudan push yapılamaz. "
              "Sürüm dalı için --pr kullanın veya --no-push ile hazırlayın.",
              file=sys.stderr)
        return 1

    if pr:
        hedef_dal = f"surum/{etiket}"
        if _git(kok, "rev-parse", "--verify", "--quiet",
                f"refs/heads/{hedef_dal}").returncode == 0:
            print(f"HATA: sürüm dalı zaten var: {hedef_dal}", file=sys.stderr)
            return 1
        uzak_dal = _git(kok, "ls-remote", "--heads", "origin",
                        f"refs/heads/{hedef_dal}", timeout=120)
        if uzak_dal.returncode != 0:
            print(f"HATA: uzak sürüm dalı denetlenemedi: "
                  f"{(uzak_dal.stderr or uzak_dal.stdout).strip()}",
                  file=sys.stderr)
            return 1
        if uzak_dal.stdout.strip():
            print(f"HATA: sürüm dalı uzakta zaten var: {hedef_dal}",
                  file=sys.stderr)
            return 1
        getir = _git(kok, "fetch", "origin", "main", timeout=120)
        if getir.returncode != 0:
            print(f"HATA: origin/main getirilemedi: "
                  f"{(getir.stderr or getir.stdout).strip()}", file=sys.stderr)
            return 1
        gecis = _git(kok, "switch", "-c", hedef_dal, "origin/main")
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
        it = _git(
            kok, "-c", "push.followTags=false", "push", "-u", "--no-follow-tags",
            "origin", f"refs/heads/{dal}:refs/heads/{dal}", timeout=120,
        )
        if it.returncode != 0:
            print(f"HATA: sürüm dalı itilemedi: "
                  f"{(it.stderr or it.stdout).strip()}", file=sys.stderr)
            return 1
        print(f"sürüm dalı push edildi: {dal}")
        print("PR açmak için: gh pr create --fill --base main")
        print("PR'ı merge commit ile birleştirin; squash/rebase etiketi ana dala taşımaz.")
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
    kok = secenek.repo.resolve()
    kilit = _kilit_al(kok)
    if kilit is None:
        print("HATA: başka bir sürüm yayını sürüyor.", file=sys.stderr)
        return 1
    try:
        return yayinla(kok, secenek.surum,
                       dry_run=secenek.dry_run, push=not secenek.no_push,
                       pr=secenek.pr)
    finally:
        kilit.close()


if __name__ == "__main__":
    raise SystemExit(main())
