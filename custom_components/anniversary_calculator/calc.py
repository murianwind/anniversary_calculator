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
import re
from typing import NamedTuple

from korean_lunar_calendar import KoreanLunarCalendar

from .const import AGE_BASIS_NEW_YEAR, AGE_BASIS_SEOLLAL, INTERCALATION

_LOGGER = logging.getLogger(__name__)

# 이미 남긴 음력 보정·변환 실패 경고. 한 번의 갱신에서도 같은 해를 여러 번 바꾸고
# 갱신은 매일 반복되므로, (기념일, 해, 내용)마다 경고를 한 번만 남긴다.
_LOGGED_LUNAR_ISSUES: set[tuple] = set()

_FULL_PATTERN = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)
_MMDD_PATTERN = re.compile(r"(\d{2})-(\d{2})", re.ASCII)
# 연도 없는 MM-DD를 검사할 때 붙이는 해. 윤년이라 02-29도 받는다.
MMDD_CHECK_YEAR = 2000


class YMD(NamedTuple):
    """연·월·일. 음력 2월 30일처럼 양력 date로 담을 수 없는 날짜도 담는다."""

    year: int
    month: int
    day: int

    def isoformat(self) -> str:
        return f"{self.year:04d}-{self.month:02d}-{self.day:02d}"


@dataclass(frozen=True)
class Anniversary:
    """등록된 기념일.

    date: 사용자가 입력한 날짜. 음력이면 음력 연·월·일을 담는다.
    mmdd: 연도 없이 입력해 올해 연도를 붙인 경우.
    """

    date: YMD | date
    lunar: bool = False
    intercalation: bool = False
    mmdd: bool = False


def parse_anniversary_date(
    value: str, lunar: bool, intercalation: bool, *, check_leap: bool = True
) -> tuple[YMD, bool] | None:
    """입력한 날짜를 (연월일, MM-DD 여부)로 읽는다. 실제로 없는 날짜면 None.

    양력은 달력에 있는 날짜여야 하고, MM-DD는 윤년(MMDD_CHECK_YEAR)으로 검사해
    02-29를 받는다. 음력은 그 해 음력 달력에 있는 날짜여야 하고, 윤달이면 그 해에
    그 윤달이 있어야 한다(check_leap=False면 윤달 검사를 건너뛰어 평달로 계산되게
    둔다. 검증 전에 저장된 항목을 센서가 읽을 때 쓴다). 연도 없는 음력 MM-DD는
    1~12월, 1~30일이면 받는다. 연도가 없어 윤달 여부는 검사하지 않고, 윤달이 없는
    해에는 평달로 계산한다. MM-DD의 연도는 MMDD_CHECK_YEAR로 돌려준다.
    """
    if match := _FULL_PATTERN.fullmatch(value):
        ymd, mmdd = YMD(*map(int, match.groups())), False
    elif match := _MMDD_PATTERN.fullmatch(value):
        ymd, mmdd = YMD(MMDD_CHECK_YEAR, *map(int, match.groups())), True
    else:
        return None

    if lunar:
        valid = _is_lunar_date(ymd, intercalation, mmdd, check_leap)
    else:
        valid = _is_solar_date(ymd)
    return (ymd, mmdd) if valid else None


def is_future_date(ymd: YMD, mmdd: bool, lunar: bool, intercalation: bool, today: date) -> bool:
    """입력한 날짜의 첫날(양력)이 오늘보다 뒤인지.

    연도 없는 MM-DD는 해마다 돌아오는 날이라 미래로 보지 않는다. 이미 검증을
    통과한(실제로 있는) 날짜만 넘긴다.
    """
    if mmdd:
        return False
    first = _lunar_to_solar(*ymd, intercalation) if lunar else date(*ymd)
    return first is not None and first > today


def _is_solar_date(ymd: YMD) -> bool:
    try:
        date(*ymd)
    except ValueError:
        return False
    return True


def _is_lunar_date(ymd: YMD, intercalation: bool, mmdd: bool, check_leap: bool) -> bool:
    if mmdd:
        return 1 <= ymd.month <= 12 and 1 <= ymd.day <= 30
    solar = _lunar_to_solar(*ymd, intercalation)
    if solar is None:
        return False
    # 라이브러리는 그 해에 없는 윤달을 평달로 바꿔 주므로, 평달과 같으면 그 윤달은 없다.
    if not (intercalation and check_leap):
        return True
    return solar != _lunar_to_solar(*ymd, False)


