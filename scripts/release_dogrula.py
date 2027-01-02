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
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

API = "https://api.github.com"
KOK = Path(__file__).resolve().parents[1]
_ZIP_LISANS_SINIRI = 2_000_000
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


def _indirme_erisilebilir(asset: dict, token: str) -> None:
    """Yayımlanan asset'in gerçek indirme bağlantısını 1 baytlık aralıkla dener."""
    url = asset.get("url") or asset.get("browser_download_url")
    if not url:
        raise DogrulamaHatasi(f"asset indirme adresi yok: {asset.get('name')}")
    istek = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/octet-stream",
            "Range": "bytes=0-0",
            "User-Agent": "pdf-chat-release-dogrula",
        },
    )
    try:
        with urllib.request.urlopen(istek, timeout=60) as yanit:
            durum = getattr(yanit, "status", 200)
            yanit.read(1)
        if durum not in (200, 206):
            raise DogrulamaHatasi(
                f"asset indirilemedi: {asset.get('name')} (HTTP {durum})")
    except urllib.error.HTTPError as e:
        raise DogrulamaHatasi(
            f"asset indirilemedi: {asset.get('name')} (HTTP {e.code})") from None
    except urllib.error.URLError as e:
        raise DogrulamaHatasi(
            f"asset indirme bağlantısına erişilemedi: "
            f"{asset.get('name')}: {e}") from None


def _lisanslari_dogrula(kok: Path, dosyalar: dict[str, str]) -> None:
    kok = kok.resolve()
    for ic_yol, kaynak in dosyalar.items():
        yol = kok / ic_yol
        if yol.is_symlink():
            raise DogrulamaHatasi(
                f"artefakt lisansı sembolik bağlantı: {ic_yol}")
        try:
            cozulmus = yol.resolve(strict=True)
        except OSError:
            raise DogrulamaHatasi(
                f"artefaktta lisans dosyası yok: {ic_yol}") from None
        if not cozulmus.is_relative_to(kok):
            raise DogrulamaHatasi(
                f"artefakt lisansı kök dışında: {ic_yol}")
        if not cozulmus.is_file():
            raise DogrulamaHatasi(f"artefaktta lisans dosyası yok: {ic_yol}")
        if cozulmus.read_bytes() != (KOK / kaynak).read_bytes():
            raise DogrulamaHatasi(
                f"artefakt lisansı kaynak {kaynak} ile eşleşmiyor")


