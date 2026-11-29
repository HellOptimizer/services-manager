# -*- coding: utf-8 -*-
"""Accès aux services Windows par l'API du Gestionnaire de contrôle des services (advapi32), sans passer
par sc.exe ni net.exe : aucun texte de console à interpréter, résultats identiques quelle que soit la langue."""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# Droits
SC_MANAGER_CONNECT = 0x0001
SC_MANAGER_ENUMERATE_SERVICE = 0x0004
SERVICE_QUERY_CONFIG = 0x0001
SERVICE_CHANGE_CONFIG = 0x0002
SERVICE_QUERY_STATUS = 0x0004
SERVICE_ENUMERATE_DEPENDENTS = 0x0008
SERVICE_START = 0x0010
SERVICE_STOP = 0x0020

# Types, états, démarrage
SERVICE_WIN32 = 0x30
SERVICE_STATE_ALL = 0x03
SERVICE_ACTIVE = 0x01
SERVICE_USER_SERVICE = 0x40
SERVICE_USERSERVICE_INSTANCE = 0x80
SC_ENUM_PROCESS_INFO = 0
SERVICE_NO_CHANGE = 0xFFFFFFFF
SERVICE_CONTROL_STOP = 1

BOOT, SYSTEM, AUTO, DEMAND, DISABLED = 0, 1, 2, 3, 4
START_LABELS = {
    BOOT: "Démarrage du système",
    SYSTEM: "Système",
    AUTO: "Automatique",
    DEMAND: "Manuel",
    DISABLED: "Désactivé",
}
START_SC = {AUTO: "auto", DEMAND: "demand", DISABLED: "disabled"}  # valeurs de « sc config … start= »

STOPPED, START_PENDING, STOP_PENDING, RUNNING, CONTINUE_PENDING, PAUSE_PENDING, PAUSED = range(1, 8)
STATE_KEYS = {
    STOPPED: "stopped",
    START_PENDING: "starting",
    STOP_PENDING: "stopping",
    RUNNING: "running",
    CONTINUE_PENDING: "starting",
    PAUSE_PENDING: "stopping",
    PAUSED: "paused",
}

SERVICE_CONFIG_DESCRIPTION = 1
SERVICE_CONFIG_DELAYED_AUTO_START_INFO = 3
SERVICE_CONFIG_TRIGGER_INFO = 8

ERROR_INSUFFICIENT_BUFFER = 122
ERROR_MORE_DATA = 234
ERROR_SERVICE_ALREADY_RUNNING = 1056
ERROR_SERVICE_NOT_ACTIVE = 1062
ERROR_SERVICE_DOES_NOT_EXIST = 1060

MESSAGES = {
    5: "accès refusé : Windows protège ce service",
    1051: "d'autres services en cours d'exécution dépendent de lui",
    1052: "ce service n'accepte pas d'être arrêté",
    1053: "le service n'a pas répondu à temps",
    1058: "le service est désactivé : réactivez-le avant de le démarrer",
    1060: "ce service n'existe pas sur ce PC",
    1061: "le service ne peut pas recevoir de commande pour le moment",
    1068: "un service dont il dépend n'a pas pu démarrer",
    1069: "le compte du service n'a pas pu ouvrir de session",
    1072: "le service est en cours de suppression",
}


class ServiceError(OSError):
    def __init__(self, code: int, action: str = ""):
        self.code = code
        text = MESSAGES.get(code) or ctypes.FormatError(code).strip().rstrip(".") or f"erreur {code}"
        super().__init__(code, f"{action} : {text}" if action else text)
        self.text = text


class SERVICE_STATUS(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", wintypes.DWORD),
        ("dwCurrentState", wintypes.DWORD),
        ("dwControlsAccepted", wintypes.DWORD),
        ("dwWin32ExitCode", wintypes.DWORD),
        ("dwServiceSpecificExitCode", wintypes.DWORD),
        ("dwCheckPoint", wintypes.DWORD),
        ("dwWaitHint", wintypes.DWORD),
    ]


class SERVICE_STATUS_PROCESS(ctypes.Structure):
    _fields_ = SERVICE_STATUS._fields_ + [("dwProcessId", wintypes.DWORD), ("dwServiceFlags", wintypes.DWORD)]


class ENUM_SERVICE_STATUS_PROCESSW(ctypes.Structure):
    _fields_ = [
        ("lpServiceName", wintypes.LPWSTR),
        ("lpDisplayName", wintypes.LPWSTR),
        ("ServiceStatusProcess", SERVICE_STATUS_PROCESS),
    ]


