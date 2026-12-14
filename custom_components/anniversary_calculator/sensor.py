"""
Anniversary sensor supporting the lunar calendar.
https://github.com/Murianwind/anniversary_calculator
"""

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import slugify
import homeassistant.util.dt as dt_util

from .calc import Anniversary, build_state
from .const import (
    DOMAIN,
    CONF_UID,
    CONF_NAME,
    CONF_DATE,
    CONF_TYPE,
    CONF_LUNAR,
    CONF_INTERCAL,
    MODEL,
    MANUFACT,
    ATTRIBUTION,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """통합 구성요소의 sensor 플랫폼 Entry 설정"""
    _LOGGER.debug(entry.data)

    date_str: str = entry.data.get(CONF_DATE)
    is_lunar: bool = entry.data.get(CONF_LUNAR)
    is_intercalation: bool = entry.data.get(CONF_INTERCAL)
    anniv_type: str = entry.data.get(CONF_TYPE)
    name: str = entry.data.get(CONF_NAME)
    unique_id: str = entry.data.get(CONF_UID)

    is_mmdd = False
    if dt_util.parse_date(date_str) is None:
        year_added = f"{dt_util.as_local(dt_util.utcnow()).date().year}-{date_str}"
        if dt_util.parse_date(year_added) is not None:
            date_str = year_added
            is_mmdd = True

    sensor = AnniversarySensor(entry, date_str, is_mmdd)

    async_add_entities([sensor])


class AnniversarySensor(RestoreEntity, SensorEntity):
    """Implementation of an Anniversary sensor."""

    def __init__(self, entry: ConfigEntry, date_str: str, is_mmdd: bool):
        """Initialize the sensor."""
        self._name = entry.data.get(CONF_NAME)
        # dt_util.parse_date는 이미 date 객체를 반환함
        self._date = dt_util.parse_date(date_str)
        self._lunar = entry.data.get(CONF_LUNAR)
        self._intercalation = entry.data.get(CONF_INTERCAL)
        self._type = entry.data.get(CONF_TYPE)
        self._unique_id = entry.data.get(CONF_UID)
        self._mmdd = is_mmdd
        self.entity_id = f"sensor.{slugify(self._unique_id)}"
        self._state = None
        self._attribute: dict = {}
        self.model = MODEL
        self.manufacturer = MANUFACT

    async def async_added_to_hass(self) -> None:
        """HA 재시작 시 직전 상태를 복원해 잠깐 unknown이 되는 현상 방지."""
        await super().async_added_to_hass()

        # 초기 상태 업데이트
        self._update_internal_state(None)

        last_state = await self.async_get_last_state()
        if last_state is not None and self._state is None:
            self._state = last_state.state

        # 자정마다 타이머 시작 (local time 기준 00:00:01)
        self.async_on_remove(
            async_track_time_change(
                self.hass, self.point_in_time_listener, hour=0, minute=0, second=1
            )
        )

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self._unique_id)},
            "name": self._name,
            "model": self.model,
            "manufacturer": self.manufacturer,
        }

    @property
    def attribution(self):
        return ATTRIBUTION

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def name(self):
        return self._name

    @property
    def state(self):
        return self._state

    @property
    def icon(self):
        icons = {
            'birth': 'mdi:calendar-star',
            'wedding': 'mdi:calendar-heart',
            'memorial': 'mdi:calendar-clock',
        }
        return icons.get(self._type, 'mdi:calendar-check')

    @property
    def extra_state_attributes(self):
        return self._attribute

    def _update_internal_state(self, time_date) -> None:
        if self._date is None:
            self._state = None
            self._attribute = {}
            return

        today = dt_util.as_local(dt_util.utcnow()).date()
        anniv = Anniversary(
            self._date, bool(self._lunar), bool(self._intercalation), self._mmdd
        )
        self._state, self._attribute = build_state(anniv, self._type, today)

    @callback
    def point_in_time_listener(self, _time_date) -> None:
        """자정마다 상태를 갱신."""
        self._update_internal_state(None)
        self.async_schedule_update_ha_state()
