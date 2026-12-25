"""The window: polling, dragging, menu."""
import ctypes
import sys
import threading
import time
import traceback
import tkinter as tk
import webbrowser

from PIL import ImageTk

from . import config as cfg
from .i18n import TEXT, system_language
from .macos_menu import MenuBar, place_panel
from .providers import ProviderError
from .render import icon, render, status_icon

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
SIZES = (0.75, 1.0, 1.25, 1.5, 2.0)


class Poller(threading.Thread):
    """Asks one provider on its own thread, so a slow tool never freezes the window."""

    def __init__(self, provider):
        super().__init__(daemon=True)
        self.provider = provider
        self.wake = threading.Event()
        self.active = True
        self.state = (None, None)      # (limits, error); replaced as a whole

    def run(self):
        while True:
            if self.active:
                try:
                    self.state = (self.provider.fetch(), None)
                except ProviderError as e:
                    self.state = (self.state[0], e.code)
                    if not e.retry:
                        return
                except Exception:      # a faulty plugin must not end polling
                    self.state = (self.state[0], "failed")
            self.wake.wait(self.provider.interval)
            self.wake.clear()


class App:
    def __init__(self, providers, themes, folder, persist=True, menu_bar=False):
        self.themes, self.folder, self.persist = themes, folder, persist
        self.config = cfg.load(folder) if persist else {**cfg.DEFAULTS, "hidden": []}
        if self.config["theme"] not in themes:
            self.config["theme"] = "midnight"
        if self.config["language"] not in TEXT:
            self.config["language"] = system_language()

        if WINDOWS:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("limitdrasil")
            except (AttributeError, OSError):
                pass
        self.root = root = tk.Tk(className="Limitdrasil")
        root.title("Limitdrasil")
        root.overrideredirect(True)
        root.attributes("-topmost", self.config["on_top"])
        self.icon = ImageTk.PhotoImage(icon(), master=root)
        root.iconphoto(True, self.icon)
        # macOS draws in points, so the picture should not shrink with the platform's reported DPI.
        self.dpi = 1.0 if MAC else root.winfo_fpixels("1i") / 96
        self.label = tk.Label(root, bd=0, highlightthickness=0)
        self.label.pack()
        self.drawn = None
        self.retina = None
        self.retina_factor = 1

        x, y = self.config["position"]
        if not self.on_screen(x, y):
            x, y = cfg.DEFAULTS["position"]
        root.geometry(f"+{x}+{y}")

        self.providers, self.pollers = providers, []
        self.find_tools()
        self.refreshed = set()         # resets we already asked about

        self.label.bind("<ButtonPress-1>", self.press)
        self.label.bind("<B1-Motion>", self.drag)
        self.label.bind("<ButtonRelease-1>", self.release)
        self.label.bind("<Double-Button-1>", self.minimize)
        for button in ("<Button-3>", "<Button-2>"):
            self.label.bind(button, self.popup)
        if MAC:
            self.label.bind("<Control-Button-1>", self.popup)
        root.bind("<Control-MouseWheel>", lambda e: self.zoom(e.delta))
        if root.tk.call("tk", "windowingsystem") == "x11" and tk.TkVersion < 8.7:
            root.bind("<Control-Button-4>", lambda e: self.zoom(1))   # older Tk on Linux: wheel = buttons
            root.bind("<Control-Button-5>", lambda e: self.zoom(-1))
        root.update_idletasks()
        if WINDOWS:
            root.after(50, self.dress_window)
        self.menu_bar = None
        self.shown = True
        if MAC:
            self._setup_retina()
        if menu_bar and MAC:
            try:
                self.menu_bar = MenuBar(self.toggle_window, self.bar_menu, status_icon())
                self.shown = False
                root.withdraw()
            except Exception:
                self.menu_bar = None
                try:                   # give the ordinary app its Dock icon back
                    from AppKit import NSApplication, NSApplicationActivationPolicyRegular
                    NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyRegular)
                except Exception:
                    pass
                if sys.stderr:
                    print("The menu bar item could not be created; showing the widget instead.", file=sys.stderr)
                    traceback.print_exc()
        self.tick()

    # ---- settings and menu ----
    def set(self, **changes):
        self.config.update(changes)
        if self.persist:
            cfg.save(self.folder, self.config)
        self.root.attributes("-topmost", self.config["on_top"])
        self.draw()

    def zoom(self, direction):
        step = 0.05 if direction > 0 else -0.05
        self.set(scale=round(min(3.0, max(0.5, self.config["scale"] + step)), 2))

    def find_tools(self):
        """Start watching every installed tool, also one installed while the widget is open."""
        self.searched = time.time()
        known = {p.provider.id for p in self.pollers}
        for provider in self.providers:
            if provider.id not in known and provider.available():
                poller = Poller(provider)
                poller.active = provider.id not in self.config["hidden"]
                poller.start()
                self.pollers.append(poller)
        order = [p.id for p in self.providers]
        self.pollers.sort(key=lambda p: order.index(p.provider.id))

    def toggle_tool(self, poller):
        poller.active = not poller.active
        if poller.active:
            poller.wake.set()
        others = [i for i in self.config["hidden"] if i != poller.provider.id]
        self.set(hidden=others if poller.active else others + [poller.provider.id])

    def refresh(self):
        for poller in self.pollers:
            poller.wake.set()

    def popup(self, event):
        self.show_menu(event.x_root, event.y_root)

    def bar_menu(self):
        """Right-click on the menu bar icon: open the same menu after AppKit has handled the click."""
        self.root.after_idle(self._menu_from_bar)

    def _menu_from_bar(self):
        ax, ay, aw, ah = self.menu_bar.anchor(self.root.winfo_screenheight())
        self.show_menu(ax + aw, ay + ah + 2, align_right=True)

    def show_menu(self, x, y, align_right=False):
        if getattr(self, "_menu_open", False):
            return                      # tk_popup is modal; never open a second menu over it
        self._menu_open = True
        try:
            self._build_menu(x, y, align_right)
        finally:
            self._menu_open = False

    def _build_menu(self, x, y, align_right):
        self.find_tools()
        t = TEXT[self.config["language"]]
        menu = tk.Menu(self.root, tearoff=0)
        self.menu_vars = []            # Tk needs these kept alive while the menu is open

        def radio(title, key, options):
            sub = tk.Menu(menu, tearoff=0)
            var = tk.StringVar(value=str(self.config[key]))
            self.menu_vars.append(var)
            for value, name in options:
                sub.add_radiobutton(label=name, value=str(value), variable=var,
                                    command=lambda v=value: self.set(**{key: v}))
            menu.add_cascade(label=title, menu=sub)

        def check(parent, title, on, command):
            var = tk.BooleanVar(value=on)
            self.menu_vars.append(var)
            parent.add_checkbutton(label=title, variable=var, command=command)

        radio(t["m_theme"], "theme", [(k, v["name"]) for k, v in self.themes.items()])
        radio(t["m_size"], "scale", [(s, f"{s:.0%}") for s in SIZES])
        radio(t["m_language"], "language", [(k, v["language"]) for k, v in TEXT.items()])
        tools = tk.Menu(menu, tearoff=0)
        found = {p.provider.id: p for p in self.pollers}
        for provider in self.providers:
            name = t["experimental"].format(name=provider.name) if provider.experimental else provider.name
            if provider.id in found:
                poller = found[provider.id]
                check(tools, name, poller.active, lambda p=poller: self.toggle_tool(p))
        missing = [p for p in self.providers if p.id not in found]
        if found and missing:
            tools.add_separator()
        for provider in missing:
            name = t["experimental"].format(name=provider.name) if provider.experimental else provider.name
            tools.add_command(label=t["missing"].format(name=name), state="normal" if provider.url else "disabled",
                              command=lambda url=provider.url: webbrowser.open(url))
        menu.add_cascade(label=t["m_tools"], menu=tools)
        check(menu, t["m_top"], self.config["on_top"], lambda: self.set(on_top=not self.config["on_top"]))
        menu.add_separator()
        menu.add_command(label=t["m_refresh"], command=self.refresh)
        menu.add_command(label=t["m_quit"], command=self.root.destroy)
        if align_right:
            menu.update_idletasks()
            x -= menu.winfo_reqwidth()
        menu.tk_popup(max(0, x), y)

    # ---- window ----
    def on_screen(self, x, y):
        if WINDOWS:
            from ctypes import wintypes
            find = ctypes.windll.user32.MonitorFromPoint
            find.argtypes, find.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HMONITOR
            return bool(find(wintypes.POINT(x + 20, y + 20), 0))
        return 0 <= x < self.root.winfo_screenwidth() and 0 <= y < self.root.winfo_screenheight()

    def hwnd(self):
        user32 = ctypes.windll.user32
        user32.GetParent.restype = ctypes.c_void_p
        return ctypes.c_void_p(user32.GetParent(ctypes.c_void_p(self.root.winfo_id())))

    def dress_window(self):
        """Rounded corners (Windows 11) and a taskbar button for the frameless window."""
        hwnd, user32 = self.hwnd(), ctypes.windll.user32
        rounded = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(rounded), 4)
        style = user32.GetWindowLongW(hwnd, -20)
        user32.SetWindowLongW(hwnd, -20, (style & ~0x80) | 0x40000)  # not TOOLWINDOW, but APPWINDOW
        self.root.withdraw()
        self.root.after(50, self.root.deiconify)

    def minimize(self, _event):
        if WINDOWS:
            ctypes.windll.user32.ShowWindow(self.hwnd(), 6)
        elif self.menu_bar:
            self.hide_window()

    def press(self, event):
        self.root.focus_force()        # Ctrl + wheel needs focus
        self.grab = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def drag(self, event):
        self.root.geometry(f"+{event.x_root - self.grab[0]}+{event.y_root - self.grab[1]}")

    def release(self, _event):
        if self.menu_bar:
            return                     # the panel always drops down from the menu bar item
        position = [self.root.winfo_x(), self.root.winfo_y()]
        if position != self.config["position"] and self.root.state() == "normal" and position[0] > -30000:
            self.set(position=position)

    # ---- menu bar item ----
    def toggle_window(self):
        if self.shown:
            self.hide_window()
        else:
            self.show_window()

    def show_window(self):
        self.shown = True
        self.draw()
        if self.menu_bar:
            width, height = self.photo_size
            anchor = self.menu_bar.anchor(self.root.winfo_screenheight())
            x, y = place_panel(anchor, (width, height),
                               (self.root.winfo_screenwidth(), self.root.winfo_screenheight()))
            self.root.geometry(f"{width}x{height}+{x}+{y}")
            self.root.deiconify()
            # Tk on macOS first maps the window 28 pt lower; put it back once it is on screen.
            self.root.after_idle(lambda: self.root.geometry(f"+{x}+{y}"))
        else:
            self.root.deiconify()
        self.root.lift()

    def hide_window(self):
        self.shown = False
        self.root.withdraw()

    # ---- drawing ----
    def _setup_retina(self):
        """On a Retina screen show the widget as a 2x picture through AppKit (sharp text)."""
        try:
            from .macos_menu import RetinaView
            from AppKit import NSScreen
            factor = round(NSScreen.mainScreen().backingScaleFactor()) if NSScreen.mainScreen() else 1
            if factor < 2:
                return
            self.retina = RetinaView(self.root)
            self.retina_factor = factor
        except Exception:
            self.retina = None

    def tick(self):
        now = time.time()
        if now - self.searched > 30:
            self.find_tools()
        for poller in self.pollers:    # ask again right after a limit resets
            for limit in poller.state[0] or ():
                key = (poller.provider.id, limit.resets_at)
                if poller.active and limit.resets_at and limit.resets_at + 5 < now and key not in self.refreshed:
                    self.refreshed.add(key)
                    poller.wake.set()
        self.draw()
        self.root.after(1000, self.tick)

    def draw(self):
        if self.menu_bar and not self.shown:
            return                     # hidden: keep polling, but do not paint
        c, now = self.config, time.time()
        t = TEXT[c["language"]]
        tools = [(p.provider.name, *p.state, p.provider.experimental) for p in self.pollers if p.active]
        message = None if tools else t["all_hidden" if self.pollers else "none"]
        key = (c["theme"], c["language"], c["scale"], message, repr(tools), int(now // 5))
        if key == self.drawn:
            return
        self.drawn = key
        if self.retina:
            # Draw the widget directly at 2x and show it in points: sharp text on Retina.
            image = render(self.themes[c["theme"]], t, tools, c["scale"] * self.dpi * self.retina_factor,
                           now, message)
            width, height = self.retina.show(image)
            self.photo = None
            self.photo_size = (width, height)
            self.root.geometry(f"{width}x{height}")
        else:
            image = render(self.themes[c["theme"]], t, tools, c["scale"] * self.dpi, now, message)
            self.photo = ImageTk.PhotoImage(image, master=self.root)
            self.photo_size = (image.width, image.height)
            self.label.config(image=self.photo)
            self.root.geometry(f"{image.width}x{image.height}")

    def run(self):
        self.root.mainloop()
