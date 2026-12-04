"""The VIN stays out of diagnostics and logs."""

from __future__ import annotations

import json

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.ford_assistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.ford_assistant.logic import hide_vin
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from .test_init import VIN, _entity_id, _setup, ford  # noqa: F401


def test_hide_vin_any_case_and_keys() -> None:
    data = {
        f"lock.fordpass_{VIN.lower()}_doorlock": [f"VIN: {VIN}", 3, None],
        "nested": ({"tag": f"ford-doors-{VIN}"},),
    }
    assert hide_vin(data, VIN) == {
        "lock.fordpass_<vin>_doorlock": ["VIN: <vin>", 3, None],
        "nested": [{"tag": "ford-doors-<vin>"}],
    }
    assert hide_vin("unchanged", "") == "unchanged"


async def test_diagnostics_have_no_vin(hass: HomeAssistant, ford: str) -> None:
    # The Ford integration names its device "VIN: ...", which ends up in every
    # entity's friendly name.
    hass.states.async_set(
        _entity_id("lock"), "locked", {"friendly_name": f"VIN: {VIN} Door lock"}
    )
    entry = await _setup(hass, ford)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diagnostics, default=str).lower()
    assert VIN.lower() not in text
    assert "<vin>" in text


async def test_failed_command_log_has_no_vin(
    hass: HomeAssistant, ford: str, caplog: pytest.LogCaptureFixture
) -> None:
    async def _fail(call: ServiceCall) -> None:
        raise HomeAssistantError(f"Vehicle {VIN} did not answer")

    hass.services.async_register("lock", "lock", _fail)
    entry = await _setup(hass, ford)
    assert not await entry.runtime_data._call("lock", "lock", "lock")
    assert "lock.lock on" in caplog.text
    assert VIN.lower() not in caplog.text.lower()


async def test_failed_notify_log_has_no_vin(
    hass: HomeAssistant, ford: str, caplog: pytest.LogCaptureFixture
) -> None:
    entry = await _setup(hass, ford)

    async def _fail(call: ServiceCall) -> None:
        raise HomeAssistantError(f"Bad tag ford-doors-{VIN}")

    hass.services.async_register("notify", "mobile_app_my_phone", _fail)
    await entry.runtime_data._notify("doors", "Doors", "Open")
    await hass.async_block_till_done()
    assert "Could not notify" in caplog.text
    assert VIN.lower() not in caplog.text.lower()


async def test_calls_still_work(hass: HomeAssistant, ford: str) -> None:
    calls = async_mock_service(hass, "lock", "lock")
    entry = await _setup(hass, ford)
    assert await entry.runtime_data._call("lock", "lock", "lock")
    assert calls[-1].data["entity_id"] == _entity_id("lock")
