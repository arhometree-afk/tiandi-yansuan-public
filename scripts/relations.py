"""Structural relations for verified natal pillars, without fate or strength scores.

The skill §4.2/§5.8 and R-001..R-003, R-010..R-011 define the adopted
conventions. Public reference for punishment pairs and cycles:
https://zh.wikisource.org/wiki/三命通會/卷二
Five stem pairs and their conditional elements:
https://zh.wikisource.org/wiki/五行精紀
"""

from itertools import combinations

from lunar_python.util import LunarUtil
from vendor.bazi import pai_pan

G, Z = pai_pan.GAN, pai_pan.ZHI
POSITIONS = ("年", "月", "日", "时")
FIVE = {"甲己": "土", "乙庚": "金", "丙辛": "水", "丁壬": "木", "戊癸": "火"}
PAIRS = {
    "六合": ("子丑", "寅亥", "卯戌", "辰酉", "巳申", "午未"),
    "六冲": ("子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"),
    "六害": ("子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"),
    "六破": ("子酉", "卯午", "辰丑", "未戌", "寅亥", "巳申"),
}
TRINES = {"申子辰": "水", "亥卯未": "木", "寅午戌": "火", "巳酉丑": "金"}
SEASONS = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}
CYCLES = ("寅巳申", "丑戌未")
SELF = "辰午酉亥"
HIDDEN_EXAMPLES = ("午申", "寅丑", "卯申")
CONTROLS = dict(zip("木土水火金", "土水火金木", strict=True))


def _control(pair):
    """Name the five-element restraint direction, without assigning strength."""
    a, b = pair
    for x, y in ((a, b), (b, a)):
        left = LunarUtil.WU_XING_GAN[x]
        right = LunarUtil.WU_XING_GAN[y]
        if CONTROLS[left] == right:
            return f"{x}{left}克{y}{right}"
    raise ValueError("天干五合与五行表不符")


def _positions(values):
    out = {}
    for place, value in zip(POSITIONS, values, strict=False):
        out.setdefault(value, []).append(place)
    return out


def _row(kind, members, by_position, **extra):
    return {"kind": kind, "members": members, "positions": {x: by_position[x] for x in members}, **extra}


def _branch_relations(pos):
    """Emit each structure once, preserving other independent overlaps."""
    seen = set(pos)
    rows = []
    for kind, pairs in PAIRS.items():
        for pair in pairs:
            if set(pair) <= seen:
                rows.append(_row(kind, pair, pos))
    for triple, element in TRINES.items():
        present = "".join(z for z in triple if z in seen)
        if len(present) == 3:
            rows.append(_row("三合", triple, pos, element=element))
        elif len(present) == 2:
            kind = "半合" if triple[1] in seen else "拱"
            rows.append(
                _row(
                    kind, present, pos, element=element, missing=next(z for z in triple if z not in seen)
                )
            )
    for triple, element in SEASONS.items():
        if set(triple) <= seen:
            rows.append(_row("三会", triple, pos, element=element))
    if set("子卯") <= seen:
        rows.append(_row("相刑", "子卯", pos))
    for cycle in CYCLES:
        present = "".join(z for z in cycle if z in seen)
        if len(present) == 3:
            rows.append(_row("三刑", cycle, pos))
        elif len(present) == 2:
            rows.append(_row("三刑未全", present, pos, missing=next(z for z in cycle if z not in seen)))
    for z in SELF:
        if len(pos.get(z, [])) >= 2:
            rows.append(_row("自刑", z + z, pos))
    return rows


def _table_checks():
    """Cross-check tables only where a second tabulation exists."""
    errors = []
    for title, chars, pairs, tab in (
        ("天干五合", G, FIVE, LunarUtil.HE_GAN_5),
        ("六合", Z, PAIRS["六合"], LunarUtil.HE_ZHI_6),
        ("六冲", Z, PAIRS["六冲"], LunarUtil.CHONG),
    ):
        own = {x: y for pair in pairs for x, y in (pair, pair[::-1])}
        if own != dict(zip(chars, tab, strict=True)):
            errors.append(title + "与 lunar_python 表不同")
    if {z: e for t, e in TRINES.items() for z in t} != pai_pan.SANHE:
        errors.append("三合与 pai_pan 表不同")
    return errors