def _parse_iso(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _solar_in_year(anniv: YMD | date, year: int) -> date:
    """양력 기념일의 월·일을 year 해의 날짜로. 평년의 2월 29일은 2월 28일로 내린다."""
    if anniv.month == 2 and anniv.day == 29 and not isleap(year):
        return date(year, 2, 28)
    return date(year, anniv.month, anniv.day)


def _solar_to_lunar_iso(solar_date: date) -> str | None:
    """양력 날짜를 음력 ISO 문자열로(윤달이면 표시). 변환 범위 밖이면 None."""
    calendar = KoreanLunarCalendar()
    if not calendar.setSolarDate(solar_date.year, solar_date.month, solar_date.day):
        return None
    return calendar.LunarIsoFormat().replace(" Intercalation", INTERCALATION)


def solar_to_lunar(solar_date: date) -> str:
    """양력 날짜를 음력 ISO 문자열로. 윤달이면 표시를 붙인다.

    변환 범위 밖이면 라이브러리 그대로 '0000-00-00'을 돌려준다(기존 lunar_date 값 유지).
    """
    return _solar_to_lunar_iso(solar_date) or "0000-00-00"


def _upcoming_lunar(solar_date: date) -> str:
    """다가올 기념일 날짜의 음력 ISO 문자열(윤달이면 표시). 변환 범위 밖이면 '-'.

    음력 30일이 없는 해에 29일로 보정했으면 보정한 날짜가 나온다. 입력한 원래 음력
    날짜(lunar_date)와 달라질 수 있으므로 카드는 이 값으로 그해 실제 날짜를 보여준다.
    """
    return _solar_to_lunar_iso(solar_date) or "-"


def _lunar_to_solar(year: int, month: int, day: int, intercalation: bool) -> date | None:
    """음력 날짜를 양력으로. 그 해에 없는 윤달은 평달로 계산한다.

    없는 날짜이거나 변환 범위 밖이면 None.
    """
    calendar = KoreanLunarCalendar()
    # 실패 때 SolarIsoFormat()이 무엇을 돌려줄지는 라이브러리 버전마다 다르다
    # (0.3.x는 0000-00-00, 0.4.0부터는 오늘 날짜). 그래서 반환값으로 판단한다.
    if calendar.setLunarDate(year, month, day, intercalation):
        return _parse_iso(calendar.SolarIsoFormat())
    # 0.3.x는 그 해에 없는 윤달을 스스로 평달로 바꿨지만 0.4.0부터는 실패로 답한다.
    # 윤달 자체가 없을 때(그 달 1일도 안 될 때)만 평달로 계산해 예전 동작을 유지한다.
    if intercalation and not KoreanLunarCalendar().setLunarDate(year, month, 1, True):
        return _lunar_to_solar(year, month, day, False)
    return None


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
            _warn_once(
                (anniv, year, "correction"),
                "Non-existent date correction: %s -> %s", anniv.date.isoformat(), solar
            )
        return solar

    _warn_once(
        (anniv, year, "failure"),
        "Lunar date conversion failed: %s in %s", anniv.date.isoformat(), year
    )
    return None


def _warn_once(key: tuple, message: str, *args) -> None:
    """같은 key의 경고는 처음 한 번만 남긴다."""
    if key in _LOGGED_LUNAR_ISSUES:
        return
    _LOGGED_LUNAR_ISSUES.add(key)
    _LOGGER.warning(message, *args)


def _lunar_origin(anniv: Anniversary, today: date) -> date | None:
    """음력 기념일을 입력한 해의 양력 날짜로 바꾼다. MM-DD는 올해 기준."""
    if anniv.mmdd:
        return _lunar_in_year(anniv, today.year)
    lunar_date = anniv.date
    return _lunar_to_solar(
        lunar_date.year, lunar_date.month, lunar_date.day, anniv.intercalation
    )


def _origin(anniv: Anniversary, today: date) -> date | None:
    """기념일 첫날의 양력 날짜. 음력을 바꿀 수 없으면 None."""
    if anniv.lunar:
        return _lunar_origin(anniv, today)
    return _solar_in_year(anniv.date, anniv.date.year)


def lunar_gapja(lunar_date_str: str) -> str:
    """음력 날짜 문자열을 갑자 형식으로. 해석할 수 없으면 '-'."""
    intercalation = INTERCALATION in lunar_date_str
    # 음력 2월 30일처럼 양력 date로 읽을 수 없는 날짜도 있으므로 숫자만 뽑는다.
    match = _FULL_PATTERN.fullmatch(lunar_date_str.replace(INTERCALATION, ""))
    if not match:
        return "-"
    calendar = KoreanLunarCalendar()
    if not calendar.setLunarDate(*map(int, match.groups()), intercalation):
        return "-"
    return calendar.getGapJaString()


def _in_year(anniv: Anniversary, year: int) -> date | None:
    """기념일의 월·일을 year 해(음력이면 음력 연도)의 양력 날짜로."""
    if anniv.lunar:
        return _lunar_in_year(anniv, year)
    return _solar_in_year(anniv.date, year)


def is_past(anniv: Anniversary, today: date) -> bool:
    """올해 기념일이 이미 지났는지."""
    this_year = _in_year(anniv, today.year)
    if this_year is None:
        return False
    return (this_year - today).days < 0


def past_days(anniv: Anniversary, today: date) -> int | None:
    """기념일(첫날 포함)부터 오늘까지의 일수. 기념일을 양력으로 바꿀 수 없으면 None."""
    origin = _origin(anniv, today)
    if origin is None:
        return None
    return (today - origin).days + 1


def upcoming_count(anniv: Anniversary, today: date) -> int | None:
    """다가올 기념일이 몇 번째인지. 첫날이나 다가올 날짜를 양력으로 바꿀 수 없으면 None.

    다가올 기념일을 만든 해(음력은 음력 연도)에서 입력한 해를 뺀다. 음력 연말
    기념일은 양력으로 이듬해에 오므로 양력 연도로 세면 한 해가 어긋난다.
    """
    if _origin(anniv, today) is None:
        return None
    upcoming = _upcoming(anniv, today)
    if upcoming is None:
        return None
    return upcoming.year - anniv.date.year


class _Upcoming(NamedTuple):
    """다가올 기념일의 양력 날짜와 그 날짜를 만든 해(음력은 음력 연도)."""

    date: date
    year: int


def _upcoming(anniv: Anniversary, today: date) -> _Upcoming | None:
    """다가올 기념일. 날짜를 구할 수 없으면 None."""
    if anniv.lunar:
        # 전년도 음력 기준 양력일이 아직 지나지 않았으면 그쪽이 더 가까운 기념일
        early = _lunar_in_year(anniv, today.year - 1)
        if early and (early - today).days >= 0:
            return _Upcoming(early, today.year - 1)

    year = today.year + 1 if is_past(anniv, today) else today.year
    upcoming = _in_year(anniv, year)
    if upcoming is None:
        return None
    return _Upcoming(upcoming, year)


def d_day(anniv: Anniversary, today: date) -> tuple[int, str] | None:
    """다가올 기념일까지 남은 일수와 그 날짜. 날짜를 구할 수 없으면 None."""
    upcoming = _upcoming(anniv, today)
    if upcoming is None:
        return None
    return (upcoming.date - today).days, upcoming.date.strftime("%Y-%m-%d")


def _lunar_year(solar_date: date) -> int:
    return int(solar_to_lunar(solar_date)[:4])


def korean_age(anniv: Anniversary, today: date, basis: str) -> int | None:
    """오늘의 세는 나이(기준 연도 - 출생 연도 + 1). 첫날을 양력으로 바꿀 수 없으면 None.

    설날 기준이면 두 연도를 음력으로, 새해 첫날 기준이면 양력으로 센다.
    """
    origin = _origin(anniv, today)
    if origin is None:
        return None
    if basis != AGE_BASIS_SEOLLAL:
        return today.year - origin.year + 1
    birth_year = anniv.date.year if anniv.lunar else _lunar_year(origin)
    return _lunar_year(today) - birth_year + 1


def international_age(anniv: Anniversary, today: date) -> int | None:
    """오늘의 만 나이. 첫날을 양력으로 바꿀 수 없으면 None.

    법적 만 나이는 양력 생년월일 기준이라 음력으로 등록해도 양력으로 바꾼 첫날로 센다.
    2월 29일생은 평년에 3월 1일부터 한 살 는다(기념일 D-Day의 2월 28일과 다르다).
    """
    origin = _origin(anniv, today)
    if origin is None:
        return None
    before_birthday = (today.month, today.day) < (origin.month, origin.day)
    return today.year - origin.year - before_birthday


def _or_dash(value: int | None) -> int | str:
    return "-" if value is None else value


def build_state(
    anniv: Anniversary,
    anniv_type: str,
    today: date,
    *,
    show_age: bool = True,
    age_basis: str = AGE_BASIS_NEW_YEAR,
) -> tuple[int | None, dict]:
    """센서 상태(D-Day)와 속성을 만든다. 다가올 날짜를 구할 수 없으면 상태는 None."""
    result = d_day(anniv, today)
    days, upcoming = result if result else (None, "-")
    upcoming_lunar = _upcoming_lunar(date.fromisoformat(upcoming)) if result else "-"
    count = upcoming_count(anniv, today)

    if anniv.lunar:
        solar_date = _lunar_origin(anniv, today) or anniv.date
        lunar_date = anniv.date.isoformat()
        if anniv.intercalation:
            lunar_date += INTERCALATION
    else:
        # MM-DD 02-29를 평년에 등록했으면 그 해 2월 28일
        solar_date = _solar_in_year(anniv.date, anniv.date.year)
        lunar_date = solar_to_lunar(solar_date)

    is_birth = anniv_type == "birth" and not anniv.mmdd
    attributes = {
        "type": anniv_type,
        "solar_date": solar_date.isoformat(),
        "lunar_date": lunar_date,
        "lunar_date_gapja": lunar_gapja(lunar_date),
        "past_days": "-" if anniv.mmdd else _or_dash(past_days(anniv, today)),
        "upcoming_count": "-" if anniv.mmdd else _or_dash(count),
        "upcoming_date": upcoming,
        "upcoming_lunar_date": upcoming_lunar,
        "korean_age": (
            _or_dash(korean_age(anniv, today, age_basis))
            if show_age and is_birth and days is not None
            else "-"
        ),
        "international_age": (
            _or_dash(international_age(anniv, today)) if is_birth else "-"
        ),
        "is_lunar": anniv.lunar,
        "is_mmdd": anniv.mmdd,
    }
    return days, attributes
