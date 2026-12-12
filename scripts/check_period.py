"""Calendar layers for yearly, monthly, daily and event-oriented questions.

An event time is never silently used as a birth time. No outcome scoring.
"""

import json
import sys
from datetime import date, datetime, timedelta

from common import CODES, DEFAULT_ZONE, Parser, Z, bootstrap, safe_argv, versions


def _overlay(natal, luck, layers):
    from cross_chart import describe_transit

    if not natal:
        return {}
    extra = [("指定运", luck)] if luck else []
    return {"natal_contacts": describe_transit(natal, extra + layers)}


def _bounds(first, second):
    return {
        "sxtwl": first.isoformat(),
        "ephem": second.isoformat(),
        "gap_seconds": round(abs((first - second).total_seconds()), 4),
    }


def _year_section(year, monthly, natal, luck):
    from bazi_lib import NAMES, gz, year_month
    from calendar_review import from_lunar, review
    from cross_chart import four_changes
    from jie_review import events

    seq = events(year)[1:] + events(year + 1)[:2]
    first, last = seq[0], seq[-1]
    yg = gz(year - 4)
    spring = from_lunar(year, 1, 1)
    check = review(spring)
    disputed = check["fixed_utc8"] != check["external"] or check["status"] != "match"
    row = {
        "year": year,
        "bazi_year": yg,
        "from_utc8": _bounds(*first[1:3]),
        "until_utc8": _bounds(*last[1:3]),
        "ziwei_lunar_year": {
            "ganzhi": yg,
            "first_day": str(spring),
            "historical_difference": disputed,
            "warnings": check["warnings"],
            "four_changes": four_changes(yg[0]),
        },
        **_overlay(natal, luck, [("流年", yg)]),
    }
    if monthly:
        periods = []
        for a, b in zip(seq, seq[1:], strict=False):
            middle = a[1] + (b[1] - a[1]) / 2
            y, m = year_month(middle, 1)[:2]
            if y != yg or (y, m) != year_month(middle, 2)[:2]:
                raise ValueError("流年月独立计算不符")
            periods.append(
                {
                    "term": NAMES[a[0]],
                    "month_pillar": m,
                    "from_utc8": _bounds(*a[1:3]),
                    "until_utc8": _bounds(*b[1:3]),
                    **_overlay(natal, luck, [("流年", yg), ("流月", m)]),
                }
            )
        row["months"] = periods
    return row


def annual(first, last, monthly=False, natal=None, luck=None):
    if not 1901 <= first <= last <= 2099:
        raise ValueError("年序应在 1901 至 2099 之间并按先后排列")
    rows = [_year_section(y, monthly, natal, luck) for y in range(first, last + 1)]
    result = {
        "status": "diff"
        if any(r["ziwei_lunar_year"]["historical_difference"] for r in rows)
        else "pass",
        "years": rows,
        "basis": "八字年由立春至下个立春，分月按十二节，均为固定东八区时刻，含起不含止。紫微四化另按该年正月初一列名，不能套用立春切换，不据此推落宫。",
        "warnings": ["两套交节时刻之间保留两种干支。指定运仅表示假设的时间层，不代表覆盖整个区间。"],
    }
    from solar_year import augment

    augment(result, date(first, 2, 1), date(last + 1, 2, 10), only_jie=True)
    return result


def _frame(bj, chart):
    from bazi_lib import day_hour, year_month

    values = [[*year_month(bj, i)[:2], *day_hour(chart, i)] for i in (1, 2)]
    if values[0][2:] != values[1][2:]:
        raise ValueError("日时柱算法不符")
    return values[0], values[1]


def _lunar_year(d):
    from bazi_lib import gz
    from calendar_review import review
    from cross_chart import four_changes

    entry = review(d)
    if entry["status"] != "match" or entry["fixed_utc8"] != entry["external"]:
        return {"status": "difference", "date": str(d), "calendar": entry}
    g = gz(entry["local"][0] - 4)
    return {
        "status": "match",
        "date": str(d),
        "lunar": entry["local"],
        "lunar_year": g,
        "four_changes": four_changes(g[0]),
        "warnings": entry["warnings"],
    }


