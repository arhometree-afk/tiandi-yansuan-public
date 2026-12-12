"""Publish only comparable local and external star placements."""

from common import Z
from report_html import Report
from ziwei_lib import MISC


def render(result, path):
    if result["status"] != "match" or any(
        x["local"] != x["external"] or x["status"] != "match" for x in result["fields"]
    ):
        raise ValueError("未通过核对")
    a = {x["field"]: x["local"] for x in result["fields"]}
    extras = {k.split("/", 1)[1]: z for k, z in a.items() if k.startswith("杂曜/")}
    if (
        set(extras) != MISC
        or not set(extras.values()) <= set(Z)
        or len(a) != len(result["fields"])
        or result["star_audit"]["issues"]
    ):
        raise ValueError("杂曜不全、条目重复或结构未通过检查")
    title = f"命宫在{a['命宫']}　身宫在{a['身宫']}　{a['五行局']}"
    doc = Report("紫微十二宫核对表", title)
    rows = []
    for z in Z:
        p = a[z]
        rows.append(
            [
                p["宫干"] + z,
                p["宫名"],
                " ".join(p["主星"]) or "—",
                " ".join(p["辅星"]) or "—",
                " ".join(s for s, branch in extras.items() if branch == z) or "—",
                p["大限"],
            ]
        )
    doc.table("干支 宫位 实坐主星 辅星 杂曜 大限（虚岁）", rows, "stack palaces")
    doc.heading("生年四化")
    changes = []
    for k in "禄权科忌":
        star, z = a["化" + k]
        changes.append(["化" + k, star, z, a[z]["宫名"]])
    doc.table("四化 星曜 落支 本命宫位", changes)
    mode = "当地真太阳时" if result["clock"]["chart_basis"] == "apparent_solar" else "当地标准时"
    policy = "按 iztro 的闰月和晚子时约定。" if result["ziwei_rule"] == "iztro" else ""
    doc.note(f"{mode}。{policy}已核 14 颗主星、14 颗辅星、38 项杂曜（含年解）。空宫不借星。")
    doc.note(
        "封诰按 iztro-py 0.5.0 从寅顺数。逆数备选落"
        + result["star_audit"]["conventions"]["封诰逆数备选"]
        + "。"
    )
    doc.notice(result.get("warnings", []))
    if result.get("year_probes"):
        doc.blocks.append('<section class="probes">')
        doc.heading("流年与大限")
        doc.note(result["year_basis"])
        for probe in result["year_probes"]:
            if probe["status"] != "match":
                raise ValueError("时间层未通过核对")
            doc.blocks.append("<article>")
            row = probe["local"]
            doc.heading(probe["on"] + "　虚岁 " + str(row["nominal_age"]))
            data = []
            for key, name in (("year", "流年"), ("decade", "大限")):
                if key not in row:
                    continue
                layer = row[key]
                for change, rec in layer["transformations"].items():
                    data.append(
                        [
                            name + layer["stem"] + layer["branch"],
                            change,
                            rec["star"],
                            rec["branch"],
                            rec["natal_palace"],
                            rec["layer_palace"],
                        ]
                    )
            doc.table("时间层 四化 星曜 落支 本命宫位 当层宫位", data, "stack")
            if "decade" not in row:
                doc.note(probe["scope"])
            doc.notice(probe["warnings"])
            doc.blocks.append("</article>")
        doc.blocks.append("</section>")
    doc.write(path)
