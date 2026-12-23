import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LOCAL = re.compile(r"01[0125][0-9]{8}")
# Looks like a mobile, but no Egyptian operator uses these prefixes: it can never be a customer.
_REVIEW = re.compile(r"01[346789][0-9]{8}")


def _local(raw: str) -> str:
    value = re.sub(r"[\s\-()]", "", raw.translate(_DIGITS))
    for prefix in ("+20", "0020", "20"):
        if value.startswith(prefix) and len(value) == len(prefix) + 10:
            value = "0" + value[len(prefix):]
            break
    return value


def normalize_phone(raw: str) -> str | None:
    """Egyptian mobile as 01XXXXXXXXX, or None if invalid."""
    value = _local(raw)
    return value if _LOCAL.fullmatch(value) else None


def normalize_review_phone(raw: str) -> str | None:
    """The made-up number of the store review login as 01XXXXXXXXX, or None if it could be real."""
    value = _local(raw)
    return value if _REVIEW.fullmatch(value) else None


def to_e164(normalized: str) -> str:
    return "+2" + normalized
