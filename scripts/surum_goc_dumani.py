#!/usr/bin/env python3
"""Sürüm öncesi upgrade/downgrade duman kapısı.

Önceki yayın AppImage'ının yazdığı oturumu aday AppImage'a yükseltir,
yeni şemayla yazılan dosyayı eski AppImage'ın hâlâ okuyabildiğini doğrular
ve v3.18 tarzı ad-bazlı oturum dosyasının aday sürümde içerik-kimlikli
dosyaya taşındığını denetler. Son olarak aday AppImage'ın kendi
--self-test (ve mümkünse --gui-self-test) kapılarını koşar.

Kullanım:
    python3 scripts/surum_goc_dumani.py \
        --eski-appimage eski.AppImage \
        --yeni-appimage yeni.AppImage \
        [--gui auto|required|skip] [--timeout 900]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_KOK = Path(__file__).resolve().parents[1]


class GocHatasi(Exception):
    """Göç duman kapısında kullanıcıya gösterilecek hata."""


def _komut(cmd: list[str], *, env: dict[str, str] | None = None,
           cwd: Path | str | None = None, timeout: int = 900,
           ad: str = "") -> subprocess.CompletedProcess:
    print(f"-- {ad}: {' '.join(str(x) for x in cmd)}", flush=True)
    try:
        sonuc = subprocess.run(
            cmd, env=env, cwd=str(cwd) if cwd is not None else None,
            capture_output=True, text=True, timeout=timeout,
            preexec_fn=(lambda: os.umask(0o077)) if hasattr(os, "umask") else None)
    except subprocess.TimeoutExpired:
        raise GocHatasi(f"{ad} zaman aşımına uğradı ({timeout} sn)") from None
    except OSError as exc:
        raise GocHatasi(f"{ad} başlatılamadı: {exc}") from None
    if sonuc.returncode != 0:
        kuyruk = (sonuc.stdout + sonuc.stderr).strip().splitlines()[-12:]
        raise GocHatasi(
            f"{ad} başarısız (çıkış {sonuc.returncode}): "
            + " | ".join(kuyruk))
    return sonuc


def _gecici_kok(tercih: str | None = None) -> Path:
    if tercih:
        kok = Path(tercih).resolve()
        kok.mkdir(parents=True, exist_ok=True)
        return kok
    adaylar = [Path(tempfile.gettempdir()), _KOK]
    en_iyi = adaylar[0]
    en_bos = -1
    for aday in adaylar:
        try:
            bos = shutil.disk_usage(aday).free
        except OSError:
            continue
        if bos > en_bos:
            en_iyi, en_bos = aday, bos
    return en_iyi


def _temel_ortam(work: Path) -> dict[str, str]:
    home = work / "home"
    user = work / "user"
    system = work / "system"
    for yol in (home, user, system, home / ".config", home / ".local" / "share"):
        yol.mkdir(parents=True, exist_ok=True)
    ortam = {
        "PATH": os.environ.get(
            "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "TZ": os.environ.get("TZ", "UTC"),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "PDFCHAT_DATA_DIR": str(user),
        "PDFCHAT_SYSTEM_DIR": str(system),
        "PDFCHAT_AUTO_DOWNLOAD": "0",
    }
    for ad in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR"):
        if os.environ.get(ad):
            ortam[ad] = os.environ[ad]
    return ortam


def _appimage_cikar(appimage: Path, hedef: Path, *, timeout: int) -> Path:
    if not appimage.is_file():
        raise GocHatasi(f"AppImage yok: {appimage}")
    if not os.access(appimage, os.X_OK):
        appimage.chmod(appimage.stat().st_mode | 0o111)
    hedef.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ.get(
            "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "TZ": os.environ.get("TZ", "UTC"),
        "HOME": str(hedef),
        "TMPDIR": str(hedef),
    }
    _komut([str(appimage), "--appimage-extract"], cwd=hedef, env=env,
           timeout=timeout, ad="AppImage aç")
    kok = hedef / "squashfs-root"
    if not (kok / "usr" / "bin" / "python3").is_file():
        raise GocHatasi(f"AppImage içinde gömülü python3 yok: {appimage}")
    if not (kok / "usr" / "src" / "pdf_chat_app_v44.py").is_file():
        raise GocHatasi(f"AppImage içinde uygulama kaynağı yok: {appimage}")
    return kok


def _gomulu_calistir(kok: Path, betik: str, args: list[str], env: dict[str, str],
                     work: Path, timeout: int, ad: str) -> str:
    betik_yolu = work / f"{ad.replace(' ', '_')}.py"
    betik_yolu.write_text(betik, encoding="utf-8")
    ortam = dict(env)
    usr = kok / "usr"
    ortam["LD_LIBRARY_PATH"] = str(usr / "lib")
    ortam["PYTHONHOME"] = str(usr)
    ortam["PYTHONPATH"] = ":".join([
        str(usr / "src"), str(usr / "lib" / "python3.12" / "site-packages")])
    ortam["TIKTOKEN_CACHE_DIR"] = str(usr / "share" / "tiktoken")
    ortam["PDFCHAT_BUNDLED_NLTK_DATA"] = str(usr / "share" / "pdfchat" / "nltk-data")
    ortam["TCL_LIBRARY"] = str(usr / "share" / "tcltk" / "tcl8.6")
    ortam["TK_LIBRARY"] = str(usr / "share" / "tcltk" / "tk8.6")
    ortam["PATH"] = str(usr / "bin") + ":" + ortam.get("PATH", "")
    if (usr / "bin" / "tesseract").is_file():
        ortam["TESSDATA_PREFIX"] = str(usr / "share" / "tessdata")
    komut = [str(kok / "usr" / "bin" / "python3"), str(betik_yolu), *args]
    xvfb = shutil.which("xvfb-run")
    if xvfb:
        komut = [xvfb, "-a", *komut]
    sonuc = _komut(komut, env=ortam, cwd=kok, timeout=timeout, ad=ad)
    print(sonuc.stdout.strip())
    return sonuc.stdout


def _pdf_olustur(yol: Path) -> None:
    yol.write_bytes(b"%PDF-1.4\nsurum goc dumani\n")


_ESKI_KAYIT = """
import sys
import pdf_chat_app_v44 as app

