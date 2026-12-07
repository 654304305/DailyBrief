"""日期、农历与摸鱼日历。只依赖 lunar_python，离线计算。"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional, Tuple

from lunar_python import Lunar, Solar
from lunar_python.util import HolidayUtil

WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


@dataclass
class DayInfo:
    day: date
    weekday: str
    lunar_text: str  # 丙午年 十月廿九
    zodiac: str  # 马
    term_today: str  # 今天的节气，没有为空
    next_term: Tuple[str, int]  # (节气名, 还有几天)
    festivals: List[str]  # 今天的节日（公历 + 农历）
    holiday_badge: str  # 法定假日名或“调休上班”，没有为空
    iso_week: int
    progress: List[Tuple[str, int, int]]  # (名称, 已过, 总数)
    countdowns: List[Tuple[str, int]] = field(default_factory=list)  # (名称, 天数)


def _solar(d: date) -> Solar:
    return Solar.fromYmd(d.year, d.month, d.day)


def _to_date(s: Solar) -> date:
    return date(s.getYear(), s.getMonth(), s.getDay())


def _lunar_to_date(y: int, m: int, d: int) -> date:
    return _to_date(Lunar.fromYmd(y, m, d).getSolar())


def _qingming(y: int) -> date:
    table = Lunar.fromYmd(y, 1, 1).getJieQiTable()
    return _to_date(table["清明"])


def _festival_dates(y: int) -> List[Tuple[str, date]]:
    """某个公历年里的七个法定节日首日。除夕按农历腊月最后一天算。"""
    out = [("元旦", date(y, 1, 1))]
    spring = _lunar_to_date(y, 1, 1)
    out.append(("春节", spring))
    out.append(("清明", _qingming(y)))
    out.append(("劳动节", date(y, 5, 1)))
    out.append(("端午", _lunar_to_date(y, 5, 5)))
    out.append(("中秋", _lunar_to_date(y, 8, 15)))
    out.append(("国庆", date(y, 10, 1)))
    return out


def _countdowns(today: date, limit: int) -> List[Tuple[str, int]]:
    items: List[Tuple[str, int]] = []
    # 周末：今天已是周末则不显示
    wd = today.weekday()
    if wd < 5:
        items.append(("周末", 5 - wd))
    seen = set()
    fests: List[Tuple[str, date]] = []
    for y in (today.year, today.year + 1):
        fests.extend(_festival_dates(y))
    for name, d in sorted(fests, key=lambda x: x[1]):
        if d <= today or name in seen:
            continue
        seen.add(name)
        items.append((name, (d - today).days))
    return items[:limit]


def _month_name(lunar: Lunar) -> str:
    m = lunar.getMonthInChinese()
    if lunar.getMonth() < 0 and not m.startswith("闰"):
        m = "闰" + m
    return m + "月"


def day_info(today: Optional[date] = None, countdown_limit: int = 6) -> DayInfo:
    today = today or date.today()
    solar = _solar(today)
    lunar = solar.getLunar()

    nxt = lunar.getNextJieQi(False)
    nxt_day = _to_date(nxt.getSolar())
    # getNextJieQi 包含当天，所以当天是节气时再往后取一个
    if nxt_day <= today:
        nxt = _solar(today + timedelta(days=1)).getLunar().getNextJieQi(False)
        nxt_day = _to_date(nxt.getSolar())

    fests = [f for f in solar.getFestivals()] + [f for f in lunar.getFestivals()]
    hol = HolidayUtil.getHoliday(today.year, today.month, today.day)
    badge = ""
    if hol is not None:
        badge = "调休上班" if hol.isWork() else f"{hol.getName()}假期"

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_in_year = 366 if calendar.isleap(today.year) else 365
    progress = [
        ("本周", today.weekday() + 1, 7),
        ("本月", today.day, days_in_month),
        ("今年", today.timetuple().tm_yday, days_in_year),
    ]

    return DayInfo(
        day=today,
        weekday=WEEKDAYS[today.weekday()],
        lunar_text=f"{lunar.getYearInGanZhi()}年 {_month_name(lunar)}{lunar.getDayInChinese()}",
        zodiac=lunar.getYearShengXiao(),
        term_today=lunar.getJieQi() or "",
        next_term=(nxt.getName(), (nxt_day - today).days),
        festivals=fests,
        holiday_badge=badge,
        iso_week=today.isocalendar()[1],
        progress=progress,
        countdowns=_countdowns(today, countdown_limit),
    )