def _hidden(pos, errors):
    """Flag shared hidden stem pairs; avoid inventing a full 暗合 catalogue."""
    source = {z: {s for s, _ in pai_pan.CANGGAN[z]} for z in pos}
    for z in pos:
        if source[z] != set(LunarUtil.ZHI_HIDE_GAN[z]):
            errors.append(z + "藏干集合有分歧")
    links = []
    for a, b in combinations((z for z in Z if z in pos), 2):
        hits = [
            pair
            for pair in FIVE
            for x, y in [pair]
            if (x in source[a] and y in source[b]) or (y in source[a] and x in source[b])
        ]
        if hits:
            example = next((s for s in HIDDEN_EXAMPLES if set(s) == {a, b}), None)
            kind = "暗合" if example else "藏干五合候选"
            links.append(
                _row(
                    kind,
                    example or a + b,
                    pos,
                    stem_pairs=hits,
                    restraint=[_control(pair) for pair in hits],
                )
            )
    return links


def _day_void(day, positions, errors):
    left = Z.index(day[1]) - G.index(day[0])
    branches = "".join(Z[(left + i) % len(Z)] for i in (10, 11))
    if not (branches == LunarUtil.getXunKong(day) == "".join(pai_pan.kongwang_zhi(*day))):
        errors.append("日柱旬空有分歧")
    return {"branches": branches, "positions": {z: positions[z] for z in branches if z in positions}}


def review(pillars: list[str]) -> dict:
    """Input order is year, month, day, optional hour. Validate each sexagenary pair."""
    if not isinstance(pillars, (tuple, list)) or len(pillars) not in (3, 4):
        raise ValueError("请按年月日、可选时柱顺序提供三柱或四柱")
    if any(not isinstance(p, str) or p not in LunarUtil.JIA_ZI for p in pillars):
        raise ValueError("干支必须属于六十甲子")
    g = _positions(p[0] for p in pillars)
    z = _positions(p[1] for p in pillars)
    errors = _table_checks()
    rows = []
    warnings = []
    for pair, element in FIVE.items():
        if set(pair) <= set(g):
            condition = "化神须另核月令及成化条件，未判化。"
            if pair == "戊癸" and pillars[1][1] == "亥":
                condition = "按 R-003，亥月水旺时只合不化。"
            rows.append(
                _row(
                    "天干五合",
                    pair,
                    g,
                    candidate_element=element,
                    restraint=_control(pair),
                    condition=condition,
                )
            )
    rows.extend(_branch_relations(z))
    for pillar, slots in _positions(pillars).items():
        if len(slots) > 1:
            rows.append({"kind": "伏吟", "members": pillar, "positions": {pillar: slots}})
    for branch in z:
        if len({p for p in pillars if p[1] == branch}) > 1:
            rows.append(_row("同支伏吟", branch, z))
    if any(r["kind"] == "三刑未全" for r in rows):
        warnings.append("三刑只见两支，保留两支关系，不按全刑断。")
    if any(r["kind"] in ("六合", "三合", "三会", "半合", "天干五合") for r in rows):
        warnings.append("各组合只记录结构，未判合化。")
    day_void = _day_void(pillars[2], z, errors)
    hidden = _hidden(z, errors)
    return {
        "status": "difference" if errors else "match",
        "warnings": warnings + errors,
        "differences": errors,
        "relations": rows,
        "hidden_links": hidden,
        "day_void": day_void,
        "scope": "只查原局结构。仅五合配对、六合、六冲、三合、藏干集合及旬空有外部表复核。其余依主文，藏干五合候选不等于已定暗合。",
    }
