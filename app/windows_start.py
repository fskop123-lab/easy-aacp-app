"""What the shortcuts of the installed Windows app open: pythonw.exe with this file. It starts easy_aacp.py.

pythonw.exe has no window for errors: when the app cannot even start, this says so instead of nothing at all.

    --installed    the installer has just finished: the window comes to the front
    --close        the installer wants to replace or remove the app: an open one is asked to close, as with its X
"""
import os
import sys
import time
import traceback

sys.dont_write_bytecode = True          # nothing new in the folder of the app: it has to go away as a whole
for other in ('TCL_LIBRARY', 'TK_LIBRARY', 'TCLLIBPATH'):       # set by another Tcl on this PC: not the one of this app
    os.environ.pop(other, None)


def open_windows():
    """The main windows of this app, and only of the one installed here: opened by this very pythonw.exe."""
    import ctypes
    from ctypes import wintypes
    user, kernel, found = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32'), []
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.GetWindowTextW.argtypes = user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]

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


def close_open_ones():
    """Like a click on the X. An app that is making a stick stays open and asks: then nothing is stopped half way."""
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL('user32')
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    while open_windows():
        for window in open_windows():
            user.PostMessageW(window, 0x10, 0, 0)
        until = time.monotonic() + 5
        while open_windows() and time.monotonic() < until:
            time.sleep(0.1)
        if open_windows() and user.MessageBoxW(None, 'Easy AACP is still open and working. Let it finish first, then click Retry.',
                                               'Easy AACP', 0x5 | 0x30 | 0x10000 | 0x40000) != 4:      # Cancel: Windows asks itself
            return
    time.sleep(0.5)         # the window is gone a moment before its program is


def main():
    try:
        if '--close' in sys.argv:
            return close_open_ones()
        import easy_aacp
        easy_aacp.main()
    except BaseException as exc:
        if isinstance(exc, SystemExit) and not isinstance(exc.code, str):
            raise
        import ctypes
        said = exc.code if isinstance(exc, SystemExit) else ''.join(traceback.format_exception(exc)[-4:])
        ctypes.windll.user32.MessageBoxW(None, 'Easy AACP could not start. Download it again and open it once more.\n\n'
                                         'Still not? Send a picture of this to @f10kerm on TikTok or Instagram.\n\n%s' % said,
                                         'Easy AACP', 0x10)
        sys.exit(1)


if __name__ == '__main__':
    main()
