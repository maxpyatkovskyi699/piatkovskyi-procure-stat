# Change A: First new function (reverse a string)
def reverse_text(raw: str) -> str:
    """Returns the string with its characters in reverse order."""
    return raw[::-1]


def normalize_title(raw: str) -> str:
    """Normalizes a procurement title by removing extra whitespace.

    Args:
        raw (str): The original title string.

    Returns:
        str: The normalized string, or an empty string if the input is empty.
    """
    # Check for None or an empty string (after stripping leading and trailing whitespace).
    if not raw or not raw.strip():
        return ""

    # Remove leading and trailing whitespace and normalize internal whitespace.
    cleaned_raw = raw.strip()
    return " ".join(cleaned_raw.split())


# Change B: Second new function (capitalize the first letter)
def capitalize_text(raw: str) -> str:
    """Converts the first character of the string to uppercase and the remaining characters to lowercase."""
    return raw.capitalize()
