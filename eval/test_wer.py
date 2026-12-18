import pytest

from wer import corpus_wer, edit_distance, normalise, wer


def test_identical_is_zero():
    assert wer("kal shaam 5 baje", "Kal shaam 5 baje.") == 0.0


def test_one_substitution_in_four_words():
    assert wer("kal shaam 5 baje", "kal subah 5 baje") == pytest.approx(0.25)


def test_deletion_and_insertion():
    assert wer("a b c d", "a b c") == pytest.approx(0.25)
    assert wer("a b", "a b c d") == pytest.approx(1.0)


def test_empty_reference():
    assert wer("", "") == 0.0 and wer("", "x") == 1.0


def test_devanagari_kept_punctuation_dropped():
    assert normalise("कल, शाम 5 बजे!") == ["कल", "शाम", "5", "बजे"]


def test_corpus_weighting():
    # 1 error / 2 words and 0 errors / 8 words -> 1/10, not the mean of file WERs (0.25)
    assert corpus_wer([("a b", "a x"), ("a b c d e f g h", "a b c d e f g h")]) == pytest.approx(0.1)


def test_edit_distance():
    assert edit_distance(list("kitten"), list("sitting")) == 3
