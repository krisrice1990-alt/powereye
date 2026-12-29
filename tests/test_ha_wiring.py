"""Production-path tests with a small Home Assistant stub.

Home Assistant is not installed in the unit-test environment. These tests
load the real integration modules against minimal HA-shaped fakes so config
flow, migration, coordinator, and sensor identity wiring are exercised.
They do not prove behaviour in a real Home Assistant installation.
"""

import asyncio
import dataclasses
import enum
import importlib.util
import json
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "eyedro"
PACKAGE = "eyedro_under_test"


def _module(name, **attrs):
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


class _AbortFlow(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class _ConfigFlow:
    hass = None
    unique_id = None
    reconfigure_entry = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    async def async_set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self):
        for entry in self.hass.config_entries.entries:
            if entry.unique_id == self.unique_id:
                raise _AbortFlow("already_configured")

    def async_create_entry(self, *, title, data, options=None):
        return {
            "type": "create_entry",
            "title": title,
            "data": data,
            "options": options or {},
        }

    def async_show_menu(self, *, step_id, menu_options):
        return {"type": "menu", "step_id": step_id, "menu_options": menu_options}

    def async_abort(self, *, reason):
        return {"type": "abort", "reason": reason}

    def async_show_form(self, *, step_id, data_schema, errors):
        return {"type": "form", "step_id": step_id, "errors": errors}

    def _get_reconfigure_entry(self):
        return self.reconfigure_entry


class _OptionsFlow:
    config_entry = None
    hass = None

    def async_create_entry(self, *, data):
        return {"type": "create_entry", "data": data}

    def async_show_form(self, *, step_id, data_schema):
        return {"type": "form", "step_id": step_id, "data_schema": data_schema}

    def async_show_menu(self, *, step_id, menu_options):
        return {"type": "menu", "step_id": step_id, "menu_options": menu_options}

    def async_abort(self, *, reason):
        return {"type": "abort", "reason": reason}


class _UpdateFailed(Exception):
    pass


class _ConfigEntryError(Exception):
    pass


class _DataUpdateCoordinator:
    def __init__(self, hass, logger, *, name, update_interval):
        self.hass = hass
        self.name = name
        self.update_interval = update_interval
        self.data = None
        self.last_update_success = True

    def __class_getitem__(cls, item):
        return cls

    async def async_config_entry_first_refresh(self):
        self.data = await self._async_update_data()
        self.last_update_success = True

    def async_add_listener(self, listener):
        return lambda: None


class _CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator

    def __class_getitem__(cls, item):
        return cls

    @property
    def available(self):
        return self.coordinator.last_update_success

    async def async_added_to_hass(self):
        return None


@dataclasses.dataclass(frozen=True, kw_only=True)
class _SensorEntityDescription:
    key: str
    name: str | None = None
    device_class: object | None = None
    state_class: object | None = None
    native_unit_of_measurement: object | None = None
    suggested_display_precision: int | None = None


class _RestoreSensor:
    async def async_added_to_hass(self):
        return None

    async def async_get_last_sensor_data(self):
        return None

    async def async_get_last_state(self):
        return None


