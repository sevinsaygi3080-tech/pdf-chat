#!/usr/bin/env python3
"""Artefakt tazeliği: AppImage/EXE derleme meta verisi ile kaynak uyumu.

`dogrulama/derleme-meta.toml` içindeki her artefakt için:
- meta commit'i HEAD'in atası mı?
- meta commit'ten sonra HEAD'de kaynak yolunda değişiklik var mı?
- çalışma ağacında (izlenmemiş dahil) kaynak yolunda değişiklik var mı?
- AppImage/EXE paketindeki BUILD-COMMIT meta commit ile uyumlu mu?

Hatalar: meta commit yok/HEAD'in atası değil, kaydedilmemiş kaynak
değişikliği, paket eksik/uyumsuz. Bunlar betiği exit 1 ile bitirir.
Uyarılar: meta commit HEAD'in gerisinde (kaynak değişti) veya paketteki
commit meta'dan ileri. Bunlar yalnız uyarıdır, exit 0 döner; `--strict`
ile sert hata sayılır ve exit 1 döner.

Sürüm denetimi (`--surum-denetimi`, CI surum kipi): dist'te güncel APP_VERSION
adlı AppImage ve sha256 dosyası olmalı, eski sürüm adlı AppImage kalmamalı;
paket dosyaları son kaynak commit'inden yeni olmalı.

Kullanım: python3 scripts/artefakt_tazelik.py [--repo KOK] [--meta YOL]
         [--report | --json] [--strict] [--surum-denetimi]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

_KOK_SCRIPTS = Path(__file__).resolve().parent
if str(_KOK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_KOK_SCRIPTS))
from artefakt_commit import appimage_gomulu_commit, exe_gomulu_commit  # noqa: E402
from dist_dosyalari import taninan_dist_dosyalari  # noqa: E402

VARSAYILAN_META = Path("dogrulama") / "derleme-meta.toml"
ARTEFAKTLAR = ("appimage", "exe")
VARSAYILAN_EXE = Path("dist") / "pdfchat_exe"
VARSAYILAN_APPIMAGE_KALIBI = "pdf-chat-*-x86_64.AppImage"
SURUM_DOSYASI = Path("src") / "pdf_chat_app_v44.py"
_SURUM_DESEN = re.compile(r'^APP_VERSION\s*=\s*"([^"]+)"', re.M)
_GIT = shutil.which("git") or "git"


def _git(kok: Path, *arguman: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *arguman],
        capture_output=True, text=True, check=False,
    )


def meta_oku(meta_yolu: Path) -> dict[str, tuple[str, list[str]]]:
    """{artefakt: (commit, kaynak yolları)} döndürür; hatalıysa ValueError."""
    try:
        veri = tomllib.loads(meta_yolu.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as hata:
        raise ValueError(f"meta okunamadı ({meta_yolu}): {hata}") from hata
    sonuc: dict[str, tuple[str, list[str]]] = {}
    for ad in ARTEFAKTLAR:
        bolum = veri.get(ad)
        if not isinstance(bolum, dict):
            raise ValueError(f"meta bölümü eksik: [{ad}]")
        commit = bolum.get("commit")
        kaynak = bolum.get("kaynak")
        if not isinstance(commit, str) or not commit.strip():
            raise ValueError(f"[{ad}].commit boş veya metin değil")
        if (not isinstance(kaynak, list) or not kaynak
                or not all(isinstance(y, str) and y.strip() for y in kaynak)):
            raise ValueError(f"[{ad}].kaynak boş olmayan metin listesi değil")
        sonuc[ad] = (commit.strip(), list(kaynak))
    return sonuc


def _satirlar(metin: str) -> list[str]:
    return [s.strip() for s in metin.splitlines() if s.strip()]


def _appimage_yolu(kok: Path) -> Path | None:
    """En yeni AppImage paketinin yolu; yoksa None."""
    adaylar = sorted(
        (kok / "dist").glob(VARSAYILAN_APPIMAGE_KALIBI),
        key=lambda p: p.stat().st_mtime,
    )
    return adaylar[-1] if adaylar else None


def _paket_yolu(kok: Path, ad: str) -> Path | None:
    """Meta'nın beklediği paketin dosya yolu; yoksa None."""
    if ad == "appimage":
        return _appimage_yolu(kok)
    return kok / VARSAYILAN_EXE


def _paket_beklenen_ad(ad: str) -> str:
    if ad == "appimage":
        return f"dist/{VARSAYILAN_APPIMAGE_KALIBI}"
    return str(VARSAYILAN_EXE)


