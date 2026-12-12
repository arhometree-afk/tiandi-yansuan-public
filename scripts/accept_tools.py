"""Offline, end-to-end synthetic tests of the public entry points."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from common import CODES, PY, ROOT, bootstrap, versions


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", required=True, type=Path)
    out = parser.parse_args().out_dir.resolve()
    if out.is_relative_to(ROOT.parent):
        parser.error("验收资料应保存在技能安装目录外。")
    out.mkdir(exist_ok=False)
    records = []

    def save(name, body):
        (out / name).write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf8")

    def test(name, tool, stamp, expected, extra="", verify=None, sex="男", html=None):
        args = [str(PY), "-B", "-X", "utf8", str(ROOT / f"check_{tool}.py")]
        if tool == "pillars":
            args += ["--pillars", *stamp.split()]
        else:
            date, *clock = stamp.split()
            args += ["--lunar" if date.startswith("L") else "--date", date.lstrip("L")]
            if clock:
                args += ["--time", clock[0]]
            if tool != "calendar":
                args += ["--sex", sex]
        args += extra.split()
        if html:
            args += ["--html", str(html)]
        p = subprocess.run(args, check=False, capture_output=True, timeout=40)
        try:
            doc = json.loads(p.stdout)
            values = {r["field"]: r["local"] for r in doc.get("fields", [])}
            ok = (
                doc["status"] == expected
                and p.returncode == CODES[expected]
                and (verify is None or verify(doc, values))
            )
        except Exception as e:
            ok = False
            doc = {
                "exception": str(e),
                "stdout": p.stdout.decode("utf8", "replace"),
                "stderr": p.stderr.decode("utf8", "replace"),
            }
        key = f"{len(records) + 1:02}_{tool}"
        save(key + ".json", doc)
        records.append((name, tool, stamp, expected, doc.get("status", "异常"), bool(ok), key))

    save("versions.json", versions())
    iz = "--ziwei-rule iztro"
    ny = "--zone America/New_York"
    east = "--zone Asia/Shanghai"

    def warning(d, part):
        return any(part in w for w in d.get("warnings", []))

    def years(d):
        return {r["pillars"][0] for r in d["candidates"]}

    test(
        "四柱及起运日",
        "bazi",
        "1990-03-15 10:20",
        "pass",
        verify=lambda d, v: [v[k] for k in ["year", "month", "day", "hour", "start_date"]]
        == ["庚午", "己卯", "己卯", "己巳", "1997-03-11"]
        and len(v) == 16,
    )
    test("立春前", "bazi", "2024-02-04 16:19", "pass", verify=lambda d, v: v["year"] == "癸卯")
    test("旧算法交节分钟", "bazi", "2024-02-04 16:20", "pass", verify=lambda d, v: warning(d, "旧简算"))
    test(
        "旧简算分歧保留",
        "bazi",
        "2024-02-04 16:23",
        "pass",
        verify=lambda d, v: v["month"] == "乙丑" and d["legacy"]["values"]["month"] == "丙寅",
    )
    test(
        "立春跨分钟",
        "bazi",
        "2024-02-04 16:26",
        "boundary",
        verify=lambda d, v: years(d) == {"癸卯", "甲辰"},
    )
    test(
        "立春两算法之间",
        "bazi",
        "2024-02-04 16:26:54",
        "boundary",
        verify=lambda d, v: years(d) == {"癸卯", "甲辰"},
    )
    test("立春后", "bazi", "2024-02-04 16:27", "pass", verify=lambda d, v: v["year"] == "甲辰")
    test(
        "惊蛰争议分钟",
        "bazi",
        "2024-03-05 10:22",
        "boundary",
        verify=lambda d, v: len(d["candidates"]) == 2,
    )
    test("惊蛰后", "bazi", "2024-03-05 10:23", "pass", verify=lambda d, v: v["month"] == "丁卯")
    test(
        "时辰前",
        "bazi",
        "2024-02-09 00:59",
        "boundary",
        verify=lambda d, v: warning(d, "时辰边界")
        and v["hour"] == "壬子"
        and len(d["candidates"][0]["start_dates"]) == 2,
    )
    test(
        "时辰正点",
        "bazi",
        "2024-02-09 01:00",
        "pass",
        verify=lambda d, v: warning(d, "时辰边界") and v["hour"] == "癸丑",
    )
    test("边界后五分钟", "bazi", "2024-02-09 01:05", "pass", verify=lambda d, v: warning(d, "时辰边界"))
    test(
        "记录误差跨时辰",
        "bazi",
        "2024-02-09 01:02",
        "boundary",
        "--uncertainty-minutes 3",
        lambda d, v: len(d["candidates"]) == 2,
    )
    test("亥时末", "bazi", "2024-02-09 22:59", "pass", verify=lambda d, v: v["day"] == "癸卯")
    test(
        "晚子换日",
        "bazi",
        "2024-02-09 23:00",
        "pass",
        verify=lambda d, v: v["day"] == "甲辰" and v["lunar"][1:3] == [12, 30],
    )
    test(
        "早子",
        "bazi",
        "2024-02-10 00:00",
        "pass",
        verify=lambda d, v: v["day"] == "甲辰" and v["lunar"] == [2024, 1, 1, False],
    )
    test(
        "旧法闰标分歧",
        "bazi",
        "1998-08-08 14:02",
        "pass",
        verify=lambda d, v: d["calendar"]["original"] != v["lunar"],
    )
    test(
        "旧法起运差一月",
        "bazi",
        "2035-03-13 17:17",
        "pass",
        verify=lambda d, v: v["start_months"] == 30 and d["legacy"]["values"]["start_months"] == 31,
    )
    test(
        "缺时仍区分立春前后",
        "bazi",
        "2024-02-04",
        "partial",
        verify=lambda d, v: len(d["six_candidates"]["year"]) == 2
        and len({r["branch_candidate"] for r in d["segments"]}) == 12
        and not v,
    )
    test(
        "西部真太阳时分开判节",
        "bazi",
        "2024-02-04 16:28",
        "pass",
        east + " --longitude 87.6",
        lambda d, v: v["year"] == "甲辰"
        and v["hour"] == "己未"
        and d["clock"]["chart"].startswith("2024-02-04T14:04:35"),
    )
    test(
        "夏令时只扣一次",
        "calendar",
        "1990-07-01 12:00",
        "pass",
        east + " --longitude 116.4",
        lambda d, v: d["clock"]["dst_seconds"] == 3600 and "10:41:53" in d["clock"]["chart"],
    )
    test(
        "跨自然日",
        "calendar",
        "2024-02-10 00:10",
        "pass",
        east + " --longitude 87.6",
        lambda d, v: d["calendar"]["local"][2] == 30 and d["recorded_calendar"]["local"][2] == 1,
    )
    test(
        "夏令时缺失时刻",
        "calendar",
        "2024-03-10 02:30",
        "error",
        ny,
        lambda d, v: "不存在" in d["reason"],
    )
    test("回拨未选顺序", "bazi", "2024-11-03 01:30", "error", ny, lambda d, v: "fold" in d["reason"])
    test(
        "回拨第一次",
        "bazi",
        "2024-11-03 01:30",
        "pass",
        ny + " --fold 0",
        lambda d, v: v["hour"] == "戊子",
    )
    test(
        "回拨第二次",
        "bazi",
        "2024-11-03 01:30",
        "pass",
        ny + " --fold 1",
        lambda d, v: v["hour"] == "己丑",
    )
    test(
        "误差范围触及回拨",
        "bazi",
        "2024-11-03 02:01",
        "error",
        ny + " --uncertainty-minutes 3",
        lambda d, v: "误差" in d["reason"],
    )
    test(
        "真太阳时分内跨时辰",
        "bazi",
        "2024-07-01 12:00",
        "boundary",
        ny + " --longitude -74",
        lambda d, v: len(d["candidates"]) == 2,
    )
    test(
        "历史归日",
        "calendar",
        "1916-02-03",
        "diff",
        verify=lambda d, v: d["calendar"]["fixed_utc8"] != d["calendar"]["local"],
    )
    test(
        "历史农历缺时保留分歧",
        "bazi",
        "L1914-10-01",
        "partial",
        verify=lambda d, v: warning(d, "地方平时") and d["civil_date"] == "1914-11-17",
    )
    test(
        "时辰后六分钟无额外提醒",
        "bazi",
        "2024-02-09 01:06",
        "pass",
        verify=lambda d, v: not warning(d, "时辰边界"),
    )
    test(
        "缺时且当地整日跳过",
        "bazi",
        "2011-12-30",
        "error",
        "--zone Pacific/Apia",
        lambda d, v: "自然日" in d["reason"],
    )
    test(
        "闰十一月",
        "calendar",
        "2033-12-22",
        "pass",
        verify=lambda d, v: d["calendar"]["local"] == [2033, 11, 1, True],
    )
    test(
        "闰月反查",
        "calendar",
        "L2023-02-01",
        "pass",
        "--leap",
        lambda d, v: d["civil_date"] == "2023-03-22",
    )
    test("不存在的闰月", "calendar", "L2024-02-01", "error", "--leap")
    test("农历大小月", "calendar", "L2023-02-30", "error", "--leap")
    test("非法公历日", "calendar", "2023-02-29", "error")
    test("超范围经度", "calendar", "2024-01-01 12:00", "error", "--longitude 181")
    test(
        "第三套历法有差",
        "calendar",
        "2057-09-28",
        "diff",
        verify=lambda d, v: d["calendar"]["third"] != d["calendar"]["local"],
    )
    test("不对争议农历自动反查", "calendar", "L2057-09-01", "error")
    blocked = out / "禁止输出.html"
    test("分歧禁止出图", "ziwei", "2057-09-28 11:40", "difference", html=blocked)
    test("缺时禁止出图", "ziwei", "1990-03-15", "not_comparable", html=blocked)
    test(
        "记录不定禁止出图",
        "ziwei",
        "2024-07-01 12:00",
        "boundary",
        ny + " --longitude -74",
        html=blocked,
    )
    test("闰月默认保守", "ziwei", "2023-03-22 10:00", "not_comparable", html=blocked)
    test("晚子默认保守", "ziwei", "2024-02-09 23:00", "not_comparable", html=blocked)
    test("区间上限", "ziwei", "2099-12-31 23:00", "not_comparable", iz, html=blocked)
    test("闰月十五", "ziwei", "2023-04-05 00:00", "match", iz, lambda d, v: d["placement"]["month"] == 2)
    test(
        "闰月十六",
        "ziwei",
        "L2023-02-16 00:00",
        "match",
        iz + " --leap",
        lambda d, v: d["placement"]["month"] == 3,
    )
    test("闰月晚子", "ziwei", "2023-04-06 23:00", "match", iz, lambda d, v: d["placement"]["month"] == 2)
    test(
        "晚子跨年",
        "ziwei",
        "2024-02-09 23:00",
        "match",
        iz,
        lambda d, v: v["命宫"] == "丑" and v["化禄"][0] == "破军",
    )
    test(
        "正月初一早子",
        "ziwei",
        "2024-02-10 00:00",
        "match",
        iz,
        lambda d, v: v["命宫"] == "寅" and v["化禄"][0] == "廉贞",
    )
    page = out / "十二宫示例.html"
    test(
        "紫微十二宫",
        "ziwei",
        "1992-07-21 16:30",
        "match",
        verify=lambda d, v: v["命宫"] == "亥"
        and v["身宫"] == "卯"
        and v["化禄"] == ["天梁", "子"]
        and page.is_file(),
        sex="女",
        html=page,
    )
    before = page.read_bytes() if page.is_file() else None
    test(
        "禁止覆盖",
        "ziwei",
        "1992-07-21 16:30",
        "error",
        verify=lambda d, v: "FileExistsError" in d["reason"] and page.read_bytes() == before,
        sex="女",
        html=page,
    )

    def relations(d):
        return [(r["kind"], r["members"]) for r in d["relations"]["relations"]]

    def demo(d, v):
        a = d["stars"]
        evidence = d["strength"]["evidence"]
        return (
            [p["ten_god"] for p in a["pillars"]] == ["伤官", "比肩", "日主", "比肩"]
            and not a["branch_checks"]["巳"]["same_order"]
            and evidence["比劫"]["visible"] == ["月干己", "时干己"]
            and evidence["印"]["hidden"] == ["年支午藏丁", "时支巳藏丙"]
            and d["strength"]["month"]["ten_god"] == "七杀"
            and d["strength"]["status"] == "evidence_only"
        )

    test("主文示例藏干分歧", "pillars", "庚午 己卯 己卯 己巳", "match", verify=demo)
    test(
        "六字不补时柱",
        "pillars",
        "庚午 己卯 己卯",
        "match",
        verify=lambda d, v: not d["complete"] and len(d["stars"]["pillars"]) == 3,
    )
    test(
        "不合法干支", "pillars", "甲丑 丙寅 乙丑", "error", verify=lambda d, v: "六十甲子" in d["reason"]
    )
    test("五虎遁拒错", "pillars", "甲子 戊寅 甲辰", "error", verify=lambda d, v: "五虎遁" in d["reason"])
    test(
        "五鼠遁拒错",
        "pillars",
        "甲子 丙寅 甲辰 丙子",
        "error",
        verify=lambda d, v: "五鼠遁" in d["reason"],
    )
    test(
        "合破冲刑并见",
        "pillars",
        "甲寅 壬申 丁巳",
        "match",
        verify=lambda d, v: {("六合", "巳申"), ("六破", "巳申"), ("三刑", "寅巳申"), ("六冲", "寅申")}
        <= set(relations(d)),
    )
    test(
        "三合不重复记半合",
        "pillars",
        "甲申 丙子 甲辰",
        "match",
        verify=lambda d, v: ("三合", "申子辰") in relations(d)
        and not any(k in ("拱", "半合") for k, _ in relations(d)),
    )
    test(
        "缺中神列拱",
        "pillars",
        "甲申 戊辰 甲辰",
        "match",
        verify=lambda d, v: ("拱", "申辰") in relations(d) and ("自刑", "辰辰") in relations(d),
    )
    test(
        "同支多现只列一冲",
        "pillars",
        "甲子 庚午 甲午 庚午",
        "match",
        verify=lambda d, v: relations(d).count(("六冲", "子午")) == 1
        and ("自刑", "午午") in relations(d),
    )
    test(
        "相隔直角不一概为破",
        "pillars",
        "甲子 丁卯 戊辰",
        "match",
        verify=lambda d, v: ("相刑", "子卯") in relations(d) and ("六破", "子卯") not in relations(d),
    )
    test(
        "季末观察分列",
        "pillars",
        "甲申 戊辰 乙丑",
        "match",
        verify=lambda d, v: d["strength"]["month"]["season_state"] == "旺"
        and d["strength"]["month"]["month_main_state"] == "囚",
    )
    test(
        "四柱跨界分开核",
        "bazi",
        "2024-02-04 16:26",
        "boundary",
        verify=lambda d, v: {tuple(x["pillars"]) for x in d["pillar_reviews"]}
        == {tuple(x["pillars"]) for x in d["candidates"]}
        and len(d["pillar_reviews"]) == 2,
    )
    test(
        "六字按真实组合分组",
        "bazi",
        "2024-02-04",
        "partial",
        verify=lambda d, v: all(not x["complete"] for x in d["pillar_reviews"])
        and {tuple(x["pillars"]) for x in d["pillar_reviews"]}
        == {tuple(x[key]) for x in d["segments"] for key in ("local", "external")},
    )
    full = out / "杂曜完整核对示例.html"

    def check_extra(d, v):
        a = d["star_audit"]
        return (
            (a["major_count"], a["minor_count"], a["misc_count"]) == (14, 14, 38)
            and not a["issues"]
            and len(v) == 57
            and set(a["truncated_by_vendor"]) == {"天刑", "天使"}
            and v["杂曜/天使"] == v["杂曜/天刑"] == "酉"
            and all(x in full.read_text("utf8") for x in ("天刑", "天使"))
        )

    test("原摘要截断的两颗杂曜", "ziwei", "1984-03-01 00:00", "match", verify=check_extra, html=full)

    def probe(name, entry, args, status, check=None, stdin=None):
        argv = args.split() if isinstance(args, str) else args
        command = [str(PY), "-B", "-X", "utf8", str(ROOT / (entry + ".py")), *argv]
        data = None if stdin is None else json.dumps(stdin, ensure_ascii=False).encode("utf8")
        proc = subprocess.run(command, check=False, capture_output=True, input=data, timeout=60)
        try:
            doc = json.loads(proc.stdout)
            code = {"candidate": 0, "checked": 0, "ambiguous": 2, "not_found": 2, **CODES}[status]
            ok = doc["status"] == status and proc.returncode == code and (not check or check(doc))
        except Exception as e:
            doc = {"exception": str(e), "stdout": proc.stdout.decode("utf8", "replace")}
            ok = False
        key = f"{len(records) + 1:02}_{entry}"
        save(key + ".json", doc)
        display = " ".join(Path(v).name if Path(v).is_absolute() else v for v in argv)
        records.append((name, entry, display, status, doc.get("status", "异常"), bool(ok), key))

    probe(
        "庚干天乙不合并",
        "check_pillars",
        "--pillars 庚午 己卯 己卯 己巳",
        "match",
        lambda d: {
            x["targets"]
            for x in d["auxiliary"]["lookups"]
            if x["name"] == "天乙" and x["origin"] == "年干庚"
        }
        == {"丑未", "寅午"},
    )
    probe(
        "巳月次序改变取格起点",
        "check_pillars",
        "--pillars 乙巳 辛巳 甲辰 戊辰",
        "match",
        lambda d: d["interpretation"]["pattern"]["order_changes_candidate"]
        and d["interpretation"]["pattern"]["starting_point"] is None,
    )
    probe(
        "六字不确定喜用",
        "check_pillars",
        "--pillars 甲寅 壬申 丁巳",
        "match",
        lambda d: d["interpretation"]["status"] == "conditional" and not d["complete"],
    )
    probe(
        "节后分日有异",
        "check_bazi",
        "--date 2024-02-10 --time 00:00 --sex 男",
        "pass",
        lambda d: d["month_division"]["status"] == "variant",
    )
    probe(
        "八步大运日期",
        "check_bazi",
        "--date 1990-03-15 --time 10:20 --sex 男",
        "pass",
        lambda d: d["candidates"][0]["luck_periods"][3]
        == {"pillar": "癸未", "ranges": [["2027-03-11", "2037-03-11"]]},
    )
    probe(
        "未给时辰仍显示交节秒差",
        "check_bazi",
        "--date 2024-02-04 --sex 男",
        "partial",
        lambda d: any(t["methods_differ"] for t in d["segments"]),
    )
    probe(
        "匿名双盘",
        "check_pair",
        "--a 甲子 丙寅 丙戌 戊子 --b 庚午 己卯 己卯 己巳",
        "pass",
        lambda d: len(d["pairs"]) == 1 and len(d["pairs"][0]["aligned"]) == 4,
    )
    probe(
        "三盘缺时只比同层",
        "check_pair",
        "--a 甲子 丙寅 丙戌 --b 庚午 己卯 己卯 己巳 --c 乙巳 辛巳 甲辰",
        "partial",
        lambda d: len(d["pairs"]) == 3 and all(len(p["aligned"]) == 3 for p in d["pairs"]),
    )
    probe(
        "年表分立春与正月",
        "check_period",
        "--years 2024 2025 --natal 庚午 己卯 己卯",
        "pass",
        lambda d: d["years"][0]["ziwei_lunar_year"]["first_day"] == "2024-02-10"
        and d["years"][0]["bazi_year"] == "甲辰",
    )
    probe(
        "十二节月",
        "check_period",
        "--months 2024",
        "pass",
        lambda d: [m["month_pillar"] for m in d["years"][0]["months"]]
        == "丙寅 丁卯 戊辰 己巳 庚午 辛未 壬申 癸酉 甲戌 乙亥 丙子 丁丑".split(),
    )
    probe(
        "日课跨回拨",
        "check_period",
        "--date 2024-11-03 --zone America/New_York --as-of 2024-11-03T01:20:00-05:00",
        "pass",
        lambda d: d["days"][0]["duration_seconds"] == 90000
        and sum(x["state"] == "当前" for x in d["days"][0]["segments"]) == 1,
    )
    probe(
        "日课跨跳时",
        "check_period",
        "--date 2024-03-10 --zone America/New_York",
        "pass",
        lambda d: d["days"][0]["duration_seconds"] == 82800,
    )
    probe(
        "事件输入无需性别",
        "check_period",
        "--date 2024-02-04 --time 16:26",
        "boundary",
        lambda d: len(d["candidates"]) == 2,
    )
    probe(
        "多天分列",
        "check_period",
        "--date 2024-02-08 --through 2024-02-11",
        "pass",
        lambda d: len(d["days"]) == 4,
    )
    probe(
        "地名明确",
        "find_place",
        "--name 北京 --country CN",
        "candidate",
        lambda d: d["candidates"][0]["id"] == "1816670",
    )
    probe(
        "重名不自动选",
        "find_place",
        "--name 长沙 --country CN",
        "ambiguous",
        lambda d: len(d["candidates"]) >= 2,
    )
    probe(
        "地名与夏令时",
        "check_calendar",
        "--date 1990-07-01 --time 12:00 --place-id 1816670",
        "pass",
        lambda d: d["clock"]["dst_seconds"] == 3600,
    )
    probe(
        "新疆时制须确认", "check_calendar", "--date 2024-02-04 --time 16:28 --place-id 1529102", "error"
    )
    probe(
        "标准输入不传地址",
        "check_calendar",
        "--stdin",
        "pass",
        lambda d: d["civil_date"] == "2023-03-22",
        ["--lunar", "2023-02-01", "--leap"],
    )
    probe("禁用输入内文件输出", "check_ziwei", "--stdin", "error", stdin=["--html", "blocked.html"])
    item = {
        "key": "T1",
        "start": "2025-03-01T00:00Z",
        "until": "2025-04-01T00:00Z",
        "predict": True,
        "yes": "收到合成记录",
        "no": "记录覆盖完整窗口且未收到",
        "event": "模拟信件",
        "source": "模拟材料",
        "knowledge": "unseen",
    }
    card = {
        "schema": "tiandi-card/1",
        "id": "TEST",
        "version": 1,
        "subject": "S1",
        "question": "测试信件是否送达",
        "locked_at": "2025-01-01T00:00Z",
        "kind": "future",
        "basis": "模拟字段",
        "input_scope": "合成测试",
        "interpretation": "仅测格式",
        "items": [item],
        "example": True,
    }
    probe(
        "示例卡禁计分",
        "check_record",
        "first",
        "checked",
        lambda d: d["eligibility"]["T1"] == "示例",
        card,
    )
    import check_record

    b = {
        "id": "TEST",
        "version": 1,
        "card_sha256": check_record.inspect_a(card)["sha256"],
        "reviewed_at": "2025-04-02T00:00Z",
        "observations": [],
        "original_available": True,
    }
    probe(
        "示例回填",
        "check_record",
        "review",
        "checked",
        lambda d: d["overall"] == "不计分",
        {"card": card, "review": b},
    )
    probe(
        "禁止错版回填",
        "check_record",
        "review",
        "error",
        stdin={"card": card, "review": dict(b, version=2)},
    )
    claim = {
        "system": "bazi",
        "target": "T1",
        "subject": "S1",
        "start": item["start"],
        "until": item["until"],
        "basis": "模拟",
        "sources": ["shared"],
        "direction": True,
    }
    probe(
        "同源降级",
        "check_record",
        "align",
        "checked",
        lambda d: d["grade"] == "B",
        [claim, dict(claim, system="ziwei")],
    )
    probe(
        "异向留冲突",
        "check_record",
        "align",
        "checked",
        lambda d: d["grade"] == "C",
        [claim, dict(claim, system="ziwei", direction=False)],
    )
    compact = out / "三柱结构示例.html"
    four = out / "八字结构示例.html"
    yearly = out / "紫微流年示例.html"
    probe(
        "三柱导出不补时",
        "check_pillars",
        ["--pillars", "甲寅", "壬申", "丁巳", "--html", str(compact)],
        "match",
        lambda d: not d["complete"] and "三柱结构核对表" in compact.read_text("utf8"),
    )
    probe(
        "真太阳时结构表",
        "check_bazi",
        [
            "--date",
            "1990-03-15",
            "--time",
            "10:20",
            "--place-id",
            "1808926",
            "--sex",
            "男",
            "--html",
            str(four),
        ],
        "pass",
        lambda d: "当地真太阳时" in four.read_text("utf8") and "城市代表点" in four.read_text("utf8"),
    )
    probe(
        "性别未给不假设大运",
        "check_bazi",
        "--date 2024-02-04 --time 16:28",
        "pass",
        lambda d: "qiyun" not in d
        and "forward" not in d["candidates"][0]
        and d["pillar_check"] == "match",
    )
    probe(
        "无时无性别查六字", "check_bazi", "--date 2024-02-04", "partial", lambda d: not d["input"]["sex"]
    )
    probe(
        "有争议时不出唯一八字表",
        "check_bazi",
        ["--date", "2024-02-04", "--time", "16:26", "--html", str(blocked)],
        "boundary",
        lambda d: d["html_skipped"],
    )
    birth = ["--date", "1992-07-21", "--time", "16:30", "--sex", "女"]
    probe(
        "正月初一换虚岁",
        "check_ziwei",
        birth + ["--on", "2024-02-09", "--on", "2024-02-10", "--html", str(yearly)],
        "match",
        lambda d: [v["local"]["nominal_age"] for v in d["year_probes"]] == [32, 33]
        and [v["local"]["year"]["branch"] for v in d["year_probes"]] == ["卯", "辰"]
        and "流年与大限" in yearly.read_text("utf8"),
    )
    probe(
        "首限前不配大限",
        "check_ziwei",
        birth + ["--on", "1992-09-01"],
        "match",
        lambda d: "decade" not in d["year_probes"][0]["local"],
    )
    probe("早于出生日拒绝", "check_ziwei", birth + ["--on", "1992-07-20"], "error")
    probe(
        "参考日历法有分歧",
        "check_ziwei",
        birth + ["--on", "2057-10-01", "--html", str(blocked)],
        "difference",
        lambda d: d["html_skipped"],
    )
    probe(
        "全年二十四节气",
        "check_calendar",
        "--terms 2024",
        "pass",
        lambda d: len(d["solar_terms"]) == 24
        and sum(x["changes_bazi_month"] for x in d["solar_terms"]) == 12,
    )
    probe(
        "保留历史节气分歧",
        "check_calendar",
        "--terms 1917",
        "diff",
        lambda d: d["solar_terms"][-2]["hko_date_if_flagged"] == "1917-12-07",
    )
    probe(
        "两套冬至跨午夜",
        "check_calendar",
        "--terms 1951",
        "diff",
        lambda d: d["solar_terms"][-1]["date_status"] == "difference",
    )
    probe(
        "农历历史年表",
        "check_period",
        "--years 1916 1916",
        "diff",
        lambda d: d["years"][0]["ziwei_lunar_year"]["historical_difference"],
    )
    probe(
        "单步运不套多年", "check_period", "--years 2024 2035 --natal 庚午 己卯 己卯 --luck 壬午", "error"
    )
    probe(
        "使用已核运柱",
        "check_period",
        "--months 2025 --natal 庚午 己卯 己卯 --luck 壬午",
        "pass",
        lambda d: d["years"][0]["natal_contacts"]["luck_stem_only"][0]["化禄"] == "天梁",
    )
    probe("日程不能隐瞒跨节", "check_period", "--date 2024-02-04 --time 16:26:55", "boundary")
    probe("无效地名不匹配", "find_place", "--name 不存在的地名测试无一", "not_found")
    probe(
        "禁止同时用地名代表点和手工经度",
        "check_calendar",
        "--date 1990-07-01 --place-id 1816670 --longitude 123",
        "error",
    )
    probe("标准输入不能混入错字段", "check_record", "first", "error", stdin=dict(card, actual=True))
    probe(
        "不跨人互证",
        "check_record",
        "align",
        "checked",
        lambda d: d["grade"] is None,
        [claim, dict(claim, system="ziwei", subject="S2", sources=["other"])],
    )
    probe("不能重复覆盖时区", "check_calendar", "--date 2000-01-01 --zone UTC --zone UTC+08:00", "error")
    probe(
        "节气月序连续",
        "check_calendar",
        "--terms 2025",
        "pass",
        lambda d: [x["name"] for x in d["solar_terms"]][8:12] == ["立夏", "小满", "芒种", "夏至"],
    )
    probe(
        "缺时辰不查询紫微流年",
        "check_ziwei",
        "--date 1990-02-05 --sex 女 --on 2024-01-01",
        "not_comparable",
        lambda d: "year_probes" not in d,
    )
    probe(
        "狭窄观测窗时间格式错误",
        "check_record",
        "first",
        "error",
        stdin=dict(card, locked_at="2025-01-01"),
    )
    probe(
        "六字标准输入",
        "check_pillars",
        "--stdin",
        "match",
        lambda d: not d["complete"],
        ["--pillars", "甲子", "丙寅", "丙戌"],
    )
    probe(
        "候选时段不套大运",
        "check_bazi",
        "--date 2024-02-04 --time 16:26",
        "boundary",
        lambda d: len(d["pillar_reviews"]) == 2 and not d.get("qiyun"),
    )
    probe(
        "钟点不明无法分日",
        "check_bazi",
        "--date 1990-03-15",
        "partial",
        lambda d: not d.get("month_division"),
    )
    probe("合盘非法柱不静默修正", "check_pair", "--a 庚午 己卯 己卯 己巳 --b 甲子 戊寅 戊辰", "error")
    failed = [r[0] for r in records if not r[5]]
    if blocked.exists():
        failed.append("禁止出图时生成了文件")
    summary = [
        "# 天地演算离线验收报告",
        "",
        f"共 {len(records)} 次命令行测试。未满足预期的项目为 {failed or '无'}。",
        "测试使用合成资料。符合预期包括正确识别分歧、拒绝错误输入及阻止覆盖。",
        "",
        "|检查|入口|测试输入或模式|预期|实际|结果|",
        "|---|---|---|---|---|---|",
    ]
    for title, tool, stamp, expected, status, ok, key in records:
        summary.append(
            f"|[{title}]({key}.json)|{tool}|{stamp}|{expected}|{status}|{'通过' if ok else '失败'}|"
        )
    (out / "验收结果.md").write_text("\n".join(summary), encoding="utf8")
    print(summary[2])
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
