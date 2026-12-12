# 离线工具与时间口径　1.5.0

只运行问题所需的入口。按 [README](../README.md) 准备独立 Python 3.11 环境，在实际技能目录启动，不安装或更新其他技能。

## 选择入口

| 需求 | 脚本 | 主要字段 |
|---|---|---|
| 城市经度、参考时区 | `find_place.py` | candidates，必须核对国家、行政区与城市 |
| 公农历换算、校时、交节 | `check_calendar.py` | calendar、clock、terms_utc8 |
| 已有三个或四个干支 | `check_pillars.py` | stars、relations、strength、interpretation、auxiliary |
| 根据生日核八字与大运 | `check_bazi.py` | candidates、pillar_reviews、month_division、qiyun、legacy |
| 流年、月令、日课、择日或事件 | `check_period.py` | years、days 或时点 candidates |
| 两人或三人给定柱结构核对 | `check_pair.py` | pairs，匿名、同层与双向日干关系 |
| 紫微实坐星、流年、虚岁大限 | `check_ziwei.py` | fields、star_audit、可选 year_probes |
| 事前格式、追加回验、同题分级 | `check_record.py` | 只读 JSON 标准输入，见[记录说明](verification.md) |
| 维护验收 | `accept_tools.py` | 只用合成样例，输出到指定的新目录 |

## 时间与输入

