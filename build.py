# -*- coding: utf-8 -*-
"""Construit dist/ServicesManager.exe (un seul fichier, élévation UAC intégrée, interface WebView2).

Usage :  python build.py
Prérequis : pip install -r requirements.txt   (+ « playwright install chromium » pour régénérer le logo)
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
ICON = os.path.join(ASSETS, "services_manager.ico")
LOGO_PNG = os.path.join(ASSETS, "services_manager_logo.png")
UI = os.path.join(ROOT, "ui")
BUILD = os.path.join(ROOT, "build")


def app_version() -> str:
    with open(os.path.join(ROOT, "smcore", "__init__.py"), encoding="utf-8") as handle:
        return re.search(r'^APP_VERSION = "([\d.]+)"', handle.read(), re.M).group(1)


def ensure_logo():
    """Le logo est vectoriel (tools/make_logo.py) ; on ne le régénère que s'il manque."""
    if not (os.path.exists(ICON) and os.path.exists(LOGO_PNG)):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_logo.py")], check=True)
    shutil.copyfile(LOGO_PNG, os.path.join(UI, "logo.png"))


def write_version_file(version: str) -> str:
    parts = (version.split(".") + ["0"] * 4)[:4]
    tup = ", ".join(parts)
    path = os.path.join(BUILD, "version_info.txt")
    os.makedirs(BUILD, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(
            f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040C04B0', [
      StringStruct('CompanyName', 'HellOptimizer'),
      StringStruct('FileDescription', 'Services Manager - Les services Windows expliqués'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'ServicesManager'),
      StringStruct('OriginalFilename', 'ServicesManager.exe'),
      StringStruct('ProductName', 'Services Manager'),
      StringStruct('ProductVersion', '{version}'),
      StringStruct('LegalCopyright', 'HellOptimizer.fr - licence MIT')])]),
    VarFileInfo([VarStruct('Translation', [0x040C, 1200])])
  ]
)
"""
        )
    return path


def main():
    version = app_version()
    ensure_logo()
    version_file = write_version_file(version)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--uac-admin",
        "--name",
        "ServicesManager",
        "--icon",
        ICON,
        "--add-data",
        f"{ICON}{os.pathsep}.",
        "--add-data",
        f"{UI}{os.pathsep}ui",
        "--collect-data",
        "webview",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "PIL",
        "--exclude-module",
        "playwright",
        "--version-file",
        version_file,
        "--workpath",
        os.path.join(BUILD, "pyinstaller"),
        "--specpath",
        BUILD,
        os.path.join(ROOT, "ServicesManager.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    exe = os.path.join(ROOT, "dist", "ServicesManager.exe")
    print(f"\nOK : {exe} ({os.path.getsize(exe) / 1048576:.1f} Mo) — version {version}")


if __name__ == "__main__":
    main()
