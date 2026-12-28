#!/usr/bin/env python3
"""GitHub Release asset'lerini yeniden denemeli ve doğrulamalı yükler.

Her dosya için yükleme öncesi SHA-256 hesaplanır; uzaktaki asset aynı boyut
ve özetle zaten yüklüyse atlanır. Yükleme HTTP 408/5xx veya ağ hatasıyla
kesilirse sınırlı geri çekilmeyle yeniden denenir; her denemeden sonra
asset'in boyutu ve SHA-256 özeti GitHub API'den doğrulanır.

Kullanım:
    GH_TOKEN=... python3 scripts/release_yukle.py v3.17.0 \
        release-dosyalari/pdf-chat-3.17.0-x86_64.AppImage \
        release-dosyalari/pdf-chat-3.17.0-x86_64.AppImage.sha256
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"


def _sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as fh:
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
        capture_output=True, text=True)
    url = r.stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", url)
    if r.returncode != 0 or not m:
        raise SystemExit(f"HATA: origin GitHub adresi değil: {url!r}")
    return f"{m.group(1)}/{m.group(2)}"


def _api(yol: str, token: str, yontem: str = "GET", veri: dict | None = None):
    istek = urllib.request.Request(
        API + yol,
        data=json.dumps(veri).encode() if veri is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "pdf-chat-release-yukle",
        },
        method=yontem,
    )
    try:
        with urllib.request.urlopen(istek, timeout=120) as yanit:
            govde = yanit.read()
            return json.loads(govde) if govde else None
    except urllib.error.HTTPError as e:
        if e.code == 404 and yontem == "GET":
            return None
        raise RuntimeError(
            f"GitHub API {e.code}: "
            f"{e.read().decode(errors='replace')[:300]}") from None


def _release_al(repo: str, token: str, etiket: str) -> dict | None:
    release = _api(
        f"/repos/{repo}/releases/tags/{urllib.parse.quote(etiket)}", token)
    if release is not None:
        return release
    for aday in _api(f"/repos/{repo}/releases?per_page=100", token) or []:
        if aday.get("tag_name") == etiket:
            return aday
    return None


def _assetler(repo: str, token: str, release_id: int) -> dict[str, dict]:
    mevcut = _api(
        f"/repos/{repo}/releases/{release_id}/assets?per_page=100", token) or []
    return {a["name"]: a for a in mevcut}


def _asset_uyumlu(asset: dict | None, dosya: Path, ozet: str) -> bool:
    if not asset or asset.get("state") != "uploaded":
        return False
    if asset.get("size") != dosya.stat().st_size:
        return False
    uzak_ozet = asset.get("digest")
    return not uzak_ozet or uzak_ozet == f"sha256:{ozet}"


def _tek_asset_yukle(repo: str, token: str, release_id: int, dosya: Path) -> None:
    url = (f"{UPLOADS}/repos/{repo}/releases/{release_id}/assets"
           f"?name={urllib.parse.quote(dosya.name)}")
    parca = urllib.parse.urlparse(url)
    zaman_asimi = int(os.environ.get("PDFCHAT_UPLOAD_TIMEOUT", "7200"))
    baglanti = http.client.HTTPSConnection(parca.netloc, timeout=zaman_asimi)
    boyut = dosya.stat().st_size
    try:
        with dosya.open("rb") as fh:
            baglanti.putrequest(
                "POST", f"{parca.path}?{parca.query}")
            baglanti.putheader("Authorization", f"Bearer {token}")
            baglanti.putheader("Content-Type", "application/octet-stream")
            baglanti.putheader("Content-Length", str(boyut))
            baglanti.putheader("User-Agent", "pdf-chat-release-yukle")
            baglanti.endheaders()
            gonderilen = 0
            sonraki_rapor = 64 * 1024 * 1024
            for blok in iter(lambda: fh.read(1024 * 1024), b""):
                baglanti.send(blok)
                gonderilen += len(blok)
                if gonderilen >= sonraki_rapor:
                    print(f"  {dosya.name}: {gonderilen // (1024 * 1024)} MiB / "
                          f"{boyut // (1024 * 1024)} MiB", flush=True)
                    sonraki_rapor = gonderilen + 64 * 1024 * 1024
            yanit = baglanti.getresponse()
            govde = yanit.read()
            durum = yanit.status
    finally:
        baglanti.close()
    if durum not in (200, 201):
        raise RuntimeError(
            f"HTTP {durum}: {govde.decode(errors='replace')[:300]}")


def assetleri_yukle(
    repo: str,
    token: str,
    etiket: str,
    dosyalar: list[Path],
    *,
    deneme_sayisi: int | None = None,
) -> None:
    if deneme_sayisi is None:
        deneme_sayisi = max(
            1, int(os.environ.get("PDFCHAT_UPLOAD_DENEME", "4")))
    release = _release_al(repo, token, etiket)
    if release is None:
        raise SystemExit(f"HATA: release bulunamadı: {etiket}")
    release_id = release["id"]
    for dosya in dosyalar:
        if not dosya.is_file():
            raise SystemExit(f"HATA: dosya yok: {dosya}")
        ozet = _sha256(dosya)
        for deneme in range(1, deneme_sayisi + 1):
            mevcut = _assetler(repo, token, release_id).get(dosya.name)
            if _asset_uyumlu(mevcut, dosya, ozet):
                print(f"  zaten güncel: {dosya.name} "
                      f"({dosya.stat().st_size} bayt)", flush=True)
                break
            if mevcut:
                _api(
                    f"/repos/{repo}/releases/assets/{mevcut['id']}",
                    token, "DELETE")
            try:
                print(f"  yükleniyor: {dosya.name} "
                      f"({dosya.stat().st_size} bayt, "
                      f"deneme {deneme}/{deneme_sayisi})", flush=True)
                _tek_asset_yukle(repo, token, release_id, dosya)
                uzak = _assetler(repo, token, release_id).get(dosya.name)
                if not _asset_uyumlu(uzak, dosya, ozet):
                    raise RuntimeError(
                        "yükleme sonrası boyut/özet doğrulanamadı")
                print(f"  yüklendi ve doğrulandı: {dosya.name}", flush=True)
                break
            except (OSError, http.client.HTTPException, TimeoutError,
                    urllib.error.URLError, RuntimeError) as exc:
                print(f"UYARI: {dosya.name} yüklemesi başarısız "
                      f"({deneme}/{deneme_sayisi}): {exc}",
                      file=sys.stderr, flush=True)
                if deneme == deneme_sayisi:
                    raise SystemExit(
                        f"HATA: {dosya.name} yüklenemedi.") from None
                bekle = min(60, 5 * (2 ** (deneme - 1)))
                print(f"  {bekle} sn sonra yeniden denenecek.", flush=True)
                time.sleep(bekle)


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("etiket", help="Sürüm etiketi (ör. v3.17.0)")
    ayar.add_argument("dosyalar", nargs="+", type=Path)
    ayar.add_argument("--repo", default=None, help="owner/repo (varsayılan: origin)")
    secenek = ayar.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if not token:
        print("HATA: GITHUB_TOKEN veya GH_TOKEN gerekli.", file=sys.stderr)
        return 1
    try:
        assetleri_yukle(
            secenek.repo or _repo_slug(), token, secenek.etiket,
            secenek.dosyalar)
    except RuntimeError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
