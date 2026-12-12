"""Expose the premises of traditional interpretations, never an automatic verdict.

The host skill's month-stem rule is kept separate from historical day divisions,
conditional balancing, and exceptional-pattern diagnostics. No predictive weights.
"""

from bazi_stars import CONTROLS, GENERATES, YANG, god
from common import G, Z
from lunar_python import EightChar
from lunar_python.util import LunarUtil
from vendor.bazi import pai_pan

# Twelve stages, starting at 长生. Earth follows fire in this variant.
FIRST = dict(zip(G, "亥午寅酉寅酉巳子申卯", strict=True))
STAGES = ("长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养")
NAYIN = "金火木土金火水土金木水土火木水" * 2
TIANYI_A = dict(
    zip(G, ("丑未", "子申", "亥酉", "亥酉", "丑未", "子申", "丑未", "寅午", "卯巳", "卯巳"), strict=True)
)
TIANYI_B = {**TIANYI_A, "庚": "寅午"}


def stage(day, branch):
    step = 1 if day in YANG else -1
    return STAGES[(step * (Z.index(branch) - Z.index(FIRST[day]))) % 12]


def auxiliary(pillars):
    """Traditional labels. Do not merge two variant lookup sets into a verdict."""
    dm = pillars[2][0]
    natal = list(zip("年月日时", pillars, strict=False))
    positions = []
    errors = []
    for place, p in natal:
        label = LunarUtil.NAYIN[p]
        idx = LunarUtil.JIA_ZI.index(p)
        if label[-1] != NAYIN[idx // 2]:
            errors.append(f"{place}柱纳音五行与干支序号不符")
        state = stage(dm, p[1])
        # Independent offset table packaged by lunar_python. Do not use its
        # date-based constructor here: it would impose an extra calendar basis.
        offset = EightChar._EightChar__CHANG_SHENG_OFFSET[dm]
        i = Z.index(p[1]) if G.index(dm) % 2 == 0 else -Z.index(p[1])
        if EightChar.CHANG_SHENG[(offset + i) % 12] != state:
            errors.append(f"{place}支十二长生不符")
        positions.append({"position": place, "nayin": label, "day_stage": state})
    rows = []
    variants = []

    def label(name, origin, targets, version="本表"):
        rows.append(
            dict(
                name=name,
                origin=origin,
                targets=targets,
                version=version,
                hits=[k + "支" + p[1] for k, p in natal if p[1] in targets],
            )
        )

    for name, p in (natal[0], natal[2]):
        g, b = p
        origin = name + "干" + g
        label("文昌", origin, pai_pan.WENCHANG[g], "上游年干、日干表")
        if TIANYI_A[g] == TIANYI_B[g]:
            label("天乙", origin, TIANYI_A[g])
        else:
            label("天乙", origin, TIANYI_A[g], "甲戊庚同组")
            label("天乙", origin, TIANYI_B[g], "庚辛同组")
            variants.append("庚干天乙分两种查法，分列丑未和寅午，不将并集当成一种规则。")
        origin = name + "支" + b
        for title, ref, first in (
            ("桃花", pai_pan.TAOHUA, 9),
            ("驿马", pai_pan.YIMA, 2),
            ("将星", pai_pan.JIANGXING, 0),
            ("华盖", pai_pan.HUAGAI, 4),
        ):
            # Year/day branch triad and the direction of its associated star.
            i = Z.index(b) % 4
            target = Z[(first - 3 * i) % 12]
            if target != ref[pai_pan.SANHE[b]]:
                errors.append(origin + title + "查表差异")
            label(title, origin, target, "年支、日支分列")
    lu = next(z for z in Z if stage(dm, z) == "临官")
    if lu != pai_pan.CIGUAN[dm]:
        errors.append("禄神与临官位置不一致")
    label("禄神", "日干" + dm, lu)
    if pai_pan.JINYU[dm] != Z[(Z.index(lu) + 2) % 12]:
        errors.append("金舆与禄前二位关系不同")
    label("金舆", "日干" + dm, pai_pan.JINYU[dm], "上游日干表")
    peak = next(z for z in Z if stage(dm, z) == "帝旺")
    if dm in YANG:
        label("阳刃", "日干" + dm, peak, "仅五阳干")
        if peak != pai_pan.YANGBLADE[dm]:
            errors.append("阳干刃位与帝旺表不同")
    else:
        variants.append("阴干在仅五阳干取刃的口径下不判。另列日干帝旺作对照。")
        label("阴干帝旺参照", "日干" + dm, peak, "不自动定刃")
        if peak != pai_pan.YANGBLADE[dm]:
            variants.append(f"上游阴干刃表为{pai_pan.YANGBLADE[dm]}，本表帝旺为{peak}，不合并。")
    y = Z.index(pillars[0][1])
    for title, base in (("红鸾", 3), ("天喜", 9)):
        label(title, "年支" + Z[y], Z[(base - y) % 12], "年支逆排，和同源紫微项不重复计证据")
    return {
        "positions": positions,
        "lookups": rows,
        "variants": list(dict.fromkeys(variants)),
        "errors": errors,
        "status": "difference" if errors else "checked",
        "scope": "纳音核五行，十二长生按日干阳顺阴逆、土随火。神煞只提供查表线索，未见不作否定证据。",
    }


def _choose(order, visible, day):
    # Original simplified rule. Other exposed stems must remain visible
    # even where the original ranking has no third-stem rule.
    pick = 0
    route = "本气透出" if order[0] in visible else "本气未透，按原表暂回本气"
    if order[0] not in visible and len(order) > 1 and order[1] in visible:
        pick = 1
        route = "本气未透，第二位透出"
    selected = order[pick]
    return {
        "order": order,
        "stem": selected,
        "ten_god": god(day, selected),
        "route": route,
        "other_exposed": [g for g in order if g in visible and g != selected],
    }


def _month_pattern(stars, strength, relations):
    rows = stars["pillars"]
    day = stars["day_master"]
    m = rows[1]["branch"]
    visible = {r["stem"] for r in rows if r["position"] != "日"}
    check = stars["branch_checks"][m]
    choices = []
    for key in ("local", "pai_pan", "lunar_python"):
        order = check[key]
        if order not in [c["order"] for c in choices]:
            choices.append(_choose(order, visible, day))
    different = len({c["stem"] for c in choices}) > 1
    primary = choices[0]
    category = primary["ten_god"]
    notes = []
    if len(rows) < 4:
        notes.append("少时干，透藏与格局候选可能改变。")
    if different:
        notes.append("月支藏干排序会改变取格起点，保留两种候选。")
    if category in ("比肩", "劫财"):
        if stage(day, m) == "临官":
            category = "建禄线索"
        elif day in YANG and stage(day, m) == "帝旺":
            category = "阳刃线索"
        else:
            category = "比劫当令线索" if primary["stem"] == check["local"][0] else "比劫透出线索"
        notes.append("比劫另审可用的财、官杀、食伤及印，不直接造比肩格或劫财格。")
    if m in "辰戌丑未":
        notes.append("季末杂气月，分开审查各透干、会支和节后日数。")
    if any(x["route"].startswith("本气未透") and x["other_exposed"] for x in choices):
        notes.append("其他藏干另有透出，不把简化取法视为唯一答案。")
    related = []
    for link in relations["relations"]:
        if any("月" in places for places in link["positions"].values()):
            related.append([link["kind"], link["members"]])
    if related:
        notes.append("月柱另有干支关系，须看位置、冲合和成化条件。")
    return {
        "basis": "原技能月令透藏简法，日干本位另列。",
        "starting_point": category if not different else None,
        "alternatives": choices,
        "exposure": strength["month_exposure"],
        "month_relations": related,
        "order_changes_candidate": different,
        "status": "competing" if different else "candidate",
        "cautions": notes,
    }


def _balance(stars, strength, relations):
    me = strength["element"]
    season = strength["month"]["season"]
    factory = {
        me: "比劫",
        GENERATES[me]: "食伤",
        CONTROLS[me]: "财",
        next(k for k, v in GENERATES.items() if v == me): "印",
        next(k for k, v in CONTROLS.items() if v == me): "官杀",
    }
    inverse = {v: k for k, v in factory.items()}

    def show(key):
        return {"group": key, "element": inverse[key], **strength["evidence"][key]}

    # Only form a bridge diagnostic for an actual, exposed opposing pair.
    locations = {e: [] for e in factory}
    for r in stars["pillars"]:
        locations[r["element"]].append(r["position"] + "干" + r["stem"])
        h = r["hidden"][0]
        locations[h["element"]].append(r["position"] + "支本气" + h["stem"])
    bridges = []
    for a, b in CONTROLS.items():
        if locations[a] and locations[b]:
            via = GENERATES[a]
            bridges.append(
                dict(path=[a, via, b], sources=[locations[a], locations[b]], via=show(factory[via]))
            )
    climate = {"season": season, "question": "核实原局寒暖燥湿及实际制约，不凭月份直接补缺。"}
    if (season, me) in (("夏", "土"), ("冬", "金")):
        focus = "水" if season == "夏" else "火"
        climate.update(example="夏土润燥" if focus == "水" else "冬金取暖", inspect=show(factory[focus]))
    if strength["month"]["seasonal_transition"]:
        climate["check"] = "季末月须结合节后位置，不能直接套用整季。"

    # Counterexamples are prompts to examine; they do not automatically
    # invalidate transformed or exceptional patterns.
    def evidence(groups):
        return [
            site for k in groups for t in ("visible", "hidden") for site in strength["evidence"][k][t]
        ]

    checks = {
        "follow": {
            "support_to_check": evidence(("比劫", "印")),
            "question": "从势前核实根、印、比是否真能生扶，哪一方成势，是否有反例。",
        },
        "dominant": {
            "counterforce_to_check": evidence(("官杀", "财")),
            "question": "专旺前核实是否一气成势，有无有效克制、耗泄和破局。",
        },
        "transform": {
            "stem_pairs": [v for v in relations["relations"] if v["kind"] == "天干五合"],
            "question": "合与化分开。逐项核查日干参与、月令、化神根据、争合和阻隔。",
        },
    }
    contacts = []
    for root in strength["roots"]:
        p = root["position"]
        involves = [
            r["kind"] + r["members"]
            for r in relations["relations"]
            if r["kind"] not in ("天干五合", "伏吟", "同支伏吟")
            and p in r["positions"].get(root["branch"], [])
        ]
        if involves:
            contacts.append({"root": root["location"], "relations": involves})
    return {
        "ordinary_only": {
            "if_weak": [show(k) for k in ("印", "比劫")],
            "if_strong": [show(k) for k in ("官杀", "食伤", "财")],
        },
        "climate": climate,
        "bridges": bridges,
        "root_contacts": contacts,
        "exceptions": checks,
        "scope": "分支是相反假设下的复查方向。通关只列明干或本气两端俱见的生克路径，仍须核位置和有效性。根遇冲合不自动抹去。",
    }


def review(stars, strength, relations):
    if (
        stars["status"] != "match"
        or relations["status"] != "match"
        or strength["status"] != "evidence_only"
    ):
        return {"status": "withheld", "reason": "前置结构有分歧，暂停格局和取用分析。"}
    return {
        "status": "conditional",
        "pattern": _month_pattern(stars, strength, relations),
        "use": _balance(stars, strength, relations),
        "scope": "取格起点、调候、通关和扶抑分别检查。本表不强定成格、强弱、喜忌或用神。",
    }
