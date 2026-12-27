# -*- coding: utf-8 -*-
"""Mémoire utilisée par les services, telle que Windows la compte.

Une seule lecture (NtQuerySystemInformation) donne la « plage de travail privée » de chaque processus : la mémoire
vive qu'il occupe à lui seul, le chiffre du Gestionnaire des tâches. Rien n'est ouvert ni modifié. Un processus
svchost.exe peut porter plusieurs services : sa mémoire leur est commune, on ne la répartit pas au hasard.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

SYSTEM_PROCESS_INFORMATION = 5
STATUS_INFO_LENGTH_MISMATCH = 0xC0000004


class PROCESS_ENTRY(ctypes.Structure):
    """Début de SYSTEM_PROCESS_INFORMATION : seuls les champs utiles sont lus."""

    _fields_ = [
        ("NextEntryOffset", wintypes.ULONG),
        ("NumberOfThreads", wintypes.ULONG),
        ("WorkingSetPrivateSize", ctypes.c_longlong),
        ("HardFaultCount", wintypes.ULONG),
        ("NumberOfThreadsHighWatermark", wintypes.ULONG),
        ("CycleTime", ctypes.c_ulonglong),
        ("CreateTime", ctypes.c_longlong),
        ("UserTime", ctypes.c_longlong),
        ("KernelTime", ctypes.c_longlong),
        ("ImageNameLength", wintypes.USHORT),
        ("ImageNameMaximumLength", wintypes.USHORT),
        ("ImageNameBuffer", ctypes.c_void_p),
        ("BasePriority", wintypes.LONG),
        ("UniqueProcessId", ctypes.c_void_p),
    ]


def by_pid() -> dict[int, int]:
    """{numéro de processus : octets}. Vide si Windows ne répond pas : l'interface n'affiche alors aucun chiffre."""
    ntdll = ctypes.WinDLL("ntdll")
    size = 512 * 1024
    for _ in range(6):
        buffer = ctypes.create_string_buffer(size)
        needed = wintypes.ULONG(0)
        status = ntdll.NtQuerySystemInformation(SYSTEM_PROCESS_INFORMATION, buffer, size, ctypes.byref(needed))
        status &= 0xFFFFFFFF
        if status == 0:
            return parse(buffer)
        if status != STATUS_INFO_LENGTH_MISMATCH:
            return {}
        size = max(size * 2, needed.value + 64 * 1024)
    return {}


def parse(buffer) -> dict[int, int]:
    found, offset, limit = {}, 0, ctypes.sizeof(buffer) - ctypes.sizeof(PROCESS_ENTRY)
    while 0 <= offset <= limit:
        entry = PROCESS_ENTRY.from_buffer(buffer, offset)
        if entry.UniqueProcessId and entry.WorkingSetPrivateSize > 0:
            found[entry.UniqueProcessId] = entry.WorkingSetPrivateSize
        if not entry.NextEntryOffset:
            break
        offset += entry.NextEntryOffset
    return found
