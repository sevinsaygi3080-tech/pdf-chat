#!/usr/bin/env python3
"""aday-50: paket-bütünlüğü guard'ı — MANIFEST.sha256 vs disk.

Zincir-6 (3. koşum) dersi: kullanıcının tests/ ağacında eski sürümden kalma
bir dosya (aday-44-öncesi test_embedding_tuning.py varyantı) Xvfb fazında
tek-test fail üretti ve neden pakette aranmaya çalışıldı. Bu betik
--test'in EN BAŞINDA (imaj derlemesinden önce) çalışır:

    python3 scripts/paket_dogrula.py [KÖK]     # KÖK varsayılan: repo-kökü

Kapsam: MANIFEST'taki TÜM girdiler (EKSİK / UYUŞMUYOR) + src/ tests/ scripts/
altındaki MANIFEST-dışı FAZLA dosyalar (bayat yeniden-adlandırma yakalanır).
Kullanıcı-durumu (data/) ve önbellekler (__pycache__, .pytest_cache,
.ruff_cache, *.pyc) yok-sayılır. Uyuşmazlıkta exit 1 + temiz-çıkarım talimatı.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

KAPSAM = ("src", "tests", "scripts")
YOKSAY_DIZIN = {"__pycache__", ".pytest_cache", ".ruff_cache",
                ".anlam_vektor_cache",   # aday-194: gitignored test-runtime önbelleği (aday-190'dan beri yazılıyor)
                ".fusion_vektor_cache"}  # aday-199: fusion-benchmark gömme-önbelleği (gitignored; ~60dk yeniden-gömme maliyeti)
YOKSAY_UZANTI = {".pyc", ".pyo"}


def _sha256(dosya: Path) -> str:
    ozet = hashlib.sha256()
    with dosya.open("rb") as fh:
        for blok in iter(lambda: fh.read(65536), b""):
            ozet.update(blok)
    return ozet.hexdigest()


def dogrula(kok: Path) -> list[str]:
    """KÖK ağacını MANIFEST.sha256 ile karşılaştırır; sorun listesi döndürür."""
    manifest = kok / "MANIFEST.sha256"
    if not manifest.is_file():
        return ["MANIFEST.sha256 yok — paket eksik/bozuk çıkarılmış olabilir"]
    sorunlar: list[str] = []
    gorulen: set[str] = set()
    yollar: list[str] = []
    for ham in manifest.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if not satir:
            continue
        ozet, ayirici, yol = satir.partition("  ")
        if not ayirici or len(ozet) != 64 or "/" in ozet or " " in yol:
            sorunlar.append(f"MANIFEST satırı bozuk: {satir[:60]}")
            continue
        if yol == "MANIFEST.sha256":
            continue
        gorulen.add(yol)
        yollar.append(yol)
        hedef = kok / yol
        if not hedef.is_file():
            sorunlar.append(f"EKSİK: {yol}")
        elif _sha256(hedef) != ozet:
            sorunlar.append(f"UYUŞMUYOR: {yol}")
    if yollar != sorted(yollar):
        sorunlar.append("SIRASIZ: MANIFEST yolları sıralı değil "
                        "(scripts/manifest_guncelle.py ile düzeltin)")
    if len(gorulen) != len(yollar):
        sorunlar.append("YINELENEN: MANIFEST'te yinelenen yol var")
    for dizin in KAPSAM:
        taban = kok / dizin
        if not taban.is_dir():
            continue
        for yol in taban.rglob("*"):
            if not yol.is_file() or yol.suffix in YOKSAY_UZANTI:
                continue
            if YOKSAY_DIZIN & set(yol.relative_to(kok).parts):
                continue
            rel = yol.relative_to(kok).as_posix()
            if rel not in gorulen:
                sorunlar.append(f"FAZLA: {rel}")
    return sorunlar


def main(argv: list[str]) -> int:
    kok = (Path(argv[1]).resolve() if len(argv) > 1
           else Path(__file__).resolve().parent.parent)
    sorunlar = dogrula(kok)
    if sorunlar:
        print("PAKET BAYAT/EKSİK — paketi temiz çıkarın:", file=sys.stderr)
        print("  rm -rf ~/pdf-chat && unzip -o <paket.zip> -d ~", file=sys.stderr)
        for s in sorunlar[:20]:
            print(f"  - {s}", file=sys.stderr)
        if len(sorunlar) > 20:
            print(f"  … +{len(sorunlar) - 20} sorun daha", file=sys.stderr)
        return 1
    print(f"Paket-bütünlüğü OK: MANIFEST.sha256 ({kok})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
