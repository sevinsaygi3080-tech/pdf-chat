from pathlib import Path

import importlib.util

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "gizli_anahtar_tara.py"


def _mod():
    spec = importlib.util.spec_from_file_location("gizli_anahtar_tara", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_temiz_dizin_bos_doner(tmp_path):
    (tmp_path / "a.txt").write_text("merhaba\n", encoding="utf-8")
    assert _mod().tara(tmp_path) == []


def test_github_token_yakalanir(tmp_path):
    (tmp_path / "x.txt").write_text("token=ghp_BBBBBBBBBBBBBBBBBBBB\n", encoding="utf-8")
    bulgular = _mod().tara(tmp_path)
    assert len(bulgular) == 1
    assert "ANAHTAR:" in bulgular[0]
    assert ":1" in bulgular[0]


def test_gizli_dosya_yakalanir(tmp_path):
    (tmp_path / "settings.toml").write_text("x=1\n", encoding="utf-8")
    bulgular = _mod().tara(tmp_path)
    assert any("GİZLİ DOSYA" in b for b in bulgular)


def test_izinli_ornek_token_yoksayilir(tmp_path):
    (tmp_path / "x.txt").write_text("token=ghp_AAAAAAAAAAAAAAAAAAAA\n", encoding="utf-8")
    assert _mod().tara(tmp_path) == []
