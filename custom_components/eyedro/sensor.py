"""Sensor platform for Eyedro."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import AggregateReading, ChannelReading, format_host_for_url
from .const import (
    DEFAULT_NAME,
    DEVICE_TYPE_ELECTRICITY,
    DEVICE_TYPE_FLOW,
    DEVICE_TYPE_TEMPERATURE,
    DOMAIN,
    FLOW_UNIT_CUBIC_FOOT,
    FLOW_UNIT_GALLON,
    OPT_CHANNEL_NAME,
)
from .coordinator import EyedroCoordinator
from .flow import pulse_volume
from .identity import stable_device_id


@dataclass(frozen=True, kw_only=True)
class EyedroChannelDescription(SensorEntityDescription):
    """Description for a per-channel sensor."""

    value_fn: Callable[[ChannelReading], float]


# Per-channel values match the Node-RED flow shared in the community
# thread (PF ratio, V, A, kW), with two unit choices made for Home
# Assistant: power in W instead of kW, and power factor in % instead of
# a 0-1 ratio (the YAML average power factor is also %). Home Assistant
# can display either in the other unit from the entity settings.
CHANNEL_DESCRIPTIONS: tuple[EyedroChannelDescription, ...] = (
    EyedroChannelDescription(
        key="power",
        name="Power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.power_w,
    ),
    EyedroChannelDescription(
        key="voltage",
        name="Voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=1,
        value_fn=lambda reading: reading.voltage_v,
    ),
    EyedroChannelDescription(
        key="current",
        name="Current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=2,
        value_fn=lambda reading: reading.current_a,
    ),
    EyedroChannelDescription(
        key="power_factor",
        name="Power factor",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=1,
        value_fn=lambda reading: reading.power_factor * 100.0,
    ),
)


@dataclass(frozen=True, kw_only=True)
class EyedroAggregateDescription(SensorEntityDescription):
    """Description for a whole-device aggregate sensor."""

    value_fn: Callable[[AggregateReading], float]


# The aggregate entities from the community YAML workaround, generalised
# from its hard-coded 2 channels to any channel count. Total power is in
# W here where the YAML used kW (1.92 kW = 1920 W); Home Assistant can
# show it in kW from the entity settings if preferred.
AGGREGATE_DESCRIPTIONS: tuple[EyedroAggregateDescription, ...] = (
    EyedroAggregateDescription(
        key="total_power",
        name="Total power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=0,
        value_fn=lambda aggregate: aggregate.total_power_w,
    ),
    EyedroAggregateDescription(
        key="total_current",
        name="Total current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=2,
        value_fn=lambda aggregate: aggregate.total_current_a,
    ),
    EyedroAggregateDescription(
        key="average_voltage",
        name="Average voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=1,
        value_fn=lambda aggregate: aggregate.average_voltage_v,
    ),
    EyedroAggregateDescription(
        key="average_power_factor",
        name="Average power factor",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=2,
        value_fn=lambda aggregate: aggregate.average_power_factor_percent,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Eyedro sensors for the entry's device type.

    Electricity entries get the full channel/aggregate/energy/cost
    set. Temperature entries get one temperature sensor per row.
    Flow entries get a pulse-count sensor per row, plus volume and
    flow-rate sensors when pulses-per-unit is set in options.
    Electricity-only entities never appear on the other types.
    """
    coordinator: EyedroCoordinator = hass.data[DOMAIN][entry.entry_id]
    known_channels: set[int] = set()

    def _channel_entities(index: int) -> list[SensorEntity]:
        if coordinator.device_type == DEVICE_TYPE_TEMPERATURE:
            return [EyedroTemperatureSensor(coordinator, entry, index)]
        if coordinator.device_type == DEVICE_TYPE_FLOW:
            entities: list[SensorEntity] = [
                EyedroFlowSensor(coordinator, entry, index, kind="pulses")
            ]
            # Volume/rate exist only when the user told us what one
            # pulse means — no invented conversion, no dead entities.
            if coordinator.pulses_per_unit > 0:
                entities.append(
                    EyedroFlowSensor(
                        coordinator, entry, index, kind="volume"
                    )
                )
                entities.append(
                    EyedroFlowSensor(coordinator, entry, index, kind="rate")
                )
            return entities
        return [
            EyedroChannelSensor(coordinator, entry, index, description)
            for description in CHANNEL_DESCRIPTIONS
        ]

    @callback
    def _add_new_channels() -> None:
        if not coordinator.data:
            return
        new_entities: list[SensorEntity] = []
        for index in range(len(coordinator.data)):
            if index in known_channels:
                continue
            known_channels.add(index)
            new_entities.extend(_channel_entities(index))
        if new_entities:
            async_add_entities(new_entities)

    _add_new_channels()
    if coordinator.device_type == DEVICE_TYPE_ELECTRICITY:
        async_add_entities(
            [
                *(
                    EyedroAggregateSensor(coordinator, entry, description)
                    for description in AGGREGATE_DESCRIPTIONS
                ),
                EyedroEnergySensor(coordinator, entry, kind="imported"),
                EyedroEnergySensor(coordinator, entry, kind="exported"),
                EyedroEnergySensor(coordinator, entry, kind="total"),
                EyedroLastUpdateSensor(coordinator, entry),
                # Cost sensors exist only when the user set a price in
                # options — no dead entities for everyone else. Setting
                # a price reloads the entry and creates them.
                *(
                    [
                        EyedroCostSensor(
                            coordinator, entry, kind="per_hour"
                        ),
                        EyedroCostSensor(coordinator, entry, kind="today"),
                        EyedroCostSensor(coordinator, entry, kind="month"),
                        EyedroCostSensor(
                            coordinator, entry, kind="current_rate"
                        ),
                    ]
                    if coordinator.cost.enabled
                    else []
                ),
            ]
        )
    else:
        async_add_entities([EyedroLastUpdateSensor(coordinator, entry)])
    entry.async_on_unload(coordinator.async_add_listener(_add_new_channels))


