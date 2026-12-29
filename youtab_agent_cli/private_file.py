"""Create credential files with restricted access before writing any data."""

import os
from pathlib import Path
import uuid


def create_private_fd(path: Path) -> int:
    """Create a new file exclusively. The caller owns the returned descriptor."""
    if os.name != "nt":
        return os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)

    import msvcrt
    import pywintypes
    import win32con

    # Reuse the desktop token writer's protected user + SYSTEM DACL and
    # handle verification. Windows ignores POSIX group and other mode bits.
    from youtab_agent_cli.windows_ssh_runtime import _open, _OPEN_REPARSE_POINT

    try:
        handle = _open(
            path, win32con.GENERIC_WRITE | win32con.READ_CONTROL,
            win32con.CREATE_NEW, win32con.FILE_ATTRIBUTE_NORMAL | _OPEN_REPARSE_POINT,
        )
    except pywintypes.error as exc:
        raise OSError(None, exc.strerror, str(path), exc.winerror) from exc
    try:
        fd = msvcrt.open_osfhandle(int(handle), os.O_WRONLY | os.O_BINARY | os.O_NOINHERIT)
    except BaseException:
        handle.Close()
        raise
    handle.Detach()  # The CRT now owns the kernel handle.
    return fd


def private_temp(path: Path) -> tuple[int, Path]:
    """Create a private temporary file on the same volume as its destination."""
    tmp = path.with_name(f".{path.name.lstrip('.')}_{uuid.uuid4().hex}.tmp")
    return create_private_fd(tmp), tmp


def restore_private_file(path: Path, data: bytes) -> None:
    """Replace even an existing, permissive file with a new private file."""
    fd, tmp = private_temp(path)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
