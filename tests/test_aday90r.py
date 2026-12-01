"""aday-90r: tema-main'e (DIŞ-ANALİZ-12 "tema-modül-seviyesi" maddesi).

Eskiden modül-import'unda: settings-okuma + 4 adet "THEME DEBUG" log.spam
(debug-kalıntısı) + ctk.set_appearance_mode() — her import (testler dahil)
global customtkinter durumunu değiştiriyordu. Palet (C) modül-düzeyinde
KALMAK ZORUNDA (sınıflar/testler global C'yi kullanır; C'siz import
imkânsız). Yama: appearance _tema_uygula()'ya taşındı, main() çağırır;
spam sadeleştirildi ("Tema: %s" tek-log).
"""
import ast
import pathlib

import pytest

app = pytest.importorskip("pdf_chat_app_v44")

SRC_YOLU = (pathlib.Path(__file__).resolve().parents[1] / "src"
            / "pdf_chat_app_v44.py")
SRC = SRC_YOLU.read_text(encoding="utf-8")
AGAC = ast.parse(SRC)


def _modul_duzeyi_appearance_cagrilari() -> list[str]:
    """Module-düğümünün DOĞRUDAN çocukları arasında set_appearance_mode çağrısı.

    Fonksiyon/Class tanımlarının GÖVDESİ modül-düzeyi sayılmaz (yürütülmesi
    çağrıya bağlı); yalnız modül-seviyesi ifadeler (import anında koşan) taranır.
    """
    bulgular: list[str] = []
    for dugum in AGAC.body:
        if isinstance(dugum, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue  # tanım-içindeki-çağrılar modül-düzeyi değil
        for alt in ast.walk(dugum):
            if (isinstance(alt, ast.Call)
                    and isinstance(alt.func, ast.Attribute)
                    and alt.func.attr == "set_appearance_mode"):
                bulgular.append(ast.dump(alt)[:80])
    return bulgular


def test_90r_appearance_modul_duzeyinde_degil():
    # AST-kanıtı: modül-düzeyinde (fonksiyon-gövdesi-hariç) appearance-çağrısı-YOK
    assert _modul_duzeyi_appearance_cagrilari() == []
    # çağrı _tema_uygula gövdesinde
    b0 = SRC.index("def _tema_uygula")
    b1 = SRC.index("\ndef ", b0 + 10)
    govde = SRC[b0:b1]
    assert "ctk.set_appearance_mode(_saved_theme)" in govde
    # palet-modül-düzeyinde-KALIR (sınıflar/testler-global-C)
    assert 'C = C_LIGHT if _saved_theme == "light" else C_DARK' in SRC


def test_90r_main_tema_uygular():
    b0 = SRC.index("def main() -> None:")
    son = SRC.find("\ndef ", b0 + 10)
    govde = SRC[b0:son if son != -1 else len(SRC)]
    assert "_tema_uygula()" in govde


def test_90r_theme_debug_spam_gitti():
    assert "THEME DEBUG" not in SRC
    assert 'log.info("Tema: %s", _saved_theme)' in SRC


def test_90r_tema_uygula_cagrisi(monkeypatch):
    yakalanan: list[str] = []
    monkeypatch.setattr(app.ctk, "set_appearance_mode",
                        lambda mod: yakalanan.append(mod))
    app._tema_uygula()
    assert yakalanan == [app._saved_theme]
    assert app._saved_theme in ("dark", "light")
