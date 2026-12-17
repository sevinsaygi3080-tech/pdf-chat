# aday-192: pdf-chat.sh --exe sarmalayıcı-hattı onarımı yapı-pinleri.
# Kanıt: exe_sarmalayici5.log — "Build complete!" + "══ EXE hazır ══", SONUC=0;
# dist/pdfchat_exe elma-sahipli (kullanıcı-uid koşumu). Üç engel aşıldı:
# (1) wine 10 prefix-sahiplik denetimi, (2) SITE-OK'nin root-wine /tmp/wine-*
# kalıntısı (deterministik ad → chdir denied), (3) host'taki root-sahipli
# eski build/pdfchat_exe çalışma-dizini (docker rm -rf ile bir-kerelik temizlik).

import re
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DOCKERFILE = (KOK / "Dockerfile.exe").read_text(encoding="utf-8")


def test_dockerfile_prefix_chown_host_uid():
    # Sarmalayıcı -u 1000:1000 koşturur; wine 10 'is not owned by you' der.
    assert "chown -R 1000:1000 /opt/wineprefix" in DOCKERFILE


def test_dockerfile_wine_tmp_kalintisi_silinir():
    # SITE-OK'nin root-wine'ı /tmp/wine-* (0700 root) bırakır; wine aynı adı
    # deterministik türetip kullanıcı olarak giremez → son katmanda silinmeli.
    assert re.search(r"rm -rf /tmp/wine-\* /tmp/\.wine-\*", DOCKERFILE) is not None
    # chown ile aynı katmanda (SITE-OK root olarak koşmaya devam eder)
    chown_i = DOCKERFILE.index("chown -R 1000:1000")
    siteok_i = DOCKERFILE.index("SITE-OK")
    assert siteok_i < chown_i


def test_sarmalayici_kullanici_uid_ve_artifact_kontrolu():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert '-u "$(id -u):$(id -g)"' in s  # kullanıcı-uid koşumu
    assert "dist/pdfchat_exe/pdf-chat.exe" in s
