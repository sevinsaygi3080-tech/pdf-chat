"""aday-44 S11: süreç-ayrık embedding — bellek yerleşimi ölçümü.

Koşum: cd src && ../..venv/bin/python ../tests/benchmark_embed_surec.py
    surec-fazı: ana süreç küçük kalır, model ÇOCUKTA (VmRSS /proc'tan)
    yerel-fazı: aynı korpus süreç-içi TextEmbedding ile (alt-süreçte,
    ru_maxrss) — karşılaştırma aynı makinede sıralı yapılır.
"""
from __future__ import annotations

import base64
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))

_YEREL_GOVDE = r'''
import resource, sys, time
sys.path.insert(0, ".")
import numpy as np
import warnings as w
with w.catch_warnings():
    w.simplefilter("ignore", UserWarning)
    from fastembed import TextEmbedding
    from pdfchat_models import fastembed_kwargs
    cumle = ("Kitaplar ve kitapların dünyası hakkında yazılar. "
             "Deniz ve orman hakkında farklı bilgiler. ")
    metinler = [f"{cumle}Parça {i} ek kapanışı." for i in range(330)]
    t0 = time.perf_counter()
    motor = TextEmbedding(**fastembed_kwargs(threads=2))
    vecs = np.array(list(motor.embed(metinler, batch_size=16)))
    sure = time.perf_counter() - t0
print(f"YEREL\tsüre={sure:.1f}s\tşekil={vecs.shape}\t"
      f"TEPE-RSS(tek-süreç)={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}MB")
'''


def _cocuk_vmrss(pid: int) -> float:
    try:
        for satir in Path(f"/proc/{pid}/status").read_text().splitlines():
            if satir.startswith("VmRSS:"):
                return int(satir.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


def main() -> None:
    cumle = ("Kitaplar ve kitapların dünyası hakkında yazılar. "
             "Deniz ve orman hakkında farklı bilgiler. ")
    metinler = [f"{cumle}Parça {i} ek kapanışı." for i in range(330)]

    import resource

    from pdfchat_embed_islem import SurecEmbedding
    t0 = time.perf_counter()
    musteri = SurecEmbedding(threads=2)
    hello = time.perf_counter() - t0
    once_cocuk = _cocuk_vmrss(musteri._surec.pid)
    once_ana = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    t1 = time.perf_counter()
    vektorler = np.array(list(musteri.embed(metinler, batch_size=16)))
    embed_sure = time.perf_counter() - t1
    cocuk_rss = _cocuk_vmrss(musteri._surec.pid)
    ana_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"SUREC\thello={hello:.1f}s\tembed={embed_sure:.1f}s\tşekil={vektorler.shape}")
    print(f"SUREC\tçocuk-VmRSS={cocuk_rss:.0f}MB (model burada; hello-öncesi {once_cocuk:.0f}MB)")
    print(f"SUREC\tana-süreç tepe-RSS={ana_rss:.0f}MB (embed-öncesi {once_ana:.0f}MB)")
    musteri.kapat_sureci()
    time.sleep(0.5)
    print("SUREC\tçocuk sonlandı → model RAM'i işletim sistemine iade")

    cikti = subprocess.run([sys.executable, "-c", _YEREL_GOVDE],
                           capture_output=True, text=True, timeout=600)
    for satir in cikti.stdout.splitlines():
        if satir.startswith("YEREL"):
            print(satir)
        elif "space left" in satir or "Errno 28" in satir:
            print("YEREL\t(disk/RAM kısıtı: karşılaştırma atlandı)")
    if cikti.returncode != 0:
        print("YEREL\talt-süreç hatası rc=", cikti.returncode)
        for satir in cikti.stderr.splitlines()[-4:]:
            print("YEREL\t|", satir)


if __name__ == "__main__":
    main()
