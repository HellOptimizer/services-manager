# -*- coding: utf-8 -*-
"""Ce que ce PC possède, en rapport avec les services expliqués : Bluetooth, lecteur d'empreintes, imprimante, scanner…

Lecture seule. Les appareils viennent du Gestionnaire de périphériques (cfgmgr32, appareils présents seulement), les
imprimantes du registre, le type de disque du pilote de stockage. Un appareil absent aujourd'hui peut être branché
demain : ces constats éclairent une décision, ils ne la prennent jamais.
"""
from __future__ import annotations

import ctypes
import os
import winreg
from ctypes import wintypes

CM_GETIDLIST_FILTER_PRESENT = 0x00000100
CM_GETIDLIST_FILTER_CLASS = 0x00000200
CR_BUFFER_SMALL = 0x1A

# Classes d'installation documentées par Microsoft (« System-Defined Device Setup Classes »)
CLASSES = {
    "bluetooth": "{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}",
    "biometrie": "{53d29ef7-377c-4d14-864b-eb3a85769359}",
    "carte": "{50dd5230-ba8a-11d1-bf5d-0000f805f530}",
    "image": "{6bdd1fc6-810f-11d0-bec7-08002be2092f}",
    "capteur": "{5175d334-c371-4806-b3ba-71fd53c9258d}",
}

# Imprimantes sans appareil derrière : PDF, XPS, télécopie, OneNote
VIRTUAL_PRINTERS = ("microsoft print to pdf", "microsoft xps", "microsoft shared fax", "onenote", "microsoft openxps")

# service expliqué -> (ce qu'on a cherché, phrase si présent, phrase si absent)
LINKS = {
    "bthserv": ("bluetooth", "Bluetooth présent sur ce PC.", "Aucun appareil Bluetooth sur ce PC."),
    "BTAGService": ("bluetooth", "Bluetooth présent sur ce PC.", "Aucun appareil Bluetooth sur ce PC."),
    "BthAvctpSvc": ("bluetooth", "Bluetooth présent sur ce PC.", "Aucun appareil Bluetooth sur ce PC."),
    "WbioSrvc": ("biometrie", "Lecteur d'empreintes ou caméra Windows Hello présent.",
                 "Aucun lecteur d'empreintes ni caméra Windows Hello. Le code PIN n'en a pas besoin."),
    "SCardSvr": ("carte", "Lecteur de carte à puce présent.", "Aucun lecteur de carte à puce branché."),
    "ScDeviceEnum": ("carte", "Lecteur de carte à puce présent.", "Aucun lecteur de carte à puce branché."),
    "SCPolicySvc": ("carte", "Lecteur de carte à puce présent.", "Aucun lecteur de carte à puce branché."),
    "StiSvc": ("image", "Scanner ou appareil d'image présent.", "Aucun scanner installé."),
    "SensorService": ("capteur", "Capteurs présents (rotation, lumière ou position).", "Aucun capteur sur ce PC."),
    "SensrSvc": ("capteur", "Capteurs présents (rotation, lumière ou position).", "Aucun capteur sur ce PC."),
    "Spooler": ("imprimante", "Imprimante installée.",
                "Aucune imprimante installée. « Imprimer en PDF » a quand même besoin de ce service."),
    "PrintNotify": ("imprimante", "Imprimante installée.", "Aucune imprimante installée."),
}


def devices(guid: str) -> int | None:
    """Nombre d'appareils présents dans une classe, ou None si Windows ne répond pas."""
    cfgmgr = ctypes.WinDLL("cfgmgr32")
    flags = CM_GETIDLIST_FILTER_CLASS | CM_GETIDLIST_FILTER_PRESENT
    for _ in range(3):  # la liste peut grandir entre les deux appels
        length = wintypes.ULONG(0)
        if cfgmgr.CM_Get_Device_ID_List_SizeW(ctypes.byref(length), ctypes.c_wchar_p(guid), flags):
            return None
        buffer = ctypes.create_unicode_buffer(max(2, length.value))
        code = cfgmgr.CM_Get_Device_ID_ListW(ctypes.c_wchar_p(guid), buffer, len(buffer), flags)
        if code == 0:
            return len([i for i in buffer[:].split("\0") if i])
        if code != CR_BUFFER_SMALL:
            return None
    return None


