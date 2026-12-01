"""Arayüz gliflerinin hedef fontta (DejaVu) kapsanma garantisi.

Kullanıcı bildirimi: Docker arayüzünde yazıların yanındaki simgeler görünmüyor.
Kök neden: Tk 8.6 glif başına font yedeklemesi yapmaz; imajdaki fonts-dejavu-core
1F3xx emojilerini ve ✕/✓/◔/■/ℹ gliflerini kapsamıyor → kutu/boş görünüm.
Çözüm: tüm arayüz simgeleri DejaVu'nun kapsadığı gliflere eşlendi. Bu test,
kaynağa sonradan eklenen her desteklenmeyen glifi paketlemeden yakalar.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
ft = pytest.importorskip("fontTools", exc_type=ImportError)
from fontTools.ttLib import TTFont  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "src"
RISKY = re.compile(r"[\u2190-\u2BFF\uFE0F\U0001F000-\U0001FAFF]")


def _dejavu_cmap() -> set[int]:
    font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if not font_path.exists():
        pytest.skip("DejaVuSans.ttf bulunamadı")
    return set(TTFont(str(font_path)).getBestCmap())


def test_ui_files_contain_only_dejavu_covered_symbols():
    cmap = _dejavu_cmap()
    offenders: dict[str, list[str]] = {}
    for path in sorted(SRC.glob("*.py")):
        missing = {
            f"U+{ord(ch):04X} {ch!r} ×{n}"
            for ch, n in __import__("collections").Counter(
                RISKY.findall(path.read_text())
            ).items()
            if ord(ch) not in cmap
        }
        if missing:
            offenders[path.name] = sorted(missing)
    assert not offenders, f"DejaVu kapsamayan glifler: {offenders}"


def test_ui_files_contain_no_variation_selector():
    for path in sorted(SRC.glob("*.py")):
        assert "\ufe0f" not in path.read_text(), f"{path.name} VS16 içeriyor"


def test_emoji_block_is_banned_from_ui_source():
    """1F3xx emojiler tamamıyla yasak: kapsama değişse bile kutu riski taşır."""
    for path in sorted(SRC.glob("*.py")):
        found = re.findall(r"[\U0001F000-\U0001FAFF]", path.read_text())
        assert not found, f"{path.name} emoji bloğu içeriyor: {sorted(set(found))}"
