"""aday-36 bellek paketi pinleri: BaytLRU, RepetitionDetector tampon-sınırı,
ölü WidgetPool kaldırımı, render-cache örnek-düzeyli bayt-bütçeli LRU.

Dış-rapor (bellek-analizi) doğrulaması sonrası onaylanan üç düşük-riskli yama;
davranış-görünümü değişmez (önbellek-hit/eviction ve tekrar-tespiti aynı).
"""
from __future__ import annotations

from pathlib import Path

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app

REPO_KOK = Path(__file__).resolve().parents[1]


# ── BaytLRU ──────────────────────────────────────────────

def test_bayt_lru_butce_asinca_en_eski_kullanilmayan_duser():
    lru = aux.BaytLRU(250)
    lru.put("a", "x" * 100)
    lru.put("b", "y" * 100)
    assert lru.get("a") == "x" * 100  # a tazelendi → b en eski kullanılmayan
    lru.put("c", "z" * 100)
    assert "b" not in lru
    assert "a" in lru and "c" in lru
    assert len(lru) == 2


def test_bayt_lru_hit_yenilik_tazeler_ve_temizle_bosaltir():
    lru = aux.BaytLRU(120)
    lru.put("a", "1" * 50)
    lru.put("b", "2" * 50)
    lru.get("b")
    lru.put("c", "3" * 50)
    assert "a" not in lru and "b" in lru  # b tazelendiği için a düştü
    lru.temizle()
    assert len(lru) == 0
    assert lru.get("b") is None


def test_bayt_lru_tek_giri_butceyi_asarsa_kendini_tutar():
    lru = aux.BaytLRU(10)
    lru.put("buyuk", "a" * 500)
    # tek giriş bütçeyi aşsa bile tutulur (while döngüsü en az bir öğe bırakır)
    assert "buyuk" in lru
    assert lru.get("buyuk") == "a" * 500


# ── RepetitionDetector: sınırlı tampon, tespit sağlam ────

def test_repetition_tamponu_300_karakterle_sinirli():
    rd = app.RepetitionDetector()
    for _ in range(200):
        rd.is_repeating("abcdef ")
    assert len(rd._text_buffer) <= 300


def test_repetition_tespiti_sinirli_tamponla_da_calisir():
    rd = app.RepetitionDetector()
    sonuc = False
    for _ in range(60):
        sonuc = rd.is_repeating("la ")
    assert sonuc is True  # döngü-yakalama davranışı korunur


def test_repetition_normal_cesitli_akis_tetiklemez():
    rd = app.RepetitionDetector()
    kelimeler = ["kitap", "çay", "deniz", "orman", "gökyüzü", "yol"]
    for i in range(120):
        assert rd.is_repeating(kelimeler[i % 6] + str(i // 6) + " ") is False


# ── Ölü WidgetPool kaldırımı + render-cache biçimi (kaynak-pinleri) ──

def test_olu_widget_pool_mekanizmasi_tamamen_kaldirildi():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    for yok in ("class WidgetPool", "widget_pool", "_periodic_cleanup",
                "_cleanup_after_id", "MAX_WIDGET_POOL_SIZE",
                "WIDGET_CLEANUP_INTERVAL_MS"):
        assert yok not in src, f"kalan referans: {yok}"


def test_render_cache_ornek_duzeyli_bayt_lru_biçiminde():
    msrc = (REPO_KOK / "src" / "merged_auxiliary_modules.py").read_text(encoding="utf-8")
    assert "class BaytLRU" in msrc
    assert "self._render_cache = BaytLRU(" in msrc
    # eski sınıf-düzeyi / sayı-sınırlı biçim kalıntısı yok:
    assert "_render_cache: dict[tuple[str, int, float], str] = {}" not in msrc
    assert "_CACHE_MAX = 30" not in msrc
    # kapanışta temizleniyor:
    assert "self._render_cache.temizle()" in msrc
