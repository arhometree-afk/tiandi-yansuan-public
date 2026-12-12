"""Resolve civil dates and chart edges on a common, fixed UTC+08:00 axis.

No phantom local hours and no assumption that every real day has 24 hours.
All internal spans are [start, end), even at a repeated wall clock hour.
"""

from datetime import datetime, timedelta, timezone

from clock_basis import chart_at, parse_zone

_EAST8 = timezone(timedelta(hours=8))
TICK = timedelta(microseconds=1)
HOUR = timedelta(hours=1)


def _bisect(a, b, after):
    """First microsecond at which the monotone predicate is true."""
    while b - a > TICK:
        mid = a + (b - a) // 2
        if after(mid):
            b = mid
        else:
            a = mid
    return b


def civil_spans(day, zone):
    """Recover every segment of a requested local date, even if duplicated."""
    tz = parse_zone(zone)
    wall0 = datetime.combine(day, datetime.min.time())
    wall1 = wall0 + timedelta(days=1)

    def basis(bj):
        local = bj.replace(tzinfo=_EAST8).astimezone(tz)
        return local.utcoffset() - 8 * HOUR, local.dst(), local.fold

    # Scope of the supported tzdb. Even a date-line skip fits this bracket.
    lo, hi = wall0 - 10 * HOUR, wall1 + 26 * HOUR
    edges = [lo]
    a = lo
    old = basis(a)
    while a < hi:
        b = min(a + HOUR, hi)
        while basis(b) != old:
            cut = _bisect(a, b, lambda v, offset=old: basis(v) != offset)
            edges.append(cut)
            a, old = cut, basis(cut)
        a = b
    edges.append(hi)
    ranges = []
    for a, b in zip(edges, edges[1:], strict=False):
        shift, _, _ = basis(a)
        start = max(a, wall0 - shift)
        end = min(b, wall1 - shift)
        if start < end:
            ranges.append((start, end))
    if not ranges:
        raise ValueError("该时区无此自然日，可能为日期线调整或跳日。")
    return ranges


def projected_cuts(start, end, zone, longitude):
    """Split a constant-offset span at odd solar clock hours and midnight."""
    if end <= start:
        return []
    a = chart_at(start, zone, longitude)
    b = chart_at(end - TICK, zone, longitude)
    if b < a:
        raise ValueError("时钟在范围内回拨，须先按当地偏移拆分。")
    cut = a.replace(minute=0, second=0, microsecond=0) + HOUR
    result = []
    while cut <= b:
        if cut.hour == 0 or cut.hour % 2:
            if longitude is None:
                v = start + (cut - a)
            else:
                v = _bisect(start, end - TICK, lambda x, ref=cut: chart_at(x, zone, longitude) >= ref)
            if start < v < end:
                result.append(v)
        cut += HOUR
    return result


def span_parts(day, zone, longitude):
    """Return exact local-clock spans, preserving separate solar term gates."""
    from bazi_lib import around

    tz = parse_zone(zone)
    parts = []
    for start, end in civil_spans(day, zone):
        cuts = {start, end, *projected_cuts(start, end, zone, longitude)}
        for _, a, b, _ in around(start.year):
            if start < a < end:
                cuts.add(a)
            if start < b < end:
                cuts.add(b)
        ordered = sorted(cuts)
        for a, b in zip(ordered, ordered[1:], strict=False):
            chart = chart_at(a, zone, longitude)
            if not 1901 <= chart.year <= 2099:
                raise ValueError("排盘日期越过 1901–2099 的历表范围。")
            wall = a.replace(tzinfo=_EAST8).astimezone(tz)
            # The wall limit is expressed in the old offset, so an interval
            # ending at a jump remains a truthful half-open local interval.
            local = wall.replace(tzinfo=timezone(wall.utcoffset()))
            parts.append((a, b, chart, local, local + (b - a)))
    return parts
