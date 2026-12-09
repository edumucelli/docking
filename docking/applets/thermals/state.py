# Author: Eduardo Mucelli Rezende Oliveira
# E-mail: edumucelli@gmail.com
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.

"""Thermal backend, parsing, and formatting helpers for the Thermals applet."""

from __future__ import annotations

import datetime as dt
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docking.applets import temperature as temperature_display
from docking.applets.live_state import (
    live_freshness_lines,
    live_state_error,
    live_state_label,
    refresh_recovery_label,
    resolve_live_status,
)
from docking.applets.tooltip import structured_tooltip
from docking.core.math import clamp
from docking.i18n import _
from docking.log import get_logger

SENSORS_BIN = "sensors"
SENSORS_TIMEOUT_S = 0.6
REFRESH_INTERVAL_S = 5
STARTUP_FETCH_DELAY_S = 1
HWMON_DIR = Path("/sys/class/hwmon")
THERMAL_DIR = Path("/sys/class/thermal")
TemperatureUnit = temperature_display.TemperatureUnit
format_temperature_compact = temperature_display.format_temperature_compact
normalize_temperature_unit = temperature_display.normalize_temperature_unit
temperature_unit_label = temperature_display.temperature_unit_label

log = get_logger(name="thermals.state")

_TEMP_RE = re.compile(
    r"^\s*([^:]+):\s*\+?(-?\d+(?:\.\d+)?)\s*(?:C|\N{DEGREE SIGN}C)\b",
    re.IGNORECASE,
)
_FAN_RE = re.compile(
    r"^\s*([^:]+):\s*(\d+(?:\.\d+)?)\s*RPM\b",
    re.IGNORECASE,
)
SensorKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class ThermalReading:
    """One temperature reading from a supported sensor backend."""

    chip: str
    label: str
    celsius: float

    @property
    def key(self) -> SensorKey:
        return self.chip, self.label


@dataclass(frozen=True, slots=True)
class FanReading:
    """One fan speed reading from lm-sensors."""

    chip: str
    label: str
    rpm: int


@dataclass(frozen=True, slots=True)
class ThermalSnapshot:
    """Current temperatures and fastest fan."""

    available: bool
    hottest: ThermalReading | None = None
    fan: FanReading | None = None
    error: str = ""
    temperatures: tuple[ThermalReading, ...] = ()

    @classmethod
    def from_readings(
        cls, temperatures: Iterable[ThermalReading], *, fan: FanReading | None = None
    ) -> ThermalSnapshot:
        readings = tuple(temperatures)
        return cls(
            available=True,
            hottest=max(readings, key=lambda reading: reading.celsius, default=None),
            fan=fan,
            temperatures=readings,
        )

    def named_sensors(self) -> dict[SensorKey, ThermalReading]:
        """Find sensors whose reported names identify one reading."""
        counts = Counter(reading.key for reading in self.temperatures)
        return {
            reading.key: reading
            for reading in self.temperatures
            if reading.label and counts[reading.key] == 1
        }

    def displayed_temperature(self, sensor: SensorKey | None) -> ThermalReading | None:
        if sensor is None:
            return self.hottest
        return self.named_sensors().get(sensor)


@dataclass(frozen=True, slots=True)
class ThermalsPrefs:
    """Persisted Thermals applet preferences."""

    temperature_unit: TemperatureUnit = TemperatureUnit.CELSIUS
    icon_sensor: SensorKey | None = None


def prefs_from_mapping(prefs: Mapping[str, Any] | None) -> ThermalsPrefs:
    """Build preferences from persisted values."""
    if not prefs:
        return ThermalsPrefs()
    sensor = prefs.get("icon_sensor")
    icon_sensor = None
    if isinstance(sensor, (list, tuple)) and len(sensor) == 2:
        chip, label = sensor
        if isinstance(chip, str) and isinstance(label, str) and label:
            icon_sensor = (chip, label)
    return ThermalsPrefs(
        temperature_unit=normalize_temperature_unit(prefs.get("temperature_unit")),
        icon_sensor=icon_sensor,
    )


def prefs_payload(*, temperature_unit: TemperatureUnit) -> dict[str, object]:
    """Build payload used by save_prefs()."""
    return {"temperature_unit": normalize_temperature_unit(temperature_unit).value}


def parse_sensors_output(text: str) -> ThermalSnapshot:
    """Parse human-readable ``sensors`` output.

    Keep the named temperatures and the highest reported fan RPM.
    """
    current_chip = ""
    temperatures: list[ThermalReading] = []
    fastest_fan: FanReading | None = None

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            current_chip = ""
            continue
        if ":" not in stripped and not line[:1].isspace():
            current_chip = stripped
            continue
        if stripped.lower().startswith("adapter:"):
            continue

        temp_match = _TEMP_RE.match(stripped)
        if temp_match:
            temperatures.append(
                ThermalReading(
                    chip=current_chip,
                    label=clean_label(temp_match.group(1)),
                    celsius=float(temp_match.group(2)),
                )
            )
            continue

        fan_match = _FAN_RE.match(stripped)
        if fan_match:
            reading = FanReading(
                chip=current_chip,
                label=clean_label(fan_match.group(1)),
                rpm=round(float(fan_match.group(2))),
            )
            if fastest_fan is None or reading.rpm > fastest_fan.rpm:
                fastest_fan = reading

    return ThermalSnapshot.from_readings(temperatures, fan=fastest_fan)