pdf, sid = sys.argv[1], sys.argv[2]
mesajlar = [
    {"role": "user", "content": "surum gocu eski soru"},
    {"role": "assistant", "content": "surum gocu eski yanit",
     "sources": [1], "confidence": "yuksek"},
    {"role": "user", "content": "surum gocu silinecek"},
]
app.save_pdf_session(pdf, sid, mesajlar)
yuklenen = app.load_pdf_session(pdf, sid)
assert yuklenen is not None and len(yuklenen) == 3, yuklenen
assert yuklenen[0]["content"] == "surum gocu eski soru"
print("GOC_ESKI_KAYIT_OK")
"""

_YUKSELTME = """
import sys
import pdf_chat_app_v44 as app

pdf, sid = sys.argv[1], sys.argv[2]
msgs = app.load_pdf_session(pdf, sid)
assert msgs is not None, "eski oturum yüklenemedi"
assert len(msgs) == 3, msgs
assert msgs[0]["content"] == "surum gocu eski soru", msgs
assert msgs[1]["content"] == "surum gocu eski yanit", msgs
assert msgs[1].get("sources") == [1], msgs
assert msgs[1].get("confidence") == "yuksek", msgs
assert all(isinstance(m.get("id"), str) and m["id"] for m in msgs), msgs
silinecek = next(m for m in msgs if m["content"] == "surum gocu silinecek")
msgs = [m for m in msgs if m["content"] != "surum gocu silinecek"]
msgs.append({"role": "user", "content": "surum gocu yeni mesaj"})
app.save_pdf_session(pdf, sid, msgs, deleted_ids=[silinecek["id"]])
sonra = app.load_pdf_session(pdf, sid)
assert sonra is not None and len(sonra) == 3, sonra
contents = [m.get("content") for m in sonra]
assert "surum gocu silinecek" not in contents, contents
assert "surum gocu yeni mesaj" in contents, contents
yanit = next(m for m in sonra if m["content"] == "surum gocu eski yanit")
assert yanit.get("sources") == [1] and yanit.get("confidence") == "yuksek", yanit
raw = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(pdf))
assert raw["_meta"].get("schema_version", 0) >= 2, raw.get("_meta")
print("GOC_YUKSELTME_OK")
"""

_GERI_UYUM = """
import sys
import pdf_chat_app_v44 as app

