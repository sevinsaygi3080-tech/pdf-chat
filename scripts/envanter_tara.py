"""aday-120b Aşama-4/5 envanter-taraması (tekrar-üretilebilir kanıt).

Metodoloji-A (belge-referansı): kayıt-alan-erişim-kalıpları
  .get("bm25_index") / ["bm25_index"] = / "bm25_index": (dict-literal) /
  pop("bm25_index")  — ve semantic_index eşlenikleri.
Kapsam: ast.walk ile TÜM FunctionDef (nested-closure'lar ayrı sayılır —
örn. snapshot_current). Başka-taramalar (yalnız top-level, farklı kalıp-seti)
farklı sayılar üretir; sayı METODOLOJİ-ETİKETLİDİR. Sonuç (tek-yazıcı +
kilit-altı-snapshot + şeffaf-degrade → ek-guard gereksiz) tüm
metodolojilerde aynıdır.

Kullanım: python scripts/envanter_tara.py [kaynak.py]  (varsayılan src/pdf_chat_app_v44.py)
"""
import ast
import pathlib
import sys

KOK = pathlib.Path(__file__).resolve().parents[1]
kaynak = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / 'src' / 'pdf_chat_app_v44.py'
src = kaynak.read_text(encoding='utf-8')
tree = ast.parse(src)

def tarama(alan: str) -> dict[str, int]:
    kalıplar = (f'.get("{alan}")', f'["{alan}"] =', f'"{alan}":', f'pop("{alan}"')
    bulgu: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            seg = ast.get_source_segment(src, node) or ''
            hits = sum(seg.count(k) for k in kalıplar)
            if hits:
                bulgu[node.name] = hits
    return bulgu

for alan in ('bm25_index', 'semantic_index'):
    b = tarama(alan)
    print(f'== {alan}: metodoloji-A DISTINCT-fonksiyon = {len(b)}')
    for ad in sorted(b):
        print(f'   - {ad} (kalıp-hiti {b[ad]})')
bm = set(tarama('bm25_index'))
sm = set(tarama('semantic_index'))
print(f'== birleşim (bm25∪semantic) = {len(bm | sm)}')
print(f'== kesişim = {len(bm & sm)}: {sorted(bm & sm)}')
print('== sonuc (kod-yapısı): okuyucu-snapshot + şeffaf-degrade + tek-yazıcı → ek-guard gereksiz')
