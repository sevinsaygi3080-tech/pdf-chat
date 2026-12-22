"""aday-202 modülerleştirme: yapılandırma yöneticisinin leaf-modülü.

ConfigManager + _clean_none_values v44'ten pdfchat_config.py'ye taşındı.
Yol-çözümü v44'teki SYSTEM_CONFIG_FILE'den enjekte edilir. Bu test modülün
bağımsız import edilebildiğini ve v44'ten birebir ihrak edildiğini kanıtlar.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_leaf_modul_tek_basina_import_edilir():
    """Fresh subprocess'te v44'ü import etmeden modül yüklenebilir."""
    kod = (
        "import sys; sys.path.insert(0, %r); "
        "import pdfchat_config as cfg; "
        "assert 'pdf_chat_app_v44' not in sys.modules; "
        "assert hasattr(cfg, 'ConfigManager') and hasattr(cfg, '_clean_none_values'); "
        "print('OK')" % str(ROOT / "src")
    )
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True)
    assert son.returncode == 0, son.stderr
    assert "OK" in son.stdout


def test_adlar_v44_ten_birebir_ihrak_edilir():
    import pdf_chat_app_v44 as app
    import pdfchat_config as cfg

    assert app.ConfigManager is cfg.ConfigManager
    assert app._clean_none_values is cfg._clean_none_values
    # v44 veri-kökü hesaplandıktan sonra yolu enjekte eder
    assert cfg.SYSTEM_CONFIG_FILE == app.SYSTEM_CONFIG_FILE
    assert cfg.SYSTEM_CONFIG_FILE.endswith("config.toml")


def test_clean_none_values_toml_guvenligi():
    import pdfchat_config as cfg

    assert cfg._clean_none_values({"a": 1, "b": None, "c": [1, None, 2]}) == {
        "a": 1, "c": [1, 2]
    }
