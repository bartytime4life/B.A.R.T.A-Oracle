"""Windows Credential Manager and the macOS Keychain, through the functions each system provides.

Both offer the same few methods as the Linux password store in key_store.py. Nothing here prints, and
nothing is ever written to a file. Failures carry a fixed code, never a key or a system message.
"""
from __future__ import annotations

import ctypes
import sys

SERVICES = {"kalshi": "Kalshi", "alpaca": "Alpaca paper", "eodhd": "EODHD"}
PREFIX = "B.A.R.T.A Oracle"


class Failure(Exception):
    """Carries a fixed error code, never a file path, response or key."""


def no_core_dump():
    """Keep a crash from writing a key to disk. Windows has no such limit to set."""
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


class WindowsStore:
    """One generic credential per service. It opens with the Windows sign-in, so it is never locked.

    https://learn.microsoft.com/windows/win32/api/wincred/ns-wincred-credentialw
    """
    GENERIC, THIS_COMPUTER, NOT_FOUND, LIMIT = 1, 2, 1168, 2560

    def __init__(self, service="kalshi"):
        self.target, self.user = f"{PREFIX}: {SERVICES[service]} API key", service

    def _open(self):
        from ctypes import wintypes

        class Credential(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.c_void_p),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]
        api = ctypes.WinDLL("advapi32", use_last_error=True)
        api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(Credential))]
        api.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
        api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        api.CredFree.argtypes, api.CredFree.restype = [ctypes.c_void_p], None
        for call in (api.CredReadW, api.CredWriteW, api.CredDeleteW):
            call.restype = wintypes.BOOL
        return api, Credential

    def _find(self):
        """The saved bytes, or None if there are none."""
        api, credential = self._open()
        found = ctypes.POINTER(credential)()
        if not api.CredReadW(self.target, self.GENERIC, 0, ctypes.byref(found)):
            if ctypes.get_last_error() == self.NOT_FOUND:
                return None
            raise Failure("store")
        try:
            return ctypes.string_at(found.contents.CredentialBlob, found.contents.CredentialBlobSize)
        finally:
            api.CredFree(found)

    def state(self) -> str:
        return "absent" if self._find() is None else "saved"

    def ready(self):
        self._find()

    unlock = ready

    def read(self) -> bytes:
        data = self._find()
        if data is None:
            raise Failure("none")
        return data

    def write(self, data: bytes):
        if len(data) > self.LIMIT:
            raise Failure("store")
        api, credential = self._open()
        blob = ctypes.create_string_buffer(data, len(data))
        item = credential(Type=self.GENERIC, TargetName=self.target, CredentialBlobSize=len(data),
                          CredentialBlob=ctypes.cast(blob, ctypes.c_void_p), Persist=self.THIS_COMPUTER,
                          UserName=self.user)
        if not api.CredWriteW(ctypes.byref(item), 0):
            raise Failure("store")

    def delete(self):
        api, _ = self._open()
        if not api.CredDeleteW(self.target, self.GENERIC, 0) and ctypes.get_last_error() != self.NOT_FOUND:
            raise Failure("store")


