"""Sürümden sürüme benchmark karşılaştırma tablosu."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

YOL = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_karsilastir.py"
spec = importlib.util.spec_from_file_location("benchmark_karsilastir", YOL)
karsilastirici = importlib.util.module_from_spec(spec)
spec.loader.exec_module(karsilastirici)


def _sonuc(surum, kapilar):
    return {"surum": surum, "kapilar": kapilar}


def test_karsilastirma_tablosu_fark_ve_durum_degisimini_gosterir(tmp_path):
    eski = _sonuc("v3.19.0", {
        "synthetic_qa": {"durum": "gecti", "saniye": 100.0},
        "fusion": {"durum": "atlandi", "saniye": 50.0},
    })
    yeni = _sonuc("v3.20.0", {
        "synthetic_qa": {"durum": "gecti", "saniye": 125.0},
        "fusion": {"durum": "gecti", "saniye": 40.0},
    })
    eski_yolu = tmp_path / "eski.json"
    yeni_yolu = tmp_path / "yeni.json"
    cikti = tmp_path / "tablo.md"
    eski_yolu.write_text(json.dumps(eski), encoding="utf-8")
    yeni_yolu.write_text(json.dumps(yeni), encoding="utf-8")

    assert karsilastirici.main(
        ["--onceki", str(eski_yolu), "--guncel", str(yeni_yolu),
         "--cikti", str(cikti)]
    ) == 0

    tablo = cikti.read_text(encoding="utf-8")
    assert "| Kapı | v3.19.0 | v3.20.0 | Fark | Durum |" in tablo
    assert "| synthetic_qa | 100.0 sn | 125.0 sn | +25.0 sn (+25.0%) | gecti |" in tablo
    assert "| fusion | 50.0 sn | 40.0 sn | -10.0 sn (-20.0%) | atlandi → gecti |" in tablo


def test_yeni_kapi_ve_eksik_sure_tabloda_guvenli(tmp_path, capsys):
    eski = _sonuc("eski", {"synthetic_qa": {"durum": "gecti", "saniye": 10.0}})
    yeni = _sonuc("yeni", {
        "synthetic_qa": {"durum": "gecti"},
        "yeni_kapi": {"durum": "gecti", "saniye": 7.0},
    })
    eski_yolu = tmp_path / "eski.json"
    yeni_yolu = tmp_path / "yeni.json"
    eski_yolu.write_text(json.dumps(eski), encoding="utf-8")
    yeni_yolu.write_text(json.dumps(yeni), encoding="utf-8")

    assert karsilastirici.main(
        ["--onceki", str(eski_yolu), "--guncel", str(yeni_yolu)]
    ) == 0
    tablo = capsys.readouterr().out
    assert "| synthetic_qa | 10.0 sn | — | — | gecti |" in tablo
    assert "| yeni_kapi | — | 7.0 sn | — | — → gecti |" in tablo


def test_bozuk_json_hata_verir(tmp_path):
    bozuk = tmp_path / "bozuk.json"
    bozuk.write_text("[1, 2]", encoding="utf-8")
    try:
        karsilastirici._yukle(bozuk)
    except ValueError as exc:
        assert "JSON nesnesi" in str(exc)
    else:
        raise AssertionError("bozuk JSON hata vermeliydi")
