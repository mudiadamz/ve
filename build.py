#!/usr/bin/env python3
"""
build - the downloads people get, in dist/.

    python build.py          what this computer can make
    python build.py --check TAG   fail unless TAG is v + ve.py's VERSION

On Windows: ve-VERSION-windows-x64.zip, ve.exe with its own Python (needs
PyInstaller: pip install pyinstaller). Everywhere: ve-VERSION.tar.gz for
Linux and macOS, the script and install.sh.
"""
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile

import ve

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")


def tarball():
    """The script for Linux and macOS: LF line ends and its commands
    runnable, wherever this is built."""
    path = os.path.join(DIST, "ve-%s.tar.gz" % ve.VERSION)
    with tarfile.open(path, "w:gz") as tar:
        for name in ("ve", "ve.py", "install.sh", "README.md"):
            with open(os.path.join(HERE, name), "rb") as f:
                data = f.read().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo("ve-%s/%s" % (ve.VERSION, name))
            info.size = len(data)
            info.mode = 0o644 if name.endswith(".md") else 0o755
            info.mtime = int(os.path.getmtime(os.path.join(HERE, name)))
            tar.addfile(info, io.BytesIO(data))
    return path


def windows_zip():
    """ve.exe in a folder, not one file: one file unpacks itself at every
    start, which is slow for an editor."""
    work = os.path.join(HERE, "build")
    made = os.path.join(work, "out")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--console", "--name", "ve",
                    "--distpath", made, "--workpath", work, "--specpath", work, "--log-level", "WARN",
                    os.path.join(HERE, "ve.py")], check=True, cwd=HERE)
    folder = os.path.join(made, "ve")
    for name in ("install.ps1", "README.md"):
        shutil.copy(os.path.join(HERE, name), folder)
    said = subprocess.run([os.path.join(folder, "ve.exe"), "--version"], capture_output=True, text=True, check=True).stdout
    if said.strip() != "ve " + ve.VERSION:
        sys.exit("the built ve.exe says %r" % said)
    arch = {"amd64": "x64", "arm64": "arm64"}.get(platform.machine().lower(), platform.machine().lower())
    name = "ve-%s-windows-%s" % (ve.VERSION, arch)
    path = os.path.join(DIST, name + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(folder):
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.join(name, os.path.relpath(full, folder)))
    return path


def main():
    if sys.argv[1:2] == ["--check"]:
        tag = "".join(sys.argv[2:])
        if tag != "v" + ve.VERSION:
            sys.exit("the tag is %s, ve.py says %s" % (tag, ve.VERSION))
        return
    os.makedirs(DIST, exist_ok=True)
    for path in [tarball()] + ([windows_zip()] if os.name == "nt" else []):
        print("%s  %.1f MB" % (path, os.path.getsize(path) / 1e6))


if __name__ == "__main__":
    main()