def _kaynak_durumu(kok: Path, kaynak: list[str]) -> list[str]:
    """Çalışma ağacında kaynak yollarındaki değişiklikler; boşsa temiz."""
    durum = [s for s in _git(
        kok, "status", "--porcelain", "--untracked-files=all", "--", *kaynak
    ).stdout.splitlines() if s.strip()]
    # Porcelain satırındaki baştaki durum sütunu korunmalı (strip path'i bozar).
    return [s[2:].lstrip() if len(s) > 2 else s for s in durum]


def _kaynak_diff(kok: Path, commit: str, kaynak: list[str]) -> list[str]:
    """Meta commit'ten sonra HEAD'de kaynak yollarında değişiklikler."""
    return _satirlar(_git(
        kok, "diff", "--name-only", commit, "HEAD", "--", *kaynak).stdout)


def _paket_commit_ilerde_mi(kok: Path, meta_commit: str, gomulu: str) -> bool:
    """Gömülü commit gerçek bir commit mi ve meta commit'in torunu mu?"""
    varlik = _git(kok, "rev-parse", "--verify", "--quiet",
                  f"{gomulu}^{{commit}}")
    if varlik.returncode != 0 or varlik.stdout.strip() == meta_commit:
        return False
    return _git(kok, "merge-base", "--is-ancestor",
                meta_commit, gomulu).returncode == 0


def _surum_oku(kok: Path) -> str | None:
    try:
        metin = (kok / SURUM_DOSYASI).read_text(encoding="utf-8")
    except OSError:
        return None
    eslesme = _SURUM_DESEN.search(metin)
    return eslesme.group(1) if eslesme else None


def _son_kaynak_zamani(kok: Path, kaynak: list[str]) -> int:
    r = _git(kok, "log", "-1", "--format=%ct", "HEAD", "--", *kaynak)
    return int(r.stdout.strip() or "0")


def _surum_hatalari(kok: Path,
                    meta: dict[str, tuple[str, list[str]]]) -> list[str]:
    """Sürüm kipi: dist paket adları ve dosya yaşları güncel sürümle uyumlu mu?"""
    surum = _surum_oku(kok)
    if surum is None:
        return [f"sürüm denetimi: {SURUM_DOSYASI} içinde APP_VERSION bulunamadı"]
    dist = kok / "dist"
    beklenen = dist / f"pdf-chat-{surum}-x86_64.AppImage"
    if not beklenen.exists():
        return [f"appimage: güncel sürüm paketi yok ({beklenen.name})"]
    hatalar: list[str] = []
    eski = sorted(p.name for p in dist.glob(VARSAYILAN_APPIMAGE_KALIBI)
                  if p != beklenen)
    if eski:
        hatalar.append("appimage: dist'te eski sürüm paketi var: "
                       + ", ".join(eski))
    sha = beklenen.with_name(beklenen.name + ".sha256")
    if not sha.exists():
        hatalar.append(f"appimage: sha256 dosyası yok ({sha.name})")
    paket_dosyalari = (("appimage", [beklenen, sha]),
                       ("exe", [kok / VARSAYILAN_EXE / "pdf-chat.exe"]))
    for ad, dosyalar in paket_dosyalari:
        son = _son_kaynak_zamani(kok, meta[ad][1])
        for yol in dosyalar:
            if not yol.exists() or not son:
                continue
            mtime = yol.stat().st_mtime
            if mtime < son:
                hatalar.append(
                    f"{ad}: {yol.name} kaynak commit'inden eski "
                    f"({time.strftime('%Y-%m-%d %H:%M', time.localtime(mtime))} < "
                    f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(son))}); "
                    "yeniden derleyin")
    return hatalar


def _beklenen_dosya_hatalari(kok: Path) -> list[str]:
    """Release kipi: dist/'te tanınmayan dosya varsa hata."""
    dist = kok / "dist"
    if not dist.is_dir():
        return []
    if dist.is_symlink():
        return [f"dist: dizin sembol bağlantısı ({dist.name})"]
    tanin = taninan_dist_dosyalari(kok)
    fark = sorted(str(yol.relative_to(dist)) for yol in dist.rglob("*")
                 if yol.is_file() and not yol.name.startswith(".")
                 and str(yol.relative_to(dist)) not in tanin)
    if fark:
        return ["dist: bilinmeyen dosya var: " + ", ".join(fark[:8])
                + (" …" if len(fark) > 8 else "")
                + "; istenen paketler dışındaysa silin"]
    return []


