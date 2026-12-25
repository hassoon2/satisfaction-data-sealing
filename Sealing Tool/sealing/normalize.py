"""Normalization rules, version 1 (Table 7, section 3.4.5).

Every value is turned into one written form before it is hashed, so that a
difference in the way a value is written does not count as a change.
"""
import re
import unicodedata
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation

RULESET_VERSION = "1"

# A number written in plain form, e.g. 4, -4.50, .5, 1e3
_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?", re.ASCII)
# A number written with thousands separators, e.g. 1,234 or 12,345.6
_GROUPED = re.compile(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", re.ASCII)
# Dates and times as survey platforms and Excel write them
_ISO = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?)?"
    r"\s*(Z|[+-]\d{2}:?\d{2})?", re.ASCII)
_YMD = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2})(?: (\d{1,2}):(\d{2})(?::(\d{2}))?)?", re.ASCII)
_MDY = re.compile(
    r"(\d{1,2})/(\d{1,2})/(\d{4})(?: (\d{1,2}):(\d{2})(?::(\d{2}))?(?: ?([AaPp][Mm]))?)?", re.ASCII)
_SPACES = re.compile(r" {2,}")


def parse_offset(text):
    """'+03:00' -> a fixed time zone. The commitment fixes the zone this way."""
    m = re.fullmatch(r"([+-])(\d{2}):(\d{2})", text.strip())
    if not m:
        raise ValueError(f"Time zone must be written like +03:00, not {text!r}")
    minutes = int(m.group(2)) * 60 + int(m.group(3))
    return timezone(timedelta(minutes=minutes if m.group(1) == "+" else -minutes))


def _number(d):
    """Plain decimal form without trailing zeros: 4, 4.0 and 4.00 all give '4'."""
    if d.is_nan() or d.is_infinite():
        return str(d)
    if d == 0:
        return "0"
    return format(d.normalize(), "f")


def _iso(dt, tz):
    """ISO 8601 in UTC; a value without a time zone is read in the zone of the commitment."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    dt = dt.astimezone(timezone.utc)
    ms = (dt.microsecond + 500) // 1000          # keep milliseconds at most
    dt = dt.replace(microsecond=0) + timedelta(milliseconds=ms)
    text = dt.strftime("%Y-%m-%dT%H:%M:%S")
    if dt.microsecond:
        text += ".%03d" % (dt.microsecond // 1000)
    return text + "Z"


def _date_from_text(s, tz):
    """Return the ISO form if s is a date or date-time, otherwise None."""
    try:
        m = _ISO.fullmatch(s)
        if m:
            y, mo, d, h, mi, sec, frac, off = m.groups()
            us = int(frac.ljust(6, "0")) if frac else 0
            dt = datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(sec or 0), us)
            if off:
                if off == "Z":
                    dt = dt.replace(tzinfo=timezone.utc)
                else:
                    dt = dt.replace(tzinfo=parse_offset(off if ":" in off else off[:3] + ":" + off[3:]))
            return _iso(dt, tz)
        m = _YMD.fullmatch(s)
        if m:
            y, mo, d, h, mi, sec = m.groups()
            return _iso(datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(sec or 0)), tz)
        m = _MDY.fullmatch(s)                      # month/day/year, as Excel writes it (en-US)
        if m:
            mo, d, y, h, mi, sec, ampm = m.groups()
            hour = int(h or 0)
            if ampm:
                hour = hour % 12 + (12 if ampm.lower() == "pm" else 0)
            return _iso(datetime(int(y), int(mo), int(d), hour, int(mi or 0), int(sec or 0)), tz)
    except ValueError:                             # e.g. month 13: not a date, so it stays text
        return None
    return None


def text(s):
    """Unicode NFC, surrounding spaces removed, internal runs of spaces reduced to one."""
    s = unicodedata.normalize("NFC", str(s)).replace("\r\n", "\n").replace("\r", "\n")
    return _SPACES.sub(" ", s.strip())


def value(v, tz):
    """Normalize one cell value (any column except the response identifier)."""
    if v is None:
        return ""                                  # empty and missing: one representation
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return _number(Decimal(repr(v)))
    if isinstance(v, Decimal):
        return _number(v)
    if isinstance(v, datetime):
        return _iso(v, tz)
    if isinstance(v, date):
        return _iso(datetime(v.year, v.month, v.day), tz)
    if isinstance(v, time):
        return v.replace(microsecond=0).isoformat()
    s = text(v)
    if s == "":
        return ""
    if _NUMBER.fullmatch(s):
        try:
            return _number(Decimal(s))
        except InvalidOperation:
            return s
    if _GROUPED.fullmatch(s):
        return _number(Decimal(s.replace(",", "")))
    iso = _date_from_text(s, tz)
    return iso if iso is not None else s


def identifier(v):
    """The response identifier is text exactly as the platform issued it, without surrounding spaces.

    A change in its written form, such as a lost leading zero, is a change.
    """
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def column_name(v):
    """Columns are identified by name."""
    return text("" if v is None else v)
