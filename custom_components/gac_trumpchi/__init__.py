"""广汽传祺 ES9 车况集成（非官方）：手机号短信登录 + 车况轮询。"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

DOMAIN = "gac_trumpchi"
PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.DEVICE_TRACKER]

APP_BASE = "https://next.gacmotor.com/app/app-api"
SMS_URL = APP_BASE + "/sms/sendSmsCodeV2"
LOGIN_URL = APP_BASE + "/login/loginBySms"
REFRESH_URL = APP_BASE + "/login/refreshAt"
API_URL = (
    "https://vehicle.gacmotor.com/gacmotor-vehicle-app/"
    "vehicleCondition/getVehicleStatus/mini"
)

APP_ID = "8c4131ff-e326-43ea-b333-decb23936673"
SIG_KEY = "46856407-b211-4a10-9cb2-5a9b94361614"
API_SIGN_KEY = "a361588rt20dpol"
DEVICE_CODE = "73379a67-4c97-4f96-a64a-ecc2562ab61f"
DEVICE_ID = "170976fa8bbb831d2a6"
APP_VERSION = "6.2.4"

SCAN_INTERVAL = timedelta(minutes=5)
REFRESH_AHEAD_MS = 12 * 3600 * 1000

_LOGGER = logging.getLogger(__name__)


def signed_headers(token: str | None = None) -> dict[str, str]:
    """next.gacmotor.com App 接口的请求头（含 sig / api-sign）。"""
    t1 = int(time.time() * 1000)
    t2 = int(time.time() * 1000)
    nonce = random.randint(100000, 999999)
    sig = hashlib.md5(f"{t1}{nonce}{APP_ID}{SIG_KEY}".encode()).hexdigest()
    api_sign = hashlib.md5(f"{t2}{API_SIGN_KEY}".encode()).hexdigest().upper()
    headers = {
        "Accept": "application/json",
        "deviceCode": DEVICE_CODE,
        "current-time": str(t2),
        "deviceId": DEVICE_ID,
        "version": APP_VERSION,
        "nonce": str(nonce),
        "sig": sig,
        "platformNo": "Android",
        "osVersion": "12",
        "operateSystem": "android",
        "appId": APP_ID,
        "registrationID": DEVICE_ID,
        "api-sign": api_sign,
        "deviceModel": "ALN-AL80",
        "timestamp": str(t1),
        "Content-Type": "application/json; charset=UTF-8",
        "User-Agent": "okhttp/4.10.0",
    }
    if token:
        headers["appToken"] = token
        headers["token"] = token
        headers["Authorization"] = "Bearer " + token
    return headers


async def _read_json(resp: aiohttp.ClientResponse) -> dict:
    try:
        return await resp.json(content_type=None)
    except Exception:  # noqa: BLE001
        text = await resp.text(errors="replace")
        try:
            return json.loads(text)
        except Exception:  # noqa: BLE001
            return {}


async def async_send_sms(hass: HomeAssistant, phone: str) -> tuple[bool, str]:
    """发短信验证码（sendSmsCodeV2，明文 {"mobile": ...}）。"""
    session = async_get_clientsession(hass)
    try:
        async with session.post(
            SMS_URL,
            json={"mobile": phone},
            headers=signed_headers(),
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            body = await _read_json(resp)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("发送验证码失败: %s", err)
        return False, str(err)
    ok = str(body.get("resultCode")) == "0"
    return ok, str(body.get("resultMsg") or "")


async def async_login_by_sms(
    hass: HomeAssistant, phone: str, code: str
) -> tuple[dict[str, Any] | None, str]:
    """用短信验证码登录，返回要存入 config entry 的数据。"""
    session = async_get_clientsession(hass)
    payload = {"mobilePhone": phone, "registrationId": DEVICE_ID, "smsCode": code}
    try:
        async with session.post(
            LOGIN_URL,
            json=payload,
            headers=signed_headers(),
            timeout=aiohttp.ClientTimeout(total=25),
        ) as resp:
            body = await _read_json(resp)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("短信登录请求失败: %s", err)
        return None, str(err)

    if str(body.get("resultCode")) != "0":
        return None, str(body.get("resultMsg") or "登录失败")
    d = body.get("data") or {}
    if not d.get("accessToken") or not d.get("userOneId"):
        return None, str(body.get("resultMsg") or "登录失败：返回缺少 token")

    return {
        "phone": phone,
        "user_one_id": str(d.get("userOneId") or ""),
        "access_token": d["accessToken"],
        "refresh_token": d.get("refreshToken") or "",
        "expires_at": int(d.get("expiredTime") or 0),
    }, ""


def _first(seq: Any) -> dict:
    if isinstance(seq, list) and seq and isinstance(seq[0], dict):
        return seq[0]
    return {}


def _pct(value: Any) -> float | None:
    """把 0..1 的比例转成 0..100 的百分数。"""
    if isinstance(value, (int, float)):
        return round(value * 100, 1)
    return None


def build_state(payload: dict) -> dict[str, Any]:
    """把 getVehicleStatus/mini 的 data 归一化成扁平 dict。"""
    data = payload.get("data") or {}
    result = payload.get("result") or {}

    ov = _first(result.get("drivingOverviewAccessors"))
    bat = _first(result.get("batteryAccessors"))
    chg = _first(result.get("chargingAccessors"))
    charger = _first(result.get("chargerAccessors"))
    pos = _first(result.get("positionAccessors"))
    sunroof = _first(result.get("sunroofAccessors"))

    state: dict[str, Any] = {
        "online": data.get("online") == 1,
        "soc": _pct(ov.get("remainElectricityPercentage")),
        "ev_range": ov.get("remainEvVoyageCourse"),
        "total_range": ov.get("remainVoyageCourse"),
        "fuel_pct": _pct(ov.get("remainFuelPercentage")),
        "odometer": ov.get("totalVoyageCourse"),
        "ev_odometer": ov.get("evTotalOdometer"),
        "fuel_odometer": ov.get("fuelTotalOdometer"),
        "aux_voltage": bat.get("voltage"),
        "aux_temp": bat.get("temperature"),
        "charging_status": chg.get("chargingStatus"),
        "charge_plug": charger.get("chargePlug") == 1 or charger.get("plug") == 1,
        "sunroof_open": sunroof.get("openMode") not in (None, 0)
        or sunroof.get("raise") not in (None, 0),
        "latitude": pos.get("latitude"),
        "longitude": pos.get("longitude"),
    }

    for i, tyre in enumerate(result.get("tyreAccessors") or []):
        num = tyre.get("tyre", i + 1)
        state[f"tyre_p_{num}"] = tyre.get("pressure")
        state[f"tyre_t_{num}"] = tyre.get("temperature")

    for item in result.get("doorAccessors") or []:
        num = item.get("door")
        if num is not None:
            state[f"door_{num}_open"] = item.get("openMode") not in (None, 0)

    for item in result.get("windowAccessors") or []:
        num = item.get("window")
        if num is not None:
            state[f"window_{num}_open"] = item.get("openMode") not in (None, 0)

    for item in result.get("hatchAccessors") or []:
        num = item.get("hatch")
        if num is not None:
            state[f"hatch_{num}_open"] = item.get("openMode") not in (None, 0)

    ts = data.get("updateTime")
    if isinstance(ts, (int, float)) and ts > 0:
        state["update_time"] = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
    else:
        state["update_time"] = None

    return state


class GacTrumpchiCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """定时拉取 getVehicleStatus/mini；token 失效时用 refreshToken 自动续期。"""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.entry = entry
        self.state: dict[str, Any] = {}
        self.vin: str | None = None
        self.model: str | None = None
        self.device_info: DeviceInfo | None = None

    def _status_headers(self) -> dict[str, str]:
        d = self.entry.data
        return {
            "X-Token": d["access_token"],
            "Mobile": d["phone"],
            "UserOneId": d["user_one_id"],
            "Content-Type": "application/json",
        }

    async def _fetch_status(self) -> dict:
        session = async_get_clientsession(self.hass)
        async with session.post(
            API_URL,
            json={"isObtainCapability": 0},
            headers=self._status_headers(),
            timeout=aiohttp.ClientTimeout(total=25),
        ) as resp:
            return await _read_json(resp)

    async def _async_refresh_token(self) -> None:
        """用 refreshToken 换新 accessToken（refreshToken 会轮换，要保存）。"""
        rt = self.entry.data.get("refresh_token")
        if not rt:
            raise ConfigEntryAuthFailed("没有 refreshToken，请重新登录")
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(
                REFRESH_URL,
                json={"refreshToken": rt},
                headers=signed_headers(self.entry.data.get("access_token")),
                timeout=aiohttp.ClientTimeout(total=25),
            ) as resp:
                body = await _read_json(resp)
        except Exception as err:  # noqa: BLE001
            raise ConfigEntryAuthFailed(f"刷新 token 请求失败: {err}") from err

        if str(body.get("resultCode")) != "0":
            raise ConfigEntryAuthFailed(
                f"refreshToken 已失效（{body.get('resultMsg')}），请重新登录"
            )
        d = body.get("data") or {}
        if not d.get("accessToken"):
            raise ConfigEntryAuthFailed("刷新 token 返回缺少 accessToken")

        self.hass.config_entries.async_update_entry(
            self.entry,
            data={
                **self.entry.data,
                "access_token": d["accessToken"],
                "refresh_token": d.get("refreshToken") or rt,
                "expires_at": int(d.get("expiredTime") or 0),
            },
        )
        _LOGGER.debug("传祺 accessToken 已刷新")

    async def _async_update_data(self) -> dict[str, Any]:
        data = self.entry.data
        if not data.get("access_token"):
            raise ConfigEntryAuthFailed("请重新配置：用手机号短信验证码登录")

        expires_at = int(data.get("expires_at") or 0)
        if expires_at and expires_at - int(time.time() * 1000) < REFRESH_AHEAD_MS:
            await self._async_refresh_token()

        try:
            body = await self._fetch_status()
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"请求传祺接口失败: {err}") from err

        if str(body.get("code")) != "0000":
            # token 失效（曾观察到 90002「服务忙」）：刷新后重试一次
            await self._async_refresh_token()
            try:
                body = await self._fetch_status()
            except Exception as err:  # noqa: BLE001
                raise UpdateFailed(f"请求传祺接口失败: {err}") from err
            if str(body.get("code")) != "0000":
                raise ConfigEntryAuthFailed(
                    f"传祺接口错误 {body.get('code')}: {body.get('msg')}"
                )

        data_block = body.get("data") or {}
        results = data_block.get("results") or []
        if not results:
            raise UpdateFailed("传祺接口没有返回车况 results")

        payload = {"data": data_block, "result": results[0]}
        state = build_state(payload)
        self.state = state

        vin = data_block.get("vin")
        if vin and vin != self.vin:
            self.vin = vin
            self.model = results[0].get("model") or "ES9"
            self.device_info = DeviceInfo(
                identifiers={(DOMAIN, vin)},
                name="广汽传祺 ES9",
                manufacturer="广汽传祺",
                model=self.model,
                serial_number=vin,
            )
        return payload


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """v1（抓包凭证）→ v2（手机号登录）。旧数据需要重新登录。"""
    if entry.version < 2:
        hass.config_entries.async_update_entry(entry, version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not entry.data.get("access_token"):
        raise ConfigEntryAuthFailed("请重新配置：用手机号短信验证码登录")

    coordinator = GacTrumpchiCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unloaded
