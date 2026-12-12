"""Read-only, local pre-registration, evidence alignment and adjudication.

Consumes one UTF-8 JSON document on stdin. No path traversal, uploads,
persistence, reminders, access to history, inference about unstated outcomes
or certification of when a user actually received an item.
"""

import json
import re
import sys
from datetime import UTC, datetime
from hashlib import sha256

from common import Parser, bootstrap

SCHEMA = "tiandi-card/1"


def _object(x, required, optional=()):
    if not isinstance(x, dict):
        raise ValueError("需要 JSON 对象")
    missing = set(required) - x.keys()
    if missing:
        raise ValueError("缺字段 " + ",".join(sorted(missing)))
    if x.keys() - (set(required) | set(optional)):
        raise ValueError("出现未定义的字段，请按模板分开首版、观测与结论。")


def _str(x, name):
    if not isinstance(x, str) or not x.strip() or x != x.strip():
        raise ValueError(name + " 需要非空、无首尾空格的字符串")
    return x


def _id(x):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", _str(x, "编号")):
        raise ValueError("请使用不含个人资料的简短字母数字编号")
    return x


def _version(x):
    if type(x) is not int or x < 1:
        raise ValueError("版本须为正整数")
    return x


def _bool(x, name):
    if type(x) is not bool:
        raise ValueError(name + " 必须是布尔值")
    return x


def timestamp(value):
    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})", _str(value, "时间戳")
    ):
        raise ValueError("时间须含日期、时刻和时区，例如 2026-12-12T13:10:00+08:00")
    if not value.endswith("Z") and (
        int(value[-2:]) >= 60
        or value.endswith("-00:00")
        or int(value[-5:-3]) * 60 + int(value[-2:]) > 840
    ):
        raise ValueError("时区偏移不明确或无效")
    return datetime.fromisoformat(value).astimezone(UTC)


def _window(x):
    lo, hi = timestamp(x["start"]), timestamp(x["until"])
    if hi <= lo:
        raise ValueError("时间窗必须前早后晚，含起点不含终点")
    return lo, hi


def _digest(x):
    raw = json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("utf8")).hexdigest()


def _seen(x):
    if x not in ("unseen", "known", "uncertain"):
        raise ValueError("knowledge 仅限 unseen / known / uncertain")
    return x


def inspect_a(card, now=None):
    now = now or datetime.now(UTC)
    _object(
        card,
        [
            "schema",
            "id",
            "version",
            "kind",
            "subject",
            "question",
            "locked_at",
            "input_scope",
            "basis",
            "interpretation",
            "items",
        ],
        ["previous_sha256", "example"],
    )
    if card["schema"] != SCHEMA or card["kind"] not in ("future", "blind"):
        raise ValueError("不支持的格式或任务类型")
    key = _id(card["id"])
    ver = _version(card["version"])
    for name in ("subject", "question", "input_scope", "basis", "interpretation"):
        _str(card[name], name)
    if ver > 1:
        if not re.fullmatch("[0-9a-f]{64}", _str(card.get("previous_sha256"), "旧卡指纹")):
            raise ValueError("新版本需关联旧卡 SHA-256")
    elif "previous_sha256" in card:
        raise ValueError("首版不应关联旧版本")
    locked = timestamp(card["locked_at"])
    if locked > now:
        raise ValueError("锁定时间在当前时刻之后")
    if not isinstance(card["items"], list) or not card["items"]:
        raise ValueError("首版至少包含一条已选方向的判断")
    example = _bool(card.get("example", False), "example")
    eligible = {}
    for item in card["items"]:
        _object(item, ["key", "start", "until", "event", "predict", "yes", "no", "source", "knowledge"])
        label = _id(item["key"])
        if label in eligible:
            raise ValueError("重复子项编号")
        _bool(item["predict"], "predict")
        for name in ("event", "yes", "no", "source"):
            _str(item[name], name)
        if item["yes"] == item["no"]:
            raise ValueError("发生与不发生的判据相同")
        lo, hi = _window(item)
        knowledge = _seen(item["knowledge"])
        if card["kind"] == "future" and lo < locked:
            raise ValueError("未来判断只能锁定之后的观察窗，已过时段须拆出")
        if card["kind"] == "blind" and hi > locked:
            raise ValueError("历史盲测的观察窗必须已结束")
        reason = (
            "示例"
            if example
            else "已知答案"
            if knowledge == "known"
            else "隔离不明"
            if knowledge == "uncertain"
            else None
        )
        eligible[label] = reason or "待核对事前原卡"
    return {
        "id": key,
        "version": ver,
        "sha256": _digest(card),
        "eligibility": eligible,
        "limits": "只检查格式和自报的时间顺序。指纹只用于内容比对，不证明事前交付、身份或盲测隔离。",
    }


