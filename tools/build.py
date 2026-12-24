"""Build one program for this system:  pip install Pillow pyinstaller  &&  python tools/build.py

Windows gives a .zip, Linux a .tar.gz. For a Linux program that runs on many distributions,
use the Python that uv installs (see .github/workflows/build.yml).
"""
import importlib.metadata
import os
import platform
import shutil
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
WORK, DIST = ROOT / "build", ROOT / "dist"


def third_party_licenses():
    """The program contains Python, Tcl/Tk, Pillow and more, whose licences must travel with it."""
    base = Path(sys.base_prefix)
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    python = [p for p in (base / "LICENSE.txt", base / "lib" / version / "LICENSE.txt") if p.is_file()]
    parts = [("Python", p) for p in python[:1]]
    for package in ("pillow", "pyinstaller"):
        parts += [(package, Path(f.locate())) for f in importlib.metadata.files(package) or []
                  if ".dist-info" in str(f) and f.name.upper().startswith(("LICENSE", "COPYING"))]
    missing = {"Python", "pillow", "pyinstaller"} - {name for name, _ in parts}
    if missing:
        sys.exit("Licence text not found for: " + ", ".join(sorted(missing)))
    parts += [(p.stem, p) for p in sorted((ROOT / "licenses").glob("*.txt"))]
    if not WINDOWS:
        parts += [(p.stem, p) for p in sorted((ROOT / "licenses/linux").glob("*.txt"))]
    return "\n\n".join(f"{'=' * 70}\n{name}\n{'=' * 70}\n\n{path.read_text(encoding='utf-8', errors='replace')}"
                       for name, path in parts)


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
    PyInstaller.__main__.run([
        str(launcher), "--name", NAME, "--onefile", "--windowed", "--noconfirm", "--clean", *options,
        "--paths", str(ROOT), "--hidden-import", "PIL._tkinter_finder",
        "--add-data", f"{ROOT / 'limitdrasil/themes'}/*.json{os.pathsep}limitdrasil/themes",
        "--distpath", str(stage), "--workpath", str(WORK), "--specpath", str(WORK)])
    shutil.copy(ROOT / "LICENSE", stage / "LICENSE.txt")
    (stage / "THIRD_PARTY_LICENSES.txt").write_text(licenses, encoding="utf-8")

    machine = {"amd64": "x64", "x86_64": "x64"}.get(platform.machine().lower(), platform.machine().lower())
    target = DIST / f"{NAME}-{__version__}-{'windows' if WINDOWS else sys.platform}-{machine}"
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
