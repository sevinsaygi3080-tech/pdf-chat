#!/usr/bin/env python3
"""Yerel sürüm yayını: etiketi doğrular, AppImage ve Windows EXE paketlerini
gerekirse derler, GitHub Release'ini API üzerinden oluşturur ve yükler.

GitHub Actions kotası/kesintisi durumunda sürümü yayınlamanın yedek yoludur.
Gereken: token (GITHUB_TOKEN veya GH_TOKEN, Contents: write) ve Docker;
Windows EXE için konakta Python/pip/uv ve Wine derleme imajı gerekir.

Kullanım:
    GITHUB_TOKEN=... python3 scripts/yerel_release.py [vX.Y.Z] [--dry-run]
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
import zipfile
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
if str(KOK / "scripts") not in sys.path:
    sys.path.insert(0, str(KOK / "scripts"))
API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
_APP_SURUM = re.compile(r'^APP_VERSION\s*=\s*"([^"]+)"', re.M)


def _app_surumu() -> str:
    m = _APP_SURUM.search((KOK / "src" / "pdfchat_version.py").read_text(encoding="utf-8"))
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


def _zip_klasoru(klasor: Path, hedef: Path) -> None:
    with zipfile.ZipFile(hedef, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for dosya in sorted(klasor.rglob("*")):
            if dosya.is_file():
                zf.write(dosya, dosya.relative_to(klasor).as_posix())


def _appimage_derle(surum: str, ortam: dict[str, str], appimage: Path) -> None:
    print(f"AppImage derleniyor: {appimage.name}")
    subprocess.run(
        [shutil.which("bash") or "bash",
         str(KOK / "pdf-chat.sh"), "--appimage"],
        cwd=KOK, env=ortam, check=True)
    if not appimage.exists():
        raise SystemExit("HATA: AppImage üretilemedi.")


def _exe_zip_dogrula(zip_yolu: Path) -> None:
    gerekli = ("_internal/LICENSE", "_internal/THIRD_PARTY_NOTICES.md")
    with zipfile.ZipFile(zip_yolu) as zf:
        adlar = set(zf.namelist())
        eksik = [ad for ad in gerekli if ad not in adlar]
        if eksik:
            raise SystemExit("HATA: EXE zip dosyasında lisans bildirimi yok: "
                             + ", ".join(eksik))
        for ad, kaynak in (
            ("_internal/LICENSE", "LICENSE"),
            ("_internal/THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
        ):
            if zf.read(ad) != (KOK / kaynak).read_bytes():
                raise SystemExit(f"HATA: EXE zip dosyasındaki {ad} kaynakla eşleşmiyor")


def _artefakt_dogrula(appimage: Path, exe_zip: Path) -> None:
    import appimage_denetle  # doğrulama yolunda; dry-run bu bağımlılığı gerektirmez
    try:
        appimage_denetle.appimage_denetle(appimage)
    except appimage_denetle.DenetimHatasi as exc:
        raise SystemExit(f"HATA: {exc}") from None
    _exe_zip_dogrula(exe_zip)


def _exe_paketi_hazirla(surum: str, ortam: dict[str, str]) -> Path:
    exe_dir = KOK / "dist" / "pdfchat_exe"
    zip_yolu = KOK / "dist" / f"pdf-chat-{surum}-windows-x86_64.zip"
    if not zip_yolu.exists():
        if not (exe_dir / "pdf-chat.exe").is_file():
            if not (KOK / "build" / "py-site").is_dir():
                print("EXE site-packages hazırlanıyor...")
                subprocess.run(
                    [shutil.which("bash") or "bash",
                     str(KOK / "scripts" / "exe_site_hazirla.sh")],
                    cwd=KOK, check=True)
            print(f"Windows EXE derleniyor: {surum}")
            subprocess.run(
                [shutil.which("bash") or "bash",
                 str(KOK / "pdf-chat.sh"), "--exe"],
                cwd=KOK, env=dict(ortam, PDFCHAT_META_GUNCELLE="0"), check=True)
        if not (exe_dir / "pdf-chat.exe").is_file():
            raise SystemExit("HATA: Windows EXE üretilemedi.")
        _zip_klasoru(exe_dir, zip_yolu)
    return zip_yolu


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


def _diger_assetler(repo: str, token: str, release_id: int) -> dict[str, dict]:
    mevcut = _api(f"/repos/{repo}/releases/{release_id}/assets?per_page=100", token) or []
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
    baglanti = http.client.HTTPSConnection(parca.netloc, timeout=7200)
    boyut = dosya.stat().st_size
    with open(dosya, "rb") as f:
        try:
            baglanti.putrequest("POST", f"{parca.path}?{parca.query}")
            baglanti.putheader("Authorization", f"Bearer {token}")
            baglanti.putheader("Content-Type", "application/octet-stream")
            baglanti.putheader("Content-Length", str(boyut))
            baglanti.putheader("User-Agent", "pdf-chat-yerel-release")
            baglanti.endheaders()
            gonderilen = 0
            sonraki_rapor = 64 * 1024 * 1024
            for blok in iter(lambda: f.read(1024 * 1024), b""):
                baglanti.send(blok)
                gonderilen += len(blok)
                if gonderilen >= sonraki_rapor:
                    print(f"  {dosya.name}: {gonderilen // (1024 * 1024)} MiB / "
                          f"{boyut // (1024 * 1024)} MiB", flush=True)
                    sonraki_rapor = gonderilen + 64 * 1024 * 1024
            yanit = baglanti.getresponse()
            govde = yanit.read()
        finally:
            baglanti.close()
    if yanit.status not in (200, 201):
        raise RuntimeError(str(yanit.status) + ": "
                           + govde.decode(errors="replace")[:300])


def _assetleri_yukle(repo: str, token: str, release_id: int, dosyalar: list[Path]) -> None:
    for dosya in dosyalar:
        ozet = _sha256(dosya)
        for deneme in range(1, 4):
            mevcut = _diger_assetler(repo, token, release_id)
            eski = mevcut.get(dosya.name)
            if _asset_uyumlu(eski, dosya, ozet):
                print(f"  zaten güncel: {dosya.name} ({dosya.stat().st_size} bayt)")
                break
            if eski:
                _api(f"/repos/{repo}/releases/assets/{eski['id']}", token, "DELETE")
            try:
                print(f"  yükleniyor: {dosya.name} ({dosya.stat().st_size} bayt, "
                      f"deneme {deneme}/3)", flush=True)
                _tek_asset_yukle(repo, token, release_id, dosya)
                if not _asset_uyumlu(
                        _diger_assetler(repo, token, release_id).get(dosya.name),
                        dosya, ozet):
                    raise RuntimeError("yükleme sonrası boyut/özet doğrulanamadı")
                print(f"  yüklendi ve doğrulandı: {dosya.name}", flush=True)
                break
            except (OSError, http.client.HTTPException, TimeoutError,
                    urllib.error.URLError, RuntimeError) as exc:
                print(f"UYARI: {dosya.name} yüklemesi başarısız "
                      f"({deneme}/3): {exc}", file=sys.stderr, flush=True)
                if deneme == 3:
                    raise SystemExit(f"HATA: {dosya.name} yüklenemedi.") from None
                time.sleep(5 * deneme)


def _release_dogrula(repo: str, token: str, etiket: str, dosyalar: list[Path]) -> None:
    import release_dogrula as paylasilan  # scripts dizini sys.path'te
    release = _release_al(repo, token, etiket) or {}
    mevcut = _diger_assetler(repo, token, release.get("id", 0))
    for dosya in dosyalar:
        asset = mevcut.get(dosya.name)
        if not _asset_uyumlu(asset, dosya, _sha256(dosya)):
            raise SystemExit(f"HATA: release doğrulaması başarısız: {dosya.name}")
        paylasilan._indirme_erisilebilir(asset, token)
    for dosya in dosyalar:
        if re.fullmatch(r"pdf-chat-.+-x86_64\.AppImage", dosya.name):
            paylasilan._appimage_smoke(dosya)
    print("Release doğrulandı (indirme + AppImage smoke): "
          + ", ".join(d.name for d in dosyalar))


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

    exe_zip = KOK / "dist" / f"pdf-chat-{surum}-windows-x86_64.zip"
    exe_sha = exe_zip.with_name(exe_zip.name + ".sha256")

    if a.dry_run:
        print(f"dry-run: etiket={etiket} sürüm={surum}")
        print(f"dry-run: paket={appimage} (var mı: {appimage.exists()})")
        print(f"dry-run: exe={exe_zip} (var mı: {exe_zip.exists()})")
        return 0

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if not token:
        print("HATA: GITHUB_TOKEN veya GH_TOKEN gerekli.", file=sys.stderr)
        return 1
    repo = _repo_slug()

    ortam = dict(os.environ, APP_VERSION=surum)
    gorevler = []
    with ThreadPoolExecutor(max_workers=2) as havuz:
        if not appimage.exists():
            gorevler.append(havuz.submit(_appimage_derle, surum, ortam, appimage))
        if not exe_zip.exists():
            gorevler.append(havuz.submit(_exe_paketi_hazirla, surum, ortam))
        for gorev in gorevler:
            gorev.result()
    _artefakt_dogrula(appimage, exe_zip)
    sha.write_text(f"{_sha256(appimage)}  {appimage.name}\n", encoding="utf-8")
    exe_sha.write_text(f"{_sha256(exe_zip)}  {exe_zip.name}\n", encoding="utf-8")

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
    dosyalar = [appimage, sha, exe_zip, exe_sha]
    _assetleri_yukle(repo, token, release["id"], dosyalar)
    _release_dogrula(repo, token, etiket, dosyalar)
    print("Tamamlandı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
