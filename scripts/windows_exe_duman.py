#!/usr/bin/env python3
"""Paketlenmiş Windows EXE'sini açar ve açılış günlüğünü doğrular.

Kullanım:
    python scripts/windows_exe_duman.py --exe pdf-chat.exe --cikti-dizini exe-dumani
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

GEREKEN_IZLER = ("Zeyrek hazır", "Sistem veri preloader tamamlandı")


def _izler_tamam(log: Path) -> bool:
    try:
        metin = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return all(iz in metin for iz in GEREKEN_IZLER)


def duman_kos(exe: Path, cikti: Path, timeout: float) -> int:
    veri = cikti / "user"
    sistem = cikti / "system"
    for dizin in (cikti, veri, sistem):
        dizin.mkdir(parents=True, exist_ok=True)
    log = veri / "logs" / "pdfchat.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        log.unlink()
    except FileNotFoundError:
        pass
    stdout = cikti / "exe_stdout.log"
    env = os.environ.copy()
    env.update({
        "PDFCHAT_DATA_DIR": str(veri),
        "PDFCHAT_SYSTEM_DIR": str(sistem),
        "PDFCHAT_AUTO_DOWNLOAD": "0",
    })
    sonuc = 1
    with stdout.open("wb") as cikis:
        proc = subprocess.Popen(
            [str(exe), "--gui-self-test"],
            cwd=str(exe.parent),
            env=env,
            stdout=cikis,
            stderr=subprocess.STDOUT,
        )
        try:
            bitis = time.monotonic() + timeout
            while time.monotonic() < bitis:
                rc = proc.poll()
                if _izler_tamam(log):
                    if rc is None:
                        time.sleep(1)
                        rc = proc.poll()
                    if rc is not None and rc != 0:
                        print(
                            f"HATA: EXE açılış izlerinden sonra hata koduyla çıktı "
                            f"(kod {rc}).",
                            file=sys.stderr,
                        )
                        sonuc = 1
                    else:
                        print("OK: paketlenmiş EXE açıldı ve beklenen günlük izleri görüldü.")
                        sonuc = 0
                    break
                if rc is not None:
                    print(
                        f"HATA: EXE beklenen günlük izleri olmadan çıktı "
                        f"(kod {rc}).",
                        file=sys.stderr,
                    )
                    sonuc = 1
                    break
                time.sleep(0.5)
            else:
                print(
                    f"HATA: EXE {timeout:.0f} saniye içinde açılış izlerini yazmadı.",
                    file=sys.stderr,
                )
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    if log.exists():
        shutil.copyfile(log, cikti / "exe_duman.log")
    ozet = [
        "EXE dumanı OK" if sonuc == 0 else "EXE dumanı KIRMIZI",
        f"exe={exe}",
        f"günlük={log}",
    ]
    (cikti / "duman-ozet.txt").write_text("\n".join(ozet) + "\n", encoding="utf-8")
    return sonuc


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8", errors="replace")
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--exe", required=True, type=Path)
    ayar.add_argument("--cikti-dizini", required=True, type=Path)
    ayar.add_argument("--timeout", type=float, default=180.0)
    secenek = ayar.parse_args(argv)
    exe = secenek.exe.resolve()
    if not exe.is_file():
        print(f"HATA: EXE bulunamadı: {exe}", file=sys.stderr)
        return 2
    return duman_kos(exe, secenek.cikti_dizini.resolve(), secenek.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
