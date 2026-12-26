# Contributing

Run the tests with `python -m unittest` from the project folder.
Build the program with `pip install Pillow pyobjc-framework-Cocoa pyinstaller` on macOS, or
`pip install Pillow pyinstaller` elsewhere, then `python tools/build.py`.

The settings folder is `%APPDATA%\limitdrasil` on Windows, `~/.config/limitdrasil` on Linux and
`~/Library/Application Support/limitdrasil` on macOS.

## macOS

`python tools/build.py` makes `dist/Limitdrasil-<version>-darwin-<machine>.zip` holding `Limitdrasil.app`. The script
sets `LSUIElement` in `Info.plist` so there is no Dock icon, puts the licence texts inside the bundle and signs it
ad hoc. The menu bar item and the menu bar toggle live in `limitdrasil/macos_menu.py`; without PyObjC the widget
falls back to an ordinary window, and `--no-menu-bar` asks for that directly.

## Add a theme

Copy a file from `limitdrasil/themes/`, give it a new name and change the colours.

- `layout`: `bars`, `rings`, `blocks`, `branches`, `blade`, `tube`, `slash`, `bolt`, `core`, `scales`, `claw`,
  `cruise`, `scarf` or `hud`
- `font`: `sans`, `tech` or `mono`
- colours: `#rrggbb`
- optional background: `scene_kind` (`tree`, `peaks`, `mesa`, `city`, `storm`, `rays`, `forest`, `palms`, `stadium` or `glitch`) with its colour in `scene`

To try it without changing the project, put it in the `themes` folder of your settings folder.

## Add an AI tool

Put a file like this in the `plugins` folder of your settings folder and restart the widget:

```python
from limitdrasil.providers import Limit, Provider, ProviderError

class MyTool(Provider):
    id = "mytool"
    name = "My Tool"
    interval = 300            # seconds between checks

    def available(self):      # is the tool installed?
        return True

    def fetch(self):          # raise ProviderError("failed") when it does not work
        return [Limit(used=42, minutes=300, resets_at=1800000000)]

PROVIDER = MyTool()
```

Plugins are ordinary Python code with full access to your account. Only install ones you trust.

To include a tool in the project, add the file to `limitdrasil/providers/`, list it in `__init__.py` and add a test for its parsing.

## Rules for contributions

- **No credentials.** Get limits from the vendor's own tool or a documented API. Do not read tokens, cookies or credential files.
- **No borrowed looks.** A mood is fine, a copy is not: no company logos, no sports, film, series or game brands, characters, real people's names, or copies of a broadcaster's or product's design.
- **Only assets you may share.** Add a font, picture or sound only if its licence allows redistribution, and include that licence.
- By contributing, you agree that your work is released under the MIT license.
