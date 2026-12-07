from utils import calc_discount_percent, display_discount, format_price_per_measure


def test_calc_discount_percent_basic():
    assert calc_discount_percent(100, 80) == 20
    assert calc_discount_percent(15.9, 13.2) == 17
    assert calc_discount_percent(81.29, 56.9) == 30


def test_calc_discount_percent_invalid():
    assert calc_discount_percent(None, 10) is None
    assert calc_discount_percent(10, None) is None
    assert calc_discount_percent(0, 5) is None
    assert calc_discount_percent(10, 12) is None
    assert calc_discount_percent(10, 10) == 0


def test_display_discount_prefers_emall():
    assert display_discount(100, 80, 16) == 16
    assert display_discount(100, 80, None) == 20
    assert display_discount(100, 80, 0) == 20


def test_format_price_per_measure():
    assert format_price_per_measure(0, "BYN") is None
    assert format_price_per_measure(None, "BYN") is None
    expected = "\u0426\u0435\u043d\u0430 \u0437\u0430 \u043a\u0433: 94.8 BYN"
    assert format_price_per_measure(94.8, "BYN", "\u043a\u0433") == expected
    expected2 = "\u0426\u0435\u043d\u0430 \u0437\u0430: 94.8 BYN"
    assert format_price_per_measure(94.8, "BYN") == expected2
