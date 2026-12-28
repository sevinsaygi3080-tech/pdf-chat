#!/usr/bin/env python3
"""Release sonrası API doğrulaması: durum, asset boyutu ve SHA-256.

Yerel release dosyalarını GitHub Release API'sindeki asset kayıtlarıyla
karşılaştırır. Eksik, yarım (state != uploaded), boyutu veya SHA-256 özeti
uyuşmayan asset varsa exit 1 döner.

Kullanım:
    GH_TOKEN=... python3 scripts/release_dogrula.py v3.15.0 \
        --dosya-dizini release-dosyalari [--taslak] [--repo owner/repo]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.github.com"
_OZET_SATIRI = re.compile(r"^([0-9a-f]{64})  (.+)$")


class DogrulamaHatasi(Exception):
    """Release doğrulamasında kullanıcıya gösterilecek hata."""


def _sha256(dosya: Path) -> str:
    ozet = hashlib.sha256()
    with dosya.open("rb") as fh:
        for parca in iter(lambda: fh.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def _repo_slug(kok: Path | None = None) -> str:
    ortam = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if ortam:
        return ortam
    kok = kok or Path(__file__).resolve().parents[1]
    git = shutil.which("git") or "git"
    r = subprocess.run(
        [git, "-C", str(kok), "remote", "get-url", "origin"],
        capture_output=True, text=True,
    )
    url = r.stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", url)
    if r.returncode != 0 or not m:
        raise DogrulamaHatasi(f"origin GitHub adresi değil: {url!r}")
    return f"{m.group(1)}/{m.group(2)}"


def _api_getter(repo: str, token: str):
    def get(yol: str):
        istek = urllib.request.Request(
            API + yol,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "pdf-chat-release-dogrula",
            },
        )
        try:
            with urllib.request.urlopen(istek, timeout=120) as yanit:
                govde = yanit.read()
                return json.loads(govde) if govde else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise DogrulamaHatasi(
                f"GitHub API {e.code}: {e.read().decode(errors='replace')[:300]}"
            ) from None
        except urllib.error.URLError as e:
            raise DogrulamaHatasi(f"GitHub API erişilemedi: {e}") from None
    return get


def _yerel_ozetleri_dogrula(dosyalar: list[Path]) -> None:
    adlar = {p.name for p in dosyalar}
    for dosya in dosyalar:
        if not dosya.name.endswith(".sha256"):
            continue
        satir = dosya.read_text(encoding="utf-8").strip().splitlines()
        eslesme = _OZET_SATIRI.match(satir[0]) if satir else None
        if not eslesme:
            raise DogrulamaHatasi(f"yerel sha256 dosyası bozuk: {dosya.name}")
        beklenen_ozet, hedef_ad = eslesme.groups()
        if hedef_ad not in adlar:
            raise DogrulamaHatasi(
                f"{dosya.name} hedefi yerel dosyalarda yok: {hedef_ad}")
        gercek = _sha256(dosya.parent / hedef_ad)
        if beklenen_ozet != gercek:
            raise DogrulamaHatasi(
                f"yerel sha256 uyuşmuyor: {dosya.name} -> {hedef_ad}")


def dogrula(etiket: str, dosya_dizini: Path, *, repo: str | None = None,
            token: str | None = None, taslak: bool = False,
            api_get=None) -> list[str]:
    """Doğrular; hata varsa DogrulamaHatasi, yoksa asset adlarını döndürür."""
    dosya_dizini = Path(dosya_dizini)
    if not dosya_dizini.is_dir():
        raise DogrulamaHatasi(f"dosya dizini yok: {dosya_dizini}")
    dosyalar = sorted(p for p in dosya_dizini.iterdir()
                      if p.is_file() and not p.name.startswith("."))
    if not dosyalar:
        raise DogrulamaHatasi(f"doğrulanacak dosya yok: {dosya_dizini}")
    _yerel_ozetleri_dogrula(dosyalar)

    repo = repo or _repo_slug()
    if api_get is None:
        token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
        if not token:
            raise DogrulamaHatasi("GITHUB_TOKEN veya GH_TOKEN gerekli")
        api_get = _api_getter(repo, token)

    release = api_get(f"/repos/{repo}/releases/tags/{urllib.parse.quote(etiket)}")
    if release is None:
        raise DogrulamaHatasi(f"release bulunamadı: {etiket}")
    if release.get("tag_name") != etiket:
        raise DogrulamaHatasi(
            f"release etiketi uyuşmuyor: {release.get('tag_name')!r} != {etiket!r}")
    if bool(release.get("draft")) != taslak:
        durum = "taslak" if release.get("draft") else "yayımlanmış"
        raise DogrulamaHatasi(
            f"release durumu beklenenle uyuşmuyor: {durum} "
            f"({'taslak' if taslak else 'yayımlanmış'} beklendi)")

    uzak = {a.get("name"): a for a in release.get("assets", [])}
    dogrulanan: list[str] = []
    for dosya in dosyalar:
        asset = uzak.get(dosya.name)
        if asset is None:
            raise DogrulamaHatasi(f"asset eksik: {dosya.name}")
        if asset.get("state") != "uploaded":
            raise DogrulamaHatasi(
                f"asset yüklenmemiş: {dosya.name} (durum: {asset.get('state')})")
        yerel_boyut = dosya.stat().st_size
        if asset.get("size") != yerel_boyut:
            raise DogrulamaHatasi(
                f"asset boyutu uyuşmuyor: {dosya.name} "
                f"({asset.get('size')} != {yerel_boyut})")
        yerel_ozet = _sha256(dosya)
        uzak_ozet = asset.get("digest")
        if not uzak_ozet:
            raise DogrulamaHatasi(
                f"asset SHA-256 özeti API'de yok: {dosya.name}")
        if uzak_ozet != f"sha256:{yerel_ozet}":
            raise DogrulamaHatasi(
                f"asset SHA-256 uyuşmuyor: {dosya.name} "
                f"({uzak_ozet} != sha256:{yerel_ozet})")
        dogrulanan.append(dosya.name)

    print("Release doğrulandı: " + ", ".join(dogrulanan))
    return dogrulanan


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("etiket", help="Sürüm etiketi (ör. v3.15.0)")
    ayar.add_argument("--dosya-dizini", type=Path, default=Path("release-dosyalari"))
    ayar.add_argument("--repo", default=None, help="owner/repo (varsayılan: origin)")
    ayar.add_argument("--taslak", action="store_true",
                      help="release'in taslak olmasını bekle")
    secenek = ayar.parse_args(argv)
    try:
        dogrula(secenek.etiket, secenek.dosya_dizini, repo=secenek.repo,
                taslak=secenek.taslak)
    except DogrulamaHatasi as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
