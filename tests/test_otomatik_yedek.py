from pathlib import Path

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@GUI
def test_otomatik_yedek_yoksa_veya_eskidiyse_alinir(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        backups = Path(v44.DATA_DIR).parent / "backups"
        app._otomatik_yedek_kontrol()
        ilk = sorted(backups.glob("pdf-chat-yedek-*.zip"))
        assert len(ilk) == 1
        son = v44._son_yedek_oku(v44.DATA_DIR)
        assert son and Path(son["yol"]) == ilk[0]

        # Taze yedek varken ikinci yedek alınmaz.
        app._otomatik_yedek_kontrol()
        assert len(list(backups.glob("pdf-chat-yedek-*.zip"))) == 1

        # Eski zaman: yeniden yedek alınır.
        v44._son_yedek_yaz(v44.DATA_DIR, str(ilk[0]), "2020-01-01 00:00:00", 1)
        app._otomatik_yedek_kontrol()
        assert len(list(backups.glob("pdf-chat-yedek-*.zip"))) == 2
    finally:
        app.destroy()
