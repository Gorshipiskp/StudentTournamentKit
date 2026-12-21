"""Send just the observer's fixed F8 binding to the foreground CS2 client on Windows."""

import ctypes
import os
from ctypes import wintypes as w
from pathlib import Path


class Keyboard(ctypes.Structure):
    _fields_ = [
        ("vk", w.WORD),
        ("scan", w.WORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class Mouse(ctypes.Structure):
    _fields_ = [
        ("dx", w.LONG),
        ("dy", w.LONG),
        ("data", w.DWORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class Payload(ctypes.Union):
    _fields_ = [("keyboard", Keyboard), ("mouse", Mouse)]


class Input(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("payload", Payload)]


def bind(dll, name, result, *args):
    func = getattr(dll, name)
    func.restype = result
    func.argtypes = args
    return func


class ObserverWindow:
    def __init__(self, cfg):
        if os.name != "nt":
            raise ValueError("Для автоматического переключения нужна Windows.")
        cfg = cfg.resolve()
        root = cfg.parents[2]
        exe = root / "game/bin/win64/cs2.exe"
        if (
            cfg != root / "game/csgo/cfg"
            or not exe.is_file()
            or (root / "steamcmd.exe").exists()
        ):
            raise ValueError("Выберите game/csgo/cfg клиента CS2, а не сервера.")
        self.client = exe.resolve()
        user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        self.foreground = bind(user, "GetForegroundWindow", w.HWND)
        self.process = bind(
            user, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD)
        )
        self.held = bind(user, "GetAsyncKeyState", w.SHORT, ctypes.c_int)
        self.send = bind(
            user, "SendInput", w.UINT, w.UINT, ctypes.POINTER(Input), ctypes.c_int
        )
        self.open = bind(kernel, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
        self.path = bind(
            kernel,
            "QueryFullProcessImageNameW",
            w.BOOL,
            w.HANDLE,
            w.DWORD,
            w.LPWSTR,
            ctypes.POINTER(w.DWORD),
        )
        self.close = bind(kernel, "CloseHandle", w.BOOL, w.HANDLE)

    def window(self):
        hwnd = self.foreground()
        pid = w.DWORD()
        if not hwnd or not self.process(hwnd, ctypes.byref(pid)):
            return None
        handle = self.open(
            0x1000, False, pid.value
        )  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            size = w.DWORD(32768)
            name = ctypes.create_unicode_buffer(size.value)
            if (
                self.path(handle, 0, name, ctypes.byref(size))
                and Path(name.value).resolve() == self.client
            ):
                return hwnd
        finally:
            self.close(handle)
        return None

    def apply(self):
        hwnd = self.window()
        if not hwnd:
            return "background"
        # Avoid shortcuts and held keys. Never raise, focus or control other windows.
        if any(self.held(key) & 0x8000 for key in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x77)):
            return "busy"
        keys = (Input * 2)()
        for event, flags in zip(keys, (0x0008, 0x0008 | 0x0002)):
            event.type = 1  # INPUT_KEYBOARD
            event.payload.keyboard = Keyboard(0, 0x42, flags, 0, 0)  # F8 scan code
        if self.foreground() != hwnd:
            return "background"
        sent = self.send(2, keys, ctypes.sizeof(Input))
        if sent == 1:  # Do not leave a key held after a partial Windows input event.
            self.send(1, ctypes.pointer(keys[1]), ctypes.sizeof(Input))
        return "sent" if sent == 2 else "failed"
