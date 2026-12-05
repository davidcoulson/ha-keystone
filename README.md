# Keystone for Home Assistant

Monitors a [Keystone](https://github.com/seeARMS/keystone) virtual UniFi AI Port from Home
Assistant, by polling Keystone's status API (`/api/status`). It only reads that API and never
changes anything in Keystone.

## Install

1. Add this repository to HACS as a custom repository (category: Integration) and install
   **Keystone**, or copy `custom_components/keystone` into your config folder.
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → Keystone**, and enter the dashboard URL,
   for example `http://192.0.2.10:8088` or the URL of a reverse proxy in front of it.

If Keystone's `web.allowed_clients` is set, it must include Home Assistant's address, or your
reverse proxy's address. Otherwise setup fails with "Keystone refused Home Assistant's address".

## Entities

**Keystone AI Port** device:

| Entity | |
| --- | --- |
| Status API reachable | Whether Keystone answered the last poll (diagnostic). Stays available when Keystone is down, so you can alert on it. |
| Connected to Protect | The AI Port is adopted and its control connection to Protect is up. |
| Cameras paired / Cameras relaying | Paired cameras, and how many of them are relaying to Protect. |
| Smart detections / Audio detections | Totals since Keystone started. |
| Last error | The AI Port's last error (diagnostic). |

**One device per paired camera** (linked to the AI Port device):

| Entity | |
| --- | --- |
| AI Port relay | The relay to Protect is running. |
| AI Port smart detections / audio detections | Totals for this camera. |
| AI Port frames analyzed, AI Port hardware decode | Diagnostic, disabled by default. |

Camera devices take their name from Keystone, or else from another device with the same MAC
(UniFi Protect's first), or else the MAC. New cameras appear by themselves. Once a camera is unpaired its entities go unavailable, and
you can delete its device from the device page.

The polling interval (60 s by default) is in the integration's options.

## Example alert

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.keystone_ai_port_connected_to_protect
    to: "off"
    for: { minutes: 5 }
  - trigger: numeric_state
    entity_id: sensor.keystone_ai_port_cameras_relaying
    below: sensor.keystone_ai_port_cameras_paired
    for: { minutes: 10 }
actions:
  - action: notify.notify
    data:
      message: Keystone AI Port needs a look.
```

## Updating without a restart

The integration includes [hot reload](https://github.com/davidcoulson/ha-hot-reload). After
an update downloads, run the action `keystone.reload_code` to load the new code without
restarting Home Assistant.

## Development

```
uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements_test.txt ruff
.venv/bin/pytest
```

`custom_components/keystone/hot_reload.py` is copied unchanged from ha-hot-reload and is tested
there.

## Credits

The icon is Keystone's own mark, from [seeARMS/keystone](https://github.com/seeARMS/keystone)
(`docs/images/icon.svg`, Apache License 2.0), rendered to PNG unchanged.