_DEVICE_MODELS = {
    DEVICE_TYPE_ELECTRICITY: "Energy Monitor",
    DEVICE_TYPE_TEMPERATURE: "Temperature Monitor",
    DEVICE_TYPE_FLOW: "Flow Meter",
}


def _channel_label(entry: ConfigEntry, channel_index: int) -> str:
    """Display label for a sensor row: user channel name or "Channel N".

    Optional user channel name (options), the local equivalent of
    MyEyedro cloud alias naming. Only the display name changes:
    unique IDs never move, and the entity registry keeps existing
    entity IDs, so history/automations survive a rename.
    """
    custom = (
        entry.options.get(OPT_CHANNEL_NAME.format(channel_index + 1)) or ""
    ).strip()
    return custom or f"Channel {channel_index + 1}"


class EyedroBaseSensor(CoordinatorEntity[EyedroCoordinator], SensorEntity):
    """Common device grouping for Eyedro entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EyedroCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._device_id = stable_device_id(
            entry.data, entry.unique_id, entry.entry_id
        )
        name = entry.data.get(CONF_NAME, DEFAULT_NAME)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=name,
            manufacturer="Eyedro",
            model=_DEVICE_MODELS.get(
                coordinator.device_type, "Energy Monitor"
            ),
            configuration_url=(
                f"http://{format_host_for_url(entry.data[CONF_HOST])}"
                f":{entry.data[CONF_PORT]}"
            ),
        )


class EyedroChannelSensor(EyedroBaseSensor):
    """One measurement from one current sensor (channel)."""

    entity_description: EyedroChannelDescription

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        channel_index: int,
        description: EyedroChannelDescription,
    ) -> None:
        super().__init__(coordinator, entry)
        self.entity_description = description
        self._channel_index = channel_index
        self._attr_unique_id = (
            f"{self._device_id}_channel_{channel_index + 1}_{description.key}"
        )
        label = _channel_label(entry, channel_index)
        self._attr_name = f"{label} {description.name}"

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.data is not None
            and self._channel_index < len(self.coordinator.data)
        )

    @property
    def native_value(self) -> float | None:
        if not self.available:
            return None
        reading = self.coordinator.data[self._channel_index]
        return self.entity_description.value_fn(reading)


class EyedroTemperatureSensor(EyedroBaseSensor):
    """One temperature sensor row, in °C (HA converts for display)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        channel_index: int,
    ) -> None:
        super().__init__(coordinator, entry)
        self._channel_index = channel_index
        self._attr_unique_id = (
            f"{self._device_id}_channel_{channel_index + 1}_temperature"
        )
        label = _channel_label(entry, channel_index)
        self._attr_name = f"{label} Temperature"

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.data is not None
            and self._channel_index < len(self.coordinator.data)
        )

    @property
    def native_value(self) -> float | None:
        if not self.available:
            return None
        return self.coordinator.data[self._channel_index].temperature_c


