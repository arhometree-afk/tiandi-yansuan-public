"""Offline, script-free chart views. All variable text escaped and table cells re-read."""

from html import escape
from html.parser import HTMLParser
from pathlib import Path

from common import ROOT, TOOL_VERSION

STYLE = """
:root { --ink:#172f33; --green:#215b55; --copper:#91441f; --hair:#d3ded7;
  --dim:#4c625e; --paper:#fffdf8; --tint:#e9f1ed }
*{box-sizing:border-box}body{margin:0;background:#e9eeeb;color:var(--ink);
 font:16px/1.65 "Microsoft YaHei UI","PingFang SC",sans-serif}
main{max-width:1040px;margin:24px auto;padding:30px 42px 28px;border-top:6px solid var(--green);
 background:var(--paper);box-shadow:0 12px 36px #1b473a11}
header{display:flex;justify-content:space-between;align-items:center;color:var(--dim);
 letter-spacing:.15em;font-weight:600;font-size:13px}
header span{color:var(--copper);font-variant-numeric:tabular-nums;letter-spacing:.03em;font-size:12px}
header b{color:var(--green);border:1px solid var(--green);padding:4px 7px;margin-right:10px}
h1,h2{font-family:"Songti SC",SimSun,serif;line-height:1.28;letter-spacing:.035em}
h1{font-size:32px;margin:22px 0 9px} h2{margin:22px 0 8px;font-size:21px;break-after:avoid}
p{margin:6px 0 9px}p.note,footer{color:var(--dim);font-size:14px}
p.lead{color:var(--green);margin-bottom:14px}
footer{border-top:1px solid var(--hair);margin-top:20px;padding-top:9px}
table{border-collapse:collapse;width:100%;font-size:15px;text-align:left;line-height:1.5}
tr{break-inside:avoid} th,td{padding:8px 10px;border-bottom:1px solid var(--hair);vertical-align:top}
tbody tr:nth-child(even){background:#f4f7f4}thead{background:var(--green);color:#fff}
th{font-weight:500;white-space:nowrap}td{word-break:keep-all}
td:first-child{font-weight:650;color:var(--copper);white-space:nowrap}
table.palaces td:nth-child(5){width:36%} table.palaces td:nth-child(6){white-space:nowrap}
table.pillars td:nth-child(4){width:42%}
table.hints td:first-child{width:8em}
aside{margin:13px 0;padding:9px 14px 8px;background:var(--tint);border-left:3px solid var(--green);
 font-size:14px;color:var(--ink);break-inside:avoid}
aside p{margin:3px 0}article{break-inside:avoid}
@media screen and (max-width:940px){
main{margin:0;padding:22px 18px}body{font-size:15px}h1{font-size:26px}h2{font-size:20px}
table{font-size:14px}th,td{padding:6px 8px}
}
@media screen and (max-width:795px){
table.stack,table.stack tbody,table.stack tr,table.stack td{display:block}
table.stack thead{clip:rect(0,0,0,0);position:absolute;width:1px;height:1px;overflow:hidden}
table.stack tr{padding:8px 0;border-top:1px solid var(--hair)}
table.stack tr:last-child{border-bottom:1px solid var(--hair)}
table.stack td:nth-child(n){display:grid;grid-template-columns:7em minmax(0,1fr);width:auto;
 white-space:normal;word-break:normal;overflow-wrap:anywhere;padding:3px 9px;border:0}
table.stack td::before{content:attr(data-label);color:var(--dim);font-weight:400;font-size:13px}
table.hints td:first-child{width:6em;white-space:normal;word-break:normal}
td{word-break:normal}header,header span{font-size:11px;letter-spacing:.02em}
}
@page{size:A4;margin:13mm}
@media print{
body{font-size:11.5px;background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}
main{margin:0;padding:12px 0 0;max-width:100%;box-shadow:none;border-width:3px;background:white}
h1{font-size:23px;margin:12px 0 6px}h2{font-size:16px;margin:14px 0 4px}
th,td{padding:4px 6px}table{font-size:11.6px}header,header span,aside,p.note,footer{font-size:11px}
thead{display:table-header-group;background:#dce9e4;color:#132f32}aside{margin:8px 0;padding:6px 9px}
footer{margin-top:12px}p{margin:4px 0 5px} .probes{break-before:page}
}
"""


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "td":
            self.cell = []
        if tag in {"script", "iframe", "embed", "object", "link", "img", "form"}:
            raise ValueError("含未许可的外部元素")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td":
            self.cells.append("".join(self.cell))
            self.cell = None


