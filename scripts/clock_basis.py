"""Separate physical instants (UTC and fixed UTC+8) from chart clocks.

The optional longitude is east-positive. Solar time uses a geocentric
apparent Sun and UTC as an approximation to UT1. Keep full precision until
after boundary tests. Without longitude use IANA local standard time (wall
minus the signed DST component). A fixed UTC offset never applies DST.
"""

import math
import re
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, reset_tzpath

import ephem
import tzdata

reset_tzpath(())

DEFAULT_ZONE = "UTC+08:00"
_UTC = UTC
_BJ = timezone(timedelta(hours=8))
_J2000 = datetime(2000, 1, 1, 12)


def parse_zone(zone: str) -> tzinfo:
    name = zone
    if not isinstance(name, str):
        raise ValueError("时区应为 IANA 名称或 UTC±HH:MM。")
    if name in ("UTC", "Z"):
        return _UTC
    fixed = re.fullmatch(r"(?:UTC)?([+-])([0-9]{2}):([0-9]{2})", name)
    if fixed:
        sign, h, m = fixed.groups()
        minutes = int(h) * 60 + int(m)
        if int(m) >= 60 or minutes > 14 * 60:
            raise ValueError("固定时区偏移须在 ±14:00 内，分钟小于 60。")
        return timezone(timedelta(minutes=minutes if sign == "+" else -minutes))
    if not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)+", name):
        raise ValueError("请使用 Asia/Shanghai 等完整 IANA 时区或 UTC±HH:MM，避免时区缩写。")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, OSError, ValueError) as exc:
        raise ValueError("无法识别该 IANA 时区。") from exc


def _localize(wall, tz, fold):
    if fold is not None and (type(fold) is not int or fold not in (0, 1)):
        raise ValueError("fold 必须为 0 或 1。")
    # ZoneInfo permits attaching a zone to an impossible time. A UTC round
    # trip distinguishes gaps from overlaps, including non-hour transitions.
    choices = {}
    for i in (0, 1):
        stamp = wall.replace(tzinfo=tz, fold=i).astimezone(_UTC).replace(fold=0)
        restored = stamp.astimezone(tz)
        if restored.replace(tzinfo=None) == wall and restored.fold == i:
            choices[i] = restored
    if not choices:
        raise ValueError("该时区的此钟表时间不存在，可能遇到拨快或跳日。请核对原始记录。")
    if len(choices) == 2 and fold is None:
        raise ValueError("此钟表时刻出现两次。请指定 --fold 0（第一次）或 --fold 1（第二次）。")
    if fold == 1 and 1 not in choices:
        raise ValueError("该钟表时间没有第二次出现，不能指定 --fold 1。")
    return choices[fold or 0]


def _usno_eot(utc):
    """Independent J2000 approximation, https://aa.usno.navy.mil/faq/sun_approx."""
    days = (utc - _J2000).total_seconds() / 86400
    anomaly = math.radians(357.529 + 0.98560028 * days)
    mean = 280.459 + 0.98564736 * days
    lon = math.radians(mean + 1.915 * math.sin(anomaly) + 0.020 * math.sin(2 * anomaly))
    tilt = math.radians(23.439 - 0.00000036 * days)
    ra = math.degrees(math.atan2(math.cos(tilt) * math.sin(lon), math.cos(lon)))
    return math.remainder(mean - ra, 360) * 240


def _eot(utc):
    """Apparent minus mean solar seconds at Greenwich."""
    origin = ephem.Observer()
    origin.lon = 0
    origin.date = utc
    hour_angle = float(origin.sidereal_time()) - float(ephem.Sun(origin.date).g_ra)
    apparent = (hour_angle + math.pi) * 86400 / math.tau
    mean = (utc - datetime.combine(utc.date(), datetime.min.time())).total_seconds()
    return math.remainder(apparent - mean, 86400)


def _project(local, longitude, info=None):
    wall = local.replace(tzinfo=None)
    dst = (local.dst() or timedelta()).total_seconds()
    if longitude is None:
        return (wall - timedelta(seconds=dst)).replace(fold=0)
    if type(longitude) not in (int, float) or not -180 <= longitude <= 180:
        raise ValueError("经度需为 -180 至 180 的有限数字，东正西负。")
    utc = local.astimezone(_UTC).replace(tzinfo=None)
    std = local.utcoffset().total_seconds() - dst
    # Keep the civil date's side of the date line, e.g. UTC+14 at 157° W.
    raw = longitude * 240 - std
    meridian = math.remainder(raw, 86400)
    eot = _eot(utc)
    correction = meridian + eot - dst
    if info is not None:
        probe = _usno_eot(utc)
        if not math.isfinite(eot) or abs(eot) > 1200 or abs(eot - probe) > 10:
            raise ValueError("均时差与独立近似计算不符，请复核日期和天文库。")
        info.update(
            meridian_correction_seconds=round(meridian, 6),
            date_line_adjustment_days=round((meridian - raw) / 86400),
            equation_of_time_seconds=round(eot, 6),
            usno_estimate_seconds=round(probe, 6),
            eot_difference_seconds=round(eot - probe, 6),
            correction_seconds=round(correction, 6),
            ephem_version=ephem.__version__,
        )
        if abs(meridian) > 4 * 3600:
            info["warnings"].append("经度与标准时区相差超过四小时，请核实东经、西经和时区。")
    return (wall + timedelta(seconds=correction)).replace(fold=0)


def chart_at(bj: datetime, zone: str = DEFAULT_ZONE, longitude: float | None = None):
    """Project a known absolute instant from a naive fixed UTC+8 anchor."""
    if not isinstance(bj, datetime) or bj.tzinfo is not None or not 1900 <= bj.year <= 2100:
        raise ValueError("参考时刻须为 1900 至 2100 年的 UTC+8 无时区 datetime。")
    return _project(bj.replace(tzinfo=_BJ).astimezone(parse_zone(zone)), longitude)


def resolve(
    wall: datetime, zone: str = DEFAULT_ZONE, longitude: float | None = None, fold: int | None = None
):
    """Return (fixed UTC+8, chart clock, JSON-ready explanation) for a wall time."""
    if not isinstance(wall, datetime) or wall.tzinfo is not None or not 1901 <= wall.year <= 2099:
        raise ValueError("原始钟表时刻须为 1901 至 2099 年的无时区 datetime。")
    tz = parse_zone(zone)
    local = _localize(wall, tz, fold)
    bj = local.astimezone(_BJ).replace(tzinfo=None)
    dst = int((local.dst() or timedelta()).total_seconds())
    info = dict(
        wall=wall.isoformat(),
        zone=zone,
        longitude=longitude,
        fold=local.fold,
        offset_seconds=int(local.utcoffset().total_seconds()),
        dst_seconds=dst,
        standard_time=(wall - timedelta(seconds=dst)).isoformat(),
        tzdata_iana=tzdata.IANA_VERSION if isinstance(tz, ZoneInfo) else None,
        utc=local.astimezone(_UTC).isoformat(),
        beijing=bj.isoformat(),
        chart_basis="local_standard" if longitude is None else "apparent_solar",
        meridian_correction_seconds=None,
        equation_of_time_seconds=None,
        correction_seconds=-dst,
        warnings=[],
    )
    if dst < 0:
        info["warnings"].append("该时区在 IANA 数据中为负夏令时，标准时按钟表时减去带符号的 DST 计算。")
    chart = _project(local, longitude, info)
    info.update(chart=chart.isoformat(), day_shift=(chart.date() - wall.date()).days)
    return bj, chart, info