# Flow unit choices (options) mapped to HA units. Volume and rate
# always use the same base unit the user picked.
_FLOW_VOLUME_UNITS = {
    FLOW_UNIT_GALLON: UnitOfVolume.GALLONS,
    FLOW_UNIT_CUBIC_FOOT: UnitOfVolume.CUBIC_FEET,
}
_FLOW_RATE_UNITS = {
    FLOW_UNIT_GALLON: UnitOfVolumeFlowRate.GALLONS_PER_MINUTE,
    FLOW_UNIT_CUBIC_FOOT: UnitOfVolumeFlowRate.CUBIC_FEET_PER_MINUTE,
}


class EyedroFlowSensor(EyedroBaseSensor):
    """One flow sensor row: pulse count, volume, or flow rate.

    Pulse count is the device's cumulative count since its last
    reset, ``total_increasing`` so statistics treat a reset
    correctly. Volume is count / pulses-per-unit (user option),
    also ``total_increasing``. Flow rate is derived from the pulse
    delta between polls (see flow.py): unknown — not zero, not
    invented — on the first poll, after a reset, and after a gap.
    """

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        channel_index: int,
        *,
        kind: str,
    ) -> None:
        super().__init__(coordinator, entry)
        if kind not in ("pulses", "volume", "rate"):
            raise ValueError(f"unknown flow kind: {kind}")
        self._kind = kind
        self._channel_index = channel_index
        label = _channel_label(entry, channel_index)
        if kind == "pulses":
            self._attr_name = f"{label} Pulse count"
            self._attr_unique_id = (
                f"{self._device_id}_channel_{channel_index + 1}_pulse_count"
            )
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            self._attr_native_unit_of_measurement = "pulses"
            self._attr_suggested_display_precision = 0
        elif kind == "volume":
            self._attr_name = f"{label} Volume"
            self._attr_unique_id = (
                f"{self._device_id}_channel_{channel_index + 1}_volume"
            )
            self._attr_device_class = SensorDeviceClass.VOLUME
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            self._attr_native_unit_of_measurement = _FLOW_VOLUME_UNITS.get(
                coordinator.flow_unit, UnitOfVolume.LITERS
            )
            self._attr_suggested_display_precision = 2
        else:
            self._attr_name = f"{label} Flow rate"
            self._attr_unique_id = (
                f"{self._device_id}_channel_{channel_index + 1}_flow_rate"
            )
            self._attr_device_class = SensorDeviceClass.VOLUME_FLOW_RATE
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_native_unit_of_measurement = _FLOW_RATE_UNITS.get(
                coordinator.flow_unit, UnitOfVolumeFlowRate.LITERS_PER_MINUTE
            )
            self._attr_suggested_display_precision = 2

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.data is not None
            and self._channel_index < len(self.coordinator.data)
        )

    @property
    def native_value(self) -> float | int | None:
        if not self.available:
            return None
        pulse_count = self.coordinator.data[
            self._channel_index
        ].pulse_count
        if self._kind == "pulses":
            return pulse_count
        if self._kind == "volume":
            return pulse_volume(
                pulse_count, self.coordinator.pulses_per_unit
            )
        return self.coordinator.flow_rate_per_minute(self._channel_index)


