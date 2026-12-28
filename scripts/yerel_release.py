#!/usr/bin/env python3
"""Yerel sürüm yayını: etiketi doğrular, AppImage'i gerekirse derler,
GitHub Release'ini API üzerinden oluşturur ve paketleri yükler.

GitHub Actions kotası/kesintisi durumunda sürümü yayınlamanın yedek yoludur.
Gereken: token (GITHUB_TOKEN veya GH_TOKEN, Contents: write) ve Docker.

Kullanım:
    GITHUB_TOKEN=... python3 scripts/yerel_release.py [v3.15.0] [--dry-run]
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
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
_APP_SURUM = re.compile(r'^APP_VERSION\s*=\s*"([^"]+)"', re.M)


def _app_surumu() -> str:
    m = _APP_SURUM.search((KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("HATA: APP_VERSION okunamadı.")
    return m.group(1)


def _repo_slug() -> str:
    r = subprocess.run([shutil.which("git") or "git", "-C", str(KOK), "remote", "get-url", "origin"],
                       capture_output=True, text=True)
    url = r.stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", url)
    if r.returncode != 0 or not m:
        raise SystemExit(f"HATA: origin GitHub adresi değil: {url!r}")
    return f"{m.group(1)}/{m.group(2)}"


def _sha256(yol: Path) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(1024 * 1024), b""):
            h.update(parca)
    return h.hexdigest()


def _api(yol: str, token: str, yontem: str = "GET", veri: dict | None = None):
    istek = urllib.request.Request(
        API + yol,
        data=json.dumps(veri).encode() if veri is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "pdf-chat-yerel-release",
        },
        method=yontem,
    )
    try:
        with urllib.request.urlopen(istek, timeout=120) as yanit:
            govde = yanit.read()
            return json.loads(govde) if govde else None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise SystemExit(f"HATA: GitHub API {e.code}: {e.read().decode(errors='replace')[:300]}") from None


def _release_al(repo: str, token: str, etiket: str) -> dict | None:
    return _api(f"/repos/{repo}/releases/tags/{urllib.parse.quote(etiket)}", token)


def _assetleri_yukle(repo: str, token: str, release_id: int, dosyalar: list[Path]) -> None:
    mevcut = _api(f"/repos/{repo}/releases/{release_id}/assets?per_page=100", token) or []
    mevcut_adlar = {a["name"]: a["id"] for a in mevcut}
    for dosya in dosyalar:
        if dosya.name in mevcut_adlar:
            _api(f"/repos/{repo}/releases/assets/{mevcut_adlar[dosya.name]}", token, "DELETE")
        url = (f"{UPLOADS}/repos/{repo}/releases/{release_id}/assets"
               f"?name={urllib.parse.quote(dosya.name)}")
        parca = urllib.parse.urlparse(url)
        baglanti = http.client.HTTPSConnection(parca.netloc, timeout=7200)
        baglanti.putrequest("POST", f"{parca.path}?{parca.query}")
        baglanti.putheader("Authorization", f"Bearer {token}")
        baglanti.putheader("Content-Type", "application/octet-stream")
        baglanti.putheader("Content-Length", str(dosya.stat().st_size))
        baglanti.putheader("User-Agent", "pdf-chat-yerel-release")
        baglanti.endheaders()
        with open(dosya, "rb") as f:
            for blok in iter(lambda: f.read(1024 * 1024), b""):
                baglanti.send(blok)
        yanit = baglanti.getresponse()
        govde = yanit.read()
        baglanti.close()
        if yanit.status not in (200, 201):
            raise SystemExit(f"HATA: {dosya.name} yüklenemedi ({yanit.status}): "
                             f"{govde.decode(errors='replace')[:300]}")
        print(f"  yüklendi: {dosya.name} ({dosya.stat().st_size} bayt)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("etiket", nargs="?", help="Sürüm etiketi (varsayılan: v<APP_VERSION>)")
    ap.add_argument("--dry-run", action="store_true", help="Yalnız doğrula ve planı yaz")
    a = ap.parse_args(argv)

    etiket = a.etiket or f"v{_app_surumu()}"
    dogrula = subprocess.run(
        [sys.executable, str(KOK / "scripts" / "surum_etiketi_dogrula.py"), etiket],
        cwd=KOK, capture_output=True, text=True,
    )
    if dogrula.returncode != 0:
        print(dogrula.stderr.strip() or dogrula.stdout.strip(), file=sys.stderr)
        return 1
    surum = dogrula.stdout.strip()
    appimage = KOK / "dist" / f"pdf-chat-{surum}-x86_64.AppImage"
    sha = appimage.with_name(appimage.name + ".sha256")

    if a.dry_run:
        print(f"dry-run: etiket={etiket} sürüm={surum}")
        print(f"dry-run: paket={appimage} (var mı: {appimage.exists()})")
        return 0

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if not token:
        print("HATA: GITHUB_TOKEN veya GH_TOKEN gerekli.", file=sys.stderr)
        return 1
    repo = _repo_slug()

    if not appimage.exists():
        print(f"AppImage derleniyor: {appimage.name}")
        ortam = dict(os.environ, APP_VERSION=surum)
        subprocess.run([shutil.which("bash") or "bash", str(KOK / "pdf-chat.sh"), "--appimage"], cwd=KOK, env=ortam)
        if not appimage.exists():
            print("HATA: AppImage üretilemedi.", file=sys.stderr)
            return 1
    sha.write_text(f"{_sha256(appimage)}  {appimage.name}\n", encoding="utf-8")

    release = _release_al(repo, token, etiket)
    if release is None:
        print(f"Release oluşturuluyor: {etiket}")
        release = _api(f"/repos/{repo}/releases", token, "POST", {
            "tag_name": etiket,
            "name": f"PDF Chat {surum}",
            "generate_release_notes": True,
            "draft": False,
            "prerelease": False,
        })
    print(f"Release: {release['html_url']}")
    _assetleri_yukle(repo, token, release["id"], [appimage, sha])
    print("Tamamlandı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
