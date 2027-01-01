"""What the shortcuts of the installed Windows app open: pythonw.exe with this file. It starts easy_aacp.py.

pythonw.exe has no window for errors: when the app cannot even start, this says so instead of nothing at all.
Is the app open already? Then that window comes to the front: two of them could write to the same stick.

    --installed    the installer has just finished: the window comes to the front
    --close        the installer wants to replace or remove the app: an open one is asked to close, as with its X
"""
import ctypes
import os
import re
import sys
import time
import traceback
import winreg
from ctypes import wintypes

sys.dont_write_bytecode = True          # nothing new in the folder of the app: it has to go away as a whole
for other in ('TCL_LIBRARY', 'TK_LIBRARY', 'TCLLIBPATH'):       # set by another Tcl on this PC: not the one of this app
    os.environ.pop(other, None)

# --close leaves this for the installer when somebody clicked Cancel: then it stops (build_msi.py). Gone when Windows restarts
STILL_OPEN = r'Software\fskop123-lab\Easy AACP still open'

user, kernel, registry = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32'), ctypes.WinDLL('advapi32')
kernel.OpenProcess.restype = kernel.CreateMutexW.restype = wintypes.HANDLE
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.CloseHandle.argtypes = kernel.ReleaseMutex.argtypes = [wintypes.HANDLE]
kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
registry.RegCreateKeyExW.argtypes = [wintypes.HKEY, wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.LPVOID, ctypes.POINTER(wintypes.HKEY), wintypes.LPVOID]
registry.RegCloseKey.argtypes = [wintypes.HKEY]
callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user.GetWindowTextW.argtypes = user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user.IsWindowVisible.argtypes = user.IsIconic.argtypes = user.SetForegroundWindow.argtypes = [wintypes.HWND]


def open_windows():
    """The main windows of this app, and only of the one installed here: opened by this very pythonw.exe."""
    found = []

    def look(window, _):
        title, kind, owner = ctypes.create_unicode_buffer(100), ctypes.create_unicode_buffer(100), wintypes.DWORD()
        user.GetWindowTextW(window, title, 100)
        user.GetClassNameW(window, kind, 100)
        if kind.value == 'TkTopLevel' and title.value.startswith('Easy AACP '):
            user.GetWindowThreadProcessId(window, ctypes.byref(owner))
            process = kernel.OpenProcess(0x1000, False, owner.value)      # may only ask what it is
            if process:
                path, size = ctypes.create_unicode_buffer(1000), wintypes.DWORD(1000)
                if kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)) \
                        and os.path.normcase(path.value) == os.path.normcase(sys.executable):
                    found.append(window)
                kernel.CloseHandle(process)
        return True
    user.EnumWindows(callback(look), 0)
    return found


def say_still_open(yes):
    if yes:
        key = wintypes.HKEY()           # 1: a key Windows keeps in memory only. winreg cannot make one
        if not registry.RegCreateKeyExW(winreg.HKEY_CURRENT_USER, STILL_OPEN, 0, None, 1, winreg.KEY_SET_VALUE, None, ctypes.byref(key), None):
            winreg.SetValueEx(key.value, 'Open', 0, winreg.REG_SZ, '1')
            registry.RegCloseKey(key)
        return
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, STILL_OPEN)
    except OSError:
        pass


def lock():
    """One for the app in this folder. Who has it is the app that is open; Windows takes it back when that program ends."""
    path = os.path.normcase(sys.executable).replace('\\', '/')
    return kernel.CreateMutexW(None, False, 'Local\\Easy AACP ' + path[-200:])


def taken(handle, wait=0):
    return kernel.WaitForSingleObject(handle, wait) == 0x102


def is_open(handle):
    """Also one that is only starting yet, without a window."""
    if taken(handle):
        return True
    kernel.ReleaseMutex(handle)
    return False


def close_open_ones():
    """Like a click on the X. An app that is making a stick stays open and asks: then nothing is stopped half way."""
    handle = lock()
    while is_open(handle):
        asked, until = set(), time.monotonic() + 8
        while is_open(handle) and time.monotonic() < until:
            for window in open_windows():
                if window not in asked and user.IsWindowVisible(window):        # not before it is ready
                    asked.add(window)
                    user.PostMessageW(window, 0x10, 0, 0)
            time.sleep(0.1)
        if is_open(handle) and user.MessageBoxW(None, 'Easy AACP is still open and working. Let it finish first, then click Retry.',
                                                'Easy AACP', 0x5 | 0x30 | 0x10000 | 0x40000) != 4:
            return say_still_open(is_open(handle))
    time.sleep(0.5)         # its files are free a moment later


def only_one():
    """True when no other one is open. Else its window comes to the front, also when it is only starting yet."""
    handle, until = lock(), time.monotonic() + 60       # never closed: it is taken until this program ends
    while handle and taken(handle, 200) and time.monotonic() < until:
        for window in open_windows():
            if user.IsWindowVisible(window):
                if user.IsIconic(window):
                    user.ShowWindow(window, 9)
                user.SetForegroundWindow(window)
                return False
    return True


def without_names(text):
    """People send a picture of this: not with the name of their Windows account, which is in every path."""
    for folder, name in ((os.path.dirname(sys.executable), 'Easy AACP'), (os.path.expanduser('~'), '~')):
        if len(folder) > 3:
            text = re.sub(re.escape(folder), lambda _: name, text, flags=re.IGNORECASE)
    return re.sub(r'[A-Z]:[\\/]+Users[\\/]+[^\\/:*?"<>|\r\n]+', '~', text, flags=re.IGNORECASE)


def main():
    try:
        say_still_open(False)
        if '--close' in sys.argv:
            return close_open_ones()
        if not only_one():
            return
        import easy_aacp
        easy_aacp.main()
    except BaseException as exc:
        if isinstance(exc, SystemExit) and not isinstance(exc.code, str):
            raise
        said = exc.code if isinstance(exc, SystemExit) else ''.join(traceback.format_exception(exc)[-4:])
        user.MessageBoxW(None, 'Easy AACP could not start. Download it again and open it once more.\n\n'
                         'Still not? Send a picture of this to @f10kerm on TikTok or Instagram.\n\n%s' % without_names(said),
                         'Easy AACP', 0x10)
        sys.exit(1)


if __name__ == '__main__':
    main()