class EyedroAggregateSensor(EyedroBaseSensor):
    """A whole-device aggregate: total power/current, average V/PF."""

    entity_description: EyedroAggregateDescription

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        description: EyedroAggregateDescription,
    ) -> None:
        super().__init__(coordinator, entry)
        self.entity_description = description
        # Prefix with the stable device_id, not the current address, so
        # Reconfigure keeps the same entity registry entries and history.
        self._attr_unique_id = f"{self._device_id}_{description.key}"
        self._attr_name = description.name

    @property
    def native_value(self) -> float | None:
        if not self.coordinator.last_update_success:
            return None
        aggregate = self.coordinator.aggregates
        if aggregate is None:
            return None
        return self.entity_description.value_fn(aggregate)


class EyedroEnergySensor(EyedroBaseSensor, RestoreSensor):
    """Imported, exported, or net total energy, from total power.

    Imported/exported only increase (``total_increasing``) and are the
    Energy-dashboard pair. Total energy is the YAML workaround's
    Riemann-sum sensor: signed (net) energy, so it falls while
    exporting and must be ``total``, not ``total_increasing``.

    Totals restore across Home Assistant restarts. Offline gaps are not
    counted (see energy.py).
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        *,
        kind: str,
    ) -> None:
        super().__init__(coordinator, entry)
        if kind not in ("imported", "exported", "total"):
            raise ValueError(f"unknown energy kind: {kind}")
        self._kind = kind
        if kind == "total":
            self._attr_name = "Total energy"
            self._attr_unique_id = f"{self._device_id}_total_energy"
            self._attr_state_class = SensorStateClass.TOTAL
            # The YAML Riemann sensor used round: 2. Display rounds to
            # 2 decimals here too; the stored value keeps full precision.
            self._attr_suggested_display_precision = 2
        else:
            self._attr_name = f"Energy {kind}"
            self._attr_unique_id = f"{self._device_id}_energy_{kind}"
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            self._attr_suggested_display_precision = 3

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last_state = await self.async_get_last_sensor_data()
        if last_state is not None and last_state.native_value is not None:
            try:
                value = float(last_state.native_value)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                value = None
            if value is not None:
                if self._kind == "imported":
                    self.coordinator.energy.restore(imported_kwh=value)
                elif self._kind == "exported":
                    self.coordinator.energy.restore(exported_kwh=value)
                else:
                    self.coordinator.energy.restore(net_kwh=value)

    @property
    def available(self) -> bool:
        # Unavailable while the device is unreachable, like every other
        # entity here. The total itself is preserved and resumes from
        # where it left off; the outage is not counted as energy.
        return self.coordinator.last_update_success

    @property
    def native_value(self) -> float:
        energy = self.coordinator.energy
        if self._kind == "imported":
            return energy.imported_kwh
        if self._kind == "exported":
            return energy.exported_kwh
        return energy.net_kwh


class EyedroLastUpdateSensor(EyedroBaseSensor):
    """When the device last answered successfully (diagnostic).

    The one diagnostic entity, on purpose: when readings look stuck,
    this answers "is it the device or is it just steady?" at a glance,
    without opening logs. A separate connection-status entity would
    only duplicate the unavailable state every other entity already
    shows, so there isn't one.

    Always available, even while the device is unreachable — that is
    exactly when it matters. Its value simply stops advancing.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, coordinator: EyedroCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_name = "Last successful update"
        self._attr_unique_id = f"{self._device_id}_last_successful_update"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.last_success_time


