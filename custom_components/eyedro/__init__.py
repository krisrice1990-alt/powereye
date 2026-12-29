"""The Eyedro integration.

Local polling of an Eyedro monitor's documented /getdata API
(electricity, temperature, and flow device types).
No cloud account is used by this integration.
"""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EyedroClient, EyedroInvalidHostError
from .backup import (
    async_clear_snapshots,
    async_restore_entity_customizations,
    async_snapshot_entry,
)
from .const import (
    CONF_CHANNEL_COUNT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    FLOW_UNITS,
    FLOW_UNIT_LITRE,
    OPT_BILLING_DAY,
    OPT_DAILY_CHARGE,
    OPT_EXPORT_PRICE,
    OPT_HIGH_POWER_THRESHOLD,
    OPT_IMPORT_PRICE,
    OPT_OFFPEAK_PRICE,
    OPT_PEAK_END_HOUR,
    OPT_PEAK_PRICE,
    OPT_PEAK_START_HOUR,
    OPT_FLOW_UNIT,
    OPT_PLAN_TYPE,
    OPT_PULSES_PER_UNIT,
    OPT_SCAN_INTERVAL,
    OPT_TIER2_PRICE,
    OPT_SUMMER_IMPORT_PRICE,
    OPT_SUMMER_OFFPEAK_PRICE,
    OPT_SUMMER_PEAK_PRICE,
    OPT_SUMMER_START_MONTH,
    OPT_TAX_PERCENT,
    OPT_TIER_THRESHOLD,
    OPT_WEEKEND_OFFPEAK,
    OPT_WINTER_IMPORT_PRICE,
    OPT_WINTER_OFFPEAK_PRICE,
    OPT_WINTER_PEAK_PRICE,
    OPT_WINTER_START_MONTH,
    REQUEST_TIMEOUT,
    SERVICE_CLEAR_SETTINGS_BACKUP,
    device_type_from_data,
)
from .coordinator import EyedroCoordinator
from .frontend import async_register_card
from .identity import async_resolve_host, migrated_entry_data

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _async_register_services(hass: HomeAssistant) -> None:
    """Register eyedro.clear_settings_backup (idempotent).

    Registered at component setup and on entry setup, and never
    removed on unload, so the backup can still be cleared after the
    entry is deleted. After an HA restart with no entry left the
    service is gone until an entry is set up again; the config flow
    offers the same clear option in that state.
    """
    services = getattr(hass, "services", None)
    if services is None or services.has_service(
        DOMAIN, SERVICE_CLEAR_SETTINGS_BACKUP
    ):
        return

    async def _clear_settings_backup(call: ServiceCall) -> None:
        await async_clear_snapshots(hass)

    services.async_register(
        DOMAIN,
        SERVICE_CLEAR_SETTINGS_BACKUP,
        _clear_settings_backup,
        schema=vol.Schema({}),
    )


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the bundled dashboard card once, at startup."""
    _async_register_services(hass)
    await async_register_card(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate v1 entries to stable device identity.

    The old host:port unique ID becomes the stored device_id unchanged, so
    existing device/entity registry entries and restored energy values keep
    matching after the address later changes in Reconfigure.
    """
    if entry.version > 2:
        return False
    if entry.version < 2:
        hass.config_entries.async_update_entry(
            entry,
            data=migrated_entry_data(entry.data, entry.unique_id, entry.entry_id),
            version=2,
        )
    return True


