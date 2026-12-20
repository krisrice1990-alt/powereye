"""Tests for temperature/flow /getdata parsing and flow-rate math.

Examples are Eyedro's documented ones:
- Temperature: {"data": [[29593], [29553]]} centi-Kelvin
  (29593 = 22.78 °C, 29553 = 22.38 °C).
  https://eyedro.com/docs/temperature-meter-product-guide/local-api/
- Flow: {"data": [[24284], [0]]} cumulative pulse counts.
  https://eyedro.com/docs/flow-meter-product-guide/local-api/
"""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _load import load  # noqa: E402

api = load("api")
const = load("const")
flow = load("flow")


class TestTemperatureParsing(unittest.TestCase):
    def test_documented_example(self):
        readings = api.parse_getdata(
            {"data": [[29593], [29553]]}, "temperature"
        )
        self.assertEqual(len(readings), 2)
        self.assertAlmostEqual(readings[0].temperature_c, 22.78)
        self.assertAlmostEqual(readings[1].temperature_c, 22.38)

    def test_freezing_and_boiling(self):
        readings = api.parse_getdata(
            {"data": [[27315], [37315]]}, "temperature"
        )
        self.assertAlmostEqual(readings[0].temperature_c, 0.0)
        self.assertAlmostEqual(readings[1].temperature_c, 100.0)

    def test_bounds_inclusive(self):
        readings = api.parse_getdata(
            {"data": [[17315], [77315]]}, "temperature"
        )
        self.assertAlmostEqual(readings[0].temperature_c, -100.0)
        self.assertAlmostEqual(readings[1].temperature_c, 500.0)

    def test_absurd_values_rejected(self):
        for row in ([0], [-1], [17314], [77316], [10**9]):
            with self.subTest(row=row):
                with self.assertRaises(api.EyedroInvalidResponseError):
                    api.parse_getdata({"data": [row]}, "temperature")


class TestFlowParsing(unittest.TestCase):
    def test_documented_example(self):
        readings = api.parse_getdata({"data": [[24284], [0]]}, "flow")
        self.assertEqual([r.pulse_count for r in readings], [24284, 0])

    def test_negative_and_absurd_counts_rejected(self):
        for row in ([-1], [10**15 + 1]):
            with self.subTest(row=row):
                with self.assertRaises(api.EyedroInvalidResponseError):
                    api.parse_getdata({"data": [row]}, "flow")


class TestWrongShapePerDeviceType(unittest.TestCase):
    """A response not matching the chosen type is rejected, not faked."""

    def test_electricity_rows_rejected_for_temperature_and_flow(self):
        payload = {"data": [[988, 11665, 11800, 1360]]}
        for device_type in ("temperature", "flow"):
            with self.subTest(device_type=device_type):
                with self.assertRaises(api.EyedroInvalidResponseError):
                    api.parse_getdata(payload, device_type)

    def test_single_value_rows_rejected_for_electricity(self):
        with self.assertRaises(api.EyedroInvalidResponseError):
            api.parse_getdata({"data": [[29593], [29553]]}, "electricity")
        # Default (no device type) is electricity, as before v0.4.0.
        with self.assertRaises(api.EyedroInvalidResponseError):
            api.parse_getdata({"data": [[29593], [29553]]})

    def test_malformed_single_value_rows_rejected(self):
        bad = [
            {"data": [[29593, 1]]},  # two fields
            {"data": [[]]},  # empty row
            {"data": [["29593"]]},  # string
            {"data": [[True]]},  # bool is not a reading
            {"data": [[29593.0]]},  # raw fields are integers
            {"data": [[29593]] * 5},  # more than 4 rows
            {"data": []},
            {},
            None,
        ]
        for payload in bad:
            for device_type in ("temperature", "flow"):
                with self.subTest(payload=repr(payload), type=device_type):
                    with self.assertRaises(api.EyedroInvalidResponseError):
                        api.parse_getdata(payload, device_type)

    def test_unknown_device_type_rejected(self):
        with self.assertRaises(api.EyedroInvalidResponseError):
            api.parse_getdata({"data": [[1]]}, "mesh")

    def test_channel_count_lock_applies_to_single_value_types(self):
        readings = api.parse_getdata({"data": [[29593], [29553]]},
                                     "temperature")
        self.assertEqual(api.ensure_channel_count(readings, 2), 2)
        with self.assertRaises(api.EyedroInvalidResponseError):
            api.ensure_channel_count(readings, 1)


class TestDeviceTypeFromData(unittest.TestCase):
    def test_existing_entry_defaults_to_electricity(self):
        # Pre-v0.4.0 entries have no device_type key.
        self.assertEqual(
            const.device_type_from_data({"host": "192.0.2.10"}),
            "electricity",
        )
        self.assertEqual(const.device_type_from_data({}), "electricity")
        self.assertEqual(const.device_type_from_data(None), "electricity")

    def test_stored_types_kept_invalid_defaults(self):
        for value in ("electricity", "temperature", "flow"):
            self.assertEqual(
                const.device_type_from_data({"device_type": value}), value
            )
        self.assertEqual(
            const.device_type_from_data({"device_type": "mesh"}),
            "electricity",
        )


class TestFlowRateTracker(unittest.TestCase):
    def test_first_sample_has_no_rate(self):
        tracker = flow.FlowRateTracker()
        self.assertIsNone(tracker.update(1000, 0.0))
        self.assertIsNone(tracker.rate_per_minute(1000))

    def test_rate_math(self):
        tracker = flow.FlowRateTracker()
        tracker.update(1000, 0.0)
        # 600 pulses in 60 s = 600 pulses/min; at 1000 pulses/litre
        # that is 0.6 L/min.
        self.assertAlmostEqual(tracker.update(1600, 60.0), 600.0)
        self.assertAlmostEqual(tracker.rate_per_minute(1000), 0.6)

    def test_zero_flow_is_zero_not_unknown(self):
        tracker = flow.FlowRateTracker()
        tracker.update(1000, 0.0)
        self.assertEqual(tracker.update(1000, 10.0), 0.0)

    def test_reset_yields_unknown_then_recovers(self):
        tracker = flow.FlowRateTracker()
        tracker.update(24284, 0.0)
        self.assertIsNone(tracker.update(12, 10.0))  # device reset
        # Next interval rates from the new baseline, never negative.
        self.assertAlmostEqual(tracker.update(112, 20.0), 600.0)

    def test_gap_yields_unknown_then_recovers(self):
        tracker = flow.FlowRateTracker(max_gap_seconds=120)
        tracker.update(1000, 0.0)
        self.assertIsNone(tracker.update(5000, 3600.0))  # 1 h outage
        self.assertAlmostEqual(tracker.update(5100, 3610.0), 600.0)

    def test_clock_step_yields_unknown(self):
        tracker = flow.FlowRateTracker()
        tracker.update(1000, 100.0)
        self.assertIsNone(tracker.update(1100, 100.0))
        self.assertIsNone(tracker.update(1200, 50.0))

    def test_volume_math_and_unconfigured(self):
        self.assertAlmostEqual(flow.pulse_volume(24284, 1000), 24.284)
        self.assertIsNone(flow.pulse_volume(24284, 0))
        self.assertIsNone(flow.pulse_volume(24284, -5))


if __name__ == "__main__":
    unittest.main()
