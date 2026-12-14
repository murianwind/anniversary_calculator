"""기념일 날짜 계산.

Home Assistant API를 쓰지 않는 순수 계산만 둔다. 센서는 오늘 날짜와 기념일
정보를 넘겨 결과만 받아 쓴다. (패키지 __init__.py가 homeassistant를
임포트하므로, 이 모듈을 임포트하는 테스트 환경에는 HA가 설치돼 있어야 한다.)
"""
from __future__ import annotations

from calendar import isleap
from dataclasses import dataclass
from datetime import date
import logging

from korean_lunar_calendar import KoreanLunarCalendar

from .const import INTERCALATION

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Anniversary:
    """등록된 기념일.

    date: 사용자가 입력한 날짜. 음력이면 음력 연·월·일을 담는다.
    mmdd: 연도 없이 입력해 올해 연도를 붙인 경우.
    """

    date: date
    lunar: bool = False
    intercalation: bool = False
    mmdd: bool = False


def _parse_iso(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _solar_in_year(anniv: date, year: int) -> date:
    """양력 기념일의 월·일을 year 해의 날짜로. 평년의 2월 29일은 2월 28일로 내린다."""
    if anniv.month == 2 and anniv.day == 29 and not isleap(year):
        return date(year, 2, 28)
    return date(year, anniv.month, anniv.day)


def solar_to_lunar(solar_date: date) -> str:
    """양력 날짜를 음력 ISO 문자열로. 윤달이면 표시를 붙인다."""
    calendar = KoreanLunarCalendar()
    calendar.setSolarDate(solar_date.year, solar_date.month, solar_date.day)
    return calendar.LunarIsoFormat().replace(" Intercalation", INTERCALATION)


def _lunar_to_solar(year: int, month: int, day: int, intercalation: bool) -> date | None:
    """음력 날짜를 양력으로. 없는 날짜이거나 변환 범위 밖이면 None."""
    calendar = KoreanLunarCalendar()
    calendar.setLunarDate(year, month, day, intercalation)
    return _parse_iso(calendar.SolarIsoFormat())


def _lunar_in_year(anniv: Anniversary, year: int) -> date | None:
    """음력 기념일의 월·일을 year 해의 양력 날짜로 바꾼다.

    그 해에 없는 날짜는 30일이면 29일로, 윤달이 없으면 평달로 차례로 보정한다.
    그래도 바꿀 수 없으면(변환 범위 밖) None.
    """
    month, day = anniv.date.month, anniv.date.day
    candidates = [(day, anniv.intercalation)]
    if day == 30:
        candidates.append((29, anniv.intercalation))
    if anniv.intercalation:
        candidates.append((day, False))
        if day == 30:
            candidates.append((29, False))

    for cand_day, cand_leap in candidates:
        solar = _lunar_to_solar(year, month, cand_day, cand_leap)
        if solar is None:
            continue
        if (cand_day, cand_leap) != candidates[0]:
            _LOGGER.warning(
                "Non-existent date correction: %s -> %s", anniv.date, solar
            )
        return solar

    _LOGGER.warning("Lunar date conversion failed: %s in %s", anniv.date, year)
    return None


def _lunar_origin(anniv: Anniversary, today: date) -> date | None:
    """음력 기념일을 입력한 해의 양력 날짜로 바꾼다. MM-DD는 올해 기준."""
    if anniv.mmdd:
        return _lunar_in_year(anniv, today.year)
    lunar_date = anniv.date
    return _lunar_to_solar(
        lunar_date.year, lunar_date.month, lunar_date.day, anniv.intercalation
    )


def lunar_gapja(lunar_date_str: str) -> str:
    """음력 날짜 문자열을 갑자 형식으로. 해석할 수 없으면 '-'."""
    intercalation = INTERCALATION in lunar_date_str
    lunar = _parse_iso(lunar_date_str.replace(INTERCALATION, ""))
    if not lunar:
        return "-"
    calendar = KoreanLunarCalendar()
    calendar.setLunarDate(lunar.year, lunar.month, lunar.day, intercalation)
    return calendar.getGapJaString()


def is_past(anniv: Anniversary, today: date) -> bool:
    """올해 기념일이 이미 지났는지."""
    if anniv.lunar:
        this_year = _lunar_in_year(anniv, today.year)
        if this_year is None:
            return False
    else:
        this_year = _solar_in_year(anniv.date, today.year)
    return (this_year - today).days < 0


def past_days(anniv: Anniversary, today: date) -> int | None:
    """기념일(첫날 포함)부터 오늘까지의 일수. 기념일을 양력으로 바꿀 수 없으면 None."""
    origin = _lunar_origin(anniv, today) if anniv.lunar else anniv.date
    if origin is None:
        return None
    return (today - origin).days + 1


def upcoming_count(anniv: Anniversary, today: date) -> int | None:
    """다가올 기념일이 몇 번째인지. 기념일을 양력으로 바꿀 수 없으면 None."""
    origin = _lunar_origin(anniv, today) if anniv.lunar else anniv.date
    if origin is None:
        return None
    offset = 1 if is_past(anniv, today) else 0
    return today.year - origin.year + offset


def korean_age(anniv: Anniversary, today: date, upcoming_date_str: str) -> int:
    """다가올 생일 기준 한국 나이."""
    upcoming = _parse_iso(upcoming_date_str)
    if upcoming is None:
        return 0
    passed_this_year = 1 if upcoming.year > today.year else 0
    return today.year - anniv.date.year + passed_this_year


def d_day(anniv: Anniversary, today: date) -> tuple[int, str] | None:
    """다가올 기념일까지 남은 일수와 그 날짜. 날짜를 구할 수 없으면 None."""
    if anniv.lunar:
        # 전년도 음력 기준 양력일이 아직 지나지 않았으면 그쪽이 더 가까운 기념일
        early = _lunar_in_year(anniv, today.year - 1)
        if early and (early - today).days >= 0:
            return (early - today).days, early.strftime("%Y-%m-%d")

    if is_past(anniv, today):
        if anniv.lunar:
            upcoming = _lunar_in_year(anniv, today.year + 1)
        else:
            upcoming = _solar_in_year(anniv.date, today.year + 1)
    else:
        if anniv.lunar:
            upcoming = _lunar_in_year(anniv, today.year)
        else:
            upcoming = _solar_in_year(anniv.date, today.year)

    if upcoming is None:
        return None
    return (upcoming - today).days, upcoming.strftime("%Y-%m-%d")


def _or_dash(value: int | None) -> int | str:
    return "-" if value is None else value


def build_state(
    anniv: Anniversary, anniv_type: str, today: date
) -> tuple[int | None, dict]:
    """센서 상태(D-Day)와 속성을 만든다. 다가올 날짜를 구할 수 없으면 상태는 None."""
    result = d_day(anniv, today)
    days, upcoming = result if result else (None, "-")

    if anniv.lunar:
        solar_date = _lunar_origin(anniv, today) or anniv.date
        lunar_date = anniv.date.strftime("%Y-%m-%d")
        if anniv.intercalation:
            lunar_date += INTERCALATION
    else:
        solar_date = anniv.date
        lunar_date = solar_to_lunar(anniv.date)

    attributes = {
        "type": anniv_type,
        "solar_date": solar_date.strftime("%Y-%m-%d"),
        "lunar_date": lunar_date,
        "lunar_date_gapja": lunar_gapja(lunar_date),
        "past_days": "-" if anniv.mmdd else _or_dash(past_days(anniv, today)),
        "upcoming_count": "-" if anniv.mmdd else _or_dash(upcoming_count(anniv, today)),
        "upcoming_date": upcoming,
        "korean_age": (
            "-"
            if anniv.mmdd or anniv_type != "birth" or days is None
            else korean_age(anniv, today, upcoming)
        ),
        "is_lunar": anniv.lunar,
        "is_mmdd": anniv.mmdd,
    }
    return days, attributes
