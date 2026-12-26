import tempfile
import unittest
from pathlib import Path

from limitdrasil.macos_menu import cocoa_rect_to_tk, place_panel
from limitdrasil.providers.base import mac_search_paths
from limitdrasil.render import status_icon


class MenuBarGeometry(unittest.TestCase):
    def test_cocoa_rect_to_tk(self):
        # A menu bar item at the top of a 1110 pt screen: Cocoa says y=1086, Tk says y=0.
        self.assertEqual(cocoa_rect_to_tk((1000, 1086, 34, 24), 1110), (1000, 0, 34, 24))

    def test_panel_drops_below_the_icon(self):
        self.assertEqual(place_panel((1500, 12, 34, 22), (264, 300), (1710, 1110)), (1270, 40))

    def test_panel_stays_on_screen(self):
        self.assertEqual(place_panel((1700, 12, 34, 22), (264, 300), (1710, 1110))[0], 1710 - 264 - 8)
        self.assertEqual(place_panel((0, 12, 34, 22), (264, 300), (1710, 1110))[0], 8)
        self.assertEqual(place_panel((1500, 12, 34, 22), (264, 2000), (1710, 1110))[1], 8)


class StatusIcon(unittest.TestCase):
    def test_template_icon(self):
        image = status_icon()
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.size, (36, 36))
        self.assertEqual(image.getpixel((0, 0))[3], 0)                  # transparent corners
        box = image.getchannel("A").getbbox()
        self.assertGreater(box[2] - box[0], 10)
        self.assertTrue(all(px[:3] == (0, 0, 0) for px in image.getdata() if px[3]))


class SearchPaths(unittest.TestCase):
    def test_mac_paths(self):
        paths = mac_search_paths(Path("/Users/someone"))
        self.assertEqual(paths[0], "/opt/homebrew/bin")
        self.assertIn("/usr/local/bin", paths)
        self.assertIn(str(Path("/Users/someone/.local/bin")), paths)
        self.assertIn(str(Path("/Users/someone/Library/Application Support/fnm/aliases/default/bin")), paths)

    def test_newest_nvm_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for version in ("v18.2.0", "v22.11.0", "v20.1.0"):
                (home / ".nvm/versions/node" / version / "bin").mkdir(parents=True)
            paths = mac_search_paths(home)
            self.assertIn(str(home / ".nvm/versions/node/v22.11.0/bin"), paths)
            self.assertNotIn(str(home / ".nvm/versions/node/v18.2.0/bin"), paths)


if __name__ == "__main__":
    unittest.main()
