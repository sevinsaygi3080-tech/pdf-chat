"""aday-75: ham-fd satır-okuyucu — BufferedReader/select desync kökü.

Üretim-kanıtı (11./13. koşum): ~260 KB'lik grup-satırı okunurken eski
select + BufferedReader.readline yolu, sonraki satırı userspace-tamponuna
çekiyordu; sonraki _oku çekirdek-borusunda select yapınca BOŞ görüyor ve
tam 1800 sn bekleyip kurban ediyordu (iki koşumda da kurban, grup-2
okumasından TAM 1800 sn sonra). Yeni yol: ham fd + kendi satır-tamponumuz.
"""
import json
import subprocess
import sys
import time

import pdfchat_embed_islem as ei


def _sahte_musteri(p):
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._surec = p
    m._ham_tampon = bytearray()
    return m


def _cocuk(govde):
    komut = ("import sys, time\n"
             + govde
             + "sys.stdout.flush()\n"
               "time.sleep(30)\n")
    return subprocess.Popen([sys.executable, "-c", komut],
                            stdout=subprocess.PIPE)


def test_buyuk_satir_sonraki_satir_aninda_okunur():
    """~49 KB'lik satır + hemen ardındaki satır: ikinci _oku ANINDA döner.

    Eski kodda ikinci okuma select'te bekleyip None dönerdi (üretimde
    1800 sn + kurban). Satır-uzunluğu, newline'ı ve ikinci satırı aynı
    8 KB'lik okuma-dilimine düşürecek şekilde ayarlı (deterministik).
    """
    # hedef: len(satir1) == 8192*6 + 100 → newline, 7. dilimin 100. baytında
    hedef = 8192 * 6 + 100
    pad = 0
    while True:
        satir1 = (json.dumps({"ok": True, "pad": "x" * pad}) + "\n").encode()
        if len(satir1) == hedef + 1:
            break
        pad += hedef + 1 - len(satir1)
    satir2 = json.dumps({"ok": True, "kimlik": ["a" * 64, 384]}).encode() + b"\n"
    # newline + satir2 toplamı, newline-diliminin kalanına sığmalı
    assert (len(satir1) % 8192) + len(satir2) < 8192

    govde = (f"sys.stdout.write({satir1.decode()!r})\n"
             f"sys.stdout.write({satir2.decode()!r})\n")
    p = _cocuk(govde)
    m = _sahte_musteri(p)
    try:
        t0 = time.monotonic()
        s1 = m._oku(timeout=5)
        s2 = m._oku(timeout=5)
        gecen = time.monotonic() - t0
        assert s1 and s1.get("pad"), "ilk satır okunamadı"
        assert s2 and s2.get("kimlik"), \
            "ikinci satır: tampon-desync geri döndü (aday-75 bozuldu)"
        assert gecen < 4.0, f"ikinci satır gecikmeli geldi: {gecen:.1f} sn"
    finally:
        p.kill()
        p.wait()


def test_zaman_asimi_kurban_davranisi_korundu():
    p = _cocuk("")  # hiçbir şey yazmaz
    m = _sahte_musteri(p)
    try:
        t0 = time.monotonic()
        assert m._oku(timeout=1) is None
        assert 0.5 < time.monotonic() - t0 < 3.0, "zaman-aşımı eşiği bozuldu"
        assert p.poll() is not None, "kurban-temizliği çalışmadı"
    finally:
        p.kill()
        p.wait()


def test_coklu_satir_sirayla_okunur():
    satirlar = [json.dumps({"i": i}) + "\n" for i in range(3)]
    govde = "".join(f"sys.stdout.write({s!r})\n" for s in satirlar)
    p = _cocuk(govde)
    m = _sahte_musteri(p)
    try:
        for beklenen in range(3):
            s = m._oku(timeout=5)
            assert s and s.get("i") == beklenen
    finally:
        p.kill()
        p.wait()


def test_eof_sonrasi_none():
    # gerçek-protokol gibi \n ile yazıp çıkar; sonra EOF → None
    p = _cocuk("sys.stdout.write('{\"ok\": true}\\n')\n")
    m = _sahte_musteri(p)
    try:
        assert m._oku(timeout=5) is not None
        son = time.monotonic() + 10
        while p.poll() is None and time.monotonic() < son:
            time.sleep(0.05)
        assert m._oku(timeout=2) is None  # EOF → None (eski davranış)
    finally:
        p.kill()
        p.wait()


def test_aday75_kaynak_pinleri():
    from pathlib import Path as _P
    src = _P(ei.__file__).read_text(encoding="utf-8")
    assert "aday-75: HAM-FD satır-okuyucu" in src
    assert "os.read(fd, 65536)" in src
    assert "def _kurban" in src and "def _json_coz" in src
    assert "self._ham_tampon = bytearray()" in src
