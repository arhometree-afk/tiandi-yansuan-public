"""Anonymous structural comparison of supplied, authorized pillars."""

import json
import sys

from common import CODES, Parser, bootstrap, safe_argv, versions


def main():
    bootstrap()
    sys.stdout.reconfigure(encoding="utf8")
    try:
        from cross_chart import pair_report

        p = Parser(description="只核有授权的两组或三组干支。各组按年月日或年月日时输入，不填姓名。")
        for label in "abc":
            p.add_argument("--" + label, nargs="+", required=label != "c", metavar="干支")
        a = p.parse_args(safe_argv())
        result = pair_report([v for v in (a.a, a.b, a.c) if v])
        result["versions"] = versions()
    except Exception as e:
        result = {"status": "error", "reason": str(e)}
    print(json.dumps(result, ensure_ascii=False))
    return CODES[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
