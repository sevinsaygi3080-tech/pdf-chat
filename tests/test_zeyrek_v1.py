"""Zeyrek 1.1.0 tek dosya modülü — saf Python morfolojik analiz duman testleri."""
from pathlib import Path

import zeyrek_v1_combined as z


def test_modul_surumu_ve_kaynaklari():
    assert z.__version__ == "1.1.0"
    kok = Path(z.__file__).resolve().parent / "resources_zeyrek_v1"
    assert (kok / "tr" / "lexicon.cache").is_file()
    assert (kok / "tr" / "morphotactics.txt").is_file()
    assert (kok / "tokenization" / "abbreviations.txt").is_file()
    for ad in z.RootLexicon.DEFAULT_DICTIONARY_RESOURCES:
        assert (Path(z.__file__).resolve().parent / "resources_zeyrek_v1" / ad).is_file()


def test_morphanalyzer_temel_kokler():
    analyzer = z.MorphAnalyzer(pure_python=True)
    assert analyzer.analyze_word("kitabı")[0].lemma == "kitap"
    assert analyzer.analyze_word("evlerden")[0].lemma == "ev"
    assert analyzer.analyze_word("çocuklar")[0].lemma == "çocuk"


def test_tokenizasyon_ve_ozellikler():
    assert z.tokenization.tokenize_to_strings("kitaplar ve evler") == [
        "kitaplar", "ve", "evler"]
    attrs = z.calculate_phonetic_attributes("acak")
    assert any(a.name == "LastLetterVoiceless" for a in attrs)
