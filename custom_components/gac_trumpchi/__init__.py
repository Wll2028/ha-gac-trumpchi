"""广汽传祺 ES9 车况集成（非官方，使用 App 的 X-Token 抓包凭证）。"""

from __future__ import annotations

import logging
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
API_URL = (
    "https://vehicle.gacmotor.com/gacmotor-vehicle-app/"
    "vehicleCondition/getVehicleStatus/mini"
)
SCAN_INTERVAL = timedelta(minutes=5)

AUTH_ERROR_CODES = {"30001", "30018", "30100"}

_LOGGER = logging.getLogger(__name__)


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
    """定时拉取 getVehicleStatus/mini。"""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.entry = entry
        self.state: dict[str, Any] = {}
        self.vin: str | None = None
        self.model: str | None = None
        self.device_info: DeviceInfo | None = None

    def _headers(self) -> dict[str, str]:
        d = self.entry.data
        return {
            "X-Token": d["x_token"],
            "Mobile": d["mobile"],
            "UserOneId": d["user_one_id"],
            "Content-Type": "application/json",
        }

    async def _async_update_data(self) -> dict[str, Any]:
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(
                API_URL,
                json={"isObtainCapability": 0},
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=25),
            ) as resp:
                body = await resp.json(content_type=None)
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"请求传祺接口失败: {err}") from err

        code = str(body.get("code"))
        if code != "0000":
            if code in AUTH_ERROR_CODES:
                raise ConfigEntryAuthFailed(
                    f"传祺凭证失效（{code}），请在集成选项里重新粘贴 X-Token / Mobile / UserOneId"
                )
            raise UpdateFailed(f"传祺接口返回错误 {code}: {body.get('msg')}")

        data = body.get("data") or {}
        results = data.get("results") or []
        if not results:
            raise UpdateFailed("传祺接口没有返回车况 results")

        payload = {"data": data, "result": results[0]}
        state = build_state(payload)
        self.state = state

        vin = data.get("vin")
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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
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
