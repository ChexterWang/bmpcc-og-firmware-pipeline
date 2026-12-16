"""The few things the GUI remembers between runs: language and patch view.

Stored as a small JSON file in the user's settings folder (``%APPDATA%`` on
Windows, ``~/.config`` elsewhere).  Reading never fails: a missing, unreadable
or odd file just means "use the defaults".  ``BMPCC_SETTINGS`` overrides the
location (used by tests).
"""

import json
import os
from pathlib import Path

VALID = {"lang": ("en", "zh"), "view": ("simple", "detailed")}
DEFAULTS = {"lang": "en", "view": "detailed"}


def settings_path():
    override = os.environ.get("BMPCC_SETTINGS")
    if override:
        return Path(override)
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "BMPCC-Firmware-Patcher" / "settings.json"


def load(path=None):
    """Remembered values, always a full dict (defaults fill whatever is missing or invalid)."""
    out = dict(DEFAULTS)
    try:
        data = json.loads(Path(path or settings_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    if isinstance(data, dict):
        for k, allowed in VALID.items():
            if data.get(k) in allowed:
                out[k] = data[k]
    return out


def save(values, path=None):
    """Write ``values`` (only the known keys with valid values); returns False if it failed."""
    clean = {k: v for k, v in values.items() if k in VALID and v in VALID[k]}
    target = Path(path or settings_path())
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(clean, indent=1) + "\n", encoding="utf-8")
    except OSError:
        return False
    return True
