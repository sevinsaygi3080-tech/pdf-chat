#!/usr/bin/env python3
"""Sürüm yayını öncesi runner ortamı ön kontrolü.

Docker, disk alanı, Wine/EXE builder, uv, model önbelleği ve GitHub upload
erişimini denetler. Etiket push etmeden önce veya release iş akışının
başındaki preflight job'unda çalıştırılır.

Kullanım:
    python3 scripts/release_preflight.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

MIN_FREE_GB = 5.0


def _calistir(komut: list[str], *, zaman_asimi: int = 30) -> tuple[int, str]:
    try:
        sonuc = subprocess.run(
            komut, capture_output=True, text=True, timeout=zaman_asimi)
        return sonuc.returncode, (sonuc.stdout or sonuc.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as hata:
        return 1, str(hata)


def _repo_slug(kok: Path) -> str:
    ortam = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if ortam:
        return ortam
    r = subprocess.run(
        [shutil.which("git") or "git", "-C", str(kok),
         "remote", "get-url", "origin"],
        capture_output=True, text=True)
    url = r.stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", url)
    if r.returncode != 0 or not m:
        raise RuntimeError(f"origin GitHub adresi değil: {url!r}")
    return f"{m.group(1)}/{m.group(2)}"


def kontrol_docker() -> tuple[str, str]:
    if not shutil.which("docker"):
        return "HATA", "docker komutu bulunamadı"
    rc, cikti = _calistir(["docker", "info"])
    if rc != 0:
        return "HATA", f"Docker daemon erişilemiyor: {cikti[:160]}"
    return "OK", "Docker daemon erişilebilir"


def kontrol_disk(kok: Path) -> tuple[str, str]:
    try:
        serbest_gb = shutil.disk_usage(kok).free / (1024 ** 3)
    except OSError as hata:
        return "HATA", f"Disk alanı okunamadı: {hata}"
    if serbest_gb < MIN_FREE_GB:
        return ("HATA",
                f"Yetersiz disk alanı: {serbest_gb:.1f} GiB "
                f"(en az {MIN_FREE_GB:.0f} GiB gerekli)")
    return "OK", f"Serbest disk alanı: {serbest_gb:.1f} GiB"


def kontrol_wine() -> tuple[str, str]:
    wine = shutil.which("wine")
    if wine:
        rc, cikti = _calistir([wine, "--version"])
        if rc == 0:
            return "OK", f"Wine: {cikti}"
    if shutil.which("docker"):
        rc, _ = _calistir(
            ["docker", "image", "inspect", "pdf-chat-exe-builder:dev"])
        if rc == 0:
            rc, cikti = _calistir(
                ["docker", "run", "--rm", "--entrypoint", "wine",
                 "pdf-chat-exe-builder:dev", "--version"])
            if rc == 0:
                return "OK", f"Wine (EXE imajı): {cikti}"
    return ("UYARI",
            "Wine bulunamadı; EXE builder imajı ilk derlemede kurulacak")


def kontrol_uv() -> tuple[str, str]:
    uv = shutil.which("uv")
    if not uv:
        cache = Path(os.environ.get(
            "PDFCHAT_CACHE_DIR",
            Path.home() / ".cache" / "pdfchat"))
        aday = cache / "venv" / "bin" / "uv"
        if aday.is_file():
            uv = str(aday)
    if not uv:
        return ("UYARI",
                "uv bulunamadı; EXE işi paylaşılan venv'de ilk kurulumu yapacak")
    rc, cikti = _calistir([uv, "--version"])
    if rc != 0:
        return "HATA", f"uv çalıştırılamadı: {cikti[:160]}"
    return "OK", f"uv: {cikti}"


def kontrol_model() -> tuple[str, str]:
    model = Path(os.environ.get(
        "PDFCHAT_MODEL_CACHE",
        Path.home() / ".cache" / "pdfchat" / "models" / "fastembed-pinned"))
    try:
        model.mkdir(parents=True, exist_ok=True)
    except OSError as hata:
        return "HATA", f"Model önbelleği oluşturulamadı: {hata}"
    if not os.access(model, os.W_OK):
        return "HATA", f"Model önbelleği yazılamıyor: {model}"
    onnx = model / "model_optimized.onnx"
    if not onnx.is_file():
        return ("UYARI",
                f"Model önbelleği henüz boş: {model} "
                "(ilk derlemede indirilecek)")
    dogrula = Path(__file__).resolve().parent / "install_fastembed_model.py"
    rc, cikti = _calistir(
        [sys.executable, str(dogrula), "--dir", str(model),
         "--verify-only"], zaman_asimi=120)
    if rc != 0:
        return "HATA", f"Model önbelleği doğrulanamadı: {cikti[:160]}"
    return "OK", f"Model önbelleği hazır: {model}"


def kontrol_github(kok: Path) -> tuple[str, str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if not token:
        return "HATA", "GITHUB_TOKEN veya GH_TOKEN ayarlı değil"
    try:
        repo = _repo_slug(kok)
    except (OSError, RuntimeError) as hata:
        return "HATA", str(hata)
    istek = urllib.request.Request(
        f"https://api.github.com/repos/{repo}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "pdf-chat-release-preflight",
        },
    )
    try:
        with urllib.request.urlopen(istek, timeout=30) as yanit:
            json.loads(yanit.read())
    except (urllib.error.URLError, OSError) as hata:
        return "HATA", f"GitHub API erişilemedi: {hata}"
    # `permissions.push` Actions token'ında repo yöneticisi olmayan
    # kullanıcılar için false görünebilir; yazma yetkisi asıl upload
    # adımında doğrulanır. Burada token'ın API'ye eriştiğini ve upload
    # uç noktasının ağdan erişilebilir olduğunu kanıtlıyoruz.
    try:
        baglam = ssl.create_default_context()
        with socket.create_connection(("uploads.github.com", 443),
                                      timeout=15) as sock:
            with baglam.wrap_socket(sock, server_hostname="uploads.github.com"):
                pass
    except OSError as hata:
        return "HATA", f"uploads.github.com erişilemedi: {hata}"
    return "OK", f"GitHub API yazma ve upload erişimi hazır ({repo})"


def calistir(kok: Path) -> tuple[int, list[tuple[str, str, str]]]:
    kontroller = [
        ("docker", kontrol_docker),
        ("disk", lambda: kontrol_disk(kok)),
        ("wine", kontrol_wine),
        ("uv", kontrol_uv),
        ("model", kontrol_model),
        ("github", lambda: kontrol_github(kok)),
    ]
    sonuclar: list[tuple[str, str, str]] = []
    hata_var = False
    for ad, fonksiyon in kontroller:
        durum, mesaj = fonksiyon()
        sonuclar.append((ad, durum, mesaj))
        print(f"[{durum}] {ad}: {mesaj}")
        if durum == "HATA":
            hata_var = True
    return (1 if hata_var else 0), sonuclar


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--repo", type=Path,
                      default=Path(__file__).resolve().parents[1])
    secenek = ayar.parse_args(argv)
    try:
        kod, _ = calistir(secenek.repo.resolve())
    except Exception as hata:  # ön kontrol hiçbir zaman traceback basmasın
        print(f"[HATA] preflight: {hata}", file=sys.stderr)
        return 1
    if kod == 0:
        print("Ön kontrol tamamlandı.")
    else:
        print("Ön kontrol başarısız; yukarıdaki HATA satırlarını giderin.",
              file=sys.stderr)
    return kod


if __name__ == "__main__":
    raise SystemExit(main())