class EyedroCostSensor(EyedroBaseSensor, RestoreSensor):
    """Local cost from the user's price per kWh (options).

    The local equivalent of the MyEyedro cloud bill view. Kinds:
    ``per_hour`` (current rate from total power), ``today`` and
    ``month`` (accumulated, resetting at local midnight / billing
    cycle start, restored across restarts — see cost.py), and
    ``current_rate`` (price per kWh in effect now under the plan,
    including tax/fees percent, for cards/automations and as an
    Energy-dashboard price entity). Currency is
    Home Assistant's configured currency; the integration itself is
    currency-agnostic, it only multiplies kWh by the user's price.
    """

    _attr_suggested_display_precision = 2

    def __init__(
        self,
        coordinator: EyedroCoordinator,
        entry: ConfigEntry,
        *,
        kind: str,
    ) -> None:
        super().__init__(coordinator, entry)
        if kind not in ("per_hour", "today", "month", "current_rate"):
            raise ValueError(f"unknown cost kind: {kind}")
        self._kind = kind
        currency = getattr(
            getattr(coordinator.hass, "config", None), "currency", None
        )
        if kind == "current_rate":
            self._attr_name = "Current rate"
            self._attr_unique_id = f"{self._device_id}_current_rate"
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_native_unit_of_measurement = (
                f"{currency}/kWh" if currency else "currency/kWh"
            )
            self._attr_suggested_display_precision = 4
        elif kind == "per_hour":
            self._attr_name = "Cost per hour"
            self._attr_unique_id = f"{self._device_id}_cost_per_hour"
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_native_unit_of_measurement = (
                f"{currency}/h" if currency else "currency/h"
            )
        else:
            self._attr_name = (
                "Cost today" if kind == "today" else "Cost this month"
            )
            self._attr_unique_id = f"{self._device_id}_cost_{kind}"
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_state_class = SensorStateClass.TOTAL
            self._attr_native_unit_of_measurement = currency

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._kind in ("per_hour", "current_rate"):
            return
        last_state = await self.async_get_last_state()
        if last_state is None:
            return
        try:
            value = float(last_state.state)
        except (TypeError, ValueError):
            return
        attrs = last_state.attributes or {}
        period = attrs.get("period")
        now = dt_util.now()
        if self._kind == "today":
            self.coordinator.cost.restore(
                cost_today=value,
                day_key=period,
                daily_charge_applied=bool(
                    attrs.get("daily_charge_applied")
                ),
                now=now,
            )
        else:
            try:
                tier_used = float(attrs.get("tier_kwh_used"))
            except (TypeError, ValueError):
                tier_used = None
            self.coordinator.cost.restore(
                cost_month=value,
                month_key=period,
                tier_kwh_used=tier_used,
                now=now,
            )

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def native_value(self) -> float | None:
        cost = self.coordinator.cost
        if self._kind == "current_rate":
            return cost.current_rate(dt_util.now())
        if self._kind == "per_hour":
            total_power = self.coordinator.total_power_w
            if total_power is None:
                return None
            return cost.cost_per_hour(total_power, dt_util.now())
        return cost.cost_today if self._kind == "today" else cost.cost_month

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        cost = self.coordinator.cost
        attributes: dict[str, object] = {
            "import_price_per_kwh": cost.import_price,
            "export_price_per_kwh": cost.export_price,
            "rate_plan_type": cost.plan_type,
            "current_price_per_kwh": cost.current_import_price(
                dt_util.now()
            ),
            "daily_charge": cost.daily_charge,
            "billing_cycle_start_day": cost.billing_day,
            "tax_percent": cost.tax_percent,
            "season": cost.season(dt_util.now()),
        }
        if self._kind == "current_rate":
            next_change = cost.next_rate_change(dt_util.now())
            attributes["next_change"] = (
                next_change.isoformat() if next_change else None
            )
        if self._kind == "today":
            attributes["period"] = cost.day_key
            attributes["daily_charge_applied"] = (
                cost.daily_charge_applied
            )
        elif self._kind == "month":
            attributes["period"] = cost.month_key
            attributes["tier_kwh_used"] = cost.tier_kwh_used
            attributes["tier_threshold_kwh"] = cost.tier_threshold_kwh
        return attributes

    @property
    def last_reset(self):
        """Period start, so HA statistics treat resets correctly."""
        if self._kind in ("per_hour", "current_rate"):
            return None
        now = dt_util.now()
        if self._kind == "today":
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        return self.coordinator.cost.billing_period_start(now)
