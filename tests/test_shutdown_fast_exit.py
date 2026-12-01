"""Kapanışta yarım kalan arka plan işi varsa main() yorumlayıcı yıkımını atlar.

Gerçek Docker koşusunda uygulama "sonlandı" dedikten sonra yarım ONNX işiyle
yorumlayıcı sonlandırması yarışıp süreç 139 ile öldü. Kayıtlar zaten
tamamlandığı için, tamamlanmamış iş bayrağıyla main() `os._exit(0)` ile hızlı
çıkar; normal tamamlanmada davranış değişmez.
"""
import pytest

import pdf_chat_app_v44 as app


class FakeApp:
    def __init__(self):
        self.mainloop_called = False

    def mainloop(self):
        self.mainloop_called = True


@pytest.fixture()
def fake_main(monkeypatch):
    monkeypatch.setattr(app, '_run_startup_regression_guards', lambda: [])
    monkeypatch.setattr(app, 'PDF_ENGINE', 'pymupdf')
    monkeypatch.setattr(app, 'App', FakeApp)
    calls = []

    def fake_exit(code):
        calls.append(code)
        raise SystemExit(code)

    monkeypatch.setattr(app.os, '_exit', fake_exit)
    return calls


def test_incomplete_background_work_exits_without_interpreter_teardown(fake_main, monkeypatch):
    monkeypatch.setattr(app, '_BACKGROUND_INCOMPLETE_AT_SHUTDOWN', True)
    with pytest.raises(SystemExit) as exc:
        app.main()
    assert exc.value.code == 0
    assert fake_main == [0]


def test_normal_completion_uses_regular_return(fake_main, monkeypatch):
    monkeypatch.setattr(app, '_BACKGROUND_INCOMPLETE_AT_SHUTDOWN', False)
    app.main()
    assert fake_main == []
