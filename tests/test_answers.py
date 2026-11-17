from fractions import Fraction

from guide.answers import extract_answer, gold_answer, is_correct, normalize_number


def test_normalize():
    assert normalize_number("1,200") == normalize_number("$1200") == normalize_number("1200.0") == Fraction(1200)


def test_gold():
    assert gold_answer("blah <<6*8=48>> 48\n#### 48") == 48


def test_extract_patterns():
    assert extract_answer("so 6 x 8 = 48.\nThe answer is 50.") == 50
    assert extract_answer("#### 72") == 72
    assert extract_answer("total 3 then 9") == 9
    assert is_correct("The answer is $1,200.", Fraction(1200))
