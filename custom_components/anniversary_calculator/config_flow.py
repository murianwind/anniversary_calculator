"""Config flow for Anniversary Calculator."""
import logging

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
import homeassistant.util.dt as dt_util

from .helpers import get_entry_config
from .calc import is_future_date, parse_anniversary_date
from .const import (
    DOMAIN,
    CONF_UID,
    CONF_NAME,
    CONF_DATE,
    CONF_TYPE,
    CONF_LUNAR,
    CONF_INTERCAL,
    ANNIV_TYPE,
)

_LOGGER = logging.getLogger(__name__)


_DATE_KEYS = (CONF_DATE, CONF_LUNAR, CONF_INTERCAL)


def _date_error(user_input: dict, saved: dict | None = None) -> str | None:
    """입력한 날짜의 오류 키. 등록과 옵션 화면이 같이 쓴다. 문제없으면 None.

    실제로 없는 날짜는 invalid_date, 첫날이 오늘보다 뒤인 날짜는 future_date.
    saved(옵션 화면의 저장된 설정)와 날짜·음력·윤달이 같으면 새로 입력한 날짜가
    아니므로, 검증이 생기기 전에 저장된 미래 날짜도 future_date로 막지 않는다.
    """
    lunar = user_input.get(CONF_LUNAR, False)
    intercalation = user_input.get(CONF_INTERCAL, False)
    parsed = parse_anniversary_date(user_input[CONF_DATE], lunar, intercalation)
    if parsed is None:
        return "invalid_date"
    if saved is not None and all(
        user_input.get(key, False) == saved.get(key, False) for key in _DATE_KEYS
    ):
        return None
    ymd, mmdd = parsed
    if is_future_date(ymd, mmdd, lunar, intercalation, dt_util.now().date()):
        return "future_date"
    return None


def _type_selector() -> selector.SelectSelector:
    """기념일 종류 선택지. 문구는 번역 파일의 selector.anniv_type에서 가져온다."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=list(ANNIV_TYPE),
            translation_key="anniv_type",
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


class AnniversaryConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Anniversary Calculator."""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return AnniversaryOptionsFlowHandler()

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if error := _date_error(user_input):
                errors[CONF_DATE] = error
            else:
                name: str = user_input[CONF_NAME]
                unique_id: str = user_input[CONF_UID]

                # 사용자가 입력한 고유 ID 중복 검사
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                _LOGGER.debug("unique_id: %s, title: %s", unique_id, name)
                return self.async_create_entry(title=name, data=user_input)

        return self._show_user_form(errors)

    @callback
    def _show_user_form(self, errors: dict | None = None):
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): str,
                vol.Required(CONF_UID): str,
                vol.Required(CONF_DATE): str,
                vol.Required(CONF_TYPE, default="anniversary"): _type_selector(),
                vol.Optional(CONF_LUNAR, default=False): selector.BooleanSelector(
                    selector.BooleanSelectorConfig()
                ),
                vol.Optional(CONF_INTERCAL, default=False): selector.BooleanSelector(
                    selector.BooleanSelectorConfig()
                ),
            }
        )

        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors or {}
        )


class AnniversaryOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Anniversary Calculator."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if error := _date_error(user_input, get_entry_config(self.config_entry)):
                errors[CONF_DATE] = error
            else:
                # 제목과 옵션을 한 번에 고쳐 업데이트 리스너(다시 불러오기)가 한 번만 돌게 한다.
                # 아래 async_create_entry가 저장할 옵션은 이미 같은 값이라 리스너를 다시 부르지 않는다.
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=user_input[CONF_NAME], options=user_input
                )
                return self.async_create_entry(title="", data=user_input)

        data = user_input if user_input is not None else get_entry_config(self.config_entry)

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=data.get(CONF_NAME)): str,
                vol.Required(CONF_DATE, default=data.get(CONF_DATE)): str,
                vol.Required(CONF_TYPE, default=data.get(CONF_TYPE, "anniversary")): _type_selector(),
                vol.Optional(CONF_LUNAR, default=data.get(CONF_LUNAR, False)): selector.BooleanSelector(
                    selector.BooleanSelectorConfig()
                ),
                vol.Optional(CONF_INTERCAL, default=data.get(CONF_INTERCAL, False)): selector.BooleanSelector(
                    selector.BooleanSelectorConfig()
                ),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
