"""End-to-end two-session Playwright acceptance tests + sanitized screenshots."""
import os
import subprocess
import sys
import time
from pathlib import Path
import httpx
import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = REPO_ROOT / "evidence" / "screenshots"


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    db_dir = tmp_path_factory.mktemp("e2e_db")
    env = os.environ.copy()
    env["SILENTGUARD_HOST"] = "127.0.0.1"
    env["SILENTGUARD_PORT"] = "8765"
    env["SILENTGUARD_DB_PATH"] = str(db_dir / "e2e.db")
    env["SILENTGUARD_RESPONSE_TIMEOUT_SEC"] = "15"
    env["SILENTGUARD_ALERT_COOLDOWN_SEC"] = "0"
    env["CACHE_DIR"] = str(REPO_ROOT.parent / "silentguard_cache")

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8765"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base_url = "http://127.0.0.1:8765"
    for _ in range(60):
        try:
            r = httpx.get(f"{base_url}/health", timeout=2.0)
            if r.status_code == 200:
                break
        except Exception:
            pass
        time.sleep(0.5)
    else:
        proc.kill()
        raise RuntimeError("Live server failed to start for E2E tests.")

    yield base_url
    proc.terminate()
    proc.wait(timeout=10)


def test_two_session_closed_loop_and_accessibility(live_server):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # Independent Session 1: User
        ctx_user = browser.new_context(viewport={"width": 1280, "height": 800})
        page_user = ctx_user.new_page()
        console_logs = []
        page_user.on("console", lambda m: console_logs.append(f"{m.type}: {m.text}"))
        page_user.on("pageerror", lambda e: console_logs.append(f"PAGEERROR: {e}"))
        page_user.goto(live_server, wait_until="networkidle")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "landing_desktop.png"))

        # Connect User session
        page_user.click('[data-demo-role="user"]')
        page_user.wait_for_function("document.querySelector('#session-status-text').textContent.includes('user')")

        # Independent Session 2: Caregiver
        ctx_cg = browser.new_context(viewport={"width": 1280, "height": 800})
        page_cg = ctx_cg.new_page()
        page_cg.goto(live_server, wait_until="networkidle")
        page_cg.click('[data-demo-role="caregiver"]')
        page_cg.wait_for_function("document.querySelector('#session-status-text').textContent.includes('caregiver')")
        page_cg.click('[data-view="family"]')

        # User goes to User Console and triggers verified genuine fire bell
        page_user.click('[data-view="user"]')
        page_user.click('#view-user [data-clip="demo_fire_bell_cc0.wav"]')
        try:
            page_user.wait_for_function("document.querySelector('#user-state-badge').textContent.includes('AWAITING RESPONSE')", timeout=20000)
        except Exception:
            print("DEBUG BADGE:", page_user.text_content("#user-state-badge"))
            print("DEBUG FEEDBACK:", page_user.text_content("#user-trigger-feedback"))
            print("DEBUG CONSOLE:", console_logs)
            raise

        # User clicks Request Help Now -> Caregiver receives live update via WebSocket
        page_user.click("#btn-help")
        page_user.wait_for_function("document.querySelector('#user-state-badge').textContent.includes('SUPPORTER NOTIFIED')")
        page_cg.wait_for_selector(".btn-caregiver-receipt:not([disabled])")
        page_cg.screenshot(path=str(SCREENSHOT_DIR / "caregiver_dashboard.png"))

        # Caregiver confirms receipt
        page_cg.click(".btn-caregiver-receipt")
        page_user.wait_for_function("document.querySelector('#user-state-badge').textContent.includes('SUPPORTER RECEIPT CONFIRMED')")

        # User explicitly reports safe
        page_user.click("#btn-safe")
        page_user.wait_for_function("document.querySelector('#user-state-badge').textContent.includes('USER REPORTED SAFE')")

        # Audio Lab check
        page_user.click('[data-view="audio-lab"]')
        page_user.click("#btn-analyze-demo-lab")
        page_user.wait_for_function("document.querySelector('#audio-lab-results').textContent.includes('YAMNet Baseline')")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "audio_lab.png"))

        # Wearable Lab check
        page_user.click('[data-view="wearable-lab"]')
        page_user.wait_for_function("document.querySelector('#wesad-prediction-box').textContent.includes('wesad_rf_19feat_v1')")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "wearable_lab.png"))

        # Research view check
        page_user.click('[data-view="research"]')
        page_user.wait_for_function("document.querySelector('#research-content').textContent.includes('LOSO')")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "research_metrics.png"))

        # Family Share view -> send all data -> Caregiver confirms receipt
        page_user.click('[data-view="family"]')
        page_user.fill("#family-note-input", "Room 204, moving to exit")
        page_user.click("#btn-send-family-packet")
        page_user.wait_for_function("document.querySelector('#family-send-feedback').textContent.includes('pkt_')")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "family_share.png"))

        page_cg.wait_for_selector(".btn-packet-receipt:not([disabled])")
        page_cg.click(".btn-packet-receipt")
        page_user.wait_for_function("document.querySelector('#family-sent-list').textContent.includes('receipt_confirmed')")

        # Center <-> Family live hearing feed (strictly opt-in!) & two-way message check
        page_user.click('[data-view="center"]')
        # Opt-in is off by default: verify no hearing log shared yet
        assert "Waiting for audio analysis" in page_user.text_content("#center-now-hearing")
        # User explicitly opts in to share sound labels with Family, then tests fire bell
        page_user.check("#center-share-hearing")
        page_user.click('#view-center [data-clip="demo_fire_bell_cc0.wav"]')
        page_user.wait_for_function("document.querySelector('#center-now-hearing').textContent.includes('building fire alarm')")
        page_user.screenshot(path=str(SCREENSHOT_DIR / "center_hub.png"))

        page_cg.click('[data-view="family"]')
        page_cg.wait_for_function("document.querySelector('#family-live-hearing').textContent.includes('building fire alarm')")
        page_cg.fill("#family-chat-input", "We see the fire bell, stay safe!")
        page_cg.click("#btn-family-send-msg")
        page_user.wait_for_function("document.querySelector('#center-messages-list').textContent.includes('stay safe')")

        # Accessibility & High Contrast checks
        assert page_user.locator("a.skip-link").count() == 1
        assert page_user.locator("main#main-content").count() == 1
        assert page_user.locator("[aria-live]").count() >= 4
        page_user.click("#btn-high-contrast")
        assert "high-contrast" in (page_user.get_attribute("body", "class") or "")
        assert page_user.get_attribute("#btn-high-contrast", "aria-pressed") == "true"

        # Offline resilience check
        ctx_user.set_offline(True)
        page_user.evaluate("window.dispatchEvent(new Event('offline'))")
        page_user.wait_for_function("!document.querySelector('#connectivity-banner').hidden")
        ctx_user.set_offline(False)
        page_user.evaluate("window.dispatchEvent(new Event('online'))")

        # Mobile viewport check (no horizontal overflow)
        page_user.set_viewport_size({"width": 390, "height": 844})
        page_user.click('[data-view="user"]')
        overflow = page_user.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        assert not overflow, "Mobile viewport has horizontal overflow!"
        page_user.screenshot(path=str(SCREENSHOT_DIR / "user_alert_mobile.png"))

        ctx_user.close()
        ctx_cg.close()
        browser.close()
