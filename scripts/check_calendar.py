"""Date conversion and clock verification without any personal chart fields."""

from common import run


def calendar_check(day, window=None):
    from bazi_lib import NAMES, adjacent
    from calendar_review import review

    chart_day = window.chart.date() if window else day
    cal = review(chart_day)
    out = {
        "civil_date": str(day),
        "chart_date": str(chart_day),
        "calendar": cal,
        "warnings": list(cal["warnings"]),
        "status": "pass",
    }
    if cal["status"] != "match" or cal["external"] != cal["fixed_utc8"]:
        out["status"] = "diff"
    if not window:
        out["scope"] = "仅按公历日期核对农历，未假定出生时刻或换算时区。"
        return out

    def term(row):
        m, a, b, c = row
        return dict(
            name=NAMES[m],
            local=a.isoformat(),
            external=b.isoformat(),
            original=c.isoformat(),
            delta_seconds=round((b - a).total_seconds(), 3),
        )

    prev, nxt = adjacent(window.bj, 1)
    out["terms_utc8"] = [term(prev), term(nxt)]
    if window.ambiguous:
        out["status"] = "boundary"
    for m, a, b, c in (prev, nxt):
        if window.lo <= max(a, b) and min(a, b) <= window.hi:
            out["status"] = "boundary"
            out["warnings"].append(f"{NAMES[m]}交节区间与记录范围重叠。")
        if window.lo <= c <= window.hi:
            out["warnings"].append("原始简算交节时刻落入记录范围，保留对照。")
    return out


if __name__ == "__main__":
    raise SystemExit(run(calendar_only=True))
