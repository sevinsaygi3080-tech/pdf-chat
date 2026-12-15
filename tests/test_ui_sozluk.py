"""Sözlük (pdfchat_ui_text) tümleşiklik testleri.

Aday-165+ yerelleştirme zincirini sabitler:
- P1: her anahtarın tr ve en metni eksiksiz; başka dil anahtarı yok.
- P2: tr ve en metinlerindeki {yer_tutucu} kümeleri birebir eşleşir.
- P3: bilinmeyen anahtar/dil düşüşleri (anahtar aynen; en→tr) çalışır.
- P4: uygulama kodundaki _ui_metin(...) literal anahtarları sözlükte var.
"""

import pathlib
import re

from pdfchat_ui_text import METINLER, metin, ui_dil_oku

# --------------------------------------------------------------------------- P1


def test_p1_anahtar_paritesi():
    """Her anahtar tam olarak {'tr','en'} ikilisini taşımalı; boş olmamalı."""
    assert METINLER, "sözlük boş olamaz"
    for anahtar, satir in METINLER.items():
        assert set(satir.keys()) == {"tr", "en"}, f"{anahtar}: dil anahtarları {sorted(satir)}"
        for dil in ("tr", "en"):
            deger = satir[dil]
            assert isinstance(deger, str) and deger.strip(), f"{anahtar}/{dil}: boş metin"


def test_p1_anahtar_bicimi():
    """Anahtarlar sıfır boşluklu olmalı (çağrı noktalarıyla birebir eşleşme)."""
    for anahtar in METINLER:
        assert anahtar == anahtar.strip(), f"{anahtar!r}: baş/son boşluk"


# --------------------------------------------------------------------------- P2

_YER_TUTUCU = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def test_p2_yer_tutucu_paritesi():
    """tr ve en metinleri aynı {yer_tutucu} kümesini kullanmalı."""
    for anahtar, satir in METINLER.items():
        tr_kume = set(_YER_TUTUCU.findall(satir["tr"]))
        en_kume = set(_YER_TUTUCU.findall(satir["en"]))
        assert tr_kume == en_kume, (
            f"{anahtar}: tr={sorted(tr_kume)} en={sorted(en_kume)}"
        )


# --------------------------------------------------------------------------- P3


def test_p3_bilinmeyen_anahtar_aynen_doner():
    assert metin("tr", "böyle_bir_anahtar_yok") == "böyle_bir_anahtar_yok"


def test_p3_bilinmeyen_dil_tr_duser():
    """'de', boş, None gibi değerler tr'ye düşer (ui_dil_oku ile aynı yol)."""
    for dil in ("de", "", None, 42):
        assert metin(dil, "hazir") == "Hazır"


def test_p3_ui_dil_oku_dallari():
    assert ui_dil_oku("en") == "en"
    assert ui_dil_oku(" EN ") == "en"          # boşluk + büyük harf
    assert ui_dil_oku("en-US") == "en"         # ön-ek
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
