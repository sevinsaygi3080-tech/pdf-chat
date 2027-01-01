"""Haftalık kalite kapılarının başarısızlığını issue'ya dönüştüren workflow."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AKIS = ROOT / ".github" / "workflows" / "kalite-kapisi-uyari.yml"


def _workflow():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(AKIS.read_text(encoding="utf-8"))


def _betik(job: str = "uyari"):
    return _workflow()["jobs"][job]["steps"][0]["run"]


def test_kalite_uyari_workflow_pinleri():
    veri = _workflow()
    olay = (veri.get("on") or veri.get(True))["workflow_run"]
    assert set(olay["workflows"]) == {
        "CI", "Sürüm Paketleri", "Tam Test Seti", "Sürüm Bütünlüğü",
        "Benchmark kapıları"}
    assert "completed" in olay["types"]
    assert veri["jobs"]["uyari"]["if"] == (
        "github.event.workflow_run.conclusion == 'failure' || "
        "github.event.workflow_run.conclusion == 'timed_out'")
    assert veri["permissions"]["issues"] == "write"
    assert veri["jobs"]["kapat"]["if"] == (
        "github.event.workflow_run.conclusion == 'success' && "
        "github.event.workflow_run.event == 'push' && "
        "github.event.workflow_run.head_branch == github.event.repository.default_branch && "
        "github.event.workflow_run.head_repository.full_name == github.repository")
    assert veri["concurrency"]["group"] == (
        "kalite-kapisi-uyari-${{ github.event.workflow_run.name }}")


def test_kalite_uyari_tekrarlanan_issue_lari_birlestirir(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1 $2" = "issue list" ]; then\n'
        '  printf \'[{"number":44,"title":"Kalite kapısı başarısız: CI"},'
        '{"number":30,"title":"Kalite kapısı başarısız: CI"}]\'\n'
        "else\n"
        '  printf \'%s\\n\' "$@" >> "$GH_LOG"\n'
        "fi\n",
        encoding="utf-8")
    gh.chmod(0o755)
    log = tmp_path / "cagrilar.log"
    ortam = os.environ.copy()
    ortam.update({
        "PATH": f"{tmp_path}:{ortam['PATH']}",
        "GH_LOG": str(log),
        "REPO": "o/r",
        "WORKFLOW": "CI",
        "RUN_URL": "https://ornek/kosu",
        "BRANCH": "main",
        "OLAY": "push",
        "SONUC": "failure",
    })
    betik = tmp_path / "betik.sh"
    betik.write_text(_betik(), encoding="utf-8")
    subprocess.run(["bash", str(betik)], env=ortam, check=True, timeout=30)
    cagrilar = log.read_text(encoding="utf-8").splitlines()
    close = cagrilar.index("issue")
    assert cagrilar[close:close + 9] == [
        "issue", "close", "44", "--repo", "o/r", "--reason", "not planned",
        "--comment", "Bu iş akışı için kanonik kalite kapısı issue'su #30; "
        "tekrar olan bu kayıt kapatıldı.",
    ]
    yorum = cagrilar.index("comment")
    assert cagrilar[yorum - 1:yorum + 2] == ["issue", "comment", "30"]


def test_kalite_uyari_issue_yoksa_olusturur(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1 $2" = "issue list" ]; then\n'
        "  printf '[]'\n"
        "else\n"
        '  printf \'%s\\n\' "$@" >> "$GH_LOG"\n'
        "fi\n",
        encoding="utf-8")
    gh.chmod(0o755)
    log = tmp_path / "cagrilar.log"
    ortam = os.environ.copy()
    ortam.update({
        "PATH": f"{tmp_path}:{ortam['PATH']}",
        "GH_LOG": str(log),
        "REPO": "o/r",
        "WORKFLOW": "CI",
        "RUN_URL": "https://ornek/kosu",
        "BRANCH": "main",
        "OLAY": "push",
        "SONUC": "failure",
    })
    betik = tmp_path / "betik.sh"
    betik.write_text(_betik(), encoding="utf-8")
    subprocess.run(["bash", str(betik)], env=ortam, check=True, timeout=30)
    cagrilar = log.read_text(encoding="utf-8").splitlines()
    assert cagrilar[:3] == ["issue", "create", "--repo"]
    assert "Kalite kapısı başarısız: CI" in cagrilar


def test_kalite_basarili_main_kosusu_acik_issueyu_kapatir(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1 $2" = "issue list" ]; then\n'
        '  printf \'%s\\n\' "$@" >> "$GH_LOG"\n'
        '  printf \'[{"number":58,"title":"Kalite kapısı başarısız: CI"}]\'\n'
        "else\n"
        '  printf \'%s\\n\' "$@" >> "$GH_LOG"\n'
        "fi\n",
        encoding="utf-8")
    gh.chmod(0o755)
    log = tmp_path / "cagrilar.log"
    ortam = os.environ.copy()
    ortam.update({
        "PATH": f"{tmp_path}:{ortam['PATH']}",
        "GH_LOG": str(log),
        "REPO": "o/r",
        "WORKFLOW": "CI",
        "RUN_URL": "https://ornek/kosu",
    })
    betik = tmp_path / "betik.sh"
    betik.write_text(_betik("kapat"), encoding="utf-8")
    subprocess.run(["bash", str(betik)], env=ortam, check=True, timeout=30)
    cagrilar = log.read_text(encoding="utf-8").splitlines()
    assert "issue" in cagrilar and "--state" in cagrilar and "open" in cagrilar
    close = cagrilar.index("close")
    assert cagrilar[close - 1:close + 9] == [
        "issue", "close", "58", "--repo", "o/r", "--reason", "completed",
        "--comment",
        "**İş akışı:** CI ana dalda yeniden yeşile döndü. "
        "**Koşu:** https://ornek/kosu"]
