"""pdfchat_formul_atolyesi — aday-99: sınav-kitapçığı senaryosu (tamamen-yerel).

Amaç: sınav-soru-kitapçığı benzeri belge eklendiğinde, metindeki aritmetik
ifadeleri/eşitlikleri BULUR, güvenle DEĞERLENDİRİR, adım-adım YENİDEN
YAZAR (form-rewriting) ve AÇIKLAR (yöntem-notu).

- Ağ-erişimi YOKTUR (yerel-öncelik; aday-99 hook'u bu raporu üretince LLM
  isteği gönderilmez).
- Güvenlik: değerlendirme AST-izin-listesi ile (Add/Sub/Mult/Div/Pow/Mod/
  FloorDiv + Unary ±) — Name/Attribute/Call RED (eval-enjeksiyonu-kapalı);
  '**' üssü için |operand| ≤ 1e6 ve ifade-uzunluğu ≤ 160 sınırı.
- TR-biçimler: '1.234,56' binlik+ondalık, '%20' oran, '×' '÷' '√' '²'.
- Sınırlar (dürüst): cebirsel-basitleştirme (sympy) yok — değişkenli
  ifadeler SEMBOLİK modda açıklanır (değişken-listesi + öncelik-notu);
  genel-√(ifade) yok (yalnız √sayı).
"""
from __future__ import annotations

import ast
import re

__all__ = [
    "normalle", "formulleri_bul", "senaryo_raporu", "cozum", "rapor_metni",
    "senaryo_eslesme",
]

_IZIN_BINOP = {ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv}
_IZIN_UNARY = {ast.UAdd, ast.USub}

_FORMUL_SORU_RE = re.compile(
    r"formül|formul|hesapla|hesap\b|çöz|açıkla|denklem|kaç eder|"
    r"işlem|sınav|kitapçık|eq|solve", re.IGNORECASE)


def normalle(s: str) -> str:
    """Görüntü-ifadesi → değerlendirilebilir-Python-arith (TR-sayı/sembol)."""
    s = s.strip()
    s = s.replace("×", "*").replace("·", "*").replace("÷", "/")
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("²", "**2").replace("³", "**3").replace("^", "**")
    # TR-binlik ('1.234,56' / '2.500') — önce-binlik, sonra-ondalık
    s = re.sub(r"(\d{1,3}(?:\.\d{3})+)(?:,(\d+))?",
               lambda m: m.group(1).replace(".", "") +
               (("." + m.group(2)) if m.group(2) else ""), s)
    if s.count(",") == 1:
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    # oran: %20 / 20% → (20/100)
    s = re.sub(r"%\s*(\d+(?:\.\d+)?)", r"((\1)/100)", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"((\1)/100)", s)
    # √sayı → (sayı**0.5)
    s = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"((\1)**0.5)", s)
    return s


def _degerlendir(ifade_norm: str) -> tuple[float | None, list[str], str | None]:
    """AST-izin-listeli-güvenli-değerlendirme.
    Dönüş: (değer|None, değişkenler, hata). Değişken-varsa SEMBOLİK."""
    if len(ifade_norm) > 160:
        return None, [], "ifade-çok-uzun"
    try:
        agac = ast.parse(ifade_norm, mode="eval")
    except SyntaxError:
        return None, [], "söz-dizimi-hatası"
    degiskenler: list[str] = []
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.Expression):
            continue
        # ast.walk operatör-nodlarını DA ziyaret eder (Add/Div/Pow...) —
        # bunlar BinOp-DEĞİL; izin-listede-açıkça-geçir (aday-99-dersi).
        if isinstance(dugum, (*_IZIN_BINOP, *_IZIN_UNARY, ast.Load, ast.Store)):
            continue
        if isinstance(dugum, ast.Constant) and isinstance(dugum.value, (int, float)) \
                and not isinstance(dugum.value, bool):
            continue
        if isinstance(dugum, ast.BinOp) and type(dugum.op) in _IZIN_BINOP:
            continue
        if isinstance(dugum, ast.UnaryOp) and type(dugum.op) in _IZIN_UNARY:
            continue
        if isinstance(dugum, ast.Name):
            degiskenler.append(dugum.id)
            continue
        return None, [], f"izin-dışı-öğe: {type(dugum).__name__}"
    if degiskenler:
        return None, sorted(set(degiskenler)), None
    # '**' aşırı-üstel-koruması: üs sabit, iç içe üs yok ve |üs|≤1000
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.BinOp) and isinstance(dugum.op, ast.Pow):
            us = dugum.right
            if isinstance(us, ast.UnaryOp):
                us = us.operand
            taban_ic_us = any(
                isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow)
                for y in (dugum.left, dugum.right) for n in ast.walk(y)
            )
            if (taban_ic_us or not isinstance(us, ast.Constant)
                    or not isinstance(us.value, (int, float))
                    or abs(us.value) > 1000):
                return None, [], "üs-sınırı-aşıldı"
    try:
        sonuc = float(eval(compile(agac, "<aday99>", "eval")))  # noqa: S307 — allowlist-üstü
    except ZeroDivisionError:
        return None, [], "sıfıra-bölme"
    except OverflowError:
        return None, [], "taşma"
    except Exception as e:  # pragma: no cover — allowlist-sonrası-olmamalı
        return None, [], type(e).__name__
    if abs(sonuc) > 1e308:
        return None, [], "taşma"
    return sonuc, [], None


