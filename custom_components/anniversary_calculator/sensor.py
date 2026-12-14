"""
Anniversary sensor supporting the lunar calendar.
https://github.com/Murianwind/anniversary_calculator
"""

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import slugify
import homeassistant.util.dt as dt_util

from .helpers import get_entry_config
from .calc import Anniversary, YMD, build_state, parse_anniversary_date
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
    config = get_entry_config(entry)
    _LOGGER.debug(config)

    date_str: str = config.get(CONF_DATE, "")
    is_lunar: bool = config.get(CONF_LUNAR)
    is_intercalation: bool = config.get(CONF_INTERCAL)
    anniv_type: str = config.get(CONF_TYPE)
    name: str = config.get(CONF_NAME)
    unique_id: str = config.get(CONF_UID)

    anniv_date: YMD | None = None
    is_mmdd = False
    # 검증 전에 저장된 "그 해에 없는 윤달" 항목도 평달로 계산되도록 윤달 검사는 끈다.
    parsed = parse_anniversary_date(
        date_str, bool(is_lunar), bool(is_intercalation), check_leap=False
    )
    if parsed is None:
        _LOGGER.error("Invalid anniversary date: %s", date_str)
    else:
        anniv_date, is_mmdd = parsed
        if is_mmdd:
            this_year = dt_util.as_local(dt_util.utcnow()).date().year
            anniv_date = anniv_date._replace(year=this_year)

    sensor = AnniversarySensor(entry, anniv_date, is_mmdd)

    async_add_entities([sensor])


class AnniversarySensor(SensorEntity):
    """Implementation of an Anniversary sensor."""

    def __init__(self, entry: ConfigEntry, anniv_date: YMD | None, is_mmdd: bool):
        """Initialize the sensor."""
        config = get_entry_config(entry)
        self._name = config.get(CONF_NAME)
        self._date = anniv_date
        self._lunar = config.get(CONF_LUNAR)
        self._intercalation = config.get(CONF_INTERCAL)
        self._type = config.get(CONF_TYPE)
        self._unique_id = config.get(CONF_UID)
        self._mmdd = is_mmdd
        self.entity_id = f"sensor.{slugify(self._unique_id)}"
        self._state = None
        self._attribute: dict = {}
        self.model = MODEL
        self.manufacturer = MANUFACT

    async def async_added_to_hass(self) -> None:
        """등록 직후 상태를 계산하고 자정 갱신을 건다."""
        await super().async_added_to_hass()

        # 초기 상태 업데이트
        self._update_internal_state(None)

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