def _async_snapshot_on_registry_change(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Re-snapshot when this entry's entities are renamed/moved.

    Without this, a rename followed by a crash (no clean unload)
    would be missing from the backup. Guarded: test fakes and any
    HA without a bus simply skip it.
    """
    bus = getattr(hass, "bus", None)
    if bus is None:
        return

    @callback
    def _on_registry_event(event) -> None:
        data = getattr(event, "data", {}) or {}
        if data.get("action") not in ("create", "update", "remove"):
            return
        try:
            from homeassistant.helpers import entity_registry as er

            registry = er.async_get(hass)
            reg_entry = (getattr(registry, "entities", {}) or {}).get(
                data.get("entity_id")
            )
            if (
                reg_entry is not None
                and getattr(reg_entry, "config_entry_id", None)
                == entry.entry_id
            ):
                hass.async_create_task(async_snapshot_entry(hass, entry))
        except Exception:
            _LOGGER.debug("Registry-change snapshot check failed", exc_info=True)

    try:
        entry.async_on_unload(
            bus.async_listen("entity_registry_updated", _on_registry_event)
        )
    except Exception:
        _LOGGER.debug("Could not watch entity registry", exc_info=True)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Eyedro from a config entry."""
    # Snapshot before anything can fail: an entry whose device is
    # offline at startup (setup retrying) and then deleted must
    # still restore. Failure-proof; never breaks setup.
    _async_register_services(hass)
    await async_snapshot_entry(hass, entry)
    # Entries from before v0.4.0 have no device_type and are all
    # electricity monitors; device_type_from_data defaults them.
    device_type = device_type_from_data(entry.data)
    try:
        client = EyedroClient(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
            timeout=REQUEST_TIMEOUT,
            device_type=device_type,
        )
    except (EyedroInvalidHostError, KeyError, ValueError) as err:
        raise ConfigEntryError(
            "Stored Eyedro host/port is invalid; use Reconfigure to fix it"
        ) from err
    scan_interval = entry.options.get(OPT_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    # Port and interval, no host: this line is debug, but it is also
    # the one users paste first, so keep it shareable as-is.
    _LOGGER.debug(
        "Setting up Eyedro %s on port %s, polling every %d s",
        entry.title,
        entry.data[CONF_PORT],
        scan_interval,
    )
    channel_count = entry.data.get(CONF_CHANNEL_COUNT)
    if (
        not isinstance(channel_count, int)
        or isinstance(channel_count, bool)
        or not 1 <= channel_count <= 4
    ):
        channel_count = None
    resolved_addresses = await async_resolve_host(client.host)
    def _option_float(key: str) -> float | None:
        try:
            value = entry.options.get(key)
            return None if value is None else float(value)
        except (TypeError, ValueError):
            return None

    def _option_hour(key: str, default: int) -> int:
        # Hour 0 (midnight) is valid, so only a missing/invalid
        # value falls back -- never a falsy check.
        value = _option_float(key)
        return default if value is None else int(value)

    coordinator = EyedroCoordinator(
        hass,
        entry,
        client,
        scan_interval,
        expected_channel_count=channel_count,
        lock_hosts=(client.host, *sorted(resolved_addresses)),
        import_price=_option_float(OPT_IMPORT_PRICE) or 0.0,
        export_price=_option_float(OPT_EXPORT_PRICE),
        plan_type=str(entry.options.get(OPT_PLAN_TYPE) or "flat"),
        peak_price=_option_float(OPT_PEAK_PRICE) or 0.0,
        offpeak_price=_option_float(OPT_OFFPEAK_PRICE) or 0.0,
        peak_start_hour=_option_hour(OPT_PEAK_START_HOUR, 17),
        peak_end_hour=_option_hour(OPT_PEAK_END_HOUR, 21),
        weekend_offpeak=bool(entry.options.get(OPT_WEEKEND_OFFPEAK)),
        tier_threshold_kwh=_option_float(OPT_TIER_THRESHOLD) or 0.0,
        tier2_price=_option_float(OPT_TIER2_PRICE) or 0.0,
        daily_charge=_option_float(OPT_DAILY_CHARGE) or 0.0,
        billing_day=int(_option_float(OPT_BILLING_DAY) or 1),
        tax_percent=_option_float(OPT_TAX_PERCENT) or 0.0,
        summer_start_month=int(
            _option_float(OPT_SUMMER_START_MONTH) or 6
        ),
        winter_start_month=int(
            _option_float(OPT_WINTER_START_MONTH) or 11
        ),
        summer_import_price=_option_float(OPT_SUMMER_IMPORT_PRICE) or 0.0,
        winter_import_price=_option_float(OPT_WINTER_IMPORT_PRICE) or 0.0,
        summer_peak_price=_option_float(OPT_SUMMER_PEAK_PRICE) or 0.0,
        summer_offpeak_price=_option_float(OPT_SUMMER_OFFPEAK_PRICE) or 0.0,
        winter_peak_price=_option_float(OPT_WINTER_PEAK_PRICE) or 0.0,
        winter_offpeak_price=_option_float(OPT_WINTER_OFFPEAK_PRICE) or 0.0,
        high_power_threshold_w=_option_float(OPT_HIGH_POWER_THRESHOLD) or 0.0,
        device_type=device_type,
        pulses_per_unit=_option_float(OPT_PULSES_PER_UNIT) or 0.0,
        flow_unit=(
            entry.options.get(OPT_FLOW_UNIT)
            if entry.options.get(OPT_FLOW_UNIT) in FLOW_UNITS
            else FLOW_UNIT_LITRE
        ),
    )

    # Raises ConfigEntryNotReady if the device is unreachable at startup,
    # so Home Assistant retries instead of creating dead entities.
    await coordinator.async_config_entry_first_refresh()

    if channel_count is None and coordinator.expected_channel_count is not None:
        # Persist a migrated entry's learned count before registering the
        # update listener, so this write does not trigger a reload and the
        # count remains locked across restarts.
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF_CHANNEL_COUNT: coordinator.expected_channel_count,
            },
        )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_snapshot_on_registry_change(hass, entry)
    # Delete + re-add restore: fill in saved entity customizations
    # (only where unset), then snapshot current settings so removal
    # keeps them. Both are failure-proof; they never break setup.
    await async_restore_entity_customizations(hass, entry)
    await async_snapshot_entry(hass, entry)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when options/data change."""
    # Snapshot the new settings before the reload unloads.
    await async_snapshot_entry(hass, entry)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.debug("Unloading Eyedro %s", entry.title)
    # Capture latest settings/customizations; deletion unloads
    # first, so this is what a later re-add restores from. The
    # clear-settings-backup service stays registered on purpose.
    await async_snapshot_entry(hass, entry)
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
