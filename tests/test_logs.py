import asyncio

from app.logs import LogBus


def test_history_limit_zero_returns_empty():
    bus = LogBus()
    bus.publish("app", "info", "hello")
    assert bus.history("all", 0) == []
    assert bus.history("app", 0) == []


def test_history_project_merges_install_and_runtime():
    bus = LogBus()
    bus.publish("project:x", "info", "run")
    bus.publish("install:x", "info", "install")
    hist = bus.history("project:x")
    assert {r["message"] for r in hist} == {"install", "run"}
    assert all(r["source"].endswith(":x") for r in hist)


def test_history_project_includes_update_source():
    bus = LogBus()
    bus.publish("update:x", "info", "maj")
    bus.publish("project:x", "info", "run")
    assert {r["message"] for r in bus.history("project:x")} == {"maj", "run"}


def test_history_ring_maxlen():
    bus = LogBus(maxlen=5)
    for i in range(10):
        bus.publish("app", "info", f"line{i}")
    hist = bus.history("app", 100)
    assert len(hist) == 5
    assert hist[-1]["message"] == "line9"


def test_subscribe_receives_live_and_unsubscribe():
    async def go():
        bus = LogBus()
        q = bus.subscribe()
        bus.publish("app", "info", "live")
        rec = await asyncio.wait_for(q.get(), timeout=2)
        assert rec["message"] == "live"
        bus.unsubscribe(q)
        assert q not in bus.subscribers

    asyncio.run(go())
