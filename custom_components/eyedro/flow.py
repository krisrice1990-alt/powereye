"""Flow-rate derivation from cumulative pulse counts.

Pure module (no Home Assistant imports) so the math is unit-testable.

An Eyedro flow meter reports only a cumulative pulse count since the
last device reset (see api.py). Volume is that count divided by the
user's pulses-per-unit. Flow rate is derived here from the pulse
delta between consecutive polls over the elapsed time.

Honesty rules, same as energy.py:
- The first sample only sets a baseline; there is no rate yet.
- A device reset (count goes down) yields no rate for that interval
  and resets the baseline. The volume entity is ``total_increasing``,
  so Home Assistant statistics handle the reset there.
- A gap longer than ``max_gap_seconds`` (device offline, HA down)
  yields no rate: the average over an outage would be a made-up
  number presented as the current rate. The baseline resets at the
  next sample. Pulse counts themselves are cumulative, so no volume
  is lost across a gap — only the rate is unknown.
- Rates are never negative.
"""

from __future__ import annotations

import logging

_LOGGER = logging.getLogger(__name__)


def pulse_volume(pulse_count: int, pulses_per_unit: float) -> float | None:
    """Volume for a cumulative pulse count, or None when unconfigured."""
    if not pulses_per_unit or pulses_per_unit <= 0:
        return None
    return pulse_count / pulses_per_unit


class FlowRateTracker:
    """Derive pulses-per-minute from cumulative pulse samples."""

    def __init__(self, max_gap_seconds: float = 120) -> None:
        self.max_gap_seconds = max_gap_seconds
        self.rate_pulses_per_minute: float | None = None
        self._last_count: int | None = None
        self._last_time: float | None = None

    def update(self, pulse_count: int, now: float) -> float | None:
        """Feed one cumulative count taken at time ``now`` (seconds).

        Returns pulses per minute, or None when no honest rate exists
        for this interval (first sample, reset, gap, clock step).
        """
        last_count = self._last_count
        last_time = self._last_time
        self._last_count = pulse_count
        self._last_time = now
        if last_count is None or last_time is None:
            self.rate_pulses_per_minute = None
            return None

        dt = now - last_time
        if dt <= 0 or dt > self.max_gap_seconds:
            _LOGGER.debug(
                "Flow rate skipped: %.0f s between samples (limit %.0f s)",
                dt,
                self.max_gap_seconds,
            )
            self.rate_pulses_per_minute = None
            return None
        if pulse_count < last_count:
            # Device reset (or replacement): the count restarted, so
            # this interval's flow is unknown, never negative.
            _LOGGER.debug(
                "Flow pulse count reset: %d -> %d; rate unknown this poll",
                last_count,
                pulse_count,
            )
            self.rate_pulses_per_minute = None
            return None

        self.rate_pulses_per_minute = (pulse_count - last_count) / dt * 60.0
        return self.rate_pulses_per_minute

    def rate_per_minute(self, pulses_per_unit: float) -> float | None:
        """Current rate in volume units per minute, or None."""
        if self.rate_pulses_per_minute is None:
            return None
        if not pulses_per_unit or pulses_per_unit <= 0:
            return None
        return self.rate_pulses_per_minute / pulses_per_unit
