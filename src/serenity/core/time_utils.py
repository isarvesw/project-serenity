"""Trading calendar helpers for US equity markets."""
from __future__ import annotations

from datetime import date, timedelta

# ---------------------------------------------------------------------------
# US market holiday generation
# ---------------------------------------------------------------------------

_YEAR_MIN = 2015
_YEAR_MAX = 2030


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """Return the nth occurrence of a weekday in a given month.

    weekday: 0=Mon ... 6=Sun.  n: 1-based (1=first, 2=second, ...).
    """
    first = date(year, month, 1)
    # days until the target weekday from the 1st
    offset = (weekday - first.weekday()) % 7
    d = first + timedelta(days=offset + 7 * (n - 1))
    return d


def _last_weekday(year: int, month: int, weekday: int) -> date:
    """Return the last occurrence of a weekday in a given month."""
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)
    offset = (last_day.weekday() - weekday) % 7
    return last_day - timedelta(days=offset)


def _easter(year: int) -> date:
    """Compute Easter Sunday using the Anonymous Gregorian algorithm."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _observed(d: date) -> date:
    """If a holiday falls on Sat, observed Fri; on Sun, observed Mon."""
    if d.weekday() == 5:  # Saturday
        return d - timedelta(days=1)
    if d.weekday() == 6:  # Sunday
        return d + timedelta(days=1)
    return d


def _generate_holidays(year_start: int, year_end: int) -> set[date]:
    """Generate the set of US equity market holidays for [year_start, year_end]."""
    holidays: set[date] = set()
    for y in range(year_start, year_end + 1):
        # New Year's Day
        holidays.add(_observed(date(y, 1, 1)))
        # MLK Day -- 3rd Monday in January
        holidays.add(_nth_weekday(y, 1, 0, 3))
        # Presidents' Day -- 3rd Monday in February
        holidays.add(_nth_weekday(y, 2, 0, 3))
        # Good Friday -- 2 days before Easter Sunday
        holidays.add(_easter(y) - timedelta(days=2))
        # Memorial Day -- last Monday in May
        holidays.add(_last_weekday(y, 5, 0))
        # Juneteenth (observed since 2021)
        if y >= 2021:
            holidays.add(_observed(date(y, 6, 19)))
        # Independence Day
        holidays.add(_observed(date(y, 7, 4)))
        # Labor Day -- 1st Monday in September
        holidays.add(_nth_weekday(y, 9, 0, 1))
        # Thanksgiving -- 4th Thursday in November
        holidays.add(_nth_weekday(y, 11, 3, 4))
        # Christmas
        holidays.add(_observed(date(y, 12, 25)))
    return holidays


_HOLIDAYS: set[date] = _generate_holidays(_YEAR_MIN, _YEAR_MAX)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def is_trading_day(d: date) -> bool:
    """Return True if *d* is a US equity trading day (weekday, not a holiday)."""
    return d.weekday() < 5 and d not in _HOLIDAYS


def get_trading_days(start: date, end: date) -> list[date]:
    """Return a sorted list of trading days in [start, end] inclusive."""
    days: list[date] = []
    current = start
    while current <= end:
        if is_trading_day(current):
            days.append(current)
        current += timedelta(days=1)
    return days


def previous_trading_day(d: date) -> date:
    """Return the trading day immediately before *d*."""
    candidate = d - timedelta(days=1)
    while not is_trading_day(candidate):
        candidate -= timedelta(days=1)
    return candidate


def next_trading_day(d: date) -> date:
    """Return the trading day immediately after *d*."""
    candidate = d + timedelta(days=1)
    while not is_trading_day(candidate):
        candidate += timedelta(days=1)
    return candidate