- 公历 `--date YYYY-MM-DD`，核历、八字和紫微也可改用 `--lunar YYYY-MM-DD`。闰月务必明示 `--leap`。按给定农历反查并校验，不能默默进位到下月。支持公历 1901 至 2099 年。跨出支持范围的目标日或校正日不能冒充已核。
- `--time HH:MM` 代表整分钟，`HH:MM:SS` 代表整秒，都是出生或事件发生地的原始钟表时。若读数可能四舍五入或有记忆误差，用 `--uncertainty-minutes N` 加正负 N 分钟，0 至 120。超出时查看整日分段，分别核候选。
- 未给地名 ID 或时区时默认固定 UTC+08:00，无夏令时。只有资料确实采用固定东八区时才使用此默认值。历史中国当地时间按记录制度选 `--zone Asia/Shanghai` 等 IANA 时区。海外按原时区。不可把已手扣夏令时的时间再交给历史时区重复校正。回拨钟点先核实 `--fold 0`（第一次）或 `--fold 1`（第二次），跳过的时刻会报错。误差触及回拨或跳时需另拆。
- 已知位置时用十进制度 `--longitude`，东正西负。不提供经度只按当地标准时。经度来自城市时先用 `find_place.py`，核实候选，再用 `--place-id` 选定城市代表点。默认取城市参考时区，可按记录指定 `--zone`。新疆等可能存在不同钟表制度的地点先问清。ID 与手填经度二选一。若有精确地点，优先已确认的经度。城市内不同地点每相差 0.25° 约差 1 分钟。时辰临界时需披露这一限制。
- 城市索引来自 [GeoNames](https://www.geonames.org/export/) 的城市与一级行政区公开数据，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅含代表点。重名不自动取第一条。地区、县乡、旧称和中文别名可能不全，可改查拼音、当地名称或直接给坐标。不要发送出生资料给地理服务。
- `check_bazi.py` 不给性别可以只核柱与结构，不排大运。缺钟点时按原始自然日内所有有效区间列三柱候选，不补时。紫微只在时间明确且排限所需性别已确认时定盘。

## macOS 与 Linux 命令示例

先进入含 SKILL.md 的目录，按运行说明准备解释器。以下均为合成用例。Windows 可按 README 的 PowerShell 写法调用对应脚本。

```sh
py="$HOME/.venvs/tiandi-yansuan-1.5/bin/python"
"$py" -B -X utf8 "scripts/find_place.py" --name 长沙 --country CN --region 湖南
"$py" -B -X utf8 "scripts/check_calendar.py" --lunar 2023-02-01 --leap
"$py" -B -X utf8 "scripts/check_calendar.py" --terms 2024
"$py" -B -X utf8 "scripts/check_calendar.py" --date 1990-07-01 --time 12:00 --place-id 1816670
"$py" -B -X utf8 "scripts/check_pillars.py" --pillars 庚午 己卯 己卯 己巳
"$py" -B -X utf8 "scripts/check_bazi.py" --date 2024-02-04 --time 16:28 --zone Asia/Shanghai --longitude 87.6 --sex 男
"$py" -B -X utf8 "scripts/check_bazi.py" --date 2024-02-04 --zone Asia/Shanghai
"$py" -B -X utf8 "scripts/check_period.py" --years 2026 2028 --natal 庚午 己卯 己卯 己巳
"$py" -B -X utf8 "scripts/check_period.py" --months 2027
"$py" -B -X utf8 "scripts/check_period.py" --date 2024-11-03 --zone America/New_York --as-of 2024-11-03T01:20:00-05:00
"$py" -B -X utf8 "scripts/check_period.py" --date 2024-02-08 --through 2024-02-11 --zone Asia/Shanghai
"$py" -B -X utf8 "scripts/check_period.py" --date 2024-02-04 --time 16:26 --zone Asia/Shanghai
"$py" -B -X utf8 "scripts/check_pair.py" --a 甲子 丙寅 丙戌 --b 庚午 己卯 己卯 己巳 --c 乙巳 辛巳 甲辰
"$py" -B -X utf8 "scripts/check_ziwei.py" --date 1992-07-21 --time 16:30 --sex 女 --on 2024-02-09 --on 2024-02-10
```

年表两端的年份都包含。月表从指定年立春到次年立春。日课的 `--through` 含结束日，逐日明细一次最多 366 天。状态由 `--as-of` 的带偏移时刻判定。流层可加已确认的 `--natal 年柱 月柱 日柱 [时柱]`，只在核实某个时段确由指定大运覆盖时再给 `--luck 干支`。年表、月表固定按东八区列节界，不能在多年表中强塞同一步运。

时钟和日历输入以 UTF-8 JSON 输出。含个人资料时，计算入口也支持 `--stdin`，从 UTF-8 标准输入读取字符串参数数组，例如 `["--date","2024-02-04","--time","16:28","--longitude","87.6"]`。不要用含敏感明文的命令来伪装保密。标准输入模式不写 HTML。输出和终端日志仍可能包含私密资料，勿自动写入项目、日记或全局记忆。

## 如何判读

| 状态 | 退出码 | 处理 |
|---|---|---|
| pass / match | 0 | 所核字段相符，仍需看约定、候选与 warnings |
| candidate | 0 | 地名唯一候选，仍要核记录采用的时区和坐标精度 |
| checked | 0 | 记录的格式可处理。实际结果读 overall 或 grade |
| diff / difference | 1 | 有不符，保留双方值，不能自动选盘 |
| boundary | 2 | 有交节、时辰、自然日或起运日期争议，只比较候选。日课可单看未受影响区间 |
| partial | 2 | 缺时辰或多人中有三柱输入，保留可核层 |
| ambiguous / not_found / not_comparable / error | 2 | 分别对应地名重名、未找到、条件不适用和输入或计算失败 |

先检查 JSON 状态再解释。非零退出码可能含有有用的候选数据。没有合法 JSON 或运行失败时，不编造结果。

- `clock` 同时保留钟表时、标准时、UTC、固定东八区瞬间、经度修正、均时差及排盘时钟。真太阳时按地心视太阳时角求得，UTC 近似 UT1。独立近似算法仅用于合理性校验。日界与时辰前后 5 分钟复核，真实误差超出时扩大范围。
- `calendar` 的 local 为 sxtwl 2.0.7 导出的固定历表，external 为民用日归朔和中气复算，third 为 lunar_python，original 为原始 pai_pan。1914–1928 年另按北京地方平时近似归日，fixed_utc8 保留固定东八区对照。1914 年前未复原旧历书。2057 年 9 月 28 日至 10 月 27 日有第三套分歧。历史资料或朔日接近午夜时查原历表。
- `check_calendar.py --terms 年份` 单独检查全年二十四节气。十二个节改变八字月份，十二个中气不换月。固定东八区计算时刻，历史资料及接近午夜的特殊年份读 `term_notes` 或 `hko_date_if_flagged`。天文台只给日期的位置不能反推交节秒数。
- 交节用同一绝对瞬间。两套算法之间的时间段保留双方年月柱。日柱、时柱按排盘时钟，八字 23 时换日。农历按排盘日期查，跨日另列 recorded_calendar。秒以下字段用于保存数值边界，不能当作真实精度。缺时辰分段及每日时段按左闭右开表示。时钟调整处用带偏移的边界。
- 八字按 3 天折 1 年、6 小时折 1 月、12 分钟折 1 日计算。按记录地公历钟表时间先加完整月数，超出月末则取月末，再加余量的 120 倍。每组 `candidates[].luck_periods` 含每一假设下八步运的起止日期，含起日、不含下步起日。start_months 和原表整岁仅供对照。legacy 保留旧交节简算造成的差异。
- 紫微 `--on YYYY-MM-DD` 可重复，用公历参照日核虚岁、实际大限、流年命宫与对应四化。默认闰月及晚子不定盘。明确采用 `--ziwei-rule iztro` 才按约定试算。具体范围见[结构说明](structure-check.md)。

## 文件与验收

只在用户需要本地文件时，给 `check_bazi.py`、`check_pillars.py` 或 `check_ziwei.py` 增加 `--html` 并附一个不存在的本地 .html 文件路径，父目录须已存在且在技能目录外。带时间分歧、日期差异和未定盘的输入不生成唯一盘。显式给定的三柱可导出三柱结构表。图表不载入网络脚本，仍须当作个人资料。若只要结果，优先用标准输入且不保存文件。

验收命令为 `"$py" -B -X utf8 scripts/accept_tools.py --out-dir "../新验收目录"`，仅在维护时使用。目录须为新目录，包含合成 JSON、HTML 和 Markdown 检查记录。测试通过包括正确返回差异或拒绝，不能用例数宣称预测有效。
