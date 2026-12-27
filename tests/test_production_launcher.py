import pytest

from scripts.start_production import (
    DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS,
    _parse_timeout_seconds,
)


def test_mcp_startup_timeout_defaults_to_two_minutes(monkeypatch):
    monkeypatch.delenv("MCP_STARTUP_TIMEOUT_SECONDS", raising=False)

    assert DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS == 120.0
    assert _parse_timeout_seconds(
        "MCP_STARTUP_TIMEOUT_SECONDS",
        DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS,
    ) == 120.0


def test_blank_mcp_startup_timeout_uses_default(monkeypatch):
    monkeypatch.setenv("MCP_STARTUP_TIMEOUT_SECONDS", "")

    assert _parse_timeout_seconds("MCP_STARTUP_TIMEOUT_SECONDS", 120.0) == 120.0


def test_mcp_startup_timeout_accepts_positive_custom_value(monkeypatch):
    monkeypatch.setenv("MCP_STARTUP_TIMEOUT_SECONDS", "180")

    assert _parse_timeout_seconds("MCP_STARTUP_TIMEOUT_SECONDS", 120.0) == 180.0


@pytest.mark.parametrize("value", ["abc", "0", "-1", "nan", "inf", "-inf"])
def test_mcp_startup_timeout_rejects_invalid_values(monkeypatch, value):
    monkeypatch.setenv("MCP_STARTUP_TIMEOUT_SECONDS", value)

    with pytest.raises(ValueError, match="MCP_STARTUP_TIMEOUT_SECONDS"):
        _parse_timeout_seconds("MCP_STARTUP_TIMEOUT_SECONDS", 120.0)
