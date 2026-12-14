"""설정 항목을 읽는 공용 함수."""
from homeassistant.config_entries import ConfigEntry


def get_entry_config(entry: ConfigEntry) -> dict:
    """등록할 때 저장한 data 위에 옵션 화면에서 바꾼 options를 덮은 설정값."""
    return {**entry.data, **entry.options}
