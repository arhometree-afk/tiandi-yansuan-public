"""Offline verification CLI. Only import runtime dependencies after bootstrap."""

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL_VERSION = "1.5.0"
PY = Path(sys.executable)
G = "甲乙丙丁戊己庚辛壬癸"
Z = "子丑寅卯辰巳午未申酉戌亥"
DEFAULT_ZONE = "UTC+08:00"
CODES = {
    "pass": 0,
    "match": 0,
    "diff": 1,
    "difference": 1,
    "boundary": 2,
    "partial": 2,
    "not_comparable": 2,
    "error": 2,
}


def bootstrap():
    if sys.version_info[:2] != (3, 11):
        raise SystemExit("请用独立环境中的 Python 3.11 运行，详见 README.md。")


def solar_lunar(day):
    import calendar_snapshot as sxtwl

    x = sxtwl.fromSolar(day.year, day.month, day.day)
    return [x.getLunarYear(), x.getLunarMonth(), x.getLunarDay(), x.isLunarLeap()]


def compare(a, b):
    if a.keys() != b.keys():
        raise ValueError("字段集合不完整")
    return [
        dict(field=k, local=x, external=b[k], status="match" if x == b[k] else "diff")
        for k, x in a.items()
    ]


def versions():
    from importlib.metadata import version

    from lunar_python import __version__ as lunar_version

    ids = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [*ROOT.glob("*.py"), *ROOT.glob("vendor/*/*.py")]
    }
    packages = {k: version(k) for k in ("iztro-py", "ephem", "tzdata")}
    return {
        "tools": TOOL_VERSION, "distribution": "portable", "sxtwl": "2.0.7 frozen reference tables",
        "python": sys.version.split()[0],
        **packages,
        "lunar-python": lunar_version,
        "sha256": ids,
    }


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def error(self, message):
        raise ValueError(message)

    def parse_args(self, args=None, namespace=None):
        tokens = sys.argv[1:] if args is None else args
        seen = set()
        for t in tokens:
            if t == "--":
                break
            if t.startswith("--"):
                option = t.split("=", 1)[0]
                if option in seen and option != "--on":
                    raise ValueError("同一选项不能重复覆盖，请分组核对。")
                seen.add(option)
        return super().parse_args(tokens, namespace)


def safe_argv():
    """Optional UTF-8 JSON string array on stdin instead of process arguments."""
    if sys.argv[1:] != ["--stdin"]:
        return None
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("标准输入过长")
    args = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(args, list) or not all(isinstance(s, str) for s in args):
        raise ValueError("标准输入应为 UTF-8 JSON 字符串数组")
    if any(v in ("--help", "-h", "--stdin") or v.split("=")[0] == "--html" for v in args):
        raise ValueError("标准输入模式只允许计算，不接受文件输出或递归参数")
    return args


def parse(ziwei, calendar_only):
    p = Parser(
        description="离线核盘。默认固定 UTC+8，传 --zone 查询历史时区，传 --longitude 使用真太阳时。"
    )
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--date", help="公历 YYYY-MM-DD")
    group.add_argument("--lunar", help="农历 YYYY-MM-DD，闰月必须另加 --leap")
    if calendar_only:
        group.add_argument("--terms", type=int, metavar="YEAR", help="按固定东八区核全年二十四节气")
    p.add_argument("--leap", action="store_true")
    p.add_argument("--time", help="当地钟表 HH:MM 或 HH:MM:SS。省略表示未知。")
    if not calendar_only:
        p.add_argument("--sex", required=ziwei, choices=["男", "女"])
    p.add_argument("--zone", help="Asia/Shanghai 等 IANA 时区或 UTC+08:00")
    p.add_argument("--place-id", help="由 find_place.py 查询并确认的 GeoNames 城市 ID")
    p.add_argument("--fold", type=int, choices=[0, 1], help="回拨重复时间的第一次 0 或第二次 1")
    p.add_argument("--longitude", type=float, help="东经为正，西经为负")
    p.add_argument(
        "--uncertainty-minutes", type=int, default=0, help="时间记录的额外正负误差，0–120 分钟"
    )
    if not calendar_only:
        p.add_argument("--html", type=Path)
    if ziwei:
        p.add_argument(
            "--on", action="append", metavar="YYYY-MM-DD", help="指定公历参照日核流年及大限，可重复"
        )
        p.add_argument("--ziwei-rule", choices=["strict", "iztro"], default="strict")
    return p.parse_args(safe_argv())


def parse_day(arg):
    raw = arg.date or arg.lunar
    if not raw or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
        raise ValueError("日期格式为 YYYY-MM-DD")
    if arg.lunar:
        from calendar_review import from_lunar

        day = from_lunar(*map(int, raw.split("-")), leap=arg.leap)
    else:
        if arg.leap:
            raise ValueError("--leap 仅可配合 --lunar")
        day = dt.date.fromisoformat(raw)
    if not 1901 <= day.year <= 2099:
        raise ValueError("公历日期限 1901–2099")
    return day


