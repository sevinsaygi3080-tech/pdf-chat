"""CI işlerinin herkese açık depoda güvenli runner kullandığını doğrular."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "ci.yml"


def test_ci_self_hosted_runner_kullanmaz():
    metin = AKIS.read_text(encoding="utf-8")
    assert "self-hosted" not in metin


def test_ci_isleri_hosted_runnerda_ve_timeoutlu():
    metin = AKIS.read_text(encoding="utf-8")
    for isim in ("secret-scan", "manifest-check", "release-dry-run", "validate"):
        assert f"  {isim}:" in metin
    assert metin.count("runs-on: ubuntu-latest") == 4
    assert metin.count("timeout-minutes:") == 4
