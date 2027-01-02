<div align="center">

<img src="custom_components/eyedro/brand/logo.png" width="112" alt="PowerEye">

# PowerEye

### Eyedro electricity, temperature and flow monitors in Home Assistant, local only

[![Home Assistant Integration](https://img.shields.io/badge/HOME%20ASSISTANT-INTEGRATION-41BDF5?style=for-the-badge&logo=home-assistant&logoColor=white&labelColor=555555)](https://www.home-assistant.io/)
[![Latest release](https://img.shields.io/github/v/release/krisrice1990-alt/powereye?style=for-the-badge&logo=github&logoColor=white&label=RELEASE&labelColor=555555&color=22C55E)](https://github.com/krisrice1990-alt/powereye/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/krisrice1990-alt/powereye/total?style=for-the-badge&logo=github&logoColor=white&label=DOWNLOADS&labelColor=555555&color=8A2BE2)](https://github.com/krisrice1990-alt/powereye/releases)
[![Build](https://img.shields.io/github/actions/workflow/status/krisrice1990-alt/powereye/tests.yaml?branch=main&style=for-the-badge&label=BUILD&labelColor=555555)](https://github.com/krisrice1990-alt/powereye/actions/workflows/tests.yaml)
[![License](https://img.shields.io/github/license/krisrice1990-alt/powereye?style=for-the-badge&labelColor=555555)](LICENSE)

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=krisrice1990-alt&repository=powereye&category=integration)
[![Support](https://img.shields.io/badge/support-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ricearoni420)
<!-- ha-marketplace:exclude-end -->

</div>

A Home Assistant custom integration for Eyedro electricity, temperature,
and flow monitors, using Eyedro's documented **local** API. No cloud
account is used by this integration, and nothing leaves your network.

Confirmed working on Eyedro EMW.EYEFI.2 (firmware 3.16.6).

## Languages

Setup, options, and the dashboard card follow your Home Assistant
language: English, Spanish, French, German, Italian, Portuguese,
Dutch, Polish, Japanese, and Simplified Chinese. Entity names are
still English — channel names in the options rename a channel's
entities to whatever you like.

## Settings backup — delete and re-add

PowerEye saves your settings automatically (host, name, options,
rate plan, channel names, and renamed entities/areas) in Home
Assistant's own storage. If you delete the integration and add it
again, setup offers to restore the saved settings instead of making
you type everything again. Restoring checks the device answers as
the saved type with the saved channel count first, and a fresh setup
never silently inherits a backup — only restore onto the same
physical unit.

Want it gone for good? Delete the saved backup from the setup menu,
from the integration options, or with the
`eyedro.clear_settings_backup` service. Clearing while the
integration is still set up stops the backup until you change a
setting; after that, saving resumes.

## Supported models

Built for the Wi-Fi/Ethernet monitors that expose the local
`/getdata` API:

| Model | Status |
|---|---|
| EYEFI-1 / EYEFI-2 / EYEFI-3 / EYEFI-4 | Confirmed working (EMW.EYEFI.2, firmware 3.16.6) |
| EYEDRO-HOME (EMx.ENWI.2E) | Expected to work |
| Business models EB-EW-E2 / EB-EW-E3 | Should work |
| Temperature monitors (Wi-Fi/Ethernet) | Supported from Eyedro's documented local API format |
| Flow meters (Wi-Fi/Ethernet) | Supported from Eyedro's documented local API format |

Pick the device type during setup: electricity monitor, temperature
monitor, or flow meter. Temperature and flow meters answer `/getdata`
with the same single-value row shape (centi-Kelvin / cumulative pulse
counts), so the setup choice is how PowerEye knows which one it is —
it never guesses, and a response that does not match the picked type
is rejected instead of shown as wrong readings.

Not supported: non-Wi-Fi wireless mesh models. Mesh nodes talk to a
separate gateway, and there is no documented local answer from the
gateway for its nodes, so PowerEye cannot read them locally.

## How it works

The integration polls `http://<device-ip>/getdata` on your local network —
one request per poll, shared by all entities. Parallel requests have been
reported to crash a device's local API, so setup validation and polling
for the same host (and hostname/IP aliases that resolve to the same
address) are serialised. Other software polling the same device at the
same time can still overlap, so disable any old YAML/REST poller. Default
poll interval is 10 seconds — the same as the community YAML workaround's
`scan_interval: 10` — adjustable from 10 to 300 seconds in the integration
options if you want to poll less often. If the device stops answering,
entities become unavailable (never a fake zero) and polling backs off
until it returns.

Port: newer (Gen6+) devices serve the API on port **80** by default, with
8080 kept for compatibility. Gen5 / EYEFI-2 era devices typically use
port **8080**, and need to connect to MyEyedro **once** before the local
API is enabled. During setup you can leave the port empty and the
integration will try 80, then 8080, and remember which one worked.

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace

PowerEye is in the Marketplace default catalogue.

1. In Home Assistant, open **Settings → Marketplace** and search for
   **PowerEye**.
2. Install **PowerEye**, then restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → PowerEye**.

### Manual

1. Open your Home Assistant **config** folder — the folder containing
   `configuration.yaml`.
2. If there is no `custom_components` folder inside it, create one.
   That is normal — it only exists once you install a custom integration.
3. Copy the whole `eyedro` folder from this repository's
   `custom_components/` folder into `config/custom_components/`.
4. Check the result is exactly
   `config/custom_components/eyedro/manifest.json`. It must not be
   `config/custom_components/eyedro/eyedro/manifest.json`, and do not copy
   only the files inside `eyedro` loose into `custom_components`.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration → PowerEye**.

Marketplace above is easier and does all of this for you.
<!-- ha-marketplace:exclude-end -->

## Setup

1. Find the monitor's IP address in your router's client list. Give it a
   **DHCP reservation** so the address does not change. The local API
   returns no serial number, so the integration stores a stable identity
   for the config entry; if the address does change, use **Reconfigure**
   and the existing device, entities, history, and energy totals are kept.
2. In Home Assistant: **Settings → Devices & services → Add integration →
   PowerEye**.
3. Pick the **device type**: electricity monitor, temperature monitor,
   or flow meter.
4. Enter only the hostname or IP address — for example `192.168.1.50` or
   `eyedro.local`. Do not include `http://`, a path, or a port in the host
   field. Leave the port empty unless you know it.
5. Name it something useful if you have more than one unit (for example
   "Grid" and "Solar"). Multiple different units are supported — add the
   integration once per device. The same host cannot be added again on the
   other port, and a hostname/IP pair for the same device is blocked when
   it resolves to the same address. If the wrong device type was picked,
   **Reconfigure** can correct it; entities and history are kept.

## Entities

### Electricity monitors

Per current sensor (channel), detected during setup — 1, 2, 3, or 4
channels. The channel count is then locked for that config entry: if a
later response reports a different count, entities become unavailable
instead of totals silently shrinking or growing. If you replace the
hardware or legitimately change the channel count, use **Reconfigure** so
the new count is validated and stored.

- **Channel N Power** (W, signed)
- **Channel N Voltage** (V)
- **Channel N Current** (A)
- **Channel N Power factor** (%)

Totals and averages across all channels:

- **Total power** (W, signed)
- **Total current** (A)
- **Average voltage** (V)
- **Average power factor** (%)
- **Energy imported** (kWh, `total_increasing`) — integrated from positive
  total power
- **Energy exported** (kWh, `total_increasing`) — integrated from negative
  total power
- **Total energy** (kWh, `total`) — net energy integrated from signed
  total power, so it rises while importing and falls while exporting,
  exactly like the YAML workaround's Riemann-sum sensor. It is
  deliberately **not** `total_increasing`: a total that can go down
  would be misread by Home Assistant as a meter reset. It displays
  rounded to 2 decimals (the YAML used `round: 2`); the stored value
  keeps full precision.

Energy totals survive Home Assistant restarts. Time when the device or
Home Assistant is offline is **not** counted as consumption or export —
the totals simply pause and resume.

Optional entities, created only when you set them up in the
integration **options** (Settings → Devices & services → PowerEye →
Configure) — the local equivalents of the MyEyedro cloud bill, alert,
and naming features, calculated on your own network:

- **Cost per hour / Cost today / Cost this month / Current rate** — the MyEyedro
  cloud bill calculation, built into the integration and calculated
  locally. Set up your **rate plan** in options from your electric
  bill (the cloud portal does not pull rates automatically either —
  you type them in there too):
  - **Flat** — one electricity price per kWh (for example `0.145`
    for 14.5 cents/kWh).
  - **Time-of-use** — peak and off-peak prices, peak start/end hour
    (local time), optional weekends all off-peak. Each poll is
    priced at the rate active at that time.
  - **Tiered** — first X kWh each billing cycle at the flat price,
    above that at the tier-2 price; the tier counter resets with
    the billing cycle and survives restarts.
  - Optional **seasonal prices** for flat and time-of-use plans:
    summer runs from the summer start month until the winter start
    month, winter the rest of the year; a seasonal price above `0`
    overrides the matching base price. Enter summer/winter rates
    from your bill or utility website — no rate presets are baked
    in, because published rates change and would go stale. Tiered
    plans always use the base prices.
  - Optional **fixed daily charge** (the bill's basic/service
    charge) added once per day, an optional **billing cycle start
    day** (1–28) so cost this month and the tier counter reset on
    your bill date instead of the 1st, optional **taxes/fees
    percent** added on top of the net energy cost plus daily
    charge (entered prices are assumed to **exclude** tax — leave
    it `0` if your rates already include it), and an optional
    **export price** crediting exported energy: blank means the
    current import price (net metering), `0` means no credit.
  - **Current rate** shows the price per kWh in effect right now
    under your plan (including taxes/fees percent), with plan type
    and next change time attributes — usable on cards, in
    automations, or as the Energy dashboard price entity.
  Cost today resets at local midnight, cost this month on the
  billing cycle start day, and both survive restarts. Currency
  follows Home Assistant's configured currency. Changing rates
  does not rewrite cost already counted. **Or skip all of this**: leave prices at `0`, no cost
  sensors are created, and use Home Assistant's Energy dashboard
  cost setup instead — your choice. The in-integration sensors
  exist for cards and automations either way.
- **High power** (binary sensor) — set a **high-power alert
  threshold** in watts. It turns on above the threshold and off 5%
  below it (no flapping), and crossing fires an `eyedro_high_power`
  event (clearing fires `eyedro_high_power_cleared`) for notification
  automations. The device going offline/returning fires
  `eyedro_device_offline` / `eyedro_device_online`.
- **Channel names** — name each channel in options (for example
  "Kitchen", "Solar"). That channel's entities rename to match;
  unique IDs never change and existing entity IDs/history are kept.

One diagnostic entity:

- **Last successful update** (timestamp, in the device's Diagnostic
  section) — when the monitor last answered. If readings look stuck,
  check this first: if the time keeps advancing, the device is fine
  and the load is just steady; if it stops, the device or network is
  the problem. It stays visible even while the device is unreachable.

### Temperature monitors

- **Channel N Temperature** (°C) — one per sensor row reported by the
  device (Eyedro documents two). Home Assistant converts the display
  unit if you prefer °F. Channel names in options rename them, for
  example "Flow pipe" and "Return pipe". Values outside a broad
  physical range are rejected rather than displayed.

### Flow meters

- **Channel N Pulse count** — the device's cumulative pulse count
  since its last reset, one per sensor row (Eyedro documents two).
- **Channel N Volume** and **Channel N Flow rate** (per minute) —
  created only when you set **pulses per unit** and the **unit**
  (litre, gallon, or cubic foot) in the integration options, from
  the meter's spec plate (for example 1000 pulses per litre). Volume
  is pulse count divided by pulses per unit. Flow rate is worked out
  from the pulse change between polls; it shows unknown — not zero —
  on the first poll, after a device reset, and after an offline gap,
  because the rate over those intervals is not known. Pulse count
  and volume keep counting across gaps and resets, and Home
  Assistant statistics handle the reset.

Temperature and flow entries also get the **Last successful update**
diagnostic entity and channel names. Cost, energy, high-power
alerts, and the dashboard card are electricity features and do not
appear on temperature or flow entries.

## Coming from the YAML workaround?

Everything in the community thread's YAML (and its Node-RED flow) is in
this integration — nothing is lost by switching:

| YAML / Node-RED | This integration | Notes |
|---|---|---|
| REST `http://<ip>:8080/getdata`, `scan_interval: 10` | Built-in polling, 10 s default | One request per poll, all entities from it. Port 80 is also tried automatically (newer models). |
| Eyedro total power (kW) | **Total power** (W) | Same value, different unit: 1.92 kW = 1920 W. Home Assistant can show it in kW from the entity settings if you prefer. |
| Eyedro total current (A) | **Total current** (A) | Same sum, any channel count (YAML was hard-coded to 2). |
| Eyedro average voltage (V) | **Average voltage** (V) | Same mean, any channel count. |
| Eyedro average power factor (%) | **Average power factor** (%) | Same formula, any channel count. |
| Eyedro total energy (Riemann sum, kWh) | **Total energy** (kWh, net) | Same signed integration. New here: it restores across restarts and offline gaps are not counted. |
| Node-RED per-channel PF / V / A / kW (channels 1–3) | **Channel N Power factor / Voltage / Current / Power** | Power factor is % here instead of a 0–1 ratio, power is W instead of kW; Home Assistant converts display units. Channels are auto-detected, not fixed at 3. |
| — (not in the YAML) | **Energy imported** + **Energy exported** | The net total split into its two directions, for the Energy dashboard. |
| Second Eyedro: duplicate-key errors | Add the integration again | Each unit gets its own device and entities; unique IDs are prefixed with the unit's stable device ID instead of one shared `eyedro_total_power`. |

One thing that does not carry over: your old YAML entities' history.
The integration's entities are new, so long-term statistics start fresh
(you can keep the YAML sensors running alongside during a transition —
but that means two pollers hitting the device; prefer a short overlap,
and never parallel bursts).

## Dashboard card — pick your design

The card is for electricity monitors. The integration ships with its
own dashboard card. No extra download,
no YAML: install or update the integration, restart Home Assistant,
and the card is there.

**Add it:**

1. Open the dashboard you want it on and tap **Edit dashboard**
   (pencil icon, top right).
2. Tap **Add card**.
3. Pick **PowerEye** from the card list.
4. In the card editor, pick your **Design** from the dropdown.
5. Tap **Save**. The card finds your Eyedro readings by itself.

**The three designs:**

- **Highlights** — live power big at the top with a bar, a graph of
  today by the hour (kWh per hour), **Today's total** with a projected
  total for the full day, and **Maximum / Minimum demand** for today.
  If you enter your electricity rate in the card editor, it also shows
  **Cost today** and **Current rate**; leave the rate empty and those
  two tiles stay hidden — the card never invents a price. The graph
  and today's numbers come from Home Assistant's recorder statistics
  (the same source as the Energy dashboard), refreshed every few
  minutes, so they fill in as the day goes on. The
  projection is a plain estimate: today's use so far scaled up by
  how much of the day has passed.
- **Simple** — a clean list: totals, averages, imported / exported /
  total energy, then each sensor's readings.
- **Big numbers** — large tiles for total power, imported, exported,
  total energy, voltage, and current. Good for a wall tablet.

You can switch designs any time: edit the card and change the
dropdown. Nothing else to redo.

**More than one Eyedro?** The card uses the first unit it finds.
To point a card at a specific unit, open its editor and fill in
**Which Eyedro** with the start of that unit's entity ids (for
example `sensor.solar_`), or set the entity overrides there.
Entity ids are listed under **Settings → Devices & services →
PowerEye**.

**YAML instead (optional):**

```yaml
type: custom:eyedro-card
design: highlights   # highlights | simple | big
title: Eyedro        # optional
rate: 0.17           # optional, price per kWh — enables cost tiles
currency: "$"        # optional
# entity_prefix: sensor.solar_   # optional, multi-device homes
```

If the card does not appear in the Add-card list right after
installing or updating, restart Home Assistant and hard-refresh the
browser/app once. On YAML-mode dashboards, also add
`/eyedro-static/eyedro-card.js` as a **module** resource in your
dashboard YAML — storage-mode dashboards (the default) need no
resource step.

## History and reports

There is no separate history store in this integration, on purpose:
Home Assistant's recorder already keeps long-term statistics for every
sensor here, the Energy dashboard graphs day/week/month/year from
them, and the bundled card shows today by the hour. That covers what
the MyEyedro cloud history/reports do, without duplicating years of
data inside the integration. History starts when you install — the
cloud's past data cannot be imported locally, because the device
itself only reports the present moment.

## Energy dashboard

In **Settings → Dashboards → Energy**, add **Energy imported** as grid
consumption and **Energy exported** as return to grid. That pair is the
Energy-dashboard choice — do not use **Total energy** there: it is the
net figure (imported minus exported), kept for parity with the YAML
workaround. Which of imported/exported is meaningful depends on where
the current sensors are clamped (see below).

## Sign and current-sensor direction — important

Power is signed. What positive and negative mean depends on which way the
current sensors (CTs) face and what they are clamped around:

- One unit clamped on the main feed measures **net** flow: positive is
  importing from the grid, negative is exporting (for example solar
  surplus). It cannot separate "house consumption" from "solar
  production" on its own.
- One unit clamped only on a solar feed measures production; the sign
  depends on CT direction, and you may see production as negative power.
  If so, either flip the CTs or use the exported total as your solar
  production in the Energy dashboard.
- To measure grid **and** solar separately, you need two units (or a
  multi-channel unit with channels on each feed — note the totals here sum
  all channels of one unit).

If your numbers look backwards, check CT direction first.

## Security note

Eyedro's local API has **no authentication** — anyone on your local
network can read it. That is the device's design, not something this
integration adds. Never port-forward the device or expose it to the
internet.

## Something wrong? Get debug logs in 1 minute

If anything misbehaves, these two files are what fixes it. Both come
from the same menu, no YAML, no restart:

1. In Home Assistant: **Settings → Devices & services → PowerEye**.
2. Open the **three-dot menu** (top right, or next to the PowerEye entry)
   and tap **Enable debug logging**.
3. Wait **1–2 minutes**, or do whatever makes the problem happen.
4. Same menu → **Disable debug logging**. Home Assistant then offers
   the log file for download — save it.
5. Same menu → **Download diagnostics**. Save that file too.
6. Open a GitHub issue on this repository and attach **both files**.
   The bug-report form walks you through it.

What is in them:

- **Diagnostics** — integration and Home Assistant versions, your
  settings (port, poll interval), connection state (last successful
  update, failed polls, last error), latest readings, and energy
  totals. Your device's **IP address is removed**. This integration
  has no account, password, or token, so there are no credentials in
  either file.
- **Debug log** — one line per poll (channels, total watts, energy
  totals), connection failures with the retry backoff, and setup
  attempts (which port was tried, what answered). It may contain your
  device's **local IP address** (for example `192.168.1.50`) — that is
  only reachable inside your home network, but check the file before
  posting if you would rather not share it.

Turn debug logging off when you are done (step 4 does that): left on,
it writes a line every poll and uses disk space for nothing.

<details>
<summary>Fallback: turn debug logging on in YAML instead</summary>

Only needed if the problem happens while Home Assistant is starting,
before you can tap the menu. Add this to `configuration.yaml` and
restart Home Assistant, then get the log from **Settings → System →
Logs**:

```yaml
logger:
  logs:
    custom_components.eyedro: debug
```

Remove it again when you are done. For everything else, the menu
button above is the way — it needs no restart and turns itself off.

</details>

## Troubleshooting

- **Cannot connect during setup:** check the IP, that the device is
  powered and on the same network, and try the other port (80 vs 8080).
  Gen5 / EYEFI-2 devices must have connected to MyEyedro once before the
  local API answers.
- **Invalid host:** enter only the hostname or IP address. Remove
  `http://`, any `/path`, and any `:port` from the host field; put the port
  in the separate port field or leave it empty.
- **Already configured:** that host/device is already added. Do not add it
  again on port 80 and 8080, or once by hostname and once by IP. Use
  **Reconfigure** on the existing entry if its address changed.
- **Invalid response:** something answered at that address, but it was not
  plausible Eyedro data for the device type picked — most likely the
  wrong IP or port, the wrong device type, an unsupported model, or a
  channel count different from setup. If the hardware, channel count,
  or device type legitimately changed, use **Reconfigure**.
- **Entities unavailable:** the device stopped answering. Check power and
  Wi-Fi; entities recover on their own when it returns.
- **Energy totals look low after an outage:** by design — offline time is
  not estimated or backfilled.

## References

- Eyedro local API: <https://eyedro.com/local-api-data-integration/>
- Eyedro `/getdata` sample code:
  <https://eyedro.com/eyedro-getdata-api-command-sample-code/>
- Eyedro temperature meter local API:
  <https://eyedro.com/docs/temperature-meter-product-guide/local-api/>
- Eyedro flow meter local API:
  <https://eyedro.com/docs/flow-meter-product-guide/local-api/>
- Community request this answers:
  <https://community.home-assistant.io/t/integration-request-eyedro-solar-ready-home-wifi-energy-monitor-eyefi-2/246656>
