"""테스트 공통 준비."""
import pytest

from custom_components.anniversary_calculator import calc


@pytest.fixture(autouse=True)
def reset_lunar_log_history():
    """음력 보정·변환 실패 경고를 한 번만 남기는 기록을 테스트마다 비운다."""
    calc._LOGGED_LUNAR_ISSUES.clear()
    yield
    calc._LOGGED_LUNAR_ISSUES.clear()