def inspect_b(card, record, now=None):
    now = now or datetime.now(UTC)
    a = inspect_a(card, now)
    _object(
        record,
        ["id", "version", "card_sha256", "reviewed_at", "original_available", "observations"],
        ["exclusions"],
    )
    if (
        _id(record["id"]) != a["id"]
        or _version(record["version"]) != a["version"]
        or record["card_sha256"] != a["sha256"]
    ):
        raise ValueError("首版编号、版本或指纹不符。不能换卡计分")
    when = timestamp(record["reviewed_at"])
    locked = timestamp(card["locked_at"])
    if not locked <= when <= now:
        raise ValueError("回填早于首版或晚于当前时间")
    has_original = _bool(record["original_available"], "original_available")
    items = {v["key"]: v for v in card["items"]}
    exclude = record.get("exclusions", {})
    if not isinstance(exclude, dict) or set(exclude) - set(items):
        raise ValueError("排除项没有对应的事前子项")
    for reason in exclude.values():
        _str(reason, "排除理由")
    obs = {}
    if not isinstance(record["observations"], list):
        raise ValueError("observations 必须为列表")
    for row in record["observations"]:
        _object(
            row,
            ["key", "observed", "fact", "source"],
            ["occurred_at", "covered_from", "covered_until", "source_matches"],
        )
        k = _id(row["key"])
        if k not in items or k in obs:
            raise ValueError("不能新增或重复事前未定义的观测")
        lo, hi = _window(items[k])
        for field in ("fact", "source"):
            _str(row[field], field)
        measured = row["observed"]
        if measured is not None:
            _bool(measured, "observed")
        if "source_matches" in row:
            _bool(row["source_matches"], "source_matches")
        if "occurred_at" in row:
            point = timestamp(row["occurred_at"])
            if measured is not True or not lo <= point < hi or point > when:
                raise ValueError("事件未发生、超出观察窗或晚于回填时间")
        if "covered_from" in row:
            start = timestamp(row["covered_from"])
            if measured is not False or start > when:
                raise ValueError("否定证据的开始时间不成立")
        if "covered_until" in row:
            end = timestamp(row["covered_until"])
            if (
                measured is not False
                or end > when
                or ("covered_from" in row and end <= timestamp(row["covered_from"]))
            ):
                raise ValueError("否定证据的覆盖时段不成立")
        obs[k] = row
    decisions = []
    for k, item in items.items():
        lo, hi = _window(item)
        row = obs.get(k)
        reason = a["eligibility"][k]
        if not has_original:
            outcome, reason = "不计分", "无事前原卡"
        elif reason != "待核对事前原卡":
            outcome = "不计分"
        elif k in exclude:
            outcome, reason = "不计分", exclude[k]
        elif when < hi:
            outcome, reason = "未验", "时间窗尚未结束"
        elif not row or row["observed"] is None:
            outcome, reason = "未知", "到期后仍缺可裁决证据"
        elif row["source"] != item["source"] or row.get("source_matches", True) is not True:
            outcome, reason = "未知", "来源与原判据不符"
        elif row["observed"] and "occurred_at" not in row:
            outcome, reason = "未知", "未证明事件发生在原窗口内"
        elif not row["observed"] and (
            "covered_from" not in row
            or timestamp(row["covered_from"]) > lo
            or "covered_until" not in row
            or timestamp(row["covered_until"]) < hi
        ):
            outcome, reason = "未知", "未证明否定证据覆盖全部时段"
        else:
            outcome = "命中" if row["observed"] == item["predict"] else "未命中"
            reason = "按事前方向和自报观察值比较，证据内容需人工核实"
        decisions.append({"key": k, "status": outcome, "reason": reason})
    values = {x["status"] for x in decisions}
    if len(values) == 1:
        status = next(iter(values))
    elif values == {"命中", "未命中"}:
        status = "部分命中"
    elif "不计分" in values:
        status = "仅逐项列示"
    elif "未验" in values:
        status = "未验"
    else:
        status = "未知"
    return {
        "id": a["id"],
        "version": a["version"],
        "sha256": a["sha256"],
        "overall": status,
        "decisions": decisions,
        "limits": "不改写首版，不保存记录。不验证证据真伪，不对部分命中折分。",
    }


