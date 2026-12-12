"""Optional historical day-division comparison, not a replacement for 藏干.

三命通会卷二 · 论人元司事: https://zh.wikisource.org/wiki/三命通會/卷二
寅月另列滴天髓阐微·月令的七七十六日说。 No implied calendar consensus.
"""

from datetime import timedelta

from bazi_lib import NAMES, adjacent
from bazi_stars import ELEMENT, HIDDEN, god

MONTHS = "寅卯辰巳午未申酉戌亥子丑"
SANMING = {
    "寅": (("艮土", 5), ("丙", 5), ("甲", 20)),
    "卯": (("甲", 7), ("乙", 23)),
    "辰": (("乙", 7), ("壬", 5), ("戊", 18)),
    "巳": (("戊", 7), ("庚", 5), ("丙", 18)),
    "午": (("丙", 7), ("丁", 23)),
    "未": (("丁", 7), ("甲", 5), ("己", 18)),
    "申": (("坤土", 5), ("壬", 5), ("庚", 20)),
    "酉": (("庚", 7), ("辛", 23)),
    "戌": (("辛", 7), ("丙", 5), ("戊", 18)),
    "亥": (("戊", 5), ("甲", 5), ("壬", 20)),
    "子": (("壬", 7), ("癸", 23)),
    "丑": (("癸", 7), ("庚", 5), ("己", 18)),
}
YIN_ALT = (("戊", 7), ("丙", 7), ("甲", 16))


def windows(start, end, table):
    """Two conventions shown explicitly. Intervals are left-closed, right-open."""
    if sum(d for _, d in table) != 30 or end <= start:
        raise ValueError("月令分日表或交节范围错误")
    for method in ("elapsed_24h", "proportional"):
        a = start
        k = 0
        for i, (g, n) in enumerate(table):
            k += n
            if i == len(table) - 1:
                b = end
            elif method == "elapsed_24h":
                b = start + timedelta(days=k)
            else:
                b = start + (end - start) * k / 30
            if not a < b <= end:
                raise ValueError("月令分日区间异常")
            yield method, g, a, b
            a = b


def examine(lo, hi, day=None):
    """lo, hi: inclusive input envelope expressed as fixed UTC+8."""
    if hi < lo or hi - lo > timedelta(days=2):
        raise ValueError("需核对的分日时段无效")
    options = []
    for key, clock in ((1, "sxtwl"), (2, "ephem")):
        prev, nxt = adjacent(lo, key)
        spans = [(prev, nxt)]
        if nxt[key] <= hi:
            spans.append(adjacent(nxt[key], key))
        for first, last in spans:
            m = MONTHS[first[0]]
            variants = [("三命通会·人元司事", SANMING[m])]
            if m == "寅":
                variants.append(("滴天髓阐微·寅月例", YIN_ALT))
            for source, table in variants:
                for how, g, a, b in windows(first[key], last[key], table):
                    if b <= lo or a > hi:
                        continue
                    options.append(
                        {
                            "clock": clock,
                            "month": m,
                            "start_term": NAMES[first[0]],
                            "source": source,
                            "day_basis": how,
                            "label": g,
                            "element": ELEMENT.get(g, "土"),
                            "ten_god": god(day, g) if day and g in ELEMENT else None,
                            "in_standard_hidden": g in HIDDEN[m] if g in ELEMENT else None,
                            "from_utc8": a.isoformat(),
                            "until_utc8": b.isoformat(),
                            "days_since_term_at_first_overlap": round(
                                (max(lo, a) - first[key]).total_seconds() / 86400, 8
                            ),
                        }
                    )
    if not options:
        raise ValueError("记录范围不在任何交节区间")
    labels = sorted({(r["month"], r["label"]) for r in options})
    return {
        "status": "variant" if len(labels) > 1 else "same_label",
        "labels": [dict(branch=m, active=g) for m, g in labels],
        "options": options,
        "scope": "节后按足 24 小时分段、末段收至下节，另列实际节长等比分配。两种换算均为对照约定。艮土、坤土不强配阴阳。分日用事与月支藏干分列，不据此直接定强弱。",
    }
