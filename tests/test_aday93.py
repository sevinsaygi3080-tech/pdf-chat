"""aday-93: KVKK-bulguları D3+D4+D5 (belge/ölçüm-turu; davranış-değişikliği-YOK).

D3: README "Ollama: yerel vs cloud" bölümü (varsayılan-ollama.com-cloud
    şeffaflığı + yerel-talimat; kod-değişikliği-yok).
D4: pytesseract-geçici-dosya-ÖLÇÜMÜ — save() delete=False+cleanup(f.name*)
    wildcard; fonksiyonel-probe KALINTI-YOK → yama-GEREKMEZ-kararı (env-
    TMPDIR-swap iş-parçacığı-riskli ve gereksiz). skipif: pytesseract/
    tesseract-yok (aday-82-guard-deseni).
D5: KVKK-doc log-meta-ilkesi-notu (kod-yok).
Kaynak: dogrulama/kvkk-veri-akis-degerlendirme-20261117.md (E/F-takibi).
"""
import glob
import inspect
import os
import pathlib
import shutil
import tempfile

import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_93_d3_ollama_yerel_vs_cloud_belge_pin():
    r = (KOK / "README.md").read_text(encoding="utf-8")
    assert "Ollama: yerel vs cloud" in r
    assert "https://ollama.com" in r                 # varsayılan-cloud-şeffaf
    assert "http://localhost:11434" in r             # yerel-talimat
    assert "PDFCHAT_OLLAMA_BASE_URL" in r            # env-yolu
    assert "ollama_base_url" in r                    # ayar-yolu
    assert "aday-92 D2" in r                         # onay-istisnası-bağlantısı


def test_93_d5_kvkk_log_ilkesi_notu():
    t = (KOK / "dogrulama" / "kvkk-veri-akis-degerlendirme-20261117.md"
         ).read_text(encoding="utf-8")
    assert "D5 ✓" in t
    assert "log-meta-ilkesi" in t
    assert "belge-içeriği/kişisel-veri loglanmayacak" in t


def test_93_d4_pytesseract_save_cleanup_pini():
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    pytest.importorskip("pytesseract", exc_type=ImportError)
    from pytesseract import pytesseract as pt
    src = inspect.getsource(pt.save)
    assert "NamedTemporaryFile(prefix='tess_', delete=False)" in src
    assert "cleanup(f.name)" in src                  # finally-içi (hata-yolunda-da)
    csrc = inspect.getsource(pt.cleanup)
    assert "iglob" in csrc                           # wildcard: _input-kompaniyonu


def test_93_d4_kalinti_olcumu_fonksiyonel():
    """D4-ölçüm-pini: kontrollü-TMPDIR'de OCR-çağrısı → KALINTI-YOK (aday-93
    ölçüm-kanıtı; yama-gereksiz-kararının-temeli). Tek-iş-parçacığı-swap
    (test-sürecinde-paralel-tempfile-race'i-yok)."""
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    pytest.importorskip("pytesseract", exc_type=ImportError)
    if shutil.which("tesseract") is None:
        pytest.skip("tesseract yok (aday-82 guard-deseni)")
    from PIL import Image
    kontrol = tempfile.mkdtemp(prefix="aday93-d4-")
    eski = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = kontrol
    try:
        img = Image.new("RGB", (120, 40), "white")
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
        pytesseract_ = pytest.importorskip("pytesseract", exc_type=ImportError)
        pytesseract_.image_to_string(img, timeout=30)
    finally:
        if eski is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = eski
    kalinti = glob.glob(os.path.join(kontrol, "*"))
    assert kalinti == [], kalinti
    shutil.rmtree(kontrol, ignore_errors=True)
