"""Constants for the Eyedro integration."""

DOMAIN = "eyedro"

# Keep in step with manifest.json "version"; used to cache-bust the
# bundled dashboard card script after upgrades.
VERSION = "0.4.2"

# Service (registered under the manifest domain "eyedro") that deletes
# the saved settings backup. See backup.py.
SERVICE_CLEAR_SETTINGS_BACKUP = "clear_settings_backup"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_NAME = "name"
CONF_DEVICE_ID = "device_id"
CONF_CHANNEL_COUNT = "channel_count"
CONF_DEVICE_TYPE = "device_type"

# Device types. Electricity is the original (and the default for every
# entry created before device types existed, so old entries need no
# migration). Temperature and flow meters answer /getdata with
# single-value rows that look identical to each other, so the user's
# choice here is what decides how a response is parsed — the
# integration never guesses which one a device is.
DEVICE_TYPE_ELECTRICITY = "electricity"
DEVICE_TYPE_TEMPERATURE = "temperature"
DEVICE_TYPE_FLOW = "flow"
DEVICE_TYPES = (
    DEVICE_TYPE_ELECTRICITY,
    DEVICE_TYPE_TEMPERATURE,
    DEVICE_TYPE_FLOW,
)


def device_type_from_data(data) -> str:
    """Device type stored in entry data; electricity when absent/invalid.

    Entries created before v0.4.0 have no device_type key and are all
    electricity monitors, so they keep working untouched.
    """
    value = data.get(CONF_DEVICE_TYPE) if isinstance(data, dict) else None
    return value if value in DEVICE_TYPES else DEVICE_TYPE_ELECTRICITY

# Options keys (entry.options, set in the options flow).
OPT_SCAN_INTERVAL = "scan_interval"
OPT_IMPORT_PRICE = "import_price_per_kwh"
OPT_EXPORT_PRICE = "export_price_per_kwh"
# Rate plan (cloud bill-profile style, calculated locally).
OPT_PLAN_TYPE = "rate_plan_type"
OPT_PEAK_PRICE = "peak_price_per_kwh"
OPT_OFFPEAK_PRICE = "offpeak_price_per_kwh"
OPT_PEAK_START_HOUR = "peak_start_hour"
OPT_PEAK_END_HOUR = "peak_end_hour"
OPT_WEEKEND_OFFPEAK = "weekend_all_offpeak"
OPT_TIER_THRESHOLD = "tier_threshold_kwh"
OPT_TIER2_PRICE = "tier2_price_per_kwh"
OPT_DAILY_CHARGE = "daily_charge"
OPT_BILLING_DAY = "billing_cycle_start_day"
OPT_TAX_PERCENT = "tax_percent"
# Seasonal prices (optional overrides; 0 = use the base price above).
# Summer runs from summer_start_month until winter_start_month, winter
# the rest of the year. Tiered plans always use the base prices.
OPT_SUMMER_START_MONTH = "summer_start_month"
OPT_WINTER_START_MONTH = "winter_start_month"
OPT_SUMMER_IMPORT_PRICE = "summer_import_price_per_kwh"
OPT_WINTER_IMPORT_PRICE = "winter_import_price_per_kwh"
OPT_SUMMER_PEAK_PRICE = "summer_peak_price_per_kwh"
OPT_SUMMER_OFFPEAK_PRICE = "summer_offpeak_price_per_kwh"
OPT_WINTER_PEAK_PRICE = "winter_peak_price_per_kwh"
OPT_WINTER_OFFPEAK_PRICE = "winter_offpeak_price_per_kwh"
PLAN_FLAT = "flat"
PLAN_TIME_OF_USE = "time_of_use"
PLAN_TIERED = "tiered"
OPT_HIGH_POWER_THRESHOLD = "high_power_threshold_w"
# Flow meters: pulses per unit of volume, from the meter's spec plate
# (for example 1000 pulses per litre). 0/unset = pulse count only, no
# volume or flow-rate entities. The unit is the user's choice; the
# integration cannot know what one pulse means on their meter.
OPT_PULSES_PER_UNIT = "pulses_per_unit"
OPT_FLOW_UNIT = "flow_unit"
FLOW_UNIT_LITRE = "litre"
FLOW_UNIT_GALLON = "gallon"
FLOW_UNIT_CUBIC_FOOT = "cubic_foot"
FLOW_UNITS = (FLOW_UNIT_LITRE, FLOW_UNIT_GALLON, FLOW_UNIT_CUBIC_FOOT)
# Channel display names: channel_1_name .. channel_4_name.
OPT_CHANNEL_NAME = "channel_{}_name"

# Events fired on the HA event bus for automations.
EVENT_HIGH_POWER = "eyedro_high_power"
EVENT_HIGH_POWER_CLEARED = "eyedro_high_power_cleared"
EVENT_DEVICE_OFFLINE = "eyedro_device_offline"
EVENT_DEVICE_ONLINE = "eyedro_device_online"

DEFAULT_NAME = "Eyedro"
# Matches the community YAML workaround's scan_interval: 10. That is one
# single GET every 10 s, which forum users ran without trouble; the
# reported device crash came from parallel requests, which this
# integration never makes. Users can raise it to 300 s in options.
DEFAULT_SCAN_INTERVAL = 10
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

# Gen6+ devices serve the local API on port 80 by default (8080 is kept
# backward-compatible). Gen5 / EYEFI-2 era devices typically use 8080.
DEFAULT_PORTS = (80, 8080)

REQUEST_TIMEOUT = 5  # seconds; one GET per poll, never parallel requests

# Energy integration: samples further apart than this are treated as an
# offline gap and are not counted as consumption/export.
# The coordinator raises this if the user picks a long poll interval.
MIN_ENERGY_GAP = 120  # seconds
