"""aday-120b bench — BM25 rebuild ve disk-restore süreleri (gerçek belge).

Kullanım:
  python scripts/bm25_bench.py <pdf_veya_txt> [koşum=3] [--disk]

Varsayılan: BM25PageIndex.build(text) süresi (rebuild yolu).
--disk    : save_index_to_disk + load_index_from_disk (restore yolu) — geçici
            önbellek-dizini kullanır, gerçek index_cache'e dokunmaz. Aşama-1
            kanıtı bu-rejimle tekrar-üretilebilir (595.7 ms vs rebuild
            19.876 ms = 33×). Lemma modül-global'den alınır — loader öyle
            kullanıyor (bench-artifact dersi: ayrı-örnek sessiz-None→miss).
"""
import pathlib
import statistics
import sys
import tempfile
import time


def _uygulama_modulu():
    """Modül-yolu-adayları: src/, betik-dizini, parent/src, parent."""
    kok = pathlib.Path(__file__).resolve().parent
    for aday in (kok / 'src', kok, kok.parent / 'src', kok.parent):
        if (aday / 'pdf_chat_app_v44.py').is_file():
            sys.path.insert(0, str(aday))
            import pdf_chat_app_v44 as app
            return app
    raise SystemExit('pdf_chat_app_v44.py bulunamadı (src/ veya betik-dizini)')


def _metin_cek(yol: pathlib.Path) -> tuple[str, int]:
    if yol.suffix.lower() == '.pdf':
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(yol))
        parcalar = []
        for sayfa in pdf:
            tp = sayfa.get_textpage()
            try:
                parcalar.append(tp.get_text_range())
            finally:
                tp.close()  # aday-120b: textpage-kaynağını-bırak
        return '\f'.join(parcalar), len(pdf)
    return yol.read_text(encoding='utf-8', errors='replace'), 0


def _ozet(sureler: list[float], n: int) -> None:
    print(f'RESULT ort={statistics.mean(sureler):.1f} ms med={statistics.median(sureler):.1f} ms '
          f'min={min(sureler):.1f} max={max(sureler):.1f} n={n}')


def _build_olcum(app, text: str, lemma, n: int) -> None:
    sureler = []
    for i in range(n):
        idx = app.BM25PageIndex(lemma)
        t1 = time.perf_counter()
        idx.build(text)
        sureler.append((time.perf_counter() - t1) * 1000)
        print(f'  koşum-{i + 1}: {sureler[-1]:.1f} ms (ready={idx.is_ready})')
    _ozet(sureler, n)


def _disk_olcum(app, yol: pathlib.Path, text: str, lemma, n: int) -> None:
    eski = app._INDEX_CACHE_DIR
    app._INDEX_CACHE_DIR = tempfile.mkdtemp(prefix='bm25_bench_cache_')
    try:
        idx = app.BM25PageIndex(lemma)
        idx.build(text)
        t0 = time.perf_counter()
        ok = app.save_index_to_disk(str(yol), idx, 'bm25', text)
        print(f'  kaydetme: {(time.perf_counter() - t0) * 1000:.1f} ms (ok={ok})')
        if not ok:
            raise SystemExit('kaydetme başarısız')
        sureler = []
        for i in range(n):
            t1 = time.perf_counter()
            obj = app.load_index_from_disk(str(yol), 'bm25', text)
            sureler.append((time.perf_counter() - t1) * 1000)
            if obj is None:
                raise SystemExit(f'yükleme-{i + 1}: cache miss')
            print(f'  yükleme-{i + 1}: {sureler[-1]:.1f} ms (ready={obj.is_ready})')
        _ozet(sureler, n)
    finally:
        app._INDEX_CACHE_DIR = eski


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith('--')]
    if not args:
        print('Kullanım: bm25_bench.py <pdf_veya_txt> [koşum] [--disk]')
        return 2
    yol = pathlib.Path(args[0]).expanduser()
    n = int(args[1]) if len(args) > 1 else 3
    app = _uygulama_modulu()

    text, pages = _metin_cek(yol)
    print(f'belge={yol.name} pages={pages} chars={len(text)}')

    lemma = app._lemmatizer  # restore yolu da bu global'i kullanır (aday-120b dersi)
    t0 = time.perf_counter()
    assert lemma._ensure_loaded(), 'lemma yüklenemedi'
    print(f'lemma-yükleme: {(time.perf_counter() - t0) * 1000:.0f} ms (süre-dışı)')

    if '--disk' in argv:
        _disk_olcum(app, yol, text, lemma, n)
    else:
        _build_olcum(app, text, lemma, n)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
