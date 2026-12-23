"""HA에 등록한 기념일 센서의 동작 명세."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import State
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
)

from custom_components.anniversary_calculator.const import (
    CONF_DATE,
    CONF_INTERCAL,
    CONF_LUNAR,
    CONF_NAME,
    CONF_TYPE,
    CONF_UID,
    DOMAIN,
)

KST = ZoneInfo("Asia/Seoul")


def make_entry(date_str: str, *, lunar=False, intercal=False, anniv_type="birth", uid="mom"):
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=uid,
        title="엄마 생일",
        data={
            CONF_NAME: "엄마 생일",
            CONF_UID: uid,
            CONF_DATE: date_str,
            CONF_TYPE: anniv_type,
            CONF_LUNAR: lunar,
            CONF_INTERCAL: intercal,
        },
    )


@pytest.fixture
async def kst_today(hass, freezer):
    """오늘을 한국 시간 2026-12-15 오전으로 고정한다."""
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2026, 12, 15, 9, 0, tzinfo=KST))


async def setup_entry(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_양력_생일을_등록하면_D_Day와_속성을_보여준다(hass, kst_today):
    # Given 1990-03-10 양력 생일
    entry = make_entry("1990-03-10")
    # When 통합을 설정하면
    await setup_entry(hass, entry)
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "85"
    assert state.attributes["upcoming_date"] == "2027-03-10"
    assert state.attributes["korean_age"] == 37


async def test_음력_기념일을_등록하면_음력_기준_D_Day를_보여준다(hass, kst_today):
    # Given 음력 1990-01-01
    entry = make_entry("1990-01-01", lunar=True)
    # When
    await setup_entry(hass, entry)
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "54"
    assert state.attributes["solar_date"] == "1990-01-27"


async def test_MM_DD로_등록하면_올해_연도로_해석한다(hass, kst_today):
    # Given 연도 없는 12-25
    entry = make_entry("12-25", anniv_type="anniversary")
    # When
    await setup_entry(hass, entry)
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "10"
    assert state.attributes["is_mmdd"] is True


async def test_자정이_지나면_D_Day가_하루_줄어든다(hass, kst_today, freezer):
    # Given 85일 남은 생일
    await setup_entry(hass, make_entry("1990-03-10"))
    # When 다음 날 자정 직후
    next_midnight = datetime(2026, 12, 16, 0, 0, 1, tzinfo=KST)
    freezer.move_to(next_midnight)
    async_fire_time_changed(hass, next_midnight)
    await hass.async_block_till_done()
    # Then
    assert hass.states.get("sensor.mom").state == "84"


async def test_음력_여부가_없는_항목은_양력으로_본다(hass, kst_today):
    # Given 음력·윤달 값이 저장되지 않은 항목
    data = dict(make_entry("1990-03-10").data)
    del data[CONF_LUNAR]
    del data[CONF_INTERCAL]
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id="mom", data=data)
    # When
    await setup_entry(hass, entry)
    # Then
    assert hass.states.get("sensor.mom").attributes["is_lunar"] is False


async def test_평년에도_양력_2월_29일_기념일_센서가_만들어진다(hass, kst_today):
    # Given 2000-02-29 양력 생일, 오늘 2026-12-15(평년)
    entry = make_entry("2000-02-29")
    # When
    await setup_entry(hass, entry)
    # Then 2027-02-28까지 75일
    state = hass.states.get("sensor.mom")
    assert state.state == "75"
    assert state.attributes["upcoming_date"] == "2027-02-28"


async def test_오늘이_2월_29일이어도_음력_기념일_센서가_갱신된다(hass, freezer):
    # Given 오늘 2028-02-29, 음력 1/1 기념일
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2028, 2, 29, 9, 0, tzinfo=KST))
    # When
    await setup_entry(hass, make_entry("1990-01-01", lunar=True))
    # Then 음력 2029-01-01 = 양력 2029-02-13
    state = hass.states.get("sensor.mom")
    assert state.state == "350"
    assert state.attributes["upcoming_date"] == "2029-02-13"


async def test_음력_변환에_실패하면_센서_상태는_알_수_없음이다(hass, freezer):
    # Given 음력 1990-01-01, 오늘 2050-06-01. 다음 설날(2051년)은 변환 범위 밖
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2050, 6, 1, 9, 0, tzinfo=KST))
    entry = make_entry("1990-01-01", lunar=True)
    # When
    await setup_entry(hass, entry)
    # Then D-Day 0(당일)이 아니라 알 수 없음
    state = hass.states.get("sensor.mom")
    assert state.state == "unknown"
    assert state.attributes["upcoming_date"] == "-"


async def test_음력_변환에_실패하면_재시작해도_직전_상태로_되돌리지_않는다(hass, freezer):
    # Given 직전 상태가 5로 저장돼 있고, 오늘 2050-06-01이라 다음 설날을 변환할 수 없다
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2050, 6, 1, 9, 0, tzinfo=KST))
    mock_restore_cache(hass, [State("sensor.mom", "5")])
    entry = make_entry("1990-01-01", lunar=True)
    # When HA가 시작되면
    await setup_entry(hass, entry)
    # Then 오래된 값 5가 아니라 알 수 없음
    assert hass.states.get("sensor.mom").state == "unknown"


async def test_평년에도_MM_DD_02_29로_등록한_기념일을_보여준다(hass, kst_today):
    # Given 연도 없는 02-29, 오늘 2026-12-15(평년)
    entry = make_entry("02-29", anniv_type="anniversary")
    # When
    await setup_entry(hass, entry)
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "75"
    assert state.attributes["upcoming_date"] == "2027-02-28"


async def test_음력_MM_DD로_등록하면_올해_연도로_해석한다(hass, kst_today):
    # Given 연도 없는 음력 02-30, 오늘 2026-12-15
    entry = make_entry("02-30", lunar=True, anniv_type="anniversary")
    # When
    await setup_entry(hass, entry)
    # Then 다음 음력 2월 30일(양력 2027-04-06)까지 112일
    state = hass.states.get("sensor.mom")
    assert state.state == "112"
    assert state.attributes["upcoming_date"] == "2027-04-06"


async def test_음력_2월_30일로_등록한_기념일을_보여준다(hass, kst_today):
    # Given 음력 1990-02-30
    entry = make_entry("1990-02-30", lunar=True)
    # When
    await setup_entry(hass, entry)
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "112"
    assert state.attributes["upcoming_date"] == "2027-04-06"


async def test_이미_저장된_없는_날짜는_상태를_비운다(hass, kst_today):
    # Given 검증이 없던 때 저장된 2024-13-45
    entry = make_entry("2024-13-45")
    # When
    await setup_entry(hass, entry)
    # Then
    assert hass.states.get("sensor.mom").state == "unknown"


async def test_이미_저장된_그_해에_없는_윤달은_평달로_계산한다(hass, kst_today):
    # Given 검증이 없던 때 저장된 음력 1990년 윤2월 1일(1990년에는 윤2월이 없다)
    entry = make_entry("1990-02-01", lunar=True, intercal=True)
    # When
    await setup_entry(hass, entry)
    # Then 비지 않고 평2월 1일로 계산(2027년 음력 2/1 = 양력 2027-03-08)
    state = hass.states.get("sensor.mom")
    assert state.state == "83"
    assert state.attributes["upcoming_date"] == "2027-03-08"


async def change_options(hass, entry, **changes):
    """옵션 화면에서 값을 바꿔 저장한다."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {k: v for k, v in entry.data.items() if k != CONF_UID}
    options.update(changes)
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    if result.get("step_id") == "age":
        # 생일이면 이어지는 세는 나이 화면은 저장된 값(기본값) 그대로 제출한다.
        result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    return result