def align(claims):
    """Apply the host's grade table only to explicitly normalized statements."""
    if not isinstance(claims, list) or len(claims) != 2:
        raise ValueError("对账需要同题的两条声明，可用 null 表示某一方缺失")
    for c in claims:
        if c is None:
            continue
        _object(
            c,
            ["system", "target", "subject", "start", "until", "direction", "sources", "basis"],
            ["independent_case", "day_pillar"],
        )
        if c["system"] not in ("bazi", "ziwei"):
            raise ValueError("体系应为 bazi 或 ziwei")
        _str(c["target"], "target")
        _id(c["subject"])
        _str(c["basis"], "basis")
        _window(c)
        _bool(c["direction"], "direction")
        if "independent_case" in c:
            _bool(c["independent_case"], "independent_case")
        if not isinstance(c["sources"], list) or not c["sources"]:
            raise ValueError("须列明各自依据的来源标识")
        for source in c["sources"]:
            _id(source)
    a, b = claims
    overlap = []
    shared = []
    if a is None and b is None:
        grade, reason = None, "两方均缺，不能判断"
    elif a is None or b is None:
        grade, reason = "D", "仅有一方可用"
    else:
        lo1, hi1 = _window(a)
        lo2, hi2 = _window(b)
        lo, hi = max(lo1, lo2), min(hi1, hi2)
        if lo < hi:
            overlap = [lo.isoformat(), hi.isoformat()]
        shared = sorted(set(a["sources"]) & set(b["sources"]))
        if (
            a["target"] != b["target"]
            or not overlap
            or (a["system"] != b["system"] and a["subject"] != b["subject"])
        ):
            grade, reason = None, "对象事件不相同或时间不重叠"
        elif (lo1, hi1) != (lo2, hi2):
            grade, reason = None, "仅部分时间重叠，须另写共同窗口判断，不能直接改原判断"
        elif a["system"] == b["system"]:
            from lunar_python.util import LunarUtil

            two_days = (
                a["system"] == "bazi"
                and all(
                    x.get("independent_case") is True and x.get("day_pillar") in LunarUtil.JIA_ZI
                    for x in claims
                )
                and a["subject"] != b["subject"]
                and a["day_pillar"] != b["day_pillar"]
            )
            if not two_days:
                grade, reason = None, "同体系内部依据不能互证"
            elif a["direction"] != b["direction"]:
                grade, reason = "C", "两条可比方向冲突，保留分歧"
            elif shared:
                grade, reason = "B", "两人范围存在共享依据，不能重复计权"
            else:
                grade, reason = "A−", "不同日柱同向，独立性及落点仍需核实"
        elif a["direction"] != b["direction"]:
            grade, reason = "C", "可比方向冲突，不调和"
        elif shared:
            grade, reason = "B", "依据有重叠，不重复计权"
        else:
            grade, reason = "A", "跨体系同向，仍需复核是否存在未标明的共享依据"
    return {
        "grade": grade,
        "reason": reason,
        "intersection_utc": overlap,
        "shared_sources": shared,
        "limits": "按输入的同题、同窗、方向和来源标识做形式检查。不能据此声称事实独立、科学概率或盲验命中。",
    }


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("JSON 不能含重复字段")
        result[name] = value
    return result


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf8")
    try:
        p = Parser(description="只读 UTF-8 JSON 标准输入。首版格式、追加回验或交叉等级核对。")
        p.add_argument("mode", choices=("first", "review", "align"))
        mode = p.parse_args().mode
        raw = sys.stdin.buffer.read(1048577)
        if len(raw) > 1048576:
            raise ValueError("单份记录超过 1 MiB")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
        if mode == "first":
            answer = inspect_a(data)
        elif mode == "align":
            answer = align(data)
        else:
            _object(data, ["card", "review"])
            answer = inspect_b(data["card"], data["review"])
        print(json.dumps({"status": "checked", **answer}, ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({"status": "error", "reason": str(e)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
