"""Sürüm etiketi oluşturma: meta commit'i etiketten önce gelir."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "surum_etiketle.py"


def _git(kok: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(kok), *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    kok = tmp_path / "repo"
    kok.mkdir()
    _git(kok, "init", "-q")
    _git(kok, "config", "user.name", "Test")
    _git(kok, "config", "user.email", "test@example.invalid")
    (kok / ".gitignore").write_text("dist/\n", encoding="utf-8")
    (kok / "src").mkdir()
    (kok / "src" / "pdfchat_version.py").write_text(
        'APP_VERSION = "3.16.0"\n', encoding="utf-8")
    (kok / "dogrulama").mkdir()
    (kok / "dogrulama" / "derleme-meta.toml").write_text(
        '[appimage]\ncommit = "aaaaaaa"\nkaynak = ["src"]\n\n'
        '[exe]\ncommit = "aaaaaaa"\nkaynak = ["src"]\n', encoding="utf-8")
    _git(kok, "add", ".")
    _git(kok, "commit", "-q", "-m", "ilk")
    ilk = _git(kok, "rev-parse", "HEAD")
    (kok / "dogrulama" / "derleme-meta.toml").write_text(
        f'[appimage]\ncommit = "{ilk}"\nkaynak = ["src"]\n\n'
        f'[exe]\ncommit = "{ilk}"\nkaynak = ["src"]\n', encoding="utf-8")
    _git(kok, "add", ".")
    _git(kok, "commit", "-q", "-m", "meta")
    return kok


def test_meta_commit_etiketten_once_gelir(tmp_path):
    kok = _repo(tmp_path)
    onceki = _git(kok, "rev-parse", "HEAD")

    r = subprocess.run([sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _git(kok, "rev-parse", "v3.16.0^{commit}") == _git(kok, "rev-parse", "HEAD")
    assert _git(kok, "rev-parse", "v3.16.0^{commit}") != onceki
    meta = (kok / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8")
    assert meta.count(f'commit = "{onceki[:7]}"') == 2


def test_stale_dist_meta_commitini_etkilemez(tmp_path):
    kok = _repo(tmp_path)
    onceki = _git(kok, "rev-parse", "HEAD")
    exe = kok / "dist" / "pdfchat_exe" / "_internal"
    exe.mkdir(parents=True)
    (exe / "BUILD-COMMIT").write_text("aaaaaaa\n", encoding="utf-8")

    r = subprocess.run([sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    meta = (kok / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8")
    assert meta.count(f'commit = "{onceki[:7]}"') == 2
    assert "aaaaaaa" not in meta


def test_var_olan_etiket_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "tag", "v3.16.0")
    r = subprocess.run([sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "zaten var" in r.stderr


def test_kirli_agac_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    (kok / "kirli.txt").write_text("x", encoding="utf-8")
    r = subprocess.run([sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "temiz değil" in r.stderr


def test_dry_run_hicbir_seyi_degistirmez(tmp_path):
    kok = _repo(tmp_path)
    onceki = _git(kok, "rev-parse", "HEAD")
    (kok / "src" / "yeni.py").write_text("x = 1\n", encoding="utf-8")
    _git(kok, "add", ".")
    _git(kok, "commit", "-q", "-m", "kaynak degisti")
    bas = _git(kok, "rev-parse", "HEAD")
    meta_once = (kok / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok), "--dry-run"],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "dry-run:" in r.stdout
    assert _git(kok, "rev-parse", "HEAD") == bas
    assert _git(kok, "tag", "-l", "v3.16.0") == ""
    assert (kok / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8") == meta_once

