"""설정·옵션 화면의 날짜 검증 명세."""
import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anniversary_calculator.const import (
    CONF_DATE,
    CONF_INTERCAL,
    CONF_LUNAR,
    CONF_NAME,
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
