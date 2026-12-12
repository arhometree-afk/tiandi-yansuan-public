"""Distinguish a recorded interval from a neighbouring diagnostic sample."""

from datetime import datetime, timedelta, timezone

from clock_basis import chart_at, parse_zone, resolve
from common import DEFAULT_ZONE, Z

EAST8 = timezone(timedelta(hours=8))


def slot(t):
    return (t.hour + 1) // 2 % 12


def chart_key(t):
    # Late Zi, early Zi, and the civil date can change independently.
    return t.date(), slot(t), t.hour == 23


def chart_view(t):
    return {"time": t.isoformat(), "branch": Z[slot(t)], "late_zi": t.hour == 23}


def local_at(bj, zone):
    return bj.replace(tzinfo=EAST8).astimezone(parse_zone(zone)).replace(tzinfo=None)


class Window:
    def __init__(self, wall, zone=DEFAULT_ZONE, longitude=None, fold=None, minute_only=True, spread=0):
        self.wall, self.zone, self.longitude = wall, zone, longitude
        self.bj, self.chart, info = resolve(wall, zone, longitude, fold)
        self.warnings = list(info.pop("warnings"))
        if longitude is None:
            self.warnings.append("未提供经度，采用当地标准时，不作真太阳时核验。")
        delta = timedelta(minutes=spread)
        self.lo = self.bj - delta
        self.hi = (
            self.bj + delta + timedelta(seconds=60 if minute_only else 1) - timedelta(microseconds=1)
        )
        if spread:
            # A wall-clock error band that touches a gap or a fold cannot be
            # represented by adding a single duration to the UTC anchor.
            tz = parse_zone(zone)
            for minute in range(-spread, spread + 1):
                mark = wall + timedelta(minutes=minute)
                for offset in (0, 59 if minute_only else 0):
                    stamp = mark + timedelta(seconds=offset)
                    if any(
                        stamp.replace(tzinfo=tz, fold=f).utcoffset().total_seconds()
                        != info["offset_seconds"]
                        for f in (0, 1)
                    ):
                        raise ValueError("钟表误差范围触及回拨或跳时，请按不同可能时段拆分核对。")
        self.samples = {}
        point = self.lo
        while point < self.hi:
            self.samples[point] = chart_at(point, zone, longitude)
            point += timedelta(minutes=1)
        self.samples[self.hi] = chart_at(self.hi, zone, longitude)
        self.samples[self.bj] = self.chart
        from boundaries import TICK, projected_cuts

        for edge in projected_cuts(self.lo, self.hi + TICK, zone, longitude):
            for point in (edge - TICK, edge):
                self.samples[point] = chart_at(point, zone, longitude)
        self.samples = dict(sorted(self.samples.items()))
        if any(not 1901 <= t.year <= 2099 for t in self.samples.values()):
            raise ValueError("换算后的排盘日期或误差范围超出 1901–2099。")
        self.ambiguous = len({chart_key(t) for t in self.samples.values()}) > 1
        if self.ambiguous:
            self.warnings.append("记录范围跨时辰、晚子或自然日，不能据首个时刻定盘。")
        near = [
            chart_at(self.lo - timedelta(minutes=5, microseconds=1), zone, longitude),
            chart_at(self.hi + timedelta(minutes=5), zone, longitude),
        ]
        if len({slot(t) for t in [*near, *self.samples.values()]}) > 1:
            self.warnings.append("时辰边界前后 5 分钟内，须复核出生时间和经度。")
        if near[0].date() != near[1].date():
            self.warnings.append("靠近自然日边界，复核农历日期与早晚子时。")
        if longitude is not None and chart_key(
            datetime.fromisoformat(info["standard_time"])
        ) != chart_key(self.chart):
            self.warnings.append("真太阳时与当地标准时跨时辰或跨日。交节仍按绝对时刻判断。")
        self.near = near
        info.update(
            precision="minute" if minute_only else "second",
            uncertainty_minutes=spread,
            recorded_interval_utc8=[self.lo.isoformat(), self.hi.isoformat()],
            chart_window=[chart_view(self.samples[self.lo]), chart_view(self.samples[self.hi])],
            crosses_chart_boundary=self.ambiguous,
        )
        if any(chart_key(t) != chart_key(self.chart) for t in near):
            info["five_minute_probe"] = [chart_view(t) for t in near]
        self.info = info
