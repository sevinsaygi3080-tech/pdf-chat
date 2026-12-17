"""i18n bütünlük tarayıcısı.

Sözlük satırlarını (tr/en/de, boş metin, yer tutucu paritesi) ve
pdf_chat_app_v44 içindeki `_ui_metin(..., "anahtar")` çağrılarının
sözlükte karşılığı olup olmadığını denetler. Eksik/bozuk durumda
sıfırdan farklı çıkış kodu döndürür; kullanılmayan/dinamik anahtarları
ve sabit widget metinlerini yalnız bilgi olarak raporlar.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import re
import sys

KOK = pathlib.Path(__file__).resolve().parents[1]
SOZLUK_YOLU = KOK / "src" / "pdfchat_ui_text.py"
KAYNAK_YOLU = KOK / "src" / "pdf_chat_app_v44.py"
DILLER = {"tr", "en", "de"}
YER_TUTUCU = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def metinler_yukle(yol: pathlib.Path = SOZLUK_YOLU) -> dict:
    spec = importlib.util.spec_from_file_location("_i18n_sozluk", yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.METINLER


def sozluk_hatalari(metinler: dict) -> list[str]:
    hatalar: list[str] = []
    for anahtar, satir in metinler.items():
        if anahtar != anahtar.strip():
            hatalar.append(f"{anahtar!r}: baş/son boşluk")
        if not isinstance(satir, dict) or set(satir) != DILLER:
            hatalar.append(f"{anahtar}: dil anahtarları {sorted(satir) if isinstance(satir, dict) else satir!r}")
            continue
        for dil in sorted(DILLER):
            if not isinstance(satir[dil], str) or not satir[dil].strip():
                hatalar.append(f"{anahtar}/{dil}: boş metin")
        kumeler = {d: set(YER_TUTUCU.findall(satir[d])) for d in DILLER
                   if isinstance(satir[d], str)}
        if len(kumeler) == len(DILLER) and len(set(map(frozenset, kumeler.values()))) > 1:
            hatalar.append(f"{anahtar}: yer tutucu uyuşmazlığı {kumeler}")
    return hatalar


def kaynak_taramasi(kaynak: str, metinler: dict) -> dict:
    agac = ast.parse(kaynak)
    kullanilan: set[str] = set()
    dinamik: list[tuple[int, str]] = []
    sabit_metinler: list[tuple[int, str]] = []
    for dugum in ast.walk(agac):
        if not isinstance(dugum, ast.Call):
            continue
        isim = (dugum.func.id if isinstance(dugum.func, ast.Name)
                else dugum.func.attr if isinstance(dugum.func, ast.Attribute) else "")
        if isim in ("_ui_metin", "metin") and len(dugum.args) >= 2:
            arg = dugum.args[1]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                kullanilan.add(arg.value)
            else:
                dinamik.append((dugum.lineno, ast.unparse(arg)))
        for kw in dugum.keywords:
            if (kw.arg in ("text", "title", "placeholder_text")
                    and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)
                    and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{2,}", kw.value.value)):
                sabit_metinler.append((dugum.lineno, kw.value.value))
    return {
        "eksik": sorted(kullanilan - set(metinler)),
        "kullanilan": kullanilan,
        "kullanilmayan": sorted(set(metinler) - kullanilan),
        "dinamik": dinamik,
        "sabit_metinler": sabit_metinler,
    }


def tarama(kaynak_yolu: pathlib.Path = KAYNAK_YOLU,
           sozluk_yolu: pathlib.Path = SOZLUK_YOLU) -> dict:
    metinler = metinler_yukle(sozluk_yolu)
    kaynak = pathlib.Path(kaynak_yolu).read_text(encoding="utf-8")
    sonuc = kaynak_taramasi(kaynak, metinler)
    sonuc["sozluk_hatalari"] = sozluk_hatalari(metinler)
    return sonuc


def main() -> int:
    sonuc = tarama()
    hatalar = list(sonuc["sozluk_hatalari"])
    hatalar.extend(f"sözlükte yok: {k}" for k in sonuc["eksik"])
    if hatalar:
        print("i18n TARAMA: HATA")
        for h in hatalar:
            print("  -", h)
        return 1
    print(f"i18n TARAMA: OK ({len(sonuc['kullanilan'])} anahtar kullanımda, "
          f"{len(sonuc['kullanilmayan'])} kullanılmayan, "
          f"{len(sonuc['dinamik'])} dinamik, "
          f"{len(sonuc['sabit_metinler'])} sabit widget metni)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
