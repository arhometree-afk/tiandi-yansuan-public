"""Cross-check all twenty-four terms and label date-only historical differences."""

from datetime import datetime, timedelta
from functools import lru_cache

import calendar_snapshot as sxtwl
from calendar_review import _principal_instant
from jie_review import events

NAMES = "小寒 大寒 立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至".split()
# Differences found by a bulk comparison with TCCD and individually checked in
# https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T{year}c.txt.
# Metadata only. Never replace astronomical timestamps with almanac dates.
ALMANAC = {
    (1912, "小雪"): "1912-11-23",
    (1913, "秋分"): "1913-09-24",
    (1917, "大雪"): "1917-12-07",
    (1927, "白露"): "1927-09-08",
    (1928, "夏至"): "1928-06-21",
    (1951, "冬至"): "1951-12-23",
    (1979, "大寒"): "1979-01-21",
}
NEAR = {(2021, "冬至"), (2051, "春分"), (2083, "立春"), (2084, "春分")}


@lru_cache(maxsize=24)
def entries(year):
    if type(year) is not int or not 1901 <= year <= 2099:
        raise ValueError("节气年份只支持 1901–2099")
    local = {}
    for y in (year - 1, year):
        for row in sxtwl.getJieQiByYear(y):
            a = sxtwl.JD2DD(row.jd)
            if int(a.Y) != year:
                continue
            j = (row.jqIndex - 1) % 24
            stamp = datetime(year, int(a.M), int(a.D), int(a.h), int(a.m)) + timedelta(seconds=a.s)
            if local.setdefault(j, stamp) != stamp:
                raise ValueError("节气时刻重复且有冲突")
    if set(local) != set(range(24)):
        raise ValueError("节气集合不完整")
    from lunar_python import Lunar

    canonical = [*Lunar.JIE_QI[1:], Lunar.JIE_QI[0]]
    if NAMES != canonical:
        raise ValueError("节气名称与独立二十四节气序列表不符")
    crossings = events(year)
    result = []
    for j, name in enumerate(NAMES):
        a = local[j]
        if j % 2:
            b = _principal_instant(year, (285 + j * 15) % 360).replace(tzinfo=None)
        else:
            _, start, b, _ = crossings[j // 2]
            if start != a:
                raise ValueError("节月和全年节气表不符")
        flag = ALMANAC.get((year, name))
        same = a.date() == b.date() and (flag is None or a.date().isoformat() == flag)
        result.append(
            {
                "name": name,
                "type": "中气" if j % 2 else "节",
                "changes_bazi_month": j % 2 == 0,
                "longitude_degrees": (285 + j * 15) % 360,
                "sxtwl": a.isoformat(),
                "ephem": b.isoformat(),
                "difference_seconds": round((b - a).total_seconds(), 4),
                "date_status": "match" if same else "difference",
                "hko_date_if_flagged": flag,
                "hko_midnight_notice": (year, name) in NEAR,
            }
        )
    return tuple(result)


def year_table(year):
    rows = entries(year)
    return {
        "year": year,
        "status": "diff" if any(r["date_status"] != "match" for r in rows) else "pass",
        "solar_terms": rows,
        "reference": f"https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T{year}c.txt",
        "basis": "两个时刻是固定东八区计算结果。香港天文台日期仅在特殊差异处列出，按原历书口径保留。日期相符不保证时分秒一致。只有节换八字月，中气不换月。",
    }


def flags(start, end, only_jie=False):
    out = []
    for year in range(max(1901, start.year), min(2099, end.year) + 1):
        if not any(yr == year for yr, _ in (*ALMANAC, *NEAR)):
            continue
        for r in entries(year):
            if only_jie and not r["changes_bazi_month"]:
                continue
            if not (r["hko_date_if_flagged"] or r["hko_midnight_notice"]):
                continue
            ds = [r["sxtwl"][:10], r["ephem"][:10]]
            if r["hko_date_if_flagged"]:
                ds.append(r["hko_date_if_flagged"])
            if min(ds) <= str(end) and max(ds) >= str(start):
                out.append(r)
    return out


def augment(result, start, end, only_jie=False):
    notes = flags(start, end, only_jie)
    if notes:
        result["term_notes"] = notes
        result.setdefault("warnings", []).append(
            "附近有旧历书或近午夜日期提示。以 UTC+8 原始瞬间定节，不把历书所列日期当作零点。"
        )
        if result["status"] == "pass" and any(n["date_status"] == "difference" for n in notes):
            result["status"] = "diff"
