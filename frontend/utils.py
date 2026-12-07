"""Frontend helpers (pure functions, testable)."""


def calc_discount_percent(old_price, price):
    """Calculate discount percentage from old and current prices.

    Returns an int (rounded) or None if inputs are invalid.
    """
    try:
        old = float(old_price)
        cur = float(price)
    except (TypeError, ValueError):
        return None
    if old <= 0 or cur < 0 or cur > old:
        return None
    return int(round((old - cur) / old * 100))


def display_discount(old_price, price, emall_discount):
    """Single source for the displayed discount percentage.

    Prefers the value provided by emall when it is present and positive;
    otherwise falls back to a value calculated from the two prices.
    """
    try:
        if emall_discount is not None and float(emall_discount) > 0:
            return int(round(float(emall_discount)))
    except (TypeError, ValueError):
        pass
    return calc_discount_percent(old_price, price)


def format_price_per_measure(value, currency, unit=None):
    """Format price-per-measure, returning None for missing/zero/invalid."""
    if value in (None, 0, 0.0, "0", ""):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if v <= 0:
        return None
    unit_txt = (" " + str(unit)) if unit else ""
    return "\u0426\u0435\u043d\u0430 \u0437\u0430" + unit_txt + ": " + (("%.2f" % v).rstrip("0").rstrip(".")) + " " + str(currency)
