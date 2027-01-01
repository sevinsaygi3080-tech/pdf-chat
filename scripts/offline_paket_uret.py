#!/usr/bin/env python3
"""FastEmbed + Argos çeviri paketlerini SHA-256 doğrulamalı çevrimdışı arşive paketler.

Kullanım:
    python3 scripts/offline_paket_uret.py --cikti-dizini dist/offline
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))

from pdfchat_offline_pack import arsiv_olustur  # noqa: E402
from pdfchat_version import APP_VERSION  # noqa: E402


def _ilerleme(yslenen: int, toplam: int) -> None:
    yuzde = min(100, int(yslenen * 100 / max(1, toplam)))
    print(f"\r  indiriliyor: %{yuzde} "
          f"({yslenen // (1024 * 1024)}/{toplam // (1024 * 1024)} MB)",
          end="", flush=True)


def _fastembed_hazirla(hedef: Path, kaynak: Path | None) -> None:
    if kaynak and kaynak.is_dir() and (kaynak / "model_optimized.onnx").is_file():
        print(f"FastEmbed modeli mevcut önbellekten kopyalanıyor: {kaynak}", flush=True)
        shutil.copytree(kaynak, hedef, dirs_exist_ok=True)
    kurulum = KOK / "scripts" / "install_fastembed_model.py"
    subprocess.run([sys.executable, str(kurulum), "--dir", str(hedef)], check=True)


def _ceviri_paketi_yuklu(dizin: Path) -> bool:
    model = dizin / "model" / "model.bin"
    sentencepiece = dizin / "sentencepiece.model"
    return (model.is_file() and model.stat().st_size > 0
            and sentencepiece.is_file() and sentencepiece.stat().st_size > 0)


def _ceviri_onbellege_yaz(kaynak: Path, hedef: Path) -> None:
    if _ceviri_paketi_yuklu(hedef):
        return
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(f".{hedef.name}.{os.getpid()}.tmp")
    shutil.rmtree(gecici, ignore_errors=True)
    try:
        shutil.copytree(kaynak, gecici)
        if hedef.exists():
            shutil.rmtree(hedef, ignore_errors=True)
        os.replace(gecici, hedef)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


def _ceviri_hazirla(sistem: Path, ciftler: list[str],
                    onbellek: Path | None = None) -> None:
    os.environ["PDFCHAT_SYSTEM_DIR"] = str(sistem)
    from pdfchat_translate import PAKETLER, paket_durumu, paket_indir

    bilinmeyen = [c for c in ciftler if c not in PAKETLER]
    if bilinmeyen:
        raise SystemExit(f"Bilinmeyen çeviri paketi: {', '.join(bilinmeyen)}")
    for cift in ciftler:
        kaynak = onbellek / cift if onbellek is not None else None
        hedef = sistem / "translate" / cift
        if kaynak is not None and paket_durumu(cift) != "yüklü" and _ceviri_paketi_yuklu(kaynak):
            shutil.copytree(kaynak, hedef, dirs_exist_ok=True)
    for cift in ciftler:
        if paket_durumu(cift) == "yüklü":
            print(f"{cift}: yüklü (atlandı)", flush=True)
        else:
            print(f"{cift}: indiriliyor...", flush=True)
            paket_indir(cift, progress=_ilerleme)
            print(f"\n{cift}: hazır", flush=True)
        if onbellek is not None:
            _ceviri_onbellege_yaz(sistem / "translate" / cift, onbellek / cift)


def _readme_olustur(surum: str, ciftler: list[str]) -> str:
    satirlar = [
        "PDF Chat çevrimdışı veri paketi",
        f"Sürüm: {surum}",
        "",
        "İçerik:",
        "- system/models/fastembed-pinned/: FastEmbed MiniLM ONNX modeli",
        "- system/translate/: Argos çeviri paketleri",
    ]
    for cift in ciftler:
        satirlar.append(f"  - {cift}")
    satirlar += [
        "",
        "AppImage içe aktarma:",
        "  ./pdf-chat-%s-x86_64.AppImage --offline-data-yukle "
        "pdf-chat-%s-offline-data.tar.xz" % (surum, surum),
        "",
        "Elle kurulum (Linux):",
        "  mkdir -p ~/.local/share/pdf-chat/data",
        "  tar -xJf pdf-chat-%s-offline-data.tar.xz "
        "-C ~/.local/share/pdf-chat/data" % surum,
        "",
        "Zip paketi de aynı düzeni taşır; içeriği veri kökündeki system/ dizinine çıkarın.",
        "Dosya bütünlüğü SHA256SUMS ile doğrulanabilir.",
        "Bu paket yalnızca model ve çeviri verisi içerir; API anahtarı, kullanıcı verisi,",
        "GGUF modeli veya OCR verisi içermez.",
        "",
    ]
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="PDF Chat çevrimdışı veri arşivi üretir")
    parser.add_argument("--cikti-dizini", default=str(KOK / "dist" / "offline"))
    parser.add_argument("--surum", default=APP_VERSION)
    parser.add_argument("--bicim", default="tar.xz,zip",
                        help="Virgülle tar.xz ve/veya zip (varsayılan: ikisi)")
    parser.add_argument("--fastembed-kaynak", default=os.environ.get("PDFCHAT_MODEL_CACHE", ""),
                        help="Mevcut FastEmbed model dizini (indirmeyi hızlandırır)")
    parser.add_argument("--ceviri-kaynak",
                        default=os.environ.get("PDFCHAT_TRANSLATE_CACHE", ""),
                        help="Mevcut çeviri paketleri dizini (yeniden indirmeyi önler)")
    parser.add_argument("--ceviri-paketleri", default="tum",
                        help="'tum' veya tr_en,en_tr gibi virgülle çift listesi")
    args = parser.parse_args(argv)

    cikti = Path(args.cikti_dizini).expanduser().resolve()
    cikti.mkdir(parents=True, exist_ok=True)
    bicimler = tuple(b.strip() for b in args.bicim.split(",") if b.strip())
    if not bicimler or any(b not in {"tar.xz", "zip"} for b in bicimler):
        raise SystemExit("HATA: --bicim yalnız tar.xz ve/veya zip olabilir")

    if args.ceviri_paketleri.strip().lower() in {"tum", "tüm", "all"}:
        from pdfchat_translate import PAKETLER
        ciftler = list(PAKETLER)
    else:
        ciftler = [c.strip() for c in args.ceviri_paketleri.split(",") if c.strip()]

    with tempfile.TemporaryDirectory(prefix="pdfchat-offline-", dir=str(cikti.parent)) as gecici_ad:
        kok = Path(gecici_ad)
        sistem = kok / "system"
        sistem.mkdir(parents=True, exist_ok=True)
        fastembed = sistem / "models" / "fastembed-pinned"
        _fastembed_hazirla(fastembed, Path(args.fastembed_kaynak) if args.fastembed_kaynak else None)
        ceviri_kaynak = (Path(args.ceviri_kaynak).expanduser().resolve()
                         if args.ceviri_kaynak else None)
        _ceviri_hazirla(sistem, ciftler, ceviri_kaynak)
        (kok / "README.txt").write_text(_readme_olustur(args.surum, ciftler), encoding="utf-8")
        os.environ["PDFCHAT_SYSTEM_DIR"] = str(sistem)
        uretilen = arsiv_olustur(kok, cikti, args.surum, bicimler)
    for yol in uretilen:
        print(f"Üretildi: {yol} ({yol.stat().st_size / (1024 * 1024):.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
