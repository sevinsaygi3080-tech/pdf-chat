"""Tek komutluk sürüm yayını: bump, MANIFEST, meta, tag, push."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "surum_yayinla.py"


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


def _uzak_ekle(kok: Path, tmp_path: Path) -> Path:
    uzak = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(uzak)], check=True)
    _git(kok, "remote", "add", "origin", str(uzak))
    dal = _git(kok, "branch", "--show-current")
    _git(kok, "push", "-q", "-u", "origin", dal)
    return uzak


def test_tek_komut_surum_yayinlar(tmp_path):
    kok = _repo(tmp_path)
    uzak = _uzak_ekle(kok, tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert 'APP_VERSION = "3.17.0"' in (
        kok / "src" / "pdfchat_version.py").read_text(encoding="utf-8")
    assert "surum: 3.17.0" in _git(kok, "log", "-1", "--format=%s", "HEAD~1")
    assert "derleme: 3.17.0 meta kaydi" in _git(kok, "log", "-1", "--format=%s", "HEAD")
    assert _git(kok, "rev-parse", "v3.17.0^{commit}") == _git(kok, "rev-parse", "HEAD")
    etiket_uzakta = _git(uzak, "for-each-ref", "--format=%(refname:short)", "refs/tags/v3.17.0")
    assert etiket_uzakta == "v3.17.0"
    meta = (kok / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8")
    surum_commit = _git(kok, "rev-parse", "--short=7", "HEAD~1")
    assert meta.count(f'commit = "{surum_commit}"') == 2


def test_dry_run_degistirmez(tmp_path):
    kok = _repo(tmp_path)
    r = subprocess.run(
        [sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok), "--dry-run"],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "dry-run:" in r.stdout
    assert 'APP_VERSION = "3.16.0"' in (
        kok / "src" / "pdfchat_version.py").read_text(encoding="utf-8")
    assert _git(kok, "tag", "-l", "v3.17.0") == ""


def test_mevcut_surum_ve_kirli_agac_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v3.16.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "zaten" in r.stderr
    (kok / "kirli.txt").write_text("x", encoding="utf-8")
    r = subprocess.run([sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "temiz değil" in r.stderr


def test_main_dalginda_dogrudan_push_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "branch", "-m", "main")
    _uzak_ekle(kok, tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "korumalı" in r.stderr
    assert 'APP_VERSION = "3.16.0"' in (
        kok / "src" / "pdfchat_version.py").read_text(encoding="utf-8")
    assert _git(kok, "status", "--porcelain") == ""


def test_main_dalginda_dry_run_plan_verir(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "branch", "-m", "main")
    _uzak_ekle(kok, tmp_path)
    r = subprocess.run(
        [sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok), "--dry-run"],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "dry-run:" in r.stdout
    assert 'APP_VERSION = "3.16.0"' in (
        kok / "src" / "pdfchat_version.py").read_text(encoding="utf-8")


def test_pr_modu_main_disinda_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "branch", "-m", "main")
    _git(kok, "switch", "-c", "konu")
    _uzak_ekle(kok, tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok), "--pr"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "main" in r.stderr


def test_pr_modu_dal_olusturur_ve_etiketi_itmez(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "branch", "-m", "main")
    uzak = _uzak_ekle(kok, tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v3.17.0", "--repo", str(kok), "--pr"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _git(kok, "branch", "--show-current") == "surum/v3.17.0"
    assert _git(uzak, "for-each-ref", "--format=%(refname:short)",
                "refs/heads/surum/v3.17.0") == "surum/v3.17.0"
    assert _git(uzak, "tag", "-l", "v3.17.0") == ""
    assert _git(kok, "tag", "-l", "v3.17.0") == "v3.17.0"
    assert "git push origin v3.17.0" in r.stdout
