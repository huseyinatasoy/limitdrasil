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
