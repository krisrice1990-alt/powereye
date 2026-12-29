"""Settings-backup tests: save, restore identity, clear, late entities.

Loads const/api/identity/backup as a package by path (no HA needed;
the Store helper is faked with an in-memory backing dict that can be
shared across fake hass instances to simulate an HA restart).
"""

import asyncio
import copy
import importlib.util
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "eyedro"
PACKAGE = "eyedro_backup_under_test"


def _load_package():
    if f"{PACKAGE}.backup" in sys.modules:
        return sys.modules[f"{PACKAGE}.backup"]
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(COMPONENT)]
    sys.modules[PACKAGE] = package
    modules = {}
    for name in ("const", "api", "identity", "backup"):
        spec = importlib.util.spec_from_file_location(
            f"{PACKAGE}.{name}", COMPONENT / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[f"{PACKAGE}.{name}"] = module
        spec.loader.exec_module(module)
        modules[name] = module
    return modules["backup"]


backup = _load_package()


def _install_er_stub(registry=None):
    fake_er = types.ModuleType("homeassistant.helpers.entity_registry")
    fake_er.async_get = lambda hass: registry or types.SimpleNamespace(
        entities={}
    )
    fake_er.RegistryEntryDisabler = None
    sys.modules.setdefault("homeassistant", types.ModuleType("homeassistant"))
    core = types.ModuleType("homeassistant.core")

    def _callback(func):
        func._hass_callback = True
        return func

    core.callback = _callback
    sys.modules.setdefault("homeassistant.core", core)
    sys.modules.setdefault(
        "homeassistant.helpers", types.ModuleType("homeassistant.helpers")
    )
    sys.modules["homeassistant.helpers.entity_registry"] = fake_er
    return fake_er


_install_er_stub()


class FakeStore:
    """HA Store stand-in; backing dict survives 'restarts'."""

    def __init__(self, backing=None, delay=0):
        self.backing = backing if backing is not None else {}
        self.delay = delay

    async def async_load(self):
        if self.delay:
            await asyncio.sleep(self.delay)
        return copy.deepcopy(self.backing.get("data"))

    async def async_save(self, data):
        if self.delay:
            await asyncio.sleep(self.delay)
        self.backing["data"] = copy.deepcopy(data)

    async def async_remove(self):
        self.backing.pop("data", None)


class FakeBus:
    def __init__(self):
        self.listeners = {}

    def async_listen(self, event_type, listener):
        self.listeners.setdefault(event_type, []).append(listener)

        def remove():
            self.listeners[event_type].remove(listener)

        return remove

    def fire(self, event_type, data):
        event = types.SimpleNamespace(data=data)
        for listener in list(self.listeners.get(event_type, [])):
            listener(event)


class FakeConfigEntries:
    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def async_entries(self, domain):
        return list(self.entries)


class FakeEntry:
    def __init__(self, entry_id="entry-1", title="Grid", data=None,
                 options=None, unique_id=None):
        self.entry_id = entry_id
        self.title = title
        self.data = data or {}
        self.options = options or {}
        self.unique_id = unique_id
        self.unload_callbacks = []

    def async_on_unload(self, callback):
        self.unload_callbacks.append(callback)
        return callback


class FakeHass:
    def __init__(self, backing=None, entries=None, delay=0):
        self.data = {backup._HASS_DATA_KEY: FakeStore(backing, delay=delay)}
        self.bus = FakeBus()
        self.config_entries = FakeConfigEntries(entries)


def make_data(device_id="dev-1", host="192.0.2.10", channels=2, **extra):
    return {
        "host": host,
        "port": 8080,
        "name": "Grid",
        "device_id": device_id,
        "channel_count": channels,
        "device_type": "electricity",
        **extra,
    }


class FakeRegistry:
    def __init__(self, entities=None):
        self.entities = entities or {}
        self.updates = []

    def async_update_entity(self, entity_id, **changes):
        self.updates.append((entity_id, changes))
        reg = self.entities[entity_id]
        for key, value in changes.items():
            setattr(reg, key, value)


def reg_entry(entity_id, unique_id, entry_id="entry-1", **fields):
    base = {"name": None, "area_id": None, "disabled_by": None, "icon": None}
    base.update(fields)
    return types.SimpleNamespace(
        entity_id=entity_id,
        unique_id=unique_id,
        config_entry_id=entry_id,
        **base,
    )


class TestBackup(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        async def run():
            hass = FakeHass()
            entry = FakeEntry(
                data=make_data(),
                options={"scan_interval": 30, "channel_1_name": "Kitchen"},
                unique_id="dev-1",
            )
            await backup.async_snapshot_entry(hass, entry)
            snapshots = await backup.async_load_snapshots(hass)
            self.assertEqual(list(snapshots), ["device:dev-1"])
            snap = snapshots["device:dev-1"]
            self.assertEqual(snap["data"]["host"], "192.0.2.10")
            self.assertEqual(snap["options"]["channel_1_name"], "Kitchen")
            self.assertEqual(snap["unique_id"], "dev-1")
            self.assertEqual(snap["title"], "Grid")

        asyncio.run(run())

    def test_multi_unit_no_clobber(self):
        async def run():
            hass = FakeHass()
            await backup.async_snapshot_entry(
                hass, FakeEntry(data=make_data("dev-1", "192.0.2.10"))
            )
            await backup.async_snapshot_entry(
                hass,
                FakeEntry(
                    entry_id="entry-2",
                    title="Solar",
                    data=make_data("dev-2", "192.0.2.11"),
                ),
            )
            snapshots = await backup.async_load_snapshots(hass)
            self.assertEqual(set(snapshots), {"device:dev-1", "device:dev-2"})
            self.assertEqual(snapshots["device:dev-2"]["title"], "Solar")

        asyncio.run(run())

    def test_concurrent_saves_both_survive(self):
        async def run():
            hass = FakeHass(delay=0.01)
            await asyncio.gather(
                backup.async_snapshot_entry(
                    hass, FakeEntry(data=make_data("dev-1", "192.0.2.10"))
                ),
                backup.async_snapshot_entry(
                    hass,
                    FakeEntry(
                        entry_id="entry-2", data=make_data("dev-2", "192.0.2.11")
                    ),
                ),
            )
            snapshots = await backup.async_load_snapshots(hass)
            self.assertEqual(set(snapshots), {"device:dev-1", "device:dev-2"})

        asyncio.run(run())

    def test_clear_after_restart_no_entry(self):
        async def run():
            backing = {}
            hass = FakeHass(backing)
            await backup.async_snapshot_entry(
                hass, FakeEntry(data=make_data(), unique_id="dev-1")
            )
            # Restart: new hass, no entries, same storage.
            hass2 = FakeHass(backing)
            self.assertEqual(len(await backup.async_load_snapshots(hass2)), 1)
            await backup.async_clear_snapshots(hass2)
            self.assertEqual(await backup.async_load_snapshots(hass2), {})

        asyncio.run(run())

    def test_clear_not_resurrected_by_unload_snapshot(self):
        async def run():
            entry = FakeEntry(
                data=make_data(), options={"scan_interval": 30},
                unique_id="dev-1",
            )
            hass = FakeHass(entries=[entry])
            await backup.async_snapshot_entry(hass, entry)
            await backup.async_clear_snapshots(hass)
            self.assertEqual(await backup.async_load_snapshots(hass), {})
            # Delete path: unload snapshots the identical settings.
            await backup.async_snapshot_entry(hass, entry)
            self.assertEqual(await backup.async_load_snapshots(hass), {})
            # Changing a setting lifts the tombstone; saving resumes.
            entry.options = {"scan_interval": 60}
            await backup.async_snapshot_entry(hass, entry)
            snapshots = await backup.async_load_snapshots(hass)
            self.assertEqual(
                snapshots["device:dev-1"]["options"]["scan_interval"], 60
            )

        asyncio.run(run())

    def test_restorable_excludes_configured_and_host_reuse(self):
        snapshots = {
            "device:dev-1": {"data": make_data("dev-1", "192.0.2.10"),
                             "unique_id": "dev-1"},
            "device:dev-2": {"data": make_data("dev-2", "192.0.2.11"),
                             "unique_id": "dev-2"},
            "device:dev-3": {"data": make_data("dev-3", "192.0.2.12"),
                             "unique_id": "dev-3"},
        }
        # dev-1 still configured; a different unit now uses dev-2's IP.
        entries = [
            FakeEntry(data=make_data("dev-1", "192.0.2.10"), unique_id="dev-1"),
            FakeEntry(entry_id="entry-9",
                      data=make_data("dev-9", "192.0.2.11"), unique_id="dev-9"),
        ]
        restorable = backup.restorable_snapshots(snapshots, entries)
        self.assertEqual(list(restorable), ["device:dev-3"])

    def test_apply_customizations_fills_unset_only(self):
        registry = FakeRegistry({
            "sensor.a": reg_entry("sensor.a", "dev-1_power"),
            "sensor.b": reg_entry("sensor.b", "dev-1_energy",
                                  name="Mine already"),
        })
        updated = backup.apply_entity_customizations(
            registry,
            "entry-1",
            {
                "dev-1_power": {"name": "Grid power", "area_id": "kitchen"},
                "dev-1_energy": {"name": "Saved name", "area_id": "garage"},
            },
        )
        self.assertEqual(updated, 2)
        self.assertEqual(registry.entities["sensor.a"].name, "Grid power")
        self.assertEqual(registry.entities["sensor.a"].area_id, "kitchen")
        # Current user value wins; only the unset field is filled.
        self.assertEqual(registry.entities["sensor.b"].name, "Mine already")
        self.assertEqual(registry.entities["sensor.b"].area_id, "garage")

    def test_merge_customization_clear_sticks_unseen_preserved(self):
        old = {"dev-1_power": {"name": "Grid"}, "dev-1_energy": {"name": "kWh"}}
        # power seen in registry with no customization now = cleared;
        # energy not seen = keep saved.
        merged = backup._merge_customizations(old, {}, {"dev-1_power"})
        self.assertEqual(merged, {"dev-1_energy": {"name": "kWh"}})

    def test_late_entity_registration_gets_customization(self):
        async def run():
            backing = {}
            hass = FakeHass(backing)
            entry = FakeEntry(data=make_data(), unique_id="dev-1")
            await backup.async_save_snapshot(
                hass,
                backup.make_snapshot(
                    data=make_data(),
                    options={},
                    title="Grid",
                    unique_id="dev-1",
                    entity_customizations={
                        "dev-1_power": {"name": "Grid power",
                                        "area_id": "kitchen"}
                    },
                ),
            )
            registry = FakeRegistry()
            _install_er_stub(registry)
            try:
                await backup.async_restore_entity_customizations(hass, entry)
                # Listener must be a @callback so HA runs it in the
                # event loop, not a worker thread.
                listeners = hass.bus.listeners["entity_registry_updated"]
                self.assertEqual(len(listeners), 1)
                self.assertTrue(
                    getattr(listeners[0], "_hass_callback", False)
                )
                # Entity registers after setup; listener must apply.
                registry.entities["sensor.grid_power"] = reg_entry(
                    "sensor.grid_power", "dev-1_power"
                )
                hass.bus.fire(
                    "entity_registry_updated",
                    {"action": "create", "entity_id": "sensor.grid_power"},
                )
                reg = registry.entities["sensor.grid_power"]
                self.assertEqual(reg.name, "Grid power")
                self.assertEqual(reg.area_id, "kitchen")
                # Listener removed once everything applied.
                self.assertEqual(
                    hass.bus.listeners.get("entity_registry_updated"), []
                )
            finally:
                _install_er_stub()

        asyncio.run(run())

    def test_snapshot_key_host_fallback(self):
        self.assertEqual(
            backup.snapshot_key({"host": " Eyedro.Local "}),
            "host:eyedro.local",
        )
        self.assertEqual(
            backup.snapshot_key(make_data()), "device:dev-1"
        )


if __name__ == "__main__":
    unittest.main()