def _install_stubs():
    vol = _module("voluptuous")
    vol.Schema = lambda schema: schema
    # Record description, and use a sentinel for "no default given"
    # so a default=None (which HA validates as a number and rejects)
    # is distinguishable from no default at all.
    vol.UNDEFINED = object()
    def _marker(kind, key, default, description):
        # Real voluptuous markers are hashable schema keys; a dict
        # description is not, so freeze it.
        frozen = (
            frozenset(description.items()) if description else None
        )
        return (kind, key, default, frozen)

    vol.Required = lambda key, default=vol.UNDEFINED, description=None: (
        _marker("required", key, default, description)
    )
    vol.Optional = lambda key, default=vol.UNDEFINED, description=None: (
        _marker("optional", key, default, description)
    )
    vol.All = lambda *args: args
    vol.Coerce = lambda value: value
    vol.Range = lambda **kwargs: kwargs

    _module("homeassistant")
    _module(
        "homeassistant.config_entries",
        ConfigEntry=object,
        ConfigFlow=_ConfigFlow,
        ConfigFlowResult=dict,
        OptionsFlow=_OptionsFlow,
    )
    _module(
        "homeassistant.const",
        CONF_HOST="host",
        CONF_NAME="name",
        CONF_PORT="port",
        PERCENTAGE="%",
        Platform=types.SimpleNamespace(SENSOR="sensor", BINARY_SENSOR="binary_sensor"),
        UnitOfElectricCurrent=types.SimpleNamespace(AMPERE="A"),
        UnitOfElectricPotential=types.SimpleNamespace(VOLT="V"),
        UnitOfEnergy=types.SimpleNamespace(KILO_WATT_HOUR="kWh"),
        UnitOfPower=types.SimpleNamespace(WATT="W"),
        UnitOfTemperature=types.SimpleNamespace(CELSIUS="°C"),
        UnitOfVolume=types.SimpleNamespace(
            LITERS="L", GALLONS="gal", CUBIC_FEET="ft³"
        ),
        UnitOfVolumeFlowRate=types.SimpleNamespace(
            LITERS_PER_MINUTE="L/min",
            GALLONS_PER_MINUTE="gal/min",
            CUBIC_FEET_PER_MINUTE="ft³/min",
        ),
    )
    def _callback(func):
        func._hass_callback = True
        return func

    _module(
        "homeassistant.core",
        HomeAssistant=object,
        ServiceCall=object,
        callback=_callback,
    )
    _module("homeassistant.components")
    _module(
        "homeassistant.components.sensor",
        RestoreSensor=_RestoreSensor,
        SensorDeviceClass=types.SimpleNamespace(
            POWER="power",
            VOLTAGE="voltage",
            CURRENT="current",
            POWER_FACTOR="power_factor",
            ENERGY="energy",
            TIMESTAMP="timestamp",
            MONETARY="monetary",
            TEMPERATURE="temperature",
            VOLUME="volume",
            VOLUME_FLOW_RATE="volume_flow_rate",
        ),
        SensorEntity=object,
        SensorEntityDescription=_SensorEntityDescription,
        SensorStateClass=types.SimpleNamespace(
            MEASUREMENT="measurement",
            TOTAL="total",
            TOTAL_INCREASING="total_increasing",
        ),
    )
    _module(
        "homeassistant.exceptions",
        ConfigEntryError=_ConfigEntryError,
    )
    _module("homeassistant.helpers")
    _module(
        "homeassistant.helpers.aiohttp_client",
        async_get_clientsession=lambda hass: hass.session,
    )
    def _number_selector_config(**kwargs):
        # Mirror HA: a numeric step below 0.001 is rejected when the
        # selector is built, which is what broke the options form.
        step = kwargs.get("step")
        if isinstance(step, (int, float)) and step < 0.001:
            raise ValueError(f"step {step} is below the minimum 0.001")
        return kwargs

    _module(
        "homeassistant.helpers.selector",
        NumberSelector=lambda config: config,
        NumberSelectorConfig=_number_selector_config,
        NumberSelectorMode=types.SimpleNamespace(BOX="box"),
        TextSelector=lambda *a, **k: "text",
        BooleanSelector=lambda *a, **k: "boolean",
        SelectSelector=lambda config: config,
        SelectSelectorConfig=lambda **kwargs: kwargs,
        SelectSelectorMode=types.SimpleNamespace(DROPDOWN="dropdown"),
    )
    _module("homeassistant.util")
    import datetime as _dt

    _module(
        "homeassistant.util.dt",
        now=lambda: _dt.datetime.now(_dt.timezone.utc),
    )
    _module("homeassistant.components.binary_sensor",
        BinarySensorDeviceClass=types.SimpleNamespace(POWER="power"),
        BinarySensorEntity=object,
    )
    _module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=_CoordinatorEntity,
        DataUpdateCoordinator=_DataUpdateCoordinator,
        UpdateFailed=_UpdateFailed,
    )
    _module(
        "homeassistant.helpers.device_registry",
        DeviceInfo=lambda **kwargs: kwargs,
    )
    _module(
        "homeassistant.helpers.entity",
        EntityCategory=types.SimpleNamespace(DIAGNOSTIC="diagnostic"),
    )
    _module(
        "homeassistant.helpers.entity_platform",
        AddEntitiesCallback=object,
    )

    class _Store:
        def __init__(self, hass, version, key):
            self._data = None

        async def async_load(self):
            return self._data

        async def async_save(self, data):
            self._data = data

        async def async_remove(self):
            self._data = None

    _module("homeassistant.helpers.storage", Store=_Store)
    _module(
        "homeassistant.helpers.entity_registry",
        async_get=lambda hass: types.SimpleNamespace(entities={}),
        RegistryEntryDisabler=None,
    )


