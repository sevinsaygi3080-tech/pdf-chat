"""Release öncesi runner ortamı ön kontrolü testleri."""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "release_preflight.py"


def _modul():
    spec = importlib.util.spec_from_file_location("release_preflight", BETIK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_preflight_basariyla_tamamlanir(monkeypatch, capsys):
    mod = _modul()
    for ad in ("kontrol_docker", "kontrol_wine", "kontrol_uv", "kontrol_model"):
        monkeypatch.setattr(mod, ad, lambda: ("OK", "hazır"))
    monkeypatch.setattr(mod, "kontrol_disk", lambda _kok: ("OK", "disk"))
    monkeypatch.setattr(mod, "kontrol_github", lambda _kok: ("OK", "github"))
    kod, sonuclar = mod.calistir(ROOT)
    assert kod == 0
    assert [s[0] for s in sonuclar] == [
        "docker", "disk", "wine", "uv", "model", "github"]
    assert "Ön kontrol" not in capsys.readouterr().out  # main yazdırır


def test_preflight_hata_durumunda_basarisiz_olur(monkeypatch):
    mod = _modul()
    for ad in ("kontrol_wine", "kontrol_uv", "kontrol_model"):
        monkeypatch.setattr(mod, ad, lambda: ("OK", "hazır"))
    monkeypatch.setattr(mod, "kontrol_docker", lambda: ("HATA", "docker yok"))
    monkeypatch.setattr(mod, "kontrol_disk", lambda _kok: ("OK", "disk"))
    monkeypatch.setattr(mod, "kontrol_github", lambda _kok: ("OK", "github"))
    kod, _ = mod.calistir(ROOT)
    assert kod == 1


def test_preflight_disk_esigi(monkeypatch, tmp_path):
    mod = _modul()
    class FakeUsage:
        free = int(1 * 1024 ** 3)
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda _p: FakeUsage())
    durum, mesaj = mod.kontrol_disk(tmp_path)
    assert durum == "HATA" and "disk" in mesaj.lower()


def test_preflight_workflow_ve_script_pinleri():
    y = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "preflight:" in y
    assert "scripts/release_preflight.py" in y
    assert re.search(r"hazirla:\s+needs:\s+- preflight", y)
    s = BETIK.read_text(encoding="utf-8")
    for parca in ("docker", "disk", "wine", "uv", "model", "github"):
        assert parca in s
