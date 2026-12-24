"""A theme is one JSON file: a layout, a font kind, seven colours and an optional scene."""
import json
import re
from pathlib import Path

from ..render import LAYOUTS, SCENES

COLORS = ("background", "text", "muted", "track", "ok", "warn", "danger")


def check(theme):
    if theme.get("layout") not in LAYOUTS or theme.get("font") not in ("sans", "tech", "mono"):
        raise ValueError("bad layout or font")
    if not isinstance(theme.get("name"), str):
        raise ValueError("bad name")
    if "scene_kind" in theme and theme["scene_kind"] not in SCENES:
        raise ValueError("bad scene")
    for key in COLORS + (("scene",) if "scene_kind" in theme else ()):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(theme.get(key))):
            raise ValueError("bad colour: " + key)
    return theme


def load_themes(user_dir):
    themes = {}
    for folder in (Path(__file__).parent, user_dir):
        for path in sorted(folder.glob("*.json")):
            try:
                themes[path.stem] = check(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, AttributeError):
                pass
    return themes
