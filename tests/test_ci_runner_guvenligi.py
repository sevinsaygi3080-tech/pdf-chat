"""Self-hosted CI işlerinin fork PR'larında çalışmadığını doğrular."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "ci.yml"
KORUMA = ("github.event_name != 'pull_request' || "
          "github.event.pull_request.head.repo.full_name == github.repository")


def test_self_hosted_isler_fork_pr_korumali():
    yaml = pytest.importorskip("yaml")
    veri = yaml.safe_load(AKIS.read_text(encoding="utf-8"))
    for isim, is_verisi in veri["jobs"].items():
        kosucu = is_verisi.get("runs-on", [])
        if isinstance(kosucu, list) and "self-hosted" in kosucu:
            assert is_verisi.get("if") == KORUMA, isim
