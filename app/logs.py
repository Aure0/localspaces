import asyncio
import logging
import threading
import time
from collections import deque


class LogBus:
    def __init__(self, maxlen: int = 2000):
        self.maxlen = maxlen
        self.buffers: dict[str, deque] = {}
        self.subscribers: set[asyncio.Queue] = set()
        self.loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def publish(self, source: str, level: str, message: str) -> dict:
        rec = {
            "ts": time.time(),
            "source": source,
            "level": level,
            "message": str(message).rstrip("\n"),
        }
        with self._lock:
            self.buffers.setdefault(source, deque(maxlen=self.maxlen)).append(rec)
            subs = list(self.subscribers)
        for q in subs:
            delivered = False
            if self.loop is not None:
                try:
                    self.loop.call_soon_threadsafe(q.put_nowait, rec)
                    delivered = True
                except RuntimeError:
                    delivered = False
            if not delivered:
                try:
                    q.put_nowait(rec)
                except asyncio.QueueFull:
                    pass
        return rec

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=10000)
        with self._lock:
            self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            self.subscribers.discard(q)

    def history(self, source: str = "all", limit: int = 500) -> list[dict]:
        if limit is not None and limit <= 0:
            return []
        if source.startswith("project:"):
            pid = source.split(":", 1)[1]
            keys = [source, f"install:{pid}", f"update:{pid}"]
            out: list[dict] = []
            for k in keys:
                out.extend(self.buffers.get(k, []))
            out.sort(key=lambda r: r["ts"])
            return out[-limit:]
        if source != "all":
            return list(self.buffers.get(source, []))[-limit:]
        out = []
        for buf in self.buffers.values():
            out.extend(buf)
        out.sort(key=lambda r: r["ts"])
        return out[-limit:]


class BusLogHandler(logging.Handler):
    def __init__(self, bus: LogBus, source: str = "app"):
        super().__init__()
        self.bus = bus
        self.source = source

    def emit(self, record: logging.LogRecord) -> None:
        level = record.levelname.lower()
        if level == "warning":
            level = "warn"
        self.bus.publish(self.source, level, record.getMessage())
