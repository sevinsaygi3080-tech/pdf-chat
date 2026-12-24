"""aday-209: sessiz akış temizliği yerine görünür durum + history kilidi worker'da.

(a) `_clear_failed_stream` iptal yolunda durum göstermezdi (balon sessizce
    silinir, kullanıcı yanıtın neden gelmediğini görmezdi); artık iptal
    durumunda `warn` statü yazar. İptal olmayan yollarda statüye dokunmaz
    (çevrimdışı düşüş / hata yolları kendi bildirimini ayrıca verir).
(c) `_on_stream_finished` UI kuyruğunda bloklayan `history` kilidi alıyordu;
    geçmiş kaydı artık `on_complete` içinde worker thread'inde yazılır
    (normal worker ile aynı desen), UI callback'i yalnız UI günceller.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))

import pdf_chat_app_v44 as app  # noqa: E402

SRC = Path(app.__file__).read_text(encoding="utf-8")


def _sahte_self():
    durumlar = []
    obj = SimpleNamespace()
    obj.msg_area = SimpleNamespace(_msg_widgets=[], _streaming_active=True)
    obj._all_visible_messages = []
    obj._streaming_text_widgets = []
    obj.send_btn = SimpleNamespace(configure=lambda **kw: None)
    obj._send = lambda: None
    obj._set_status = lambda kind, msg: durumlar.append((kind, msg))
    obj.durumlar = durumlar
    return obj


def _sahte_ctx(iptal: bool):
    return SimpleNamespace(
        outer_bubble=SimpleNamespace(destroy=lambda: None),
        text_widget=object(),
        cancelled_ref=[iptal],
    )


def test_iptal_durumunda_uyari_statu_yazilir():
    obj = _sahte_self()
    app.App._clear_failed_stream(obj, _sahte_ctx(iptal=True))
    assert obj.durumlar == [("warn", "İptal edildi")]
    assert obj.msg_area._streaming_active is False


def test_iptal_degilse_statuye_dokunulmaz():
    obj = _sahte_self()
    app.App._clear_failed_stream(obj, _sahte_ctx(iptal=False))
    assert obj.durumlar == []


def test_history_kaydi_on_complete_icinde_workerda():
    on_complete_bolgesi = SRC.split("def on_complete")[1].split("def _on_stream_finished")[0]
    assert 'lock_mgr.acquire("history")' in on_complete_bolgesi
    bitis_bolgesi = SRC.split("def _on_stream_finished")[1].split("def _clear_failed_stream")[0]
    assert 'lock_mgr.acquire("history")' not in bitis_bolgesi
