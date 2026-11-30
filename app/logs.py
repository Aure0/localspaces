import asyncio
import logging
import time
from collections import deque


class LogBus:
    def __init__(self, maxlen: int = 2000):
        self.maxlen = maxlen
        self.buffers: dict[str, deque] = {}
        self.subscribers: set[asyncio.Queue] = set()

    def publish(self, source: str, level: str, message: str) -> dict:
        rec = {
            "ts": time.time(),
            "source": source,
            "level": level,
            "message": str(message).rstrip("\n"),
        }
        self.buffers.setdefault(source, deque(maxlen=self.maxlen)).append(rec)
        for q in list(self.subscribers):
            try:
                q.put_nowait(rec)
            except asyncio.QueueFull:
                pass
        return rec

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=10000)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subscribers.discard(q)

    def history(self, source: str = "all", limit: int = 500) -> list[dict]:
        if limit is not None and limit <= 0:
            return []
        if source.startswith("project:"):
            keys = [source, "install:" + source.split(":", 1)[1]]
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