def _touch(pillars, natal, luck):
    layers = list(zip(("流年", "流月", "流日", "流时"), pillars, strict=True))
    return _overlay(natal, luck, layers)


def daily(d, zone=DEFAULT_ZONE, longitude=None, natal=None, luck=None, as_of=None):
    from boundaries import span_parts
    from time_window import slot

    parts = []
    lunar = {}
    any_gate = False
    seconds = 0
    for a, b, c, w, v in span_parts(d, zone, longitude):
        local, external = _frame(a, c)
        key = str(c.date())
        if key not in lunar:
            lunar[key] = _lunar_year(c.date())
        any_gate |= local != external
        seconds += (b - a).total_seconds()
        item = {
            "wall_from": w.isoformat(),
            "wall_until": v.isoformat(),
            "chart_from": c.isoformat(),
            "chart_date": key,
            "branch": Z[slot(c)],
            "local": local,
            "external": external,
        }
        if as_of is not None:
            item["state"] = "已过" if as_of >= v else "未到" if as_of < w else "当前"
        if local != external:
            item["status"] = "boundary"
        else:
            item.update(status="pass", **_touch(local, natal, luck))
        parts.append(item)
    status = "diff" if any(x["status"] != "match" for x in lunar.values()) else "pass"
    if any_gate:
        status = "boundary"
    result = {
        "status": status,
        "date": str(d),
        "duration_seconds": round(seconds),
        "lunar_by_chart_date": lunar,
        "segments": parts,
    }
    from solar_year import augment
    from time_window import EAST8

    first = datetime.fromisoformat(parts[0]["wall_from"]).astimezone(EAST8)
    last = datetime.fromisoformat(parts[-1]["wall_until"]).astimezone(EAST8)
    augment(result, first.date(), (last - timedelta(microseconds=1)).date(), only_jie=True)
    return result


def point(window, natal=None, luck=None):
    from bazi_lib import around
    from boundaries import TICK
    from clock_basis import chart_at

    samples = dict(window.samples)
    for _, a, b, _ in around(window.bj.year):
        for x in (a, b):
            for t in (x - TICK, x):
                if window.lo <= t <= window.hi:
                    samples[t] = chart_at(t, window.zone, window.longitude)
    candidates = {}
    lunar = {}
    for instant, chart in sorted(samples.items()):
        key = str(chart.date())
        if key not in lunar:
            lunar[key] = _lunar_year(chart.date())
        for source, p in zip(("sxtwl", "ephem"), _frame(instant, chart), strict=True):
            k = (key, *p)
            if k not in candidates:
                candidates[k] = {
                    "pillars": p,
                    "chart_date": key,
                    "methods": [],
                    **_touch(p, natal, luck),
                }
            if source not in candidates[k]["methods"]:
                candidates[k]["methods"].append(source)
    overall = "diff" if any(x["status"] != "match" for x in lunar.values()) else "pass"
    return {
        "status": "boundary" if len(candidates) > 1 else overall,
        "clock": window.info,
        "candidates": list(candidates.values()),
        "lunar_by_chart_date": lunar,
        "warnings": window.warnings,
    }


def _date(s):
    d = date.fromisoformat(s)
    if str(d) != s or not 1901 <= d.year <= 2099:
        raise ValueError("公历日期须为 1901 至 2099 年之间的 YYYY-MM-DD")
    return d