def _load_package():
    _install_stubs()
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(COMPONENT)]
    sys.modules[PACKAGE] = package
    _module(
        f"{PACKAGE}.frontend",
        async_register_card=lambda hass: asyncio.sleep(0),
    )
    modules = {}
    for name in (
        "const",
        "api",
        "identity",
        "device_lock",
        "energy",
        "flow",
        "cost",
        "alerts",
        "coordinator",
        "binary_sensor",
        "backup",
        "config_flow",
        "sensor",
    ):
        spec = importlib.util.spec_from_file_location(
            f"{PACKAGE}.{name}", COMPONENT / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[f"{PACKAGE}.{name}"] = module
        spec.loader.exec_module(module)
        modules[name] = module
    spec = importlib.util.spec_from_file_location(
        "eyedro_integration_under_test", COMPONENT / "__init__.py"
    )
    integration = importlib.util.module_from_spec(spec)
    integration.__package__ = PACKAGE
    sys.modules["eyedro_integration_under_test"] = integration
    spec.loader.exec_module(integration)
    modules["integration"] = integration
    return modules


MODULES = _load_package()
api = MODULES["api"]
config_flow = MODULES["config_flow"]
coordinator_module = MODULES["coordinator"]
integration = MODULES["integration"]
sensor = MODULES["sensor"]
binary_sensor = MODULES["binary_sensor"]
backup = MODULES["backup"]


@dataclasses.dataclass
class FakeEntry:
    entry_id: str = "entry-1"
    title: str = "Grid"
    data: dict = dataclasses.field(default_factory=dict)
    options: dict = dataclasses.field(default_factory=dict)
    unique_id: str | None = None
    version: int = 1
    update_listeners: list = dataclasses.field(default_factory=list)

    def add_update_listener(self, listener):
        self.update_listeners.append(listener)
        return lambda: None

    def async_on_unload(self, callback):
        return callback


class FakeConfigEntries:
    def __init__(self, entries=None):
        self.entries = list(entries or [])
        self.updates = []
        self.reloads = []
        self.forwarded = []

    def async_entries(self, domain):
        return list(self.entries)

    def async_update_entry(self, entry, **kwargs):
        self.updates.append((entry.entry_id, kwargs))
        if "data" in kwargs:
            entry.data = kwargs["data"]
        if "version" in kwargs:
            entry.version = kwargs["version"]
        if "unique_id" in kwargs:
            entry.unique_id = kwargs["unique_id"]

    async def async_reload(self, entry_id):
        self.reloads.append(entry_id)
        return True

    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded.append((entry.entry_id, platforms))
        return True

    async def async_unload_platforms(self, entry, platforms):
        return True


class FakeContent:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    async def iter_chunked(self, size):
        yield self._body


class FakeResponse:
    def __init__(self, payload, delay=0):
        self.status = 200
        self.content = FakeContent(payload)
        self._delay = delay

    async def __aenter__(self):
        if self._delay:
            await asyncio.sleep(self._delay)
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, payload=None, delay=0):
        self.payload = payload or {"data": [[988, 11665, 11800, 1360]]}
        self.delay = delay
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        return FakeResponse(self.payload, delay=self.delay)


class FakeHass:
    def __init__(self, entries=None, session=None):
        self.data = {}
        self.config_entries = FakeConfigEntries(entries)
        self.session = session or FakeSession()


def make_flow(hass, entry=None):
    flow = config_flow.EyedroConfigFlow()
    flow.hass = hass
    flow.reconfigure_entry = entry
    return flow


class _FakeBackupStore:
    def __init__(self, backing=None):
        self.backing = backing if backing is not None else {}

    async def async_load(self):
        import copy

        return copy.deepcopy(self.backing.get("data"))

    async def async_save(self, data):
        import copy

        self.backing["data"] = copy.deepcopy(data)

    async def async_remove(self):
        self.backing.pop("data", None)


def _seed_backup(hass, backing=None, channels=1):
    hass.data[backup._HASS_DATA_KEY] = _FakeBackupStore(backing)
    snapshot = backup.make_snapshot(
        data={
            "host": "192.0.2.10",
            "port": 80,
            "name": "Grid",
            "device_id": "saved-id",
            "channel_count": channels,
            "device_type": "electricity",
        },
        options={"scan_interval": 30, "channel_1_name": "Kitchen"},
        title="Grid",
        unique_id="saved-id",
    )
    asyncio.run(backup.async_save_snapshot(hass, snapshot))
    return "device:saved-id"


