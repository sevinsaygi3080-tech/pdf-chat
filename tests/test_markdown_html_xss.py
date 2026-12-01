"""_markdown_to_html_content kaçış ve stored-XSS regresyon testleri."""
import pdf_chat_app_v44 as app


def test_stash_enjeksiyonu_kaçılır():
    payload = "Merhaba \x00STASH0\x00<img src=x onerror=alert(1)>"
    out = app._markdown_to_html_content(payload)
    assert "<img" not in out
    assert "&lt;img" in out


def test_nul_karakteri_atılır():
    out = app._markdown_to_html_content("a\x00b")
    assert "\x00" not in out


def test_normal_markdown_korunur():
    out = app._markdown_to_html_content("**kalın** ve `kod`")
    assert "<strong>kalın</strong>" in out
    assert "<code>kod</code>" in out


def test_kod_bloğu_yer_tutucusu():
    out = app._markdown_to_html_content("```\n<script>alert(1)</script>\n```")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out