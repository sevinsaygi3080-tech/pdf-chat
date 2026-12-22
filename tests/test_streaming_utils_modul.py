"""aday-202 modülerleştirme: akış yardımcılarının leaf-modülü.

StreamingTableBuffer / RepetitionDetector / ThreadTracker v44'ten
pdfchat_streaming_utils.py'ye taşındı. Modülün bağımsız import edilebildiğini
ve v44'ten birebir ihrak edildiğini kanıtlar — davranış değişikliği yok.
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
        "import pdfchat_streaming_utils as su; "
        "assert 'pdf_chat_app_v44' not in sys.modules; "
        "assert all(hasattr(su, n) for n in "
        "('StreamingTableBuffer','RepetitionDetector','ThreadTracker')); "
        "print('OK')" % str(ROOT / "src")
    )
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True)
    assert son.returncode == 0, son.stderr
    assert "OK" in son.stdout


def test_adlar_v44_ten_birebir_ihrak_edilir():
    import pdf_chat_app_v44 as app
    import pdfchat_streaming_utils as su

    assert app.StreamingTableBuffer is su.StreamingTableBuffer
    assert app.RepetitionDetector is su.RepetitionDetector
    assert app.ThreadTracker is su.ThreadTracker


def test_streaming_table_buffer_temel_akis():
    import pdfchat_streaming_utils as su

    cikti = []
    buf = su.StreamingTableBuffer(cikti.append)
    buf.feed("merhaba ")
    buf.feed("dunya")
    buf.finalize()
    assert "".join(cikti) == "merhaba dunya"
