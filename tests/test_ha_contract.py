"""HA 통합 규약(센서 값, 설정 흐름, 번역 파일)을 지키는지 명세."""
import json
from pathlib import Path

from homeassistant import config_entries
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers import selector
from pytest_homeassistant.common import MockConfigEntry

from custom_components.anniversary_calculator import config_flow
from custom_components.anniversary_calculator.const import ANNIV_TYPE, CONF_TYPE, DOMAIN
from custom_components.anniversary_calculator.sensor import AnniversarySensor

TRANSLATIONS = Path(config_flow.__file__).parent / "translations"


def _key_paths(node, prefix=()):
    """번역 JSON의 키 경로 목록. 값(문구)은 비교하지 않는다."""
    if isinstance(node, dict):
        return {path for key, value in node.items() for path in _key_paths(value, (*prefix, key))}
    return {prefix}


def test_센서는_state를_재정의하지_않고_native_value로_값을_준다():
    # Given / When AnniversarySensor 클래스
    # Then HA SensorEntity의 state 처리(단위·값 변환)를 그대로 쓴다
    assert AnniversarySensor.state is SensorEntity.state


def test_설정_흐름은_더_이상_쓰지_않는_CONNECTION_CLASS를_두지_않는다():
    assert "CONNECTION_CLASS" not in vars(config_flow.AnniversaryConfigFlow)


def test_옵션_흐름은_인자_없이_만든다():
    # Given / When HA가 config_entry를 직접 넣어 주므로
    handler = config_flow.AnniversaryOptionsFlowHandler()
    # Then
    assert isinstance(handler, config_flow.AnniversaryOptionsFlowHandler)


def test_영어_번역_파일은_한국어와_같은_키를_가진다():
    # Given 한국어 번역 파일
    ko = json.loads((TRANSLATIONS / "ko.json").read_text(encoding="utf-8"))
    # When 영어 번역 파일을 읽으면
    en = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
    # Then 같은 키 구조다
    assert _key_paths(en) == _key_paths(ko)


def test_기념일_종류_선택지는_두_언어_번역_파일에_모두_있다():
    # Given 기념일 종류 키
    for lang in ("ko", "en"):
        # When 번역 파일의 선택지 문구를 읽으면
        data = json.loads((TRANSLATIONS / f"{lang}.json").read_text(encoding="utf-8"))
        options = data["selector"]["anniv_type"]["options"]
        # Then 키가 같다
        assert set(options) == set(ANNIV_TYPE), lang


async def test_등록_화면의_기념일_종류는_번역되는_선택지로_보여준다(hass):
    # When 등록 화면을 열면
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    # Then 기념일 종류는 번역 키를 쓰는 선택지다
    field = next(v for k, v in result["data_schema"].schema.items() if k == CONF_TYPE)
    assert isinstance(field, selector.SelectSelector)
    assert field.config["translation_key"] == "anniv_type"
    assert field.config["options"] == list(ANNIV_TYPE)


async def test_옵션_화면의_기념일_종류도_번역되는_선택지이고_저장된_값이_기본값이다(hass):
    # Given 생일로 저장된 항목
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id="mom",
        data={
            "anniv_name": "엄마 생일",
            "anniv_uid": "mom",
            "anniv_date": "1990-03-10",
            CONF_TYPE: "birth",
            "lunar": False,
            "intercalation": False,
        },
    )
    entry.add_to_hass(hass)
    # When 옵션 화면을 열면
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Then
    key, field = next((k, v) for k, v in result["data_schema"].schema.items() if k == CONF_TYPE)
    assert isinstance(field, selector.SelectSelector)
    assert field.config["translation_key"] == "anniv_type"
    assert key.default() == "birth"


def test_기념일_종류는_키만_두고_문구는_번역_파일에서만_관리한다():
    # Given / When 기념일 종류 상수
    # Then 문구를 담지 않은 키 튜플이라 화면 문구와 따로 놀지 않는다(#34)
    assert ANNIV_TYPE == ("anniversary", "birth", "memorial", "wedding", "etc")


def test_README의_HACS_검색어는_hacs_json의_이름과_같다():
    # Given hacs.json의 이름
    root = Path(__file__).parent.parent
    name = json.loads((root / "hacs.json").read_text(encoding="utf-8"))["name"]
    # When README의 HACS 검색 안내를 읽으면
    readme = (root / "README.md").read_text(encoding="utf-8")
    searched = [line for line in readme.splitlines() if "검색하여 설치" in line]
    # Then 안내한 검색어가 hacs.json 이름 그대로다(#35)
    assert searched and all(f"`{name}` 검색" in line for line in searched), searched


def test_세는_나이_문구는_생일에만_나오는_세는_나이_화면에_있다():
    for lang in ("ko", "en"):
        # Given / When 번역 파일
        data = json.loads((TRANSLATIONS / f"{lang}.json").read_text(encoding="utf-8"))
        first = (data["config"]["step"]["user"]["data"], data["options"]["step"]["init"]["data"])
        age = (data["config"]["step"]["age"]["data"], data["options"]["step"]["age"]["data"])
        # Then 첫 화면에는 없고 세는 나이 화면에만 있다
        assert all("show_korean_age" not in step and "korean_age_basis" not in step for step in first), lang
        assert all(set(step) == {"show_korean_age", "korean_age_basis"} for step in age), lang
