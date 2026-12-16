"""Deterministic, offline retrieval/evidence benchmark; no model or network calls.

Run with: ``python tests/benchmark_synthetic_qa.py``

Scores measure retrieval of known synthetic evidence and its page/source label.
They do not measure generated-answer quality or LLM factuality.
"""
from collections import Counter
import importlib.util
import math
import os
import re
import sys
import time
from pathlib import Path

os.environ["PDFCHAT_AUTO_DOWNLOAD"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pdf_chat_app_v44 as app
from pdfchat_bm25_compat import OCR_KATLAMA  # aday-176: OCR katlama tablosu


TOPICS = [
    "güneşenerjisi", "fotosentez", "depremölçer", "arıcılık", "sismoloji",
    "kütüphane", "mikroplastik", "demiryolu", "biyolojik", "konservasyon",
    "toplumsal", "hidroloji", "ormanlaşma", "nöronlar", "astronomi",
    "matematik", "karbondioksit", "göçmenler", "radyasyon", "meteoroloji",
]

CHALLENGE_CASES = [
    {
        "kind": "ocr",
        "source": "ocr-karadeniz-2021",
        "query": "Karadeniz 2021 fındık rekoltesi kaç ton?",
        "evidence": (
            "Karadeniz findık rekoltesi saha raporu. 2021 yılında "
            "6B4 bin ton olarak kaydedilmiştir. OCR taramasında bazı "
            "harfler ve rakamlar karışmıştır."
        ),
        "decoy": (
            "Karadeniz çay üretimi 2021 yılında 620 bin ton olarak "
            "kaydedilmiştir. Fındık fiyatları ayrıca değerlendirilmiştir."
        ),
    },
    {
        "kind": "ocr",
        "source": "ocr-izmir-2022",
        "query": "İzmir 2022 zeytin üretimi kaç ton?",
        "evidence": (
            "İzmir zeytın üretimi hasat raporu. 2022 yılında "
            "275 bın ton zeytin toplanmıştır. OCR çıktısında i ve ı "
            "harfleri ile bazı rakamlar hatalı tanınmıştır."
        ),
        "decoy": (
            "İzmir üzüm üretimi 2022 yılında 310 bin ton olmuştur. "
            "Zeytin ürünleri için ayrı bir rapor hazırlanmıştır."
        ),
    },
    {
        "kind": "table",
        "source": "table-ege-wind-2023",
        "query": "2023 Ege rüzgar enerjisi üretimi kaç GWh?",
        "evidence": (
            "Tablo: Bölgelere göre rüzgar enerjisi üretimi (GWh). "
            "Yıl | Bölge | Enerji türü | Üretim. "
            "2022 | Ege | rüzgar | 1.240. "
            "2023 | Ege | rüzgar | 1.510."
        ),
        "decoy": (
            "Tablo: Bölgelere göre güneş enerjisi üretimi (GWh). "
            "2023 | Ege | güneş | 980. "
            "2022 | Marmara | rüzgar | 1.100."
        ),
    },
    {
        "kind": "table",
        "source": "table-ankara-water-2024",
        "query": "Ankara 2024 su tüketimi kaç milyon metreküp?",
        "evidence": (
            "Tablo: İllere göre yıllık su tüketimi (milyon metreküp). "
            "İl | Yıl | Tüketim. Ankara | 2023 | 79,8. "
            "Ankara | 2024 | 83,2."
        ),
        "decoy": (
            "Tablo: İllere göre yıllık elektrik tüketimi (milyon kWh). "
            "Ankara | 2024 | 83,2. "
            "İzmir | 2023 | 79,8."
        ),
    },
]


class _DeterministicLemmatizer:
    """Use the app's fixed suffix fallback without loading optional models."""

    @staticmethod
    def get_stem(word: str) -> str:
        return app._lemmatizer._suffix_fallback(word)


class _StandardLibraryBM25:
    """Offline page-level fallback when the optional BM25 backend is absent."""

    def __init__(self):
        self._chunks = []
        self._page_map = []
        self._tokens = []
        self._idf = {}
        self._engine = "stdlib-bm25-fallback"

    @staticmethod
    def _tokenize(text):
        # aday-176: uygulama BM25 yolunun katlamasını yansıt (bakınız
        # pdfchat_bm25_compat.OCR_KATLAMA) — iki backend aynı kök uzayında.
        return [
            app._lemmatizer._suffix_fallback(word).translate(OCR_KATLAMA)
            for word in re.findall(r"\b\w+\b", app.tr_lower(text))
            if len(word) >= 3
        ]

    def build(self, text):
        self._chunks = [page.strip() for page in text.split("\f")]
        self._page_map = list(range(len(self._chunks)))
        self._tokens = [self._tokenize(page) for page in self._chunks]
        document_frequency = Counter(
            token for tokens in self._tokens for token in set(tokens)
        )
        count = len(self._tokens)
        self._idf = {
            token: math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
            for token, frequency in document_frequency.items()
        }

    @property
    def is_ready(self):
        return bool(self._tokens)

    def get_top_chunks(self, query, top_k=10):
        query_tokens = sorted(set(self._tokenize(query)) & self._idf.keys())
        if not query_tokens:
            return []
        average_length = sum(map(len, self._tokens)) / len(self._tokens)
        scores = []
        for index, tokens in enumerate(self._tokens):
            frequencies = Counter(tokens)
            score = 0.0
            for token in query_tokens:
                frequency = frequencies[token]
                if frequency:
                    length_norm = 1 - 0.75 + 0.75 * len(tokens) / average_length
                    score += self._idf[token] * frequency * 2.2 / (
                        frequency + 1.2 * length_norm
                    )
            if score:
                scores.append((index, self._page_map[index], score, self._chunks[index]))
        return sorted(scores, key=lambda item: (-item[2], item[1]))[:top_k]


def _build_dataset():
    pages = [
        f"--- Sayfa {page} ---\nBölüm {page}: Bu sayfada genel eğitim, "
        "toplumsal gelişme ve farklı gözlemlerden söz edilir. "
        + ("Araştırma sonuçları dikkatle incelenmiş ve açıklanmıştır. " * 6)
        for page in range(1, 62)
    ]
    source_by_page = {
        page: {"source": f"native-background-{page:02d}", "kind": "native"}
        for page in range(1, len(pages) + 1)
    }
    cases = []

    for index, topic in enumerate(TOPICS):
        page_index = index * 3
        pages[page_index] += (
            f"\n\nBu çalışmanın özgün konusu {topic} ile ilgilidir "
            "ve önemli veri içerir."
        )
        source = f"native-topic-{index + 1:02d}"
        source_by_page[page_index + 1] = {"source": source, "kind": "native"}
        cases.append({
            "kind": "native",
            "source": source,
            "query": topic,
            "expected_page": page_index + 1,
        })

    for challenge in CHALLENGE_CASES:
        page_number = len(pages) + 1
        pages.append(
            f"--- Sayfa {page_number} ---\n{challenge['evidence']}"
        )
        source_by_page[page_number] = {
            "source": challenge["source"],
            "kind": challenge["kind"],
        }
        cases.append({
            "kind": challenge["kind"],
            "source": challenge["source"],
            "query": challenge["query"],
            "expected_page": page_number,
        })

        decoy_page = len(pages) + 1
        pages.append(f"--- Sayfa {decoy_page} ---\n{challenge['decoy']}")
        source_by_page[decoy_page] = {
            "source": f"decoy-{challenge['source']}",
            "kind": challenge["kind"],
        }

    return "\f".join(pages), cases, source_by_page


def _rank_pages(index, query: str, source_by_page, top_k: int = 5):
    page_results = []
    seen_pages = set()
    for _, page_index, score, _ in index.get_top_chunks(
        query, top_k=len(index._chunks)
    ):
        page_number = page_index + 1
        if page_number in seen_pages:
            continue
        seen_pages.add(page_number)
        metadata = source_by_page[page_number]
        page_results.append({
            "page": page_number,
            "source": metadata["source"],
            "kind": metadata["kind"],
            "score": float(score),
        })
        if len(page_results) == top_k:
            break
    return page_results


def _score_cases(index, cases, source_by_page):
    scored = []
    for case in cases:
        ranked = _rank_pages(index, case["query"], source_by_page)
        expected = (case["expected_page"], case["source"])
        expected_rank = next(
            (
                rank for rank, result in enumerate(ranked, start=1)
                if (result["page"], result["source"]) == expected
            ),
            None,
        )
        scored.append({
            **case,
            "ranked": ranked,
            "rank": expected_rank,
            "hit_at_1": expected_rank == 1,
            "hit_at_5": expected_rank is not None,
            "reciprocal_rank": 1 / expected_rank if expected_rank else 0.0,
        })
    return scored


def _metrics(scored):
    total = len(scored)
    if not total:
        return {
            "count": 0,
            "page_source_pair_at_1": 0,
            "page_source_pair_at_5": 0,
            "mrr": 0.0,
        }
    return {
        "count": total,
        "page_source_pair_at_1": sum(item["hit_at_1"] for item in scored) / total,
        "page_source_pair_at_5": sum(item["hit_at_5"] for item in scored) / total,
        "mrr": sum(item["reciprocal_rank"] for item in scored) / total,
    }


def run_benchmark():
    text, cases, source_by_page = _build_dataset()
    started = time.monotonic()
    index = None
    has_project_bm25 = any(
        importlib.util.find_spec(module) is not None
        for module in ("bm25s", "rank_bm25")
    )
    if has_project_bm25:
        candidate = app.BM25PageIndex(_DeterministicLemmatizer())
        candidate.build(text)
        if candidate.is_ready:
            index = candidate
    if index is None:
        index = _StandardLibraryBM25()
        index.build(text)
    elapsed = time.monotonic() - started
    if not index.is_ready:
        raise RuntimeError("BM25 index could not be built")

    scored = _score_cases(index, cases, source_by_page)
    by_kind = {
        kind: _metrics([item for item in scored if item["kind"] == kind])
        for kind in ("native", "ocr", "table")
    }
    return {
        "pages": len(source_by_page),
        "cases": len(cases),
        "index_seconds": elapsed,
        "backend": getattr(index, "_engine", None) or type(index).__name__,
        "overall": _metrics(scored),
        "by_kind": by_kind,
        "results": scored,
    }


def main():
    report = run_benchmark()
    overall = report["overall"]
    print(
        "Offline synthetic retrieval benchmark "
        f"({report['pages']} pages, {report['cases']} queries; "
        f"backend={report['backend']}; index={report['index_seconds']:.3f}s)"
    )
    print(
        "Gold page+source pair: "
        f"hit@1={overall['page_source_pair_at_1']:.1%}, "
        f"hit@5={overall['page_source_pair_at_5']:.1%}, "
        f"MRR={overall['mrr']:.3f}"
    )
    for kind, metrics in report["by_kind"].items():
        if metrics["count"]:
            print(
                f"{kind}: n={metrics['count']}, "
                f"pair@1={metrics['page_source_pair_at_1']:.1%}, "
                f"pair@5={metrics['page_source_pair_at_5']:.1%}, "
                f"MRR={metrics['mrr']:.3f}"
            )
    misses = [item for item in report["results"] if not item["hit_at_5"]]
    if misses:
        print("Misses at @5 (query category, expected page/source, retrieved):")
        for item in misses:
            retrieved = [
                f"{result['page']}/{result['source']}"
                for result in item["ranked"]
            ]
            print(
                f"  {item['kind']}: {item['expected_page']}/{item['source']} "
                f"-> {retrieved}"
            )
    print(
        "Offline and deterministic synthetic evidence only; no OCR, network, "
        "or LLM calls. These are retrieval/citation-candidate metrics, not "
        "generated-answer factuality."
    )
    if "--gate" in sys.argv[1:]:
        # CI kapısı: eşikler 2026-12-16 kanıtlanan seviyelerde sabitlenir
        # (aday-175 fold sonrası). Gerileme = KIRMIZI; iyileşme eşiği
        # yükseltmeyi gerektirir.
        floor = {
            "overall_pair_at_1": 0.90,
            "overall_pair_at_5": 1.0,
            "overall_mrr": 0.95,
            "native_pair_at_1": 1.0,
            "table_pair_at_1": 1.0,
            "ocr_pair_at_1": 0.50,
            "ocr_pair_at_5": 1.0,
        }
        actual = {
            "overall_pair_at_1": overall["page_source_pair_at_1"],
            "overall_pair_at_5": overall["page_source_pair_at_5"],
            "overall_mrr": overall["mrr"],
            "native_pair_at_1": report["by_kind"]["native"]["page_source_pair_at_1"],
            "table_pair_at_1": report["by_kind"]["table"]["page_source_pair_at_1"],
            "ocr_pair_at_1": report["by_kind"]["ocr"]["page_source_pair_at_1"],
            "ocr_pair_at_5": report["by_kind"]["ocr"]["page_source_pair_at_5"],
        }
        broken = [
            key for key, want in floor.items() if actual[key] + 1e-9 < want
        ]
        if broken:
            print("GATE FAIL — eşik altı metrikler:")
            for key in broken:
                print(f"  {key}: {actual[key]:.3f} < {floor[key]:.3f}")
            raise SystemExit(1)
        print("GATE OK — tüm eşikler sağlanıyor.")


if __name__ == "__main__":
    main()
