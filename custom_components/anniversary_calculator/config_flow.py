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
    CONF_SHOW_AGE,
    CONF_AGE_BASIS,
    ANNIV_TYPE,
    AGE_BASIS,
    AGE_BASIS_NEW_YEAR,
)

_LOGGER = logging.getLogger(__name__)


_DATE_KEYS = (CONF_DATE, CONF_LUNAR, CONF_INTERCAL)
_AGE_KEYS = (CONF_SHOW_AGE, CONF_AGE_BASIS)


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


def _dropdown(options: tuple[str, ...], translation_key: str) -> selector.SelectSelector:
    """번역되는 선택 목록. 문구는 번역 파일의 selector.<translation_key>에서 가져온다."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=list(options),
            translation_key=translation_key,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _detail_fields(data: dict) -> dict:
    """등록 화면과 옵션 화면이 같이 쓰는 종류·음력 입력칸. data 값이 기본값."""
    return {
        vol.Required(CONF_TYPE, default=data.get(CONF_TYPE, "anniversary")): _dropdown(
            ANNIV_TYPE, "anniv_type"
        ),
        vol.Optional(CONF_LUNAR, default=data.get(CONF_LUNAR, False)): selector.BooleanSelector(),
        vol.Optional(CONF_INTERCAL, default=data.get(CONF_INTERCAL, False)): selector.BooleanSelector(),
    }


def _age_schema(data: dict) -> vol.Schema:
    """생일에만 보여주는 세는 나이 화면. HA 화면은 같은 화면 안에서 칸을 숨길 수
    없으므로, 첫 화면에서 종류를 생일로 고르면 이 화면을 이어서 보여준다."""
    return vol.Schema(
        {
            vol.Optional(CONF_SHOW_AGE, default=data.get(CONF_SHOW_AGE, True)): selector.BooleanSelector(),
            vol.Required(
                CONF_AGE_BASIS, default=data.get(CONF_AGE_BASIS, AGE_BASIS_NEW_YEAR)
            ): _dropdown(AGE_BASIS, "korean_age_basis"),
        }
    )


def _is_birth(data: dict) -> bool:
    return data.get(CONF_TYPE) == "birth"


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
                # 생일은 세는 나이 화면을 거치므로, 그 화면에서 끊긴 흐름이 남아 있어도
                # 같은 고유 ID로 다시 등록할 수 있게 진행 중인 흐름으로 막지 않는다.
                # 한쪽이 항목을 만들면 HA가 같은 고유 ID로 진행 중인 다른 흐름을 끝낸다.
                await self.async_set_unique_id(unique_id, raise_on_progress=False)
                self._abort_if_unique_id_configured()

                _LOGGER.debug("unique_id: %s, title: %s", unique_id, name)
                self._data = user_input
                if _is_birth(user_input):
                    return await self.async_step_age()
                return self.async_create_entry(title=name, data=user_input)

        return self._show_user_form(errors)

    async def async_step_age(self, user_input=None):
        """생일이면 세는 나이 표시와 기준을 고른다."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._data[CONF_NAME], data=self._data | user_input
            )
        return self.async_show_form(step_id="age", data_schema=_age_schema({}))

    @callback
    def _show_user_form(self, errors: dict | None = None):
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): str,
                vol.Required(CONF_UID): str,
                vol.Required(CONF_DATE): str,
                **_detail_fields({}),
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
        saved = get_entry_config(self.config_entry)

        if user_input is not None:
            if error := _date_error(user_input, saved):
                errors[CONF_DATE] = error
            else:
                # 생일이 아니어도 예전 세는 나이 설정은 남겨, 다시 생일로 바꿀 때 기본값으로 쓴다.
                self._options = user_input | {k: saved[k] for k in _AGE_KEYS if k in saved}
                if _is_birth(user_input):
                    return await self.async_step_age()
                return self._save()

        data = user_input if user_input is not None else saved

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=data.get(CONF_NAME)): str,
                vol.Required(CONF_DATE, default=data.get(CONF_DATE)): str,
                **_detail_fields(data),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def async_step_age(self, user_input=None):
        """생일이면 세는 나이 표시와 기준을 고른다. 저장된 값이 기본값."""
        if user_input is not None:
            self._options |= user_input
            return self._save()
        return self.async_show_form(step_id="age", data_schema=_age_schema(self._options))

    def _save(self):
        # 제목과 옵션을 한 번에 고쳐 업데이트 리스너(다시 불러오기)가 한 번만 돌게 한다.
        # 아래 async_create_entry가 저장할 옵션은 이미 같은 값이라 리스너를 다시 부르지 않는다.
        self.hass.config_entries.async_update_entry(
            self.config_entry, title=self._options[CONF_NAME], options=self._options
        )
        return self.async_create_entry(title="", data=self._options)
