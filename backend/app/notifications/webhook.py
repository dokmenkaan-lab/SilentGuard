"""Optional user-configured push webhook dispatcher (e.g., ntfy.sh or Discord webhook)."""
from __future__ import annotations

from urllib.parse import urlparse
import httpx


def is_valid_webhook_url(url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


async def send_webhook_notification(webhook_url: str, title: str, message: str) -> dict:
    """Send a real HTTP POST to a user-configured HTTPS webhook (ntfy.sh / Discord / JSON)."""
    url = (webhook_url or "").strip()
    if not url:
        return {"configured": False, "status": "not_configured"}
    if not is_valid_webhook_url(url):
        return {"configured": True, "status": "rejected_non_https_url"}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if "discord.com/api/webhooks" in url or "discordapp.com/api/webhooks" in url:
                resp = await client.post(url, json={"content": f"**{title}**\n{message}"})
            elif "ntfy.sh/" in url:
                resp = await client.post(
                    url,
                    content=message.encode("utf-8"),
                    headers={"Title": title, "Priority": "high"},
                )
            else:
                resp = await client.post(url, json={"title": title, "message": message})
        return {
            "configured": True,
            "status": f"http_{resp.status_code}" if resp.status_code < 400 else f"failed_http_{resp.status_code}",
            "ok": resp.status_code < 400,
        }
    except Exception as exc:
        return {"configured": True, "status": f"error: {exc}", "ok": False}
