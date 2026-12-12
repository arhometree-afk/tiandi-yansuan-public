"""Trace seasonal and positional evidence. No automatic strength weights."""

from bazi_stars import CONTROLS, ELEMENT, GENERATES

# Seasonal frame for the five phases, ordered 旺、相、休、囚、死.
# 三命通会·卷二「论五行旺相休囚死并寄生十二宫」. The application to the
# month branch's principal stem is an explicit comparison, not day-level 司令.
STATES = "旺相休囚死"
BY_LEADER = {
    "木": "木火水金土",
    "火": "火土木水金",
    "土": "土金火木水",
    "金": "金水土火木",
    "水": "水木金土火",
}
SEASONS = {
    "春": ("寅卯辰", "木"),
    "夏": ("巳午未", "火"),
    "秋": ("申酉戌", "金"),
    "冬": ("亥子丑", "水"),
}
BY_GOD = {
    "比肩": "比劫",
    "劫财": "比劫",
    "偏印": "印",
    "正印": "印",
    "食神": "食伤",
    "伤官": "食伤",
    "偏财": "财",
    "正财": "财",
    "七杀": "官杀",
    "正官": "官杀",
}
ACTION = {"比劫": "同我", "印": "生我", "食伤": "我生", "财": "我克", "官杀": "克我"}


def phase(leader, day_element):
    """Cross-check the classic table against an element-cycle derivation."""
    cycle = {
        leader: "旺",
        GENERATES[leader]: "相",
        CONTROLS[leader]: "死",
        next(k for k, v in GENERATES.items() if v == leader): "休",
        next(k for k, v in CONTROLS.items() if v == leader): "囚",
    }
    state = STATES[BY_LEADER[leader].index(day_element)]
    if cycle[day_element] != state:
        raise ValueError("季节五行对照与生克关系不符")
    return state


def _factor(day, entry):
    group = BY_GOD[entry["ten_god"]]
    other = entry["element"]
    expected = {
        day: "比劫",
        GENERATES[day]: "食伤",
        CONTROLS[day]: "财",
        next(k for k, v in GENERATES.items() if v == day): "印",
        next(k for k, v in CONTROLS.items() if v == day): "官杀",
    }
    if group != expected[other] or other != ELEMENT[entry["stem"]]:
        raise ValueError("五行与十神分组不一致")
    return group


def review(stars):
    """Return locations, not votes. Never count the day stem as its own support."""
    if stars["status"] != "match":
        return {"status": "withheld", "reason": "十神或藏干未通过核对。"}
    rows = stars["pillars"]
    dm = stars["day_master"]
    me = ELEMENT[dm]
    month = rows[1]
    branch = month["branch"]
    primary = month["hidden"][0]
    season, leader = next((s, e) for s, (branches, e) in SEASONS.items() if branch in branches)
    seasonal = phase(leader, me)
    by_main = phase(primary["element"], me)
    group = _factor(me, primary)
    # The seasonal table and principal stem describe the same month. Show
    # both without adding scores or inferring how many days 土 is in force.
    month_view = dict(
        branch=branch,
        main_stem=primary["stem"],
        main_element=primary["element"],
        ten_god=primary["ten_god"],
        action=ACTION[group],
        month_main_state=by_main,
        season=season,
        season_element=leader,
        season_state=seasonal,
        seasonal_transition=leader != primary["element"],
    )
    evidence = {k: {"visible": [], "hidden": []} for k in ACTION}
    roots = []
    for r in rows:
        position = r["position"]
        if position != "日":
            evidence[_factor(me, r)]["visible"].append(position + "干" + r["stem"])
        for h in r["hidden"]:
            location = position + "支" + r["branch"] + "藏" + h["stem"]
            hg = _factor(me, h)
            evidence[hg]["hidden"].append(location)
            if hg == "比劫":
                roots.append(
                    {
                        "location": location,
                        "position": position,
                        "branch": r["branch"],
                        "stem": h["stem"],
                        "same_stem": h["stem"] == dm,
                        "principal": h["qi"] == "本气",
                        "qi": h["qi"],
                    }
                )
    exposed = [
        {
            "stem": h["stem"],
            "qi": h["qi"],
            "other_positions": [
                r["position"] for r in rows if r["position"] != "日" and h["stem"] == r["stem"]
            ],
            "same_as_day": h["stem"] == dm,
        }
        for h in month["hidden"]
    ]
    notes = []
    if leader != primary["element"]:
        notes.append("辰戌丑未为季末月，分列四时与本气两种观察角度，未按出生节后日数判司令。")
    if len(rows) == 3:
        notes.append("缺时柱，通根和透干仅限三柱内所见。")
    if not all(x["same_order"] for x in stars["branch_checks"].values()):
        notes.append("中余气顺序有差异，只按本气与其余藏干区分，不依次序赋权。")
    summary = (
        f"{dm}{me}日主，{branch}月本气{primary['stem']}，为{primary['ten_god']}（{ACTION[group]}）。"
    )
    if roots:
        summary += "同五行根见" + "、".join(x["location"] for x in roots) + "。"
    else:
        summary += "所列地支未见与日主同五行的藏干。"
    for family, title in (("印", "生扶"), ("比劫", "同类助力")):
        locations = evidence[family]["visible"]
        if locations:
            summary += title + "见" + "、".join(locations) + "。"
    return {
        "status": "evidence_only",
        "summary": summary,
        "day_master": dm,
        "element": me,
        "month": month_view,
        "roots": roots,
        "month_exposure": exposed,
        "evidence": evidence,
        "warnings": notes,
        "scope": "同五行藏干作为根的线索，分同干与异干。月令、根、印、比劫与克泄耗按位置列示。"
        "同一位置不累计分数。旺相休囚死只描述季节关系。冲合、调候、特格另看条件，不自动定身强弱或喜用神。",
    }
