"""aday-76: kalıcılık-kanıt-kaydı + telemetri gürültü-polish (davranış-yoksunu).

15.-koşum kanıtı: semantik build İLK KEZ kullanıcı makinesinde tamamlandı
(1391.1 sn, 18 dilim). Kalan tek bağ önbellek-yazımının görünür kanıtıydı:
save_index_to_disk başarısı DEBUG'daydı (INFO koşumunda görünmez). Bu dosya
yeni INFO kaydını ve gürültü-azaltmayı pinler.
"""
from pathlib import Path

import pdfchat_embed_islem as ei
import pdf_chat_app_v44 as v44


def test_save_basarisi_info():
    src = Path(v44.__file__).read_text(encoding="utf-8")
    assert "%s indeks cache diske yazıldı: %s (%d B)" in src


def test_telemetri_gurultu_polish():
    src = Path(ei.__file__).read_text(encoding="utf-8")
    # çocuk-batch kaydı 64'te bir
    assert "_adim % max(64, batch) == 0" in src
    # grup-yanıtı DEBUG
    assert 'log.debug("Embed yanıtı: %d vektör (son=%s)"' in src
    # dilim-başı/bitişi + boş-son INFO kalır (18×~3 satır, makul)
    assert 'log.info("Embed isteği: %d metin (dilim %d/%d)"' in src
    assert 'log.info("Embed boş-son grubu alındı; dilim bitti")' in src
    assert 'log.info("Embed dilim tamamlandı: %d vektör", teslim)' in src
