# Adapted from learnwithu/mingli-master, scripts/calculate_chart.py (MIT).
# Raw chart builder only. Pass language by keyword for iztro-py 0.5.0.
BRANCH_CN = {
    'ziEarthly': '子', 'chouEarthly': '丑', 'yinEarthly': '寅',
    'maoEarthly': '卯', 'chenEarthly': '辰', 'siEarthly': '巳',
    'wuEarthly': '午', 'weiEarthly': '未', 'shenEarthly': '申',
    'youEarthly': '酉', 'xuEarthly': '戌', 'haiEarthly': '亥',
}

STEM_CN = {
    'jiaHeavenly': '甲', 'yiHeavenly': '乙', 'bingHeavenly': '丙',
    'dingHeavenly': '丁', 'wuHeavenly': '戊', 'jiHeavenly': '己',
    'gengHeavenly': '庚', 'xinHeavenly': '辛', 'renHeavenly': '壬',
    'guiHeavenly': '癸',
}

FIVE_ELEMENTS_CN = {
    'water2': '水二局', 'wood3': '木三局', 'metal4': '金四局',
    'earth5': '土五局', 'fire6': '火六局',
}

MUTAGEN_CN = {'禄': '化禄', '权': '化权', '科': '化科', '忌': '化忌'}


def translate_name(obj):
    if hasattr(obj, 'translate_name'):
        return obj.translate_name()
    return str(obj)


def build_chart(date_str, hour_index, gender, is_lunar=False, is_leap=False, language='zh-CN'):
    from iztro_py import astro

    if is_lunar:
        chart = astro.by_lunar(date_str, hour_index, gender, is_leap, True, language)
    else:
        chart = astro.by_solar(date_str, hour_index, gender, language=language)

    soul_idx = chart.get_soul_palace().index
    body_idx = chart.get_body_palace().index

    # 五行局
    fec = chart.five_elements_class
    five_elements = FIVE_ELEMENTS_CN.get(fec, fec)

    # 四化（生年四化）
    year_mutagens = []
    for p in chart.palaces:
        for s in list(p.major_stars) + list(p.minor_stars):
            if hasattr(s, 'mutagen') and s.mutagen:
                year_mutagens.append({
                    'star': translate_name(s),
                    'mutagen': MUTAGEN_CN.get(s.mutagen, s.mutagen),
                    'palace': translate_name(p),
                    'branch': BRANCH_CN.get(p.earthly_branch, p.earthly_branch),
                })

    # 十二宫数据
    palaces = []
    for p in chart.palaces:
        major = [translate_name(s) for s in p.major_stars]
        minor = [translate_name(s) for s in p.minor_stars]
        adj = [translate_name(s) for s in p.adjective_stars] if hasattr(p, 'adjective_stars') else []

        star_mutagens = []
        for s in list(p.major_stars) + list(p.minor_stars):
            if hasattr(s, 'mutagen') and s.mutagen:
                star_mutagens.append({
                    'star': translate_name(s),
                    'mutagen': s.mutagen,
                })

        dec = p.decadal
        decadal_range = f"{dec.range[0]}-{dec.range[1]}" if dec else ""
        decadal_stem = STEM_CN.get(dec.heavenly_stem, dec.heavenly_stem) if dec else ""
        decadal_branch = BRANCH_CN.get(dec.earthly_branch, dec.earthly_branch) if dec else ""

        is_empty = not major
        tags = []
        if p.index == soul_idx:
            tags.append('命宫')
        if p.index == body_idx:
            tags.append('身宫')

        palace_data = {
            'name': translate_name(p),
            'heavenly_stem': STEM_CN.get(p.heavenly_stem, p.heavenly_stem),
            'earthly_branch': BRANCH_CN.get(p.earthly_branch, p.earthly_branch),
            'dizhi': STEM_CN.get(p.heavenly_stem, '') + BRANCH_CN.get(p.earthly_branch, ''),
            'major_stars': major,
            'minor_stars': minor,
            'adjective_stars': adj[:5],
            'mutagens': star_mutagens,
            'is_empty': is_empty,
            'decadal_range': decadal_range,
            'decadal_dizhi': decadal_stem + decadal_branch,
            'tags': tags,
            'index': p.index,
        }
        palaces.append(palace_data)

    # 空宫列表
    empty_palaces_result = chart.empty_palaces() if callable(getattr(chart, 'empty_palaces', None)) else []
    empty_palaces = [BRANCH_CN.get(ep.earthly_branch, str(ep)) for ep in empty_palaces_result]

    # 公历/农历日期（两种输入下都从引擎取规范值，避免 lunar 输入时 solar_date 为空）
    solar_date = date_str if not is_lunar else getattr(chart, 'solar_date', None)
    lunar_date = date_str if is_lunar else getattr(chart, 'lunar_date', None)

    result = {
        'solar_date': solar_date,
        'lunar_date': lunar_date,
        'birth_year': int(str(solar_date).split('-')[0]) if solar_date else None,
        'chinese_date': chart.chinese_date,
        'gender': gender,
        'hour_index': hour_index,
        'five_elements': five_elements,
        'soul_palace_branch': BRANCH_CN.get(chart.earthly_branch_of_soul_palace, chart.earthly_branch_of_soul_palace),
        'body_palace_branch': BRANCH_CN.get(chart.earthly_branch_of_body_palace, chart.earthly_branch_of_body_palace),
        'year_mutagens': year_mutagens,
        'empty_palaces': empty_palaces,
        'palaces': palaces,
    }
    return result