def evaluate(arg, ziwei, calendar_only, place=None):
    from calendar_review import review
    from clock_basis import parse_zone
    from solar_year import augment
    from time_window import Window

    if calendar_only and arg.terms is not None:
        if (
            arg.zone != DEFAULT_ZONE
            or arg.time is not None
            or arg.place_id is not None
            or arg.longitude is not None
            or arg.fold is not None
            or arg.leap
            or arg.uncertainty_minutes
        ):
            raise ValueError("全年节气表使用固定东八区，不叠加个人钟点、闰月或位置。")
        from solar_year import year_table

        return year_table(arg.terms)
    parse_zone(arg.zone)
    if arg.longitude is not None and not -180 <= arg.longitude <= 180:
        raise ValueError("经度必须是 -180 到 180 度之间的有限数。")
    day = parse_day(arg)
    if not 0 <= arg.uncertainty_minutes <= 120:
        raise ValueError("时间误差须在 0–120 分钟内")
    if arg.time is None:
        if arg.fold is not None or arg.uncertainty_minutes:
            raise ValueError("没有钟点，不能指定折叠时段或时间误差")
        if calendar_only:
            from boundaries import civil_spans
            from check_calendar import calendar_check

            civil_spans(day, arg.zone)
            data = calendar_check(day)
            augment(data, day, day)
            return data
        if ziwei:
            result = dict(status="not_comparable", reason="缺时辰，无法定位紫微宫位。")
        else:
            from bazi_lib import unknown
            from check_pillars import attach

            result = attach(unknown(day, arg.zone, arg.longitude))
        result["recorded_calendar"] = review(day)
        result["civil_date"] = day.isoformat()
        result.setdefault("warnings", []).extend(result["recorded_calendar"]["warnings"])
        if arg.html:
            result["html_skipped"] = True
        if not ziwei:
            augment(result, day, day, only_jie=True)
        return result
    if not re.fullmatch(r"[0-9]{2}:[0-9]{2}(:[0-9]{2})?", arg.time):
        raise ValueError("时间须为 HH:MM 或 HH:MM:SS")
    wall = dt.datetime.combine(day, dt.time.fromisoformat(arg.time))
    window = Window(wall, arg.zone, arg.longitude, arg.fold, len(arg.time) == 5, arg.uncertainty_minutes)
    if calendar_only:
        from check_calendar import calendar_check

        result = calendar_check(day, window)
    elif ziwei:
        from check_ziwei import calculate

        result = calculate(window, arg.sex, arg.ziwei_rule)
        if arg.on:
            from ziwei_year import inspect

            inspect(result, window, arg.sex, arg.on)
    elif not arg.sex:
        from check_bazi import without_luck

        result = without_luck(window)
    else:
        from check_bazi import calculate

        result = calculate(window, arg.sex)
    result["clock"] = window.info
    if place:
        window.warnings.append(place["precision"])
    if day != window.chart.date():
        result["recorded_calendar"] = review(day)
        window.warnings.append("记录日与排盘日不同，保留两份农历结果。")
        civil = result["recorded_calendar"]
        if arg.lunar and (civil["status"] != "match" or civil["fixed_utc8"] != civil["external"]):
            result["status"] = "difference" if ziwei else "diff"
    result["warnings"] = list(dict.fromkeys(window.warnings + result.get("warnings", [])))
    if not ziwei:
        augment(result, window.lo.date(), window.hi.date(), only_jie=not calendar_only)
    if not calendar_only and arg.html:
        if ziwei and result["status"] == "match":
            from zw_html import render

            render(result, arg.html)
            result["html"] = str(arg.html.resolve())
        elif not ziwei and result["status"] == "pass" and len(result["pillar_reviews"]) == 1:
            from report_html import bazi

            bazi(result["pillar_reviews"][0], arg.html, result)
            result["html"] = str(arg.html.resolve())
        else:
            result["html_skipped"] = True
    return result


def run(ziwei=False, calendar_only=False):
    bootstrap()
    sys.stdout.reconfigure(encoding="utf-8")
    out = {}
    try:
        arg = parse(ziwei, calendar_only)
        from find_place import resolve_place

        place = resolve_place(arg)
        if arg.zone is None:
            arg.zone = DEFAULT_ZONE
        out["versions"] = versions()
        out["input"] = {k: v for k, v in vars(arg).items() if k != "html"}
        result = evaluate(arg, ziwei, calendar_only, place)
        if place:
            result["place"] = place
            if place["precision"] not in result.setdefault("warnings", []):
                result["warnings"].append(place["precision"])
        out.update(result)
        text = json.dumps(out, ensure_ascii=False, allow_nan=False)
    except Exception as e:
        out = {"status": "error", "reason": f"{type(e).__name__}: {e}"}
        text = json.dumps(out, ensure_ascii=False)
    print(text)
    return CODES[out["status"]]
