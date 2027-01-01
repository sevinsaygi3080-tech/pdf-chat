#!/usr/bin/env python3
"""Benchmark kapılarını tek tek, süre sınırıyla koşar; kaldığı yerden sürer.

Her kapı bitince sonuç dosyaya yazılır. Aynı commit için yeniden çalıştırınca
yalnız geçen kapılar atlanır; ATLANDI diyenler yeniden denenir.
Çıkış kodu: 0 hepsi doğrulandı, 1 kapı kaldı/atlandı ya da süresi doldu,
2 bütçe yetmedi.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
# scripts/ci_yerel.sh 4. adımındaki liste ile aynı sırada tutulur.
KAPILAR = (
    "synthetic_qa", "soru_tipi", "ocr_gurultu", "ocr_rakam", "gercek_derlem",
    "fusion", "anlam_semantik", "havuz_vektor", "performans", "puanlayici",
)
ONBELLEK_ISTEYEN = {"fusion", "anlam_semantik", "havuz_vektor"}


def komut(ad: str) -> list[str]:
    ek = ["--gate-onbellek-ister"] if ad in ONBELLEK_ISTEYEN else []
    return [sys.executable, str(KOK / "tests" / f"benchmark_{ad}.py"), "--gate", *ek]


def _sonlandir(surec: subprocess.Popen) -> None:
    if surec.poll() is not None:
        return
    try:
        os.killpg(surec.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    surec.wait()


def _calistir(komut_arg: list[str], env: dict, gunluk: Path, sinir: float) -> str:
    with gunluk.open("w", encoding="utf-8") as f:
        surec = subprocess.Popen(  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
            komut_arg, cwd=KOK, env=env, stdout=f, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            kod = surec.wait(timeout=sinir)
        except subprocess.TimeoutExpired:
            _sonlandir(surec)
            return "sure_doldu"
        except BaseException:
            _sonlandir(surec)
            raise
    return "gecti" if kod == 0 else "kaldi"


def _atlandi_mi(metin: str) -> bool:
    for satir in metin.splitlines():
        satir = satir.strip()
        if satir.startswith("ATLANDI") or "KAPISI ATLANDI" in satir:
            return True
    return False


def kos(ad: str, sinir: float, gunluk: Path) -> dict:
    env = dict(os.environ)
    if ad in ONBELLEK_ISTEYEN:
        env["PDFCHAT_EMBED_ISLEM"] = "yerel"
    bas = time.monotonic()
    durum = _calistir(komut(ad), env, gunluk, sinir)
    metin = gunluk.read_text(encoding="utf-8", errors="replace")
    if durum == "gecti" and "GATE OK" not in metin:
        durum = "atlandi" if _atlandi_mi(metin) else "kaldi"
    return {"durum": durum, "saniye": round(time.monotonic() - bas, 1)}


def _oku(yol: Path) -> dict:
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _yaz_atomik(yol: Path, veri: dict) -> None:
    gecici = yol.with_name(f".{yol.name}.{os.getpid()}.tmp")
    try:
        gecici.write_text(json.dumps(veri, indent=2), encoding="utf-8")
        os.replace(gecici, yol)
    finally:
        if gecici.exists():
            gecici.unlink()


def _kilit_al(kok: Path):
    dosya = (kok / ".kilit").open("w", encoding="utf-8")
    try:
        fcntl.flock(dosya, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        dosya.close()
        return None
    return dosya


def _surum_ozeti() -> str:
    git = shutil.which("git") or "git"
    bas = subprocess.run(  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
        [git, "rev-parse", "HEAD"], cwd=KOK, text=True, capture_output=True, check=True
    ).stdout.strip()
    durum = subprocess.run(  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
        [git, "status", "--porcelain"], cwd=KOK, text=True, capture_output=True
    ).stdout
    fark = subprocess.run(  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
        [git, "diff", "HEAD"], cwd=KOK, text=True, capture_output=True
    ).stdout
    ozet = hashlib.sha256((durum + "\0" + fark).encode("utf-8")).hexdigest()[:16]
    return f"{bas}:{ozet}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cikti", type=Path, default=Path("benchmark-sonuc"))
    ap.add_argument("--sinir", type=float, default=900, help="kapı başına saniye")
    ap.add_argument("--butce", type=float, default=0, help="toplam saniye (0: sınırsız)")
    ap.add_argument("--onceki", type=Path, help="karşılaştırılacak sonuc.json")
    a = ap.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    kilit = _kilit_al(a.cikti)
    if kilit is None:
        print("Aynı çıktı dizininde başka bir koşucu çalışıyor.")
        return 2
    surum = _surum_ozeti()
    dosya = a.cikti / "sonuc.json"
    kayit = _oku(dosya)
    if kayit.get("surum") != surum:
        kayit = {"surum": surum, "kapilar": {}}
    onceki = _oku(a.onceki).get("kapilar", {}) if a.onceki else {}
    bas = time.monotonic()
    for ad in KAPILAR:
        if kayit["kapilar"].get(ad, {}).get("durum") == "gecti":
            continue
        kalan = a.butce - (time.monotonic() - bas) if a.butce else a.sinir
        if kalan <= 0:
            print("Bütçe bitti; aynı komutla sürdürün.")
            return 2
        sonuc = kos(ad, min(a.sinir, kalan), a.cikti / f"{ad}.log")
        if sonuc["durum"] == "sure_doldu" and kalan < a.sinir:
            print(f"{ad}: bütçeye sığmadı; aynı komutla sürdürün.")
            return 2
        kayit["kapilar"][ad] = sonuc
        _yaz_atomik(dosya, kayit)
        eski = onceki.get(ad, {}).get("saniye")
        fark = f" (önceki {eski} sn)" if eski else ""
        print(f"{ad:16} {sonuc['durum']:11} {sonuc['saniye']:>7} sn{fark}", flush=True)
    durumlar = {ad: k["durum"] for ad, k in kayit["kapilar"].items()}
    atlanan = [ad for ad, d in durumlar.items() if d == "atlandi"]
    if atlanan:
        print(f"DOĞRULANMADI (atlandı): {', '.join(atlanan)}")
    return 0 if all(d == "gecti" for d in durumlar.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
