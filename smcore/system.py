# -*- coding: utf-8 -*-
"""Fonctions système : droits administrateur, relance avec élévation, version et thème de Windows."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import winreg


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin(extra_args=()) -> bool:
    """Relance le programme avec élévation UAC. Retourne True si la relance a démarré."""
    args = [a for a in sys.argv[1:] if a not in extra_args] + list(extra_args)
    if getattr(sys, "frozen", False):
        executable, params = sys.executable, subprocess.list2cmdline(args)
    else:
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        executable = pythonw if os.path.exists(pythonw) else sys.executable
        params = subprocess.list2cmdline([os.path.abspath(sys.argv[0])] + args)
    try:
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", executable, params, None, 1) > 32
    except Exception:
        return False


def windows_build() -> int:
    try:
        return int(sys.getwindowsversion().build)
    except Exception:
        return 0


def windows_label(build: int) -> str:
    return "Windows 11" if build >= 22000 else "Windows 10"


def light_theme() -> bool:
    """Thème des applications choisi dans Windows (Paramètres › Personnalisation › Couleurs)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return bool(int(winreg.QueryValueEx(key, "AppsUseLightTheme")[0]))
    except (OSError, ValueError, TypeError):
        return True
