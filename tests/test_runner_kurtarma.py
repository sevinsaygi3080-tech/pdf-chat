"""Runner bağlantısı koptuğunda otomatik yeniden deneme workflow'u."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "runner_kurtarma.yml"


def test_runner_kurtarma_workflow_pinleri():
    y = AKIS.read_text(encoding="utf-8")
    assert "workflow_run:" in y and "completed" in y
    assert "      - CI\n" in y and "Sürüm Paketleri" in y
    assert "      - Tam Test Seti\n" in y
    assert "runs-on: ubuntu-latest" in y
    assert "actions: write" in y and "checks: read" in y
    assert "lost communication" in y
    assert "gh run rerun" in y and "--failed" in y
    assert "run_attempt" in y and "-ge 2" in y


def test_workflow_yaml_gecerli():
    yaml = pytest.importorskip("yaml")
    veri = yaml.safe_load(AKIS.read_text(encoding="utf-8"))
    assert isinstance(veri, dict) and isinstance(veri.get("jobs"), dict)
