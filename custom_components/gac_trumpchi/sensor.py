"""广汽传祺 ES9 传感器实体。"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricPotential,
    UnitOfLength,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, GacTrumpchiCoordinator


@dataclass(frozen=True, kw_only=True)
class GacSensorDescription(SensorEntityDescription):
    value_key: str = ""


def _desc(key: str, name: str, **kwargs) -> GacSensorDescription:
    return GacSensorDescription(key=key, value_key=key, name=name, **kwargs)


SENSORS: tuple[GacSensorDescription, ...] = (
    _desc("soc", "电量", native_unit_of_measurement=PERCENTAGE,
          device_class=SensorDeviceClass.BATTERY, state_class=SensorStateClass.MEASUREMENT),
    _desc("ev_range", "纯电续航", native_unit_of_measurement=UnitOfLength.KILOMETERS,
          device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT),
    _desc("total_range", "综合续航", native_unit_of_measurement=UnitOfLength.KILOMETERS,
          device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT),
    _desc("fuel_pct", "剩余油量", native_unit_of_measurement=PERCENTAGE,
          state_class=SensorStateClass.MEASUREMENT),
    _desc("odometer", "总里程", native_unit_of_measurement=UnitOfLength.KILOMETERS,
          device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL_INCREASING),
    _desc("ev_odometer", "纯电里程", native_unit_of_measurement=UnitOfLength.KILOMETERS,
          device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL_INCREASING),
    _desc("fuel_odometer", "燃油里程", native_unit_of_measurement=UnitOfLength.KILOMETERS,
          device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL_INCREASING),
    _desc("tyre_p_1", "胎压 1", native_unit_of_measurement="kPa",
          device_class=SensorDeviceClass.PRESSURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_p_2", "胎压 2", native_unit_of_measurement="kPa",
          device_class=SensorDeviceClass.PRESSURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_p_3", "胎压 3", native_unit_of_measurement="kPa",
          device_class=SensorDeviceClass.PRESSURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_p_4", "胎压 4", native_unit_of_measurement="kPa",
          device_class=SensorDeviceClass.PRESSURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_t_1", "胎温 1", native_unit_of_measurement=UnitOfTemperature.CELSIUS,
          device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_t_2", "胎温 2", native_unit_of_measurement=UnitOfTemperature.CELSIUS,
          device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_t_3", "胎温 3", native_unit_of_measurement=UnitOfTemperature.CELSIUS,
          device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("tyre_t_4", "胎温 4", native_unit_of_measurement=UnitOfTemperature.CELSIUS,
          device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("aux_voltage", "12V 蓄电池电压", native_unit_of_measurement=UnitOfElectricPotential.VOLT,
          device_class=SensorDeviceClass.VOLTAGE, state_class=SensorStateClass.MEASUREMENT),
    _desc("aux_temp", "蓄电池温度", native_unit_of_measurement=UnitOfTemperature.CELSIUS,
          device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT),
    _desc("charging_status", "充电状态(原始值)", icon="mdi:ev-station"),
    _desc("update_time", "数据更新时间", device_class=SensorDeviceClass.TIMESTAMP),
)


class GacTrumpchiSensor(CoordinatorEntity[GacTrumpchiCoordinator], SensorEntity):
    """一个车况字段。"""

    _attr_has_entity_name = True
    entity_description: GacSensorDescription

    def __init__(
        self, coordinator: GacTrumpchiCoordinator, description: GacSensorDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.vin}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self):
        return self.coordinator.state.get(self.entity_description.value_key)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: GacTrumpchiCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(GacTrumpchiSensor(coordinator, d) for d in SENSORS)