class QUERY_SERVICE_CONFIGW(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", wintypes.DWORD),
        ("dwStartType", wintypes.DWORD),
        ("dwErrorControl", wintypes.DWORD),
        ("lpBinaryPathName", wintypes.LPWSTR),
        ("lpLoadOrderGroup", wintypes.LPWSTR),
        ("dwTagId", wintypes.DWORD),
        ("lpDependencies", wintypes.LPWSTR),
        ("lpServiceStartName", wintypes.LPWSTR),
        ("lpDisplayName", wintypes.LPWSTR),
    ]


class SERVICE_DESCRIPTIONW(ctypes.Structure):
    _fields_ = [("lpDescription", wintypes.LPWSTR)]


class SERVICE_DELAYED_AUTO_START_INFO(ctypes.Structure):
    _fields_ = [("fDelayedAutostart", wintypes.BOOL)]


class SERVICE_TRIGGER_INFO(ctypes.Structure):
    _fields_ = [("cTriggers", wintypes.DWORD), ("pTriggers", ctypes.c_void_p), ("pReserved", ctypes.c_void_p)]


SC_HANDLE = wintypes.HANDLE
advapi32.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
advapi32.OpenSCManagerW.restype = SC_HANDLE
advapi32.OpenServiceW.argtypes = [SC_HANDLE, wintypes.LPCWSTR, wintypes.DWORD]
advapi32.OpenServiceW.restype = SC_HANDLE
advapi32.CloseServiceHandle.argtypes = [SC_HANDLE]
advapi32.EnumServicesStatusExW.argtypes = [
    SC_HANDLE,
    ctypes.c_int,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
    wintypes.LPCWSTR,
]
advapi32.QueryServiceConfigW.argtypes = [SC_HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
advapi32.QueryServiceConfig2W.argtypes = [
    SC_HANDLE,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
advapi32.QueryServiceStatusEx.argtypes = [
    SC_HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
advapi32.ChangeServiceConfigW.argtypes = [
    SC_HANDLE,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_void_p,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
]
advapi32.ChangeServiceConfig2W.argtypes = [SC_HANDLE, wintypes.DWORD, ctypes.c_void_p]
advapi32.StartServiceW.argtypes = [SC_HANDLE, wintypes.DWORD, ctypes.c_void_p]
advapi32.ControlService.argtypes = [SC_HANDLE, wintypes.DWORD, ctypes.POINTER(SERVICE_STATUS)]
advapi32.EnumDependentServicesW.argtypes = [
    SC_HANDLE,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
]


class _Handle:
    def __init__(self, handle, action):
        if not handle:
            raise ServiceError(ctypes.get_last_error(), action)
        self.handle = handle

    def __enter__(self):
        return self.handle

    def __exit__(self, *exc):
        advapi32.CloseServiceHandle(self.handle)


def _manager(access=SC_MANAGER_CONNECT | SC_MANAGER_ENUMERATE_SERVICE):
    return _Handle(advapi32.OpenSCManagerW(None, None, access), "Gestionnaire de services")


def _service(scm, name, access):
    return _Handle(advapi32.OpenServiceW(scm, name, access), name)


def _query_buffer(call, initial=4096):
    """Appelle une fonction Query* qui indique la taille nécessaire, et retourne le tampon rempli."""
    size = wintypes.DWORD(initial)
    for _ in range(3):
        buffer = ctypes.create_string_buffer(size.value)
        needed = wintypes.DWORD(0)
        if call(buffer, size.value, ctypes.byref(needed)):
            return buffer
        error = ctypes.get_last_error()
        if error not in (ERROR_INSUFFICIENT_BUFFER, ERROR_MORE_DATA):
            raise ServiceError(error)
        size = wintypes.DWORD(max(needed.value, size.value * 2))
    raise ServiceError(ERROR_INSUFFICIENT_BUFFER)


def _config_fields(handle):
    buffer = _query_buffer(lambda b, n, need: advapi32.QueryServiceConfigW(handle, b, n, need))
    cfg = ctypes.cast(buffer, ctypes.POINTER(QUERY_SERVICE_CONFIGW)).contents
    deps = []
    address = ctypes.c_void_p.from_buffer(buffer, QUERY_SERVICE_CONFIGW.lpDependencies.offset).value
    if address:  # liste de chaînes terminée par deux zéros ; « + » préfixe un groupe
        while True:
            item = ctypes.wstring_at(address)
            if not item:
                break
            deps.append(item)
            address += (len(item) + 1) * ctypes.sizeof(ctypes.c_wchar)
    return {
        "type": cfg.dwServiceType,
        "start": cfg.dwStartType,
        "display": cfg.lpDisplayName or "",
        "path": cfg.lpBinaryPathName or "",
        "account": cfg.lpServiceStartName or "",
        "dependencies": deps,
    }


def _config2(handle, level):
    try:
        return _query_buffer(lambda b, n, need: advapi32.QueryServiceConfig2W(handle, level, b, n, need), 1024)
    except ServiceError:
        return None


def _description(handle) -> str:
    buffer = _config2(handle, SERVICE_CONFIG_DESCRIPTION)
    if buffer is None:
        return ""
    text = ctypes.cast(buffer, ctypes.POINTER(SERVICE_DESCRIPTIONW)).contents.lpDescription
    return (text or "").strip()


def _delayed(handle) -> bool:
    buffer = _config2(handle, SERVICE_CONFIG_DELAYED_AUTO_START_INFO)
    return bool(
        buffer and ctypes.cast(buffer, ctypes.POINTER(SERVICE_DELAYED_AUTO_START_INFO)).contents.fDelayedAutostart
    )


def _triggered(handle) -> bool:
    buffer = _config2(handle, SERVICE_CONFIG_TRIGGER_INFO)
    return bool(buffer and ctypes.cast(buffer, ctypes.POINTER(SERVICE_TRIGGER_INFO)).contents.cTriggers)


def _status(handle) -> SERVICE_STATUS_PROCESS:
    status = SERVICE_STATUS_PROCESS()
    needed = wintypes.DWORD(0)
    if not advapi32.QueryServiceStatusEx(handle, 0, ctypes.byref(status), ctypes.sizeof(status), ctypes.byref(needed)):
        raise ServiceError(ctypes.get_last_error())
    return status


# ---------------------------------------------------------------- lecture
def list_services(with_details: bool = True) -> list[dict]:
    """Tous les services Win32 du PC, avec leur état et (si demandé) leur configuration."""
    with _manager() as scm:
        resume = wintypes.DWORD(0)
        size = 256 * 1024
        rows = []
        while True:
            buffer = ctypes.create_string_buffer(size)
            needed, returned = wintypes.DWORD(0), wintypes.DWORD(0)
            ok = advapi32.EnumServicesStatusExW(
                scm,
                SC_ENUM_PROCESS_INFO,
                SERVICE_WIN32,
                SERVICE_STATE_ALL,
                buffer,
                size,
                ctypes.byref(needed),
                ctypes.byref(returned),
                ctypes.byref(resume),
                None,
            )
            error = 0 if ok else ctypes.get_last_error()
            if not ok and error != ERROR_MORE_DATA:
                raise ServiceError(error, "Liste des services")
            array = ctypes.cast(buffer, ctypes.POINTER(ENUM_SERVICE_STATUS_PROCESSW))
            for i in range(returned.value):
                item = array[i]
                st = item.ServiceStatusProcess
                rows.append(
                    {
                        "name": item.lpServiceName,
                        "display": item.lpDisplayName or item.lpServiceName,
                        "state": STATE_KEYS.get(st.dwCurrentState, "unknown"),
                        "pid": st.dwProcessId,
                        "type": st.dwServiceType,
                        "canStop": bool(st.dwControlsAccepted & 1),
                    }
                )
            if ok:
                break
            size = max(size * 2, needed.value + 1024)
        if with_details:
            for row in rows:
                enum_display = row["display"]
                row.update(_details(scm, row["name"]))
                row["display"] = enum_display
    rows.sort(key=lambda r: r["display"].casefold())
    return rows


def _details(scm, name) -> dict:
    try:
        with _service(scm, name, SERVICE_QUERY_CONFIG) as handle:
            cfg = _config_fields(handle)
            return {
                "display": cfg["display"] or name,
                "start": cfg["start"],
                "delayed": cfg["start"] == AUTO and _delayed(handle),
                "triggered": _triggered(handle),
                "description": _description(handle),
                "path": cfg["path"],
                "account": cfg["account"],
                "dependencies": cfg["dependencies"],
                "user": bool(cfg["type"] & (SERVICE_USER_SERVICE | SERVICE_USERSERVICE_INSTANCE)),
                "readable": True,
            }
    except ServiceError:
        return {
            "display": name,
            "start": None,
            "delayed": False,
            "triggered": False,
            "description": "",
            "path": "",
            "account": "",
            "dependencies": [],
            "user": False,
            "readable": False,
        }


def query(name: str) -> dict | None:
    """État et configuration d'un service, ou None s'il n'existe pas."""
    with _manager(SC_MANAGER_CONNECT) as scm:
        try:
            with _service(scm, name, SERVICE_QUERY_STATUS) as handle:
                st = _status(handle)
        except ServiceError as error:
            if error.code == ERROR_SERVICE_DOES_NOT_EXIST:
                return None
            raise
        row = {
            "name": name,
            "state": STATE_KEYS.get(st.dwCurrentState, "unknown"),
            "pid": st.dwProcessId,
            "type": st.dwServiceType,
            "canStop": bool(st.dwControlsAccepted & 1),
        }
        row.update(_details(scm, name))
        return row


def dependents(name: str) -> list[str]:
    """Services en cours d'exécution qui dépendent de celui-ci (noms affichés)."""
    try:
        with _manager(SC_MANAGER_CONNECT) as scm, _service(scm, name, SERVICE_ENUMERATE_DEPENDENTS) as handle:
            return _dependents(handle)
    except ServiceError:
        return []


class ENUM_SERVICE_STATUSW(ctypes.Structure):
    _fields_ = [
        ("lpServiceName", wintypes.LPWSTR),
        ("lpDisplayName", wintypes.LPWSTR),
        ("ServiceStatus", SERVICE_STATUS),
    ]


def _dependents(handle) -> list[str]:
    needed, count = wintypes.DWORD(0), wintypes.DWORD(0)
    size = 16 * 1024
    buffer = ctypes.create_string_buffer(size)
    if not advapi32.EnumDependentServicesW(
        handle, SERVICE_ACTIVE, buffer, size, ctypes.byref(needed), ctypes.byref(count)
    ):
        return []
    array = ctypes.cast(buffer, ctypes.POINTER(ENUM_SERVICE_STATUSW))
    return [array[i].lpDisplayName or array[i].lpServiceName for i in range(count.value)]


# ---------------------------------------------------------------- modifications
def set_start(name: str, start: int, delayed: bool | None = None) -> None:
    """Change le type de démarrage (et le démarrage différé pour « Automatique »)."""
    with _manager(SC_MANAGER_CONNECT) as scm, _service(
        scm, name, SERVICE_CHANGE_CONFIG | SERVICE_QUERY_CONFIG
    ) as handle:
        if not advapi32.ChangeServiceConfigW(
            handle, SERVICE_NO_CHANGE, start, SERVICE_NO_CHANGE, None, None, None, None, None, None, None
        ):
            raise ServiceError(ctypes.get_last_error(), "Type de démarrage")
        if start == AUTO and delayed is not None:
            info = SERVICE_DELAYED_AUTO_START_INFO(bool(delayed))
            if not advapi32.ChangeServiceConfig2W(handle, SERVICE_CONFIG_DELAYED_AUTO_START_INFO, ctypes.byref(info)):
                raise ServiceError(ctypes.get_last_error(), "Démarrage différé")


def _wait(handle, target: int, timeout: float) -> int:
    deadline = time.monotonic() + timeout
    while True:
        state = _status(handle).dwCurrentState
        if state == target or time.monotonic() >= deadline:
            return state
        time.sleep(0.25)


def start(name: str, timeout: float = 30) -> str:
    with _manager(SC_MANAGER_CONNECT) as scm, _service(scm, name, SERVICE_START | SERVICE_QUERY_STATUS) as handle:
        if not advapi32.StartServiceW(handle, 0, None):
            error = ctypes.get_last_error()
            if error != ERROR_SERVICE_ALREADY_RUNNING:
                raise ServiceError(error, "Démarrage")
        state = _wait(handle, RUNNING, timeout)
        return STATE_KEYS.get(state, "unknown")


def stop(name: str, timeout: float = 30) -> str:
    with _manager(SC_MANAGER_CONNECT) as scm, _service(scm, name, SERVICE_STOP | SERVICE_QUERY_STATUS) as handle:
        status = SERVICE_STATUS()
        if not advapi32.ControlService(handle, SERVICE_CONTROL_STOP, ctypes.byref(status)):
            error = ctypes.get_last_error()
            if error != ERROR_SERVICE_NOT_ACTIVE:
                raise ServiceError(error, "Arrêt")
        state = _wait(handle, STOPPED, timeout)
        return STATE_KEYS.get(state, "unknown")


def start_label(start_type, delayed=False, triggered=False) -> str:
    if start_type is None:
        return "Inconnu"
    label = START_LABELS.get(start_type, str(start_type))
    if start_type == AUTO and delayed:
        label += " (différé)"
    if triggered and start_type in (AUTO, DEMAND):
        label += ", sur déclencheur"
    return label
