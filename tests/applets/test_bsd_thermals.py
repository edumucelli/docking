"""BSD integration regression tests at their owning boundaries."""

import sys

from docking.applets.thermals.implementations.bsd import backend as bsd
from docking.applets.thermals.implementations.bsd import openbsd


def test_openbsd_sensors_ignore_voltages_and_fans(monkeypatch):
    monkeypatch.setattr(sys, "platform", "openbsd7")
    monkeypatch.setattr(
        openbsd,
        "command",
        lambda argv: (
            "hw.sensors.cpu0.temp0=47.00 degC\nhw.sensors.acpitz0.temp0=45.00 degC\nhw.sensors.it0.fan0=800 RPM"
        ),
    )
    assert bsd.temperatures() == [
        ("hw.sensors.cpu0.temp0", 47.0),
        ("hw.sensors.acpitz0.temp0", 45.0),
    ]
    snapshot = bsd.BsdThermalsBackend().get_snapshot()
    assert snapshot.hottest is not None
    assert snapshot.hottest.label == "hw.sensors.cpu0.temp0"
    assert set(snapshot.named_sensors()) == {
        ("", "hw.sensors.cpu0.temp0"),
        ("", "hw.sensors.acpitz0.temp0"),
    }
