"""HA 통합 규약(센서 값, 설정 흐름, 번역 파일)을 지키는지 명세."""
import json
from pathlib import Path

from homeassistant.components.sensor import SensorEntity

from custom_components.anniversary_calculator import config_flow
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
