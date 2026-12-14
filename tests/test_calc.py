"""날짜 계산 모듈(calc.py) 동작 명세.

각 테스트는 Given(기념일, 오늘) / When(계산) / Then(결과) 순서로 쓴다.
HA 없이 돌아가는 순수 계산만 다룬다.
"""
from datetime import date

from custom_components.anniversary_calculator.calc import (
    Anniversary,
    build_state,
    d_day,
    lunar_gapja,
    solar_to_lunar,
)

TODAY = date(2026, 12, 15)


# --- 양력 기념일 -------------------------------------------------------------

def test_올해_지난_양력_기념일은_내년_날짜까지_남은_일수를_준다():
    # Given 1990-03-10 양력 생일, 오늘 2026-12-15
    anniv = Anniversary(date(1990, 3, 10))
    # When
    days, upcoming = d_day(anniv, TODAY)
    # Then 2027-03-10까지 85일
    assert (days, upcoming) == (85, "2027-03-10")


def test_아직_안_온_양력_기념일은_올해_날짜까지_남은_일수를_준다():
    # Given 2000-12-25 양력 기념일
    anniv = Anniversary(date(2000, 12, 25))
    # When
    days, upcoming = d_day(anniv, TODAY)
    # Then
    assert (days, upcoming) == (10, "2026-12-25")


def test_오늘이_양력_기념일이면_D_Day는_0이다():
    # Given 오늘과 월일이 같은 기념일
    anniv = Anniversary(date(2000, 12, 15))
    # When / Then
    assert d_day(anniv, TODAY) == (0, "2026-12-15")


def test_양력_생일의_속성을_만든다():
    # Given 1990-03-10 양력 생일
    anniv = Anniversary(date(1990, 3, 10))
    # When
    state, attrs = build_state(anniv, "birth", TODAY)
    # Then
    assert state == 85
    assert attrs == {
        "type": "birth",
        "solar_date": "1990-03-10",
        "lunar_date": "1990-02-14",
        "lunar_date_gapja": lunar_gapja("1990-02-14"),
        "past_days": 13430,
        "upcoming_count": 37,
        "upcoming_date": "2027-03-10",
        "korean_age": 37,
        "is_lunar": False,
        "is_mmdd": False,
    }


def test_생일이_아니면_한국_나이는_표시하지_않는다():
    # Given 결혼기념일
    anniv = Anniversary(date(2000, 12, 25))
    # When
    _, attrs = build_state(anniv, "wedding", TODAY)
    # Then
    assert attrs["korean_age"] == "-"
    assert attrs["upcoming_count"] == 26


def test_MM_DD_기념일은_경과일과_횟수를_표시하지_않는다():
    # Given 연도 없이 등록한 05-05 (올해 연도를 붙여 해석)
    anniv = Anniversary(date(2026, 5, 5), mmdd=True)
    # When
    state, attrs = build_state(anniv, "birth", TODAY)
    # Then
    assert state == (date(2027, 5, 5) - TODAY).days
    assert attrs["past_days"] == "-"
    assert attrs["upcoming_count"] == "-"
    assert attrs["korean_age"] == "-"
    assert attrs["is_mmdd"] is True


# --- 음력 기념일 -------------------------------------------------------------

def test_올해_지난_음력_기념일은_내년_음력_날짜의_양력까지_남은_일수를_준다():
    # Given 음력 1990-01-01, 올해 음력 1/1(2026-02-17)은 지남
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    days, upcoming = d_day(anniv, TODAY)
    # Then 음력 2027-01-01 = 양력 2027-02-07
    assert (days, upcoming) == (54, "2027-02-07")


def test_작년_음력_기념일의_양력_날짜가_아직_안_왔으면_그_날짜를_준다():
    # Given 음력 12/20, 오늘 2026-01-10. 음력 2025-12-20 = 양력 2026-02-07
    anniv = Anniversary(date(1985, 12, 20), lunar=True)
    today = date(2026, 1, 10)
    # When
    days, upcoming = d_day(anniv, today)
    # Then
    assert (days, upcoming) == (28, "2026-02-07")


def test_음력_생일의_속성을_만든다():
    # Given 음력 1990-01-01 생일
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    state, attrs = build_state(anniv, "birth", TODAY)
    # Then 양력 날짜는 태어난 해 기준 변환값
    assert state == 54
    assert attrs["solar_date"] == "1990-01-27"
    assert attrs["lunar_date"] == "1990-01-01"
    assert attrs["lunar_date_gapja"] == "경오년 무인월 임진일"
    assert attrs["past_days"] == 13472
    assert attrs["upcoming_count"] == 37
    assert attrs["upcoming_date"] == "2027-02-07"
    assert attrs["korean_age"] == 37
    assert attrs["is_lunar"] is True


def test_윤달_기념일은_음력_날짜에_윤달_표시를_붙인다():
    # Given 음력 2023년 윤2월 10일
    anniv = Anniversary(date(2023, 2, 10), lunar=True, intercalation=True)
    # When
    _, attrs = build_state(anniv, "anniversary", TODAY)
    # Then
    assert attrs["solar_date"] == "2023-03-31"
    assert attrs["lunar_date"] == "2023-02-10 (윤달)"
    assert attrs["lunar_date_gapja"] == "계묘년 을묘월 무자일 (윤월)"


# --- 변환 함수 ---------------------------------------------------------------

def test_양력을_음력으로_바꾸고_윤달이면_표시한다():
    # Given / When / Then
    assert solar_to_lunar(date(1990, 3, 10)) == "1990-02-14"
    assert solar_to_lunar(date(2023, 4, 5)) == "2023-02-15 (윤달)"


def test_해석할_수_없는_음력_문자열의_갑자는_대시다():
    assert lunar_gapja("잘못된 값") == "-"


# --- 연말 경계 ---------------------------------------------------------------

def test_연말에는_새해_첫날_기념일까지_하루가_남는다():
    # Given 01-01 양력 기념일, 오늘 2026-12-31
    anniv = Anniversary(date(2000, 1, 1))
    # When / Then
    assert d_day(anniv, date(2026, 12, 31)) == (1, "2027-01-01")


def test_새해_첫날에는_새해_첫날_기념일이_당일이다():
    anniv = Anniversary(date(2000, 1, 1))
    assert d_day(anniv, date(2027, 1, 1)) == (0, "2027-01-01")


def test_연말의_음력_설날_기념일은_다음_해_설날까지_남은_일수를_준다():
    # Given 음력 1/1, 오늘 2026-12-31. 음력 2027-01-01 = 양력 2027-02-07
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When / Then
    assert d_day(anniv, date(2026, 12, 31)) == (38, "2027-02-07")
