import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "yerel_release.py"


def test_yerel_release_dry_run():
    r = subprocess.run([sys.executable, str(BETIK), "--dry-run"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "dry-run:" in r.stdout


def test_yerel_release_gecersiz_etiket():
    r = subprocess.run([sys.executable, str(BETIK), "v9.9.9", "--dry-run"],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "HATA" in r.stderr
