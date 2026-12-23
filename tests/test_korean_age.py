"""세는 나이 명세.

세는 나이 = 기준 연도 - 출생 연도 + 1. 연도가 바뀌는 날은 새해 첫날(양력)이나
설날(음력 1월 1일) 중에서 고른다. 경계값 분석으로 바뀌는 날의 전날과 당일을 본다.
"""
from datetime import date

import pytest

from custom_components.anniversary_calculator.calc import Anniversary, build_state

SPRING_BIRTHDAY = Anniversary(date(2012, 4, 16))


def korean_age(anniv, today, **options):
    _, attrs = build_state(anniv, "birth", today, **options)
    return attrs["korean_age"]


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2026, 12, 31), 15), (date(2027, 1, 1), 16), (date(2027, 4, 16), 16)],
    ids=["섣달그믐", "새해_첫날", "생일이_지나도_그대로"],
)
def test_새해_첫날_기준은_1월_1일에_한_살_늘어난다(today, expected):
    # Given 2012년생, 기본 기준(새해 첫날) / When / Then
    assert korean_age(SPRING_BIRTHDAY, today) == expected


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2027, 1, 1), 15), (date(2027, 2, 6), 15), (date(2027, 2, 7), 16)],
    ids=["양력_새해", "설_전날", "설날"],
)
def test_설날_기준은_음력_1월_1일에_한_살_늘어난다(today, expected):
    # Given 2012년 4월생(음력으로도 2012년) / When / Then
    assert korean_age(SPRING_BIRTHDAY, today, age_basis="seollal") == expected


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2027, 2, 6), 42), (date(2027, 2, 7), 43)],
    ids=["설_전날", "설날"],
)
def test_음력_생일도_설날에_한_살_늘어난다(today, expected):
    # Given 음력 1985-12-20생
    anniv = Anniversary(date(1985, 12, 20), lunar=True)
    # When / Then
    assert korean_age(anniv, today, age_basis="seollal") == expected


@pytest.mark.parametrize(
    ("basis", "expected"), [("new_year", 15), ("seollal", 16)]
)
def test_설_전에_태어나면_설날_기준의_출생_연도는_전_해다(basis, expected):
    # Given 양력 2012-01-10생(음력 2011년 12월), 오늘 2026-06-01
    anniv = Anniversary(date(2012, 1, 10))
    # When / Then
    assert korean_age(anniv, date(2026, 6, 1), age_basis=basis) == expected


@pytest.mark.parametrize(
    ("basis", "expected"), [("new_year", 41), ("seollal", 42)]
)
def test_음력_생일도_고른_달력의_출생_연도로_센다(basis, expected):
    # Given 음력 1985-12-20(양력 1986년 1월)생, 오늘 2026-06-01
    anniv = Anniversary(date(1985, 12, 20), lunar=True)
    # When / Then
    assert korean_age(anniv, date(2026, 6, 1), age_basis=basis) == expected


def test_세는_나이는_다가올_생일의_횟수와_따로_센다():
    # Given 2012-04-16생, 새해 첫날이 지나고 생일 전
    # When
    _, attrs = build_state(SPRING_BIRTHDAY, "birth", date(2027, 1, 1))
    # Then 15번째 생일을 앞두었고(오늘 만 14세) 세는 나이는 16
    assert (attrs["upcoming_count"], attrs["korean_age"]) == (15, 16)


def test_세는_나이_표시를_끄면_대시다():
    # Given / When / Then
    assert korean_age(SPRING_BIRTHDAY, date(2026, 6, 1), show_age=False) == "-"


def test_연도_없는_생일은_설날_기준에서도_대시다():
    # Given 연도 없이 등록한 05-05
    anniv = Anniversary(date(2026, 5, 5), mmdd=True)
    # When / Then
    assert korean_age(anniv, date(2026, 6, 1), age_basis="seollal") == "-"


# --- 만 나이 -----------------------------------------------------------------

def international_age(anniv, today, anniv_type="birth"):
    _, attrs = build_state(anniv, anniv_type, today)
    return attrs["international_age"]


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2027, 4, 15), 14), (date(2027, 4, 16), 15), (date(2027, 4, 17), 15)],
    ids=["생일_전날", "생일", "생일_다음_날"],
)
def test_만_나이는_생일에_한_살_늘어난다(today, expected):
    assert international_age(SPRING_BIRTHDAY, today) == expected


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 12, 23), 40),
        (date(2027, 1, 27), 40),  # 음력 생일
        (date(2027, 1, 29), 41),  # 양력 생년월일이 돌아온 날
    ],
)
def test_음력_생일의_만_나이는_양력_생년월일로_센다(today, expected):
    # Given 음력 1985-12-20(양력 1986-01-29)생
    anniv = Anniversary(date(1985, 12, 20), lunar=True)
    # When / Then
    assert international_age(anniv, today) == expected


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2027, 2, 28), 26), (date(2027, 3, 1), 27), (date(2028, 2, 29), 28)],
    ids=["평년_2월_28일", "평년_3월_1일", "윤년_2월_29일"],
)
def test_2월_29일생의_만_나이는_평년에_3월_1일부터_늘어난다(today, expected):
    # 민법 제160조: 해당일이 없는 달은 그 말일(2월 28일)로 기간이 끝난다.
    assert international_age(Anniversary(date(2000, 2, 29)), today) == expected


@pytest.mark.parametrize(
    ("anniv", "anniv_type"),
    [(SPRING_BIRTHDAY, "wedding"), (Anniversary(date(2026, 5, 5), mmdd=True), "birth")],
    ids=["생일_아님", "연도_없음"],
)
def test_만_나이를_셀_수_없으면_대시다(anniv, anniv_type):
    assert international_age(anniv, date(2026, 6, 1), anniv_type) == "-"
