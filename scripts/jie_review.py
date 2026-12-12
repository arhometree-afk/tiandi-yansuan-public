"""Twelve month-opening solar terms, expressed as naive fixed UTC+08:00.

Three clocks are retained: sxtwl, an independent inversion of the apparent
geocentric Sun from PyEphem, and the upstream pai_pan short series for audit.
The second clock never uses either of the other clocks as a seed. Seconds
resolve boundary cases numerically, not a guarantee of astronomical accuracy.

References:
https://rhodesmill.org/pyephem/radec.html
https://github.com/liberfa/erfa/blob/master/src/obl80.c
https://www.hko.gov.hk/en/gts/astronomy/Solar_Term.htm
"""

from datetime import datetime, timedelta
from functools import lru_cache
from math import atan2, cos, degrees, radians, sin, tan

import ephem
import calendar_snapshot as sxtwl
from vendor.bazi import pai_pan

_EAST8 = timedelta(hours=8)


def _apparent_longitude(utc: datetime) -> float:
    """Longitude of date in degrees. No topocentric observer or refraction."""
    moment = ephem.Date(utc)
    sun = ephem.Sun(moment)
    # Approximate TT for the slow change in obliquity only. The solar
    # position above already incorporates PyEphem's own delta-T model.
    jd_tt = ephem.julian_date(moment) + ephem.delta_t(moment) / 86400
    t = (jd_tt - 2451545.0) / 36525
    mean = (84381.448 - 46.8150 * t - 0.00059 * t**2 + 0.001813 * t**3) / 3600
    eps = radians(mean + 0.00256 * cos(radians(125.04 - 1934.136 * t)))
    ra, dec = sun.g_ra, sun.g_dec
    return degrees(atan2(sin(ra) * cos(eps) + tan(dec) * sin(eps), cos(ra))) % 360


def _crossing(year: int, month: int, target: int) -> datetime:
    """Solve a minor solar term in the first half of its civil month."""

    def distance(t):
        return (_apparent_longitude(t) - target + 180) % 360 - 180

    lo = datetime(year, month, 1) - _EAST8
    hi = lo + timedelta(days=15)
    if not distance(lo) <= 0 <= distance(hi):
        raise ValueError(f"太阳视黄经未包围交节点 {year}-{month:02d} {target}°")
    # Bracket width after 27 steps is under 0.01 s.
    for _ in range(27):
        mid = lo + (hi - lo) / 2
        if distance(mid) < 0:
            lo = mid
        else:
            hi = mid
    return lo + (hi - lo) / 2 + _EAST8


@lru_cache(maxsize=64)
def _year_rows(year: int) -> tuple:
    local = {}
    # sxtwl enumerates 立春 through the following 立春 inclusive. January's
    # 小寒 is in the previous list. JD2DD already returns UTC+8 values here.
    for y in (year - 1, year):
        for q in sxtwl.getJieQiByYear(y):
            if q.jqIndex % 2 == 0:
                continue
            d = sxtwl.JD2DD(q.jd)
            stamp = datetime(int(d.Y), int(d.M), int(d.D), int(d.h), int(d.m))
            stamp += timedelta(seconds=d.s)
            if stamp.year != year:
                continue
            index = ((q.jqIndex - 3) % 24) // 2
            if stamp.month != (index + 1) % 12 + 1 or local.setdefault(index, stamp) != stamp:
                raise ValueError(f"sxtwl 交节序列不一致 {year} / {index}")
    if set(local) != set(range(12)):
        raise ValueError(f"sxtwl 交节序列不完整 {year}")

    rows = []
    for month in range(1, 13):
        index = (month - 2) % 12
        target = (315 + 30 * index) % 360
        external = _crossing(year, month, target)
        original = pai_pan.solar_term_beijing(year, target).replace(tzinfo=None)
        rows.append((index, local[index], external, original))
    return tuple(rows)


def events(year: int) -> list[tuple[int, datetime, datetime, datetime]]:
    """Return twelve (month index, local, external, original) rows, 立春=0."""
    if type(year) is not int or not 1899 <= year <= 2101:
        raise ValueError("交节计算年份超出 1899–2101")
    return list(_year_rows(year))