def _exe_zip_lisans_dogrula(zip_yolu: Path) -> None:
    try:
        with zipfile.ZipFile(zip_yolu) as zf:
            for ic_yol, kaynak in (
                ("_internal/LICENSE", "LICENSE"),
                ("_internal/THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
            ):
                try:
                    bilgi = zf.getinfo(ic_yol)
                except KeyError:
                    raise DogrulamaHatasi(
                        f"Windows EXE zip lisans bildirimi yok: {ic_yol}") from None
                if bilgi.file_size > _ZIP_LISANS_SINIRI:
                    raise DogrulamaHatasi(
                        f"Windows EXE zip lisans dosyası çok büyük: {ic_yol}")
                if zf.read(ic_yol) != (KOK / kaynak).read_bytes():
                    raise DogrulamaHatasi(
                        f"Windows EXE zip lisansı kaynak {kaynak} ile eşleşmiyor")
    except zipfile.BadZipFile as hata:
        raise DogrulamaHatasi(f"Windows EXE zip bozuk: {hata}") from None


def _appimage_smoke(appimage: Path) -> None:
    """İndirilen AppImage'i geçici veriyle açıp --self-test ve lisans kontrolü yapar."""
    appimage = Path(appimage).resolve()
    if not os.access(appimage, os.X_OK):
        appimage.chmod(appimage.stat().st_mode | 0o111)
    with tempfile.TemporaryDirectory(prefix="pdfchat-release-smoke-") as tmp:
        kok = Path(tmp)
        env = {
            "PATH": os.environ.get(
                "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "TZ": os.environ.get("TZ", "UTC"),
            "APPIMAGE_EXTRACT_AND_RUN": "1",
            "TMPDIR": tmp,
            "HOME": str(kok / "home"),
            "XDG_CONFIG_HOME": str(kok / "home" / ".config"),
            "XDG_DATA_HOME": str(kok / "home" / ".local" / "share"),
            "PDFCHAT_DATA_DIR": str(kok / "user"),
            "PDFCHAT_SYSTEM_DIR": str(kok / "system"),
        }
        for ad in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR"):
            if os.environ.get(ad):
                env[ad] = os.environ[ad]
        for yol in (env["HOME"], env["XDG_CONFIG_HOME"],
                    env["XDG_DATA_HOME"], env["PDFCHAT_DATA_DIR"],
                    env["PDFCHAT_SYSTEM_DIR"]):
            Path(yol).mkdir(parents=True, exist_ok=True)
        try:
            sonuc = subprocess.run(
                [str(appimage), "--self-test"], env=env,  # nosemgrep
                capture_output=True, text=True, timeout=900)
        except (OSError, subprocess.TimeoutExpired) as hata:
            raise DogrulamaHatasi(
                f"AppImage smoke testi çalıştırılamadı: {hata}") from None
        if sonuc.returncode != 0:
            kuyruk = (sonuc.stdout + sonuc.stderr).strip().splitlines()[-5:]
            raise DogrulamaHatasi(
                "AppImage smoke testi başarısız "
                f"(çıkış {sonuc.returncode}): " + " | ".join(kuyruk))
        try:
            cikar = subprocess.run(
                [str(appimage), "--appimage-extract"], cwd=kok, env=env,  # nosemgrep
                capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as hata:
            raise DogrulamaHatasi(
                f"AppImage lisans kontrolü için açılamadı: {hata}") from None
        if cikar.returncode != 0:
            kuyruk = (cikar.stdout + cikar.stderr).strip().splitlines()[-5:]
            raise DogrulamaHatasi(
                "AppImage lisans kontrolü için açılamadı "
                f"(çıkış {cikar.returncode}): " + " | ".join(kuyruk))
        _lisanslari_dogrula(kok / "squashfs-root", {
            "usr/share/doc/pdf-chat/LICENSE": "LICENSE",
            "usr/share/doc/pdf-chat/THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md",
        })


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
            api_get=None, indirme_kontrol=None,
            appimage_smoke=None) -> list[str]:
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
        for aday in api_get(f"/repos/{repo}/releases?per_page=100") or []:
            if aday.get("tag_name") == etiket:
                release = aday
                break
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

    if indirme_kontrol is None and token:
        indirme_kontrol = lambda asset: _indirme_erisilebilir(asset, token)
    if indirme_kontrol is not None:
        for dosya in dosyalar:
            indirme_kontrol(uzak[dosya.name])
    appimage_adi = f"pdf-chat-{etiket.removeprefix('v')}-x86_64.AppImage"
    appimage = next((p for p in dosyalar if p.name == appimage_adi), None)
    if appimage is None:
        eski_appimage = [p.name for p in dosyalar
                         if re.fullmatch(r"pdf-chat-.+-x86_64\.AppImage", p.name)]
        if eski_appimage:
            raise DogrulamaHatasi(
                "AppImage sürümü etiketle uyuşmuyor: "
                f"{', '.join(eski_appimage)} (beklenen: {appimage_adi})")
    else:
        (appimage_smoke or _appimage_smoke)(appimage)
        print(f"AppImage smoke testi geçti: {appimage.name}")

    exe_adi = f"pdf-chat-{etiket.removeprefix('v')}-windows-x86_64.zip"
    exe_zip = next((p for p in dosyalar if p.name == exe_adi), None)
    if exe_zip is None:
        eski_exec = [p.name for p in dosyalar
                     if re.fullmatch(r"pdf-chat-.+-windows-x86_64\.zip", p.name)]
        if eski_exec:
            raise DogrulamaHatasi(
                "Windows EXE sürümü etiketle uyuşmuyor: "
                f"{', '.join(eski_exec)} (beklenen: {exe_adi})")
        raise DogrulamaHatasi(f"Windows EXE zip eksik: {exe_adi}")
    _exe_zip_lisans_dogrula(exe_zip)
    print(f"Windows EXE lisans kontrolleri geçti: {exe_zip.name}")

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
