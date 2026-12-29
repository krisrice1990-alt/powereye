"""Settings backup so delete + re-add restores PowerEye settings.

Snapshots live in Home Assistant's .storage via the Store helper --
the same place (and protection level) as HA's own config-entry
storage. Nothing is written to /config in plaintext, and the host is
never logged from here. PowerEye stores no credentials (the Eyedro
local API has no account or password), so a snapshot holds only the
entry data/options/title and entity-registry customizations.

The store key is "powereye.settings_backup", deliberately distinct
from Eyedro Connect's: this integration's manifest domain is
"eyedro" (forked from Eyedro), but the two must never read each
other's backups. A snapshot survives config-entry deletion;
eyedro.clear_settings_backup removes it.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import Any

from .const import CONF_DEVICE_ID, CONF_HOST, DOMAIN

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "powereye.settings_backup"
STORE_VERSION = 1
MAX_SNAPSHOTS = 10
_HASS_DATA_KEY = "powereye_settings_backup_store"
_LOCK_KEY = "powereye_settings_backup_lock"
_CUSTOM_FIELDS = ("name", "area_id", "disabled_by", "icon")


def snapshot_key(data: dict[str, Any]) -> str:
    """One snapshot per device; host when no device_id yet.

    The device_id is the entry's stable identity (entity unique IDs
    are built from it), so keying on it keeps a snapshot attached to
    its device across address changes in Reconfigure.
    """
    device_id = data.get(CONF_DEVICE_ID)
    if isinstance(device_id, str) and device_id:
        return f"device:{device_id}"
    host = str(data.get(CONF_HOST, "")).strip().lower()
    return f"host:{host}"


def _field_value(value: Any) -> Any:
    # Registry disabled_by is an enum; store its plain value.
    return getattr(value, "value", value)


def collect_entity_customizations(
    registry: Any, entry_id: str
) -> dict[str, dict[str, Any]]:
    """unique_id -> user-set registry fields for this entry's entities."""
    customizations: dict[str, dict[str, Any]] = {}
    entities = getattr(registry, "entities", {}) or {}
    for reg_entry in list(entities.values()):
        if getattr(reg_entry, "config_entry_id", None) != entry_id:
            continue
        unique_id = getattr(reg_entry, "unique_id", None)
        if not unique_id:
            continue
        fields = {}
        for field in _CUSTOM_FIELDS:
            value = _field_value(getattr(reg_entry, field, None))
            if value is not None:
                fields[field] = value
        if fields:
            customizations[str(unique_id)] = fields
    return customizations


def collect_entity_unique_ids(registry: Any, entry_id: str) -> set[str]:
    """unique_ids of this entry's entities currently in the registry.

    Recorded with a snapshot so merging can tell "entity was there
    and its customization was deliberately cleared" (propagate the
    clear) from "entity was not in the registry at snapshot time"
    (keep the previously saved customization).
    """
    seen: set[str] = set()
    entities = getattr(registry, "entities", {}) or {}
    for reg_entry in list(entities.values()):
        if getattr(reg_entry, "config_entry_id", None) != entry_id:
            continue
        unique_id = getattr(reg_entry, "unique_id", None)
        if unique_id:
            seen.add(str(unique_id))
    return seen


def apply_entity_customizations(
    registry: Any,
    entry_id: str,
    customizations: dict[str, Any] | None,
    disabled_by_factory: Any = None,
) -> int:
    """Re-apply saved customizations; never overwrite a current value.

    Only fields that are currently unset are filled in, so a
    customization made after restore always wins. Returns how many
    entities were updated.
    """
    if not customizations:
        return 0
    entities = getattr(registry, "entities", {}) or {}
    updated = 0
    for reg_entry in list(entities.values()):
        if getattr(reg_entry, "config_entry_id", None) != entry_id:
            continue
        saved = customizations.get(str(getattr(reg_entry, "unique_id", "")))
        if not isinstance(saved, dict):
            continue
        changes: dict[str, Any] = {}
        for field in _CUSTOM_FIELDS:
            if field not in saved or saved[field] is None:
                continue
            if _field_value(getattr(reg_entry, field, None)) is not None:
                continue
            value = saved[field]
            if field == "disabled_by" and disabled_by_factory is not None:
                try:
                    value = disabled_by_factory(value)
                except Exception:
                    continue
            changes[field] = value
        if changes:
            try:
                registry.async_update_entity(reg_entry.entity_id, **changes)
                updated += 1
            except Exception:
                _LOGGER.warning(
                    "Could not restore customization for %s",
                    getattr(reg_entry, "entity_id", "?"),
                )
    return updated


