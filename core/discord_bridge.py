"""
core/discord_bridge.py — connects the external discord_action module to the
RENCORA core (the running Gemini live session in main.py).

Follows the same pattern as core/hologram_bridge.py and the
dashboard phone-relay connection (dashboard/server.py + main.py):

  Inbound   (discord_action -> RENCORA):
    POST /inbound  {"speaker": "...", "text": "...", "is_owner": bool}
    The text is — with a speaker prefix, so RENCORA knows WHO is
    speaking in the Discord call/chat — fed as a normal text turn into
    the running session (the same path as _on_text_command).
    The actual consent check (may this Discord user be transcribed/
    forwarded at all) happens BEFORE this call in the discord_action
    module itself (permissions/consent.py) — the core here trusts that
    and performs no consent logic of its own.

  Outbound  (RENCORA -> discord_action):
    WS /events
      - Text frames: {"type": "assistant_text", "text": "..."} on every
        completed response turn (see main.py _receive_audio).
      - Binary frames: raw TTS audio chunks (24kHz, mono, 16-bit PCM), the
        same ones that also go to the local speakers. discord_action
        resamples these to 48kHz/stereo and plays them live into the
        voice channel.

Runs only on 127.0.0.1 (no remote access) on its own port, separate
from the dashboard, so the Discord module can be connected independently
of the dashboard's SSL/tunnel configuration. It is optional — if
discord_action is not running, this module has no visible effect.
"""
import asyncio
import json

_DEPS_OK = False
try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
    from fastapi.responses import JSONResponse
    import uvicorn
    _DEPS_OK = True
except ImportError:
    pass

DISCORD_BRIDGE_PORT = 8765


class DiscordBridge:
    def __init__(self, basi):
        """basi: die laufende BasiLive-Instanz aus main.py (fuer Session-Zugriff)."""
        self.basi = basi
        self._ws_clients: set = set()

        if not _DEPS_OK:
            self._app = None
            return

        app = FastAPI()

        @app.get("/health")
        async def health():
            return JSONResponse({"status": "ok", "session_active": self.basi.session is not None})

        @app.post("/inbound")
        async def inbound(request: Request):
            try:
                payload = await request.json()
            except Exception:
                return JSONResponse({"error": "invalid json"}, status_code=400)

            speaker  = str(payload.get("speaker", "Unbekannt"))[:80]
            text     = str(payload.get("text", "")).strip()
            is_owner = bool(payload.get("is_owner", False))

            if not text:
                return JSONResponse({"error": "empty text"}, status_code=400)
            if not self.basi.session:
                return JSONResponse({"error": "RENCORA session not active"}, status_code=503)

            tag = "Owner" if is_owner else "Gast"
            attributed = f"[Discord-Call – {speaker} ({tag})]: {text}"
            self.basi._on_text_command(attributed)
            return JSONResponse({"status": "queued"})

        @app.websocket("/events")
        async def events(ws: WebSocket):
            await ws.accept()
            self._ws_clients.add(ws)
            try:
                while True:


                    await ws.receive_text()
            except WebSocketDisconnect:
                pass
            except Exception:
                pass
            finally:
                self._ws_clients.discard(ws)

        self._app = app
        self._server: "uvicorn.Server | None" = None

    async def broadcast_text(self, text: str) -> None:
        if not self._ws_clients:
            return
        payload = json.dumps({"type": "assistant_text", "text": text})
        dead = []
        for ws in list(self._ws_clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._ws_clients.discard(ws)

    async def broadcast_audio(self, pcm_bytes: bytes) -> None:
        if not self._ws_clients:
            return
        dead = []
        for ws in list(self._ws_clients):
            try:
                await ws.send_bytes(pcm_bytes)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._ws_clients.discard(ws)

    async def serve(self) -> None:
        if not _DEPS_OK or self._app is None:
            print("[DiscordBridge] Disabled: fastapi/uvicorn not installed.")
            return
        config = uvicorn.Config(
            self._app, host="127.0.0.1", port=DISCORD_BRIDGE_PORT,
            log_level="warning", loop="asyncio",
        )
        self._server = uvicorn.Server(config)
        print(f"[DiscordBridge] listening on 127.0.0.1:{DISCORD_BRIDGE_PORT}")
        await self._server.serve()
