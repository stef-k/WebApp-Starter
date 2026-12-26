"""Terminal checks and startup messages for source and bundled launchers."""
import sys


def announce(message, *, error=False):
    """Report startup results on an available stream without redirecting the process."""
    outputs = (sys.stderr, sys.stdout) if error else (sys.stdout, sys.stderr)
    for stream in outputs:
        if stream is not None and not getattr(stream, "closed", False):
            print(message, file=stream, flush=True)
            return


def interactive_console() -> bool:
    """Require a local prompt and all three streams used by Python input()."""
    if any(stream is None or getattr(stream, "closed", False) for stream in (sys.stdin, sys.stdout, sys.stderr)):
        return False
    try:
        if not (sys.stdin.isatty() and sys.stderr.isatty()):
            return False
    except (AttributeError, OSError, ValueError):
        return False
    if sys.platform == "win32":
        # Windows reports NUL as a character device (isatty can be true),
        # but getpass uses the actual console and would hang unattended.
        import ctypes
        import msvcrt
        from ctypes import wintypes
        try:
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
            mode = wintypes.DWORD()
            check = ctypes.windll.kernel32.GetConsoleMode
            check.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            check.restype = wintypes.BOOL
            return bool(check(handle, ctypes.byref(mode)))
        except (AttributeError, OSError, ValueError):
            return False
    return True
