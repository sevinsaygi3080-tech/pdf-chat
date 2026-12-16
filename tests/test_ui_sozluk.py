"""Sözlük (pdfchat_ui_text) tümleşiklik testleri.

Aday-165+ yerelleştirme zincirini sabitler:
- P1: her anahtarın tr/en/de metni eksiksiz; başka dil anahtarı yok.
- P2: tr/en/de metinlerindeki {yer_tutucu} kümeleri birebir eşleşir.
- P3: bilinmeyen anahtar/dil düşüşleri (anahtar aynen; en→tr) çalışır.
- P4: uygulama kodundaki _ui_metin(...) literal anahtarları sözlükte var.
- P5: _set_status ikinci argümanı düz metin değil, sözlükten gelir.
"""

import ast
import pathlib
import re

from pdfchat_ui_text import METINLER, metin, ui_dil_oku

# --------------------------------------------------------------------------- P1


def test_p1_anahtar_paritesi():
    """Her anahtar tam olarak {'tr','en','de'} üçlüsünü taşımalı; boş olmamalı."""
    assert METINLER, "sözlük boş olamaz"
    for anahtar, satir in METINLER.items():
        assert set(satir.keys()) == {"tr", "en", "de"}, (
            f"{anahtar}: dil anahtarları {sorted(satir)}")
        for dil in ("tr", "en", "de"):
            deger = satir[dil]
            assert isinstance(deger, str) and deger.strip(), f"{anahtar}/{dil}: boş metin"


def test_p1_anahtar_bicimi():
    """Anahtarlar sıfır boşluklu olmalı (çağrı noktalarıyla birebir eşleşme)."""
    for anahtar in METINLER:
        assert anahtar == anahtar.strip(), f"{anahtar!r}: baş/son boşluk"


# --------------------------------------------------------------------------- P2

_YER_TUTUCU = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def test_p2_yer_tutucu_paritesi():
    """tr, en ve de metinleri aynı {yer_tutucu} kümesini kullanmalı."""
    diller = ("tr", "en", "de")
    for anahtar, satir in METINLER.items():
        kumeler = {d: set(_YER_TUTUCU.findall(satir[d])) for d in diller}
        assert kumeler["tr"] == kumeler["en"] == kumeler["de"], (
            f"{anahtar}: " + " | ".join(f"{d}={sorted(k)}" for d, k in kumeler.items())
        )


# --------------------------------------------------------------------------- P3


def test_p3_bilinmeyen_anahtar_aynen_doner():
    assert metin("tr", "böyle_bir_anahtar_yok") == "böyle_bir_anahtar_yok"


def test_p3_bilinmeyen_dil_tr_duser():
    """'fr', boş, None gibi değerler tr'ye düşer (ui_dil_oku ile aynı yol)."""
    for dil in ("fr", "", None, 42):
        assert metin(dil, "hazir") == "Hazır"


def test_p3_de_metinleri_sozlukten():
    """de dili tam bir sözlük dilidir; eksikte tr'ye düşer."""
    assert metin("de", "hazir") == "Bereit"
    assert metin("DE", "gonder") == "Senden  ➤"
    assert metin("de", "böyle_bir_anahtar_yok") == "böyle_bir_anahtar_yok"


def test_p3_ui_dil_oku_dallari():
    assert ui_dil_oku("en") == "en"
    assert ui_dil_oku(" EN ") == "en"          # boşluk + büyük harf
    assert ui_dil_oku("en-US") == "en"         # ön-ek
    assert ui_dil_oku("de") == "de"
    assert ui_dil_oku(" Deutsch ") == "de"
    assert ui_dil_oku("de-AT") == "de"
    for deger in (None, "", "tr", "TR", "fr", 42):
        assert ui_dil_oku(deger) == "tr"


# --------------------------------------------------------------------------- P4

_UYGULAMA = pathlib.Path(__file__).resolve().parents[1] / "src" / "pdf_chat_app_v44.py"
_CAGRI = re.compile(r"_ui_metin\(\s*(?:[\w\.]+\(\))?\s*,\s*(['\"])([A-Za-z0-9_]+)\1")


def test_p4_cagri_anahtarlari_sozlukte():
    """pdf_chat_app_v44 içindeki _ui_metin(dil, "literal") anahtarları sözlükte olmalı."""
    kaynak = _UYGULAMA.read_text(encoding="utf-8")
    bulunan = {m.group(2) for m in _CAGRI.finditer(kaynak)}
    # Regex'in sahnenin gerçek kullanımını gördüğünden emin ol: eşiği koru.
    assert len(bulunan) >= 30, f"literal çağrı bulunamadı; kalıp eski olabilir ({len(bulunan)})"
    eksik = sorted(bulunan - set(METINLER))
    assert not eksik, f"sözlükte olmayan çağrı anahtarları: {eksik}"


# --------------------------------------------------------------------------- P5

def test_p5_durum_satirinda_sabit_metin_yok():
    """_set_status ikinci argümanı düz metin olamaz; sözlükten gelmeli."""
    kaynak = _UYGULAMA.read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    kotu = []
    for node in ast.walk(agac):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "_set_status" and len(node.args) >= 2):
            arg = node.args[1]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                kotu.append((node.lineno, arg.value[:60]))
    assert not kotu, f"sabit durum metni sözlüğe taşınmalı: {kotu}"
