"""Explicit annual probes for a verified natal chart, never by guessing a time."""

from datetime import date

from bazi_lib import gz
from calendar_review import review
from common import Z
from cross_chart import four_changes
from vendor.mingli.calculate_chart import BRANCH_CN, STEM_CN
from ziwei_lib import PALACES


def _view(basis, stem, branch):
    result = {"stem": stem, "branch": branch, "natal_palace": basis[branch]["宫名"]}
    result["palace_names"] = {z: PALACES[(Z.index(branch) - Z.index(z)) % 12] for z in Z}
    where = {star: z for z in Z for k in ("主星", "辅星") for star in basis[z][k]}
    result["transformations"] = {}
    for k, s in four_changes(stem).items():
        z = where[s]
        result["transformations"][k] = {
            "star": s,
            "branch": z,
            "natal_palace": basis[z]["宫名"],
            "layer_palace": result["palace_names"][z],
        }
    return result


def _external(raw, item):
    pnames = {p.name: p.translate_name() for p in raw.palaces}
    stars = {
        s.name: (s.translate_name(), BRANCH_CN[p.earthly_branch])
        for p in raw.palaces
        for s in [*p.major_stars, *p.minor_stars]
    }
    names = {BRANCH_CN[p.earthly_branch]: p.translate_name() for p in raw.palaces}
    z = BRANCH_CN[item.earthly_branch]
    if item.index != (Z.index(z) - 2) % 12 or len(item.palace_names) != 12 or len(item.mutagen) != 4:
        raise ValueError("外部时间层位置或四化数量有误")
    layer = {Z[(i + 2) % 12]: pnames[v] for i, v in enumerate(item.palace_names)}
    changes = {}
    for k, s in zip("禄权科忌", item.mutagen, strict=True):
        star, b = stars[s]
        changes["化" + k] = {
            "star": star,
            "branch": b,
            "natal_palace": names[b],
            "layer_palace": layer[b],
        }
    return {
        "stem": STEM_CN[item.heavenly_stem],
        "branch": z,
        "natal_palace": names[z],
        "palace_names": layer,
        "transformations": changes,
    }


def inspect(result, window, sex, dates):
    if result["status"] != "match":
        result["year_probe_skipped"] = True
        return
    from iztro_py import astro

    natal_day = window.chart.date()
    raw = astro.by_solar(natal_day.isoformat(), result["placement"]["hour_index"], sex, language="zh-CN")
    basis = {x["field"]: x["local"] for x in result["fields"]}
    bounds = {}
    for z in Z:
        first, last = map(int, basis[z]["大限"].split("-"))
        bounds.update({k: z for k in range(first, last + 1)})
    out = []
    for entry in dict.fromkeys(dates):
        d = date.fromisoformat(entry)
        if d.isoformat() != entry or d < natal_day or d.year > 2099:
            raise ValueError("流年参照日需用公历 YYYY-MM-DD，不能早于排盘日或超出 2099 年。")
        cal = review(d)
        if cal["status"] != "match" or cal["fixed_utc8"] != cal["external"]:
            out.append({"on": entry, "status": "difference", "calendar": cal})
            continue
        y = cal["local"][0]
        age = y - result["lunar"][0] + 1
        yg = gz(y - 4)
        ext = raw.horoscope(entry)
        local = {"nominal_age": age, "year": _view(basis, *yg)}
        external = {"nominal_age": ext.nominal_age, "year": _external(raw, ext.yearly)}
        if age in bounds:
            z = bounds[age]
            local["decade"] = _view(basis, basis[z]["宫干"], z)
            external["decade"] = _external(raw, ext.decadal)
            label = "大限"
        elif age < min(bounds):
            label = "首限前，仅列流年，不推童限"
        else:
            label = "超出十二段大限，仅列流年"
        row = {
            "on": entry,
            "lunar": cal["local"],
            "scope": label,
            "warnings": cal["warnings"],
            "status": "match" if local == external else "difference",
            "local": local,
        }
        if local != external:
            row["external"] = external
        out.append(row)
    result["year_probes"] = out
    result["year_basis"] = (
        "按给定公历日期查农历年，正月初一换岁。年支起流年命宫。大限依虚岁查本命盘，四化只标原实坐星在各层的宫名。"
    )
    if any(x["status"] != "match" for x in out):
        result["status"] = "difference"
        result["warnings"].append("流年核对有分歧，停止整份出图。")
