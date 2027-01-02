"""The folder for videos of the user, wherever the system keeps it.

People move it: OneDrive takes it along, or it goes to a larger drive. So the system is
asked, and nothing is put together from the name of the user.
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import sys
import uuid
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

#: FOLDERID_Videos, https://learn.microsoft.com/windows/win32/shell/knownfolderid
_VIDEOS = "18989B1D-99B5-455B-841C-AB7C74E4DDFC"

#: ``XDG_VIDEOS_DIR="$HOME/Video's"``
_XDG_LINE = re.compile(r'^XDG_VIDEOS_DIR="(.+)"$', re.MULTILINE)


def find() -> Path | None:
    """The folder, or None when the system does not know one that exists."""
    if os.environ.get(paths.ENV_HOME):
        return None  # tests and trials stay out of the folders of the user
    try:
        if sys.platform == "win32":
            folder = _from_windows()
        elif sys.platform == "darwin":
            # Shown as "Films" or "Movies" in the Finder, but this is its name on the disk.
            folder = Path.home() / "Movies"
        else:
            folder = _from_xdg()
        return folder if folder.is_absolute() and folder.is_dir() else None
    except OSError as exc:
        log.warning("The folder for videos was not found (errno %s).", exc.errno)
        return None


def _from_windows() -> Path:
    if sys.platform != "win32":
        raise OSError("Only on Windows.")
    folder_id = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(_VIDEOS).bytes_le)
    found = ctypes.c_void_p()
    get_path = ctypes.WinDLL("shell32").SHGetKnownFolderPath
    get_path.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
    get_path.restype = ctypes.c_long
    free = ctypes.WinDLL("ole32").CoTaskMemFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = None
    try:
        if get_path(ctypes.byref(folder_id), 0, None, ctypes.byref(found)) != 0 or not found.value:
            raise OSError("Windows does not know the folder.")
        return Path(ctypes.wstring_at(found.value))
    finally:
        free(found)


def _from_xdg() -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "user-dirs.dirs"
    if config.is_file() and (line := _XDG_LINE.search(config.read_text("utf-8", "replace"))):
        return Path(line[1].replace("$HOME", str(Path.home())))
    return Path.home() / "Videos"
