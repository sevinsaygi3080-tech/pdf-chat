"""Tedarik zinciri pinleri ve release belgeleri."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release_belgeleri_uret as mod  # noqa: E402


def test_workflow_actionlari_sha_ile_pinli():
    for yol in (ROOT / ".github" / "workflows").glob("*.yml"):
        metin = yol.read_text(encoding="utf-8")
        for satir in metin.splitlines():
            if "uses:" in satir and "actions/" in satir:
                assert "@" in satir and len(satir.split("@", 1)[1].split()[0]) == 40, (
                    yol.name, satir)


def test_dependabot_yapilandirmasi_var():
    veri = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert "github-actions" in veri and "pip" in veri


def test_release_belgeleri_uretilir(tmp_path):
    dizin = tmp_path / "release-dosyalari"
    dizin.mkdir()
    (dizin / "paket.bin").write_bytes(b"icerik")
    (dizin / "paket.bin.sha256").write_text("x  paket.bin\n", encoding="utf-8")
    mod.uret("3.17.0", "v3.17.0", dizin)
    sbom = json.loads((dizin / "pdf-chat-3.17.0-sbom.cdx.json").read_text())
    assert sbom["bomFormat"] == "CycloneDX"
    assert sbom["components"]
    prov = json.loads((dizin / "pdf-chat-3.17.0-provenance.json").read_text())
    assert prov["tag"] == "v3.17.0"
    assert {a["name"] for a in prov["assets"]} >= {"paket.bin", "paket.bin.sha256"}
    checks = (dizin / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    assert any(s.endswith("  paket.bin") for s in checks)
    assert not any(s.endswith("  SHA256SUMS") for s in checks)
    r = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=dizin,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