def printers() -> int | None:
    """Imprimantes installées (hors PDF, XPS, télécopie), lues dans le registre : le spouleur peut être arrêté."""
    count = 0
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Print\Printers") as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                    try:
                        driver = str(winreg.QueryValueEx(key, "Printer Driver")[0]).lower()
                    except OSError:
                        driver = ""
                    count += bool(driver) and not any(v in driver for v in VIRTUAL_PRINTERS)
    except OSError:
        return None
    try:  # imprimantes partagées par un autre PC
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Printers\Connections") as key:
            count += winreg.QueryInfoKey(key)[0]
    except OSError:
        pass
    return count


class STORAGE_PROPERTY_QUERY(ctypes.Structure):
    _fields_ = [("PropertyId", wintypes.DWORD), ("QueryType", wintypes.DWORD), ("AdditionalParameters", wintypes.BYTE * 1)]


class DEVICE_SEEK_PENALTY_DESCRIPTOR(ctypes.Structure):
    _fields_ = [("Version", wintypes.DWORD), ("Size", wintypes.DWORD), ("IncursSeekPenalty", wintypes.BOOLEAN)]


def system_disk_is_ssd() -> bool | None:
    """Vrai pour un SSD (pas de temps de déplacement de tête), faux pour un disque dur, None si inconnu."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                     wintypes.DWORD, wintypes.HANDLE]
    kernel32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                         wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    volume = "\\\\.\\" + os.environ.get("SystemDrive", "C:")
    handle = kernel32.CreateFileW(volume, 0, 0x1 | 0x2, None, 3, 0, None)  # accès 0 : on interroge, on ne lit rien
    if handle in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        query = STORAGE_PROPERTY_QUERY(7, 0)  # StorageDeviceSeekPenaltyProperty
        answer, returned = DEVICE_SEEK_PENALTY_DESCRIPTOR(), wintypes.DWORD(0)
        ok = kernel32.DeviceIoControl(handle, 0x002D1400, ctypes.byref(query), ctypes.sizeof(query), ctypes.byref(answer),
                                      ctypes.sizeof(answer), ctypes.byref(returned), None)
        return (not answer.IncursSeekPenalty) if ok else None
    finally:
        kernel32.CloseHandle(handle)


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in ("total", "available", "page_total", "page_available", "virtual_total",
                                          "virtual_available", "extended")]


def total_memory() -> int:
    status = MEMORYSTATUSEX(dwLength=ctypes.sizeof(MEMORYSTATUSEX))
    return status.total if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 0


def _safely(function, *args):
    try:
        return function(*args)
    except (OSError, AttributeError, ValueError):
        return None


def survey() -> dict:
    """Relevé complet : {appareil : nombre ou None}, plus le disque système et la mémoire du PC."""
    found = {name: _safely(devices, guid) for name, guid in CLASSES.items()}
    found["imprimante"] = _safely(printers)
    found["ssd"] = _safely(system_disk_is_ssd)
    found["memoire"] = _safely(total_memory) or 0
    return found


def findings(found: dict) -> dict:
    """{service : {"present": bool, "text": phrase}} pour les services dont l'utilité dépend du matériel."""
    out = {}
    for service, (what, yes, no) in LINKS.items():
        count = found.get(what)
        if count is not None:
            out[service] = {"present": count > 0, "text": yes if count else no}
    if found.get("ssd") is not None:
        gigabytes = round(found.get("memoire", 0) / 1024**3)
        disk = "Disque système : SSD" if found["ssd"] else "Disque système : disque dur, le préchargement y est utile"
        out["SysMain"] = {"present": True, "text": disk + (f" ; {gigabytes} Go de mémoire." if gigabytes else ".")}
    return out