pdf, sid = sys.argv[1], sys.argv[2]
msgs = app.load_pdf_session(pdf, sid)
assert msgs is not None, "eski sürüm yeni oturumu okuyamadı"
contents = [m.get("content") for m in msgs]
assert "surum gocu eski soru" in contents, contents
assert "surum gocu yeni mesaj" in contents, contents
assert "surum gocu silinecek" not in contents, contents
yanit = next(m for m in msgs if m["content"] == "surum gocu eski yanit")
assert yanit.get("sources") == [1] and yanit.get("confidence") == "yuksek", yanit
msgs.append({"role": "user", "content": "surum gocu eski ek"})
app.save_pdf_session(pdf, sid, msgs)
print("GOC_GERI_OK")
"""

_SON_KONTROL = """
import sys
import pdf_chat_app_v44 as app

pdf, sid = sys.argv[1], sys.argv[2]
msgs = app.load_pdf_session(pdf, sid)
assert msgs is not None, "eski sürüm yazdıktan sonra aday oturumu okuyamadı"
contents = [m.get("content") for m in msgs]
assert "surum gocu eski soru" in contents, contents
assert "surum gocu eski yanit" in contents, contents
assert "surum gocu yeni mesaj" in contents, contents
assert "surum gocu eski ek" in contents, contents
assert "surum gocu silinecek" not in contents, contents
yanit = next(m for m in msgs if m["content"] == "surum gocu eski yanit")
assert yanit.get("sources") == [1] and yanit.get("confidence") == "yuksek", yanit
assert all(isinstance(m.get("id"), str) and m["id"] for m in msgs), msgs
print("GOC_SON_KONTROL_OK")
"""

_V318_GOC = r"""
import json
import os
import sys
import pdf_chat_app_v44 as app

pdf, sid = sys.argv[1], sys.argv[2]
eski_yol = app._legacy_pdf_session_path(pdf)
os.makedirs(os.path.dirname(eski_yol), exist_ok=True)
with open(eski_yol, "w", encoding="utf-8") as f:
    f.write(
        "session_" + sid + " = [\n"
        '    { role = "user", content = "v318 eski soru" },\n'
        "]\n\n"
        "[_meta]\n"
        "pdf_path = " + json.dumps(pdf) + "\n"
        'app_version = "3.18.0"\n'
    )
