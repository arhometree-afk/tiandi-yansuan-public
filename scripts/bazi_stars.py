"""Ten-god and hidden-stem audit. Input contains already resolved pillars.

Only the association of each stem with the day stem is tested. No scores,
ten-god rank, season strength or personality are inferred here.
"""

from lunar_python.util import LunarUtil
from vendor.bazi import pai_pan

ELEMENT = dict(zip("甲乙丙丁戊己庚辛壬癸", "木木火火土土金金水水", strict=True))
YANG = frozenset("甲丙戊庚壬")
GENERATES = dict(zip("木火土金水", "火土金水木", strict=True))
CONTROLS = dict(zip("木火土金水", "土金水木火", strict=True))
# SKILL §3 Step 1 and §4.1 specify 丁己 and 丙戊庚. Other rows follow
# the shared order of the two bundled tables. No numerical weights.
HIDDEN = {
    "子": "癸",
    "丑": "己癸辛",
    "寅": "甲丙戊",
    "卯": "乙",
    "辰": "戊乙癸",
    "巳": "丙戊庚",
    "午": "丁己",
    "未": "己丁乙",
    "申": "庚壬戊",
    "酉": "辛",
    "戌": "戊辛丁",
    "亥": "壬甲",
}
QI = ("本气", "中气", "余气")
_VALID = frozenset(LunarUtil.JIA_ZI)


def god(day: str, other: str) -> str:
    """Classify one visible or hidden stem. Identical stems imply 比肩."""
    if day not in ELEMENT or other not in ELEMENT:
        raise ValueError("十神计算须使用单个天干")
    me, target = ELEMENT[day], ELEMENT[other]
    same = (day in YANG) == (other in YANG)
    if me == target:
        return "比肩" if same else "劫财"
    if GENERATES[me] == target:
        return "食神" if same else "伤官"
    if CONTROLS[me] == target:
        return "偏财" if same else "正财"
    if CONTROLS[target] == me:
        return "七杀" if same else "正官"
    if GENERATES[target] == me:
        return "偏印" if same else "正印"
    raise ValueError("五行生克表不完整")


def _normal(value):
    # Only normalize the category label, never an interpretive judgement.
    return "七杀" if value == "偏官" else value


def stem_check(day: str, other: str) -> dict:
    own = god(day, other)
    vendor = pai_pan.shishen_of(pai_pan.GAN.index(day), pai_pan.GAN.index(other))
    lunar = LunarUtil.SHI_SHEN.get(day + other)
    return {
        "local": own,
        "pai_pan": vendor,
        "lunar_python": lunar,
        "status": "match" if own == _normal(vendor) == _normal(lunar) else "difference",
    }


def branch_check(branch: str) -> dict:
    """Compare membership, principal stem, and secondary ordering separately."""
    own = HIDDEN[branch]
    raw = pai_pan.CANGGAN.get(branch, ())
    vendor = "".join(g for g, _ in raw)
    lunar = "".join(LunarUtil.ZHI_HIDE_GAN.get(branch, ()))
    membership = sorted(own) == sorted(vendor) == sorted(lunar)
    principal = own[0] == vendor[:1] == lunar[:1]
    elements = all(ELEMENT.get(g) == element for g, element in raw)
    aligned = own == vendor == lunar
    return {
        "local": own,
        "pai_pan": vendor,
        "lunar_python": lunar,
        "same_members": membership,
        "same_principal": principal,
        "same_order": aligned,
        "vendor_elements_match": elements,
        "status": "match" if membership and principal and elements else "difference",
    }


def review(pillars: list[str]) -> dict:
    """Review one three- or four-pillar candidate in year/month/day/hour order."""
    if (
        not isinstance(pillars, (list, tuple))
        or len(pillars) not in (3, 4)
        or any(not isinstance(p, str) or p not in _VALID for p in pillars)
    ):
        raise ValueError("请按年、月、日、可选时的顺序传入三或四个合法干支")
    day = pillars[2][0]
    stems, branches, rows, warnings = {}, {}, [], []
    for position, pillar in zip("年月日时", pillars, strict=False):
        stem, branch = pillar
        if branch not in branches:
            check = branches[branch] = branch_check(branch)
            if check["status"] != "match":
                warnings.append(f"{branch}支的藏干集合、本气或五行存在分歧，须先核对。")
            elif not check["same_order"]:
                warnings.append(
                    f"{branch}支藏干集合与本气相同。按主文列{check['local']}，"
                    f"pai_pan 列{check['pai_pan']}，lunar_python 列{check['lunar_python']}。"
                    "中余气次序有异，不据次序直接判定强弱。"
                )
        for g in stem + HIDDEN[branch]:
            if g not in stems:
                stems[g] = stem_check(day, g)
                if stems[g]["status"] != "match":
                    warnings.append(f"{day}日主见{g}的十神映射有分歧，须先核对。")
        hidden = [
            {"stem": g, "element": ELEMENT[g], "qi": qi, "ten_god": stems[g]["local"]}
            for qi, g in zip(QI, HIDDEN[branch], strict=False)
        ]
        rows.append(
            {
                "position": position,
                "pillar": pillar,
                "stem": stem,
                "branch": branch,
                "element": ELEMENT[stem],
                "ten_god": "日主" if position == "日" else stems[stem]["local"],
                "hidden": hidden,
            }
        )
    checks = [*stems.values(), *branches.values()]
    return {
        "status": "match" if all(c["status"] == "match" for c in checks) else "difference",
        "day_master": day,
        "pillars": rows,
        "warnings": warnings,
        "stem_checks": stems,
        "branch_checks": branches,
        "scope": "日干位置标日主，其余同干标比肩。偏官仅在十神映射时归为七杀。次序、集合和本气分别核验。",
    }