def make_snapshot(
    *,
    data: dict[str, Any],
    options: dict[str, Any] | None,
    title: str,
    unique_id: str | None = None,
    entity_customizations: dict[str, Any] | None = None,
    customization_entity_ids: Any = None,
    saved_at: float | None = None,
) -> dict[str, Any]:
    return {
        "data": dict(data),
        "options": dict(options or {}),
        "title": title,
        # Entry unique_id: for migrated entries this IS the device_id
        # entity unique IDs were built from, even when entry data had
        # no device_id yet when the snapshot was taken.
        "unique_id": unique_id,
        "entity_customizations": dict(entity_customizations or {}),
        # unique_ids seen in the registry when this snapshot was
        # taken; None when unknown (merge then preserves everything).
        "customization_entity_ids": (
            sorted(str(uid) for uid in customization_entity_ids)
            if customization_entity_ids is not None
            else None
        ),
        "saved_at": time.time() if saved_at is None else saved_at,
    }


def _merge_customizations(
    old: dict[str, Any] | None,
    new: dict[str, Any] | None,
    seen_ids: Any,
) -> dict[str, Any]:
    """Merge saved customizations; never replace wholesale.

    A snapshot taken before entities (re)registered, or when the
    registry could not be read, carries few or no customizations and
    must not wipe the saved ones. New fields win where present. An
    entity that was seen in the registry at snapshot time but has no
    saved fields now was deliberately cleared, so its old fields are
    dropped instead of resurrected.
    """
    merged: dict[str, Any] = {}
    seen = (
        {str(uid) for uid in seen_ids}
        if isinstance(seen_ids, (list, tuple, set))
        else None
    )
    for unique_id, fields in (old or {}).items():
        if not isinstance(fields, dict):
            continue
        if seen is not None and str(unique_id) in seen:
            continue  # seen now; new snapshot decides (clear sticks)
        merged[str(unique_id)] = dict(fields)
    for unique_id, fields in (new or {}).items():
        if not isinstance(fields, dict) or not fields:
            continue
        combined = dict(merged.get(str(unique_id), {}))
        combined.update(fields)
        merged[str(unique_id)] = combined
    return merged