assert not os.path.exists(app._get_pdf_session_path(pdf))
msgs = app.load_pdf_session(pdf, sid)
assert msgs is not None and msgs[0]["content"] == "v318 eski soru", msgs
yeni_yol = app._get_pdf_session_path(pdf)
assert os.path.exists(yeni_yol), yeni_yol
assert os.path.exists(eski_yol + ".migrated"), eski_yol
print("GOC_V318_OK")
"""


def _aday_kendi_testleri(yeni: Path, work: Path, *, gui: str,
                         timeout: int) -> None:
    env = _temel_ortam(work)
    env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
    env["TMPDIR"] = str(work)
    _komut([str(yeni), "--self-test"], env=env, timeout=timeout,
           ad="aday --self-test")
    print("OK: aday --self-test")

    if gui == "skip":
        print("ATLANDI: aday --gui-self-test (--gui skip)")
        return
    xvfb = shutil.which("xvfb-run")
    if xvfb:
        cmd = [xvfb, "-a", str(yeni), "--gui-self-test"]
    elif os.environ.get("DISPLAY"):
        cmd = [str(yeni), "--gui-self-test"]
    else:
        if gui == "required":
            raise GocHatasi("--gui-self-test için xvfb-run veya DISPLAY yok")
        print("ATLANDI: aday --gui-self-test (xvfb-run/DISPLAY yok)")
        return
    for ad in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR"):
        if os.environ.get(ad):
            env[ad] = os.environ[ad]
    _komut(cmd, env=env, timeout=timeout, ad="aday --gui-self-test")
    print("OK: aday --gui-self-test")


def goc_dumani(eski_appimage: Path, yeni_appimage: Path, *, gui: str = "auto",
               timeout: int = 900, work_dir: Path | str | None = None) -> None:
    eski_appimage = eski_appimage.resolve()
    yeni_appimage = yeni_appimage.resolve()
    if not yeni_appimage.is_file():
        raise GocHatasi(f"aday AppImage yok: {yeni_appimage}")
    gecici = _gecici_kok(str(work_dir) if work_dir else None)
    with tempfile.TemporaryDirectory(prefix="pdfchat-goc-", dir=str(gecici),
                                     ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        print("1/4 Eski ve aday AppImage açılıyor...")
        eski_kok = _appimage_cikar(eski_appimage, work / "eski-app",
                                   timeout=timeout)
        yeni_kok = _appimage_cikar(yeni_appimage, work / "yeni-app",
                                   timeout=timeout)

        print("2/4 Önceki sürümden aday sürüme yükseltme...")
        upgrade_work = work / "upgrade"
        pdf = upgrade_work / "kaynak.pdf"
        upgrade_work.mkdir(parents=True, exist_ok=True)
        _pdf_olustur(pdf)
        env = _temel_ortam(upgrade_work)
        sid = "20261231_120000_goc00001"
        _gomulu_calistir(eski_kok, _ESKI_KAYIT, [str(pdf), sid], env,
                         upgrade_work, timeout, "eski-kayit")
        _gomulu_calistir(yeni_kok, _YUKSELTME, [str(pdf), sid], env,
                         upgrade_work, timeout, "yukseltme")

        print("3/4 Eski sürüme dönüş ve aday son kontrolü...")
        _gomulu_calistir(eski_kok, _GERI_UYUM, [str(pdf), sid], env,
                         upgrade_work, timeout, "geri-uyum")
        _gomulu_calistir(yeni_kok, _SON_KONTROL, [str(pdf), sid], env,
                         upgrade_work, timeout, "son-kontrol")

        print("4/4 v3.18 ad-bazlı oturum göçü ve aday kendi testleri...")
        legacy_work = work / "legacy"
        legacy_pdf = legacy_work / "eski-belge.pdf"
        legacy_work.mkdir(parents=True, exist_ok=True)
        _pdf_olustur(legacy_pdf)
        legacy_env = _temel_ortam(legacy_work)
        _gomulu_calistir(yeni_kok, _V318_GOC,
                         [str(legacy_pdf), "20261231_120000_goc00002"],
                         legacy_env, legacy_work, timeout, "v318-goc")
        _aday_kendi_testleri(yeni_appimage, work / "aday-test", gui=gui,
                             timeout=timeout)

    print("GOC DUMANI: GEÇTİ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sürüm upgrade/downgrade duman kapısı")
    ap.add_argument("--eski-appimage", required=True,
                    help="Önceki yayın AppImage yolu")
    ap.add_argument("--yeni-appimage", required=True,
                    help="Aday AppImage yolu")
    ap.add_argument("--gui", choices=("auto", "required", "skip"), default="auto")
    ap.add_argument("--timeout", type=int, default=900,
                    help="Her komut için saniye")
    ap.add_argument("--work-dir",
                    help="Geçici çalışma kökü (varsayılan: en geniş boş disk)")
    a = ap.parse_args(argv)
    try:
        goc_dumani(Path(a.eski_appimage), Path(a.yeni_appimage),
                   gui=a.gui, timeout=a.timeout, work_dir=a.work_dir)
    except GocHatasi as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
