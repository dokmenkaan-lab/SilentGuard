"""FastAPI application entrypoint for SilentGuard."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import build_api_router
from backend.app.audio.classifier import AudioAnalyzer
from backend.app.biometrics.predictor import BiometricPredictor
from backend.app.core.config import Settings, get_settings
from backend.app.decision.state_machine import EventEngine
from backend.app.notifications.webhook import send_webhook_notification
from backend.app.notifications.ws_hub import WebSocketHub
from backend.app.storage.db import Database
from backend.app.wearable.replay_adapter import WesadReplayAdapter


@dataclass
class AppContext:
    settings: Settings
    db: Database
    audio_analyzer: AudioAnalyzer
    biometric_predictor: BiometricPredictor
    wearable_adapter: WesadReplayAdapter
    event_engine: EventEngine
    ws_hub: WebSocketHub


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    db = Database(cfg.db_path)
    audio_analyzer = AudioAnalyzer(
        model_path=cfg.models_dir / "audio_classifier.joblib",
        meta_path=cfg.models_dir / "audio_classifier_meta.json",
        cache_dir=str(cfg.cache_dir / "tfhub"),
        fire_threshold=cfg.fire_threshold,
        uncertain_threshold=cfg.uncertain_threshold,
    )
    biometric_predictor = BiometricPredictor(
        model_path=cfg.models_dir / "wesad_rf.joblib",
        meta_path=cfg.models_dir / "wesad_rf_meta.json",
    )
    wearable_adapter = WesadReplayAdapter(
        replay_path=cfg.demo_data_dir / "wesad_replay.json",
        predictor=biometric_predictor,
    )
    event_engine = EventEngine(
        db=db,
        default_timeout_sec=cfg.response_timeout_sec,
        cooldown_sec=cfg.alert_cooldown_sec,
    )
    ws_hub = WebSocketHub()
    ctx = AppContext(
        settings=cfg,
        db=db,
        audio_analyzer=audio_analyzer,
        biometric_predictor=biometric_predictor,
        wearable_adapter=wearable_adapter,
        event_engine=event_engine,
        ws_hub=ws_hub,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Warm up YAMNet once at startup so first /api/audio/analyze request is fast
        try:
            await asyncio.to_thread(ctx.audio_analyzer.yamnet.load)
        except Exception:
            pass
        stop_flag = asyncio.Event()

        async def _timeout_watcher():
            while not stop_flag.is_set():
                try:
                    escalated = ctx.event_engine.check_overdue_events()
                    if escalated:
                        prefs = ctx.db.get_preferences()
                        wh_url = prefs.get("family_webhook_url", "")
                        for ev in escalated:
                            await ctx.ws_hub.broadcast({"type": "supporter_notified", "event": ev})
                            if wh_url:
                                await send_webhook_notification(
                                    wh_url,
                                    title="SilentGuard Timeout Escalation",
                                    message=f"Event {ev['id']} ({ev['audio_class']}): No user response before timeout; supporter notified.",
                                )
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(stop_flag.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    pass

        task = asyncio.create_task(_timeout_watcher())
        try:
            yield
        finally:
            stop_flag.set()
            task.cancel()

    app = FastAPI(
        title="SilentGuard API",
        description="Inclusive closed-loop emergency notification & response prototype (Team TwinCoreCrew).",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "http://127.0.0.1:5500",
            "http://localhost:5500",
            "http://127.0.0.1:3000",
            "http://localhost:3000",
            "https://dokmenkaan-lab.github.io",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.sg = ctx
    app.include_router(build_api_router(ctx))

    if cfg.frontend_dir.exists():
        app.mount("/", StaticFiles(directory=str(cfg.frontend_dir), html=True), name="frontend")

    return app


app = create_app()
