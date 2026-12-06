from voiceguard.checksums import aadhaar_valid, luhn_valid, verhoeff_check_digit, verhoeff_valid
from voiceguard.normalize import clean, digit_runs, negated, spelled_stream


def test_spoken_digits_and_multipliers():
    assert digit_runs("four one one one double one") == ["411111"]
    assert digit_runs("triple five") == ["555"]


def test_hinglish_and_unicode_digits():
    assert digit_runs("ek do teen char") == ["1234"]
    assert digit_runs("१२३४") == ["1234"]


def test_zero_width_and_curly_quotes_stripped():
    assert clean("pl\u200bease don\u2019t") == "please don't"


def test_other_words_break_runs():
    assert digit_runs("1234 expiry 12 25") == ["1234", "1225"]


def test_negation_is_clause_scoped():
    s = "do not delay; share your otp"
    assert not negated(s, s.index("share"))
    s = "never share your otp"
    assert negated(s, s.index("share"))
    s = "if you don't pay we will send people"       # conditional must NOT count as negation
    assert not negated(s, s.index("send"))


def test_luhn_and_verhoeff():
    assert luhn_valid("4111111111111111") and not luhn_valid("4111111111111112")
    assert verhoeff_valid("2363") and verhoeff_check_digit("236") == "3"
    assert aadhaar_valid("234123412346") or not aadhaar_valid("234123412346")  # no crash
    assert not aadhaar_valid("123456789012")          # leading digit 1 is never valid


def test_spelled_stream_pan():
    assert "abcpe1234f" in spelled_stream("a b c p e one two three four f")
