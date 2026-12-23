"""설정·옵션 화면의 날짜 검증 명세."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.anniversary_calculator.const import (
    CONF_AGE_BASIS,
    CONF_DATE,
    CONF_INTERCAL,
    CONF_LUNAR,
    CONF_NAME,
    CONF_SHOW_AGE,
    CONF_TYPE,
    CONF_UID,
    DOMAIN,
)


def user_input(date_str, *, lunar=False, intercal=False):
    return {
        CONF_NAME: "엄마 생일",
        CONF_UID: "mom",
        CONF_DATE: date_str,
        CONF_TYPE: "birth",
        CONF_LUNAR: lunar,
        CONF_INTERCAL: intercal,
    }


async def submit_user_step(hass, data):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


@pytest.mark.parametrize(
    ("date_str", "lunar", "intercal"),
    [
        ("2024-13-45", False, False),
        ("2023-02-29", False, False),
        ("1987-02-30", True, False),
        ("1990-02-01", True, True),
    ],
    ids=["없는_월일", "평년_2월29일", "그_해_음력에_없는_30일", "그_해에_없는_윤달"],
)
async def test_등록할_때_없는_날짜는_오류를_보여준다(hass, date_str, lunar, intercal):
    # When
    result = await submit_user_step(hass, user_input(date_str, lunar=lunar, intercal=intercal))
    # Then
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DATE: "invalid_date"}


@pytest.mark.parametrize(
    ("date_str", "lunar"),
    [("02-29", False), ("1990-02-30", True)],
    ids=["MM-DD_2월29일", "음력_2월30일"],
)
async def test_등록할_때_있는_날짜는_항목을_만든다(hass, date_str, lunar):
    # When
    result = await submit_user_step(hass, user_input(date_str, lunar=lunar))
    # Then
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_DATE] == date_str


async def test_옵션에서도_같은_기준으로_날짜를_검증한다(hass):
    # Given 등록된 기념일
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id="mom", data=user_input("1990-03-10"))
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {k: v for k, v in user_input("1990-02-30").items() if k != CONF_UID}
    # When 양력 2월 30일로 바꾸면
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    # Then
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DATE: "invalid_date"}
    # When 음력으로 바꾸면 있는 날짜
    options[CONF_LUNAR] = True
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    # Then
    assert result["type"] is FlowResultType.CREATE_ENTRY


# --- 미래 날짜 (#24) ---------------------------------------------------------

@pytest.fixture
async def kst_today(hass, freezer):
    """오늘을 한국 시간 2026-12-15 오전으로 고정한다."""
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2026, 12, 15, 9, 0, tzinfo=ZoneInfo("Asia/Seoul")))


@pytest.mark.parametrize(
    ("date_str", "lunar"),
    [("2026-12-16", False), ("2030-01-01", False), ("2026-11-08", True)],
    ids=["내일", "몇_년_뒤", "양력으로_내일인_음력"],
)
async def test_등록할_때_미래_날짜는_오류를_보여준다(hass, kst_today, date_str, lunar):
    # Given 오늘 2026-12-15 (음력 2026-11-08은 양력 2026-12-16)
    # When
    result = await submit_user_step(hass, user_input(date_str, lunar=lunar))
    # Then
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DATE: "future_date"}


@pytest.mark.parametrize(
    ("date_str", "lunar"),
    [("2026-12-15", False), ("2026-11-07", True), ("12-31", False)],
    ids=["오늘", "양력으로_오늘인_음력", "연도_없는_MM_DD는_해마다_오는_날"],
)
async def test_등록할_때_오늘이나_연도_없는_날짜는_받는다(hass, kst_today, date_str, lunar):
    # When
    result = await submit_user_step(hass, user_input(date_str, lunar=lunar))
    # Then
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_옵션에서도_미래_날짜는_오류를_보여준다(hass, kst_today):
    # Given 등록된 기념일
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id="mom", data=user_input("1990-03-10"))
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {k: v for k, v in user_input("2027-01-01").items() if k != CONF_UID}
    # When
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    # Then
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DATE: "future_date"}


async def test_이미_저장된_미래_날짜_항목은_날짜를_그대로_두면_옵션을_저장한다(hass, kst_today):
    # Given 검증이 생기기 전에 미래 날짜로 저장된 항목
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id="mom", data=user_input("2030-01-01"))
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {k: v for k, v in user_input("2030-01-01").items() if k != CONF_UID}
    options[CONF_NAME] = "새 이름"
    # When 이름만 바꾸면
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    # Then 저장된다
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_HA_시간대의_오늘은_UTC로_어제여도_받는다(hass, freezer):
    # Given HA 시간대 Asia/Seoul, 2026-12-15 00:30 KST(UTC로는 12-14)
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2026, 12, 15, 0, 30, tzinfo=ZoneInfo("Asia/Seoul")))
    # When 오늘을 등록하면
    result = await submit_user_step(hass, user_input("2026-12-15"))
    # Then
    assert result["type"] is FlowResultType.CREATE_ENTRY


# --- 세는 나이 옵션 -----------------------------------------------------------

def field_defaults(result):
    return {key.schema: key.default() for key in result["data_schema"].schema if key.default is not vol.UNDEFINED}


async def test_등록_화면의_세는_나이_기본값은_표시와_새해_첫날이다(hass):
    # When
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    # Then
    defaults = field_defaults(result)
    assert (defaults[CONF_SHOW_AGE], defaults[CONF_AGE_BASIS]) == (True, "new_year")


async def test_옵션에서_바꾼_세는_나이_설정이_센서에_반영된다(hass, freezer):
    # Given 2012-01-10생(음력 2011년), 오늘 2026-06-01, 옵션이 없던 기존 항목
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2026, 6, 1, 9, 0, tzinfo=ZoneInfo("Asia/Seoul")))
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id="mom", data=user_input("2012-01-10"))
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mom").attributes["korean_age"] == 15

    options = {k: v for k, v in user_input("2012-01-10").items() if k != CONF_UID}
    for changed, expected in (({CONF_AGE_BASIS: "seollal"}, 16), ({CONF_SHOW_AGE: False}, "-")):
        # When 옵션을 저장하면
        result = await hass.config_entries.options.async_init(entry.entry_id)
        await hass.config_entries.options.async_configure(result["flow_id"], options | changed)
        await hass.async_block_till_done()
        # Then
        assert hass.states.get("sensor.mom").attributes["korean_age"] == expected


async def test_옵션_화면을_다시_열면_저장한_세는_나이_설정이_기본값이다(hass):
    # Given 설날 기준, 표시 끔으로 저장한 항목
    saved = {CONF_AGE_BASIS: "seollal", CONF_SHOW_AGE: False}
    entry = MockConfigEntry(
        domain=DOMAIN, version=2, unique_id="mom", data=user_input("1990-03-10"), options=saved
    )
    entry.add_to_hass(hass)
    # When
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Then
    defaults = field_defaults(result)
    assert {key: defaults[key] for key in saved} == saved
