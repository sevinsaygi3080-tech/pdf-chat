"""aday-65 ölçüm-turu: semantik-build RSS-ölçümü (dr4 madde-5 şartı).

Gerçek-yol ölçümü: app.App._build_semantic_index — gerçek fastembed modeli,
gerçek split_document_with_metadata/split_token_bounded; yalnız disk-cache
load/save sahte (dizine-dokunmaz). RSS-örnekleme-ipliği 200ms'de VmRSS okur;
tepe + süre + parça-sayıları raporlanır.

Koşum: python tests/benchmark_embed_window.py [parça-sayısı-hedefi]
Önce-patch (tüm-belge-listeleri) ve sonra-patch (partili) AYRI-süreçte
koşulur (aday-57 dersi: ölçüm-izolasyonu).
"""
import json
import os
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ.setdefault("PDFCHAT_EMBED_ISLEM", "yerel")

import pdf_chat_app_v44 as app  # noqa: E402


def _rss_mb():
    for satir in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
        if satir.startswith("VmRSS:"):
            return float(satir.split()[1]) / 1024.0
    return 0.0


def _text_uret(hedef_parca=450):
    """Sentez-belge: her-sayfa ~5 paragraf → hedef-parça-sayısı."""
    parcalar_sayfa = 5
    sayfa = max(1, hedef_parca // parcalar_sayfa)
    parcalar = []
    for s in range(1, sayfa + 1):
        parcalar.append(f"--- Sayfa {s} ---")
        for p in range(parcalar_sayfa):
            kelime = " ".join(f"kelime{s}_{p}_{k}" for k in range(45))
            parcalar.append(f"Paragraf {s}.{p}: {kelime}.")
    return "\n\n".join(parcalar)


def main():
    hedef = int(sys.argv[1]) if len(sys.argv) > 1 else 450
    metin = _text_uret(hedef)
    kayit = {"text": metin}
    w = types.SimpleNamespace(pdfs={"olcum.pdf": kayit})

    # disk-cache'i dizine-dokunmadan-sahtele (ölçüm = build-bellek-şekli)
    app.load_index_from_disk = lambda *a, **kw: None
    app.save_index_to_disk = lambda *a, **kw: True

    tepe = {"rss": 0.0}
    dur = threading.Event()

    def ornekleyici():
        while not dur.is_set():
            tepe["rss"] = max(tepe["rss"], _rss_mb())
            time.sleep(0.2)

    t0 = time.monotonic()
    ip = threading.Thread(target=ornekleyici, daemon=True)
    ip.start()
    app.App._build_semantic_index(w, "olcum.pdf", metin)
    dur.set()
    ip.join(1)
    sure = time.monotonic() - t0

    index = kayit.get("semantic_index")
    sonuc = {
        "hedef_parca": hedef,
        "build_sure_sn": round(sure, 1),
        "tepe_rss_mb": round(tepe["rss"], 1),
        "chunk_sayisi": len(getattr(index, "_chunks", []) or []),
        "embedding_sekil": list(getattr(index, "embeddings", None).shape)
        if getattr(index, "embeddings", None) is not None else None,
        "hazir": bool(getattr(index, "is_ready", False)) if index else False,
    }
    print("OLCUM_JSON=" + json.dumps(sonuc, ensure_ascii=False))


if __name__ == "__main__":
    main()
