#!/usr/bin/env python3
"""aday-160: en sade AppImage duman testi.

Var olan bir AppImage'i acar ve yerlesik kendi-denemelerini kosar:
  1) dosya var mi + yanindaki .sha256 saglam mi (varsa)
  2) --self-test        (APPIMAGE_EXTRACT_AND_RUN; gecici veri klasorleri)
  3) --gui-self-test    (xvfb-run varsa HER ZAMAN sanal ekranda; yoksa DISPLAY
                         ile dogrudan; --gui ile required|auto|skip secilebilir,
                         varsayilan auto)

Derleme YAPMAZ. Kullanim:
  python3 scripts/appimage_duman.py [AppImage-yolu] [--gui required|auto|skip]
          [--timeout SN] [--skip-if-missing]
Yol verilmezse dist/pdf-chat-*-x86_64.AppImage (en yeni) bulunur.
Cikis kodu: 0 = gecti, 1 = basarisizlik, 2 = dosya yok.

Bayat paket (aday-160 koruma): paket icindeki BUILD-COMMIT gecerli
HEAD'in atasi degilse (veya paket src/'den eskiyse) duman baslamadan
kirmizi doner; boylece eski pakete yesil verilmez. Damga atasi olsa da
damga sonrasi src/ degisimi varsa paket bayattir: AppImage src/'yi
icine gomger, eski gomulu kod taze sayilmaz.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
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


def _build_commit_pakette(appimage: Path) -> str | None:
    """Paket icindeki usr/src/BUILD-COMMIT'i okur; yoksa None doner."""
    calisma = Path(tempfile.mkdtemp(prefix="pdfchat-bc-"))
    cedem = str(appimage.resolve())
    try:
        subprocess.run(
            [cedem, "--appimage-extract", "usr/src/BUILD-COMMIT"],
            cwd=calisma,
            capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        shutil.rmtree(calisma, ignore_errors=True)
        return None
    dosya = calisma / "squashfs-root" / "usr" / "src" / "BUILD-COMMIT"
    try:
        ham = dosya.read_text(encoding="utf-8", errors="replace").strip().lower()
    except OSError:
        shutil.rmtree(calisma, ignore_errors=True)
        return None
    shutil.rmtree(calisma, ignore_errors=True)
    return ham or None


def _bayat_mi(appimage: Path, kok: Path) -> str | None:
    """Paket bayatsa aciklama doner, taze ise None doner.

    1) BUILD-COMMIT varsa: gecerli HEAD o commit'in torunu olmali
       (icermiyorsa paket eskidir) VE damga sonrasi src/ degisimi
       olmamali (AppImage src/'yi gomger; damga atasi olmasi gomulu
       kodun taze oldugunu kanitlamaz). Commit git gecmisinde yoksa
       (exit 128: bilinmeyen damga) da bayat sayilir: yargi
       verilemeyen damga tazelik kaniti sayilmaz.
    2) BUILD-COMMIT yoksa: paket, git'teki son src/ degisikliginden
       eski olamaz (mtime karsilastirmasi).
    """
    bc = _build_commit_pakette(appimage)
    git = shutil.which("git") or "git"
    if bc:
        try:
            r = subprocess.run(
                [git, "-C", str(kok), "merge-base", "--is-ancestor", bc, "HEAD"],
                capture_output=True, timeout=30)
            if r.returncode == 0:
                degisiklik = subprocess.run(
                    [git, "-C", str(kok), "log", "--format=%h", f"{bc}..HEAD", "--", "src/"],
                    capture_output=True, text=True, timeout=30)
                if degisiklik.returncode != 0:
                    return (f"BUILD-COMMIT {bc}: src/ degisim denetimi yapilamadi "
                            f"(exit {degisiklik.returncode}); tazelik dogrulanamiyor. "
                            f"Bayat sayildi: 'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
                satirlar = degisiklik.stdout.strip().splitlines()
                if satirlar:
                    ilk = satirlar[-1]
                    adet = len(satirlar)
                    return (f"BUILD-COMMIT {bc} sonrasi src/ degisimi var "
                            f"({adet} commit, ilk: {ilk}); gomulu kod bayat. "
                            f"'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
                return None
            baslik = subprocess.run(
                [git, "-C", str(kok), "rev-parse", "--short=8", "HEAD"],
                capture_output=True, text=True, timeout=30).stdout.strip()
            if r.returncode == 1:
                return (f"BUILD-COMMIT {bc} gecerli HEAD'in atas degil "
                        f"(HEAD: {baslik}); "
                        f"Bayat paket: 'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
            return (f"BUILD-COMMIT {bc} git gecmisinde bulunamadi "
                    f"(exit {r.returncode}); tazelik dogrulanamiyor. "
                    f"Bayat sayildi: 'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
        except (OSError, subprocess.SubprocessError):
            return (f"BUILD-COMMIT {bc}: git karsilastirmasi yapilamadi; "
                    f"tazelik dogrulanamiyor. Bayat sayildi: "
                    f"'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
    try:
        r = subprocess.run(
            [git, "-C", str(kok), "log", "-1", "--format=%ct", "--", "src/"],
            capture_output=True, text=True, timeout=30)
        son_src = int(r.stdout.strip() or "0")
    except (OSError, subprocess.SubprocessError, ValueError):
        son_src = 0
    if son_src and appimage.stat().st_mtime < son_src:
        return (f"Paket, son src/ degisikliginden once derlenmis "
                f"(paket: {time.strftime('%Y-%m-%d %H:%M', time.localtime(appimage.stat().st_mtime))}, "
                f"src: {time.strftime('%Y-%m-%d %H:%M', time.localtime(son_src))}); "
                f"Bayat paket: 'bash ./pdf-chat.sh --appimage' ile yeniden derleyin.")
    return None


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


def _temizle(kok: Path, deneme: int = 5) -> None:
    """Gecici klasoru sil. Grafik-yigini (Mesa) surec kapandiktan sonra da
    yazar; bu yuzden silmeyi birkac kez dene (2026-12-14 kosum bulgusu)."""
    for i in range(deneme):
        if not kok.exists():
            return
        shutil.rmtree(kok, ignore_errors=True)
        if not kok.exists():
            return
        time.sleep(0.4 * (i + 1))
    if kok.exists():
        print(f"UYARI: gecici klasor silinemedi: {kok}", file=sys.stderr)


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

    bayat = _bayat_mi(appimage, Path(__file__).resolve().parent.parent)
    if bayat:
        print(f"HATA: {bayat}", file=sys.stderr)
        return 1
    print("OK: paket taze (BUILD-COMMIT/mtime)")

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
    # ignore_cleanup_errors: gecikmeli yazim silmeyi bozarsa test kalmasin.
    with tempfile.TemporaryDirectory(prefix="pdfchat-duman-", dir=str(kok),
                                     ignore_cleanup_errors=True) as tmp:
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
            gui_env = env
            kosulabilir = True
            if shutil.which("xvfb-run"):
                # Yerel-CI kullanicinin masaustunde pencere acmasin: sanal ekran
                # her zaman tercih edilir, DISPLAY alt surece verilmez
                # (2026-12-14 kosum bulgusu).
                komut = ["xvfb-run", "-a"] + komut
                gui_env = {k: v for k, v in env.items() if k != "DISPLAY"}
            elif not env.get("DISPLAY"):
                kosulabilir = False
            if kosulabilir:
                gecen &= _kos(komut, gui_env, a.timeout, "gui-self-test")
            elif a.gui == "required":
                print("HATA: gui-self-test icin DISPLAY veya xvfb-run gerekli.",
                      file=sys.stderr)
                gecen = False
            else:
                print("ATLANDI: gui-self-test (DISPLAY/xvfb-run yok).")
    _temizle(Path(tmp))
    print("DUMAN: " + ("GECTI" if gecen else "KALDI"))
    return 0 if gecen else 1


if __name__ == "__main__":
    sys.exit(main())
