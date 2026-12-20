from __future__ import annotations
import datetime as dt
from decimal import Decimal
import re

_EMPTY = {"", "-", "n/a", "na", "null", "none"}
_TASHKENT = dt.timezone(dt.timedelta(hours=5))

def _empty(value):
    return value is None or (isinstance(value, str) and value.strip().casefold() in _EMPTY)

def parse_amount(value) -> Decimal | None:
    if _empty(value):
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("invalid amount")
    if isinstance(value, (int, Decimal)):
        amount = Decimal(value)
        if not amount.is_finite() or amount.as_tuple().exponent < -2:
            raise ValueError("invalid amount")
        return amount.quantize(Decimal("0.01"))

    s = value.strip()
    s = re.sub(r"[\s\u00a0\u202f\u2009]+", "", s)
    s = re.sub(r"(?i)(so'm|som|uzs|usd|kzt)", "", s).replace("$", "")
    if not s or not re.fullmatch(r"-?[0-9.,]+", s):
        raise ValueError("invalid amount")
    sign = ""
    if s.startswith("-"):
        sign, s = "-", s[1:]
    if not s or s.startswith((".", ",")) or s.endswith((".", ",")):
        raise ValueError("invalid amount")
    dots, commas = s.count("."), s.count(",")
    decimal_sep = None
    if dots and commas:
        decimal_sep = "." if s.rfind(".") > s.rfind(",") else ","
    elif dots or commas:
        sep = "." if dots else ","
        pieces = s.split(sep)
        if len(pieces) == 2 and len(pieces[1]) in (1, 2):
            decimal_sep = sep
    if decimal_sep:
        thousands_sep = "," if decimal_sep == "." else "."
        whole, fraction = s.rsplit(decimal_sep, 1)
        if thousands_sep in fraction or not fraction.isdigit() or len(fraction) > 2:
            raise ValueError("invalid amount")
    else:
        whole, fraction = s, ""
        thousands_sep = "." if dots else "," if commas else None
    if thousands_sep and thousands_sep in whole:
        groups = whole.split(thousands_sep)
        if (not groups[0].isdigit() or not 1 <= len(groups[0]) <= 3 or
                any(not g.isdigit() or len(g) != 3 for g in groups[1:])):
            raise ValueError("invalid amount")
        whole = "".join(groups)
    elif not whole.isdigit():
        raise ValueError("invalid amount")
    try:
        return Decimal(sign + whole + ("." + fraction if fraction else "")).quantize(Decimal("0.01"))
    except Exception as exc:
        raise ValueError("invalid amount") from exc


def parse_datetime(value) -> dt.datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError("invalid datetime")
    s = str(value).strip()
    try:
        if re.fullmatch(r"\d{9,11}", s):
            return dt.datetime.fromtimestamp(int(s), tz=dt.timezone.utc).astimezone(_TASHKENT).replace(tzinfo=None)
        timezone_pattern = r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})"
        if re.fullmatch(timezone_pattern, s):
            parsed = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
            return parsed.astimezone(_TASHKENT).replace(tzinfo=None)
        formats = (
            (r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", "%Y-%m-%d %H:%M:%S"),
            (r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}", "%Y-%m-%d %H:%M"),
            (r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}", "%d.%m.%Y %H:%M:%S"),
            (r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}", "%d.%m.%Y %H:%M"),
            (r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}", "%m/%d/%Y %H:%M:%S"),
            (r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", "%m/%d/%Y %H:%M"),
        )
        for pattern, fmt in formats:
            if not re.fullmatch(pattern, s):
                continue
            # strptime accepts either a space or a T for the ISO forms.
            candidate = s.replace("T", " ") if "%Y" in fmt else s
            try:
                return dt.datetime.strptime(candidate, fmt)
            except ValueError:
                pass
    except (ValueError, OverflowError, OSError) as exc:
        raise ValueError("invalid datetime") from exc
    raise ValueError("invalid datetime")


def parse_date(value) -> dt.date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if not isinstance(value, str):
        raise ValueError("invalid date")
    s = value.strip()
    formats = (
        (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
        (r"\d{2}\.\d{2}\.\d{4}", "%d.%m.%Y"),
        (r"\d{2}/\d{2}/\d{4}", "%m/%d/%Y"),
    )
    for pattern, fmt in formats:
        if not re.fullmatch(pattern, s):
            continue
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError("invalid date")


def parse_weight(value) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("invalid weight")
    s = str(value).strip()
    match = re.fullmatch(r"([+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+))\s*(kg|g)?", s, re.IGNORECASE)
    if not match:
        raise ValueError("invalid weight")
    amount = Decimal(match.group(1).replace(",", "."))
    if not amount.is_finite():
        raise ValueError("invalid weight")
    if (match.group(2) or "").casefold() == "g":
        amount /= Decimal("1000")
    return float(amount.quantize(Decimal("0.001")))


def normalize_phone(value) -> str | None:
    if value is None:
        return None
    digits = "".join(re.findall(r"\d", str(value)))
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 9:
        return "+998" + digits
    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]
    return None
