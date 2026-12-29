"""aday-83: v44 sessiz-except temizliği — T1 (50 gerekçe-yorumu) + T2 (4 tip-daraltma) + T3 (None-guard).

Kanıt-raporu: dogrulama/aday83-v44-sessiz-except-taramasi-20261114.md
- T1/T2 sonrası v44'te GEREKÇESİZ sessiz-except kalmaz (aday-66 guard'ıyla birebir yöntem).
- T2 daraltmaları: `_schedule_semantic_model_unload` (after_cancel) / `_dene`
  (kaynak-sayfası lift+focus_set) / `_yukle` (URL-dialog destroy) →
  (RuntimeError, tk.TclError); `_tekrar_aktif` (configure) → tk.TclError.
  Pin yöntemi: (fonksiyon-son-adı, try-gövdesindeki-çağrı-adı) → handler-tipleri
  (ad-tablosu-birleştirme HATASI-dersi: aynı-adlı iç-fonksiyonlar-çok-satırda).
- T3: `_stop_streaming`'deki attr-set try/except'i `msg_area` None-guard'ına dönüşür
  (attr-set AttributeError fırlatamaz; tek gerçek senaryo msg_area=None).
- izinli-JSON: v44 55→0; toplam 79→24 (aday-66 guard-hattı bundan sonra 0-üstünü-reddeder).
"""
import ast
import io
import json
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V44 = ROOT / "src" / "pdf_chat_app_v44.py"


def _gerekcesiz_sayac(kaynak: str) -> int:
    """aday-66 guard yöntemiyle birebir: tek-pass handler, pass-satırında/üstünde yorum-yok."""
    yorum = {
        t.start[0]
        for t in tokenize.generate_tokens(io.StringIO(kaynak).readline)
        if t.type == tokenize.COMMENT
    }
    adet = 0
    for node in ast.walk(ast.parse(kaynak)):
        if (isinstance(node, ast.ExceptHandler) and len(node.body) == 1
                and isinstance(node.body[0], ast.Pass)):
            if node.body[0].lineno in yorum or (node.body[0].lineno - 1) in yorum:
                continue
            adet += 1
    return adet


def _try_pinleri(kaynak: str) -> list[tuple[str, tuple[str, ...], list[str]]]:
    """(kapsayan-fonksiyon-zinciri, try-gövdesindeki-metot-çağrı-adları, handler-tip-listesi)."""
    tree = ast.parse(kaynak)
    kayit: list[tuple[str, tuple[str, ...], list[str]]] = []

    def ziyaret(node: ast.AST, fn: str | None) -> None:
        for cocuk in ast.iter_child_nodes(node):
            if isinstance(cocuk, (ast.FunctionDef, ast.AsyncFunctionDef)):
                ziyaret(cocuk, cocuk.name if fn is None else f"{fn}.{cocuk.name}")
            else:
                if isinstance(cocuk, ast.Try):
                    attrs: set[str] = set()
                    yigin = list(cocuk.body)
                    while yigin:
                        n = yigin.pop()
                        if isinstance(n, ast.Try):
                            continue  # iç-içe try bu-pin'e sayılmaz (aday-83-dersi)
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                            attrs.add(n.func.attr)
                        yigin.extend(ast.iter_child_nodes(n))
                    tipler = [ast.unparse(h.type) if h.type else "<BARE>"
                              for h in cocuk.handlers]
                    kayit.append((fn or "<modül>", tuple(sorted(attrs)), tipler))
                ziyaret(cocuk, fn)

    ziyaret(tree, None)
    return kayit


def test_v44_gerekcesiz_sessiz_except_sifir():
    kaynak = V44.read_text(encoding="utf-8")
    assert _gerekcesiz_sayac(kaynak) == 0


def test_izinli_json_v44_sifir_ve_toplam_24():
    d = json.loads((ROOT / "tests" / "aday66_sessiz_except_izinli.json")
                   .read_text(encoding="utf-8"))
    assert d["izinli"].get("pdf_chat_app_v44.py", -1) == 0
    assert d["toplam"] == 24
    assert sum(d["izinli"].values()) == d["toplam"]


def test_t2_daraltmalari_yerinde():
    kaynak = V44.read_text(encoding="utf-8") + "\n" + (
        ROOT / "src" / "pdfchat_url_indirme_ui.py").read_text(encoding="utf-8")
    kayit = _try_pinleri(kaynak)

    def bul(fn_son: str, attr: str) -> list[list[str]]:
        eslesen = [t for f, a, t in kayit
                   if f.split(".")[-1] == fn_son and attr in a]
        assert eslesen, (fn_son, attr)
        return eslesen

    # T2-1: semantic idle-unload after_cancel
    assert all(t == ["(RuntimeError, tk.TclError)"]
               for t in bul("_schedule_semantic_model_unload", "after_cancel"))
    # T2-2: kaynak-sayfası _dene (lift/focus_set)
    assert all(t == ["(RuntimeError, tk.TclError)"] for t in bul("_dene", "lift"))
    # T2-3: URL-dialog _yukle (dialog.destroy)
    assert all(t == ["(RuntimeError, tk.TclError)"] for t in bul("_yukle", "destroy"))
    # T2-4: _tekrar_aktif (configure)
    assert all(t == ["tk.TclError"] for t in bul("_tekrar_aktif", "configure"))


def test_t3_none_guard_yerinde():
    kaynak = V44.read_text(encoding="utf-8")
    tree = ast.parse(kaynak)
    bulundu = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "_stop_streaming":
            continue
        # AttributeError-handler tamamen gitmiş olmalı
        for h in ast.walk(node):
            if isinstance(h, ast.ExceptHandler):
                assert not (isinstance(h.type, ast.Name) and h.type.id == "AttributeError")
        # assign artık `if self.msg_area is not None:` içinde
        for ic in ast.walk(node):
            if not isinstance(ic, ast.If):
                continue
            test = ic.test
            esittir = (isinstance(test, ast.Compare) and len(test.ops) == 1
                       and isinstance(test.ops[0], ast.IsNot) and len(test.comparators) == 1
                       and isinstance(test.comparators[0], ast.Constant)
                       and test.comparators[0].value is None)
            sol = (isinstance(test.left, ast.Attribute)
                   and test.left.attr == "msg_area"
                   and isinstance(test.left.value, ast.Name)
                   and test.left.value.id == "self")
            if esittir and sol:
                atamalar = [n for n in ast.walk(ic) if isinstance(n, ast.Assign)]
                assert any(getattr(a.targets[0], "attr", "") == "_streaming_active"
                           and isinstance(a.value, ast.Constant)
                           and a.value.value is False for a in atamalar)
                bulundu = True
    assert bulundu, "T3 None-guard bulunamadı"


def test_t1_gerekceler_ornek_pinler():
    """T1'in gerçekten yorum aldığını örnek-sitelerle pinle (kaba-yok)."""
    kaynak = V44.read_text(encoding="utf-8")
    for ipucu in ("kuyruk boş = pompa normalliği",
                  "monkeypatch başarısızsa eski tk davranışı kalır",
                  "httpx yoksa jenerik Cohere hata sarmalayıcısına düş",
                  "çıkışta log flush best-effort"):
        assert ipucu in kaynak, ipucu
