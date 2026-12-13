"""FastAPI routes for SilentGuard API and WebSocket."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.app.audio.preprocessing import AudioValidationError
from backend.app.decision.state_machine import InvalidTransitionError
from backend.app.notifications.webhook import is_valid_webhook_url, send_webhook_notification
from backend.app.security.auth import get_current_role, rate_limit, require_roles, resolve_role

router = APIRouter()


class PreferencesUpdate(BaseModel):
    visual_alert: bool | None = None
    vibration_alert: bool | None = None
    audio_chime: bool | None = None
    large_text: bool | None = None
    reduced_motion: bool | None = None
    response_timeout_sec: int | None = Field(default=None, ge=5, le=300)
    supporter_name: str | None = Field(default=None, max_length=100)
    support_plan: str | None = Field(default=None, max_length=500)
    gps_consent: bool | None = None
    family_webhook_url: str | None = Field(default=None, max_length=300)


class LocationPayload(BaseModel):
    source: str = "unavailable"
    lat: float | None = None
    lon: float | None = None
    accuracy_m: float | None = None
    timestamp: str | None = None


class DemoAudioRequest(BaseModel):
    clip_name: str
    trigger_workflow: bool = True
    share_with_family: bool = False
    auto_notify_family: bool = False
    location: LocationPayload | None = None


class CenterMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=400)


class FamilyPacketRequest(BaseModel):
    recipient_label: str = Field(default="Family / Trusted Supporter", max_length=120)
    note: str = Field(default="", max_length=500)
    include_event: bool = True
    include_location: bool = True
    include_biometrics: bool = True
    include_support_plan: bool = True
    location: LocationPayload | None = None
    wearable_snapshot: dict | None = None
    latest_audio_analysis: dict | None = None


def get_app_state(request):
    return request.app.state.sg


@router.get("/health")
async def health(ws_hub=None):
    # Note: actual implementation injected via app.state in main.py; see /api/health below
    return {"status": "ok"}


def build_api_router(app_ctx) -> APIRouter:
    api = APIRouter()

    async def _dispatch_supporter_notifications(event: dict, title: str, message: str) -> dict:
        prefs = app_ctx.db.get_preferences()
        supporter_name = prefs.get("supporter_name", "Trusted Supporter")
        ws_online = app_ctx.ws_hub.connection_counts().get("caregiver", 0) > 0

        ws_notif_id = f"ntf_{uuid.uuid4().hex[:10]}"
        app_ctx.db.create_notification(ws_notif_id, event["id"], "in_app_ws", supporter_name, status="queued")
        await app_ctx.ws_hub.broadcast({"type": "supporter_notified", "event": event})
        app_ctx.db.update_notification_status(
            ws_notif_id,
            status="delivered" if ws_online else "failed",
            attempts=1,
            last_error="" if ws_online else "No caregiver WebSocket session connected",
        )

        wh_url = prefs.get("family_webhook_url", "")
        wh_res = {"configured": False, "status": "not_configured"}
        if wh_url:
            wh_notif_id = f"ntf_{uuid.uuid4().hex[:10]}"
            app_ctx.db.create_notification(wh_notif_id, event["id"], "webhook", wh_url[:80], status="queued")
            wh_res = await send_webhook_notification(wh_url, title=title, message=message)
            app_ctx.db.update_notification_status(
                wh_notif_id,
                status="sent" if wh_res.get("ok") else "failed",
                attempts=wh_res.get("attempts", 1),
                last_error=wh_res.get("error", ""),
            )
        return {"ws_delivered": ws_online, "webhook": wh_res}
    @api.get("/health")
    async def health_check():
        return {
            "status": "ok",
            "service": "SilentGuard",
            "prototype_disclaimer": "Research & hackathon prototype only; not a certified life-safety or medical device.",
            "audio": app_ctx.audio_analyzer.health_status(),
            "biometrics": app_ctx.biometric_predictor.health_status(),
            "websocket_connections": app_ctx.ws_hub.connection_counts(),
            "active_events_count": len(app_ctx.db.get_active_events()),
        }

    @api.get("/api/auth/session")
    async def check_session(
        _rl: None = Depends(rate_limit("auth_session", max_calls=120, window_sec=60.0)),
        role: str = Depends(get_current_role),
    ):
        return {"authenticated": True, "role": role}

    @api.get("/api/demo/clips")
    async def list_demo_clips(role: str = Depends(require_roles("user", "research", "caregiver"))):
        audio_dir = app_ctx.settings.demo_data_dir / "audio"
        clips = sorted(p.name for p in audio_dir.glob("*.wav")) if audio_dir.exists() else []
        return {"clips": clips}

    @api.get("/api/demo/audio/{clip_name}")
    async def get_demo_audio_file(clip_name: str):
        safe_name = Path(clip_name).name
        if safe_name != clip_name or not safe_name.endswith(".wav"):
            raise HTTPException(status_code=400, detail="Invalid demo clip name.")
        clip_path = app_ctx.settings.demo_data_dir / "audio" / safe_name
        if not clip_path.exists():
            raise HTTPException(status_code=404, detail=f"Demo clip '{safe_name}' not found.")
        return FileResponse(str(clip_path), media_type="audio/wav", filename=safe_name)

    @api.post("/api/audio/analyze")
    async def analyze_audio_upload(
        file: UploadFile = File(...),
        trigger_workflow: bool = Form(default=True),
        share_with_family: bool = Form(default=False),
        auto_notify_family: bool = Form(default=False),
        source_mode: str = Form(default="upload_or_mic"),
        location_json: str | None = Form(default=None),
        role: str = Depends(require_roles("user", "research")),
    ):
        # Prevent path traversal by never using filename on disk
        raw = await file.read()
        try:
            analysis = app_ctx.audio_analyzer.analyze_bytes(raw)
        except AudioValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Audio inference failed (check YAMNet cache / network): {exc}",
            ) from exc

        loc = None
        if location_json:
            try:
                loc = LocationPayload.model_validate_json(location_json).model_dump()
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid location_json: {exc}") from exc

        if share_with_family:
            hearing = app_ctx.db.insert_hearing_log(
                source_mode=source_mode[:40],
                final_class=analysis["decision"]["final_class"],
                status=analysis["decision"]["status"],
                top_sounds=analysis["baseline"]["top_yamnet_classes"][:3],
                rms=analysis["audio_meta"]["rms"],
                should_trigger_alert=analysis["decision"]["should_trigger_alert"],
            )
            await app_ctx.ws_hub.broadcast({
                "type": "hearing_update",
                "hearing": hearing,
                "ws_counts": app_ctx.ws_hub.connection_counts(),
            })

        event = None
        deduplicated = False
        family_notified = False
        if trigger_workflow and analysis["decision"]["should_trigger_alert"]:
            event, deduplicated = app_ctx.event_engine.create_or_dedup_event(
                analysis, actor_role=role, location=loc
            )
            await app_ctx.ws_hub.broadcast({"type": "event_created" if not deduplicated else "event_updated", "event": event})

            if auto_notify_family and not deduplicated:
                family_notified = True
                await app_ctx.ws_hub.broadcast({"type": "supporter_notified", "event": event})
                prefs = app_ctx.db.get_preferences()
                pkt_id = f"pkt_{uuid.uuid4().hex[:10]}"
                pkt_rec = app_ctx.db.insert_family_packet(
                    packet_id=pkt_id,
                    sender_role=role,
                    recipient_label=prefs.get("supporter_name", "Family / Trusted Supporter"),
                    note=f"AUTO-ALERT: Continuous listener detected {analysis['decision']['final_class']}.",
                    packet_data={"latest_event": event, "location": loc or {"source": "unavailable"}},
                    delivery_channel="in_app_websocket_and_sqlite",
                    delivery_status="delivered_in_app_ws" if app_ctx.ws_hub.connection_counts().get("caregiver", 0) > 0 else "stored_awaiting_supporter_connection",
                )
                await app_ctx.ws_hub.broadcast({"type": "family_packet_sent", "packet": pkt_rec})
                if prefs.get("family_webhook_url"):
                    loc_str = (
                        f" | Location: {loc['lat']:.5f},{loc['lon']:.5f} (https://maps.google.com/?q={loc['lat']},{loc['lon']})"
                        if loc and loc.get("source") == "browser_gps" and loc.get("lat") is not None
                        else " | Location: unavailable"
                    )
                    await send_webhook_notification(
                        prefs["family_webhook_url"],
                        title="SilentGuard Emergency Detected",
                        message=f"Continuous monitor detected {analysis['decision']['final_class']} (Event {event['id']}){loc_str}",
                    )

        return {"analysis": analysis, "event": event, "deduplicated": deduplicated, "family_notified": family_notified}

    @api.post("/api/audio/analyze-demo")
    async def analyze_demo_clip(
        req: DemoAudioRequest,
        role: str = Depends(require_roles("user", "research")),
    ):
        safe_name = Path(req.clip_name).name
        if safe_name != req.clip_name or not safe_name.endswith(".wav"):
            raise HTTPException(status_code=400, detail="Invalid demo clip name.")
        clip_path = app_ctx.settings.demo_data_dir / "audio" / safe_name
        if not clip_path.exists():
            raise HTTPException(status_code=404, detail=f"Demo clip '{safe_name}' not found.")

        try:
            analysis = app_ctx.audio_analyzer.analyze_bytes(clip_path.read_bytes())
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Audio inference failed (check YAMNet cache / network): {exc}",
            ) from exc

        if req.share_with_family:
            hearing = app_ctx.db.insert_hearing_log(
                source_mode=f"demo:{safe_name}",
                final_class=analysis["decision"]["final_class"],
                status=analysis["decision"]["status"],
                top_sounds=analysis["baseline"]["top_yamnet_classes"][:3],
                rms=analysis["audio_meta"]["rms"],
                should_trigger_alert=analysis["decision"]["should_trigger_alert"],
            )
            await app_ctx.ws_hub.broadcast({
                "type": "hearing_update",
                "hearing": hearing,
                "ws_counts": app_ctx.ws_hub.connection_counts(),
            })

        event = None
        deduplicated = False
        if req.trigger_workflow and analysis["decision"]["should_trigger_alert"]:
            loc = req.location.model_dump() if req.location else None
            event, deduplicated = app_ctx.event_engine.create_or_dedup_event(
                analysis, actor_role=role, location=loc
            )
            await app_ctx.ws_hub.broadcast({"type": "event_created" if not deduplicated else "event_updated", "event": event})

        return {"clip_name": safe_name, "analysis": analysis, "event": event, "deduplicated": deduplicated}

    @api.get("/api/events")
    async def list_events(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {"events": app_ctx.db.list_events()}

    @api.delete("/api/events")
    async def clear_events(role: str = Depends(require_roles("user", "research"))):
        deleted = app_ctx.db.clear_events()
        await app_ctx.ws_hub.broadcast({"type": "events_cleared"})
        return {"deleted_count": deleted}

    @api.get("/api/events/{event_id}")
    async def get_event(event_id: str, role: str = Depends(require_roles("user", "caregiver", "research"))):
        ev = app_ctx.db.get_event(event_id)
        if not ev:
            raise HTTPException(status_code=404, detail="Event not found.")
        return {"event": ev}

    @api.post("/api/events/{event_id}/ack")
    async def acknowledge_event(event_id: str, role: str = Depends(require_roles("user", "research"))):
        try:
            ev = app_ctx.event_engine.acknowledge(event_id, actor_role=role)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        await app_ctx.ws_hub.broadcast({"type": "event_updated", "event": ev})
        return {"event": ev}

    @api.post("/api/events/{event_id}/help")
    async def request_help(event_id: str, role: str = Depends(require_roles("user", "research"))):
        try:
            ev = app_ctx.event_engine.request_help(event_id, actor_role=role)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        dispatch = await _dispatch_supporter_notifications(
            ev,
            title="SilentGuard Help Requested",
            message=f"Event {ev['id']} ({ev['audio_class']}): User requested help.",
        )
        return {"event": ev, "webhook": dispatch["webhook"], "delivery": dispatch}

    @api.post("/api/events/{event_id}/caregiver-receipt")
    async def caregiver_receipt(
        event_id: str,
        supporter_name: str = Query(default="Trusted Supporter", max_length=100),
        role: str = Depends(require_roles("caregiver")),
    ):
        try:
            ev = app_ctx.event_engine.confirm_supporter_receipt(event_id, actor_role=role, supporter_name=supporter_name)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        await app_ctx.ws_hub.broadcast({"type": "event_updated", "event": ev})
        return {"event": ev}

    @api.get("/api/notifications")
    async def list_notifications(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {"notifications": app_ctx.db.list_notifications()}

    @api.post("/api/events/{event_id}/safe")
    async def report_safe(event_id: str, role: str = Depends(require_roles("user", "research"))):
        try:
            ev = app_ctx.event_engine.report_safe(event_id, actor_role=role)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        await app_ctx.ws_hub.broadcast({"type": "event_updated", "event": ev})
        return {"event": ev}

    @api.post("/api/events/{event_id}/resolve")
    async def resolve_event(event_id: str, role: str = Depends(require_roles("user", "caregiver", "research"))):
        try:
            ev = app_ctx.event_engine.resolve_event(event_id, actor_role=role)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        await app_ctx.ws_hub.broadcast({"type": "event_updated", "event": ev})
        return {"event": ev}

    @api.get("/api/preferences")
    async def get_preferences(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {"preferences": app_ctx.db.get_preferences()}

    @api.put("/api/preferences")
    async def update_preferences(
        body: PreferencesUpdate,
        role: str = Depends(require_roles("user", "research")),
    ):
        updates = body.model_dump(exclude_none=True)
        if "family_webhook_url" in updates and not is_valid_webhook_url(updates["family_webhook_url"]):
            raise HTTPException(status_code=400, detail="Webhook URL must start with https:// (or be blank).")
        prefs = app_ctx.db.update_preferences(updates)
        await app_ctx.ws_hub.broadcast({"type": "preferences_updated", "preferences": prefs})
        return {"preferences": prefs}

    @api.get("/api/wearable/subjects")
    async def wearable_subjects(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {"subjects": app_ctx.wearable_adapter.list_subjects()}

    @api.get("/api/wearable/replay/{subject_id}/{window_idx}")
    async def wearable_replay(
        subject_id: str,
        window_idx: int,
        role: str = Depends(require_roles("user", "caregiver", "research")),
    ):
        try:
            return app_ctx.wearable_adapter.get_window(subject_id, window_idx)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @api.get("/api/research/metrics")
    async def research_metrics(role: str = Depends(require_roles("user", "caregiver", "research"))):
        ev_dir = app_ctx.settings.evidence_dir
        audio_eval = {}
        wesad_eval = {}
        if (ev_dir / "audio_evaluation.json").exists():
            audio_eval = json.loads((ev_dir / "audio_evaluation.json").read_text(encoding="utf-8"))
        if (ev_dir / "wesad_evaluation.json").exists():
            wesad_eval = json.loads((ev_dir / "wesad_evaluation.json").read_text(encoding="utf-8"))
        return {"audio_evaluation": audio_eval, "wesad_evaluation": wesad_eval}

    @api.post("/api/family/send-packet")
    async def send_family_packet(
        req: FamilyPacketRequest,
        role: str = Depends(require_roles("user", "research")),
    ):
        prefs = app_ctx.db.get_preferences()
        events = app_ctx.db.list_events(limit=5)
        latest_event = events[0] if events else None

        packet_data: dict = {
            "prototype_disclaimer": "SilentGuard prototype data packet; not a certified medical or emergency dispatch.",
            "sender_role": role,
            "recipient_label": req.recipient_label,
            "user_note": req.note,
        }
        if req.include_event:
            packet_data["latest_event"] = latest_event
            packet_data["latest_audio_analysis"] = req.latest_audio_analysis
        if req.include_location:
            packet_data["location"] = req.location.model_dump() if req.location else {"source": "unavailable"}
        if req.include_biometrics:
            packet_data["wearable_replay_context"] = req.wearable_snapshot or {
                "note": "No wearable replay window selected; WESAD context is optional and non-diagnostic."
            }
        if req.include_support_plan:
            packet_data["support_plan"] = {
                "supporter_name": prefs.get("supporter_name"),
                "plan": prefs.get("support_plan"),
                "response_timeout_sec": prefs.get("response_timeout_sec"),
            }

        ws_counts = app_ctx.ws_hub.connection_counts()
        caregiver_online = ws_counts.get("caregiver", 0) > 0
        delivery_status = "delivered_in_app_ws" if caregiver_online else "stored_awaiting_supporter_connection"
        packet_id = f"pkt_{uuid.uuid4().hex[:10]}"

        record = app_ctx.db.insert_family_packet(
            packet_id=packet_id,
            sender_role=role,
            recipient_label=req.recipient_label,
            note=req.note,
            packet_data=packet_data,
            delivery_channel="in_app_websocket_and_sqlite",
            delivery_status=delivery_status,
        )
        await app_ctx.ws_hub.broadcast({"type": "family_packet_sent", "packet": record})
        webhook_res = await send_webhook_notification(
            prefs.get("family_webhook_url", ""),
            title=f"SilentGuard Packet for {req.recipient_label}",
            message=req.note or f"New emergency data packet {packet_id} sent.",
        )
        return {"packet": record, "webhook": webhook_res}

    @api.get("/api/family/packets")
    async def list_family_packets(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {"packets": app_ctx.db.list_family_packets()}

    @api.post("/api/family/packets/{packet_id}/receipt")
    async def confirm_family_packet_receipt(
        packet_id: str,
        role: str = Depends(require_roles("caregiver")),
    ):
        updated = app_ctx.db.confirm_family_packet_receipt(packet_id, actor_role=role)
        if not updated:
            raise HTTPException(status_code=404, detail="Family packet not found.")
        await app_ctx.ws_hub.broadcast({"type": "family_packet_receipt", "packet": updated})
        return {"packet": updated}

    @api.get("/api/center/feed")
    async def get_center_feed(role: str = Depends(require_roles("user", "caregiver", "research"))):
        return {
            "ws_counts": app_ctx.ws_hub.connection_counts(),
            "hearing_logs": app_ctx.db.list_hearing_logs(limit=20),
            "center_messages": app_ctx.db.list_center_messages(limit=20),
        }

    @api.post("/api/family/message-center")
    async def post_center_message(
        req: CenterMessageRequest,
        role: str = Depends(require_roles("user", "caregiver", "research")),
    ):
        msg = app_ctx.db.insert_center_message(sender_role=role, message=req.message.strip())
        await app_ctx.ws_hub.broadcast({"type": "center_message", "message": msg})
        return {"message": msg}

    @api.delete("/api/center/hearing-logs")
    async def delete_hearing_logs(role: str = Depends(require_roles("user", "research"))):
        deleted = app_ctx.db.clear_hearing_logs()
        await app_ctx.ws_hub.broadcast({"type": "hearing_logs_cleared"})
        return {"deleted_count": deleted}

    @api.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket, token: str | None = Query(default=None)):
        role = resolve_role(token, app_ctx.settings)
        if role is None:
            await ws.close(code=1008, reason="Unauthorized")
            return
        await app_ctx.ws_hub.connect(ws, role)
        try:
            await ws.send_json({
                "type": "sync_state",
                "role": role,
                "active_events": app_ctx.db.get_active_events(),
                "recent_events": app_ctx.db.list_events(limit=15),
            })
            while True:
                msg = await ws.receive_text()
                if msg == "ping":
                    await ws.send_json({"type": "pong"})
        except WebSocketDisconnect:
            await app_ctx.ws_hub.disconnect(ws)
        except Exception:
            await app_ctx.ws_hub.disconnect(ws)

    return api
