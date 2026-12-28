#!/usr/bin/env python3
"""dis-rapor-5 R1–R7 repro-betikleri (aday-52 doğrulaması, 2026-11-12).

Self-contained: SRC ortam-değişkeni ile verilen src/ ağacına karşı koşar
(varsayılan: bu betiğin ../src'si). Her blok NÖTR sonuç basar — koruma
VAR/YOK; okuma koşulan ağacın durumuna göredir:

  R1 A3  yol-traversali   (yamalı: raise beklenir | yamasız: geçer)
  R2 A4  gzip-bomba       (yamalı: corrupt-taşınır | yamasız: tam-açılır)
  R3 A1  ekili-unpickle   (yamalı: cache-miss | yamasız: kabul)
  R4 A9  loopback+302     (yamalı: ret | yamasız: takip)
  R5 Y1/Y2/Y3/Y5 yedek    (yamalı: anahtar-yok/symlink-yok/manifest-ret)
  R6 A14 doc-close        (yamalı: kapanır | yamasız: sızar)
  R7 A2/A8 izin           (umask-kanıtı; her iki ağaçta bilgi-verici)

Bağımlılıklar: yalnız stdlib + requests (R4) + ağacın kendi modülleri.
"""
import gzip
import json
import os
import pickle
import socketserver
import sys
import tempfile
import threading
import http.server
import zipfile
from collections import OrderedDict
from pathlib import Path

