"""Pillar and age calculations. The physical point is always fixed UTC+8."""

from calendar import monthrange
from datetime import timedelta
from functools import lru_cache

import calendar_snapshot as sxtwl
from common import G, Z
from jie_review import events
from time_window import slot
from vendor.bazi import pai_pan as engine

NAMES = "立春 惊蛰 清明 立夏 芒种 小暑 立秋 白露 寒露 立冬 大雪 小寒".split()


@lru_cache(maxsize=64)
def around(year):
    return tuple(row for y in (year - 1, year, year + 1) for row in events(y))


def adjacent(anchor, method):
    rows = around(anchor.year)
    i = next(i for i, row in enumerate(rows) if row[method] > anchor)
    return rows[i - 1], rows[i]


def gz(i):
    return G[i % 10] + Z[i % 12]


def year_month(bj, method):
    prev, nxt = adjacent(bj, method)
    yi = prev[method].year - int(prev[0] == 11) - 4
    if method == 1:
        return gz(yi), gz(12 * (yi % 5) + prev[0] + 2), prev[method], nxt[method]
    # Independent year gate and upstream 五虎遁 table.
    lichun = events(bj.year)[1][method]
    year = bj.year - int(bj < lichun)
    yg, yz = engine.gz_from_index(engine.year_gz_index(year))
    mi = prev[0]
    month = engine.GAN[(engine.YUE_GAN_YIN[engine.GAN.index(yg)] + mi) % 10] + engine.ZHI[(mi + 2) % 12]
    return yg + yz, month, prev[method], nxt[method]


def day_hour(chart, method):
    if method == 1:
        day = chart.date() + timedelta(days=int(chart.hour == 23))
        a = sxtwl.fromSolar(day.year, day.month, day.day).getDayGZ()
        daily = G[a.tg] + Z[a.dz]
        if daily != gz(day.toordinal() + 1721425 + 49):
            raise ValueError("日柱与儒略日锚点不符")
        return daily, gz((a.tg % 5) * 12 + slot(chart))
    g, z, *_ = engine.resolve_day_pillar(chart.date(), chart.hour, chart.minute)
    h = engine.hour_to_shichen(chart.hour, chart.minute)
    return g + z, "".join(engine.resolve_hour_pillar(engine.GAN.index(g), h))


def plus_months(wall, count):
    y, m = divmod(wall.year * 12 + wall.month - 1 + count, 12)
    return wall.replace(year=y, month=m + 1, day=min(wall.day, monthrange(y, m + 1)[1]))


def onset(wall, seconds):
    # 三天折一岁, six physical hours per nominal month, 12 minutes per nominal day.
    # Add complete nominal months to the recorded Gregorian wall time (clip
    # at month end), then carry the remaining scaled interval into local days.
    months, remainder = divmod(round(seconds * 1_000_000), 21_600_000_000)
    days = remainder // 720_000_000
    start = plus_months(wall, months) + timedelta(microseconds=remainder * 120)
    return {
        "distance_seconds": round(seconds, 6),
        "age_ymd": [months // 12, months % 12, days],
        "start_date": start.date().isoformat(),
    }


def calc(bj, chart, wall, sex, lunar, method):
    year, month, prev, nxt = year_month(bj, method)
    day, hour = day_hour(chart, method)
    forward = (G.index(year[0]) % 2 == 0) == (sex == "男")
    diff = (nxt - bj if forward else bj - prev).total_seconds()
    age = onset(wall, diff)
    if method == 1:
        months = round(diff / 21600)
        mi = next(i for i in range(60) if gz(i) == month)
        rows = []
        for i in range(8):
            start = months // 12 + 10 * i
            rows.append([gz(mi + (i + 1) * (1 if forward else -1)), f"{start}-{start + 9}岁"])
    else:
        y, m = engine.qiyun_from_days(diff / 86400)
        months = y * 12 + m
        rows = [[gz_, span] for n, span, gz_ in engine.build_dayun(*month, forward, y, m) if n.isdigit()]
    fields = {
        "year": year,
        "month": month,
        "day": day,
        "hour": hour,
        "lunar": lunar,
        "forward": forward,
        "start_months": months,
        "start_date": age["start_date"],
        **{f"dayun_{i + 1}": row for i, row in enumerate(rows)},
    }
    return fields, age, [prev.isoformat(), nxt.isoformat()]


def missing_segments(day, zone, longitude):
    """Keep minute-internal term and branch candidates on the real timeline."""
    from boundaries import TICK, span_parts

    result = []
    for bj, _end, chart, wall, limit in span_parts(day, zone, longitude):
        pillars = []
        for method in (1, 2):
            daily = day_hour(chart, method)[0]
            pillars.append([*year_month(bj, method)[:2], daily])
        result.append(
            {
                "wall_from": wall.isoformat(),
                "wall_until": limit.isoformat(),
                "wall_through": (limit - TICK).isoformat(),
                "local": pillars[0],
                "external": pillars[1],
                "branch_candidate": Z[slot(chart)],
                "chart_date": str(chart.date()),
                "methods_differ": pillars[0] != pillars[1],
            }
        )
    return result


def unknown(day, zone, longitude):
    segments = missing_segments(day, zone, longitude)
    candidates = {
        name: sorted({r[side][i] for r in segments for side in ("local", "external")})
        for i, name in enumerate(("year", "month", "day"))
    }
    warnings = []
    if any(len(x) > 1 for x in candidates.values()):
        warnings.append("可能跨节或换日，保留三柱候选。")
    if any(r["methods_differ"] for r in segments):
        warnings.append("两套交节算法之间有短暂分歧，按实际区间列出，不跨组拼盘。")
    if longitude is None:
        warnings.append("无经度，按当地标准时分段。")
    return {
        "status": "partial",
        "reason": "缺时辰。按当地自然日和交节、时辰、日界分段，含起点不含终点。无法确定时柱、起运或紫微宫位。",
        "civil_date": day.isoformat(),
        "six_candidates": candidates,
        "segments": segments,
        "warnings": warnings,
    }
