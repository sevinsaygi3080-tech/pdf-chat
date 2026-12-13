"""aday-165: NLTK izin onarımı doğru klasörü onarır.

Uygulama sistem dizinini DATA_DIR'den türetiyordu ama PDFCHAT_SYSTEM_DIR
değişkenini yazmıyordu. pdfchat_models bu yüzden klasörü "yönetmiyoruz"
sayıp grup-yazma bitini kaldırmıyordu; NLTK 3.10+ 775 klasörü reddediyor.
Test gerçek yolu koşar: alt süreçte uygulamayı içe aktarır, sonra
prepare_nltk_data_dir çağırır.
"""

import os
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_165_sistem_dizini_ortama_yazilir_ve_izin_onarilir(tmp_path):
    veri = tmp_path / "data" / "user"
    sistem = tmp_path / "data" / "system"
    kok = sistem / "nltk_data"
    (kok / "tokenizers" / "punkt_tab" / "turkish").mkdir(parents=True)
    for yol in (kok, kok / "tokenizers", kok / "tokenizers" / "punkt_tab"):
        yol.chmod(0o775)

    # conftest bu değişkeni ayarlar; gerçek masaüstü çalışmasını taklit et.
    ortam = {k: v for k, v in os.environ.items()
             if k not in ("PDFCHAT_SYSTEM_DIR", "NLTK_DATA")}
    ortam["PDFCHAT_DATA_DIR"] = str(veri)
    ortam["PDFCHAT_AUTO_DOWNLOAD"] = "0"

    kod = textwrap.dedent(
        """
        import os
        import pdf_chat_app_v44  # noqa: F401  (ortam değişkenlerini kurar)
        import pdfchat_models as m
        m.prepare_nltk_data_dir("punkt_tab")
        print(os.environ["PDFCHAT_SYSTEM_DIR"])
        """
    )
    sonuc = subprocess.run(
        [sys.executable, "-c", kod], cwd=str(ROOT / "src"), env=ortam,
        capture_output=True, text=True, timeout=300,
    )
    assert sonuc.returncode == 0, sonuc.stderr[-2000:]
    assert sonuc.stdout.strip() == str(sistem)
    # Grup yazma biti kalktı: NLTK artık klasörü güvenilir sayar.
    assert stat.S_IMODE(kok.stat().st_mode) == 0o755