def evaluate(arg):
    from datetime import time

    from check_pillars import validate
    from clock_basis import parse_zone
    from lunar_python.util import LunarUtil
    from time_window import Window

    if arg.natal:
        validate(arg.natal)
    if arg.luck is not None and (not arg.natal or arg.luck not in LunarUtil.JIA_ZI):
        raise ValueError("指定运必须是合法干支，并配合原局使用")
    if isinstance(arg.longitude, float) and not -180 <= arg.longitude <= 180:
        raise ValueError("经度超出范围")
    if arg.time == "" or arg.through == "" or arg.zone == "" or arg.as_of == "":
        raise ValueError("时刻、终止日期、时区和参照时间不能传空值")
    if not arg.time and (arg.fold is not None or arg.uncertainty_minutes):
        raise ValueError("重复钟点顺序和额外误差仅用于给定时刻。")
    if not 0 <= arg.uncertainty_minutes <= 120:
        raise ValueError("额外误差应为 0–120 分钟")
    if arg.years or arg.months is not None:
        if any(v is not None for v in (arg.zone, arg.longitude, arg.time, arg.through, arg.as_of)):
            raise ValueError("年表和月表以固定东八区列交节，其他时间参数仅用于 --date")
        start, end = arg.years or (arg.months, arg.months)
        if arg.luck and start != end:
            raise ValueError("未验证运程重叠，不能向多年整段套入同一步大运。请分年核对。")
        return annual(start, end, arg.months is not None, arg.natal, arg.luck)
    d = _date(arg.date)
    zone = arg.zone or DEFAULT_ZONE
    parse_zone(zone)
    if arg.time:
        if arg.through or arg.as_of:
            raise ValueError("定点、整日范围或日课状态须分开查询。")
        t = time.fromisoformat(arg.time)
        if t.tzinfo or arg.time not in (
            t.isoformat(timespec="minutes"),
            t.isoformat(timespec="seconds"),
        ):
            raise ValueError("钟表时格式须为 HH:MM 或 HH:MM:SS")
        w = Window(
            datetime.combine(d, t),
            zone,
            arg.longitude,
            arg.fold,
            len(arg.time) == 5,
            arg.uncertainty_minutes,
        )
        result = point(w, arg.natal, arg.luck)
        from solar_year import augment

        augment(result, w.lo.date(), w.hi.date(), only_jie=True)
        return result
    limit = _date(arg.through) if arg.through else d
    if limit < d:
        raise ValueError("终止日早于起始日")
    if (limit - d).days >= 366:
        raise ValueError("逐日明细一次最多 366 天，可按年分开输出。")
    as_of = None
    if arg.as_of:
        as_of = datetime.fromisoformat(arg.as_of)
        if as_of.tzinfo is None:
            raise ValueError("状态参照时刻须带时区偏移")
    days = []
    while d <= limit:
        days.append(daily(d, zone, arg.longitude, arg.natal, arg.luck, as_of))
        d += timedelta(days=1)
    statuses = {r["status"] for r in days}
    return {
        "status": "diff" if "diff" in statuses else "boundary" if "boundary" in statuses else "pass",
        "days": days,
        "zone": zone,
        "longitude": arg.longitude,
        "as_of": arg.as_of,
        "basis": "每个原始当地日覆盖实际经过时间，含起不含止。按 UTC 偏移区分重复钟点。排盘用当地标准时，有经度时用真太阳时。"
        "交节分歧只影响相应小段。零点、23 时、换时辰、跳时与交节都可能拆段。时间显示精度不代表天文精度。",
        "warnings": ["指定运必须另查是否覆盖相应时段，不能据生克关系替代实际日程约束。"],
    }


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf8")
    try:
        p = Parser(description="流年、流月、日课、择日及事件时刻的干支核对，不自动判吉凶。")
        one = p.add_mutually_exclusive_group(required=True)
        one.add_argument("--years", nargs=2, type=int, metavar=("FIRST", "LAST"))
        one.add_argument("--months", type=int, metavar="YEAR")
        one.add_argument("--date")
        p.add_argument("--time")
        p.add_argument("--through")
        p.add_argument("--zone")
        p.add_argument("--place-id", help="已核实的 GeoNames 地名 ID")
        p.add_argument("--longitude", type=float)
        p.add_argument("--fold", type=int, choices=(0, 1))
        p.add_argument("--uncertainty-minutes", type=int, default=0)
        p.add_argument("--as-of", help="显式参照时间，例如 2026-12-12T10:00:00+08:00")
        p.add_argument("--natal", nargs="+", metavar="干支")
        p.add_argument("--luck", metavar="指定运柱")
        arg = p.parse_args(safe_argv())
        from find_place import resolve_place

        place = resolve_place(arg)
        out = evaluate(arg)
        if place:
            out["place"] = place
            out.setdefault("warnings", []).append(place["precision"])
        out["input"] = vars(arg)
        out["versions"] = versions()
    except Exception as e:
        out = {"status": "error", "reason": str(e)}
    print(json.dumps(out, ensure_ascii=False, allow_nan=False))
    return CODES[out["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
