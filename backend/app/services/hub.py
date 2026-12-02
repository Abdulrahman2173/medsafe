import uuid
from collections import defaultdict
from fastapi import WebSocket


class Hub:
    """In-process pub/sub per counter session. With multiple API workers, back this with Redis pub/sub
    (REDIS_URL) - see docs/architecture."""

    def __init__(self):
        self.rooms: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    async def join(self, sid, ws: WebSocket):
        self.rooms[sid].add(ws)

    def leave(self, sid, ws):
        self.rooms[sid].discard(ws)
        if not self.rooms[sid]:
            self.rooms.pop(sid, None)

    async def broadcast(self, sid, event: dict):
        for ws in list(self.rooms.get(sid, ())):
            try:
                await ws.send_json(event)
            except Exception:
                self.leave(sid, ws)


hub = Hub()
