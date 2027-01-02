import subprocess
import sys
from pathlib import Path

import pytest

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


def test_yerel_release_exe_paketini_de_yukler():
    icerik = BETIK.read_text(encoding="utf-8")
    assert "windows-x86_64.zip" in icerik
    assert "_exe_paketi_hazirla" in icerik
    assert "exe_site_hazirla.sh" in icerik
    assert "[appimage, sha, exe_zip, exe_sha]" in icerik
    assert "_artefakt_dogrula(appimage, exe_zip)" in icerik


def test_zip_klasoru_uretir(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("yerel_release", BETIK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    klasor = tmp_path / "pdfchat_exe" / "_internal"
    klasor.mkdir(parents=True)
    (klasor / "data.txt").write_text("icerik", encoding="utf-8")
    hedef = tmp_path / "paket.zip"
    mod._zip_klasoru(tmp_path / "pdfchat_exe", hedef)
    import zipfile
    with zipfile.ZipFile(hedef) as zf:
        assert zf.read("_internal/data.txt") == b"icerik"


def test_release_yukle_uyumlu_asset_kontrolu(tmp_path):
    import hashlib
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "release_yukle", ROOT / "scripts" / "release_yukle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    dosya = tmp_path / "paket.bin"
    dosya.write_bytes(b"icerik")
    ozet = hashlib.sha256(b"icerik").hexdigest()
    uyumlu = {
        "state": "uploaded",
        "size": dosya.stat().st_size,
        "digest": f"sha256:{ozet}",
    }
    assert mod._asset_uyumlu(uyumlu, dosya, ozet)
    assert not mod._asset_uyumlu({**uyumlu, "digest": "sha256:yanlis"}, dosya, ozet)
    assert not mod._asset_uyumlu({**uyumlu, "state": "starter"}, dosya, ozet)
    assert not mod._asset_uyumlu(None, dosya, ozet)


def test_yerel_release_paylasilan_dogrulamayi_kullanir():
    icerik = BETIK.read_text(encoding="utf-8")
    assert "import release_dogrula as paylasilan" in icerik
    assert "_indirme_erisilebilir" in icerik
    assert "_appimage_smoke" in icerik


def test_release_yukle_taslak_release_listesinden_bulur(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "release_yukle", ROOT / "scripts" / "release_yukle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cagrilar = []

    def sahte_api(yol, token, yontem="GET", veri=None):
        cagrilar.append(yol)
        if "/releases/tags/" in yol:
            return None
        assert "/releases?" in yol
        return [{"tag_name": "baska", "draft": True},
                {"tag_name": "v1.2.3", "draft": True}]

    monkeypatch.setattr(mod, "_api", sahte_api)
    assert mod._release_al("o/r", "x", "v1.2.3")["tag_name"] == "v1.2.3"
    assert len(cagrilar) == 2


def test_exe_zip_lisans_dogrulamasi(tmp_path):
    import importlib.util
    import zipfile
    spec = importlib.util.spec_from_file_location("yerel_release", BETIK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tam = tmp_path / "tam.zip"
    with zipfile.ZipFile(tam, "w") as zf:
        zf.writestr("_internal/LICENSE", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md",
                    (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"))
    mod._exe_zip_dogrula(tam)

    eksik = tmp_path / "eksik.zip"
    with zipfile.ZipFile(eksik, "w") as zf:
        zf.writestr("_internal/LICENSE", (ROOT / "LICENSE").read_text(encoding="utf-8"))
    with pytest.raises(SystemExit, match="lisans bildirimi yok"):
        mod._exe_zip_dogrula(eksik)

    bozuk = tmp_path / "bozuk.zip"
    with zipfile.ZipFile(bozuk, "w") as zf:
        zf.writestr("_internal/LICENSE", "MIT License\n")
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md",
                    (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"))
    with pytest.raises(SystemExit, match="kaynakla eşleşmiyor"):
        mod._exe_zip_dogrula(bozuk)
