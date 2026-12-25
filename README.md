# Limitdrasil

**AI usage limits on your desktop.**

<p align="center"><img src="docs/neoncity.png" width="300" alt="Limitdrasil, Neon City"></p>

A small desktop widget that shows how much of your AI usage limits you have used, and when they reset.
It runs on Windows, Linux and macOS. On macOS it lives in the menu bar: click its tree to open and close the
widget, right-click the tree for the menu with Quit.

[Türkçe](README.tr.md)

| World Tree | Hot Alloy | Thunder | Frost and Ember |
|---|---|---|---|
| ![World Tree](docs/worldtree.png) | ![Hot Alloy](docs/alloy.png) | ![Thunder](docs/thunder.png) | ![Frost and Ember](docs/frostember.png) |

| Desert Lab | Strip Mall Counsel | Neon City | Silver Hunt |
|---|---|---|---|
| ![Desert Lab](docs/desertlab.png) | ![Strip Mall Counsel](docs/counsel.png) | ![Neon City](docs/neoncity.png) | ![Silver Hunt](docs/silverhunt.png) |

| Palm Coast | Red and Yellow | Midnight | Paper |
|---|---|---|---|
| ![Palm Coast](docs/palmcoast.png) | ![Red and Yellow](docs/matchday.png) | ![Midnight](docs/midnight.png) | ![Paper](docs/paper.png) |

| Orbit | Terminal |  |  |
|---|---|---|---|
| ![Orbit](docs/orbit.png) | ![Terminal](docs/terminal.png) |  |  |

The name joins *limit* and *Yggdrasil*, the world tree of Norse mythology.

## Supported tools

| Tool | Where the numbers come from |
|---|---|
| Claude | Your installed Claude Code: `claude -p "/usage"` |
| Codex | Your installed Codex: `codex app-server` |
| GitHub Copilot *(experimental)* | [Copilot CLI](https://github.com/github/copilot-cli): `account.getQuota` |
| Antigravity, including Gemini models *(experimental)* | [Antigravity CLI](https://antigravity.google/docs/cli/commands/usage) 1.5.28+: `agy usage --json` |
| Grok Build, formerly Cursor *(experimental)* | Grok Build CLI 2.x: `grok usage --json` |
| JetBrains AI *(experimental)* | [Air CLI](https://www.jetbrains.com/help/air/cli-commands.html) 3+: `air limit --json` |
| Amp, monthly tiers *(experimental)* | [Amp CLI](https://ampcode.com/docs/cli): `amp usage` |
| Kiro *(experimental)* | [Kiro CLI](https://kiro.dev/docs/reference/cli-commands/) 3.x: `/usage` on its V2 engine |
| Muse Code *(experimental)* | [Muse Code](https://dev.meta.ai/docs/muse-code.md) 1.4.13+: `muse usage --json` |

Install the tool and sign in to it; the widget finds it by itself. Right-click > AI tools lists every supported tool, and
choosing one that is not installed opens its official page. For Claude and Codex the VS Code
extension is enough.

**Experimental** tools carry that label in the widget. Antigravity's command has returned real limits in a test. The others have
not shown a real account's limits yet; reports are welcome. Like the rest, they start working as soon as the tool is installed.
To turn one off, use right-click > AI tools. Know this first:

- **Antigravity** starts or contacts the MCP servers in your Antigravity settings at every check, and users report that on Linux
  local ones can stay running. There is [no way to prevent it yet](https://github.com/google-antigravity/antigravity-cli/issues/2169). Google documents the command but does
  not formally approve programs that call it.
- **Kiro** leaves a small empty session file at every check and may load your MCP servers. Users report that the command costs no
  credits; we have not measured it.
- **Cursor:** the older Cursor CLI cannot report limits. Do not link or merge accounts for this widget; that can be permanent.

Want another tool? [Add it with one small file](CONTRIBUTING.md#add-an-ai-tool).

## Install

**Windows 10 / 11:** download the `.zip` from Releases, extract it and open `Limitdrasil.exe`.
The program is not signed, so Windows may show a warning the first time.

**Linux (x86-64, X11 or XWayland):** download the `.tar.gz` from Releases, then:

```
tar xf Limitdrasil-*.tar.gz
./Limitdrasil
```

**macOS:** download the `.zip` from Releases, extract it and open `Limitdrasil.app`. It starts in the menu bar with no
Dock icon: click the tree to open or close the widget, right-click it for the settings menu. The app is not notarised,
so macOS warns on the first launch; open System Settings → Privacy & Security → Open Anyway. When extracting in a
terminal, use `ditto -x -k Limitdrasil-*.zip` so the bundle's signature stays valid.

Tested on macOS 26 (arm64, Retina). The widget is drawn at the screen's 2x scale, so its text stays sharp.

The app is built for the architecture of the Mac it was compiled on. Started from Finder, it also looks for the AI
tools in `/opt/homebrew/bin`, `/usr/local/bin`, `~/.local/bin` and the usual Node installations. On a MacBook with a
notch, a crowded menu bar can put the new tree under the notch, as it does with other apps; hold Command and drag it
to a free spot.

**From source:** Python 3.10+ with Tk (on Debian and Ubuntu: `sudo apt install python3-tk python3-pil python3-pil.imagetk`;
on macOS use a Python from python.org or a Homebrew Python with its `python-tk` formula; elsewhere: `pip install Pillow`).
Install the Python packages (`pip install Pillow pyobjc-framework-Cocoa` on macOS, `pip install Pillow` elsewhere), then
run `start.bat` or `sh start.sh`. On macOS without PyObjC the widget still opens as an ordinary window; `--no-menu-bar`
asks for that directly.

Add `--demo` to try it without any AI tool.

## Use

- **Move:** drag it
- **Theme, size, language, tools:** right-click the widget or, on macOS, the tree in the menu bar (Quit is only on the
  tree's menu, so a right click on the panel never quits)
- **Resize:** Ctrl + mouse wheel
- **Open or close (macOS):** click the tree in the menu bar again, or double-click the panel
- **Minimize / hide:** double-click (Windows and the macOS menu bar widget)

On macOS the panel stays anchored under the menu bar tree, so it cannot be dragged elsewhere.

The bar changes colour at 75% and again at 90%.
Claude is checked every 5 minutes, Codex every 2 and the others every 10 to 30. The first Claude reading can take half a minute.

## Privacy

- The widget does not read, store or send passwords, tokens or API keys.
- It makes no network requests of its own. It starts the official tools on your computer, and they contact their own services.
- It has no analytics. Settings stay in `%APPDATA%\limitdrasil`, `~/.config/limitdrasil` or, on macOS,
  `~/Library/Application Support/limitdrasil`.

If your Claude Code version does not know `/usage` in this mode, it may treat the first check as a normal prompt.
The widget detects that and stops asking until you restart it.

## License and trademarks

[MIT](LICENSE). This is an independent project. It is not affiliated with, endorsed by or sponsored by Anthropic, OpenAI, GitHub, Google, xAI, JetBrains, Amp Frontier, Amazon Web Services, Meta or any other company.
Product names are trademarks of their owners and appear only to say which tool a number belongs to.