def _fmt_sayi(x: float) -> str:
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.6f}".rstrip("0").rstrip(".")


def _adim_adim(expr_norm: str) -> tuple[list[str], str]:
    """İfadeyi adım-adım basitleştirir: parantez→**→×÷→+− (her-adım-1-satır).
    Form-rewriting (senaryo-B: 'formülleri yeniden yazabilmek')."""
    adimlar: list[str] = []
    cur = expr_norm
    sayi = r"(-?\d+(?:\.\d+)?)"
    for _ in range(40):
        if re.fullmatch(r"\s*1\s*\*\*\s*[0-9\s*.\-]+", cur):
            adimlar.append(f"{cur.strip()} = 1")
            cur = "1"
            continue
        m = re.search(r"\(([^()]+)\)", cur)
        if m and not re.search(r"[A-Za-z]", m.group(1)):
            try:
                ic, _, hata = _degerlendir(m.group(1))
            except Exception:
                ic, _hata = None, "hata"
            if ic is None:
                break
            adimlar.append(f"({m.group(1).strip()}) = {_fmt_sayi(ic)}")
            cur = cur[:m.start()] + _fmt_sayi(ic) + cur[m.end():]
            continue
        # ** (sağdan: 2**3**2 önce 3**2'yi hesaplar)
        taban = r"(\d+(?:\.\d+)?)"
        uslu = r"(-?\d+(?:\.\d+)?)"
        eslesmeler = list(re.finditer(
            r"(?=" + taban + r"\s*\*\*\s*" + uslu + r")", cur))
        m = eslesmeler[-1] if eslesmeler else None
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            if abs(a) > 1e6 or abs(b) > 1000:
                break
            try:
                v = 1.0 if a == 1 else a ** b
            except (OverflowError, ZeroDivisionError):
                break
            if not (-1e308 < v < 1e308):
                break
            if abs(v) > 1000 and cur[:m.start(1)].rstrip().endswith("**"):
                break
            adimlar.append(f"{m.group(1)} ** {m.group(2)} = {_fmt_sayi(v)}")
            cur = cur[:m.start(1)] + _fmt_sayi(v) + cur[m.end(2):]
            continue
        # × ÷ (soldan)
        m = re.search(sayi + r"\s*([*/])\s*" + sayi, cur)
        if m:
            a, b = float(m.group(1)), float(m.group(3))
            v = a * b if m.group(2) == "*" else (a / b if b != 0 else None)
            if v is None:
                break
            adimlar.append(f"{m.group(1)} {m.group(2)} {m.group(3)} = {_fmt_sayi(v)}")
            cur = cur[:m.start()] + _fmt_sayi(v) + cur[m.end():]
            continue
        # + − (soldan)
        m = re.search(sayi + r"\s*([+\-])\s*" + sayi, cur)
        if m:
            a, b = float(m.group(1)), float(m.group(3))
            v = a + b if m.group(2) == "+" else a - b
            adimlar.append(f"{m.group(1)} {m.group(2)} {m.group(3)} = {_fmt_sayi(v)}")
            cur = cur[:m.start()] + _fmt_sayi(v) + cur[m.end():]
            continue
        break
    return adimlar, cur


_ARIT_RE = re.compile(r"\d\s*(?:\*\*|[+\-*/])\s*[\d(]")
_SIMGE_RE = re.compile(r"[×·÷√^²³]")
_BASLIK_RE = re.compile(r"^(Sayfa\s|---|#)")


_ETIKET_RE = re.compile(r"^(?:soru|s|q|question)\s*\d*\s*[:.)\-]+\s*", re.IGNORECASE)


def _cekirdek(satir: str) -> str:
    """'Soru 1: 2 + 3 × 4' → '2 + 3 × 4' (etiket-tasfiyesi: aritmetik-çekirdek)."""
    s = _ETIKET_RE.sub("", satir)
    m = re.search(r"\d+(?:[.,]\d+)?\s*(?:\*\*|[+\-*/×÷^])|\(|√", s)
    return s[m.start():] if m else s


def formulleri_bul(metin: str, sinir: int = 25) -> list[dict]:
    """Metindeki eşitlik/işlem-satırı adayları: [{'ham','sol','sag'}]."""
    adaylar: list[dict] = []
    for ham in metin.splitlines():
        satir = ham.strip()
        if not satir or _BASLIK_RE.match(satir):
            continue
        if "=" not in satir or "==" in satir or "=>" in satir \
                or "<=" in satir or ">=" in satir or "!=" in satir:
            continue
        if not (_ARIT_RE.search(satir) or _SIMGE_RE.search(satir)):
            continue
        cekirdek = _cekirdek(satir)
        sol, _, sag = cekirdek.partition("=")
        adaylar.append({"ham": satir, "sol": normalle(sol), "sag": normalle(sag)})
        if len(adaylar) >= sinir:
            break
    return adaylar


