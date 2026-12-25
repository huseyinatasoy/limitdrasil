import argparse
import ctypes
import sys
import time

from . import __version__
from .config import config_dir
from .i18n import TEXT, system_language
from .providers import load_providers
from .providers.base import augment_path
from .providers.demo import demo_providers
from .themes import load_themes


def already_running(folder):
    """True when another copy is open. The lock lives until the process ends."""
    global _lock
    if sys.platform == "win32":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW(None, False, "Local\\limitdrasil")
        return ctypes.get_last_error() == 183
    import fcntl
    folder.mkdir(parents=True, exist_ok=True)
    _lock = open(folder / "lock", "w")
    try:
        fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return True
    return False


def main():
    parser = argparse.ArgumentParser(prog="limitdrasil", description="Desktop widget for AI usage limits")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--demo", action="store_true", help="show made-up numbers; settings are not saved")
    parser.add_argument("--screenshot", metavar="FILE", help="save a demo picture and exit")
    parser.add_argument("--theme", default="midnight", help="theme for --screenshot")
    parser.add_argument("--language", choices=TEXT, default=system_language(), help="language for --screenshot")
    parser.add_argument("--no-menu-bar", action="store_true",
                        help="macOS: show the widget at once instead of a menu bar item")
    args = parser.parse_args()
    augment_path()

    folder = config_dir()
    themes = load_themes(folder / "themes")
    if args.screenshot:
        from .render import render
        if args.theme not in themes:
            parser.error("unknown theme, use one of: " + ", ".join(themes))
        tools = [(p.name, p.fetch(), None, False) for p in demo_providers()]
        render(themes[args.theme], TEXT[args.language], tools, 2, time.time()).save(args.screenshot)
        return
    if not args.demo and already_running(folder):
        return
    from .app import App
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        ctypes.windll.kernel32.SetDllDirectoryW(None)  # the tools we start must not load our DLLs
    providers = demo_providers() if args.demo else load_providers(folder / "plugins")
    App(providers, themes, folder, persist=not args.demo, menu_bar=not args.no_menu_bar).run()


if __name__ == "__main__":
    main()
