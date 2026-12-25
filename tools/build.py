"""Build one program for this system:
    pip install Pillow pyobjc-framework-Cocoa pyinstaller  &&  python tools/build.py

Windows gives a .zip, Linux a .tar.gz, macOS a .zip holding Limitdrasil.app. For a Linux
program that runs on many distributions, use the Python that uv installs (see
.github/workflows/build.yml).
"""
import importlib.metadata
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from limitdrasil import __version__  # noqa: E402
from limitdrasil.render import icon  # noqa: E402

NAME = "Limitdrasil"
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
WORK, DIST = ROOT / "build", ROOT / "dist"


def third_party_licenses():
    """The program contains Python, Tcl/Tk, Pillow and more, whose licences must travel with it."""
    base = Path(sys.base_prefix)
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    python = [p for p in (base / "LICENSE.txt", base / "lib" / version / "LICENSE.txt") if p.is_file()]
    parts = [("Python", p) for p in python[:1]]
    packages = ["pillow", "pyinstaller"] + (["pyobjc-framework-Cocoa"] if MAC else [])
    for package in packages:
        parts += [(package, Path(f.locate())) for f in importlib.metadata.files(package) or []
                  if ".dist-info" in str(f) and f.name.upper().startswith(("LICENSE", "COPYING"))]
    missing = {"Python", "pillow", "pyinstaller"} | ({"pyobjc-framework-Cocoa"} if MAC else set())
    missing -= {name for name, _ in parts}
    if missing:
        sys.exit("Licence text not found for: " + ", ".join(sorted(missing)))
    parts += [(p.stem, p) for p in sorted((ROOT / "licenses").glob("*.txt"))]
    if sys.platform.startswith("linux"):
        parts += [(p.stem, p) for p in sorted((ROOT / "licenses/linux").glob("*.txt"))]
    return "\n\n".join(f"{'=' * 70}\n{name}\n{'=' * 70}\n\n{path.read_text(encoding='utf-8', errors='replace')}"
                       for name, path in parts)


def mac_icns():
    """An application icon from the same drawing the menu bar uses."""
    iconset = WORK / f"{NAME}.iconset"
    iconset.mkdir(parents=True)
    for size in (16, 32, 128, 256, 512):
        icon(size).save(iconset / f"icon_{size}x{size}.png")
        icon(size * 2).save(iconset / f"icon_{size}x{size}@2x.png")
    icns = WORK / f"{NAME}.icns"
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(icns)], check=True)
    return icns


def finish_mac_bundle(app, licenses):
    """Set the plist, carry the licences inside the bundle and sign it ad hoc."""
    plist = app / "Contents/Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update({
        "CFBundleDisplayName": NAME, "CFBundleName": NAME,
        "CFBundleShortVersionString": __version__, "CFBundleVersion": __version__,
        "LSUIElement": True, "NSHighResolutionCapable": True,
    })
    plist.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_XML))
    resources = app / "Contents/Resources"
    resources.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "LICENSE", resources / "LICENSE.txt")
    (resources / "THIRD_PARTY_LICENSES.txt").write_text(licenses, encoding="utf-8")
    # Changing Info.plist breaks the signature PyInstaller gave the bundle.
    subprocess.run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)], check=True)


def main():
    licenses = third_party_licenses()
    shutil.rmtree(WORK, ignore_errors=True)
    stage = WORK / "package"
    stage.mkdir(parents=True)
    DIST.mkdir(exist_ok=True)
    launcher = WORK / "launcher.py"
    launcher.write_text("from limitdrasil.__main__ import main\nmain()\n", encoding="utf-8")
    options = []
    if WINDOWS:
        ico = WORK / "icon.ico"
        icon(256).save(ico, sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
        options = ["--icon", str(ico)]
    elif MAC:
        options = ["--icon", str(mac_icns()), "--osx-bundle-identifier", "dev.limitdrasil.app"]
    PyInstaller.__main__.run([
        str(launcher), "--name", NAME, "--windowed", "--noconfirm", "--clean",
        "--onedir" if MAC else "--onefile", *options,
        "--paths", str(ROOT), "--hidden-import", "PIL._tkinter_finder",
        "--add-data", f"{ROOT / 'limitdrasil/themes'}/*.json{os.pathsep}limitdrasil/themes",
        "--distpath", str(WORK / "dist" if MAC else stage), "--workpath", str(WORK), "--specpath", str(WORK)])

    machine = {"amd64": "x64", "x86_64": "x64"}.get(platform.machine().lower(), platform.machine().lower())
    target = DIST / f"{NAME}-{__version__}-{'windows' if WINDOWS else sys.platform}-{machine}"
    if MAC:
        app = stage / f"{NAME}.app"
        shutil.copytree(WORK / "dist" / app.name, app, symlinks=True)
        finish_mac_bundle(app, licenses)
        archive = Path(f"{target}.zip")
        subprocess.run(["/usr/bin/ditto", "-c", "-k", "--keepParent", app.name, str(archive)], cwd=stage, check=True)
        print(archive)
        return
    shutil.copy(ROOT / "LICENSE", stage / "LICENSE.txt")
    (stage / "THIRD_PARTY_LICENSES.txt").write_text(licenses, encoding="utf-8")
    if WINDOWS:
        archive = Path(f"{target}.zip")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(stage.iterdir()):
                z.write(path, path.name)
    else:
        archive = Path(f"{target}.tar.gz")

        def neutral(info):             # do not record who built it
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            return info

        with tarfile.open(archive, "w:gz") as t:
            for path in sorted(stage.iterdir()):
                t.add(path, path.name, filter=neutral)
    print(archive)


if __name__ == "__main__":
    main()
