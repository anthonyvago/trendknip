"""Threads for work that takes seconds to minutes.

``asyncio.to_thread`` shares a handful of threads between everything the server does.
A few large copies there would keep every other request waiting, down to a simple read
of the database.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

#: Copying files. More at the same time does not make a disk faster.
imports = ThreadPoolExecutor(max_workers=2, thread_name_prefix="import")

#: Automatic framing. It does one clip at a time, and the last one asked for goes first.
framing = ThreadPoolExecutor(max_workers=8, thread_name_prefix="framing")

#: Keeping recordings of the user's voice, one at a time: the speech model takes memory.
voices = ThreadPoolExecutor(max_workers=1, thread_name_prefix="voice")


async def run_in[**P, T](
    pool: ThreadPoolExecutor, work: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    return await asyncio.get_running_loop().run_in_executor(pool, partial(work, *args, **kwargs))
