"""Anniversary Sensor for Home Assistant"""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]


def get_entry_config(entry: ConfigEntry) -> dict:
    """등록할 때 저장한 data 위에 옵션 화면에서 바꾼 options를 덮은 설정값."""
    return {**entry.data, **entry.options}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    _LOGGER.debug("call async_setup_entry")
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    return True


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.debug("call async_unload_entry")
    return await hass.config_entries.async_unload_platforms(config_entry, PLATFORMS)


async def _async_update_options(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """옵션이 바뀌면 항목을 다시 불러온다. 센서는 data 위에 options를 덮어 읽는다."""
    _LOGGER.debug("call _async_update_options")
    await hass.config_entries.async_reload(config_entry.entry_id)
