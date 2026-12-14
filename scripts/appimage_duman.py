#!/usr/bin/env python3
"""aday-160: en sade AppImage duman testi.

Var olan bir AppImage'i acar ve yerlesik kendi-denemelerini kosar:
  1) dosya var mi + yanindaki .sha256 saglam mi (varsa)
  2) --self-test        (APPIMAGE_EXTRACT_AND_RUN; gecici veri klasorleri)
  3) --gui-self-test    (DISPLAY varsa dogrudan, yoksa xvfb-run; --gui ile
                         required|auto|skip secilebilir, varsayilan auto)

Derleme YAPMAZ. Kullanim:
  python3 scripts/appimage_duman.py [AppImage-yolu] [--gui required|auto|skip]
          [--timeout SN] [--skip-if-missing]
Yol verilmezse dist/pdf-chat-*-x86_64.AppImage (en yeni) bulunur.
Cikis kodu: 0 = gecti, 1 = basarisizlik, 2 = dosya yok.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _en_genis_bos(yollar: list[Path]) -> Path:
    """En cok bos alani olan var olan klasoru secer (/tmp tmpfs kucuk olabilir)."""
    en_iyi, en_bos = None, -1
    for yol in yollar:
        try:
            while not yol.exists() and yol != yol.parent:
                yol = yol.parent
            bos = shutil.disk_usage(yol).free
        except OSError:
            continue
        if bos > en_bos:
            en_iyi, en_bos = yol, bos
    return en_iyi or Path(tempfile.gettempdir())


def _bul_appimage(arg: str | None) -> Path | None:
    if arg:
        return Path(arg)
    kok = Path(__file__).resolve().parent.parent
    adaylar = sorted((kok / "dist").glob("pdf-chat-*-x86_64.AppImage"),
                     key=lambda p: p.stat().st_mtime)
    return adaylar[-1] if adaylar else None


def _kos(cmd: list[str], env: dict, timeout: int, ad: str) -> bool:
    print(f"-- {ad}: {' '.join(cmd)}", flush=True)
    try:
        # umask 077: olusturulan klasorler baska hesaplara yazilabilir olmasin
        # (NLTK yazilabilir veri klasorunu reddeder).
        sonuc = subprocess.run(cmd, env=env, timeout=timeout,
                               capture_output=True, text=True,
                               preexec_fn=(lambda: os.umask(0o077))
                               if hasattr(os, "umask") else None)
    except subprocess.TimeoutExpired:
        print(f"HATA: {ad} zaman asimina ugradi ({timeout} sn).", file=sys.stderr)
        return False
    except OSError as exc:
        print(f"HATA: {ad} baslatilamadi: {exc}", file=sys.stderr)
        return False
    if sonuc.returncode != 0:
        print(f"HATA: {ad} basarisiz (cikis {sonuc.returncode}).", file=sys.stderr)
        kuyruk = (sonuc.stdout + sonuc.stderr).strip().splitlines()[-15:]
        for satir in kuyruk:
            print(f"   {satir}", file=sys.stderr)
        return False
    print(f"OK: {ad}")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AppImage duman testi (aday-160)")
    ap.add_argument("yol", nargs="?", help="AppImage yolu (yoksa dist/ taranir)")
    ap.add_argument("--gui", choices=("required", "auto", "skip"), default="auto")
    ap.add_argument("--timeout", type=int, default=900, help="komut basi saniye")
    ap.add_argument("--temp-dir", help="calisma klasoru (varsayilan: en bos disk)")
    ap.add_argument("--skip-if-missing", action="store_true",
                    help="dosya yoksa hata yerine atla (CI cagirmasi icin)")
    a = ap.parse_args(argv)

    appimage = _bul_appimage(a.yol)
    if appimage is None or not appimage.is_file():
        if a.skip_if_missing:
            print("AppImage yok; duman testi atlandi.")
            return 0
        print("HATA: AppImage bulunamadi "
              "(yol verin veya dist/ altina derleyin).", file=sys.stderr)
        return 2
    print(f"Duman testi: {appimage} ({appimage.stat().st_size // (1 << 20)} MiB)")

    sidecar = appimage.with_name(appimage.name + ".sha256")
    if sidecar.is_file():
        beklenen = sidecar.read_text(encoding="utf-8").split()[0]
        if _sha256(appimage) != beklenen:
            print("HATA: .sha256 saglamasi tutmuyor.", file=sys.stderr)
            return 1
        print("OK: .sha256 saglamasi")

    if not os.access(appimage, os.X_OK):
        appimage.chmod(appimage.stat().st_mode | 0o111)

    gecen = True
    # AppImage acma alani buyuk; /tmp kucuk tmpfs ise ana diske tasi.
    kok = Path(a.temp_dir) if a.temp_dir else _en_genis_bos(
        [Path(tempfile.gettempdir()), appimage.resolve().parent])
    with tempfile.TemporaryDirectory(prefix="pdfchat-duman-", dir=str(kok)) as tmp:
        print(f"Calisma klasoru: {tmp}")
        env = dict(os.environ)
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
        env["TMPDIR"] = tmp
        env["PDFCHAT_DATA_DIR"] = str(Path(tmp) / "user")
        env["PDFCHAT_SYSTEM_DIR"] = str(Path(tmp) / "system")
        # Ev dizini de gecici: gercek "Eski veri klasörü" sorulari acilir ve
        # kimse yanitlamazsa gui-self-test kilitlenir (2026-12-14 kosum bulgusu).
        env["HOME"] = str(Path(tmp) / "home")
        env["XDG_CONFIG_HOME"] = str(Path(tmp) / "home" / ".config")
        env["XDG_DATA_HOME"] = str(Path(tmp) / "home" / ".local" / "share")
        for yol in (env["PDFCHAT_DATA_DIR"], env["PDFCHAT_SYSTEM_DIR"],
                    env["XDG_CONFIG_HOME"], env["XDG_DATA_HOME"]):
            Path(yol).mkdir(parents=True, exist_ok=True)
        gecen &= _kos([str(appimage), "--self-test"], env, a.timeout, "self-test")

        if a.gui != "skip":
            komut = [str(appimage), "--gui-self-test"]
            kosulabilir = True
            if env.get("DISPLAY"):
                pass
            elif shutil.which("xvfb-run"):
                komut = ["xvfb-run", "-a"] + komut
            else:
                kosulabilir = False
            if kosulabilir:
                gecen &= _kos(komut, env, a.timeout, "gui-self-test")
            elif a.gui == "required":
                print("HATA: gui-self-test icin DISPLAY veya xvfb-run gerekli.",
                      file=sys.stderr)
                gecen = False
            else:
                print("ATLANDI: gui-self-test (DISPLAY/xvfb-run yok).")
    print("DUMAN: " + ("GECTI" if gecen else "KALDI"))
    return 0 if gecen else 1


if __name__ == "__main__":
    sys.exit(main())
