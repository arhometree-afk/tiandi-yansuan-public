"""Independent civil-day calendar audit for the portable skill.

The vendor module is never patched. Its conjunctions and independently
refined principal terms are grouped by calendar day with a +08:00 control.
Historical basis: https://ytliu0.github.io/ChineseCalendar/computation_simp.html
Near-midnight limits: https://www.hko.gov.hk/sc/gts/time/conversion.htm
"""

from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import calendar_snapshot as sxtwl
from jie_review import _apparent_longitude
from lunar_python import Solar
from vendor.bazi import pai_pan as engine


def _calendar_day(instant, historical):
    # Dates on the lunar almanac, never the user's birth time. 1914–1928
    # used Beijing mean time, here modelled at 116°25′ E. We do not model
    # pre-1914 apparent time or the old historical ephemeris.
    if historical and 1914 <= instant.year <= 1928:
        instant -= timedelta(minutes=14, seconds=20)
    return instant.date()


@lru_cache(maxsize=2800)
def _new_moon(k):
    return engine.jd_tt_to_beijing(engine.new_moon_jde(k))


@lru_cache(maxsize=5200)
def _principal_instant(year, longitude):
    """Use a low-order initial estimate, then solve for apparent longitude."""
    t = engine.solar_term_beijing(year, longitude)
    for _ in range(5):
        lon = _apparent_longitude(t.astimezone(UTC).replace(tzinfo=None))
        delta = (lon - longitude + 180) % 360 - 180
        if abs(delta) < 1e-6:
            return t
        t -= timedelta(days=delta / 0.98564736)
    raise ValueError("太阳视黄经复算未收敛")


@lru_cache(maxsize=450)
def _winter_k(year, historical):
    winter = engine.solar_term_jd(year, 270)
    winter_day = _calendar_day(_principal_instant(year, 270), historical)
    k = engine.last_new_moon_k_on_or_before(winter)
    # A solstice in the morning belongs to the new lunar month even if
    # conjunction occurs later that same civil day.
    if _calendar_day(_new_moon(k + 1), historical) == winter_day:
        k += 1
    return k


@lru_cache(maxsize=450)
def _months(year, historical):
    """Intervals from the month containing one winter solstice to the next."""
    first = _winter_k(year, historical)
    last = _winter_k(year + 1, historical)
    if last - first not in (12, 13):
        raise ValueError("两冬至月之间月数异常")
    starts = [_calendar_day(_new_moon(k), historical) for k in range(first, last + 1)]
    principal = {
        _calendar_day(_principal_instant(y, lon), historical)
        for y in (year, year + 1)
        for lon in engine.ZHONGQI_LONGS
    }
    used = False
    ly, month = year, 11
    rows = []
    for i, (start, end) in enumerate(zip(starts, starts[1:], strict=False)):
        if (end - start).days not in (29, 30):
            raise ValueError("农历月长异常")
        leap = last - first == 13 and not used and not any(start <= q < end for q in principal)
        if i == 0 and leap:
            raise ValueError("冬至月归属异常")
        if i and not leap:
            month = month % 12 + 1
            ly += int(month == 1)
        used |= leap
        rows.append((start, end, ly, month, leap, first + i))
    if (last - first == 13) != used or month != 10:
        raise ValueError("置闰或冬至月衔接异常")
    return tuple(rows)


def _at(day, historical):
    for year in (day.year - 1, day.year):
        for start, end, ly, month, leap, k in _months(year, historical):
            if start <= day < end:
                return [ly, month, (day - start).days + 1, leap], k
    raise ValueError("公历日期不在可核对区间")


def review(day: date) -> dict:
    """Cross-check all four lunar fields. Literal vendor output stays visible."""
    if isinstance(day, datetime) or not isinstance(day, date) or not 1901 <= day.year <= 2099:
        raise ValueError("日历核对须传入 1901–2099 的公历日期")
    args = (day.year, day.month, day.day)
    raw = sxtwl.fromSolar(*args)
    local = [raw.getLunarYear(), raw.getLunarMonth(), raw.getLunarDay(), raw.isLunarLeap()]
    original = list(engine.solar_to_lunar(*args))
    other = Solar.fromYmd(*args).getLunar()
    third = [other.getYear(), abs(other.getMonth()), other.getDay(), other.getMonth() < 0]
    external, k = _at(day, True)
    fixed, _ = _at(day, False)
    conjunction = _new_moon(k)
    seconds = (
        (conjunction.hour * 60 + conjunction.minute) * 60
        + conjunction.second
        + conjunction.microsecond / 1e6
    )
    near_midnight = min(seconds, 86400 - seconds) <= 300
    basis = "1914–1928 年朔和中气按北京地方平时近似归日，其余按东八区归日"
    warnings = []
    if day.year < 1914:
        warnings.append("1914 年前仅按东八区回算，未复原当年地方视时与旧历表。")
    if fixed != external:
        warnings.append("北京地方平时和固定东八区的农历归日不同，须核对当年历书。")
    if near_midnight:
        warnings.append("朔时估计值靠近东八区午夜，月初日期须核对历表。")
    if local != external or local != third:
        warnings.append("农历字段存在分歧，保留各方结果，不自动选盘。")
    return {
        "local": local,
        "external": external,
        "original": original,
        "third": third,
        "fixed_utc8": fixed,
        "status": "match" if local == external == third else "difference",
        "warnings": warnings,
        "details": {
            "basis": basis,
            "original_changed": original != external,
            "new_moon_utc8_estimate": conjunction.isoformat(timespec="seconds"),
            "new_moon_near_midnight_utc8": near_midnight,
        },
    }


def from_lunar(year: int, month: int, day: int, leap: bool = False) -> date:
    """Validate a lunar input before any date library can silently roll it over."""
    if (
        any(type(v) is not int for v in (year, month, day))
        or type(leap) is not bool
        or not 1900 <= year <= 2099
        or not 1 <= month <= 12
        or not 1 <= day <= 30
    ):
        raise ValueError("请核对农历年、月、日和是否闰月")
    for y in (year - 1, year):
        for start, end, ly, lm, is_leap, _ in _months(y, True):
            if (ly, lm, is_leap) != (year, month, leap):
                continue
            candidate = start + timedelta(days=day - 1)
            if candidate >= end:
                raise ValueError("该农历月没有此日")
            result = review(candidate)
            if result["status"] != "match" or result["local"] != [year, month, day, leap]:
                raise ValueError("农历日期反查有分歧，请核对原历表或提供公历日期")
            return candidate
    raise ValueError("该年没有此农历月份，请检查闰月标记")