SRC = Path(os.environ.get("SRC", Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(SRC))

import pdf_chat_app_v44 as app  # noqa: E402
import pdfchat_yedek as yedek   # noqa: E402
import merged_auxiliary_modules as merged  # noqa: E402


def baslik(ad):
    print(f"\n=== {ad} ===")


def R1():
    baslik("R1 (A3) _to_absolute_path traversal")
    try:
        sonuc = app._to_absolute_path("../../etc/x.pdf")
        print(f"KORUMA YOK: traversal GEÇTİ → {sonuc}")
    except ValueError as e:
        print(f"KORUMA VAR: raise — {e}")
    try:
        print("mutlak:", app._to_absolute_path("/etc/passwd"),
              "(yamasız: aynen döner)")
    except ValueError as e:
        print("KORUMA VAR (aday-54):", e)


def R2():
    baslik("R2 (A4) gzip-bomba (200 MB sıfırlar)")
    ham = gzip.compress(b"\0" * (200 * 1024 * 1024))
    d = Path(tempfile.mkdtemp())
    gz = d / "oturum.json.gz"
    gz.write_bytes(ham)
    r = app.load_session_compressed(str(gz))
    corrupt = (d / "oturum.json.gz.corrupt").exists()
    if r is None and corrupt:
        print("KORUMA VAR: üst-sınır → .corrupt'a taşındı")
    else:
        print(f"KORUMA YOK: oturum açıldı ({r is not None}) — bomba tamamı-belleğe")


def R3():
    baslik("R3 (A1) indeks-önbelleğine ekili-pickle")
    yabanci = pickle.dumps(OrderedDict([("x", 1)]))
    anahtar = app._index_cache_key("/tmp/none.pdf", "bm25", "metin")
    cache = Path(app._INDEX_CACHE_DIR)
    cache.mkdir(parents=True, exist_ok=True)
    (cache / anahtar).write_bytes(yabanci)
    try:
        obj = app.load_index_from_disk("/tmp/none.pdf", "bm25", "metin")
        print("KORUMA VAR: cache-miss" if obj is None
              else f"KORUMA YOK: kabul → {type(obj).__name__}")
    finally:
        try:
            (cache / anahtar).unlink()
        except OSError:
            pass


def R4():
    baslik("R4 (A9) loopback + 302-yönlendirme")
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/vinc":
                self.send_response(302)
                self.send_header("Location", "/gercek.pdf")
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.end_headers()
                self.wfile.write(b"%PDF-1.4 test")

        def log_message(self, *a):
            pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        import requests
        if hasattr(app, "_guvenli_url_akisi"):
            try:
                app._guvenli_url_akisi(f"http://127.0.0.1:{port}/vinc", timeout=(2, 3))
                print("KORUMA YOK?: akış döndü (loopback reddedilmeliydi)")
            except ValueError as e:
                print(f"KORUMA VAR: {e}")
        else:
            r = requests.get(f"http://127.0.0.1:{port}/vinc", stream=True, timeout=5)
            print(f"KORUMA YOK: {r.status_code}; 302-takip → {r.url}")
    finally:
        srv.shutdown()


def R5():
    baslik("R5 (Y1/Y2/Y3/Y5) yedek")
    d = Path(tempfile.mkdtemp())
    kullanici = d / "kullanici"
    kullanici.mkdir()
    test_anahtar = "-".join(["GIZLI", "ANAHTAR", "123"])
    (kullanici / "settings.toml").write_text(
        f'groq_key = "{test_anahtar}"\ngroq_key_source = "settings"\n')
    dis = d / "dis-secret.txt"
    dis.write_text("DIS-VERI")
    (kullanici / "baglanti").symlink_to(dis)
    ok, yol, _n = yedek.yedek_olustur(kullanici, d / "yedek.zip")
    z = zipfile.ZipFile(yol)
    uye = {a: z.read(a) for a in z.namelist() if a != yedek._MANIFEST}
    anahtar_var = any(test_anahtar.encode() in v for v in uye.values())
    bag = [a for a in uye if a.endswith("baglanti")]
    sizinti = bool(bag) and b"DIS-VERI" in uye[bag[0]]
    print(f"Y2 anahtar-yedekte: {anahtar_var} | Y3 symlink-sızıntısı: {sizinti}")
    # Y5: yabancı-manifest
    kotu = d / "kotu.zip"
    with zipfile.ZipFile(kotu, "w") as zn:
        zn.writestr("user/x.txt", "v")
        zn.writestr(yedek._MANIFEST, json.dumps(
            {"uygulama": "baska", "surum": 1, "dosya_sayisi": 1}))
    hedef = d / "geri"
    hedef.mkdir()
    ok2, ileti, _n2 = yedek.yedekten_geri_yukle(kotu, hedef)
    print(f"Y5 yabancı-manifest: ok={ok2}"
          f"{'' if ok2 else f' → KORUMA VAR: {ileti}'}")
    # Y1: mevcut-ayar ezilmesi (arc = 'user/settings.toml')
    y1_z = d / "y1.zip"
    d2 = d / "kullanici2"
    d2.mkdir()
    (d2 / "settings.toml").write_text('groq_key = "YEDEKTEKI"\n')
    yedek.yedek_olustur(d2, y1_z)
    hedef2 = d / "geri2"
    hedef2.mkdir()
    (hedef2 / "settings.toml").write_text('groq_key = "GUNCEL"\n')
    yedek.yedekten_geri_yukle(y1_z, hedef2)
    son = (hedef2 / "settings.toml").read_text()
    print("Y1 ayar-ezildi:" , "GUNCEL" not in son,
          f"(son: {son.strip()!r})")


def R6():
    baslik("R6 (A14) PDFProcessor len(doc)-istisnası → doc.close()")
    kapanan = []

    class FakePage:
        def get_text(self):
            return "metin"

    class FakeDoc:
        metadata = {"title": "t"}

        def __len__(self):
            raise RuntimeError("bozuk doc")

        def __getitem__(self, i):
            return FakePage()

        def close(self):
            kapanan.append(1)

    import types
    eski = sys.modules.get("fitz")
    fake = types.ModuleType("fitz")
    fake.open = lambda p: FakeDoc()
    sys.modules["fitz"] = fake
    try:
        proc = merged.PDFProcessor()
        proc.validate_file = lambda p: True
        try:
            proc.extract_content("/tmp/sahte.pdf")
        except Exception:
            pass
    finally:
        if eski is not None:
            sys.modules["fitz"] = eski
        else:
            sys.modules.pop("fitz", None)
    print("doc.close() istisna-yolunda:", bool(kapanan),
          "→ KORUMA VAR (finally)" if kapanan else "→ KORUMA YOK (sızıntı)")


def R7():
    baslik("R7 (A2/A8) sabit-.tmp izin-generiği (umask 022)")
    os.umask(0o022)
    p = Path(tempfile.mkdtemp()) / "oturum.toml.tmp"
    with open(p, "wb") as f:
        f.write(b"x")
    print(f"sabit-.tmp yazımı → {oct(os.stat(p).st_mode & 0o777)} "
          "(0644 = sorun; yamalı akış mkstemp → 0600)")


if __name__ == "__main__":
    import traceback
    for _r in (R1, R2, R3, R4, R5, R6, R7):
        try:
            _r()
        except Exception:
            print(f"[{_r.__name__} beklenmeyen hata]")
            traceback.print_exc()
