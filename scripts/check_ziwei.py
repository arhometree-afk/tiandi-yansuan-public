from common import Z, compare, run


def _external(date_str, hour, sex):
    """The original adapter limits each palace to five adjective stars.

    Read the underlying engine without a length cap. This is one source,
    not a second independent vote for the external calculation.
    """
    from iztro_py import astro
    from vendor.mingli.calculate_chart import BRANCH_CN, build_chart, translate_name

    chart = build_chart(date_str, hour, sex)
    raw = astro.by_solar(date_str, hour, sex, language="zh-CN")
    complete = {
        BRANCH_CN[p.earthly_branch]: [translate_name(s) for s in p.adjective_stars] for p in raw.palaces
    }
    if len(chart["palaces"]) != 12 or len(chart["year_mutagens"]) != 4 or set(complete) != set(Z):
        raise ValueError("外部盘宫位或四化不完整")
    b = {
        "命宫": chart["soul_palace_branch"],
        "身宫": chart["body_palace_branch"],
        "五行局": chart["five_elements"],
    }
    extras = {}
    omitted = []
    problems = []
    for p in chart["palaces"]:
        z = p["earthly_branch"]
        if z in b or z not in complete:
            raise ValueError("外部盘宫支重复或无效")
        b[z] = {
            "宫名": p["name"],
            "宫干": p["heavenly_stem"],
            "主星": sorted(p["major_stars"]),
            "辅星": sorted(p["minor_stars"]),
            "大限": p["decadal_range"],
        }
        if p["is_empty"] != (not p["major_stars"]) or p["decadal_dizhi"] != p["heavenly_stem"] + z:
            problems.append(f"{z}宫空宫标志或大限干支不一致")
        if ("命宫" in p["tags"]) != (z == b["命宫"]) or ("身宫" in p["tags"]) != (z == b["身宫"]):
            problems.append(f"{z}宫命身标记不一致")
        subset = p["adjective_stars"]
        if subset != complete[z][: len(subset)]:
            problems.append(f"{z}宫杂曜摘要与原始引擎不符")
        omitted.extend(complete[z][len(subset) :])
        for star in complete[z]:
            if star in extras:
                problems.append(f"杂曜{star}重复")
            extras[star] = z
    for item in chart["year_mutagens"]:
        k = item["mutagen"]
        if k in b or k not in ("化禄", "化权", "化科", "化忌"):
            raise ValueError("外部盘四化重复或无效")
        b[k] = [item["star"], item["branch"]]
        if b[item["branch"]]["宫名"] != item["palace"]:
            problems.append(f"{k}所在宫名与落支不一致")
    if set(chart["empty_palaces"]) != {z for z in Z if not b[z]["主星"]}:
        problems.append("外部空宫清单与实坐主星不一致")
    return b, extras, chart["lunar_date"], sorted(omitted), problems


def calculate(window, sex, rule="strict"):
    from datetime import timedelta

    from calendar_review import review
    from time_window import chart_key, chart_view

    if window.ambiguous:
        unique = {}
        for t in window.samples.values():
            unique.setdefault(chart_key(t), chart_view(t))
        return dict(
            status="boundary",
            reason="记录范围跨时辰或跨日，不出确定盘。",
            candidates=list(unique.values()),
        )
    t = window.chart
    cal = review(t.date())
    lunar = cal["local"]
    note = dict(calendar=cal, lunar=lunar, ziwei_rule=rule, warnings=list(cal["warnings"]))
    if cal["status"] != "match" or cal["fixed_utc8"] != cal["external"]:
        return dict(status="difference", reason="农历口径有分歧，不自动安星。", **note)
    late = t.hour == 23
    if (late or lunar[-1]) and rule != "iztro":
        return dict(status="not_comparable", reason="晚子时或闰月须先明确排法，默认不定盘。", **note)
    from ziwei_lib import local, verify_layout

    hour = (t.hour + 1) // 2
    y, m, day, leap = lunar
    if late:
        if (t.date() + timedelta(days=1)).year > 2099:
            return dict(status="not_comparable", reason="晚子时需要次日历表，已超出 2099 年。", **note)
        following = review(t.date() + timedelta(days=1))
        note["next_calendar"] = following
        note["warnings"].extend(following["warnings"])
        if following["status"] != "match" or following["fixed_utc8"] != following["external"]:
            return dict(status="difference", reason="次日农历有分歧，暂停晚子时安星。", **note)
        day = following["local"][2]
        note["warnings"].append("按 iztro 晚子时约定，主星取次日农历日数，命身与生年仍用原年月。")
    elif leap:
        m = m % 12 + 1 if day > 15 else m
        note["warnings"].append("按 iztro 闰月约定，十六日起按下一月安星。")
    # At late Zi all four day-based adjective stars count forward, even
    # if the lunar ordinal used for the major stars resets to one.
    ordinal = lunar[2] + int(late)
    note["placement"] = {"month": m, "major_day": day, "hour_index": hour, "aux_ordinal": ordinal}
    a, aux = local([y, m, day, False], hour % 12, sex, ordinal=ordinal)
    b, extras, lunar_text, omitted, issues = _external(t.date().isoformat(), hour, sex)
    for label, layout, misc in (("本地", a, aux), ("外部", b, extras)):
        issues.extend(label + "：" + msg for msg in verify_layout(layout, misc, y, m, hour % 12, sex))
    audit = dict(
        major_count=sum(len(a[z]["主星"]) for z in Z),
        minor_count=sum(len(a[z]["辅星"]) for z in Z),
        misc_count=len(aux.keys() & extras.keys()),
        truncated_by_vendor=omitted,
        empty_branches=[z for z in Z if not a[z]["主星"]],
        issues=issues,
        conventions={
            "生年四化": "南派",
            "封诰": "iztro-py 0.5.0 从寅顺数",
            "封诰逆数备选": Z[(2 - hour) % 12],
        },
    )
    for star in sorted(aux.keys() | extras.keys()):
        a["杂曜/" + star] = aux.get(star)
        b["杂曜/" + star] = extras.get(star)
    fields = compare(a, b)
    return dict(
        status="match" if a == b and not issues else "difference",
        fields=fields,
        **note,
        external_lunar_text=lunar_text,
        star_audit=audit,
        unchecked_local=sorted(aux.keys() - extras.keys()),
        unchecked_external=sorted(extras.keys() - aux.keys()),
        scope="仅核实坐星，空宫不借星。大限按虚岁。杂曜含年解，取同一外部库完整列表补足摘要。双方按同一流派口径，不构成预测验证。",
    )


def check(t, sex):
    from time_window import Window

    return calculate(Window(t), sex)


if __name__ == "__main__":
    raise SystemExit(run(ziwei=True))