class MacStore:
    """One generic password per service in the person's default keychain.

    Only unlock() and write() may show a macOS prompt. Everything else fails instead of asking.
    https://developer.apple.com/documentation/security/keychain-services
    """
    NOT_FOUND, REFUSED, OPEN = -25300, (-25308, -25293, -128), 1

    def __init__(self, service="kalshi"):
        self.target, self.user = f"{PREFIX}: {SERVICES[service]} API key".encode(), service.encode()

    def _open(self, ask=False):
        ref, size = ctypes.c_void_p, ctypes.c_uint32
        try:
            api = ctypes.CDLL("/System/Library/Frameworks/Security.framework/Security")
            core = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        except OSError:
            raise Failure("store") from None
        api.SecKeychainSetUserInteractionAllowed.argtypes = [ctypes.c_ubyte]
        api.SecKeychainCopyDefault.argtypes = [ctypes.POINTER(ref)]
        api.SecKeychainGetStatus.argtypes = [ref, ctypes.POINTER(size)]
        api.SecKeychainUnlock.argtypes = [ref, size, ref, ctypes.c_ubyte]
        api.SecKeychainFindGenericPassword.argtypes = [ref, size, ctypes.c_char_p, size, ctypes.c_char_p,
                                                       ctypes.POINTER(size), ctypes.POINTER(ref), ctypes.POINTER(ref)]
        api.SecKeychainAddGenericPassword.argtypes = [ref, size, ctypes.c_char_p, size, ctypes.c_char_p,
                                                      size, ctypes.c_char_p, ctypes.POINTER(ref)]
        api.SecKeychainItemModifyContent.argtypes = [ref, ref, size, ctypes.c_char_p]
        api.SecKeychainItemDelete.argtypes = [ref]
        api.SecKeychainItemFreeContent.argtypes = [ref, ref]
        core.CFRelease.argtypes, core.CFRelease.restype = [ref], None
        keychain = ref()
        if api.SecKeychainSetUserInteractionAllowed(bool(ask)) or api.SecKeychainCopyDefault(ctypes.byref(keychain)):
            raise Failure("store")
        return api, core, keychain

    @staticmethod
    def _locked(api, keychain) -> bool:
        status = ctypes.c_uint32()
        if api.SecKeychainGetStatus(keychain, ctypes.byref(status)):
            raise Failure("store")
        return not status.value & MacStore.OPEN

    def _item(self, api, keychain):
        """The saved item without its secret, or None."""
        item = ctypes.c_void_p()
        code = api.SecKeychainFindGenericPassword(keychain, len(self.target), self.target, len(self.user), self.user,
                                                  None, None, ctypes.byref(item))
        if code and code != self.NOT_FOUND:
            raise Failure("locked" if code in self.REFUSED else "store")
        return None if code else item

    def _with(self, work, ask=False):
        api, core, keychain = self._open(ask)
        item = None
        try:
            item = self._item(api, keychain)
            return work(api, keychain, item)
        finally:
            if item is not None:
                core.CFRelease(item)
            core.CFRelease(keychain)

    def state(self) -> str:
        return self._with(lambda api, keychain, item: "absent" if item is None else
                          "locked" if self._locked(api, keychain) else "saved")

    def ready(self):
        def check(api, keychain, item):
            if self._locked(api, keychain):
                raise Failure("locked")
        self._with(check)

    def unlock(self):
        api, core, keychain = self._open(ask=True)
        try:
            if api.SecKeychainUnlock(keychain, 0, None, False):  # macOS asks for the password in its own window.
                raise Failure("locked")
        finally:
            core.CFRelease(keychain)
        self.ready()

    def read(self) -> bytes:
        def load(api, keychain, item):
            if item is None:
                raise Failure("none")
            if self._locked(api, keychain):
                raise Failure("locked")
            size, data = ctypes.c_uint32(), ctypes.c_void_p()
            code = api.SecKeychainFindGenericPassword(keychain, len(self.target), self.target, len(self.user), self.user,
                                                      ctypes.byref(size), ctypes.byref(data), None)
            if code:
                # The keychain is open but guards this item, for example after Python was replaced.
                raise Failure("denied" if code in self.REFUSED else "store")
            try:
                return ctypes.string_at(data, size.value)
            finally:
                api.SecKeychainItemFreeContent(None, data)
        return self._with(load)

    def write(self, data: bytes):
        self.ready()

        def save(api, keychain, item):
            code = (api.SecKeychainAddGenericPassword(keychain, len(self.target), self.target, len(self.user), self.user,
                                                      len(data), data, None) if item is None else
                    api.SecKeychainItemModifyContent(item, None, len(data), data))
            if code:
                raise Failure("denied" if code in self.REFUSED else "store")
        self._with(save, ask=True)

    def delete(self):
        def drop(api, keychain, item):
            if item is None:
                return
            if self._locked(api, keychain):
                raise Failure("locked")
            if api.SecKeychainItemDelete(item):
                raise Failure("store")
        self._with(drop)