def _valid_snapshots(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    snapshots = raw.get("snapshots")
    if not isinstance(snapshots, dict):
        return {}
    valid = {}
    for key, snapshot in snapshots.items():
        if (
            isinstance(snapshot, dict)
            and isinstance(snapshot.get("data"), dict)
            and snapshot["data"].get(CONF_HOST)
        ):
            valid[str(key)] = snapshot
    return valid


def merge_snapshot(
    snapshots: dict[str, dict[str, Any]], snapshot: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Insert/replace one snapshot, prune oldest beyond the cap.

    Entity customizations are merged with the previous snapshot for
    the same device instead of replaced wholesale (see
    _merge_customizations).
    """
    merged = dict(snapshots)
    key = snapshot_key(snapshot["data"])
    previous = merged.get(key)
    if previous is not None:
        snapshot = {
            **snapshot,
            "entity_customizations": _merge_customizations(
                previous.get("entity_customizations"),
                snapshot.get("entity_customizations"),
                snapshot.get("customization_entity_ids"),
            ),
        }
    merged[key] = snapshot
    if len(merged) > MAX_SNAPSHOTS:
        ordered = sorted(
            merged.items(), key=lambda item: item[1].get("saved_at", 0)
        )
        merged = dict(ordered[-MAX_SNAPSHOTS:])
    return merged


def _get_store(hass: Any) -> Any:
    store = hass.data.get(_HASS_DATA_KEY)
    if store is None:
        from homeassistant.helpers.storage import Store

        store = Store(hass, STORE_VERSION, STORE_KEY)
        hass.data[_HASS_DATA_KEY] = store
    return store


def settings_hash(data: dict[str, Any], options: dict[str, Any] | None) -> str:
    """Hash of entry data+options, for clear-tombstones (never logged)."""
    payload = json.dumps(
        {"data": data, "options": options or {}},
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


async def _async_load_store(
    hass: Any,
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    try:
        raw = await _get_store(hass).async_load()
    except Exception:
        _LOGGER.warning("Could not read PowerEye settings backup")
        return {}, {}
    cleared = {}
    if isinstance(raw, dict) and isinstance(raw.get("cleared"), dict):
        cleared = {
            str(key): str(value)
            for key, value in raw["cleared"].items()
            if isinstance(value, str)
        }
    return _valid_snapshots(raw), cleared


async def async_load_snapshots(hass: Any) -> dict[str, dict[str, Any]]:
    snapshots, _cleared = await _async_load_store(hass)
    return snapshots


def restorable_snapshots(
    snapshots: dict[str, dict[str, Any]], existing_entries: Any
) -> dict[str, dict[str, Any]]:
    """Snapshots not already represented by a configured entry.

    A snapshot whose device_id/unique_id is configured, or whose host
    a configured entry already uses, is not offered for restore:
    restoring it would either duplicate that entry or land saved
    settings on whatever unit now answers at that address. A fresh
    setup at a backed-up host likewise never inherits the backup.
    """
    from .identity import hosts_are_same

    configured_ids: set[str] = set()
    configured_hosts: list[str] = []
    for entry in existing_entries or []:
        data = getattr(entry, "data", {}) or {}
        for value in (data.get(CONF_DEVICE_ID), getattr(entry, "unique_id", None)):
            if isinstance(value, str) and value:
                configured_ids.add(value)
        host = data.get(CONF_HOST)
        if isinstance(host, str) and host:
            configured_hosts.append(host)
    restorable = {}
    for key, snapshot in snapshots.items():
        data = snapshot.get("data") or {}
        ids = {
            value
            for value in (data.get(CONF_DEVICE_ID), snapshot.get("unique_id"))
            if isinstance(value, str) and value
        }
        if ids & configured_ids:
            continue
        host = data.get(CONF_HOST)
        if isinstance(host, str) and any(
            hosts_are_same(host, configured) for configured in configured_hosts
        ):
            continue
        restorable[key] = snapshot
    return restorable


def _get_lock(hass: Any) -> asyncio.Lock:
    # setdefault is synchronous, so concurrent coroutines cannot
    # create two locks in single-threaded asyncio.
    return hass.data.setdefault(_LOCK_KEY, asyncio.Lock())


async def async_save_snapshot(hass: Any, snapshot: dict[str, Any]) -> None:
    # Lock around load-merge-save: two entries setting up/unloading
    # at once must not each merge into a stale copy and lose the
    # other's snapshot.
    async with _get_lock(hass):
        snapshots, cleared = await _async_load_store(hass)
        key = snapshot_key(snapshot["data"])
        tombstone = cleared.get(key)
        if tombstone is not None:
            if tombstone == settings_hash(
                snapshot["data"], snapshot.get("options")
            ):
                # User cleared this backup and nothing changed since:
                # unloading/deleting must not resurrect it.
                return
            # Settings changed after the clear; saving resumes.
            cleared.pop(key, None)
        snapshots = merge_snapshot(snapshots, snapshot)
        await _get_store(hass).async_save(
            {"snapshots": snapshots, "cleared": cleared}
        )


async def async_clear_snapshots(hass: Any) -> None:
    """Delete every saved snapshot, and keep it deleted.

    Tombstones (key + hash of the cleared settings) stop a still-
    configured entry from re-saving the identical settings on its
    next unload/setup/delete. Changing settings afterwards lifts
    the tombstone and saving resumes. Works with no entry loaded
    (config flow after a restart): the store is read directly.
    """
    async with _get_lock(hass):
        snapshots, cleared = await _async_load_store(hass)
        for key, snapshot in snapshots.items():
            cleared[key] = settings_hash(
                snapshot.get("data") or {}, snapshot.get("options")
            )
        try:
            entries = hass.config_entries.async_entries(DOMAIN)
        except Exception:
            entries = []
        for entry in entries or []:
            data = dict(getattr(entry, "data", {}) or {})
            if data.get(CONF_HOST):
                cleared[snapshot_key(data)] = settings_hash(
                    data, dict(getattr(entry, "options", {}) or {})
                )
        if cleared:
            await _get_store(hass).async_save(
                {"snapshots": {}, "cleared": cleared}
            )
        else:
            await _get_store(hass).async_remove()


async def async_snapshot_entry(hass: Any, entry: Any) -> None:
    """Snapshot one config entry; failure never breaks setup/unload."""
    try:
        # Never overwrite a good backup with a broken entry (invalid
        # legacy host awaiting Reconfigure).
        from .api import normalize_host

        normalize_host(str(entry.data.get(CONF_HOST, "")))
        customizations: dict[str, dict[str, Any]] = {}
        seen_ids: set[str] | None = None
        try:
            from homeassistant.helpers import entity_registry as er

            registry = er.async_get(hass)
            customizations = collect_entity_customizations(
                registry, entry.entry_id
            )
            seen_ids = collect_entity_unique_ids(registry, entry.entry_id)
        except Exception:
            # A registry hiccup must not lose the settings snapshot;
            # seen_ids stays None so merging preserves saved
            # customizations instead of treating them as cleared.
            _LOGGER.warning(
                "Could not read PowerEye entity customizations for backup"
            )
        await async_save_snapshot(
            hass,
            make_snapshot(
                data=dict(entry.data),
                options=dict(entry.options or {}),
                title=entry.title,
                unique_id=getattr(entry, "unique_id", None),
                entity_customizations=customizations,
                customization_entity_ids=seen_ids,
            ),
        )
    except Exception:
        _LOGGER.warning("Could not save PowerEye settings backup", exc_info=True)


async def async_restore_entity_customizations(hass: Any, entry: Any) -> None:
    """Fill in saved customizations for this entry, now and late.

    Entities that are not in the registry yet at first setup (a
    platform that registers later, a disabled-then-enabled entity)
    must not silently lose their saved name/area: a registry-event
    listener keeps applying until every saved unique_id has been
    seen for this entry, or the entry unloads.
    """
    try:
        snapshots = await async_load_snapshots(hass)
        snapshot = snapshots.get(snapshot_key(dict(entry.data)))
        if not snapshot:
            return
        customizations = snapshot.get("entity_customizations") or {}
        if not customizations:
            return
        from homeassistant.core import callback
        from homeassistant.helpers import entity_registry as er

        registry = er.async_get(hass)
        factory = getattr(er, "RegistryEntryDisabler", None)
        apply_entity_customizations(
            registry, entry.entry_id, customizations, disabled_by_factory=factory
        )
        pending = set(customizations) - collect_entity_unique_ids(
            registry, entry.entry_id
        )
        bus = getattr(hass, "bus", None)
        if not pending or bus is None:
            return

        listener_state = {"removed": False}

        def _remove_listener() -> None:
            if not listener_state["removed"]:
                listener_state["removed"] = True
                remove_listener()

        @callback
        def _on_registry_event(event: Any) -> None:
            data = getattr(event, "data", {}) or {}
            if data.get("action") not in ("create", "update"):
                return
            entity_id = data.get("entity_id")
            reg_entry = (getattr(registry, "entities", {}) or {}).get(entity_id)
            if reg_entry is None:
                # Registry dict may be keyed differently in tests/HA
                # versions; fall back to a scan by entity_id.
                for candidate in list(
                    (getattr(registry, "entities", {}) or {}).values()
                ):
                    if getattr(candidate, "entity_id", None) == entity_id:
                        reg_entry = candidate
                        break
            if reg_entry is None:
                return
            if getattr(reg_entry, "config_entry_id", None) != entry.entry_id:
                return
            unique_id = str(getattr(reg_entry, "unique_id", ""))
            if unique_id not in pending:
                return
            apply_entity_customizations(
                registry,
                entry.entry_id,
                {unique_id: customizations[unique_id]},
                disabled_by_factory=factory,
            )
            pending.discard(unique_id)
            if not pending:
                _remove_listener()

        remove_listener = bus.async_listen(
            "entity_registry_updated", _on_registry_event
        )
        try:
            entry.async_on_unload(_remove_listener)
        except Exception:
            pass
    except Exception:
        _LOGGER.warning(
            "Could not restore PowerEye entity customizations", exc_info=True
        )
