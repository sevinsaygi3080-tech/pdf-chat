"""İki ayrı süreç aynı PDF oturumuna eşzamanlı yazdığında mesaj kaybı olmamalı."""
from __future__ import annotations

import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]

_YAZICI = r'''
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import pdf_chat_app_v44 as app

pdf, sid, who, adet, kapi = (
    sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), Path(sys.argv[6]))
(kapi / f"{who}.hazir").write_text("ok", encoding="utf-8")
while not (kapi / "git").exists():
    time.sleep(0.005)
for i in range(adet):
    mesajlar = app.load_pdf_session(pdf, sid) or []
    mesajlar.append({"role": "assistant", "content": f"{who}-{i}"})
    app.save_pdf_session(pdf, sid, mesajlar)
'''


def test_iki_surec_ayni_oturuma_kirkar_mesaj_yazar(tmp_path):
    pdf = tmp_path / "iki-surec.pdf"
    pdf.write_bytes(b"%PDF-1.4 iki surec")
    sid = "20270101_000000_aaaa1111"
    veri = tmp_path / "user"
    env = os.environ.copy()
    env["PDFCHAT_DATA_DIR"] = str(veri)
    env["PDFCHAT_SYSTEM_DIR"] = str(tmp_path / "system")
    env["XDG_CONFIG_HOME"] = str(tmp_path / "home" / ".config")
    env["XDG_DATA_HOME"] = str(tmp_path / "home" / ".local" / "share")
    yollar = [str(KOK / "src")]
    for yol in sys.path:
        if yol and yol not in yollar:
            yollar.append(yol)
    env["PYTHONPATH"] = os.pathsep.join(yollar)

    yazici = tmp_path / "yazici.py"
    yazici.write_text(_YAZICI, encoding="utf-8")
    kapi = tmp_path / "kapi"
    kapi.mkdir()
    surecler = [
        subprocess.Popen(
            [sys.executable, str(yazici), str(KOK / "src"), str(pdf),
             sid, who, "40", str(kapi)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        for who in ("A", "B")
    ]
    try:
        for who in ("A", "B"):
            son = time.monotonic() + 60
            while not (kapi / f"{who}.hazir").exists():
                assert time.monotonic() < son, f"{who} süreci hazır olamadı"
                time.sleep(0.01)
        (kapi / "git").write_text("git", encoding="utf-8")
        for surec in surecler:
            _, hata = surec.communicate(timeout=180)
            assert surec.returncode == 0, f"alt süreç düştü: {hata[-2000:]}"
    finally:
        for surec in surecler:
            if surec.poll() is None:
                surec.kill()
                surec.wait(timeout=10)

    dosya = next((veri / "pdf_sessions").glob("*.toml"))
    ham = tomllib.loads(dosya.read_text(encoding="utf-8"))
    mesajlar = ham[f"session_{sid}"]
    icerikler = [m["content"] for m in mesajlar]
    assert len(icerikler) == 80
    assert {c for c in icerikler if c.startswith("A-")} == {
        f"A-{i}" for i in range(40)}
    assert {c for c in icerikler if c.startswith("B-")} == {
        f"B-{i}" for i in range(40)}
    assert len({m["id"] for m in mesajlar}) == 80
