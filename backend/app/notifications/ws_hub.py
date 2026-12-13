"""Authenticated WebSocket hub for real-time closed-loop event synchronization."""
from __future__ import annotations

import asyncio
from fastapi import WebSocket


class WebSocketHub:
    """Manages active WebSocket clients by role and broadcasts state updates."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, str] = {}
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, role: str) -> None:
        await ws.accept()
        async with self._lock:
            self._connections[ws] = role

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._connections.pop(ws, None)

    async def broadcast(self, message: dict) -> None:
        async with self._lock:
            clients = list(self._connections.keys())
        stale = []
        for ws in clients:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.pop(ws, None)

    def connection_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {"user": 0, "caregiver": 0, "research": 0}
        for role in self._connections.values():
            counts[role] = counts.get(role, 0) + 1
        return counts
