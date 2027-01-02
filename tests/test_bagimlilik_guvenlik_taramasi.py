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


def test_cvss_vektoru_siddete_cevrilir():
    mod = _modul()
    assert mod._cvss_siddeti(
        "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N") == "HIGH"
    assert mod._cvss_siddeti(
        "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == "CRITICAL"
    assert mod._cvss_siddeti(
        "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"
    ) == "CRITICAL"
    assert mod._cvss_siddeti("bozuk-vektor") == "UNKNOWN"


def test_osv_yuksek_cvss_vektorunu_bulur():
    mod = _modul()

    def getir(_vid):
        return {"severity": [
            {"type": "CVSS_V3",
             "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}
        ]}

    assert mod._osv_siddeti(["PYSEC-2026-1"], getir=getir) == "CRITICAL"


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

    monkeypatch.setattr(mod, "_pip_audit_json", lambda **_kw: _veri())
    monkeypatch.setattr(mod, "_osv_getir", getir)
    kod = mod.main([])
    hata = capsys.readouterr().err
    assert kod == 1
    assert "yüksek/kritik" in hata
    assert "kotu-paket" in hata


def test_main_bilinmeyen_siddeti_hatali_sayar(monkeypatch, capsys):
    mod = _modul()
    tek = {
        "dependencies": [{
            "name": "x", "version": "1",
            "vulns": [{"id": "PYSEC-2026-9", "aliases": []}],
        }]
    }
    monkeypatch.setattr(mod, "_pip_audit_json", lambda **_kw: tek)
    monkeypatch.setattr(mod, "_osv_getir", lambda _vid: None)
    kod = mod.main([])
    hata = capsys.readouterr().err
    assert kod == 1
    assert "şiddeti belirlenemedi" in hata


def test_main_temiz_durumda_sifir_dondurur(monkeypatch, capsys):
    mod = _modul()
    monkeypatch.setattr(mod, "_pip_audit_json", lambda **_kw: {"dependencies": []})
    kod = mod.main([])
    assert kod == 0
    assert "OK" in capsys.readouterr().out


def test_pip_audit_strict_ve_gereksinim_gecer(monkeypatch):
    mod = _modul()
    cagrilar = []

    class Sonuc:
        returncode = 0
        stdout = '{"dependencies": []}'
        stderr = ""

    def sahte_run(komut, **_kw):
        cagrilar.append(komut)
        return Sonuc()

    monkeypatch.setattr(mod.subprocess, "run", sahte_run)
    mod._pip_audit_json(gereksinimler=("requirements-optional.txt",))
    komut = cagrilar[0]
    assert "--strict" in komut
    assert komut[-2:] == ["-r", "requirements-optional.txt"]


def test_ci_guvenlik_kapisi_ve_bagimliliklar():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8")
    assert "scripts/bagimlilik_guvenlik_taramasi.py" in ci
    assert "--gereksinim requirements-optional.txt" in ci
    circle = (ROOT / ".circleci" / "config.yml").read_text(encoding="utf-8")
    assert "scripts/bagimlilik_guvenlik_taramasi.py" in circle
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8")
    assert "scripts/bagimlilik_guvenlik_taramasi.py" in release
    req = (ROOT / "requirements-ci.txt").read_text(encoding="utf-8")
    assert "pip-audit" in req and "cvss" in req
