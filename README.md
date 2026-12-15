# ha-protondrive

Home Assistant backup agent for Proton Drive.

Backups show up as a location in **Settings → System → Backups**, and Home
Assistant handles retention itself.

## Requirements

The [protondrive-bridge](https://github.com/Aarklendoia/protondrive-bridge)
service must run on a machine Home Assistant can reach. It ships the Proton
Drive CLI, which does not run in Home Assistant's Alpine image.

## Installation

1. HACS → Custom repositories → `https://github.com/Aarklendoia/ha-protondrive` (Integration).
2. Install **Proton Drive**, restart Home Assistant.
3. Add the integration and enter the bridge URL and token. With Home Assistant
   on the host network and the bridge on the same machine, the URL is
   `http://127.0.0.1:8787`.
4. In the automatic backup settings, tick **Proton Drive**.

## Development

```bash
pip install -r requirements_test.txt ruff
ruff check custom_components tests
pytest tests
```

The tests run the integration against an in-memory fake bridge
(`tests/conftest.py`).

## To do

- Reconfiguration / re-authentication of the token.
