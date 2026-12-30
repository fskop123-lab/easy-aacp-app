"""HTTPS the way Windows' own programs do it (WinHTTP), for computers where Python's check of the certificate fails though GitHub
is fine: behind a security program that looks into connections, or with certificates Python cannot use. Windows checks the
certificate itself here; nothing is switched off. Only used after the normal way failed (easy_aacp.py, connect)."""

import ctypes
import sys
import urllib.error
import urllib.parse

SECURE, STATUS, NUMBER, CUSTOM, AUTOMATIC_PROXY = 0x00800000, 19, 0x20000000, 65535, 4


def library():
    """winhttp.dll with the kinds of its functions, or an OSError where there is none."""
    if sys.platform != 'win32':
        raise OSError('only on Windows')
    from ctypes import POINTER, c_int, c_void_p, wintypes as w
    dll = ctypes.WinDLL('winhttp', use_last_error=True)
    for name, answer, kinds in (
            ('Open', c_void_p, (w.LPCWSTR, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD)),
            ('SetTimeouts', w.BOOL, (c_void_p, c_int, c_int, c_int, c_int)),
            ('Connect', c_void_p, (c_void_p, w.LPCWSTR, w.WORD, w.DWORD)),
            ('OpenRequest', c_void_p, (c_void_p, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, c_void_p, w.DWORD)),
            ('SendRequest', w.BOOL, (c_void_p, w.LPCWSTR, w.DWORD, c_void_p, w.DWORD, w.DWORD, c_void_p)),
            ('ReceiveResponse', w.BOOL, (c_void_p, c_void_p)),
            ('QueryHeaders', w.BOOL, (c_void_p, w.DWORD, w.LPCWSTR, c_void_p, POINTER(w.DWORD), c_void_p)),
            ('ReadData', w.BOOL, (c_void_p, c_void_p, w.DWORD, POINTER(w.DWORD))),
            ('CloseHandle', w.BOOL, (c_void_p,))):
        function = getattr(dll, 'WinHttp' + name)
        function.restype, function.argtypes = answer, kinds
    return dll


class Answer:
    """As much of urlopen's answer as this app uses: status, headers.get(), read1(), and with ... as."""

    def __init__(self, url, headers=None, timeout=30):
        self.dll, self.handles = library(), []
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != 'https' or not parts.hostname:
            raise ValueError('not an https address')
        try:
            session = self.keep(self.dll.WinHttpOpen('easy-aacp', AUTOMATIC_PROXY, None, None, 0))
            self.need(self.dll.WinHttpSetTimeouts(session, *[timeout * 1000] * 4))
            server = self.keep(self.dll.WinHttpConnect(session, parts.hostname, parts.port or 443, 0))
            path = urllib.parse.urlunsplit(('', '', parts.path or '/', parts.query, ''))
            self.request = self.keep(self.dll.WinHttpOpenRequest(server, 'GET', path, None, None, None, SECURE))
            lines = ''.join('%s: %s\r\n' % pair for pair in (headers or {}).items() if pair[0].lower() != 'user-agent')
            self.need(self.dll.WinHttpSendRequest(self.request, lines or None, len(lines), None, 0, 0, None))
            self.need(self.dll.WinHttpReceiveResponse(self.request, None))
            number, size = ctypes.c_ulong(), ctypes.c_ulong(4)
            self.need(self.dll.WinHttpQueryHeaders(self.request, STATUS | NUMBER, None, ctypes.byref(number), ctypes.byref(size), None))
            self.status, self.headers = number.value, self
            if self.status >= 400:
                raise urllib.error.HTTPError(url, self.status, 'refused', {}, None)
        except BaseException:
            self.close()
            raise

    def need(self, worked):
        if not worked:
            code = ctypes.get_last_error()
            raise OSError('Windows says %d' % code)
        return worked

    def keep(self, handle):
        self.handles.append(self.need(handle))
        return handle

    def get(self, name, default=None):
        """One header."""
        text, size = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(2048)
        found = self.dll.WinHttpQueryHeaders(self.request, CUSTOM, name, text, ctypes.byref(size), None)
        return text.value if found else default

    def read1(self, most):
        block, size = ctypes.create_string_buffer(most), ctypes.c_ulong()
        self.need(self.dll.WinHttpReadData(self.request, block, most, ctypes.byref(size)))
        return block.raw[:size.value]

    def close(self):
        while self.handles:
            self.dll.WinHttpCloseHandle(self.handles.pop())

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