def _paket_durumu(kok: Path, ad: str, commit: str,
                  paket: Path | None) -> tuple[list[str], list[str]]:
    """Tek paket için (hatalar, uyarilar): yok, damga yok, uyumlu veya drift."""
    if paket is None or not paket.exists():
        return [f"{ad}: meta bekliyor ama dist'te paket yok "
                f"({_paket_beklenen_ad(ad)})"], []
    gomulu = (appimage_gomulu_commit(paket) if ad == "appimage"
              else exe_gomulu_commit(paket))
    if gomulu is None:
        return [f"{ad}: pakette BUILD-COMMIT yok veya geçersiz"], []
    if gomulu.startswith(commit):
        return [], []
    if _paket_commit_ilerde_mi(kok, commit, gomulu):
        return [], [
            f"{ad}: paketteki gömülü commit {gomulu} meta commit "
            f"{commit}'in ilerisinde; python3 scripts/derleme_meta_guncelle.py "
            "ile meta commit'ini güncelleyin"]
    return [f"{ad}: meta commit {commit} ile paketteki gömülü "
            f"commit {gomulu} uyuşmuyor"], []


def denetle(kok: Path, meta_yolu: Path | None = None,
            surum: bool = False) -> tuple[list[str], list[str]]:
    """(hatalar, uyarilar) döndürür."""
    kok = Path(kok)
    meta_yolu = meta_yolu or (kok / VARSAYILAN_META)
    try:
        meta = meta_oku(meta_yolu)
    except ValueError as hata:
        return [str(hata)], []
    hatalar: list[str] = []
    uyarilar: list[str] = []
    head = _git(kok, "rev-parse", "--verify", "--quiet", "HEAD")
    if head.returncode != 0:
        return [f"git HEAD yok ({kok})"], []
    head_kisa = head.stdout.strip()
    for ad, (commit, kaynak) in meta.items():
        varlik = _git(kok, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
        if varlik.returncode != 0:
            hatalar.append(f"{ad}: meta commit bulunamadı: {commit}")
            continue
        ata = _git(kok, "merge-base", "--is-ancestor", commit, "HEAD")
        if ata.returncode != 0:
            hatalar.append(
                f"{ad}: meta commit {commit} HEAD ({head_kisa}) içinde değil")
            continue
        degisen = _kaynak_diff(kok, commit, kaynak)
        if degisen:
            uyarilar.append(
                f"{ad}: meta commit {commit} HEAD'in gerisinde; "
                f"{commit} sonrası kaynak commit'i var: "
                + ", ".join(degisen[:8])
                + (" …" if len(degisen) > 8 else ""))
        yollar = _kaynak_durumu(kok, kaynak)
        if yollar:
            hatalar.append(
                f"{ad}: çalışma ağacında kaydedilmemiş kaynak değişikliği var: "
                + ", ".join(yollar[:8])
                + (" …" if len(yollar) > 8 else ""))
    for ad in ARTEFAKTLAR:
        commit = meta[ad][0]
        paket_hatalari, paket_uyarilari = _paket_durumu(
            kok, ad, commit, _paket_yolu(kok, ad))
        hatalar.extend(paket_hatalari)
        uyarilar.extend(paket_uyarilari)
    if surum:
        hatalar.extend(_surum_hatalari(kok, meta))
        hatalar.extend(_beklenen_dosya_hatalari(kok))
    return hatalar, uyarilar


def kontrol(kok: Path, meta_yolu: Path | None = None) -> list[str]:
    """Sert tazelik hatalarının listesi; boşsa meta commit'leri geçerli."""
    return denetle(kok, meta_yolu)[0]


def _meta_durumu(kok: Path, commit: str,
                 kaynak: list[str]) -> tuple[str, list[str]]:
    """Rapor için (meta durum metni, kaynak diff); denetle() ile aynı kurallar."""
    varlik = _git(kok, "rev-parse", "--verify", "--quiet",
                  f"{commit}^{{commit}}")
    if varlik.returncode != 0:
        return f"sert hata — meta commit bulunamadı: {commit}", []
    ata = _git(kok, "merge-base", "--is-ancestor", commit, "HEAD")
    if ata.returncode != 0:
        return f"sert hata — meta commit {commit} HEAD'in atası değil", []
    diff = _kaynak_diff(kok, commit, kaynak)
    if diff:
        return (f"UYARI — meta commit {commit} HEAD'in gerisinde "
                f"({len(diff)} kaynak dosyası değişmiş)"), diff
    return "güncel", []


def rapor(kok: Path, meta_yolu: Path | None = None) -> str:
    """Artefakt bazlı rapor metni; her artefakt için paket, commit, diff, durum."""
    kok = Path(kok)
    meta_yolu = meta_yolu or (kok / VARSAYILAN_META)
    try:
        meta = meta_oku(meta_yolu)
    except ValueError as hata:
        return f"{hata}\n"
    satirlar: list[str] = []
    for ad in ARTEFAKTLAR:
        commit, kaynak = meta[ad]
        paket = _paket_yolu(kok, ad)
        gomulu = None
        if paket and paket.exists():
            gomulu = (appimage_gomulu_commit(paket) if ad == "appimage"
                      else exe_gomulu_commit(paket))
        paket_yolu = str(paket) if paket and paket.exists() else "(yok)"
        satirlar.append(f"\n[{ad}]")
        satirlar.append(f"  paket: {paket_yolu}")
        satirlar.append(f"  gömülü commit: {gomulu or '( yok )'}")
        satirlar.append(f"  meta commit: {commit}")
        durum, diff = _meta_durumu(kok, commit, kaynak)
        satirlar.append(f"  meta durum: {durum}")
        if diff:
            satirlar.append(
                "  kaynak diff (meta commit'ten sonra): "
                + ", ".join(diff[:8])
                + (" …" if len(diff) > 8 else ""))
        else:
            satirlar.append("  kaynak diff: yok")
        durumsal = _kaynak_durumu(kok, kaynak)
        if durumsal:
            satirlar.append(
                "  çalışma ağacı: kirli ("
                + ", ".join(durumsal[:8])
                + (" …" if len(durumsal) > 8 else "")
                + ")")
        else:
            satirlar.append("  çalışma ağacı: temiz")
    return "\n".join(satirlar) + "\n"


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--meta", type=Path, default=None)
    cikti = ayar.add_mutually_exclusive_group()
    cikti.add_argument("--report", action="store_true",
                       help="her artefakt için paket yolu, gömülü commit, "
                       "meta commit, kaynak diff ve temiz/kirli durum yazdır")
    cikti.add_argument("--json", action="store_true",
                       help="denetim sonucunu JSON olarak yazdır")
    ayar.add_argument("--strict", action="store_true",
                      help="drift uyarılarını sert hata say (exit 1)")
    ayar.add_argument("--surum-denetimi", action="store_true",
                      help="dist paket adlarını ve dosya yaşlarını güncel "
                      "sürümle denetle")
    secenek = ayar.parse_args(argv)
    meta_yolu = secenek.meta or (secenek.repo / VARSAYILAN_META)
    if secenek.report:
        print(rapor(secenek.repo, meta_yolu), end="")
        return 0
    hatalar, uyarilar = denetle(secenek.repo, meta_yolu,
                               surum=secenek.surum_denetimi)
    if secenek.json:
        durum = "error" if hatalar else "warning" if uyarilar else "ok"
        print(json.dumps({"status": durum, "strict": secenek.strict,
                          "errors": hatalar, "warnings": uyarilar},
                         ensure_ascii=False, indent=2))
        return 1 if hatalar or (uyarilar and secenek.strict) else 0
    if hatalar:
        for hata in hatalar:
            print(f"HATA: {hata}", file=sys.stderr)
        print("Artefakt tazeliği KIRMIZI: meta commit bulunamadı, HEAD'in atası "
              "değil veya kaynak/paket uyumsuz. AppImage/EXE'yi yeniden derleyin "
              "veya dogrulama/derleme-meta.toml commit'ini güncelleyin.",
              file=sys.stderr)
        return 1
    if uyarilar:
        for uyari in uyarilar:
            print(f"UYARI: {uyari}", file=sys.stderr)
        baslik = ("KIRMIZI (--strict): drift uyarıları var" if secenek.strict
                  else "UYARI: meta commit HEAD'in gerisinde")
        print(
            f"Artefakt tazeliği {baslik}. AppImage/EXE'yi yeniden derleyin "
            "veya python3 scripts/derleme_meta_guncelle.py ile "
            "dogrulama/derleme-meta.toml commit'ini güncelleyin.",
            file=sys.stderr,
        )
        return 1 if secenek.strict else 0
    meta = meta_oku(meta_yolu)
    ozet = ", ".join(f"{ad}={commit}" for ad, (commit, _) in meta.items())
    print(f"Artefakt tazeliği OK: {ozet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
