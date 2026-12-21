import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LOCAL = re.compile(r"01[0125][0-9]{8}")


def normalize_phone(raw: str) -> str | None:
    """Egyptian mobile as 01XXXXXXXXX, or None if invalid."""
    value = re.sub(r"[\s\-()]", "", raw.translate(_DIGITS))
    for prefix in ("+20", "0020", "20"):
        if value.startswith(prefix) and len(value) == len(prefix) + 10:
            value = "0" + value[len(prefix):]
            break
    return value if _LOCAL.fullmatch(value) else None


def to_e164(normalized: str) -> str:
    return "+2" + normalized
