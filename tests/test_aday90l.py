"""aday-90l: model-kimlik-hijyeni (DIŞ-ANALİZ-12 küçük-yamalar).

İki-yama-(kullanıcı-onaylı-sıra-1+2):
1) Groq-öneri-metinleri: iki-yerde-qwen3.6-27b-yazıyordu; Groq-14.09.2026'da
   qwen3.6-27b'yi-kapatıp-qwen3.8-27b'yi-getirdi → öneriler-3.8'e-çekildi
   (model-LİSTESİ-zaten-doğruydu; yalnız-öneri-metinleri-bayattı).
2) Cohere-"models": deprecated-ID'ler-(command-r-plus/command-r/command/
   command-light; 15.09.2025-deprecated, kapanış-tarihi-"atanacak")-listeden
   çıkarıldı; COHERE_MODEL_LIMITS-AYNEN-KALIR → eski-kayıtlı-değerlerin
   limit-hesapları-bozulmaz.
Ek-kanıt-notu: on_retry-callback'i-call_api'ye-taşınıyor-ama-call_api
gövdesinde-kullanılmıyor-(6280-6285-üç-provider-çağrısına-da-geçmiyor) →
tetiklenmeyen-ölü-parametre; yaması-ayrı-iş-(90l-kapsamı-değil).
"""
import pathlib

import pytest

from pdfchat_ui_text import METINLER

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src"
       / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


def test_90l_qwen_oneri_38():
    # liste+limit+bilgi-tablosu+404-notu 3.8; sözlükteki öneri üç dilde de 3.8
    assert SRC.count("qwen/qwen3.8-27b") == 4
    kaldirildi = METINLER["model_bilgisi_kaldirildi"]
    assert all("qwen/qwen3.8-27b" in kaldirildi[d] for d in ("tr", "en", "de"))
    # bayat öneri tamamen yok
    assert SRC.count("qwen/qwen3.6") == 0


def test_90l_cohere_modeller_daraldi_limitler_kaldi():
    # MODELS listesi: yalnız iki canlı ID + aday-90l gerekçe-yorumu
    assert SRC.count('"command-a-03-2025",  # 256k token') == 1
    assert SRC.count('"c4ai-aya-expanse-32b",  # 8k token - kısa belgeler için\n        ],') == 1
    for eski_id in ("command-r-plus", "command-r", "command-light"):
        assert SRC.count(f'"{eski_id}",  #') == 0  # MODELS'ten çıktı
    assert SRC.count('"command",  #') == 0
    # LIMITS AYNEN KALDI (eski kayıt-koruma)
    assert SRC.count('"command-r-plus": 128000,') == 1
    assert SRC.count('"command-r": 128000,') == 1
    assert SRC.count('"command": 4096,') == 1
    assert SRC.count('"command-light": 4096,') == 1
    assert SRC.count('"command-a-03-2025": 256000,') == 1
    assert SRC.count('"c4ai-aya-expanse-32b": 8192,') == 1
    # gerekçe-yorumu tek-yerde
    assert SRC.count("aday-90l (DIŞ-ANALİZ-12)") == 1
