"""广汽传祺 ES9 二进制传感器（门窗、充电、在线）。"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, GacTrumpchiCoordinator


@dataclass(frozen=True, kw_only=True)
class GacBinaryDescription(BinarySensorEntityDescription):
    value_key: str = ""


def _desc(key: str, name: str, device_class=None, icon=None) -> GacBinaryDescription:
    kwargs = {"key": key, "value_key": key, "name": name}
    if device_class:
        kwargs["device_class"] = device_class
    if icon:
        kwargs["icon"] = icon
    return GacBinaryDescription(**kwargs)


BINARIES: tuple[GacBinaryDescription, ...] = (
    _desc("online", "车辆在线", BinarySensorDeviceClass.CONNECTIVITY),
    _desc("charge_plug", "充电枪已插", BinarySensorDeviceClass.PLUG, "mdi:ev-plug-type2"),
    _desc("sunroof_open", "天窗开启", BinarySensorDeviceClass.OPENING),
    _desc("door_1_open", "车门 1", BinarySensorDeviceClass.DOOR),
    _desc("door_2_open", "车门 2", BinarySensorDeviceClass.DOOR),
    _desc("door_3_open", "车门 3", BinarySensorDeviceClass.DOOR),
    _desc("door_4_open", "车门 4", BinarySensorDeviceClass.DOOR),
    _desc("window_1_open", "车窗 1", BinarySensorDeviceClass.WINDOW),
    _desc("window_2_open", "车窗 2", BinarySensorDeviceClass.WINDOW),
    _desc("window_3_open", "车窗 3", BinarySensorDeviceClass.WINDOW),
    _desc("window_4_open", "车窗 4", BinarySensorDeviceClass.WINDOW),
    _desc("hatch_1_open", "后备箱", BinarySensorDeviceClass.OPENING),
    _desc("hatch_3_open", "前机舱盖", BinarySensorDeviceClass.OPENING),
)


class GacTrumpchiBinarySensor(
    CoordinatorEntity[GacTrumpchiCoordinator], BinarySensorEntity
):
    _attr_has_entity_name = True
    entity_description: GacBinaryDescription

    def __init__(
        self, coordinator: GacTrumpchiCoordinator, description: GacBinaryDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.vin}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self):
        value = self.coordinator.state.get(self.entity_description.value_key)
        if value is None:
            return None
        return bool(value)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: GacTrumpchiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(GacTrumpchiBinarySensor(coordinator, d) for d in BINARIES)
