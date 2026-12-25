"""The macOS menu bar item.

AppKit is imported only when the item is created, so the rest of the project still runs
on a Mac without PyObjC (it then falls back to the ordinary always-visible widget).
"""
import io


def cocoa_rect_to_tk(rect, screen_height):
    """A Cocoa rectangle (origin bottom-left) as Tk measures it (origin top-left)."""
    x, y, width, height = rect
    return round(x), round(screen_height - y - height), round(width), round(height)


def place_panel(anchor, size, screen, gap=6, margin=8):
    """Where the drop-down sits: under the menu bar item, its right edge aligned with the icon."""
    ax, ay, aw, ah = anchor
    width, height = size
    screen_width, screen_height = screen
    x = int(ax + aw - width)
    x = min(max(margin, x), max(margin, screen_width - width - margin))
    y = int(ay + ah + gap)
    y = min(max(margin, y), max(margin, screen_height - height - margin))
    return x, y


class MenuBar:
    """A tree in the menu bar. Left-click calls `toggle`, right-click calls `menu`."""

    NAME = "Limitdrasil"

    def __init__(self, toggle, menu, icon):
        from AppKit import (NSApplication, NSApplicationActivationPolicyAccessory, NSEventMaskLeftMouseUp,
                            NSEventMaskRightMouseUp, NSEventTypeRightMouseDown, NSEventTypeRightMouseUp,
                            NSStatusBar, NSVariableStatusItemLength)
        from Foundation import NSData, NSObject, NSUserDefaults

        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)   # menu bar app: no Dock icon
        # macOS 26 parks a new item at the left end of the status area, which is under the notch on
        # many MacBooks. Claim the right end once; after that a Command-drag by the user is kept.
        defaults = NSUserDefaults.standardUserDefaults()
        key = "NSStatusItem Preferred Position " + self.NAME
        if defaults.objectForKey_(key) is None:
            defaults.setInteger_forKey_(0, key)

        class Target(NSObject):
            def click_(self, sender):
                event = app.currentEvent()
                if event is not None and event.type() in (NSEventTypeRightMouseDown, NSEventTypeRightMouseUp):
                    self.open_menu()
                else:
                    self.toggle()

        target = Target.alloc().init()
        target.toggle = toggle
        target.open_menu = menu
        self._target = target                     # NSStatusBarButton does not keep its target alive
        self._item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self._item.setAutosaveName_(self.NAME)    # a stable identity for System Settings and the layout
        self._item.setVisible_(True)
        button = self._item.button()
        button.setImage_(self._image(icon))
        button.setToolTip_("Limitdrasil")
        button.setTarget_(target)
        button.setAction_("click:")
        button.sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)
        self._button = button

    @staticmethod
    def _image(picture):
        from AppKit import NSImage
        from Foundation import NSData
        stream = io.BytesIO()
        picture.save(stream, "PNG")
        data = stream.getvalue()
        image = NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(data, len(data)))
        image.setSize_((18.0, 18.0))             # a 36 px picture at 18 pt: sharp on Retina
        image.setTemplate_(True)                 # macOS colours it for light and dark menu bars
        return image

    def anchor(self, screen_height):
        """The icon's rectangle in Tk screen coordinates."""
        window = self._button.window()
        rect = window.convertRectToScreen_(self._button.bounds())
        return cocoa_rect_to_tk((rect.origin.x, rect.origin.y, rect.size.width, rect.size.height), screen_height)

    def close(self):
        from AppKit import NSStatusBar
        NSStatusBar.systemStatusBar().removeStatusItem_(self._item)


class RetinaView:
    """Shows the widget as a 2x picture on macOS Retina screens.

    Tk places PhotoImage pixels 1:1 as points, so on a 2x display every picture it shows is
    doubled and softened. This puts an NSImageView over Tk's own content view instead: the
    picture is given at 2x and told to draw in the view's points, which macOS draws sharp.
    """

    def __init__(self, root, on_right_click=None):
        from AppKit import (NSApplication, NSImage, NSImageView, NSImageScaleProportionallyUpOrDown,
                            NSMakeRect, NSEventTypeRightMouseDown, NSEventTypeRightMouseUp,
                            NSEventTypeLeftMouseDown, NSEventTypeLeftMouseUp, NSEventModifierFlagControl,
                            NSScreen)
        from Foundation import NSData

        window = None
        for candidate in NSApplication.sharedApplication().windows():
            if type(candidate).__name__ == "TKWindow" and candidate.isVisible():
                window = candidate
        if window is None:
            raise RuntimeError("no Tk window to attach to")
        self._data, self._make_rect = NSData, NSMakeRect
        self._image_class, self._scaling = NSImage, NSImageScaleProportionallyUpOrDown
        self._on_right_click = on_right_click
        owner = self

        class ClickThrough(NSImageView):
            """An image view that lets Tk have the left clicks and takes the right ones.

            Left clicks and drags must reach the Tk window below, so they pass through. The
            right click is taken here: Tk on a borderless accessory window does not always
            see it, and this view can show the menu reliably.
            """

            def hitTest_(self, point):
                event = NSApplication.sharedApplication().currentEvent()
                if event is not None:
                    if event.type() in (NSEventTypeRightMouseDown, NSEventTypeRightMouseUp):
                        return self
                    control = event.modifierFlags() & NSEventModifierFlagControl
                    if control and event.type() in (NSEventTypeLeftMouseDown, NSEventTypeLeftMouseUp):
                        return self       # control-click is the Mac's right click
                return None

            def acceptsFirstMouse_(self, event):
                return True

            def rightMouseDown_(self, event):
                owner._right_click(event)

            def mouseDown_(self, event):
                if event.modifierFlags() & NSEventModifierFlagControl:
                    owner._right_click(event)

        self._view = ClickThrough.alloc().initWithFrame_(NSMakeRect(0, 0, 1, 1))
        self._view.setImageScaling_(self._scaling)
        window.contentView().addSubview_(self._view)   # above the Tk label, so it covers it
        self._view.setFrame_(window.contentView().bounds())
        self._image = None
        self._screen_height = NSScreen.mainScreen().frame().size.height

    def _right_click(self, event):
        if self._on_right_click is None:
            return
        window = self._view.window()
        point = window.convertPointToScreen_(event.locationInWindow())
        # Tk measures y from the top of the screen; Cocoa from the bottom.
        self._on_right_click(round(point.x), round(self._screen_height - point.y))

    def show(self, picture):
        """`picture` is the widget drawn in pixels; it is shown in half that many points."""
        import io
        width, height = picture.width // 2, picture.height // 2
        stream = io.BytesIO()
        picture.save(stream, "PNG")
        data = stream.getvalue()
        image = self._image_class.alloc().initWithData_(self._data.dataWithBytes_length_(data, len(data)))
        image.setSize_((width, height))             # points: macOS draws the 2x pixels sharp
        self._image = image                         # NSImageView keeps a weak image reference
        self._view.setFrame_(self._make_rect(0, 0, width, height))
        self._view.setImage_(image)
        return width, height
