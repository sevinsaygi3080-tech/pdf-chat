"""Etiket commit'inin ana dal geçmişinden geldiğini doğrulayan betik."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "etiket_kaynak_dogrula.py"


def _git(kok: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(kok), *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    kok = tmp_path / "repo"
    kok.mkdir()
    _git(kok, "init", "-q", "-b", "main")
    _git(kok, "config", "user.name", "Test")
    _git(kok, "config", "user.email", "test@example.invalid")
    (kok / "dosya.txt").write_text("x", encoding="utf-8")
    _git(kok, "add", ".")
    _git(kok, "commit", "-q", "-m", "ilk")
    _git(kok, "update-ref", "refs/remotes/origin/main", "HEAD")
    return kok


def test_ana_daldaki_etiket_gecer(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "tag", "v3.18.0")
    r = subprocess.run([sys.executable, str(BETIK), "v3.18.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_ana_dala_birlesmemis_etiket_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    _git(kok, "switch", "-c", "feature")
    (kok / "dosya.txt").write_text("y", encoding="utf-8")
    _git(kok, "commit", "-q", "-am", "deneysel")
    _git(kok, "tag", "v3.18.1")
    r = subprocess.run([sys.executable, str(BETIK), "v3.18.1", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "geçmişinde değil" in r.stderr


def test_bilinmeyen_etiket_reddedilir(tmp_path):
    kok = _repo(tmp_path)
    r = subprocess.run([sys.executable, str(BETIK), "v9.0.0", "--repo", str(kok)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "bulunamadı" in r.stderr
