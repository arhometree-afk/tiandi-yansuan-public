# 资料来源与使用范围

外部资料用于查对应关系和识别流派差异。运行时读取本地数据，不把出生资料发给下列站点。没有取得原作者的私人日志或专用脚本。

## 方法与示例

- 原始分享版为 tiandi-yansuan-v1.2.1-C.tar.gz，SHA-256 为 `F7942B04E852375E77BC042EE7627D8915DA7CB38C2E774021EA63533B7A9692`。八字主、紫微辅及交叉分级、使用边界与规则账本沿自分享版。分享版注明流程参考[跃渊](https://github.com/qianye-wuyu/yueyuan-bazi/tree/723b73cb4f21eda2b8e75aeadba680c198c72dc6)和[双盘对账](https://github.com/dzcmemory-web/bazi-ziwei-skills/tree/2cde65c2b289666dec5924a3086f3c86386bcbc3)。不激活其他技能。
- [《三命通会》卷二](https://zh.wikisource.org/wiki/三命通會/卷二)的人元司事、五行旺相休囚和刑合用作对照。艮土、坤土按原名保留。明显的己、已和巳字形按所在干支语境处理。寅月另一口径来自[《滴天髓阐微》月令例](https://luckclub.cn/pdf/bazi/007.pdf#page=64)。分段换算方法是软件约定。
- [《子平真诠》得时与旺衰](https://upload.wikimedia.org/wikipedia/commons/d/d5/NLC416-13jh002326-46443_%E6%B7%B5%E6%B5%B7%E5%AD%90%E5%B9%B3_%E5%AD%90%E5%B9%B3%E7%9C%9F%E8%A9%AE_%E7%AC%AC2%E5%8D%B7.pdf#page=21)、[论用神成败救应](https://upload.wikimedia.org/wikipedia/commons/f/fe/NLC416-11jh010455-35296_%E5%AD%90%E5%B9%B3%E7%9C%9F%E8%A9%AE.pdf#page=28)及[论用神配气候得失](https://hexa.gavin.pub/mingli/zhenquan/15)用于区分取格、扶抑和气候。主文月令简法保留为起点，不归为古籍唯一取法。
- [《滴天髓》通关](https://zh.wikisource.org/wiki/滴天髓/20)用于核对中间五行。[从势和假从讨论](https://www.shicihui.com/zh-tw/book/ditiansuichanwei/16318)只作反例检查，未实现自动从格判分。
- [天乙的两套口诀](https://zhizhou.app/method/tianyi-guiren)和[阳刃取五阳干的口径](https://www.diancangwang.cn/xuanxuewushu/32b4b16870fe/4144d57ee3b4.html)用于记录异同。其他辅助项对照上游表与本地计算。
- [紫微安星诀](https://iztro.com/learn/setup)给出宫位与星曜布局及南派四化表。封诰顺逆采用本地库顺数为主、网页逆数为备选。起紫微另用[局日表递推](https://zhizhou.app/method/ziwei-star-position)对照。流年和大限的技术口径参照 iztro-py 0.5.0。

## 时间与地理

- [香港天文台公农历对照表](https://www.hko.gov.hk/sc/gts/time/conversion.htm)特别提示接近午夜的朔和节气。[2024 年历](https://www.hko.gov.hk/tc/gts/astron2024/files/HKO_almanac_2024.pdf)中的立春、惊蛰、小暑用作整分钟抽查，不能据三个案例声称核实了全期天文精度。
- 全期日期交叉检查使用[第三方整理的香港天文台年历](https://github.com/hungtcs/traditional-chinese-calendar-database)，只在验收目录读取，没有把其数据库装进技能。日期差异另外核对天文台原表中的[1912 年小雪](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1912c.txt)、[1913 年秋分](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1913c.txt)、[1917 年大雪](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1917c.txt)、[1927 年白露](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1927c.txt)、[1928 年夏至](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1928c.txt)、[1951 年冬至](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1951c.txt)和[1979 年大寒](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T1979c.txt)。表内日期作提醒，不替换绝对交节时刻。
- [历史历法编算说明](https://ytliu0.github.io/ChineseCalendar/computation_simp.html)用于区分 1914–1928 年与统一东八区的日界。软件在这段时间用东经 116°25′ 的地方平时近似。其他历史口径仍需核原历书。
- 均时差参考 [NOAA 公式](https://gml.noaa.gov/grad/solcalc/solareqns.PDF)、[USNO 近似太阳位置](https://aa.usno.navy.mil/faq/sun_approx)和[PyEphem 坐标说明](https://rhodesmill.org/pyephem/radec.html)。时区使用随包的 IANA tzdata 与 [Python zoneinfo](https://docs.python.org/3/library/zoneinfo.html)，以 UTC 往返检查回拨与跳时。不能由城市推断原记录实际用哪一种钟表制度。
- 城市数据由 [GeoNames](https://www.geonames.org/export/) 提供，具体来自[公开数据目录](https://download.geonames.org/export/dump/)的 cities15000.zip 与 admin1CodesASCII.txt，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。本地版筛选地名、位置、行政区、时区与类型，统一检索形式，补充少数中文别名。2026 年 12 月 12 日取得的快照，非实时更新。详见[地名来源记录](../scripts/data/places-source.json)。

## 本地软件

- [jinchenma94/bazi-skill](https://github.com/jinchenma94/bazi-skill/blob/main/scripts/pai_pan.py) 为上游八字对照。[learnwithu/mingli-master](https://github.com/learnwithu/mingli-master/blob/main/scripts/calculate_chart.py) 仅保留计算入口和必要映射，按安装版接口改为显式语言参数。原许可随 [bazi](../scripts/vendor/bazi/LICENSE) 和 [mingli](../scripts/vendor/mingli/LICENSE) 保存。两者的源文件标识见[来源清单](../scripts/vendor/sources.json)。
- 本包不携带解释器，使用 Python 3.11。以 sxtwl 2.0.7 生成的本地只读表代替原生扩展。主要依赖包括 [sxtwl](https://pypi.org/project/sxtwl/2.0.7/)、[iztro-py](https://pypi.org/project/iztro-py/0.5.0/)、[lunar-python](https://pypi.org/project/lunar-python/1.5.0/)、[ephem](https://pypi.org/project/ephem/4.2.1/) 及时区数据。依赖见[安装清单](../scripts/requirements.txt)。没有调用外部命理解读、校准或付费服务。
- 计算引擎之间有共同流派及同源表，不能把同一份输入重复核对当作多份现实证据。软件验收、规则来源和用户反馈要分开记录。
- 补存 [sxtwl_cpp](../scripts/vendor/sxtwl/LICENSE) 与 [LunarCalendar](../scripts/vendor/lunarcalendar/LICENSE) 上游许可文本。第三方 Python 包由本机独立环境安装。
