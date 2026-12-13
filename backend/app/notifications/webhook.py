"""Optional user-configured push webhook dispatcher with SSRF protection and bounded retries."""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlparse
import httpx


def _is_unsafe_ip(host: str) -> bool:
    if host.lower() in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
    except ValueError:
        try:
            resolved = socket.gethostbyname(host)
            ip = ipaddress.ip_address(resolved)
            return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
        except Exception:
            return False


def is_valid_webhook_url(url: str) -> bool:
    if not url or not url.strip():
        return True
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    if _is_unsafe_ip(parsed.hostname):
        return False
    return True


async def send_webhook_notification(
    webhook_url: str,
    title: str,
    message: str,
    max_attempts: int = 3,
) -> dict:
    """Send HTTP POST to a validated HTTPS webhook with bounded retries (no infinite loops)."""
    url = (webhook_url or "").strip()
    if not url:
        return {"configured": False, "status": "not_configured", "attempts": 0, "ok": False}
    if not is_valid_webhook_url(url):
        return {"configured": True, "status": "rejected_unsafe_or_non_https_url", "attempts": 0, "ok": False}

    last_err = ""
    for attempt in range(1, max_attempts + 1):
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

            if resp.status_code < 400:
                return {
                    "configured": True,
                    "status": "sent",
                    "http_status": resp.status_code,
                    "attempts": attempt,
                    "ok": True,
                }
            last_err = f"HTTP {resp.status_code}"
            if 400 <= resp.status_code < 500:
                return {
                    "configured": True,
                    "status": "failed",
                    "attempts": attempt,
                    "error": last_err,
                    "ok": False,
                }
        except Exception as exc:
            last_err = str(exc)

        if attempt < max_attempts:
            await asyncio.sleep(0.5 * attempt)

    return {
        "configured": True,
        "status": "failed",
        "attempts": max_attempts,
        "error": last_err,
        "ok": False,
    }
