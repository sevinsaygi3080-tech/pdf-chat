"""aday-213: genişletilmiş gizli anahtar taraması ve değer-sızdırmama sözleşmesi.

Sağlayıcı paneli anahtarları (Groq/OpenRouter/NVIDIA) ve önek-siz genel
atanmalar artık yakalanır. Tarama çıktısı eşleşen değeri ASLA yazdırmaz;
yalnız dosya:satır ve desen bildirir.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "gizli_anahtar_tara", ROOT / "scripts" / "gizli_anahtar_tara.py")
assert _SPEC and _SPEC.loader
_tara = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_tara)

# Sentetik, geçersiz örnekler (gerçek anahtar değeri içermez)
_ORNEKLER = [
    ("gsk_" + "A" * 30, "Groq"),
    ("sk-or-v1-" + "B" * 32, "OpenRouter"),
    ("nvapi-" + "C" * 32, "NVIDIA"),
    ("sk-proj-" + "D" * 32, "OpenAI proj"),
    ('api_key = "' + "E" * 32 + '"', "genel atama"),
    ("ghp_" + "F" * 24, "GitHub PAT"),
]


def test_yeni_saglayici_desenkleri_yakalar(tmp_path: Path):
    for deger, _etiket in _ORNEKLER:
        dosya = tmp_path / "ornek.txt"
        dosya.write_text(f"satir=1\nkey={deger}\n", encoding="utf-8")
        bulgular = _tara.tara(tmp_path)
        assert len(bulgular) == 1, (deger[:8], bulgular)
        assert "ANAHTAR: ornek.txt:2" in bulgular[0]


def test_tara_ciktisi_anahtar_degerini_sizdirmaz(tmp_path: Path):
    deger = "gsk_" + "Z" * 30
    (tmp_path / "gizli.txt").write_text(f"key = {deger}\n", encoding="utf-8")
    for bulgu in _tara.tara(tmp_path):
        assert deger not in bulgu
        assert "Z" * 20 not in bulgu


def test_izinli_ornek_ve_tests_dizini_atlanir(tmp_path: Path):
    (tmp_path / "izinli.txt").write_text("ghp_AAAAAAAAAAAAAAAAAAAA\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "fixture.txt").write_text("gsk_" + "A" * 30 + "\n", encoding="utf-8")
    assert _tara.tara(tmp_path) == []
