"""aday-165: uygulama PDFCHAT_SYSTEM_DIR değişkenini kendisi kurar.

Uygulama sistem dizinini DATA_DIR'den türetiyordu ama değişkeni yazmıyordu.
pdfchat_models klasörü bu yüzden "bizim değil" sanıp NLTK izin onarımını
atlıyordu. conftest değişkeni ayarladığı için gerçek durum yalnız alt
süreçte görünür. İzin onarımının kendisi test_nltk_permissions.py'de.
"""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

ROOT = Path(__file__).resolve().parents[1]


def test_165_uygulama_sistem_dizinini_ortama_yazar(tmp_path):
    ortam = {k: v for k, v in os.environ.items()
             if k not in ("PDFCHAT_SYSTEM_DIR", "NLTK_DATA")}
    ortam["PDFCHAT_DATA_DIR"] = str(tmp_path / "data" / "user")
    ortam["PDFCHAT_AUTO_DOWNLOAD"] = "0"
    # conftest HOME'u geçici klasöre çevirdiği için alt süreç kullanıcı
    # site-packages'ını (~/.local) bulamaz; çalışma anındaki yolu devret.
    ortam["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)

    kod = textwrap.dedent(
        """
        import os
        import pdf_chat_app_v44  # noqa: F401  (ortam değişkenlerini kurar)
        from pdfchat_models import system_dir
        print("SYS=" + os.environ["PDFCHAT_SYSTEM_DIR"])
        print("GOR=" + str(system_dir()))
        """
    )
    sonuc = subprocess.run(
        [sys.executable, "-c", kod], cwd=str(ROOT / "src"), env=ortam,
        capture_output=True, text=True, timeout=300,
    )
    assert sonuc.returncode == 0, sonuc.stderr[-2000:]

    # Günlük satırları da stdout'a düşebilir; yalnız işaretli satırlar okunur.
    deger = dict(s.split("=", 1) for s in sonuc.stdout.splitlines() if s.startswith(("SYS=", "GOR=")))
    yazilan, gorulen = deger["SYS"], deger["GOR"]
    assert yazilan == str(tmp_path / "data" / "system")
    # pdfchat_models de aynı klasörü görür; onarım artık atlanmaz.
    assert gorulen == yazilan
