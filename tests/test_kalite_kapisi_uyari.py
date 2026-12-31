"""Haftalık kalite kapılarının sonucunu issue akışına dönüştüren workflow."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "kalite-kapisi-uyari.yml"


def _workflow():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(AKIS.read_text(encoding="utf-8"))


def test_kalite_uyari_workflow_pinleri():
    veri = _workflow()
    olay = (veri.get("on") or veri.get(True))["workflow_run"]
    assert set(olay["workflows"]) == {
        "CI", "Sürüm Paketleri", "Tam Test Seti", "Sürüm Bütünlüğü"}
    assert "completed" in olay["types"]
    kosul = veri["jobs"]["uyari"]["if"]
    for sonuc in ("success", "failure", "timed_out"):
        assert f"github.event.workflow_run.conclusion == '{sonuc}'" in kosul
    assert veri["permissions"]["issues"] == "write"


def test_kalite_uyari_basarida_issue_kapatir():
    adim = _workflow()["jobs"]["uyari"]["steps"][0]
    komut = adim["run"]
    assert 'if [ "$SONUC" = "success" ]' in komut
    assert 'gh issue close "$numara" --repo "$REPO" --reason completed --comment "$govde"' in komut


def test_kalite_uyari_tekrarlanan_issue_lari_birlestirir():
    komut = _workflow()["jobs"]["uyari"]["steps"][0]["run"]
    assert r"select(.title == $baslik)" in komut
    assert "kanonik=$(printf '%s\\n' \"${acik_sayilar[@]}\" | sort -n | head -n1)" in komut
    assert 'gh issue close "$numara" --repo "$REPO" --reason not_planned' in komut
    assert 'gh issue comment "$kanonik" --repo "$REPO" --body "$govde"' in komut
