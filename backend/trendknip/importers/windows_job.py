"""A group of processes on Windows that ends together.

``taskkill /T`` follows the family tree from the parent, so it finds nothing once the
parent has crashed. A job object also ends what such a parent left behind.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from types import TracebackType

log = logging.getLogger(__name__)

_KILL_ON_CLOSE = 0x2000
_EXTENDED_LIMITS = 9
_SET_QUOTA_AND_TERMINATE = 0x0100 | 0x0001


class _BasicLimits(ctypes.Structure):
    _fields_ = [  # noqa: RUF012 - ctypes asks for exactly this
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [  # noqa: RUF012
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class ProcessGroup:
    """Ends the process and everything it starts when the block ends. Does nothing on
    other systems, which have process groups of their own."""

    def __init__(self, pid: int) -> None:
        self._job: int | None = None
        if sys.platform == "win32":
            self._join(pid)

    def _join(self, pid: int) -> None:
        if sys.platform != "win32":
            return
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        for name in ("CreateJobObjectW", "OpenProcess"):
            getattr(kernel, name).restype = ctypes.c_void_p
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_CLOSE
        job = kernel.CreateJobObjectW(None, None)
        process = kernel.OpenProcess(_SET_QUOTA_AND_TERMINATE, False, pid)
        ready = bool(job and process) and kernel.SetInformationJobObject(
            ctypes.c_void_p(job), _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)
        )
        if ready and kernel.AssignProcessToJobObject(
            ctypes.c_void_p(job), ctypes.c_void_p(process)
        ):
            self._job = job
        else:
            log.warning("No job object for a process: error %s.", ctypes.get_last_error())
            if job:
                kernel.CloseHandle(ctypes.c_void_p(job))
        if process:
            kernel.CloseHandle(ctypes.c_void_p(process))

    def __enter__(self) -> ProcessGroup:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if sys.platform == "win32" and self._job is not None:
            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(self._job))
            self._job = None
