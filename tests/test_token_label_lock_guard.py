"""Aday 17: _update_token_label kilit-meşgul dayanıklılığı.

Kullanıcı vakası: arka plan FastEmbed semantic dizinlemesi "pdf" kilidini
tutarken sağlayıcı düğmesi (_switch → _update_token_label) UI iş parçacığında
5 sn'lik lock-timeout RuntimeError ile çöküyor ve anahtar girişi paneli
açılmıyordu. Yama: kilit meşgulse etiket korunur; "pdf" meşgulse 1500 ms
sonra sessiz yeniden-deneme planlanır.
"""

from __future__ import annotations

import contextlib
import types

import pdf_chat_app_v44 as a


class SahteKilitYoneticisi:
    """lock_mgr taklidi: 'meşgul' kümesindeki adlar RuntimeError fırlatır."""

    def __init__(self, meşgul: set[str]):
        self.meşgul = meşgul

    @contextlib.contextmanager
    def acquire(self, *adlar: str):
        for ad in adlar:
            if ad in self.meşgul:
                raise RuntimeError(f"Lock timeout: {ad} — olası deadlock")
        yield

    # aday-90n: _update_token_label artık try_acquire_ctx kullanıyor
    # (UI beklemesiz); sahte-yönetici aynı sözleşmeyi sunar
    def try_acquire(self, name: str, timeout: float = 0) -> bool:
        return name not in self.meşgul

    def release(self, name: str) -> None:
        pass

    @contextlib.contextmanager
    def try_acquire_ctx(self, name: str, timeout: float = 0):
        yield self.try_acquire(name)


def _örnek(monkeypatch, meşgul: set[str], metin: str):
    """__init__ çağrılmadan minimum App iskeleti (gerçek metod + gerçek
    pdf_text property'si çalışır; Tk gerektiren parçalar sahte)."""
    monkeypatch.setattr(a, "lock_mgr", SahteKilitYoneticisi(meşgul))
    monkeypatch.setattr(a, "calc_context_budget", lambda *args, **kw: (1000, None, None))
    s = object.__new__(a.App)
    s.provider = "ollama"
    s.model_var = types.SimpleNamespace(get=lambda: "test-model")
    s.active_pdf_path = "/test/belge.pdf"
    s.pdfs = {"/test/belge.pdf": {"text": metin, "pages": 3}}
    s.history = []
    yakalanan: dict = {}
    s.token_lbl = types.SimpleNamespace(configure=lambda **kw: yakalanan.update(kw))
    after_kayıt: list = []
    s.after = lambda ms, fn=None: after_kayıt.append((ms, fn))
    return s, yakalanan, after_kayıt


def test_pdf_kilidi_meşgulken_çökmez_ve_yeniden_dener(monkeypatch):
    s, yakalanan, after_kayıt = _örnek(monkeypatch, {"pdf"}, "merhaba dünya")
    # Yama öncesi davranış: RuntimeError yükselirdi (kullanıcı vakası).
    s._update_token_label()
    assert not yakalanan, "meşgulken etiket dokunulmadan korunmalı"
    assert len(after_kayıt) == 1 and after_kayıt[0][0] == 1500
    assert getattr(after_kayıt[0][1], "__name__", "") == "_update_token_label"


def test_history_kilidi_meşgulken_çökmez_ve_deneme_planlamaz(monkeypatch):
    s, yakalanan, after_kayıt = _örnek(monkeypatch, {"history"}, "merhaba dünya")
    s._update_token_label()
    assert not yakalanan
    assert after_kayıt == []


def test_kilitler_boşken_etiket_normal_yazılır(monkeypatch):
    metin = "kelime " * 50
    s, yakalanan, after_kayıt = _örnek(monkeypatch, set(), metin)
    s._update_token_label()
    beklenen = a.estimate_tokens(metin)
    assert f"~{beklenen:,} token" in yakalanan["text"]
    assert after_kayıt == []
