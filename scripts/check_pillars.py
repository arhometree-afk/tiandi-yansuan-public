"""Read three or four supplied pillars, or audit candidates from check_bazi.py."""

import json
import sys

from common import G, Parser, Z, bootstrap, safe_argv, versions


def validate(pillars):
    """Basic year-to-month and day-to-hour constraints. Never infer a date."""
    if not isinstance(pillars, (tuple, list)) or len(pillars) not in (3, 4):
        raise ValueError("请依次输入年、月、日三柱，时柱可省略。")
    for p in pillars:
        if (
            not isinstance(p, str)
            or len(p) != 2
            or p[0] not in G
            or p[1] not in Z
            or G.index(p[0]) % 2 != Z.index(p[1]) % 2
        ):
            raise ValueError(f"{p} 不属于六十甲子。")
    y, m, d = pillars[:3]
    expected_month = G[(G.index(y[0]) * 2 + 2 + (Z.index(m[1]) - 2) % 12) % 10]
    if m[0] != expected_month:
        raise ValueError(f"五虎遁不符。按{y[0]}年、{m[1]}月应为{expected_month}{m[1]}，请核实原盘。")
    if len(pillars) == 4:
        h = pillars[3]
        expected_hour = G[(G.index(d[0]) * 2 + Z.index(h[1])) % 10]
        if h[0] != expected_hour:
            raise ValueError(
                f"五鼠遁不符。按{d[0]}日、{h[1]}时应为{expected_hour}{h[1]}，请核实日界和原盘。"
            )


def review(pillars):
    from bazi_stars import review as stars_check
    from interpretation import auxiliary
    from interpretation import review as interpret
    from relations import review as relations_check
    from strength import review as strength_check

    validate(pillars)
    stars = stars_check(pillars)
    relations = relations_check(pillars)
    strength = strength_check(stars)
    other = auxiliary(pillars)
    reading = interpret(stars, strength, relations)
    ok = stars["status"] == relations["status"] == "match" and not other["errors"]
    warnings = list(
        dict.fromkeys(stars["warnings"] + relations["warnings"] + strength.get("warnings", []))
    )
    warnings.extend(other["errors"])
    if reading.get("pattern", {}).get("order_changes_candidate"):
        warnings.append("月支藏干次序会改变格局候选，不固定取格。")
    return {
        "status": "match" if ok else "difference",
        "pillars": list(pillars),
        "complete": len(pillars) == 4,
        "stars": stars,
        "relations": relations,
        "strength": strength,
        "interpretation": reading,
        "auxiliary": other,
        "warnings": warnings,
        "scope": "只核给定干支结构和可复算的对应关系。未据此验证出生日期、判定身强身弱或认定预测有效。",
    }


def attach(doc):
    """Use only whole combinations, never the Cartesian product of possible pillars."""
    groups = {}
    if "segments" in doc:
        for row in doc["segments"]:
            for key in ("local", "external"):
                groups.setdefault(tuple(row[key]), None)
    elif "candidates" in doc:
        for row in doc["candidates"]:
            groups.setdefault(tuple(row["pillars"]), None)
    if not groups:
        return doc
    items = [review(p) for p in groups]
    equal = all(entry["status"] == "match" for entry in items)
    doc["pillar_reviews"] = items
    doc["pillar_check"] = "match" if equal else "difference"
    if not equal:
        doc.setdefault("warnings", []).append("十神、藏干或关系核对有分歧，先查候选明细。")
        if doc["status"] == "pass":
            doc["status"] = "diff"
    if len(items) > 1:
        doc.setdefault("warnings", []).append("多套候选逐组核算，不将各组证据混用。")
    for item in items:
        if item["interpretation"].get("pattern", {}).get("order_changes_candidate"):
            doc.setdefault("warnings", []).append("候选月支藏干次序影响取格，请同时列出两种依据。")
        for branch, c in item["stars"]["branch_checks"].items():
            if c["status"] == "match" and not c["same_order"]:
                w = f"{branch}藏干次序存在差异，详见对应候选的 branch_checks。"
                if w not in doc.setdefault("warnings", []):
                    doc["warnings"].append(w)
    return doc


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        parser = Parser(description="只核给定的年月日三柱或年月日时四柱，不推断出生资料。")
        parser.add_argument("--pillars", nargs="+", required=True, metavar="干支")
        from pathlib import Path

        parser.add_argument("--html", type=Path)
        args = parser.parse_args(safe_argv())
        result = review(args.pillars)
        if args.html and result["status"] == "match":
            from report_html import bazi

            bazi(result, args.html)
            result["html"] = str(args.html.resolve())
        elif args.html:
            result["html_skipped"] = True
        result["versions"] = versions()
        code = 0 if result["status"] == "match" else 1
    except Exception as exc:
        result = {"status": "error", "reason": str(exc)}
        code = 2
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