class Report:
    def __init__(self, title, lead):
        self.cells = []
        self.blocks = [
            '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">""",
            "<title>" + escape(title) + "</title><style>" + STYLE + "</style></head><body><main>",
            f"<header><div><b>核</b>天地演算</div><span>本地核对　{TOOL_VERSION}</span></header>",
            "<h1>" + escape(title) + "</h1>",
            '<p class="lead">' + escape(lead) + "</p>",
        ]

    def heading(self, text):
        self.blocks.append("<h2>" + escape(text) + "</h2>")

    def note(self, text):
        self.blocks.append('<p class="note">' + escape(text) + "</p>")

    def notice(self, lines):
        if lines:
            self.blocks.append(
                "<aside>"
                + "".join("<p>" + escape(x) + "</p>" for x in dict.fromkeys(lines))
                + "</aside>"
            )

    def table(self, columns, rows, kind=""):
        labels = columns.split()
        self.blocks.append(
            '<table class="'
            + kind
            + '"><thead><tr>'
            + "".join('<th scope="col">' + escape(x) + "</th>" for x in labels)
            + "</tr></thead><tbody>"
        )
        for row in rows:
            if len(row) != len(labels):
                raise ValueError("表格列数不一致")
            self.blocks.append("<tr>")
            for col, val in zip(labels, row, strict=True):
                self.cells.append(val)
                self.blocks.append('<td data-label="' + escape(col) + '">' + escape(val) + "</td>")
            self.blocks.append("</tr>")
        self.blocks.append("</tbody></table>")

    def write(self, path):
        self.blocks.append(
            "<footer>仅用于传统术数的结构核对。资料有误或口径改变时请重新核盘。个人决定由本人作出。</footer></main></body></html>"
        )
        text = "\n".join(self.blocks)
        parser = _Reader()
        parser.feed(text)
        parser.close()
        if parser.cells != self.cells:
            raise ValueError("表格反读不一致")
        path = Path(path)
        if str(path).startswith(("\\\\", "//")):
            raise ValueError("请先在本地项目生成报告，不接受网络共享路径。")
        if path.suffix.lower() not in (".html", ".htm") or ":" in path.name:
            raise ValueError("输出须为新建的 HTML 文件")
        if path.resolve().is_relative_to(ROOT.parent.resolve()):
            raise ValueError("个人资料不得写入通用技能目录，请用项目目录")
        with path.open("x", encoding="utf8") as f:
            f.write(text)


def bazi(item, path, chart=None):
    if item["status"] != "match" or (chart and chart["status"] != "pass"):
        raise ValueError("存在未裁决分歧，不自动输出唯一结构表")
    rows = item["stars"]["pillars"]
    strength = item["strength"]
    pattern = item["interpretation"]["pattern"]
    aux = item["auxiliary"]
    if aux["errors"] or len(rows) != len(aux["positions"]):
        raise ValueError("辅助表未通过核对")
    heading = "四柱结构核对表" if item["complete"] else "三柱结构核对表"
    lead = f"日主 {strength['day_master']}{strength['element']}　月支 {strength['month']['branch']}　日柱旬空 {item['relations']['day_void']['branches']}"
    doc = Report(heading, lead)
    data = []
    for r, extra in zip(rows, aux["positions"], strict=True):
        hidden = "　".join(h["stem"] + "·" + h["ten_god"] for h in r["hidden"])
        data.append(
            [r["position"] + "柱", r["pillar"], r["ten_god"], hidden, extra["nayin"], extra["day_stage"]]
        )
    doc.table("位置 干支 透干十神 藏干与十神 纳音 十二长生", data, "stack pillars")
    doc.heading("旺衰依据")
    doc.note(strength["summary"])
    factors = []
    for group, evidence in strength["evidence"].items():
        factors.append(
            [group, "、".join(evidence["visible"]) or "—", "、".join(evidence["hidden"]) or "—"]
        )
    doc.table("类别 天干位置 藏干位置", factors, "stack")
    doc.heading("取格与干支关系")
    alt = [
        "藏" + r["order"] + "，候选为" + r["stem"] + "（" + r["ten_god"] + "，" + r["route"] + "）"
        for r in pattern["alternatives"]
    ]
    links = item["relations"]
    values = [
        ["月令简法", "。".join(alt)],
        ["原局关系", "、".join(x["members"] + x["kind"] for x in links["relations"]) or "本表未见"],
        [
            "已列暗合",
            "、".join(x["members"] for x in links["hidden_links"] if x["kind"] == "暗合") or "本表未见",
        ],
    ]
    if chart:
        clock = chart["clock"]
        mode = "当地真太阳时" if clock["chart_basis"] == "apparent_solar" else "当地标准时"
        values.append(["时钟", mode + "，交节按同一绝对时刻核对。"])
        terms = chart["month_division"]
        values.append(
            [
                "分日用事",
                "、".join(x["branch"] + "月" + x["active"] for x in terms["labels"])
                + "。仅列分日参照。",
            ]
        )
    doc.table("检查 项目与观察", values, "hints")
    lines = [*pattern["cautions"]]
    for w in item["warnings"]:
        if w.startswith("中余气顺序有差异") or "月支藏干次序会改变格局候选" in w:
            continue
        lines.append(w)
    if chart:
        lines.extend(x for x in chart["warnings"] if "branch_checks" not in x and "legacy" not in x)
    doc.notice(lines)
    doc.note(
        "表格只列证据。日干不重复计入比肩。季节状态、藏干和组合须结合位置复核，不能按出现次数判强弱或直接决定喜用。"
    )
    doc.write(path)
