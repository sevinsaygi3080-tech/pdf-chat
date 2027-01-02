"""Bağımlılık güvenlik taraması betiği testleri."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "bagimlilik_guvenlik_taramasi.py"


def _modul():
    spec = importlib.util.spec_from_file_location(
        "bagimlilik_guvenlik_taramasi", BETIK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod._OSV_CACHE.clear()
    return mod


def _veri():
    return {
        "dependencies": [
            {
                "name": "kotu-paket",
                "version": "1.0",
                "vulns": [
                    {
                        "id": "PYSEC-2026-1",
                        "aliases": ["GHSA-aaaa-bbbb-cccc"],
                        "fix_versions": ["1.1"],
                    }
                ],
            },
            {
                "name": "bilinmeyen-paket",
                "version": "2.0",
                "vulns": [{"id": "PYSEC-2026-2", "aliases": []}],
            },
        ]
    }


def test_osv_siddeti_alias_ile_bulunur():
    mod = _modul()
    sorgular = []

    def getir(vid):
        sorgular.append(vid)
        if vid == "GHSA-aaaa-bbbb-cccc":
            return {"database_specific": {"severity": "HIGH"}}
        return None

    siddet = mod._vuln_siddeti(_veri()["dependencies"][0]["vulns"][0],
                               getir=getir)
    assert siddet == "HIGH"
    assert sorgular[0] == "GHSA-aaaa-bbbb-cccc"


def test_tara_yuksek_ve_bilinmeyeni_ayirir():
    mod = _modul()

    def getir(vid):
        if vid == "GHSA-aaaa-bbbb-cccc":
            return {"database_specific": {"severity": "HIGH"}}
        return None

    yuksek, bilinmeyen = mod.tara(_veri(), getir=getir)
    assert len(yuksek) == 1
    assert yuksek[0]["paket"] == "kotu-paket"
    assert yuksek[0]["duzeltme"] == ["1.1"]
    assert len(bilinmeyen) == 1
    assert bilinmeyen[0]["paket"] == "bilinmeyen-paket"


def test_main_yuksek_bulguda_bir_dondurur(monkeypatch, capsys):
    mod = _modul()

    def getir(vid):
        if vid == "GHSA-aaaa-bbbb-cccc":
            return {"database_specific": {"severity": "HIGH"}}
        return None

    monkeypatch.setattr(mod, "_pip_audit_json", lambda: _veri())
    monkeypatch.setattr(mod, "_osv_getir", getir)
    kod = mod.main()
    hata = capsys.readouterr().err
    assert kod == 1
    assert "yüksek/kritik" in hata
    assert "kotu-paket" in hata


def test_main_temiz_durumda_sifir_dondurur(monkeypatch, capsys):
    mod = _modul()
    monkeypatch.setattr(mod, "_pip_audit_json", lambda: {"dependencies": []})
    kod = mod.main()
    assert kod == 0
    assert "OK" in capsys.readouterr().out


def test_cvss_vektoru_yuksek_ve_kritik_siddeti_verir():
    mod = _modul()
    kritik = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
    yuksek_vektor = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"
    assert mod._cvss_siddeti(kritik) == "CRITICAL"
    assert mod._cvss_siddeti(yuksek_vektor) == "HIGH"

    def getir(vid):
        return {"severity": [{"type": "CVSS_V3", "score": kritik}]}

    assert mod._osv_siddeti(["PYSEC-X"], getir=getir) == "CRITICAL"


def test_osv_kesintisi_taramayi_basarisiz_yapar(monkeypatch, capsys):
    mod = _modul()

    def cokus(vid):
        raise mod.OsvHatasi(f"{vid}: timeout")

    monkeypatch.setattr(mod, "_pip_audit_json", lambda: _veri())
    monkeypatch.setattr(mod, "_osv_getir", cokus)
    kod = mod.main()
    assert kod == 2
    assert "OSV" in capsys.readouterr().err


def test_ci_guvenlik_kapisi_ve_pip_audit_bagimliligi():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8")
    assert "scripts/bagimlilik_guvenlik_taramasi.py" in ci
    req = (ROOT / "requirements-ci.txt").read_text(encoding="utf-8")
    assert "pip-audit" in req
