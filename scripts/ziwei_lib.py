"""Local placement rules indexed from 子. Caller resolves leap and late-Zi dates.

Rule reference: https://iztro.com/learn/setup
Use the iztro-py 0.5.0 convention for 封诰 and the 南派 natal transformations.
Do not import the external chart to infer any local placement.
"""

from common import G, Z

PALACES = "命宫 兄弟宫 夫妻宫 子女宫 财帛宫 疾厄宫 迁移宫 交友宫 官禄宫 田宅宫 福德宫 父母宫".split()
HUA = (
    "廉贞破军武曲太阳",
    "天机天梁紫微太阴",
    "天同天机文昌廉贞",
    "太阴天同天机巨门",
    "贪狼太阴右弼天机",
    "武曲贪狼天梁文曲",
    "太阳武曲太阴天同",
    "巨门太阳文曲文昌",
    "天梁紫微左辅武曲",
    "破军巨门太阴贪狼",
)
BUREAU = {
    "金": (4, "金四局"),
    "木": (3, "木三局"),
    "水": (2, "水二局"),
    "火": (6, "火六局"),
    "土": (5, "土五局"),
}

MAJOR = frozenset("紫微 天机 太阳 武曲 天同 廉贞 天府 太阴 贪狼 巨门 天相 天梁 七杀 破军".split())
MINOR = frozenset("禄存 擎羊 陀罗 天马 左辅 右弼 文昌 文曲 天魁 天钺 火星 铃星 地空 地劫".split())
MISC = frozenset(
    (
        "红鸾 天喜 龙池 凤阁 天哭 天虚 三台 八座 天刑 天姚 恩光 天贵 台辅 封诰 解神 年解 "
        "天巫 天月 阴煞 截路 空亡 天官 天福 天厨 天空 孤辰 寡宿 蜚廉 破碎 华盖 咸池 天才 "
        "天寿 天伤 天使 天德 月德 旬空"
    ).split()
)