class TestHaWiring(unittest.TestCase):
    def test_saved_setup_menu_and_restore(self):
        hass = FakeHass()
        key = _seed_backup(hass)
        menu = asyncio.run(make_flow(hass).async_step_user(None))
        self.assertEqual(menu["type"], "menu")
        self.assertEqual(
            menu["menu_options"], ["restore", "new_device", "clear_backup"]
        )
        result = asyncio.run(
            make_flow(hass).async_step_restore({"saved_setup": key})
        )
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["title"], "Grid")
        self.assertEqual(result["data"]["device_id"], "saved-id")
        self.assertEqual(result["data"]["host"], "192.0.2.10")
        self.assertEqual(result["options"]["scan_interval"], 30)
        self.assertEqual(result["options"]["channel_1_name"], "Kitchen")

    def test_restore_channel_mismatch_not_applied(self):
        # Saved setup had 2 channels; unit answering now has 1, so it
        # may be a different unit at a reused address.
        hass = FakeHass()
        key = _seed_backup(hass, channels=2)
        result = asyncio.run(
            make_flow(hass).async_step_restore({"saved_setup": key})
        )
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {"base": "restore_mismatch"})

    def test_fresh_setup_does_not_inherit_backup(self):
        hass = FakeHass()
        _seed_backup(hass)
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {"host": "192.0.2.10", "port": 80, "name": "New unit"}
            )
        )
        self.assertEqual(result["type"], "create_entry")
        self.assertNotEqual(result["data"]["device_id"], "saved-id")
        self.assertEqual(result["options"], {})

    def test_clear_backup_from_config_flow_no_entries(self):
        backing = {}
        hass = FakeHass()
        _seed_backup(hass, backing)
        # Simulated restart: fresh hass, no entries, same storage.
        hass2 = FakeHass()
        hass2.data[backup._HASS_DATA_KEY] = _FakeBackupStore(backing)
        result = asyncio.run(
            make_flow(hass2).async_step_clear_backup({})
        )
        self.assertEqual(result, {"type": "abort", "reason": "backup_cleared"})
        self.assertEqual(
            asyncio.run(backup.async_load_snapshots(hass2)), {}
        )

    def test_options_menu_and_clear_backup(self):
        hass = FakeHass()
        _seed_backup(hass)
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "device_id": "saved-id"},
            unique_id="saved-id",
            version=2,
        )
        flow = config_flow.EyedroOptionsFlow()
        flow.hass = hass
        flow.config_entry = entry
        menu = asyncio.run(flow.async_step_init(None))
        self.assertEqual(menu["menu_options"], ["settings", "clear_backup"])
        result = asyncio.run(flow.async_step_clear_backup({}))
        self.assertEqual(result, {"type": "abort", "reason": "backup_cleared"})
        self.assertEqual(asyncio.run(backup.async_load_snapshots(hass)), {})

    def test_migration_preserves_identity(self):
        entry = FakeEntry(
            data={"host": "EYEDRO.Local.", "port": 80, "name": "Grid"},
            unique_id="eyedro.local:80",
            version=1,
        )
        hass = FakeHass([entry])
        self.assertTrue(asyncio.run(integration.async_migrate_entry(hass, entry)))
        self.assertEqual(entry.version, 2)
        self.assertEqual(entry.data["device_id"], "eyedro.local:80")
        self.assertEqual(entry.data["host"], "eyedro.local")

    def test_setup_persists_learned_channel_count(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.10",
                "port": 80,
                "name": "Grid",
                "device_id": "stable-id",
            },
            unique_id="stable-id",
            version=2,
        )
        session = FakeSession(
            {
                "data": [
                    [988, 11665, 11800, 1360],
                    [989, 11665, 4854, 560],
                ]
            }
        )
        hass = FakeHass([entry], session)
        self.assertTrue(asyncio.run(integration.async_setup_entry(hass, entry)))
        self.assertEqual(entry.data["channel_count"], 2)
        self.assertEqual(len(session.urls), 1)
        self.assertEqual(len(entry.update_listeners), 1)

    def test_invalid_legacy_host_fails_setup_cleanly(self):
        entry = FakeEntry(
            data={
                "host": "http://192.0.2.10:80",
                "port": 80,
                "name": "Grid",
                "device_id": "stable-id",
            },
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        with self.assertRaises(_ConfigEntryError):
            asyncio.run(integration.async_setup_entry(hass, entry))
        self.assertEqual(hass.session.urls, [])

    def test_duplicate_same_host_other_port_does_not_poll(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "device_id": "stable-id"},
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {"host": "192.0.2.10", "port": 8080, "name": "Again"}
            )
        )
        self.assertEqual(result, {"type": "abort", "reason": "already_configured"})
        self.assertEqual(hass.session.urls, [])

    def test_duplicate_hostname_ip_does_not_poll(self):
        entry = FakeEntry(
            data={"host": "eyedro.local", "port": 80, "device_id": "stable-id"},
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        original = config_flow.async_resolve_host

        async def fake_resolve(host):
            return {"192.0.2.10"}

        config_flow.async_resolve_host = fake_resolve
        try:
            result = asyncio.run(
                make_flow(hass).async_step_user(
                    {"host": "192.0.2.10", "port": 8080, "name": "Again"}
                )
            )
        finally:
            config_flow.async_resolve_host = original
        self.assertEqual(result["reason"], "already_configured")
        self.assertEqual(hass.session.urls, [])

    def test_invalid_host_form_error_does_not_poll(self):
        hass = FakeHass()
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {"host": "http://192.0.2.10:80", "name": "Grid"}
            )
        )
        self.assertEqual(result["errors"], {"base": "invalid_host"})
        self.assertEqual(hass.session.urls, [])

    def test_simultaneous_add_flows_create_only_one(self):
        async def run():
            hass = FakeHass(session=FakeSession(delay=0.02))
            flows = [make_flow(hass), make_flow(hass)]
            results = await asyncio.gather(
                *(
                    flow.async_step_user(
                        {"host": "192.0.2.10", "port": 80, "name": "Grid"}
                    )
                    for flow in flows
                )
            )
            return hass, results

        hass, results = asyncio.run(run())
        self.assertEqual(
            sorted(result["type"] for result in results), ["abort", "create_entry"]
        )
        self.assertEqual(len(hass.session.urls), 1)

    def test_reconfigure_preserves_identity_and_does_not_explicitly_reload(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.10",
                "port": 80,
                "name": "Grid",
                "device_id": "stable-id",
                "channel_count": 1,
            },
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        result = asyncio.run(
            make_flow(hass, entry).async_step_reconfigure(
                {"host": "192.0.2.99", "port": 8080}
            )
        )
        self.assertEqual(result, {"type": "abort", "reason": "reconfigure_successful"})
        self.assertEqual(entry.unique_id, "stable-id")
        self.assertEqual(entry.data["device_id"], "stable-id")
        self.assertEqual(entry.data["host"], "192.0.2.99")
        self.assertEqual(entry.data["port"], 8080)
        self.assertEqual(hass.config_entries.reloads, [])

    def test_coordinator_channel_mismatch_fails_without_energy_update(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "device_id": "stable-id"},
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        client = api.EyedroClient(hass.session, "192.0.2.10", 80)
        coordinator = coordinator_module.EyedroCoordinator(
            hass,
            entry,
            client,
            10,
            expected_channel_count=2,
            lock_hosts=("192.0.2.10",),
        )
        with self.assertRaises(_UpdateFailed):
            asyncio.run(coordinator._async_update_data())
        self.assertEqual(coordinator.energy.imported_kwh, 0)
        self.assertEqual(coordinator.consecutive_failures, 1)

    def test_sensor_unique_ids_use_stable_device_id_not_address(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.99",
                "port": 8080,
                "name": "Grid",
                "device_id": "stable-id",
                "channel_count": 1,
            },
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        client = api.EyedroClient(hass.session, "192.0.2.99", 8080)
        coordinator = coordinator_module.EyedroCoordinator(
            hass, entry, client, 10, expected_channel_count=1
        )
        aggregate = sensor.EyedroAggregateSensor(
            coordinator, entry, sensor.AGGREGATE_DESCRIPTIONS[0]
        )
        energy = sensor.EyedroEnergySensor(coordinator, entry, kind="imported")
        self.assertEqual(aggregate._attr_unique_id, "stable-id_total_power")
        self.assertEqual(energy._attr_unique_id, "stable-id_energy_imported")
        self.assertEqual(
            aggregate._attr_device_info["identifiers"], {("eyedro", "stable-id")}
        )


    def _coordinator(self, entry, **kwargs):
        hass = FakeHass([entry])
        hass.config = types.SimpleNamespace(currency="CAD")
        hass.bus = types.SimpleNamespace(
            fired=[], async_fire=lambda et, data: hass.bus.fired.append((et, data))
        )
        client = api.EyedroClient(hass.session, entry.data["host"], 80)
        coordinator = coordinator_module.EyedroCoordinator(
            hass, entry, client, 10, expected_channel_count=1, **kwargs
        )
        return hass, coordinator

    def test_channel_name_renames_display_not_unique_id(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "name": "Grid",
                  "device_id": "stable-id", "channel_count": 1},
            options={"channel_1_name": "Kitchen"},
            unique_id="stable-id", version=2,
        )
        _hass, coordinator = self._coordinator(entry)
        named = sensor.EyedroChannelSensor(
            coordinator, entry, 0, sensor.CHANNEL_DESCRIPTIONS[0]
        )
        self.assertEqual(named._attr_name, "Kitchen Power")
        self.assertEqual(named._attr_unique_id, "stable-id_channel_1_power")
        entry.options = {}
        plain = sensor.EyedroChannelSensor(
            coordinator, entry, 0, sensor.CHANNEL_DESCRIPTIONS[0]
        )
        self.assertEqual(plain._attr_name, "Channel 1 Power")
        self.assertEqual(plain._attr_unique_id, named._attr_unique_id)

    def test_cost_sensors_values_and_currency(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "name": "Grid",
                  "device_id": "stable-id", "channel_count": 1},
            unique_id="stable-id", version=2,
        )
        _hass, coordinator = self._coordinator(entry, import_price=0.20)
        coordinator.data = [api.ChannelReading(0.99, 120.0, 16.7, 2000.0)]
        coordinator.last_update_success = True
        per_hour = sensor.EyedroCostSensor(coordinator, entry, kind="per_hour")
        self.assertAlmostEqual(per_hour.native_value, 0.40)
        self.assertEqual(per_hour._attr_native_unit_of_measurement, "CAD/h")
        today = sensor.EyedroCostSensor(coordinator, entry, kind="today")
        self.assertEqual(today._attr_native_unit_of_measurement, "CAD")
        self.assertEqual(today._attr_unique_id, "stable-id_cost_today")
        rate = sensor.EyedroCostSensor(
            coordinator, entry, kind="current_rate"
        )
        self.assertAlmostEqual(rate.native_value, 0.20)
        self.assertEqual(rate._attr_native_unit_of_measurement, "CAD/kWh")
        self.assertEqual(rate._attr_unique_id, "stable-id_current_rate")
        attrs = rate.extra_state_attributes
        self.assertEqual(attrs["rate_plan_type"], "flat")
        self.assertIsNone(attrs["next_change"])

    def test_high_power_binary_sensor_and_event(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "name": "Grid",
                  "device_id": "stable-id", "channel_count": 1},
            unique_id="stable-id", version=2,
        )
        hass, coordinator = self._coordinator(
            entry, high_power_threshold_w=1000
        )
        entity = binary_sensor.EyedroHighPowerSensor(coordinator, entry)
        self.assertFalse(entity.is_on)
        coordinator._update_threshold(1500)
        self.assertTrue(entity.is_on)
        self.assertEqual(hass.bus.fired[0][0], "eyedro_high_power")
        coordinator._update_threshold(0)
        self.assertFalse(entity.is_on)
        self.assertEqual(hass.bus.fired[1][0], "eyedro_high_power_cleared")

    def test_options_flow_saves_prices_threshold_names(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "channel_count": 2},
            options={}, unique_id="stable-id", version=2,
        )
        flow = config_flow.EyedroOptionsFlow()
        flow.config_entry = entry
        result = asyncio.run(flow.async_step_init({
            "scan_interval": 10,
            "import_price_per_kwh": 0.145,
            "high_power_threshold_w": 5000,
            "channel_1_name": " Kitchen ",
            "channel_2_name": "",
        }))
        self.assertEqual(result["data"]["import_price_per_kwh"], 0.145)
        self.assertEqual(result["data"]["high_power_threshold_w"], 5000.0)
        self.assertEqual(result["data"]["channel_1_name"], "Kitchen")
        self.assertNotIn("channel_2_name", result["data"])
        self.assertNotIn("export_price_per_kwh", result["data"])
        # New cost options default cleanly when not submitted.
        self.assertEqual(result["data"]["billing_cycle_start_day"], 1)
        self.assertEqual(result["data"]["tax_percent"], 0.0)
        self.assertEqual(result["data"]["summer_start_month"], 6)
        self.assertEqual(result["data"]["winter_start_month"], 11)


    def _options_form_schema(self, options, device_type="electricity"):
        entry = FakeEntry(
            data={
                "host": "192.0.2.10",
                "port": 80,
                "channel_count": 2,
                "device_type": device_type,
            },
            options=options,
            unique_id="stable-id",
            version=2,
        )
        flow = config_flow.EyedroOptionsFlow()
        flow.config_entry = entry
        result = asyncio.run(flow.async_step_settings(None))
        self.assertEqual(result["type"], "form")
        return result["data_schema"]

    def test_options_form_builds_and_export_price_may_be_blank(self):
        # Building the schema must not raise: the NumberSelector stub
        # enforces HA's minimum numeric step of 0.001.
        for device_type in ("electricity", "temperature", "flow"):
            schema = self._options_form_schema({}, device_type)
            for marker, selector in schema.items():
                if isinstance(selector, dict) and "step" in selector:
                    step = selector["step"]
                    self.assertTrue(
                        step == "any" or step >= 0.001,
                        f"{device_type} {marker[1]} step {step}",
                    )
        schema = self._options_form_schema({})
        export = next(
            marker for marker in schema
            if marker[1] == "export_price_per_kwh"
        )
        # No default at all (a default=None fails number validation);
        # the stored value is only suggested.
        self.assertIs(export[2], sys.modules["voluptuous"].UNDEFINED)
        self.assertEqual(dict(export[3]), {"suggested_value": None})
        schema = self._options_form_schema({"export_price_per_kwh": 0.05})
        export = next(
            marker for marker in schema
            if marker[1] == "export_price_per_kwh"
        )
        self.assertEqual(dict(export[3]), {"suggested_value": 0.05})

    def test_peak_hours_at_midnight_are_kept(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.10",
                "port": 80,
                "name": "Grid",
                "device_id": "stable-id",
                "channel_count": 2,
            },
            options={"peak_start_hour": 0, "peak_end_hour": 0},
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass(
            [entry],
            FakeSession(
                {"data": [[988, 11665, 11800, 1360],
                          [989, 11665, 4854, 560]]}
            ),
        )
        self.assertTrue(asyncio.run(integration.async_setup_entry(hass, entry)))
        coordinator = hass.data["eyedro"][entry.entry_id]
        self.assertEqual(coordinator.cost.peak_start_hour, 0)
        self.assertEqual(coordinator.cost.peak_end_hour, 0)

    def test_registry_listener_is_a_callback(self):
        entry = FakeEntry(
            data={"host": "192.0.2.10", "port": 80, "device_id": "stable-id"},
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        listeners = []
        hass.bus = types.SimpleNamespace(
            async_listen=lambda event, listener: listeners.append(
                (event, listener)
            )
            or (lambda: None)
        )
        integration._async_snapshot_on_registry_change(hass, entry)
        self.assertEqual(len(listeners), 1)
        self.assertEqual(listeners[0][0], "entity_registry_updated")
        self.assertTrue(getattr(listeners[0][1], "_hass_callback", False))


class TestTemperatureFlowWiring(unittest.TestCase):
    """Device-type wiring: config flow, entities, options, coordinator."""

    def test_config_flow_temperature_creates_entry(self):
        hass = FakeHass(
            session=FakeSession({"data": [[29593], [29553]]})
        )
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {
                    "device_type": "temperature",
                    "host": "192.0.2.20",
                    "port": 8080,
                    "name": "Boiler",
                }
            )
        )
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["data"]["device_type"], "temperature")
        self.assertEqual(result["data"]["channel_count"], 2)
        self.assertEqual(result["data"]["port"], 8080)

    def test_config_flow_flow_creates_entry(self):
        hass = FakeHass(session=FakeSession({"data": [[24284], [0]]}))
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {
                    "device_type": "flow",
                    "host": "192.0.2.21",
                    "port": 8080,
                    "name": "Water",
                }
            )
        )
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["data"]["device_type"], "flow")
        self.assertEqual(result["data"]["channel_count"], 2)

    def test_config_flow_wrong_type_shape_rejected(self):
        # Electricity rows offered as a temperature meter: no entry,
        # invalid_response, and the other port is not a loophole.
        hass = FakeHass(
            session=FakeSession({"data": [[988, 11665, 11800, 1360]]})
        )
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {
                    "device_type": "temperature",
                    "host": "192.0.2.22",
                    "port": 8080,
                    "name": "Wrong",
                }
            )
        )
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {"base": "invalid_response"})

    def test_config_flow_single_value_rejected_as_electricity(self):
        hass = FakeHass(
            session=FakeSession({"data": [[29593], [29553]]})
        )
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {"host": "192.0.2.23", "port": 8080, "name": "Wrong"}
            )
        )
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {"base": "invalid_response"})

    def test_config_flow_invalid_device_type(self):
        hass = FakeHass()
        result = asyncio.run(
            make_flow(hass).async_step_user(
                {
                    "device_type": "mesh",
                    "host": "192.0.2.24",
                    "name": "Wrong",
                }
            )
        )
        self.assertEqual(result["errors"], {"base": "invalid_device_type"})
        self.assertEqual(hass.session.urls, [])

    def test_existing_entry_without_device_type_sets_up_electricity(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.10",
                "port": 80,
                "name": "Grid",
                "device_id": "stable-id",
                "channel_count": 1,
            },
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass([entry])
        self.assertTrue(asyncio.run(integration.async_setup_entry(hass, entry)))
        coordinator = hass.data["eyedro"][entry.entry_id]
        self.assertEqual(coordinator.device_type, "electricity")
        self.assertEqual(coordinator.client.device_type, "electricity")

    def _setup_sensors(self, entry, coordinator):
        hass = FakeHass([entry])
        hass.data["eyedro"] = {entry.entry_id: coordinator}
        added = []
        asyncio.run(
            sensor.async_setup_entry(
                hass, entry, lambda entities: added.extend(entities)
            )
        )
        return added

    def _coordinator_for(self, entry, payload, **kwargs):
        hass = FakeHass([entry], FakeSession(payload))
        client = api.EyedroClient(
            hass.session,
            entry.data["host"],
            8080,
            device_type=kwargs.get("device_type", "electricity"),
        )
        coordinator = coordinator_module.EyedroCoordinator(
            hass,
            entry,
            client,
            10,
            expected_channel_count=entry.data.get("channel_count"),
            **kwargs,
        )
        asyncio.run(coordinator.async_config_entry_first_refresh())
        return coordinator

    def test_temperature_entities_only(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.20",
                "port": 8080,
                "name": "Boiler",
                "device_id": "stable-id",
                "channel_count": 2,
                "device_type": "temperature",
            },
            options={"channel_1_name": "Flow pipe"},
            unique_id="stable-id",
            version=2,
        )
        coordinator = self._coordinator_for(
            entry,
            {"data": [[29593], [29553]]},
            device_type="temperature",
        )
        entities = self._setup_sensors(entry, coordinator)
        names = sorted(e._attr_name for e in entities)
        self.assertEqual(
            names,
            [
                "Channel 2 Temperature",
                "Flow pipe Temperature",
                "Last successful update",
            ],
        )
        temps = [e for e in entities if "Temperature" in e._attr_name]
        self.assertAlmostEqual(
            sorted(e.native_value for e in temps)[1], 22.78
        )
        for entity in temps:
            self.assertEqual(entity._attr_device_class, "temperature")
            self.assertEqual(entity._attr_native_unit_of_measurement, "°C")
            self.assertEqual(
                entity._attr_device_info["model"], "Temperature Monitor"
            )
        # No electricity aggregates/energy/cost, no aggregates at all.
        self.assertIsNone(coordinator.aggregates)
        snapshot = coordinator.debug_snapshot()
        self.assertEqual(snapshot["connection"]["device_type"],
                         "temperature")
        self.assertAlmostEqual(
            snapshot["latest_readings"][0]["temperature_c"], 22.78
        )
        self.assertIsNone(snapshot["energy_totals_kwh"])
        self.assertIsNone(snapshot["cost"])
        self.assertIsNone(snapshot["high_power_alert"])

    def test_flow_entities_pulse_only_without_pulses_per_unit(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.21",
                "port": 8080,
                "name": "Water",
                "device_id": "stable-id",
                "channel_count": 2,
                "device_type": "flow",
            },
            unique_id="stable-id",
            version=2,
        )
        coordinator = self._coordinator_for(
            entry, {"data": [[24284], [0]]}, device_type="flow"
        )
        entities = self._setup_sensors(entry, coordinator)
        names = sorted(e._attr_name for e in entities)
        self.assertEqual(
            names,
            [
                "Channel 1 Pulse count",
                "Channel 2 Pulse count",
                "Last successful update",
            ],
        )
        pulses = [e for e in entities if "Pulse" in e._attr_name]
        self.assertEqual(sorted(e.native_value for e in pulses), [0, 24284])
        for entity in pulses:
            self.assertEqual(entity._attr_state_class, "total_increasing")

    def test_flow_entities_volume_and_rate_with_options(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.21",
                "port": 8080,
                "name": "Water",
                "device_id": "stable-id",
                "channel_count": 2,
                "device_type": "flow",
            },
            options={"pulses_per_unit": 1000, "flow_unit": "litre"},
            unique_id="stable-id",
            version=2,
        )
        coordinator = self._coordinator_for(
            entry,
            {"data": [[24284], [0]]},
            device_type="flow",
            pulses_per_unit=1000,
            flow_unit="litre",
        )
        entities = self._setup_sensors(entry, coordinator)
        by_name = {e._attr_name: e for e in entities}
        volume = by_name["Channel 1 Volume"]
        self.assertAlmostEqual(volume.native_value, 24.284)
        self.assertEqual(volume._attr_device_class, "volume")
        self.assertEqual(volume._attr_native_unit_of_measurement, "L")
        self.assertEqual(volume._attr_state_class, "total_increasing")
        rate = by_name["Channel 1 Flow rate"]
        # First poll sets the baseline: rate unknown, never invented.
        self.assertIsNone(rate.native_value)
        self.assertEqual(rate._attr_device_class, "volume_flow_rate")
        self.assertEqual(rate._attr_native_unit_of_measurement, "L/min")
        # Second poll 600 pulses later over a stubbed interval.
        coordinator.flow_trackers[0].update(
            24884,
            coordinator.flow_trackers[0]._last_time + 60.0,
        )
        self.assertAlmostEqual(rate.native_value, 0.6)
        snapshot = coordinator.debug_snapshot()
        self.assertEqual(snapshot["flow"]["pulses_per_unit"], 1000)
        self.assertEqual(snapshot["latest_readings"][0]["pulse_count"],
                         24284)

    def test_high_power_binary_sensor_not_created_for_flow(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.21",
                "port": 8080,
                "name": "Water",
                "device_id": "stable-id",
                "channel_count": 2,
                "device_type": "flow",
            },
            unique_id="stable-id",
            version=2,
        )
        coordinator = self._coordinator_for(
            entry,
            {"data": [[24284], [0]]},
            device_type="flow",
            high_power_threshold_w=1000,
        )
        hass = FakeHass([entry])
        hass.data["eyedro"] = {entry.entry_id: coordinator}
        added = []
        asyncio.run(
            binary_sensor.async_setup_entry(
                hass, entry, lambda entities: added.extend(entities)
            )
        )
        self.assertEqual(added, [])

    def test_options_flow_flow_saves_pulses_unit_names(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.21",
                "port": 8080,
                "channel_count": 2,
                "device_type": "flow",
            },
            options={},
            unique_id="stable-id",
            version=2,
        )
        flow = config_flow.EyedroOptionsFlow()
        flow.config_entry = entry
        result = asyncio.run(
            flow.async_step_init(
                {
                    "scan_interval": 30,
                    "pulses_per_unit": 1000,
                    "flow_unit": "gallon",
                    "channel_1_name": " Well ",
                    "channel_2_name": "",
                }
            )
        )
        self.assertEqual(result["data"]["scan_interval"], 30)
        self.assertEqual(result["data"]["pulses_per_unit"], 1000.0)
        self.assertEqual(result["data"]["flow_unit"], "gallon")
        self.assertEqual(result["data"]["channel_1_name"], "Well")
        self.assertNotIn("import_price_per_kwh", result["data"])

    def test_options_flow_temperature_saves_interval_names(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.20",
                "port": 8080,
                "channel_count": 2,
                "device_type": "temperature",
            },
            options={},
            unique_id="stable-id",
            version=2,
        )
        flow = config_flow.EyedroOptionsFlow()
        flow.config_entry = entry
        result = asyncio.run(
            flow.async_step_init(
                {"scan_interval": 60, "channel_2_name": "Return"}
            )
        )
        self.assertEqual(result["data"]["scan_interval"], 60)
        self.assertEqual(result["data"]["channel_2_name"], "Return")
        self.assertNotIn("pulses_per_unit", result["data"])

    def test_reconfigure_can_correct_device_type(self):
        entry = FakeEntry(
            data={
                "host": "192.0.2.20",
                "port": 8080,
                "name": "Boiler",
                "device_id": "stable-id",
                "channel_count": 2,
                "device_type": "electricity",
            },
            unique_id="stable-id",
            version=2,
        )
        hass = FakeHass(
            [entry], FakeSession({"data": [[29593], [29553]]})
        )
        result = asyncio.run(
            make_flow(hass, entry).async_step_reconfigure(
                {
                    "device_type": "temperature",
                    "host": "192.0.2.20",
                    "port": 8080,
                }
            )
        )
        self.assertEqual(
            result, {"type": "abort", "reason": "reconfigure_successful"}
        )
        self.assertEqual(entry.data["device_type"], "temperature")
        self.assertEqual(entry.data["device_id"], "stable-id")
        self.assertEqual(entry.unique_id, "stable-id")


if __name__ == "__main__":
    unittest.main()
