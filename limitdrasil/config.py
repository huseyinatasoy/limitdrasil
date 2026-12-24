import json
import os
import sys
from pathlib import Path

DEFAULTS = {"theme": "midnight", "language": None, "scale": 1.0, "position": [40, 40],
            "on_top": True, "hidden": []}


def config_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "limitdrasil"


def load(folder):
    config = dict(DEFAULTS)
    try:
        saved = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        # keep only known keys of the expected kind; a broken file must not stop the app
        for key, default in DEFAULTS.items():
            value = saved.get(key, default)
            if default is None or isinstance(value, (int, float) if isinstance(default, float) else type(default)):
                config[key] = value
        x, y = config["position"]
        config["position"] = [int(x), int(y)]
        config["scale"] = min(3.0, max(0.5, config["scale"]))
    except (OSError, ValueError, TypeError, AttributeError):
        config["position"] = list(DEFAULTS["position"])
    config["hidden"] = list(config["hidden"])
    return config


def save(folder, config):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        temp = folder / "config.json.tmp"
        temp.write_text(json.dumps(config, indent=2), encoding="utf-8")
        temp.replace(folder / "config.json")
    except OSError:
        pass
