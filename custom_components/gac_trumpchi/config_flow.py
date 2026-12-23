"""配置流程：粘贴抓包得到的 X-Token / Mobile / UserOneId。"""

from __future__ import annotations

import hashlib
import logging

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import API_URL, AUTH_ERROR_CODES, DOMAIN

_LOGGER = logging.getLogger(__name__)

AUTH_KEYS = ("x_token", "mobile", "user_one_id")


def _schema(defaults: dict | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required("x_token", default=defaults.get("x_token", "")): str,
            vol.Required("mobile", default=defaults.get("mobile", "")): str,
            vol.Required("user_one_id", default=defaults.get("user_one_id", "")): str,
        }
    )


class GacTrumpchiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """广汽传祺 ES9 配置流程。"""

    VERSION = 1

    async def _probe(self, data: dict) -> str:
        """用这三个头调一次 mini 车况接口，返回 'ok' 或错误键。"""
        headers = {
            "X-Token": data["x_token"],
            "Mobile": data["mobile"],
            "UserOneId": data["user_one_id"],
            "Content-Type": "application/json",
        }
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(
                API_URL,
                json={"isObtainCapability": 0},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=25),
            ) as resp:
                body = await resp.json(content_type=None)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("传祺接口连接失败: %s", err)
            return "cannot_connect"

        code = str(body.get("code"))
        if code == "0000" and (body.get("data") or {}).get("results"):
            return "ok"
        if code in AUTH_ERROR_CODES or code == "0000":
            return "invalid_auth"
        _LOGGER.warning("传祺接口返回错误 %s: %s", code, body.get("msg"))
        return "unknown"

    @staticmethod
    def _clean(user_input: dict) -> dict:
        return {k: str(user_input.get(k, "")).strip() for k in AUTH_KEYS}

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        if user_input is not None:
            data = self._clean(user_input)
            result = await self._probe(data)
            if result == "ok":
                uid = hashlib.sha1(data["user_one_id"].encode()).hexdigest()[:16]
                await self.async_set_unique_id(uid)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="广汽传祺 ES9", data=data)
            errors["base"] = result

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input if user_input is not None else None),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors: dict[str, str] = {}
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if user_input is not None:
            data = self._clean(user_input)
            if await self._probe(data) == "ok":
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, **data}
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_schema(entry.data),
            errors=errors,
        )
