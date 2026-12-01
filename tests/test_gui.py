import os
import pytest

@pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 ekranı gerekli (xvfb-run ile çalıştırın)')
def test_application_window():
    import pdf_chat_app_v44 as app
    window = app.App()
    try:
        window.update_idletasks()
        window.update()
        assert window.winfo_exists()
        assert 'PDF Chat' in window.title()
    finally:
        window.destroy()
