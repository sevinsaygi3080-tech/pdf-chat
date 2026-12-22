"""aday-202 modülerleştirme: uygulama sabitlerinin leaf-modülü.

AppConfig v44'ten pdfchat_app_config.py'ye taşındı; DATA_DIR v44'teki tek
kaynaktan enjekte edilir. Frozen dataclass davranışı ve ad kimliği korunur.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_leaf_modul_tek_basina_import_edilir():
    kod = (
        "import sys; sys.path.insert(0, %r); "
        "import pdfchat_app_config as m; "
        "assert 'pdf_chat_app_v44' not in sys.modules; "
        "assert hasattr(m, 'AppConfig'); print('OK')" % str(ROOT / "src")
    )
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True)
    assert son.returncode == 0, son.stderr
    assert "OK" in son.stdout


def test_ad_kimligi_frozen_ve_data_dir_enjeksiyonu():
    import pdf_chat_app_v44 as app
    import pdfchat_app_config as m

    assert app.AppConfig is m.AppConfig
    assert app.AppConfig.__dataclass_params__.frozen is True
    assert m.DATA_DIR == app.DATA_DIR
    assert app.CONFIG.SESSION_DIR == str(Path(app.DATA_DIR) / "sessions")
