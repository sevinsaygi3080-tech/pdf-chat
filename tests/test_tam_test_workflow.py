"""Tam test seti workflow'unun zamanlama ve eszamanlilik pinleri."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "tam-test.yml"


def test_tam_test_workflow_pinleri():
    y = AKIS.read_text(encoding="utf-8")
    assert "workflow_call:" in y
    assert "cron: '0 3 * * 1'" in y
    assert "workflow_dispatch:" in y
    assert "group: tam-test-${{ github.workflow }}-${{ inputs.ref || github.sha }}" in y
    assert "grup: [1, 2, 3, 4]" in y
    assert "timeout-minutes: 30" in y
    assert "--durations=20" in y


def test_tam_test_yaml_gecerli():
    yaml = pytest.importorskip("yaml")
    veri = yaml.safe_load(AKIS.read_text(encoding="utf-8"))
    assert isinstance(veri, dict) and isinstance(veri.get("jobs"), dict)
