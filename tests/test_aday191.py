# aday-191: Windows-EXE hattı (PBS-zip + konak-site-packages) yapı-pinleri.
# Kanıt: docker build pdfchat-exe (SONUC=0, 3,99 GB), PyInstaller EXE (383 MB),
# EXE-ÇALIŞMA dumanı (58 INFO, "Zeyrek hazır", preloader-tamam; /tmp/exe_duman.log).
# Geçmiş: wine-altında pip SSL-ölümü (truststore/winsock; --no-index ile bile),
# bcryptprimitives.dll eksikliği (wine 8.0) -> trixie-slim, uv --target marker farkı.

import re
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DOCKERFILE = (KOK / "Dockerfile.exe").read_text(encoding="utf-8")
SPEC = (KOK / "scripts" / "pdfchat_exe.spec").read_text(encoding="utf-8")
DOCKERIGNORE = (KOK / ".dockerignore").read_text(encoding="utf-8")


def test_dockerfile_trixie_ve_bcryptprimitives_notu():
    # wine 8.0'da bcryptprimitives.dll yoktu; Rust-std (tokenizers, pydantic-core)
    # buna bağlanıyor -> bookworm yerine trixie-slim zorunlu.
    assert "FROM debian:trixie-slim" in DOCKERFILE
    assert "bcryptprimitives" in DOCKERFILE


def test_dockerfile_konak_site_packages_ve_site_ok():
    # pip wine-altında ASLA kullanılmaz; site-packages konakta uv --target ile kurulur.
    assert "COPY build/py-site" in DOCKERFILE
    assert "SITE-OK" in DOCKERFILE
    # bayat/değersiz ENV artık yok (modern pip'te geçersiz-değerdi; yorumdan başka iz yok)
    assert re.search(r"^ENV PIP_USE_DEPRECATED", DOCKERFILE, re.M) is None


def test_dockerignore_build_dizini_dısarda():
    assert "ci-sonuclari" in DOCKERIGNORE


def test_spec_kok_ve_zeyrek_datas():
    # PyInstaller spec'i scripts/ altında çalıştığı için kök bir üst dizin olmalı.
    assert 'SPECPATH, ".."' in SPEC
    # zeyrek kaynak-txt'leri (turkish-letter-names.txt) yoksa EXE açılışı ölüyor.
    assert 'collect_data_files("zeyrek")' in SPEC


def test_spec_macos_modul_excludesi():
    # PyInstaller 6.22 taraması macOS modüllerinde RuntimeError atıyor.
    assert "darkdetect._mac_detect" in SPEC
    assert "keyring.backends.macOS" in SPEC