async def test_옵션에서_날짜를_바꾸면_센서가_새_날짜로_계산한다(hass, kst_today):
    # Given 85일 남은 1990-03-10 생일
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    # When 옵션에서 1990-12-25로 바꾸면
    await change_options(hass, entry, **{CONF_DATE: "1990-12-25"})
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "10"
    assert state.attributes["upcoming_date"] == "2026-12-25"


async def test_옵션을_바꾸면_항목을_한_번만_다시_불러온다(hass, kst_today, monkeypatch):
    # Given 등록된 생일과 다시 불러오기 횟수 기록
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    reloads = []
    original_reload = hass.config_entries.async_reload

    async def counting_reload(entry_id):
        reloads.append(entry_id)
        return await original_reload(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", counting_reload)
    # When 옵션에서 이름은 그대로 두고 날짜만 바꾸면
    await change_options(hass, entry, **{CONF_DATE: "1990-12-25"})
    # Then 제목은 그대로이고 한 번만 다시 불러온다
    assert reloads == [entry.entry_id]
    assert entry.title == "엄마 생일"


async def test_옵션을_바꿔도_처음_등록한_값은_그대로_둔다(hass, kst_today):
    # Given 1990-03-10으로 등록한 생일
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    # When 옵션에서 1990-12-25로 바꾸면
    await change_options(hass, entry, **{CONF_DATE: "1990-12-25"})
    # Then 바뀐 값은 옵션에만 있다
    assert entry.data[CONF_DATE] == "1990-03-10"
    assert entry.options[CONF_DATE] == "1990-12-25"


async def test_옵션_화면을_다시_열면_바꾼_값을_보여준다(hass, kst_today):
    # Given 옵션에서 1990-12-25로 바꾼 생일
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    await change_options(hass, entry, **{CONF_DATE: "1990-12-25"})
    # When 옵션 화면을 다시 열면
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Then 날짜 기본값이 바꾼 값이다
    defaults = {str(key): key.default() for key in result["data_schema"].schema}
    assert defaults[CONF_DATE] == "1990-12-25"


async def test_등록값에_음력이_켜져_있어도_옵션에서_끄면_양력으로_계산한다(hass, kst_today):
    # Given 등록값(data)에 음력이 켜진 1990-03-10 (예전 방식으로 옵션이 data에 합쳐진 항목 포함)
    entry = make_entry("1990-03-10", lunar=True)
    await setup_entry(hass, entry)
    # When 옵션에서 음력을 끄면
    await change_options(hass, entry, **{CONF_LUNAR: False})
    # Then data에는 음력이 남아 있어도 옵션 값을 따라 양력 1990-03-10 기준으로 85일
    assert entry.data[CONF_LUNAR] is True
    state = hass.states.get("sensor.mom")
    assert state.state == "85"
    assert state.attributes["upcoming_date"] == "2027-03-10"


async def test_옵션에_없는_날짜를_넣으면_다시_불러오지_않는다(hass, kst_today, monkeypatch):
    # Given 등록된 생일과 다시 불러오기 횟수 기록
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    reloads = []
    monkeypatch.setattr(
        hass.config_entries, "async_reload", lambda entry_id: reloads.append(entry_id)
    )
    # When 옵션에서 없는 날짜를 넣으면
    result = await change_options(hass, entry, **{CONF_DATE: "2024-13-45"})
    # Then 오류만 보이고 다시 불러오지 않는다
    assert result["errors"] == {CONF_DATE: "invalid_date"}
    assert reloads == []
    assert hass.states.get("sensor.mom").state == "85"


async def test_옵션에서_이름을_바꾸면_항목_제목도_바뀐다(hass, kst_today):
    # Given "엄마 생일"로 등록한 항목
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    # When 옵션에서 이름을 "어머니 생신"으로 바꾸면
    await change_options(hass, entry, **{CONF_NAME: "어머니 생신"})
    # Then
    assert entry.title == "어머니 생신"


async def test_옵션에서_이름과_날짜를_함께_바꿔도_한_번만_다시_불러온다(hass, kst_today, monkeypatch):
    # Given 등록된 생일과 다시 불러오기 횟수 기록
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    reloads = []
    original_reload = hass.config_entries.async_reload

    async def counting_reload(entry_id):
        reloads.append(entry_id)
        return await original_reload(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", counting_reload)
    # When 옵션에서 이름과 날짜를 함께 바꾸면
    await change_options(hass, entry, **{CONF_NAME: "어머니 생신", CONF_DATE: "1990-12-25"})
    # Then
    assert reloads == [entry.entry_id]
    assert hass.states.get("sensor.mom").state == "10"


async def test_옵션을_바꾼_항목은_다시_시작해도_옵션_값으로_계산한다(hass, kst_today):
    # Given 옵션에서 1990-12-25로 바꾼 생일
    entry = make_entry("1990-03-10")
    await setup_entry(hass, entry)
    await change_options(hass, entry, **{CONF_DATE: "1990-12-25"})
    # When 항목을 내렸다가 다시 올리면(재시작)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Then
    state = hass.states.get("sensor.mom")
    assert state.state == "10"
    assert state.attributes["upcoming_date"] == "2026-12-25"


# --- 연도 없는 기념일과 새해 (#17) -------------------------------------------

async def test_새해가_되면_MM_DD_기념일의_양력_날짜도_새해_기준으로_바뀐다(hass, freezer):
    # Given 평년 2027-12-15에 연도 없는 02-29로 등록
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2027, 12, 15, 9, 0, tzinfo=KST))
    await setup_entry(hass, make_entry("02-29", anniv_type="anniversary"))
    assert hass.states.get("sensor.mom").attributes["solar_date"] == "2027-02-28"
    # When 재시작 없이 2028년(윤년) 첫 자정이 지나면
    new_year = datetime(2028, 1, 1, 0, 0, 1, tzinfo=KST)
    freezer.move_to(new_year)
    async_fire_time_changed(hass, new_year)
    await hass.async_block_till_done()
    # Then 올해 날짜는 2028-02-29
    state = hass.states.get("sensor.mom")
    assert state.attributes["solar_date"] == "2028-02-29"
    assert state.attributes["upcoming_date"] == "2028-02-29"


