"""Constants for the Keystone integration."""

from __future__ import annotations

DOMAIN = "keystone"

CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_VERIFY_SSL = True
DEFAULT_SCAN_INTERVAL = 60
MIN_SCAN_INTERVAL = 15
MAX_SCAN_INTERVAL = 600

REQUEST_TIMEOUT = 10
STATUS_PATH = "/api/status"
