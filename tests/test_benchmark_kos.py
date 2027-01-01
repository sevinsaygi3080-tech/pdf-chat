"""Benchmark koşucusu: süre sınırı, sürdürme ve atlanan kapı."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

YOL = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_kos.py"
spec = importlib.util.spec_from_file_location("benchmark_kos", YOL)
kosucu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kosucu)


def test_sure_siniri_surdurme_ve_atlanan(tmp_path, monkeypatch):
    kodlar = {"a": "print('GATE OK')", "b": "print('ATLANDI')",
              "c": "import time; time.sleep(30)"}
    kosulan = []

    def komut(ad):
        kosulan.append(ad)
        return [sys.executable, "-c", kodlar[ad]]

    monkeypatch.setattr(kosucu, "KAPILAR", tuple(kodlar))
    monkeypatch.setattr(kosucu, "komut", komut)
    monkeypatch.setattr(sys, "argv", ["x", "--cikti", str(tmp_path), "--sinir", "3"])

    assert kosucu.main() == 1
    kapilar = json.loads((tmp_path / "sonuc.json").read_text())["kapilar"]
    assert [kapilar[k]["durum"] for k in "abc"] == ["gecti", "atlandi", "sure_doldu"]

    kosulan.clear()
    kodlar["b"] = kodlar["c"] = "print('GATE OK')"
    assert kosucu.main() == 0
    assert kosulan == ["b", "c"]


def test_tum_kapilar_atlandiysa_basarisiz(tmp_path, monkeypatch):
    monkeypatch.setattr(kosucu, "KAPILAR", ("a",))
    monkeypatch.setattr(
        kosucu, "komut", lambda ad: [sys.executable, "-c", "print('ATLANDI')"]
    )
    monkeypatch.setattr(sys, "argv", ["x", "--cikti", str(tmp_path), "--sinir", "3"])

    assert kosucu.main() == 1
    kapilar = json.loads((tmp_path / "sonuc.json").read_text())["kapilar"]
    assert kapilar["a"]["durum"] == "atlandi"


def test_gecen_logdaki_aciklama_atlandi_sayilmaz():
    assert not kosucu._atlandi_mi(
        "Çapalar doğrulandı. USB'deki kitaplar takılı değilse ATLANDI."
    )
    assert kosucu._atlandi_mi("ATLANDI (gate-onbellek-ister): önbellek soğuk")
    assert kosucu._atlandi_mi("FUSION KAPISI ATLANDI — vektör önbelleği soğuk")


def test_gate_ok_varsa_kismi_atlandi_kapiyi_dusurmez(tmp_path, monkeypatch):
    gunluk = tmp_path / "a.log"
    monkeypatch.setattr(kosucu, "komut", lambda ad: ["x"])

    def sahte_calistir(_komut, _env, yol, _sinir):
        yol.write_text(
            "ATLANDI: kitap1 — PDF bulunamadı\nGATE OK — tüm eşikler sağlanıyor.",
            encoding="utf-8",
        )
        return "gecti"

    monkeypatch.setattr(kosucu, "_calistir", sahte_calistir)
    assert kosucu.kos("a", 5, gunluk)["durum"] == "gecti"
