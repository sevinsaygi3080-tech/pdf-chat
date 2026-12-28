"""AppImage paketleme indirmesinin dayanıklılığı (2026-11-09 koşum dersleri).

İlk koşumda GitHub'ın geçici 504 penceresi `curl --retry 3` (~8 sn) penceresini
aştı; ikinci koşumda 6 denemelik dayanıklı indirme de GitHub'ın uzun kesintisi
karşısında tükendi. Betik artık dört katmanlı kaynak zinciri kullanır:
önbellek (/output/.pdf-chat-cache) → paket içi kopya (scripts/prebuilt) →
GitHub (6 deneme) → Drive aynası (3 deneme). Her katman AYNI SHA-256 piniyle
doğrular: kaynak değişse bile içerik değişimi imkânsızdır. Paket içi kopya
sayesinde derleme ağa hiç çıkmadan çalışabilir; ayna, önbellek ve paket içi
kopya yokken GitHub kapalıysa kurtarır.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BETIK = ROOT / "scripts" / "appdir_builder.sh"
PREBUILT = ROOT / "scripts" / "prebuilt"


def _oku() -> str:
    return BETIK.read_text(encoding="utf-8")


def test_dort_katmanli_kaynak_zinciri_sirali():
    src = _oku()
    assert "indir_dayanikli()" in src
    # Katman sırası kaynakta birebir: önbellek → paket içi → GitHub → ayna
    ix_onbellek = src.index('echo "$ad önbellekten doğrulandı (indirme yok)."')
    ix_paket = src.index('echo "$ad paket içi kopyadan doğrulandı (indirme yok); önbelleğe yazıldı."')
    ix_github = src.index("for deneme in 1 2 3 4 5 6; do")
    ix_ayna = src.index('echo "$ad yedek kaynaktan indiriliyor (deneme $deneme/3)..."')
    assert ix_onbellek < ix_paket < ix_github < ix_ayna
    # GitHub 6 deneme, ayna 3 deneme; her ikisinde kaldığı yerden devam
    assert "for deneme in 1 2 3; do" in src
    assert src.count("--continue-at -") == 2
    # 5. bağımsız değişken: yedek URL
    assert 'local url="$1" hedef="$2" sha="$3" ad="$4" yedek="$5"' in src
    # eski kırılgan kalıp tamamen kalktı
    assert "curl --fail --location --retry 3 -o" not in src


def test_paket_ici_kopyalar_pinlerle_eslesir():
    """scripts/prebuilt altındaki kopyalar betikteki SHA-256 pinlerine birebir
    eşittir — paket, derleme araçlarının doğrulanmış taşınabilir kopyasını
    taşır; derleme ilk koşumda bile ağa çıkmayabilir."""
    src = _oku()
    pinler = dict(re.findall(
        r"^(APPIMAGETOOL|RUNTIME)_SHA256=\$\{[^}]+:-([0-9a-f]{64})\}", src, re.M))
    assert set(pinler) == {"APPIMAGETOOL", "RUNTIME"}
    dosyalar = {
        "APPIMAGETOOL": PREBUILT / "appimagetool-x86_64.AppImage",
        "RUNTIME": PREBUILT / "runtime-x86_64",
    }
    for anahtar, yol in dosyalar.items():
        assert yol.is_file(), yol
        sha = hashlib.sha256(yol.read_bytes()).hexdigest()
        assert sha == pinler[anahtar], (anahtar, sha, pinler[anahtar])


def test_drive_ayna_url_leri_tanimli_ve_bagli():
    src = _oku()
    assert "APPIMAGETOOL_MIRROR_URL=${APPIMAGETOOL_MIRROR_URL:-https://drive.google.com/uc?export=download&id=1j7i84_2ZaLLsti9gDBpITRyIhCkRBeBi}" in src
    assert "RUNTIME_MIRROR_URL=${RUNTIME_MIRROR_URL:-https://drive.google.com/uc?export=download&id=1XjY60dGwSSIVa-e2vsa8t9ID0KO4TtGT}" in src
    # paket içi kopya yolu ve çağrılar yedek argümanını geçirir
    assert 'local paketici="/app/scripts/prebuilt/$(basename "$url")"' in src
    assert 'indir_dayanikli "$APPIMAGETOOL_URL" "$work/appimagetool" "$APPIMAGETOOL_SHA256" "appimagetool" "$APPIMAGETOOL_MIRROR_URL"' in src
    assert 'indir_dayanikli "$RUNTIME_URL" "$work/runtime" "$RUNTIME_SHA256" "AppImage runtime" "$RUNTIME_MIRROR_URL"' in src


def test_basarisizlikta_yonlendirme_mesaji():
    src = _oku()
    assert "HATA: $ad hiçbir kaynaktan (GitHub + yedek ayna) indirilemedi/doğrulanamadı." in src
    # elle koyma yolu + pin gösterilir; test yeniden koşumu istenmez
    assert "derleme önbellekten kullanır (SHA-256: $sha):" in src
    assert "  $onbellek" in src
    assert "--test'i yeniden koşmanız gerekmez." in src


def test_appimage_icerik_ayiklama_pinleri():
    src = _oku()
    assert 'export PYTHONDONTWRITEBYTECODE=1' in src
    assert 'rm -rf "$app/usr/src/__pycache__" "$app/usr/src/resources_zeyrek_v1"' in src
    assert 'rm -f "$app/usr/src/zeyrek_v1_combined.py"' in src
    assert 'find "$app/usr/lib/python3.12" -type d -name __pycache__ -prune -exec rm -rf {} +' in src
    assert 'rm -rf "$app/usr/lib/python3.12/site-packages/pip"' in src
    assert 'HATA: AppDir içinde __pycache__ kaldı' in src


def test_appimage_fastembed_modelini_gommez():
    src = _oku()
    assert 'cp -a /opt/pdfchat/fastembed-model/. "$app/usr/share/pdfchat/fastembed-model/"' not in src
    assert 'export PDFCHAT_BUNDLED_FASTEMBED="$HERE/usr/share/pdfchat/fastembed-model"' not in src
