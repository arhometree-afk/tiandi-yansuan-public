"""Offline city reference points. Select by stable GeoNames ID, not fuzzy rank."""

import gzip
import hashlib
import json
import sys
import unicodedata
from functools import lru_cache

from common import ROOT, Parser, bootstrap, safe_argv

SOURCE = "GeoNames · https://www.geonames.org/ · CC BY 4.0"
DATA = ROOT / "data"


@lru_cache(maxsize=1)
def records():
    meta = json.loads((DATA / "places-source.json").read_text("utf8"))
    payload = (DATA / "places.json.gz").read_bytes()
    if hashlib.sha256(payload).hexdigest() != meta["index_sha256"]:
        raise ValueError("位置索引指纹不符")
    rows = json.loads(gzip.decompress(payload))
    by_id = {r[0]: r for r in rows}
    if len(by_id) != meta["entries"] or len(rows) != len(by_id):
        raise ValueError("地名 ID 重复或数量不符")
    return by_id


def key(value):
    value = unicodedata.normalize("NFKD", value).casefold()
    return "".join(c for c in value if c.isalnum())


def public(row):
    return dict(
        zip(
            ("id", "name", "country", "region", "latitude", "longitude", "zone", "kind"),
            row[:8],
            strict=True,
        )
    )


def lookup(query, country=None, region=None):
    search = key(query)
    if not search:
        raise ValueError("请给出明确城市名称")
    rows = []
    for row in records().values():
        if not search in row[8]:
            continue
        if country and country.upper() != row[2]:
            continue
        if region and key(region) != key(row[3]):
            continue
        rows.append(public(row))
    rows.sort(key=lambda r: (r["country"], r["region"], r["name"], r["id"]))
    status = "candidate" if len(rows) == 1 else "ambiguous" if rows else "not_found"
    return {
        "status": status,
        "candidates": rows,
        "source": SOURCE,
        "scope": "城市代表点，不能当成出生地址。重名、街镇、历史地名或地方时须先确认。未命中可试拼音、通行英文名或直接用经度和时区。",
    }


def resolve_place(arg):
    """Resolve an explicitly selected index entry and never silently override longitude."""
    place_id = getattr(arg, "place_id", None)
    if place_id is None:
        return None
    if arg.longitude is not None:
        raise ValueError("已给精确经度时请省略 --place-id，并明确时区。")
    row = records().get(place_id)
    if not row:
        raise ValueError("找不到该地名 ID")
    ref = public(row)
    if not arg.zone and ref["country"] == "CN" and ref["zone"] != "Asia/Shanghai":
        raise ValueError(
            "该地点可能使用不同的钟表制度，先核实记录采用北京时间还是地方时间，再明确 --zone。"
        )
    if arg.zone == "":
        raise ValueError("时区不能留空")
    arg.zone = arg.zone or ref["zone"]
    arg.longitude = ref["longitude"]
    ref["source"] = SOURCE
    ref["used_zone"] = arg.zone
    ref["precision"] = "城市代表点，不能用来断定临界秒数。"
    return ref


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf8")
    try:
        p = Parser(description="查询离线城市经度和参考时区。只输入地名，不输入地址、姓名或生日。")
        p.add_argument("--name", required=True)
        p.add_argument("--country", help="两位国家或地区代码")
        p.add_argument("--region", help="省、州或地区名")
        a = p.parse_args(safe_argv())
        data = lookup(a.name, a.country, a.region)
        code = 0 if data["status"] == "candidate" else 2
    except Exception as e:
        code = 2
        data = {"status": "error", "reason": str(e)}
    print(json.dumps(data, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
