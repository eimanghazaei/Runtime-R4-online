"""Own a Windows command tree across short-lived shell launchers."""

import ctypes
import logging
import subprocess
import weakref
from ctypes import wintypes

import psutil


_CREATE_SUSPENDED = 0x00000004
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_create = _kernel.CreateJobObjectW
_create.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
_create.restype = wintypes.HANDLE
_assign = _kernel.AssignProcessToJobObject
_assign.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
_assign.restype = wintypes.BOOL
_terminate = _kernel.TerminateJobObject
_terminate.argtypes = (wintypes.HANDLE, wintypes.UINT)
_terminate.restype = wintypes.BOOL
_close = _kernel.CloseHandle
_close.argtypes = (wintypes.HANDLE,)
_close.restype = wintypes.BOOL


def spawn(args, *, creationflags, stdin, **kwargs):
    """Assign the suspended shell before it can create a detached grandchild."""
    proc = subprocess.Popen(
        args, stdin=stdin, creationflags=creationflags | _CREATE_SUSPENDED, **kwargs
    )
    try:
        job = _create(None, None)
        if job:
            # Closing the handle on normal exit deliberately leaves background
            # services alive. Only an explicit interruption terminates the job.
            close = weakref.finalize(proc, _close, job)
            if _assign(job, proc._handle):
                proc._youtab_job = job
            else:
                # Some hosts disallow nesting. Keep the existing tree fallback.
                close()
        if not hasattr(proc, "_youtab_job"):
            logging.getLogger(__name__).debug("Windows job unavailable for PID %s", proc.pid)
        psutil.Process(proc.pid).resume()
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    return proc


def terminate(job: int) -> bool:
    """Terminate members of this private job, including reparented children."""
    return bool(_terminate(job, 1))