async def test_새해가_되면_음력_MM_DD_기념일의_음력_날짜도_새해_연도로_바뀐다(hass, freezer):
    # Given 2026-12-15에 연도 없는 음력 03-01로 등록
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2026, 12, 15, 9, 0, tzinfo=KST))
    await setup_entry(hass, make_entry("03-01", lunar=True, anniv_type="anniversary"))
    assert hass.states.get("sensor.mom").attributes["lunar_date"] == "2026-03-01"
    # When 재시작 없이 2027년 첫 자정이 지나면
    new_year = datetime(2027, 1, 1, 0, 0, 1, tzinfo=KST)
    freezer.move_to(new_year)
    async_fire_time_changed(hass, new_year)
    await hass.async_block_till_done()
    # Then
    assert hass.states.get("sensor.mom").attributes["lunar_date"] == "2027-03-01"


async def test_윤년에_등록한_MM_DD_02_29는_평년이_되면_2월_28일로_바뀐다(hass, freezer):
    # Given 윤년 2028-12-15에 연도 없는 02-29로 등록
    await hass.config.async_set_time_zone("Asia/Seoul")
    freezer.move_to(datetime(2028, 12, 15, 9, 0, tzinfo=KST))
    await setup_entry(hass, make_entry("02-29", anniv_type="anniversary"))
    assert hass.states.get("sensor.mom").attributes["solar_date"] == "2028-02-29"
    # When 재시작 없이 2029년(평년) 첫 자정이 지나면
    new_year = datetime(2029, 1, 1, 0, 0, 1, tzinfo=KST)
    freezer.move_to(new_year)
    async_fire_time_changed(hass, new_year)
    await hass.async_block_till_done()
    # Then
    state = hass.states.get("sensor.mom")
    assert state.attributes["solar_date"] == "2029-02-28"
    assert state.attributes["upcoming_date"] == "2029-02-28"
