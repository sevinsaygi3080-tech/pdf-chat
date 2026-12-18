"""aday-182: tokenleştirme tutarlılık denetimi — birleşim testi.

Depoda Türkçe küçültme/tokenize noktaları vardır: BM25 `_tokenize`
(v44:11993 + merged:2241, aday-175/176 OCR katlamalı), soru-tipi
desenleri (tr_lower), history_search (tr_lower + aday-182 OCR
katlaması), puanlayıcı özellikleri (aday-182 tr_lower — çıl `.lower()`
İ'yi 'i̇'ye bölüp neden_isareti desenini kırıyordu), TurkishNormalizer
(aday-182 katlama — aday-175 ile kırılan BM25-paritesi). Bu test
adversarial alfabeyle noktaların mutabakatını pin'ler.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdfchat_bm25_compat import OCR_KATLAMA
from pdfchat_history_search import find_in_messages, make_snippet
from merged_auxiliary_modules import TurkishLemmatizer, TurkishNormalizer, tr_lower
import pdfchat_ogrenen_puanlayici as op


# ── tr_lower adversarial alfabe ──────────────────────────────────────

def test_tr_lower_adversarial_alfabe():
    assert tr_lower("FINDIK") == "fındık"        # I → ı (İngilizce değil)
    assert tr_lower("İZMİR") == "izmir"          # İ → i, birleşik-nokta YOK
    assert tr_lower("IĞDIR") == "ığdır"
    for b in "İIŞĞÇÖÜ":
        k = tr_lower(b)
        assert len(k) == 1 and "\u0307" not in k  # tek harf, i̇ bölünmesi yok


# ── OCR katlaması: 1:1 ve kanonik çiftler ────────────────────────────

def test_ocr_katlama_uzunluk_korur():
    for s in ("fındık", "İZMİR", "2021", "6B4", "yağ"):
        assert len(s.translate(OCR_KATLAMA)) == len(s)  # konum haritası güvencesi


def test_ocr_katlama_kanonik_ciftler():
    # Aday-175/176 sözleşmesi: karışım sınıfı tek kanonik karaktere iner.
    # Katlama tr_lower SONRASI kök çıktısında çalışır (boru-hattı sırası).
    katla = lambda s: tr_lower(s).translate(OCR_KATLAMA)
    assert katla("fındık") == katla("findık")
    assert katla("yağ") == katla("yag")
    assert katla("2021") == katla("2O2l")
    assert katla("6B4") == katla("6b4")


# ── history_search: OCR-karışıklığı içeriği bulunur ──────────────────

def test_history_ocr_karisikligi_bulur():
    mesajlar = [{"content": "2024'te Findık hasadı 2O2l'de zirveydi."}]
    assert find_in_messages(mesajlar, "Fındık") == [(0, 1, 8)]  # aday-182 öncesi []
    assert find_in_messages(mesajlar, "2021") == [(0, 1, 22)]   # OCR '2O2l'


def test_history_pozisyon_haritasi_hizali():
    content = "İZMİR'de Findık hasadı."
    mesajlar = [{"content": content}]
    hits = find_in_messages(mesajlar, "izmir")
    assert hits and hits[0][2] == 0
    snippet = make_snippet(content, hits[0][2], 5)
    assert "İZMİR" in snippet  # özgün yüzey korunur (aday-10 sözleşmesi)


# ── puanlayıcı: neden_isareti Türkçe küçültmeyle ─────────────────────

def _sinif():
    class _A:
        kokler = ["x"]
        tip = None
    return _A()


def test_puanlayici_neden_isareti_buyuk_harf():
    # aday-182 öncesi 'İ'li yüzeyler çıl .lower() yüzünden 0.0 üretiyordu.
    assert op.ozellikler("BU NEDENİYLE plan gecikti.", _sinif(), 1.0, 0.5)[8] == 1.0
    assert op.ozellikler("GECİKME DOLAYI iptal.", _sinif(), 1.0, 0.5)[8] == 1.0
    assert op.ozellikler("bu nedenle gecikti.", _sinif(), 1.0, 0.5)[8] == 1.0  # kontrol


# ── TurkishNormalizer: BM25 kök-uzayı paritesi ───────────────────────

def test_turkisnormalizer_bm25_paritesi():
    norm = TurkishNormalizer(TurkishLemmatizer())
    assert norm.tokenize("fındık") == ["findik"]      # aday-182 öncesi ['fındık']
    assert norm.tokenize("yağ") == ["yag"]
    assert norm.tokenize("2021") == ["bobl"]  # aday-196: 2→b genişlemesi
    # Karadeniz vakası: '6B4'/'6b4' iki yüzey tek köke iner.
    assert norm.tokenize("6B4") == norm.tokenize("6b4") == ["bb4"]