def _misc(g, b, month, ordinal, h, soul, body, minor):
    """Compute 38 named placements. All numbers here are branch offsets."""
    m = month - 1
    season = ((b + 1) // 3) % 4
    # First empty branch in this ten-stem cycle. Select by year polarity.
    xun = (b - g - 2) % 12
    positions = {
        "红鸾": 3 - b,
        "天喜": 9 - b,
        "龙池": 4 + b,
        "凤阁": 10 - b,
        "天哭": 6 - b,
        "天虚": 6 + b,
        "三台": minor["左辅"] + ordinal - 1,
        "八座": minor["右弼"] - ordinal + 1,
        "恩光": minor["文昌"] + ordinal - 2,
        "天贵": minor["文曲"] + ordinal - 2,
        "台辅": 6 + h,
        "封诰": 2 + h,
        "天刑": 9 + m,
        "天姚": 1 + m,
        "解神": 8 + 2 * (m // 2),
        "年解": 10 - b,
        "阴煞": 2 - 2 * m,
        "天巫": Z.index("巳申寅亥"[m % 4]),
        "天月": Z.index("戌巳辰寅未卯亥未寅午戌寅"[m]),
        "截路": 8 - 2 * (g % 5),
        "空亡": 9 - 2 * (g % 5),
        "旬空": xun + b % 2,
        "天官": Z.index("未辰巳寅卯酉亥酉戌午"[g]),
        "天福": Z.index("酉申子亥卯寅午巳午巳"[g]),
        "天厨": Z.index("巳午子巳午申寅午酉亥"[g]),
        "天空": b + 1,
        "孤辰": 2 + 3 * season,
        "寡宿": 10 + 3 * season,
        "蜚廉": 8 - 3 * (b // 3) + b % 3,
        "破碎": Z.index("巳丑酉"[b % 3]),
        "华盖": 4 - 3 * b,
        "咸池": 9 - 3 * b,
        "天才": soul + b,
        "天寿": body + b,
        "天伤": soul - 7,
        "天使": soul - 5,
        "天德": 9 + b,
        "月德": 5 + b,
    }
    return {s: Z[i % 12] for s, i in positions.items()}


def local(lunar, h, sex, *, ordinal=None):
    year, month, day, leap = lunar
    if leap is not False or type(h) is not int or not 0 <= h < 12:
        raise ValueError("闰月或晚子时口径未定")
    if (
        any(type(v) is not int for v in (year, month, day))
        or not 1 <= month <= 12
        or not 1 <= day <= 30
        or sex not in ("男", "女")
    ):
        raise ValueError("紫微年月日或性别输入无效")
    if ordinal is None:
        ordinal = day
    elif type(ordinal) is not int or not 1 <= ordinal <= 31:
        raise ValueError("紫微日系杂曜日序无效")
    g, b = (year - 4) % 10, (year - 4) % 12
    soul, body = (month + 1 - h) % 12, (month + 1 + h) % 12

    def stem(i):
        return (2 * g + 2 + (i - 2) % 12) % 10

    idx = next(i for i in range(60) if i % 10 == stem(soul) and i % 12 == soul)
    n, name = BUREAU["金火木土金火水土金木水土火木水"[(idx // 2) % 15]]
    fill = (-day) % n
    zi = 1 + (day + fill) // n + (fill if fill % 2 == 0 else -fill)
    fu = 4 - zi
    majors = {
        s: zi - o
        for s, o in zip("紫微 天机 太阳 武曲 天同 廉贞".split(), (0, 1, 3, 4, 5, 8), strict=True)
    }
    majors.update(
        {
            s: fu + o
            for s, o in zip(
                "天府 太阴 贪狼 巨门 天相 天梁 七杀 破军".split(), (0, 1, 2, 3, 4, 5, 6, 10), strict=True
            )
        }
    )
    lu = Z.index("寅卯巳午巳午申酉亥子"[g])
    minor = {
        "禄存": lu,
        "擎羊": lu + 1,
        "陀罗": lu - 1,
        "天马": (2, 11, 8, 5)[b % 4],
        "左辅": 3 + month,
        "右弼": 11 - month,
        "文昌": 10 - h,
        "文曲": 4 + h,
        "天魁": Z.index("丑子亥亥丑子丑午卯卯"[g]),
        "天钺": Z.index("未申酉酉未申未寅巳巳"[g]),
        "火星": (2, 3, 1, 9)[b % 4] + h,
        "铃星": (3 if b % 4 == 2 else 10) + h,
        "地空": 11 - h,
        "地劫": 11 + h,
    }
    misc = _misc(g, b, month, ordinal, h, soul, body, minor)
    direction = 1 if (g % 2 == 0) == (sex == "男") else -1
    out = {"命宫": Z[soul], "身宫": Z[body], "五行局": name}
    for i, z in enumerate(Z):
        age = n + 10 * ((i - soul) * direction % 12)
        out[z] = {
            "宫名": PALACES[(soul - i) % 12],
            "宫干": G[stem(i)],
            "主星": sorted(s for s, v in majors.items() if v % 12 == i),
            "辅星": sorted(s for s, v in minor.items() if v % 12 == i),
            "大限": f"{age}-{age + 9}",
        }
    stars = {**majors, **minor}
    for i, k in enumerate("禄权科忌"):
        s = HUA[g][2 * i : 2 * i + 2]
        out["化" + k] = [s, Z[stars[s] % 12]]
    return out, misc


def verify_layout(layout, misc, year, month, h, sex):
    """Check each side independently. A match between two malformed charts is unsafe."""
    from lunar_python.util import LunarUtil

    errors = []
    soul = Z.index(layout["命宫"])
    body = Z.index(layout["身宫"])
    g = (year - 4) % 10
    if (soul + h) % 12 != (month + 1) % 12 or (body - h) % 12 != (month + 1) % 12:
        errors.append("命身宫与生月、时支不符")
    if not all(z in layout for z in Z):
        return errors + ["十二地支不全"]
    first = G.index("丙戊庚壬甲"[g % 5])
    for i, z in enumerate(Z):
        p = layout[z]
        if p["宫干"] != G[(first + (i - 2) % 12) % 10] or p["宫名"] != PALACES[(soul - i) % 12]:
            errors.append(f"{z}宫宫名或宫干与寅首不符")
    gz = layout[Z[soul]]["宫干"] + Z[soul]
    nayin = LunarUtil.NAYIN.get(gz)
    if not nayin or BUREAU[nayin[-1]][1] != layout["五行局"]:
        errors.append("命宫干支纳音与五行局不符")
    else:
        initial = BUREAU[nayin[-1]][0]
        forward = (year % 2 == 0) == (sex == "男")
        for n in range(12):
            z = Z[(soul + (n if forward else -n)) % 12]
            if layout[z]["大限"] != f"{initial + 10 * n}-{initial + 10 * n + 9}":
                errors.append(f"{z}宫大限起止或顺逆不符")
    where = {}
    for label, expected in (("主星", MAJOR), ("辅星", MINOR)):
        pairs = [(s, z) for z in Z for s in layout[z][label]]
        if len(pairs) != 14 or {s for s, _ in pairs} != expected:
            errors.append(f"{label}未按十四颗各实坐一次")
        where.update(pairs)
    if set(misc) != MISC or not set(misc.values()).issubset(set(Z)):
        errors.append("杂曜重复、缺失或位置无效")
    if (
        "天府" in where
        and "紫微" in where
        and (Z.index(where["天府"]) + Z.index(where["紫微"])) % 12 != 4
    ):
        errors.append("紫微与天府未按寅申轴对称")
    if any(len(layout[z]["主星"]) > 2 for z in Z):
        errors.append("单宫实坐主星多于两颗")
    for i, key in enumerate("禄权科忌"):
        star = HUA[g][2 * i : 2 * i + 2]
        if layout.get("化" + key) != [star, where.get(star)]:
            errors.append(f"化{key}星名或实坐支与生年干不符")
    return errors
