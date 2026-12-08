"""Aliran SSE status karyawan AI untuk Kantor Virtual (3D dan papan)."""
from __future__ import annotations

import asyncio
import json
import queue
import time
from typing import Awaitable, Callable

from core.events import EventBus

MAX_STREAMS = 30


async def sse_stream(bus: EventBus, owner: bool, is_disconnected: Callable[[], Awaitable[bool]],
                     poll: float = 0.4, keepalive: float = 15.0):
    """Generator SSE. Tanpa thread per klien: polling antrean ringan."""
    q = bus.subscribe()
    try:
        yield f"data: {json.dumps(bus.snapshot(owner), ensure_ascii=False)}\n\n"
        last = time.time()
        while True:
            if await is_disconnected():
                break
            sent = False
            while True:
                try:
                    ev = q.get_nowait()
                except queue.Empty:
                    break
                yield f"data: {json.dumps(EventBus.view(ev, owner), ensure_ascii=False)}\n\n"
                sent = True
            if sent:
                last = time.time()
            elif time.time() - last > keepalive:
                yield ": keepalive\n\n"
                last = time.time()
            await asyncio.sleep(poll)
    finally:
        bus.unsubscribe(q)
