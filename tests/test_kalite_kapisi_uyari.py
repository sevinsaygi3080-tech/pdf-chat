"""Haftalık kalite kapılarının başarısızlığını issue'ya dönüştüren workflow."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "kalite-kapisi-uyari.yml"


def test_kalite_uyari_workflow_pinleri():
    yaml = pytest.importorskip("yaml")
    veri = yaml.safe_load(AKIS.read_text(encoding="utf-8"))
    olay = (veri.get("on") or veri.get(True))["workflow_run"]
    assert set(olay["workflows"]) == {
        "CI", "Sürüm Paketleri", "Tam Test Seti", "Sürüm Bütünlüğü"}
    assert "completed" in olay["types"]
    assert veri["jobs"]["uyari"]["if"] == (
        "github.event.workflow_run.conclusion == 'failure' || "
        "github.event.workflow_run.conclusion == 'timed_out'")
    assert veri["permissions"]["issues"] == "write"
