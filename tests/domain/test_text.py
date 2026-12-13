from procure_stat.domain.text import normalize_title


def test_normalize_title() -> None:
    """Checks that procurement titles are normalized correctly by removing redundant whitespace."""
    assert normalize_title("  Capital   Repair  ") == "Capital Repair"
    assert normalize_title("Ukrzaliznytsia") == "Ukrzaliznytsia"
    assert normalize_title("   ") == ""
