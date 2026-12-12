"""Pairwise and natal-to-transit **structural** relations only."""

from itertools import combinations

from bazi_stars import HIDDEN, god
from common import G
from relations import FIVE, POSITIONS, _branch_relations
from ziwei_lib import HUA


def four_changes(stem):
    if stem not in G or len(stem) != 1:
        raise ValueError("四化查询需要一个天干")
    sequence = HUA[G.index(stem)]
    return {"化" + label: sequence[2 * i : 2 * i + 2] for i, label in enumerate("禄权科忌")}


def _positions(slots, i):
    pos = {}
    for name, p in slots:
        pos.setdefault(p[i], []).append(name)
    return pos


def _facts(slots):
    stems = _positions(slots, 0)
    branches = _positions(slots, 1)
    results = _branch_relations(branches)
    for pair, element in FIVE.items():
        if set(pair) <= set(stems):
            results.append(
                dict(
                    kind="天干五合",
                    members=pair,
                    positions={k: stems[k] for k in pair},
                    candidate_element=element,
                )
            )
    return results


def _spans(row, left, right):
    groups = list(row["positions"].values())
    if len(groups) == 1:
        return bool(left.intersection(groups[0]) and right.intersection(groups[0]))
    # At least two distinct *member* characters must span the sources.
    return any(
        i != j and left.intersection(a) and right.intersection(b)
        for i, a in enumerate(groups)
        for j, b in enumerate(groups)
    )


def cross(left, right):
    """Only combinations with contributors from both sides. Keep origins."""
    left_names = {k for k, _ in left}
    right_names = {k for k, _ in right}
    if left_names & right_names:
        raise ValueError("位置标签重复")
    all_rows = _facts([*left, *right])
    existing = {(x["kind"], x["members"]) for side in (left, right) for x in _facts(side)}
    out = []
    for row in all_rows:
        if _spans(row, left_names, right_names):
            row["also_within_one_side"] = (row["kind"], row["members"]) in existing
            out.append(row)
    for index, label in ((1, "同支"), (0, "同干")):
        a, b = _positions(left, index), _positions(right, index)
        for char in sorted(a.keys() & b.keys()):
            out.append({"kind": label, "members": char, "positions": {char: a[char] + b[char]}})
    identical = {p for _, p in left} & {p for _, p in right}
    for p in sorted(identical):
        out.append(
            {"kind": "同柱", "members": p, "positions": {p: [n for n, v in left + right if v == p]}}
        )
    return out


def _labelled(pillars, label):
    return [(label + place, p) for place, p in zip(POSITIONS, pillars, strict=False)]


def _link(a, b):
    if a == b:
        return ["同柱"]
    row = []
    if a[0] == b[0]:
        row.append("同干")
    if a[1] == b[1]:
        row.append("同支")
    for rel in _facts([("甲方", a), ("乙方", b)]):
        row.append(rel["kind"])
    return row


def pair(a, b, code_a, code_b):
    facts = []
    for pos, x, y in zip(POSITIONS, a, b, strict=False):
        facts.append({"position": pos, code_a: x, code_b: y, "structure": _link(x, y)})
    day_a, day_b = a[2][0], b[2][0]
    return {
        "pair": [code_a, code_b],
        "aligned": facts,
        "day_stems": {
            code_a + "看" + code_b: god(day_a, day_b),
            code_b + "看" + code_a: god(day_b, day_a),
        },
        "cross": cross(_labelled(a, code_a), _labelled(b, code_b)),
        "shared_year_stem": a[0][0] == b[0][0],
        "shared_year_branch": a[0][1] == b[0][1],
        "shared_month_pillar": a[1] == b[1],
        "shared_day_pillar": a[2] == b[2],
        "unknown_hour": [code for p, code in ((a, code_a), (b, code_b)) if len(p) == 3],
    }


def pair_report(groups):
    from check_pillars import validate

    if len(groups) not in (2, 3):
        raise ValueError("合盘需两组或三组独立的年月日或年月日时柱")
    for values in groups:
        validate(values)
    labels = ["A", "B", "C"][: len(groups)]
    pairs = [
        pair(groups[i], groups[j], labels[i], labels[j]) for i, j in combinations(range(len(groups)), 2)
    ]
    return {
        "status": "partial" if any(len(p) == 3 for p in groups) else "pass",
        "pairs": pairs,
        "warnings": [
            "仅对照提供的柱，不推断真实关系、婚姻或人格。",
            "跨盘同字与成局只标共现，不给匹配百分比，不把两人的柱合并判格。"
            "共用的时间与四化来源不作独立印证。",
        ],
    }


def describe_transit(natal, flows):
    from check_pillars import validate
    from lunar_python.util import LunarUtil

    validate(natal)
    if len({label for label, _ in flows}) != len(flows) or any(
        p not in LunarUtil.JIA_ZI for label, p in flows
    ):
        raise ValueError("流层名称重复或干支无效")
    day = natal[2][0]
    hits = []
    for label, p in flows:
        links = _link(natal[2], p)
        hits.append(
            {
                "layer": label,
                "pillar": p,
                "ten_god": god(day, p[0]),
                "hidden": [[g, god(day, g)] for g in HIDDEN[p[1]]],
                "same_pillar": [k for k, other in zip(POSITIONS, natal, strict=False) if other == p],
                "same_branch_only": [
                    k
                    for k, other in zip(POSITIONS, natal, strict=False)
                    if other != p and p[1] == other[1]
                ],
                "to_day": links,
            }
        )
    return {
        "layers": hits,
        "cross": cross(_labelled(natal, "原"), flows),
        "luck_stem_only": [four_changes(p[0]) for label, p in flows if label == "指定运"],
        "scope": "只列原局与所给时间层共同参与的结构。相同来源不重复计分，合不等于化。",
    }