def cozum(f: dict) -> dict:
    """Tek-aday → çözüm: tur ∈ {doğrulama, hesap, sembolik, reddedildi}."""
    if f["sag"].strip() in ("", "?", "-", "—"):
        adimlar, kalan = _adim_adim(f["sol"])
        try:
            son = float(kalan)
        except ValueError:
            son = None
        return {"tur": "hesap", "ham": f["ham"], "adimlar": adimlar,
                "sonuc": _fmt_sayi(son) if son is not None else kalan,
                "degiskenler": []}
    sol_d, sol_dg, sol_h = _degerlendir(f["sol"]) if f["sol"].strip() else (None, [], None)
    sag_d, sag_dg, sag_h = _degerlendir(f["sag"]) if f["sag"].strip() else (None, [], None)
    if sol_h or sag_h:
        return {"tur": "reddedildi", "ham": f["ham"], "adimlar": [],
                "hata": sol_h or sag_h, "degiskenler": []}
    if sol_dg or sag_dg:                     # değişken-önceliği: herhangi
        dg = sorted(set(sol_dg + sag_dg))    # tarafta-değişken → SEMBOLİK
        return {"tur": "sembolik", "ham": f["ham"], "adimlar": [], "sonuc": None,
                "degiskenler": dg}
    if sol_d is not None and sag_d is not None:
        esit = abs(sol_d - sag_d) <= 1e-9 * max(1.0, abs(sol_d), abs(sag_d))
        return {"tur": "doğrulama", "ham": f["ham"], "adimlar":
                [f"{f['sol']} = {_fmt_sayi(sol_d)}", f"{f['sag']} = {_fmt_sayi(sag_d)}"],
                "sonuc": esit, "degiskenler": []}
    if sol_d is not None or sag_d is not None:
        taraf, deger = (f["sol"], sol_d) if sol_d is not None else (f["sag"], sag_d)
        adimlar, kalan = _adim_adim(taraf)
        try:
            son = float(kalan)
        except ValueError:
            son = deger
        return {"tur": "hesap", "ham": f["ham"], "adimlar": adimlar,
                "sonuc": _fmt_sayi(son), "degiskenler": []}
    dg = sorted(set(sol_dg + sag_dg))
    return {"tur": "sembolik", "ham": f["ham"], "adimlar": [], "sonuc": None,
            "degiskenler": dg}


def senaryo_raporu(metin: str) -> dict:
    """Belge-metni → formül-atölyesi-raporu (tamamen-yerel)."""
    formuller = formulleri_bul(metin)
    return {"profil": len(formuller) >= 2, "adet": len(formuller),
            "formuller": formuller}


def rapor_metni(rapor: dict) -> str:
    """Rapor → Türkçe-metin (adım-adım-yeniden-yazım + açıklama)."""
    satirlar = ["▾ Yerel formül atölyesi (ağ-isteği yok)"]
    satirlar.append(f"• İfade adayı: {rapor['adet']}")
    for i, f in enumerate(rapor["formuller"], 1):
        c = cozum(f)
        satirlar.append(f"[{i}] {c['ham']}")
        if c["tur"] == "doğrulama":
            for a in c["adimlar"]:
                satirlar.append(f"    → {a}")
            satirlar.append("    → Eşitlik: ✓ GEÇTİ" if c["sonuc"]
                            else "    → Eşitlik: ✗ SAPTANDI (sol ≠ sağ)")
        elif c["tur"] == "hesap":
            for a in c["adimlar"]:
                satirlar.append(f"    → {a}")
            satirlar.append(f"    → Sonuç: {c['sonuc']}")
            satirlar.append("    → Yöntem: önce parantez, sonra üs, sonra ×÷, en son +−")
        elif c["tur"] == "sembolik":
            satirlar.append("    → değişkenli ifade: " +
                            (", ".join(c["degiskenler"]) or "—"))
            satirlar.append("    → değerler verilirse yerelde hesaplanır; "
                            "öncelik: parantez > üs > ×÷ > +−")
        else:
            satirlar.append(f"    → değerlendirilemedi ({c['hata']})")
    satirlar.append("• Not: tüm adımlar yerelde üretildi; belge içeriği "
                    "hiçbir sunucuya gönderilmedi.")
    return "\n".join(satirlar)


def senaryo_eslesme(soru: str, rapor: dict) -> bool:
    """Soru+profil-gate'i: formül-ağırlıklı-belge VE soru-formül-anahtarlı."""
    if not rapor.get("profil"):
        return False
    return bool(_FORMUL_SORU_RE.search(soru or ""))
