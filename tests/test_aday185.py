"""aday-185: performans-regresyon ölçümü pin'leri.

Ölçümün kendisi (benchmark_performans.py --gate) ci_yerel [4/5]'te; bu pin'ler
ölçüm-araçının determinizmini ve eşik-makinasını sabitler (indeks-kurma
pin'lenmez — zaman-bağımlı, benchmark'ın kendi işi).
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

_KOK = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "_benchmark_performans", _KOK / "tests" / "benchmark_performans.py")
bp = importlib.util.module_from_spec(_spec)
sys.modules["_benchmark_performans"] = bp
_spec.loader.exec_module(bp)


def test_derlem_deterministik_ve_boyut():
    a = bp.derlem_uret()
    b = bp.derlem_uret()
    assert a == b                      # iki çağrı birebir aynı
    assert a.count("\f") == bp.KITAP * bp.SAYFA - 1   # 1000 sayfa
    assert "--- Sayfa 1 ---" in a
    # Türkçe-içerik güvencesi: havuz kelimeleri gerçekte geçiyor
    assert "fındık" in a and "hasat" in a


def test_sorgular_adet_ve_bicim():
    sorular = bp.sorgular_uret()
    assert len(sorular) == bp.SORGU == 40
    assert all(s.endswith("?") for s in sorular)
    assert len(set(sorular)) == len(sorular)          # tekil


def test_esik_makina_asimi_raporlar():
    olcum = {"indeks_saniye": 99.0, "sorgu_ort_ms": 0.5,
             "sorgu_p95_ms": 1.0, "bellek_mb": 4.0}
    asim = bp.esikleri_degerlendir(olcum)
    assert len(asim) == 1 and "indeks_saniye" in asim[0]
    assert bp.esikleri_degerlendir(
        {"indeks_saniye": 1.0, "sorgu_ort_ms": 1.0,
         "sorgu_p95_ms": 1.0, "bellek_mb": 8.0}) == []


def test_esikler_gevsek_ama_anlamli():
    # Baseline (2026-12-17): 2,51 s / 1,5 ms / 4,7 ms / 8 MB.
    # Eşikler baseline'ın ~3-4×'ü; fallback-swap sorgu-ort'ta yakalanır
    # (yedek-yol 200-sayfada bile 4,6 ms — 1000-sayfada eşik-üstü olur).
    assert bp.ESIKLER["indeks_saniye"] == 8.0
    assert bp.ESIKLER["sorgu_ort_ms"] == 5.0
    assert bp.ESIKLER["sorgu_p95_ms"] == 20.0
    assert bp.ESIKLER["bellek_mb"] == 25.0
