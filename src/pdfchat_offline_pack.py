#!/usr/bin/env python3
"""Çevrimdışı veri paketini (FastEmbed + Argos çeviri) güvenli biçimde içe aktarır.

Paket biçimi: kökte ``system/`` dizini, ``README.txt`` ve tüm dosyaların
SHA-256 özetlerini taşıyan ``SHA256SUMS``. Arşiv hem ``.tar.xz`` hem ``.zip``
olabilir. İçe aktarma önce geçici dizine açar, yol güvenliğini ve SHA-256
özetlerini doğrular, sonra yalnız ``system/`` içeriğini hedefe kopyalar.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

PAKET_ADI = "pdf-chat-{surum}-offline-data"
SHA256SUMS = "SHA256SUMS"
_ÖZET_SATIRI = re.compile(r"^([0-9a-f]{64})  (.+)$")


class OfflinePaketHatasi(RuntimeError):
    """Arşiv yolu, bütünlük veya içerik doğrulaması başarısız."""


def _sha256(yol: Path) -> str:
    özet = hashlib.sha256()
    with yol.open("rb") as akış:
        for parça in iter(lambda: akış.read(1024 * 1024), b""):
            özet.update(parça)
    return özet.hexdigest()


def _dosyalar(kök: Path) -> list[Path]:
    return sorted(yol for yol in kök.rglob("*") if yol.is_file())


def sha256sum_olustur(kök: Path) -> Path:
    """Kökteki tüm dosyalar için SHA256SUMS üretir (kendisi hariç)."""
    kök = Path(kök)
    satırlar = []
    hedef = kök / SHA256SUMS
    for yol in _dosyalar(kök):
        if yol == hedef:
            continue
        satırlar.append(f"{_sha256(yol)}  {yol.relative_to(kök).as_posix()}\n")
    hedef.write_text("".join(satırlar), encoding="utf-8")
    return hedef


def arsiv_olustur(kök: Path, çıktı_dizini: Path, sürüm: str,
                  biçimler: tuple[str, ...] = ("tar.xz", "zip")) -> list[Path]:
    """Hazırlanmış kök dizini desteklenen biçimlerde arşivler."""
    kök = Path(kök)
    çıktı_dizini = Path(çıktı_dizini)
    if not kök.is_dir():
        raise OfflinePaketHatasi(f"Arşivlenecek dizin bulunamadı: {kök}")
    bilinmeyen = [b for b in biçimler if b not in {"tar.xz", "zip"}]
    if bilinmeyen:
        raise OfflinePaketHatasi(f"Desteklenmeyen arşiv biçimi: {', '.join(bilinmeyen)}")
    çıktı_dizini.mkdir(parents=True, exist_ok=True)
    sha256sum_olustur(kök)
    dosyalar = _dosyalar(kök)
    ad = PAKET_ADI.format(surum=sürüm)
    üretilen: list[Path] = []
    if "tar.xz" in biçimler:
        hedef = çıktı_dizini / f"{ad}.tar.xz"
        with tarfile.open(hedef, "w:xz") as arşiv:
            for yol in dosyalar:
                arşiv.add(yol, arcname=yol.relative_to(kök).as_posix(), recursive=False)
        üretilen.append(hedef)
    if "zip" in biçimler:
        hedef = çıktı_dizini / f"{ad}.zip"
        with zipfile.ZipFile(hedef, "w", compression=zipfile.ZIP_STORED) as arşiv:
            for yol in dosyalar:
                arşiv.write(yol, arcname=yol.relative_to(kök).as_posix())
        üretilen.append(hedef)
    return üretilen


def _güvenli_ad(ad: str) -> PurePosixPath:
    if not ad or "\x00" in ad or "\\" in ad:
        raise OfflinePaketHatasi(f"Güvensiz arşiv yolu: {ad!r}")
    posix = PurePosixPath(ad)
    if (posix.is_absolute() or any(p in ("", ".", "..") for p in posix.parts)
            or ":" in posix.parts[0]):
        raise OfflinePaketHatasi(f"Güvensiz arşiv yolu: {ad!r}")
    return posix


def _güvenli_yol(kök: Path, ad: str) -> Path:
    posix = _güvenli_ad(ad)
    return kök.joinpath(*posix.parts)


def _tar_cikar(arsiv: Path, hedef_kök: Path) -> None:
    with tarfile.open(arsiv, "r:*") as tf:
        for üye in tf:
            hedef = _güvenli_yol(hedef_kök, üye.name)
            if üye.isdir():
                hedef.mkdir(parents=True, exist_ok=True)
            elif üye.isfile():
                hedef.parent.mkdir(parents=True, exist_ok=True)
                kaynak = tf.extractfile(üye)
                if kaynak is None:
                    raise OfflinePaketHatasi(f"Arşiv üyesi okunamadı: {üye.name}")
                with kaynak, hedef.open("wb") as çıktı:
                    shutil.copyfileobj(kaynak, çıktı)
            else:
                raise OfflinePaketHatasi(f"Desteklenmeyen arşiv üyesi (bağlantı/aygıt): {üye.name}")


def _zip_cikar(arsiv: Path, hedef_kök: Path) -> None:
    with zipfile.ZipFile(arsiv) as zf:
        for bilgi in zf.infolist():
            hedef = _güvenli_yol(hedef_kök, bilgi.filename)
            kip = (bilgi.external_attr >> 16) & 0xFFFF
            if kip and stat.S_ISLNK(kip):
                raise OfflinePaketHatasi(f"Desteklenmeyen arşiv üyesi (bağlantı): {bilgi.filename}")
            if bilgi.is_dir():
                hedef.mkdir(parents=True, exist_ok=True)
                continue
            hedef.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(bilgi) as kaynak, hedef.open("wb") as çıktı:
                shutil.copyfileobj(kaynak, çıktı)


def _kökteki_dizin_bul(kök: Path) -> Path:
    if (kök / "system").is_dir():
        return kök
    dizinler = [yol for yol in kök.iterdir() if yol.is_dir()]
    if len(dizinler) == 1 and (dizinler[0] / "system").is_dir():
        return dizinler[0]
    raise OfflinePaketHatasi("Arşiv içinde beklenen 'system/' dizini bulunamadı")


def _bütünlük_doğrula(kök: Path) -> None:
    sum_dosya = kök / SHA256SUMS
    if not sum_dosya.is_file():
        raise OfflinePaketHatasi(f"Arşivde {SHA256SUMS} bulunamadı")
    beklenen: dict[str, str] = {}
    for numara, satır in enumerate(sum_dosya.read_text(encoding="utf-8").splitlines(), 1):
        if not satır.strip():
            continue
        eşleşme = _ÖZET_SATIRI.fullmatch(satır)
        if not eşleşme:
            raise OfflinePaketHatasi(f"{SHA256SUMS}:{numara} biçimi geçersiz")
        özet, ad = eşleşme.groups()
        try:
            _güvenli_ad(ad)
        except OfflinePaketHatasi:
            raise OfflinePaketHatasi(f"{SHA256SUMS}:{numara} güvensiz yol içeriyor") from None
        if ad in beklenen:
            raise OfflinePaketHatasi(f"{SHA256SUMS}:{numara} yinelenen yol: {ad}")
        beklenen[ad] = özet
    gerçek = {
        yol.relative_to(kök).as_posix()
        for yol in _dosyalar(kök)
        if yol != sum_dosya
    }
    eksik = sorted(set(beklenen) - gerçek)
    fazla = sorted(gerçek - set(beklenen))
    if eksik or fazla:
        ayrıntı = []
        if eksik:
            ayrıntı.append(f"eksik={eksik[:5]}")
        if fazla:
            ayrıntı.append(f"listelenmemiş={fazla[:5]}")
        raise OfflinePaketHatasi(f"{SHA256SUMS} ile arşiv uyuşmuyor ({', '.join(ayrıntı)})")
    for ad, özet in beklenen.items():
        yol = kök.joinpath(*PurePosixPath(ad).parts)
        if _sha256(yol) != özet:
            raise OfflinePaketHatasi(f"SHA-256 uyuşmuyor: {ad}")


def _varsayılan_sistem_dizini() -> Path:
    ortam = os.environ.get("PDFCHAT_SYSTEM_DIR")
    if ortam:
        return Path(ortam).expanduser()
    veri = os.environ.get("PDFCHAT_DATA_DIR")
    if veri:
        return Path(veri).expanduser().parent / "system"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    return Path(xdg).expanduser() / "pdf-chat/data/system"


def yukle_arsivi(arsiv: Path, hedef_sistem: Path | None = None) -> Path:
    """Arşivi doğrular ve ``system/`` içeriğini hedefe birleştirir."""
    arşiv = Path(arsiv).expanduser()
    if not arşiv.is_file():
        raise OfflinePaketHatasi(f"Arşiv bulunamadı: {arşiv}")
    hedef_sistem = (Path(hedef_sistem) if hedef_sistem is not None
                    else _varsayılan_sistem_dizini()).expanduser()
    hedef_sistem.parent.mkdir(parents=True, exist_ok=True)
    ad = arşiv.name.lower()
    with tempfile.TemporaryDirectory(prefix=".pdfchat-offline-",
                                     dir=str(hedef_sistem.parent)) as geçici_ad:
        geçici = Path(geçici_ad)
        if ad.endswith(".zip"):
            _zip_cikar(arşiv, geçici)
        elif ad.endswith((".tar.xz", ".tar.gz", ".tgz", ".tar")):
            _tar_cikar(arşiv, geçici)
        else:
            raise OfflinePaketHatasi(
                "Desteklenmeyen arşiv biçimi; .tar.xz veya .zip kullanın")
        kök = _kökteki_dizin_bul(geçici)
        _bütünlük_doğrula(kök)
        kaynak = kök / "system"
        if not kaynak.is_dir():
            raise OfflinePaketHatasi("Arşivde 'system/' dizini yok")
        hedef_sistem.mkdir(parents=True, exist_ok=True)
        shutil.copytree(kaynak, hedef_sistem, dirs_exist_ok=True)
    return hedef_sistem


def _fastembed_durumu(sistem: Path) -> str:
    try:
        from pdfchat_models import BUNDLED_FILES
        dosyalar = BUNDLED_FILES
    except Exception:
        dosyalar = {"model_optimized.onnx": -1}
    dizin = sistem / "models" / "fastembed-pinned"
    for ad, boyut in dosyalar.items():
        dosya = dizin / ad
        if not dosya.is_file() or (boyut >= 0 and dosya.stat().st_size != boyut):
            return "eksik"
    return "yüklü"


def durum_metni(sistem: Path | None = None) -> str:
    sistem = Path(sistem) if sistem is not None else _varsayılan_sistem_dizini()
    try:
        from pdfchat_translate import PAKETLER
        çiftler = list(PAKETLER)
    except Exception:
        çiftler = ["tr_en", "en_tr", "it_en", "en_it"]
    satırlar = [f"Sistem dizini: {sistem}",
                f"FastEmbed ONNX: {_fastembed_durumu(sistem)}"]
    for çift in çiftler:
        dizin = sistem / "translate" / çift
        model = dizin / "model" / "model.bin"
        spm = dizin / "sentencepiece.model"
        hazır = (model.is_file() and model.stat().st_size > 0
                 and spm.is_file() and spm.stat().st_size > 0)
        satırlar.append(f"Çeviri {çift}: {'yüklü' if hazır else 'yok'}")
    return "\n".join(satırlar)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="PDF Chat çevrimdışı veri paketini içe aktar veya durumunu göster")
    parser.add_argument("--yukle", metavar="ARSIV", help=".tar.xz veya .zip veri paketi")
    parser.add_argument("--durum", action="store_true", help="Kurulu veri paketi durumunu göster")
    parser.add_argument("--hedef-sistem-dizini", help="Hedef system dizini (varsayılan: uygulama veri dizini)")
    args = parser.parse_args(argv)
    if not args.yukle and not args.durum:
        parser.print_help()
        return 2
    hedef = Path(args.hedef_sistem_dizini) if args.hedef_sistem_dizini else None
    if args.yukle:
        try:
            hedef = yukle_arsivi(Path(args.yukle), hedef)
        except (OfflinePaketHatasi, OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
            print(f"HATA: Çevrimdışı veri paketi içe aktarılamadı: {exc}", file=sys.stderr)
            return 1
        print(f"Çevrimdışı veri paketi içe aktarıldı: {hedef}")
    if args.durum or args.yukle:
        print(durum_metni(hedef))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
