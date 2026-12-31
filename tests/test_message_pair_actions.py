"""Mesaj çifti silme ve son yanıtı yeniden üretme — geçmiş işlemleri.

Kullanıcı isteği: soru ve yanıt için silme düğmesi + yanıt yeniden üretme.
Kaynak doğrulama self.history üzerinde saf yardımcılarla yapılır; UI yeniden
çizimi ve oturum kaydı testlerde sahte işbirlikçilerle kaydedilir.
"""
from __future__ import annotations

import pdf_chat_app_v44 as app


def U(t: str, mid: str | None = None) -> dict:
    msg = {"role": "user", "content": t}
    if mid:
        msg["id"] = mid
    return msg


def A(t: str, mid: str | None = None) -> dict:
    msg = {"role": "assistant", "content": t}
    if mid:
        msg["id"] = mid
    return msg


def _fake_app(history: list[dict], path: str = "/tmp/kitap.pdf") -> tuple:
    calls = {"save": 0, "save_kwargs": [], "load": 0, "send": 0, "status": [], "box": []}

    class Box:
        def delete(self, *a):
            calls["box"].append(("delete",) + a)

        def insert(self, *a):
            calls["box"].append(("insert",) + a)

    inst = app.App.__new__(app.App)
    inst.history = history
    inst.active_pdf_path = path
    inst.pdf_histories = {path: list(history)}
    inst.chat_box = Box()
    def _save(**kwargs):
        calls["save"] += 1
        calls["save_kwargs"].append(kwargs)

    inst._save_pdf_sessions = _save
    inst._load_history_to_ui = lambda h: calls.__setitem__("load", calls["load"] + 1)
    inst._send = lambda: calls.__setitem__("send", calls["send"] + 1)
    inst._set_status = lambda kind, text: calls["status"].append((kind, text))
    return inst, calls


# ── saf yardımcılar ──


def test_pair_indices_basic_positions():
    h = [U("s1"), A("c1"), U("s2"), A("c2")]
    assert app.message_pair_indices(h, 0) == (0, 1)
    assert app.message_pair_indices(h, 1) == (0, 1)
    assert app.message_pair_indices(h, 3) == (2, 3)


def test_pair_indices_malformed_structures():
    assert app.message_pair_indices([U("tek")], 0) is None  # cevabı olmayan soru
    assert app.message_pair_indices([A("ilk")], 0) is None  # öncesinde soru yok
    assert app.message_pair_indices([U("s"), A("c")], 5) is None  # aralık dışı
    h = [U("s"), {"role": "system", "content": "x"}, A("c")]
    assert app.message_pair_indices(h, 0) is None  # eşleşen rol zinciri bozuk


def test_last_regenerable_answer():
    assert app.last_regenerable_answer_index([U("s"), A("c")]) == 1
    assert app.last_regenerable_answer_index([U("s"), A("c"), U("yeni")]) is None
    assert app.last_regenerable_answer_index([A("yalnız")]) is None
    assert app.last_regenerable_answer_index([]) is None
    assert app.last_regenerable_answer_index([U("s")]) is None


# ── App metotları (sahte işbirlikçiler) ──


def test_delete_message_pair_removes_question_and_answer():
    u1, a1, u2, a2 = U("s1", "id-u1"), A("c1", "id-a1"), U("s2"), A("c2")
    inst, calls = _fake_app([u1, a1, u2, a2])
    inst._delete_message_pair(u1)
    assert inst.history == [u2, a2]
    assert inst.pdf_histories[inst.active_pdf_path] == [u2, a2]
    assert calls["save"] == 1 and calls["load"] == 1
    assert calls["save_kwargs"][0]["deleted_ids_by_pdf"] == {
        inst.active_pdf_path: {"id-u1", "id-a1"}}
    assert calls["status"] and calls["status"][0][0] == "ok"


def test_delete_message_pair_from_assistant_side():
    u1, a1, u2, a2 = U("s1", "id-u1"), A("c1", "id-a1"), U("s2"), A("c2")
    inst, calls = _fake_app([u1, a1, u2, a2])
    inst._delete_message_pair(a1)  # yanıttan tıklanınca sorusuyla silinmeli
    assert inst.history == [u2, a2]
    assert calls["save_kwargs"][0]["deleted_ids_by_pdf"] == {
        inst.active_pdf_path: {"id-u1", "id-a1"}}
    assert calls["send"] == 0


def test_delete_message_pair_malformed_is_refused():
    inst, calls = _fake_app([U("tek")])
    inst._delete_message_pair(inst.history[0])
    assert len(inst.history) == 1  # değişmedi
    assert calls["save"] == 0 and calls["load"] == 0
    assert calls["status"] and calls["status"][0][0] == "warn"


def test_regenerate_last_answer_resends_question_via_send():
    u, a = U("soru bu", "id-u"), A("eski yanıt", "id-a")
    inst, calls = _fake_app([u, a])
    inst._regenerate_answer(a)
    assert inst.history == []  # çift düşürüldü
    assert inst.pdf_histories[inst.active_pdf_path] == []
    assert ("insert", "1.0", "soru bu") in calls["box"]
    assert calls["save_kwargs"][0]["deleted_ids_by_pdf"] == {
        inst.active_pdf_path: {"id-u", "id-a"}}
    assert calls["send"] == 1
    assert calls["save"] == 1 and calls["load"] == 1


def test_regenerate_middle_answer_is_refused():
    u1, a1, u2, a2 = U("s1"), A("c1"), U("s2"), A("c2")
    inst, calls = _fake_app([u1, a1, u2, a2])
    inst._regenerate_answer(a1)  # son yanıt değil
    assert inst.history == [u1, a1, u2, a2]
    assert calls["send"] == 0 and calls["save"] == 0
    assert calls["status"] and calls["status"][0][0] == "warn"
