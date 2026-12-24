"""날짜 계산 모듈(calc.py) 동작 명세.

각 테스트는 Given(기념일, 오늘) / When(계산) / Then(결과) 순서로 쓴다.
HA API를 쓰지 않는 순수 계산만 다룬다. (패키지 임포트 때문에 실행 환경에는 HA가 필요하다.)
"""
from datetime import date
import logging

import pytest

from custom_components.anniversary_calculator import calc
from custom_components.anniversary_calculator.calc import (
    Anniversary,
    YMD,
    build_state,
    d_day,
    is_past,
    lunar_gapja,
    parse_anniversary_date,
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
        "upcoming_lunar_date": solar_to_lunar(date(2027, 3, 10)),
        "korean_age": 37,
        "international_age": 36,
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


def test_양력에_없는_음력_2월_29일도_갑자를_만든다():
    # 1990년 음력 2/29 (양력 1990-02-29는 없다)
    assert lunar_gapja("1990-02-29") == "경오년 기묘월 기축일"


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


# --- 올해 기념일이 지났는지 -------------------------------------------------

def test_기념일이_오늘이면_아직_지나지_않았다():
    assert is_past(Anniversary(date(2000, 12, 15)), TODAY) is False


def test_기념일이_어제였으면_지났다():
    assert is_past(Anniversary(date(2000, 12, 14)), TODAY) is True


# --- 음력 보정 ---------------------------------------------------------------

def test_올해_없는_음력_30일은_29일로_보정하고_경고를_남긴다(caplog):
    # Given 음력 4/30 기념일. 2025, 2026년 음력 4월은 29일까지만 있음
    anniv = Anniversary(date(1990, 4, 30), lunar=True)
    today = date(2026, 5, 1)
    # When
    with caplog.at_level(logging.WARNING):
        days, upcoming = d_day(anniv, today)
    # Then 음력 2026-04-29 = 양력 2026-06-14
    assert (days, upcoming) == (44, "2026-06-14")
    assert "Non-existent date correction" in caplog.text


# --- 양력 2월 29일 (#1) ------------------------------------------------------

FEB29 = Anniversary(date(2000, 2, 29))


def test_양력_2월_29일_기념일은_다음_해가_평년이면_2월_28일로_계산한다():
    # Given 2000-02-29 기념일, 오늘 2026-12-15
    # When / Then 2027년은 평년이라 2027-02-28
    assert d_day(FEB29, TODAY) == (75, "2027-02-28")


def test_평년에는_2월_28일이_양력_2월_29일_기념일_당일이다():
    # Given 오늘 2026-02-28 (평년)
    today = date(2026, 2, 28)
    # When / Then
    assert is_past(FEB29, today) is False
    assert d_day(FEB29, today) == (0, "2026-02-28")


def test_평년_3월_1일에는_양력_2월_29일_기념일이_지났다():
    today = date(2026, 3, 1)
    assert is_past(FEB29, today) is True
    assert d_day(FEB29, today) == (364, "2027-02-28")


def test_올해가_윤년이면_양력_2월_29일_기념일은_2월_29일이다():
    # Given 오늘 2028-01-01 (윤년)
    today = date(2028, 1, 1)
    # When / Then
    assert d_day(FEB29, today) == (59, "2028-02-29")


def test_다음_해가_윤년이면_양력_2월_29일_기념일은_2월_29일이다():
    today = date(2027, 3, 1)
    assert d_day(FEB29, today) == (365, "2028-02-29")


def test_윤년_2월_29일에는_양력_2월_29일_기념일이_당일이다():
    today = date(2028, 2, 29)
    assert is_past(FEB29, today) is False
    assert d_day(FEB29, today) == (0, "2028-02-29")


def test_윤년_2월_28일에는_양력_2월_29일_기념일이_하루_남았다():
    assert d_day(FEB29, date(2028, 2, 28)) == (1, "2028-02-29")


def test_윤년_3월_1일에는_다음_평년의_2월_28일까지_남은_일수를_준다():
    today = date(2028, 3, 1)
    assert is_past(FEB29, today) is True
    assert d_day(FEB29, today) == (364, "2029-02-28")


def test_양력_2월_29일_생일의_속성을_평년에도_만든다():
    # Given 2000-02-29 생일, 오늘 2026-12-15
    # When
    state, attrs = build_state(FEB29, "birth", TODAY)
    # Then
    assert state == 75
    assert attrs["upcoming_count"] == 27
    assert attrs["korean_age"] == 27


# --- 오늘이 2월 29일 (#2) ---------------------------------------------------

def test_오늘이_2월_29일이어도_지난_음력_기념일의_다음_해_날짜를_준다():
    # Given 음력 1/1(2028년은 한국 시간 기준 양력 1/27로 지남. 중국 설날은 1/26), 오늘 2028-02-29
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When / Then 음력 2029-01-01 = 양력 2029-02-13
    assert d_day(anniv, date(2028, 2, 29)) == (350, "2029-02-13")


def test_오늘이_2월_29일이고_음력_기념일이_남았으면_올해_날짜를_준다():
    # Given 음력 3/5(2028년은 양력 3/30), 오늘 2028-02-29
    anniv = Anniversary(date(1990, 3, 5), lunar=True)
    # When / Then
    assert d_day(anniv, date(2028, 2, 29)) == (30, "2028-03-30")


def test_오늘이_2월_29일이어도_윤달_기념일은_다음_해_날짜를_준다():
    # Given 음력 2023년 윤2월 1일, 오늘 2028-02-29. 2028·2029년에는 윤2월이 없어 평2월로 계산
    anniv = Anniversary(date(2023, 2, 1), lunar=True, intercalation=True)
    # When / Then 음력 2029-02-01 = 양력 2029-03-15
    assert d_day(anniv, date(2028, 2, 29)) == (380, "2029-03-15")


def test_오늘이_2월_29일이어도_없는_음력_30일은_보정한_날짜를_준다():
    # Given 음력 6/30, 오늘 2028-02-29. 2028년 음력 6월은 29일까지
    anniv = Anniversary(date(1990, 6, 30), lunar=True)
    # When / Then 음력 2028-06-29 = 양력 2028-08-19
    assert d_day(anniv, date(2028, 2, 29)) == (172, "2028-08-19")


# --- 음력 보정과 변환 실패 (#3) ----------------------------------------------

def test_윤달_기념일은_그_윤달이_없는_해에는_평달_날짜로_계산한다():
    # Given 음력 2023년 윤2월 1일, 오늘 2026-01-01. 2026년에는 윤2월이 없다
    anniv = Anniversary(date(2023, 2, 1), lunar=True, intercalation=True)
    # When / Then 평2월 1일 = 양력 2026-03-19
    assert d_day(anniv, date(2026, 1, 1)) == (77, "2026-03-19")


def test_변환할_수_있는_범위를_벗어나면_D_Day를_계산하지_않고_경고를_남긴다(caplog):
    # Given 음력 1/1, 오늘 2050-06-01. 올해 설날은 지났고 2051년은 변환 범위 밖
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    with caplog.at_level(logging.WARNING):
        result = d_day(anniv, date(2050, 6, 1))
    # Then 당일(0)로 착각하지 않도록 결과가 없다
    assert result is None
    assert "Lunar date conversion failed" in caplog.text


def test_변환에_실패하면_상태는_없고_다가올_날짜와_나이는_대시다():
    # Given 음력 생일 1/1, 오늘 2050-06-01
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    state, attrs = build_state(anniv, "birth", date(2050, 6, 1))
    # Then
    assert state is None
    assert attrs["upcoming_date"] == "-"
    assert attrs["korean_age"] == "-"


def test_윤달_30일은_윤달_29일_평달_30일_평달_29일_순서로_보정한다(monkeypatch, caplog):
    # Given 라이브러리가 평달 29일만 바꿀 수 있다고 가정(윤달 대체를 직접 하지 않는 경우)
    calls = []

    def fake_lunar_to_solar(year, month, day, intercalation):
        calls.append((day, intercalation))
        return date(2026, 6, 14) if (day, intercalation) == (29, False) else None

    monkeypatch.setattr(calc, "_lunar_to_solar", fake_lunar_to_solar)
    anniv = Anniversary(date(2020, 4, 30), lunar=True, intercalation=True)
    # When
    with caplog.at_level(logging.WARNING):
        result = calc._lunar_in_year(anniv, 2026)
    # Then
    assert calls == [(30, True), (29, True), (30, False), (29, False)]
    assert result == date(2026, 6, 14)
    assert "Non-existent date correction" in caplog.text


def test_입력한_해의_음력을_바꿀_수_없으면_경과일과_횟수는_대시다():
    # Given 변환 범위 밖 연도로 저장된 음력 기념일(2060년 1/1), 오늘 2026-12-15
    anniv = Anniversary(date(2060, 1, 1), lunar=True)
    # When
    _, attrs = build_state(anniv, "anniversary", TODAY)
    # Then 0일·0번째로 착각하지 않도록
    assert attrs["past_days"] == "-"
    assert attrs["upcoming_count"] == "-"


# --- 입력 날짜 검증 (#4) -----------------------------------------------------

@pytest.mark.parametrize(
    ("value", "lunar", "intercal", "expected"),
    [
        ("1990-03-10", False, False, (YMD(1990, 3, 10), False)),
        ("02-29", False, False, (YMD(2000, 2, 29), True)),
        ("1990-02-30", True, False, (YMD(1990, 2, 30), False)),
        ("1990-05-01", True, True, (YMD(1990, 5, 1), False)),
        ("02-30", True, False, (YMD(2000, 2, 30), True)),
    ],
    ids=["양력", "양력_MM-DD_2월29일", "음력_2월30일", "음력_윤5월", "음력_MM-DD_30일"],
)
def test_실제로_있는_날짜는_연월일과_MM_DD_여부로_읽는다(value, lunar, intercal, expected):
    # When / Then MM-DD의 연도는 검증에 쓴 윤년 2000
    assert parse_anniversary_date(value, lunar, intercal) == expected


@pytest.mark.parametrize(
    ("value", "lunar", "intercal"),
    [
        ("2024-13-45", False, False),
        ("1990-02-30", False, False),
        ("02-30", False, False),
        ("1990/03/10", False, False),
        ("1987-02-30", True, False),
        ("1990-02-01", True, True),
        ("13-01", True, False),
        ("01-31", True, False),
        ("2024-03-10\n", False, False),
        ("２０２４-03-10", False, False),
    ],
    ids=[
        "없는_월일", "양력_2월30일", "양력_MM-DD_2월30일", "형식_오류",
        "그_해_음력에_없는_30일", "그_해에_없는_윤달", "음력_13월", "음력_31일",
        "끝_개행", "전각_숫자",
    ],
)
def test_실제로_없는_날짜는_받지_않는다(value, lunar, intercal):
    assert parse_anniversary_date(value, lunar, intercal) is None


def test_음력_2월_30일_기념일도_계산한다():
    # Given 음력 1990-02-30(양력 1990-03-26), 오늘 2026-12-15. 2026년 음력 2월은 29일까지
    anniv = Anniversary(YMD(1990, 2, 30), lunar=True)
    # When
    state, attrs = build_state(anniv, "birth", TODAY)
    # Then 다음은 2027년 음력 2/30 = 양력 2027-04-06
    assert state == 112
    assert attrs["upcoming_date"] == "2027-04-06"
    assert attrs["solar_date"] == "1990-03-26"
    assert attrs["lunar_date"] == "1990-02-30"
    assert attrs["lunar_date_gapja"] == "경오년 기묘월 경인일"


def test_평년에_MM_DD로_등록한_양력_2월_29일은_올해_2월_28일로_표시한다():
    # Given MM-DD 02-29를 2026년(평년)에 등록
    anniv = Anniversary(YMD(2026, 2, 29), mmdd=True)
    # When
    state, attrs = build_state(anniv, "anniversary", TODAY)
    # Then
    assert state == 75
    assert attrs["solar_date"] == "2026-02-28"
    assert attrs["upcoming_date"] == "2027-02-28"


def test_이미_저장된_그_해에_없는_윤달은_윤달_검사_없이_읽는다():
    # Given 검증이 없던 때 저장된 음력 1990년 윤2월 1일(1990년에는 윤2월이 없다)
    # When 센서가 읽을 때처럼 윤달 검사를 끄면
    result = parse_anniversary_date("1990-02-01", True, True, check_leap=False)
    # Then 평달로 계산할 수 있게 읽는다
    assert result == (YMD(1990, 2, 1), False)


def test_올해_없는_음력_MM_DD_30일의_갑자는_대시다():
    # Given 음력 MM-DD 02-30을 2026년(음력 2월이 29일까지)에 등록
    anniv = Anniversary(YMD(2026, 2, 30), lunar=True, mmdd=True)
    # When
    _, attrs = build_state(anniv, "anniversary", TODAY)
    # Then 올해 없는 날짜라 갑자는 없고, 다가올 날짜는 29일로 보정해 계산한다
    assert attrs["lunar_date_gapja"] == "-"
    assert attrs["upcoming_date"] == "2027-04-06"


# --- 음력 경고 반복 (#18) ----------------------------------------------------

def _count(caplog, message):
    return sum(message in record.getMessage() for record in caplog.records)


def test_한_번의_갱신에서_같은_음력_보정_경고는_한_번만_남긴다(caplog):
    # Given 음력 4/30 기념일. 2025, 2026년 음력 4월은 29일까지만 있음
    anniv = Anniversary(date(1990, 4, 30), lunar=True)
    today = date(2026, 5, 1)
    # When 센서 갱신 한 번처럼 상태 전체를 만든다
    with caplog.at_level(logging.WARNING):
        build_state(anniv, "birth", today)
    # Then 보정한 해(2025, 2026)마다 경고는 한 줄씩만
    assert _count(caplog, "Non-existent date correction") == 2


def test_다음_날_다시_갱신해도_이미_남긴_음력_보정_경고는_다시_남기지_않는다(caplog):
    # Given 음력 4/30 기념일로 하루 갱신을 마친 상태
    anniv = Anniversary(date(1990, 4, 30), lunar=True)
    build_state(anniv, "birth", date(2026, 5, 1))
    caplog.clear()
    # When 다음 날 다시 갱신하면
    with caplog.at_level(logging.WARNING):
        build_state(anniv, "birth", date(2026, 5, 2))
    # Then 새 경고는 없다
    assert _count(caplog, "Non-existent date correction") == 0


def test_변환_실패_경고도_같은_해에는_한_번만_남긴다(caplog):
    # Given 음력 1/1, 오늘 2050-06-01. 2051년은 변환 범위 밖
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When 이틀 연속 갱신하면
    with caplog.at_level(logging.WARNING):
        build_state(anniv, "birth", date(2050, 6, 1))
        build_state(anniv, "birth", date(2050, 6, 2))
    # Then 2051년 변환 실패 경고는 한 줄
    assert _count(caplog, "Lunar date conversion failed") == 1


def test_서로_다른_기념일의_음력_보정_경고는_기념일마다_남긴다(caplog):
    # Given 같은 음력 4/30이지만 입력 연도가 다른 기념일 2개. 2025, 2026년 음력 4월은 29일까지만 있음
    first = Anniversary(date(1990, 4, 30), lunar=True)
    second = Anniversary(date(1985, 4, 30), lunar=True)
    today = date(2026, 5, 1)
    # When 각각 갱신하면
    with caplog.at_level(logging.WARNING):
        build_state(first, "birth", today)
        build_state(second, "birth", today)
    # Then 기념일마다 보정한 해(2025, 2026)의 경고가 남는다
    assert _count(caplog, "Non-existent date correction: 1990-04-30") == 2
    assert _count(caplog, "Non-existent date correction: 1985-04-30") == 2


# --- 다음 양력 해로 넘어가는 음력 연말 기념일 (#22, #23) ---------------------

LUNAR_YEAR_END = Anniversary(date(1985, 12, 20), lunar=True)


def test_음력_연말_기념일이_다음_양력_해에_오면_음력_연도로_횟수를_센다():
    # Given 음력 1985-12-20(양력 1986년 1월), 오늘 2026-03-01.
    # 다가올 기념일은 음력 2026-12-20(양력 2027년 1월)
    today = date(2026, 3, 1)
    # When
    _, attrs = build_state(LUNAR_YEAR_END, "anniversary", today)
    # Then 41번째(음력 2026 - 1985)
    assert attrs["upcoming_date"].startswith("2027-01-")
    assert attrs["upcoming_count"] == 41


def test_작년_음력_연도의_기념일이_남았으면_그_음력_연도로_횟수를_센다():
    # Given 오늘 2026-01-10. 다가올 기념일은 음력 2025-12-20(양력 2026-02-07)
    today = date(2026, 1, 10)
    # When
    _, attrs = build_state(LUNAR_YEAR_END, "anniversary", today)
    # Then 40번째(음력 2025 - 1985)
    assert attrs["upcoming_date"] == "2026-02-07"
    assert attrs["upcoming_count"] == 40


def test_음력_연말_기념일_당일은_D_0이고_다음_날은_다음_기념일로_넘어간다():
    # Given 음력 1985-12-20. 음력 2025-12-20 = 양력 2026-02-07
    # When 당일
    state, attrs = build_state(LUNAR_YEAR_END, "anniversary", date(2026, 2, 7))
    # Then
    assert (state, attrs["upcoming_count"]) == (0, 40)
    # When 다음 날
    state, attrs = build_state(LUNAR_YEAR_END, "anniversary", date(2026, 2, 8))
    # Then 음력 2026-12-20(양력 2027년)이 41번째
    assert attrs["upcoming_date"].startswith("2027-")
    assert attrs["upcoming_count"] == 41


def test_다가올_날짜만_변환_범위_밖이면_횟수도_대시다():
    # Given 음력 1990-01-01 생일, 오늘 2050-06-01. 2051년은 변환 범위 밖
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    _, attrs = build_state(anniv, "birth", date(2050, 6, 1))
    # Then
    assert attrs["upcoming_count"] == "-"


# --- 다가올 기념일의 음력 날짜 ---------------------------------------------------

LUNAR_DAY_30 = Anniversary(YMD(1994, 2, 30), lunar=True)


def test_음력_30일이_없는_해에는_다가올_음력_날짜가_보정한_29일이다():
    # Given 음력 1994-02-30생. 2026년 음력 2월은 29일까지(양력 2026-04-16)
    # When
    _, attrs = build_state(LUNAR_DAY_30, "birth", date(2026, 3, 1))
    # Then 다가올 날의 음력은 29일이고, 원래 음력 날짜는 그대로다
    assert (attrs["upcoming_date"], attrs["upcoming_lunar_date"]) == ("2026-04-16", "2026-02-29")
    assert attrs["lunar_date"] == "1994-02-30"


def test_음력_30일이_있는_해에는_다가올_음력_날짜도_30일이다():
    # Given / When 2027년 음력 2월은 30일까지(양력 2027-04-06)
    _, attrs = build_state(LUNAR_DAY_30, "birth", date(2027, 3, 1))
    # Then
    assert (attrs["upcoming_date"], attrs["upcoming_lunar_date"]) == ("2027-04-06", "2027-02-30")


def test_윤달이_없는_해의_윤달_기념일은_다가올_음력_날짜가_평달이다():
    # Given 음력 윤2월 10일(2023년). 2026년에는 윤2월이 없다
    anniv = Anniversary(YMD(2023, 2, 10), lunar=True, intercalation=True)
    # When
    _, attrs = build_state(anniv, "anniversary", date(2026, 3, 1))
    # Then
    assert attrs["upcoming_lunar_date"] == "2026-02-10"
    assert attrs["lunar_date"] == "2023-02-10 (윤달)"


def test_윤달이_있는_해의_윤달_기념일은_다가올_음력_날짜에_윤달_표시가_붙는다():
    # Given 음력 윤2월 10일(2023년). 2023년 윤2월 10일 = 양력 2023-03-31
    anniv = Anniversary(YMD(2023, 2, 10), lunar=True, intercalation=True)
    # When
    _, attrs = build_state(anniv, "anniversary", date(2023, 3, 31))
    # Then
    assert attrs["upcoming_lunar_date"] == "2023-02-10 (윤달)"


def test_양력_기념일도_다가올_날짜의_음력을_준다():
    # Given 양력 2012-04-16, 오늘 2026-12-15 / When
    _, attrs = build_state(Anniversary(date(2012, 4, 16)), "birth", TODAY)
    # Then 2027-04-16의 음력
    assert attrs["upcoming_lunar_date"] == solar_to_lunar(date(2027, 4, 16))


def test_다가올_날짜를_구할_수_없으면_다가올_음력_날짜도_대시다():
    # Given 2051년은 음력 변환 범위 밖
    anniv = Anniversary(date(1990, 1, 1), lunar=True)
    # When
    _, attrs = build_state(anniv, "birth", date(2050, 6, 1))
    # Then
    assert attrs["upcoming_lunar_date"] == "-"


def test_다가올_양력_날짜가_음력_변환_범위_밖이면_다가올_음력_날짜는_대시다():
    # Given 양력 1990-01-01, 오늘 2050-06-01. 다가올 2051-01-01은 음력으로 바꿀 수 없다
    _, attrs = build_state(Anniversary(date(1990, 1, 1)), "birth", date(2050, 6, 1))
    # Then D-Day는 구하지만 음력은 대시다
    assert attrs["upcoming_date"] == "2051-01-01"
    assert attrs["upcoming_lunar_date"] == "-"


def test_윤달_30일_기념일은_윤달도_30일도_없는_해에_평달_29일로_온다():
    # Given 음력 2012년 윤3월 30일. 2027년에는 윤3월이 없고 음력 3월은 29일까지
    anniv = Anniversary(YMD(2012, 3, 30), lunar=True, intercalation=True)
    # When
    _, attrs = build_state(anniv, "anniversary", date(2027, 1, 1))
    # Then 윤달 표시 없는 평달 29일
    assert (attrs["upcoming_date"], attrs["upcoming_lunar_date"]) == ("2027-05-05", "2027-03-29")


def test_변환_범위_밖_양력의_음력_문자열은_전처럼_0000_00_00이다():
    # Given / When 음력으로 바꿀 수 없는 양력 날짜 / Then 기존 lunar_date 값 형식 유지
    assert solar_to_lunar(date(2051, 1, 1)) == "0000-00-00"


def test_라이브러리가_없는_날짜라고_답하면_양력_날짜는_없다(monkeypatch):
    # Given: 라이브러리가 없는 음력 날짜에 실패(False)를 돌려주면서도, 양력 문자열에는 다른 날짜를 남긴다
    #        (korean-lunar-calendar 0.4.0부터 실패 때 SolarIsoFormat이 오늘 날짜를 돌려준다)
    class FakeCalendar:
        def setLunarDate(self, year, month, day, intercalation):
            return False

        def SolarIsoFormat(self):
            return "2026-12-24"

    monkeypatch.setattr(calc, "KoreanLunarCalendar", FakeCalendar)
    # When: 음력 2026-02-30을 양력으로 바꾸면
    # Then: 그 문자열을 쓰지 않고 없는 날짜(None)로 본다
    assert calc._lunar_to_solar(2026, 2, 30, False) is None


def test_라이브러리가_그_해에_없는_윤달을_실패로_답하면_평달로_계산한다(monkeypatch):
    # Given: 라이브러리가 그 해에 없는 윤달을 평달로 바꾸지 않고 실패(False)로 답한다
    #        (korean-lunar-calendar 0.4.0부터의 동작)
    class FakeCalendar:
        def setLunarDate(self, year, month, day, intercalation):
            self.solar = None if intercalation else f"{year}-02-25"
            return not intercalation

        def SolarIsoFormat(self):
            return self.solar or "2026-12-24"

    monkeypatch.setattr(calc, "KoreanLunarCalendar", FakeCalendar)
    # When: 1990년(윤2월 없음)의 윤2월 1일을 양력으로 바꾸면
    # Then: 예전처럼 평달 2월 1일의 양력 날짜가 나온다
    assert calc._lunar_to_solar(1990, 2, 1, True) == date(1990, 2, 25)


def test_윤달은_있는데_그_날짜가_없으면_평달로_바꾸지_않는다(monkeypatch):
    # Given: 그 해에 윤달은 있지만(1일은 변환됨) 30일은 없다
    class FakeCalendar:
        def setLunarDate(self, year, month, day, intercalation):
            self.ok = day != 30
            return self.ok

        def SolarIsoFormat(self):
            return "2025-07-25" if self.ok else "2026-12-24"

    monkeypatch.setattr(calc, "KoreanLunarCalendar", FakeCalendar)
    # When: 윤6월 30일을 바꾸면 Then: 없는 날짜다(보정은 _lunar_in_year가 따로 한다)
    assert calc._lunar_to_solar(2025, 6, 30, True) is None