def build_tooltip(
    *,
    snapshot: ThermalSnapshot | None,
    loading: bool = False,
    error: str | None = None,
    temperature_unit: TemperatureUnit = TemperatureUnit.CELSIUS,
    icon_sensor: SensorKey | None = None,
    updated_at: dt.datetime | str | None = None,
    cadence_seconds: int | None = None,
) -> str:
    """Build tooltip text for Thermals."""
    snapshot_error = snapshot.error if snapshot is not None else ""
    state_error = error or snapshot_error
    status = resolve_live_status(
        has_data=snapshot is not None and snapshot.available and not snapshot.error,
        loading=loading,
        error=state_error,
        updated_at=updated_at,
    )
    if snapshot is None:
        return structured_tooltip(
            title=_("Thermals"),
            primary=live_state_label(status),
            freshness=live_freshness_lines(
                status=status,
                updated_at=updated_at,
                cadence_seconds=cadence_seconds,
                cadence_verb=_("Samples"),
            ),
            error=live_state_error(status=status, error=state_error),
            recovery=refresh_recovery_label(status),
        )
    if not snapshot.available:
        return structured_tooltip(
            title=_("Thermals"),
            freshness=live_freshness_lines(
                status=status,
                updated_at=updated_at,
                cadence_seconds=cadence_seconds,
                cadence_verb=_("Samples"),
            ),
            error=snapshot.error or _("lm-sensors not installed"),
            recovery=refresh_recovery_label(status),
        )
    if snapshot.error:
        return structured_tooltip(
            title=_("Thermals"),
            freshness=live_freshness_lines(
                status=status,
                updated_at=updated_at,
                cadence_seconds=cadence_seconds,
                cadence_verb=_("Samples"),
            ),
            error=snapshot.error,
            recovery=refresh_recovery_label(status),
        )

    primary = None
    details = []
    if snapshot.hottest is not None:
        primary = _("Hot: {label} {temp}").format(
            label=reading_label(snapshot.hottest),
            temp=format_temperature(
                snapshot.hottest.celsius,
                temperature_unit=temperature_unit,
            ),
        )
    else:
        primary = _("Hot: unavailable")

    if icon_sensor is not None:
        pinned = snapshot.displayed_temperature(icon_sensor)
        label = sensor_label(icon_sensor)
        if pinned is None:
            details.append(_("Icon sensor unavailable: {label}").format(label=label))
        else:
            details.append(
                _("Icon: {label} {temp}").format(
                    label=label,
                    temp=format_temperature(
                        pinned.celsius, temperature_unit=temperature_unit
                    ),
                )
            )

    if snapshot.fan is not None:
        details.append(
            _("Fan: {label} {rpm}").format(
                label=reading_label(snapshot.fan),
                rpm=format_rpm(snapshot.fan.rpm),
            )
        )
    else:
        details.append(_("Fan: unavailable"))
    return structured_tooltip(
        title=_("Thermals"),
        primary=primary,
        details=details,
        freshness=live_freshness_lines(
            status=status,
            updated_at=updated_at,
            cadence_seconds=cadence_seconds,
            cadence_verb=_("Samples"),
        ),
        error=live_state_error(status=status, error=state_error),
        recovery=refresh_recovery_label(status),
    )


def reading_label(reading: ThermalReading | FanReading) -> str:
    """Return a compact label that keeps chip context when useful."""
    return sensor_label((reading.chip, reading.label))


def sensor_label(sensor: SensorKey) -> str:
    return " ".join(part for part in sensor if part)


def format_temperature(
    celsius: float | None,
    *,
    temperature_unit: TemperatureUnit = TemperatureUnit.CELSIUS,
) -> str:
    """Format full thermal readings with one decimal and a unit suffix."""
    return temperature_display.format_temperature(
        celsius,
        temperature_unit=temperature_unit,
        precision=1,
    )


def format_rpm(rpm: int | None) -> str:
    if rpm is None:
        return "--"
    return f"{rpm} RPM"


def format_rpm_compact(rpm: int | None) -> str:
    if rpm is None:
        return "--"
    if rpm >= 10_000:
        return f"{rpm // 1000}k"
    if rpm >= 1000:
        return f"{rpm / 1000:.1f}k"
    return str(rpm)


def thermal_level(celsius: float | None) -> float:
    """Map temperature to a 0..1 visual severity value."""
    if celsius is None:
        return 0.0
    return clamp((celsius - 35.0) / 55.0, 0.0, 1.0)


def thermal_color(celsius: float | None) -> tuple[float, float, float]:
    """Green -> amber -> red color ramp for temperature."""
    level = thermal_level(celsius)
    if level < 0.5:
        ratio = level / 0.5
        return (0.18 + 0.72 * ratio, 0.72 - 0.17 * ratio, 0.38 - 0.22 * ratio)
    ratio = (level - 0.5) / 0.5
    return (0.90 + 0.04 * ratio, 0.55 - 0.34 * ratio, 0.16 - 0.06 * ratio)


def clean_label(value: str) -> str:
    return " ".join(value.strip().split())
