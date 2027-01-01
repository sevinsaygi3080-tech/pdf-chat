"""Paketlenmiş Windows EXE duman betiği ve iş akışı testleri."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "windows_exe_duman.py"


def _yukle():
    spec = importlib.util.spec_from_file_location("windows_exe_duman", BETIK)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _sahte_exe(tmp_path: Path, govde: str) -> Path:
    exe = tmp_path / "pdf-chat.exe"
    exe.write_text(f"#!{sys.executable}\n{govde}", encoding="utf-8")
    exe.chmod(0o755)
    return exe


def test_basarili_exe_izleri_gorunce_durur(tmp_path):
    modul = _yukle()
    exe = _sahte_exe(
        tmp_path,
        "import os, time\n"
        "from pathlib import Path\n"
        "veri = Path(os.environ['PDFCHAT_DATA_DIR'])\n"
        "(veri / 'logs').mkdir(parents=True, exist_ok=True)\n"
        "(veri / 'logs' / 'pdfchat.log').write_text(\n"
        "    'Zeyrek hazır\\nSistem veri preloader tamamlandı\\n', encoding='utf-8')\n"
        "time.sleep(60)\n",
    )
    cikti = tmp_path / "cikti"
    assert modul.duman_kos(exe, cikti, 15) == 0
    assert (cikti / "exe_duman.log").is_file()
    assert "EXE dumanı OK" in (cikti / "duman-ozet.txt").read_text(encoding="utf-8")


def test_eksik_izli_exe_basarisiz(tmp_path):
    modul = _yukle()
    exe = _sahte_exe(
        tmp_path,
        "import os, time\n"
        "from pathlib import Path\n"
        "veri = Path(os.environ['PDFCHAT_DATA_DIR'])\n"
        "(veri / 'logs').mkdir(parents=True, exist_ok=True)\n"
        "(veri / 'logs' / 'pdfchat.log').write_text('Zeyrek hazır\\n', encoding='utf-8')\n"
        "time.sleep(60)\n",
    )
    assert modul.duman_kos(exe, tmp_path / "cikti", 2) == 1


def test_onceki_calismanin_logu_eski_basarili_saymaz(tmp_path):
    modul = _yukle()
    cikti = tmp_path / "cikti"
    (cikti / "user" / "logs").mkdir(parents=True)
    (cikti / "user" / "logs" / "pdfchat.log").write_text(
        "Zeyrek hazır\nSistem veri preloader tamamlandı\n", encoding="utf-8")
    exe = _sahte_exe(tmp_path, "import time\ntime.sleep(60)\n")
    assert modul.duman_kos(exe, cikti, 2) == 1


def test_markerdan_sonra_hata_kodu_basarisiz(tmp_path):
    modul = _yukle()
    exe = _sahte_exe(
        tmp_path,
        "import os, sys, time\n"
        "from pathlib import Path\n"
        "veri = Path(os.environ['PDFCHAT_DATA_DIR'])\n"
        "(veri / 'logs').mkdir(parents=True, exist_ok=True)\n"
        "(veri / 'logs' / 'pdfchat.log').write_text(\n"
        "    'Zeyrek hazır\\nSistem veri preloader tamamlandı\\n', encoding='utf-8')\n"
        "time.sleep(0.2)\n"
        "sys.exit(3)\n",
    )
    assert modul.duman_kos(exe, tmp_path / "cikti", 5) == 1


def test_is_akisi_paketlenmis_exeyi_indirip_kosar():
    akis = (KOK / ".github" / "workflows" / "windows-smoke.yml").read_text(encoding="utf-8")
    assert "windows-exe-smoke:" in akis
    assert "gh release download" in akis
    assert "Get-FileHash" in akis
    assert "scripts/windows_exe_duman.py" in akis
    assert "actions/upload-artifact@" in akis
