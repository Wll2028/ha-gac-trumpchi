"""广汽传祺 ES9 车辆位置（device_tracker）。"""

from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, GacTrumpchiCoordinator


class GacTrumpchiTracker(CoordinatorEntity[GacTrumpchiCoordinator], TrackerEntity):
    _attr_has_entity_name = True
    _attr_name = "车辆位置"
    _attr_source_type = SourceType.GPS

    def __init__(self, coordinator: GacTrumpchiCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.vin}_location"
        self._attr_device_info = coordinator.device_info

    @property
    def latitude(self):
        return self.coordinator.state.get("latitude")

    @property
    def longitude(self):
        return self.coordinator.state.get("longitude")

    @property
    def extra_state_attributes(self):
        soc = self.coordinator.state.get("soc")
        return {"soc": soc} if soc is not None else {}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: GacTrumpchiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GacTrumpchiTracker(coordinator)])
