"""Pair sxtwl with a solar-longitude inversion and the upstream pillar rules."""

from common import compare, run


def without_luck(window):
    """A sex-independent four-pillar check. Never silently choose a direction."""
    from check_period import point
    from check_pillars import attach
    from month_division import examine

    result = point(window)
    result["scope"] = "未指定排运所用性别，只核年月日时及格局依据，不排大运。"
    days = {c["pillars"][2][0] for c in result["candidates"]}
    result["month_division"] = examine(
        window.lo, window.hi, next(iter(days)) if len(days) == 1 else None
    )
    return attach(result)


def calculate(window, sex):
    from datetime import datetime

    from bazi_lib import gz, plus_months
    from check_pillars import attach
    from month_division import examine

    result = attach(_calculate(window, sex))
    days = {c["pillars"][2][0] for c in result["candidates"]}
    result["month_division"] = examine(
        window.lo, window.hi, next(iter(days)) if len(days) == 1 else None
    )
    if result["month_division"]["status"] == "variant":
        result["warnings"].append("分日用事有多个读法，不能据此单独定格。")
    for c in result["candidates"]:
        pos = next(i for i in range(60) if gz(i) == c["pillars"][1])
        starts = [datetime.fromisoformat(s) for s in c["start_dates"]]
        c["luck_periods"] = [
            {
                "pillar": gz(pos + (i + 1) * (1 if c["forward"] else -1)),
                "ranges": [
                    [
                        plus_months(t, 120 * i).date().isoformat(),
                        plus_months(t, 120 * (i + 1)).date().isoformat(),
                    ]
                    for t in starts
                ],
            }
            for i in range(8)
        ]
    result["luck_scope"] = (
        "每组起运日候选分别以公历周年推算，含起日、不含下步起日，按原起算日做月末截短。"
    )
    return result


def _calculate(window, sex):
    from datetime import timedelta

    from bazi_lib import NAMES, around, calc
    from calendar_review import review
    from clock_basis import chart_at
    from time_window import local_at

    bj, chart = window.bj, window.chart
    lunar = review(chart.date())
    warnings = list(lunar["warnings"])
    a, age, edges = calc(bj, chart, window.wall, sex, lunar["local"], 1)
    b, age2, edges2 = calc(bj, chart, window.wall, sex, lunar["external"], 2)
    legacy, old_age, old_edges = calc(bj, chart, window.wall, sex, lunar["original"], 3)
    legacy_diff = [k for k in a if a[k] != legacy[k]]
    probes = dict(window.samples)
    near_terms = []
    crosses = False
    for index, x, y, z in around(bj.year):
        if x < window.lo - timedelta(days=1) or x > window.hi + timedelta(days=1):
            continue
        close = window.lo <= max(x, y) and min(x, y) <= window.hi
        crosses |= close
        if close:
            warnings.append(f"{NAMES[index]}交节区间与记录重叠，保留两侧候选，不确定唯一年月柱。")
        elif window.lo - timedelta(minutes=5) <= x <= window.hi + timedelta(minutes=5):
            warnings.append(f"接近{NAMES[index]}交节，复核钟表误差。")
        if window.lo <= z <= window.hi:
            warnings.append("旧简算的交节时刻落入记录范围，旧值另列，不用来裁决。")
        near_terms.append(
            {
                "name": NAMES[index],
                "local": x.isoformat(),
                "external": y.isoformat(),
                "original": z.isoformat(),
                "overlap": close,
                "delta_seconds": round((y - x).total_seconds(), 3),
            }
        )
        for edge in (x, y):
            for point in (edge - timedelta(microseconds=1), edge):
                if window.lo <= point <= window.hi:
                    probes[point] = chart_at(point, window.zone, window.longitude)
    if legacy_diff:
        warnings.append("原简算法有不同字段，见 legacy。当前比较使用新交节计算和农历归日。")
    if lunar["status"] != "match":
        b["lunar_third"] = lunar["third"]
        a["lunar_third"] = lunar["local"]
    candidates = {}
    for point, projected in sorted(probes.items()):
        wall = local_at(point, window.zone)
        for method in (1, 2):
            row, _, _ = calc(point, projected, wall, sex, None, method)
            pillars = tuple(row[key] for key in ("year", "month", "day", "hour"))
            key = (*pillars, projected.date(), row["forward"])
            rec = candidates.setdefault(
                key,
                {
                    "pillars": list(pillars),
                    "chart_date": str(projected.date()),
                    "forward": row["forward"],
                    "start_dates": set(),
                    "methods": set(),
                },
            )
            rec["start_dates"].add(row["start_date"])
            rec["methods"].add("sxtwl" if method == 1 else "ephem")
    for rec in candidates.values():
        for k in ("start_dates", "methods"):
            rec[k] = sorted(rec[k])
    status = "pass" if a == b else "diff"
    if window.ambiguous or crosses or len(candidates) > 1:
        status = "boundary"
    if any(len(v["start_dates"]) > 1 for v in candidates.values()):
        warnings.append("在所给记录精度或两算法下起运日期有多个候选，不取唯一日期。")
        status = "boundary"
    if lunar["fixed_utc8"] != lunar["external"] and status == "pass":
        status = "diff"
    return dict(
        status=status,
        fields=compare(a, b),
        warnings=warnings,
        local_jie=edges,
        external_jie=edges2,
        near_terms=near_terms,
        calendar=lunar,
        qiyun={
            "local": age,
            "external": age2,
            "basis": "记录地公历钟表日期，3 天折 1 年，6 小时折 1 月，12 分钟折 1 日。先加整月，月底截短，再加剩余时长。",
        },
        candidates=list(candidates.values()),
        legacy={
            "different_fields": legacy_diff,
            "values": {k: legacy[k] for k in legacy_diff},
            "jie": old_edges,
            "age": old_age,
        },
        scope="交节按固定 UTC+8 绝对时刻，日时按排盘时钟，23 时换日柱。fields 为记录起点计算，boundary 需读 candidates。start_months 和大运整岁仅为旧表显示口径，起运日期另列。",
    )


def check(t, sex):
    from time_window import Window

    return calculate(Window(t), sex)


if __name__ == "__main__":
    raise SystemExit(run())
