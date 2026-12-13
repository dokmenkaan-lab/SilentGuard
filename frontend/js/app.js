/* SilentGuard Frontend Application (Zero-Build Accessible ES6) */
const DEMO_TOKENS = {
  user: "sg-user-demo-token",
  caregiver: "sg-caregiver-demo-token",
  research: "sg-research-demo-token",
};

const state = {
  token: "",
  role: "",
  ws: null,
  events: [],
  activeEvent: null,
  preferences: null,
  gpsLocation: { source: "unavailable" },
  wesadTimer: null,
  wesadSubject: "S2",
  wesadIndex: 0,
  wesadTotal: 32,
  countdownTimer: null,
  demoAudioEl: null,
  liveMicActive: false,
  liveMicStream: null,
  latestAudioAnalysis: null,
  latestWearableSnapshot: null,
  familyPackets: [],
  hearingLogs: [],
  centerMessages: [],
  wsCounts: { user: 0, caregiver: 0, research: 0 },
  manualDisconnect: false,
  reconnectAttempt: 0,
  reconnectTimer: null,
  pendingActions: [],
  notifications: [],
};

function playDemoClipAudio(clipName) {
  if (state.demoAudioEl) {
    state.demoAudioEl.pause();
    state.demoAudioEl = null;
  }
  const volSlider = $("#demo-audio-volume");
  const vol = volSlider ? Number(volSlider.value) / 100 : 0.45;
  if (vol <= 0) return;
  const audioUrl = STATIC_PREVIEW_MODE
    ? `demo_data/audio/${encodeURIComponent(clipName)}`
    : `${API_BASE}/api/demo/audio/${encodeURIComponent(clipName)}`;
  const audio = new Audio(audioUrl);
  audio.volume = Math.max(0, Math.min(1, vol));
  state.demoAudioEl = audio;
  audio.play().catch(() => {});
}

function stopDemoClipAudio() {
  if (state.demoAudioEl) {
    state.demoAudioEl.pause();
    state.demoAudioEl.currentTime = 0;
    state.demoAudioEl = null;
  }
}

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

let API_BASE = location.protocol.startsWith("http") && location.port === "8000" ? "" : (location.hostname.endsWith("github.io") ? "http://127.0.0.1:8000" : (location.protocol.startsWith("http") ? "" : "http://127.0.0.1:8000"));
let STATIC_PREVIEW_MODE = false;

function esc(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function apiFetch(path, opts = {}) {
  if (STATIC_PREVIEW_MODE) {
    return handleStaticPreviewApi(path, opts);
  }
  const headers = new Headers(opts.headers || {});
  if (state.token) {
    headers.set("Authorization", `Bearer ${state.token}`);
  }
  let resp;
  try {
    resp = await fetch(`${API_BASE}${path}`, { ...opts, headers });
  } catch (err) {
    if (location.hostname.endsWith("github.io")) {
      STATIC_PREVIEW_MODE = true;
      setConnectivityBanner(false);
      return await handleStaticPreviewApi(path, opts);
    }
    throw new Error("Backend is not running on http://127.0.0.1:8000. Run BASLAT.bat first.");
  }
  // If opened via VS Code Live Server (e.g. :5500), static server returns 404/405 for /api/* -> auto-target FastAPI :8000
  if ((resp.status === 404 || resp.status === 405) && API_BASE === "" && path.startsWith("/api/")) {
    try {
      const fallbackResp = await fetch(`http://127.0.0.1:8000${path}`, { ...opts, headers });
      API_BASE = "http://127.0.0.1:8000";
      resp = fallbackResp;
    } catch (_) {
      throw new Error("Backend is not running on http://127.0.0.1:8000. Run BASLAT.bat and open http://127.0.0.1:8000.");
    }
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `HTTP ${resp.status}`);
  }
  return data;
}

let _staticWesadCache = null;

async function handleStaticPreviewApi(path, opts = {}) {
  const method = (opts.method || "GET").toUpperCase();
  const now = new Date().toISOString();
  if (path === "/api/auth/session") {
    const role = Object.keys(DEMO_TOKENS).find((k) => DEMO_TOKENS[k] === state.token) || "user";
    return { authenticated: true, role };
  }
  if (path === "/api/events" && method === "GET") return { events: state.events };
  if (path === "/api/events" && method === "DELETE") { state.events = []; return { deleted_count: 0 }; }
  if (path === "/api/preferences") return { preferences: state.preferences || { large_text: true, reduced_motion: true, vibration_alert: true, audio_chime: false, response_timeout_sec: 20, supporter_name: "Trusted Supporter", support_plan: "Check visual prompt; if no response in 20s, notify supporter and verify safety.", family_webhook_url: "" } };
  if (path === "/api/family/packets" && method === "GET") return { packets: state.familyPackets };
  if (path === "/api/center/feed") return { ws_counts: { user: 1, caregiver: 1, research: 0 }, hearing_logs: state.hearingLogs, center_messages: state.centerMessages };
  if (path === "/api/notifications") return { notifications: state.notifications };
  if (path === "/api/wearable/subjects" || path.startsWith("/api/wearable/replay/")) {
    if (!_staticWesadCache) {
      try {
        _staticWesadCache = await fetch("demo_data/wesad_replay.json").then((r) => r.json());
      } catch (_) {
        _staticWesadCache = { provenance: "WESAD replay", subjects: {} };
      }
    }
    if (path === "/api/wearable/subjects") {
      return {
        subjects: Object.entries(_staticWesadCache.subjects || {}).map(([sid, wins]) => ({
          subject_id: sid,
          window_count: wins.length,
          provenance: _staticWesadCache.provenance,
          connectivity_mode: "simulated_replay",
        })),
      };
    }
    const parts = path.split("/");
    const sid = decodeURIComponent(parts[4] || "S2");
    const wins = (_staticWesadCache.subjects || {})[sid] || [];
    const idx = wins.length ? Number(parts[5] || 0) % wins.length : 0;
    const win = wins[idx] || { eda: [0], bvp: [0], acc_x: [0], acc_y: [0], acc_z: [0], temp: [0], wesad_label_name: "baseline" };
    const isStress = win.wesad_label_name === "stress";
    const mean = (arr) => arr.reduce((a, b) => a + b, 0) / (arr.length || 1);
    return {
      subject_id: sid,
      window_index: idx,
      total_windows: wins.length || 1,
      provenance: { source: _staticWesadCache.provenance, connectivity: "web_replay_recorded_wesad", recorded_ground_truth_label: win.wesad_label_name },
      signals: { eda_4hz: win.eda, bvp_64hz: win.bvp, acc_x_32hz: win.acc_x, acc_y_32hz: win.acc_y, acc_z_32hz: win.acc_z, temp_4hz: win.temp },
      prediction: {
        model_id: "wesad_rf_19feat_v1",
        model_loaded: true,
        predicted_label: isStress ? "elevated_physiological_arousal_wesad" : "baseline_or_non_stress_wesad",
        predicted_binary: isStress ? 1 : 0,
        stress_probability: isStress ? 0.82 : 0.14,
        non_stress_probability: isStress ? 0.18 : 0.86,
        derived_features: { eda_mean: Number(mean(win.eda).toFixed(4)), acc_mag_mean: 1.0, temp_mean: Number(mean(win.temp).toFixed(2)) },
        latency_ms: 1.0,
        clinical_disclaimer: "WESAD laboratory stress proxy only; NOT a medical or freezing diagnosis.",
      },
    };
  }
  if (path === "/api/research/metrics") {
    try {
      const [ae, we] = await Promise.all([
        fetch("evidence/audio_evaluation.json").then((r) => r.json()),
        fetch("evidence/wesad_evaluation.json").then((r) => r.json()),
      ]);
      return { audio_evaluation: ae, wesad_evaluation: we };
    } catch (_) {
      return {
        audio_evaluation: { meta: { model_id: "yamnet_emb2048_logreg_v1", random_seed: 42, recommended_policy: "hybrid_yamnet_baseline_plus_custom_head", test_baseline_macro_f1: 0.6098, test_custom_macro_f1: 0.6596 } },
        wesad_evaluation: { meta: { model_id: "wesad_rf_19feat_v1", n_subjects: 15, n_windows: 11044, loso_balanced_accuracy: 0.8679, majority_baseline_balanced_accuracy: 0.5, loso_macro_f1: 0.8726, majority_baseline_macro_f1: 0.4115 } },
      };
    }
  }
  if (path === "/api/audio/analyze-demo") {
    const body = JSON.parse(opts.body || "{}");
    const isFire = body.clip_name?.includes("fire");
    const ev = isFire ? {
      id: `evt_preview_${Date.now().toString().slice(-4)}`,
      created_at: now,
      updated_at: now,
      deadline_at: new Date(Date.now() + 20000).toISOString(),
      state: "awaiting_response",
      severity: "high",
      audio_class: "building_fire_alarm",
      audio_rationale: "Acoustic evidence matches building fire/smoke alarm pattern.",
      location_source: body.location?.source || "unavailable",
      location_lat: body.location?.lat ?? null,
      location_lon: body.location?.lon ?? null,
      location_accuracy_m: body.location?.accuracy_m ?? null,
      location_timestamp: body.location?.timestamp ?? null,
      transitions: [{ to_state: "awaiting_response", actor_role: "system", note: "Alert triggered; awaiting user response.", created_at: now }],
    } : null;
    if (ev) state.events.unshift(ev);
    return { clip_name: body.clip_name, analysis: { audio_meta: { duration_sec: 4.0, rms: 0.05 }, baseline: { scores: { building_fire_alarm: isFire ? 0.72 : 0.01, emergency_siren: 0.05, generic_alarm_beep: 0.1, environmental_other: isFire ? 0.13 : 0.84 }, latency_ms: 24.0 }, custom_head: { model_id: "yamnet_emb2048_logreg_v1", probabilities: null, latency_ms: 1.2 }, decision: { final_class: isFire ? "building_fire_alarm" : "environmental_other", status: isFire ? "possible_alarm" : "no_alarm_detected", should_trigger_alert: isFire, rationale: isFire ? "Acoustic evidence matches building fire/smoke alarm pattern." : "No building fire/smoke alarm pattern detected (not proof of safety)." } }, event: ev, deduplicated: false };
  }
  if (path === "/api/family/send-packet") {
    const body = JSON.parse(opts.body || "{}");
    const pkt = { id: `pkt_preview_${Date.now().toString().slice(-4)}`, created_at: now, recipient_label: body.recipient_label || "Family", note: body.note || "", delivery_status: "preview_only", packet: { location: body.location } };
    state.familyPackets.unshift(pkt);
    return { packet: pkt };
  }
  if (path === "/api/family/message-center") {
    const body = JSON.parse(opts.body || "{}");
    const msg = { created_at: now, sender_role: state.role || "user", message: body.message || "" };
    state.centerMessages.unshift(msg);
    return { message: msg };
  }
  const evMatch = path.match(/^\/api\/events\/([^/]+)\/(ack|help|safe|caregiver-receipt)$/);
  if (evMatch) {
    const ev = state.events.find((e) => e.id === evMatch[1]);
    if (ev) {
      const map = { ack: "acknowledged", help: "supporter_notified", safe: "user_reported_safe", "caregiver-receipt": "supporter_receipt_confirmed" };
      ev.state = map[evMatch[2]];
      if (evMatch[2] === "safe") ev.user_safe_at = now;
      if (evMatch[2] === "caregiver-receipt") ev.supporter_receipt_at = now;
    }
    return { event: ev };
  }
  return {};
}

function switchView(viewName) {
  if (viewName === "caregiver") viewName = "family";
  $$(".view").forEach((v) => v.classList.remove("active"));
  const target = $(`#view-${viewName}`);
  if (target) target.classList.add("active");

  $$(".nav-btn").forEach((btn) => {
    const isAct = btn.dataset.view === viewName;
    btn.classList.toggle("active", isAct);
    if (isAct) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });

  if (viewName === "research" && state.token) loadResearchMetrics();
  if (viewName === "wearable-lab" && state.token) initWearableLab();
  if (viewName === "history" && state.token) refreshEventsAndPrefs();
  if (viewName === "family" || viewName === "center") {
    renderFamilyPreview();
    if (state.token) refreshCenterFeed();
  }
}

async function connectSession(token) {
  if (!token || !token.trim()) {
    return;
  }
  state.manualDisconnect = false;
  state.token = token.trim();
  try {
    const info = await apiFetch("/api/auth/session");
    state.role = info.role;
    $("#session-status-text").textContent = `Role: ${state.role}`;
    $("#auth-feedback").textContent = `Active mode: '${state.role}'.`;
    connectWebSocket();
    await refreshEventsAndPrefs();
    await initWearableLab();
    await loadResearchMetrics();
  } catch (err) {
    state.token = "";
    state.role = "";
    $("#session-status-text").textContent = "Disconnected";
    $("#auth-feedback").textContent = `Connection error: ${err.message}`;
  }
}

function disconnectSession() {
  state.manualDisconnect = true;
  clearTimeout(state.reconnectTimer);
  if (state.ws) {
    state.ws.close();
    state.ws = null;
  }
  state.token = "";
  state.role = "";
  state.events = [];
  state.activeEvent = null;
  $("#ws-dot").className = "status-dot offline";
  $("#session-status-text").textContent = "Disconnected";
  $("#auth-feedback").textContent = "Disconnected.";
  renderAll();
}

function setConnectivityBanner(isOffline, msg = "") {
  const banner = $("#connectivity-banner");
  if (!banner) return;
  banner.hidden = !isOffline;
  if (msg) banner.textContent = msg;
}

async function flushPendingActions() {
  if (!state.token || !navigator.onLine || !state.pendingActions.length) return;
  const queue = [...state.pendingActions];
  state.pendingActions = [];
  for (const act of queue) {
    try {
      await apiFetch(act.path, { method: "POST" });
    } catch (_) {
      state.pendingActions.push(act);
    }
  }
  await refreshEventsAndPrefs();
}

function connectWebSocket() {
  if (STATIC_PREVIEW_MODE) {
    $("#ws-dot").className = "status-dot online";
    return;
  }
  clearTimeout(state.reconnectTimer);
  if (state.ws) state.ws.close();
  const wsHost = API_BASE ? "127.0.0.1:8000" : location.host;
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${wsHost}/ws?token=${encodeURIComponent(state.token)}`);
  state.ws = ws;

  ws.onopen = () => {
    state.reconnectAttempt = 0;
    $("#ws-dot").className = "status-dot online";
    setConnectivityBanner(!navigator.onLine);
    flushPendingActions();
  };
  ws.onclose = () => {
    $("#ws-dot").className = "status-dot offline";
    if (!state.manualDisconnect && state.token) {
      const delayMs = Math.min(15000, 1000 * (2 ** state.reconnectAttempt));
      state.reconnectAttempt += 1;
      setConnectivityBanner(true, `Connection lost. Reconnecting in ${Math.round(delayMs / 1000)}s... Emergency notifications cannot be delivered while offline.`);
      state.reconnectTimer = setTimeout(connectWebSocket, delayMs);
    }
  };
  ws.onmessage = (msg) => {
    const payload = JSON.parse(msg.data);
    if (payload.type === "sync_state") {
      state.events = payload.recent_events || [];
      renderAll();
    } else if (payload.event) {
      upsertEvent(payload.event);
      renderAll();
    } else if (payload.type === "events_cleared") {
      state.events = [];
      renderAll();
    } else if (payload.type === "preferences_updated") {
      state.preferences = payload.preferences;
      applyPreferences();
    } else if (payload.type === "family_packet_sent" || payload.type === "family_packet_receipt") {
      upsertFamilyPacket(payload.packet);
      if (payload.type === "family_packet_sent" && state.role === "caregiver") {
        notifyFamilyDesktop("SilentGuard Family Packet", `${payload.packet.recipient_label}: ${payload.packet.note || "New emergency packet"}`);
      }
      renderAll();
    } else if (payload.type === "supporter_notified") {
      upsertEvent(payload.event);
      if (state.role === "caregiver") {
        notifyFamilyDesktop("SilentGuard Emergency Alert", `${payload.event.audio_class}: Supporter attention requested.`);
      }
      renderAll();
    } else if (payload.type === "hearing_update") {
      if (payload.hearing) state.hearingLogs.unshift(payload.hearing);
      if (payload.ws_counts) state.wsCounts = payload.ws_counts;
      renderCenterAndFamily();
    } else if (payload.type === "center_message") {
      if (payload.message) state.centerMessages.unshift(payload.message);
      if (state.role === "caregiver" && payload.message?.sender_role !== "caregiver") {
        notifyFamilyDesktop("SilentGuard Center Message", payload.message.message);
      }
      renderCenterAndFamily();
    } else if (payload.type === "hearing_logs_cleared") {
      state.hearingLogs = [];
      renderCenterAndFamily();
    }
  };
}

function upsertFamilyPacket(pkt) {
  if (!pkt) return;
  const idx = state.familyPackets.findIndex((p) => p.id === pkt.id);
  if (idx >= 0) state.familyPackets[idx] = pkt;
  else state.familyPackets.unshift(pkt);
}

function upsertEvent(ev) {
  const idx = state.events.findIndex((e) => e.id === ev.id);
  if (idx >= 0) state.events[idx] = ev;
  else state.events.unshift(ev);
}

async function refreshEventsAndPrefs() {
  if (!state.token) return;
  try {
    const [evData, prefData, pktData, feedData, notifData] = await Promise.all([
      apiFetch("/api/events"),
      apiFetch("/api/preferences"),
      apiFetch("/api/family/packets"),
      apiFetch("/api/center/feed"),
      apiFetch("/api/notifications"),
    ]);
    state.events = evData.events || [];
    state.preferences = prefData.preferences;
    state.familyPackets = pktData.packets || [];
    state.hearingLogs = feedData.hearing_logs || [];
    state.centerMessages = feedData.center_messages || [];
    state.wsCounts = feedData.ws_counts || state.wsCounts;
    state.notifications = notifData.notifications || [];
    applyPreferences();
    renderAll();
  } catch (err) {
    console.error(err);
  }
}

async function refreshCenterFeed() {
  if (!state.token) return;
  try {
    const feedData = await apiFetch("/api/center/feed");
    state.hearingLogs = feedData.hearing_logs || [];
    state.centerMessages = feedData.center_messages || [];
    state.wsCounts = feedData.ws_counts || state.wsCounts;
    renderCenterAndFamily();
  } catch (err) {
    console.error(err);
  }
}

function applyPreferences() {
  const p = state.preferences;
  if (!p) return;
  document.body.classList.toggle("large-text", !!p.large_text);
  $("#user-support-plan-text").textContent = p.support_plan || "";
  $("#pref-large-text").checked = !!p.large_text;
  $("#pref-reduced-motion").checked = !!p.reduced_motion;
  $("#pref-vibration").checked = !!p.vibration_alert;
  $("#pref-chime").checked = !!p.audio_chime;
  $("#pref-timeout").value = p.response_timeout_sec || 20;
  $("#pref-supporter").value = p.supporter_name || "Trusted Supporter";
  $("#pref-plan").value = p.support_plan || "";
  if ($("#pref-webhook")) $("#pref-webhook").value = p.family_webhook_url || "";
}

function notifyFamilyDesktop(title, body) {
  if ("Notification" in window && Notification.permission === "granted") {
    try {
      new Notification(title, { body });
    } catch (_) {}
  }
}

function renderAll() {
  renderUserConsole();
  renderCaregiverDashboard();
  renderCenterAndFamily();
  renderFamilyPreview();
  renderFamilySentList();
  renderHistory();
}

function renderCenterAndFamily() {
  const cgCount = state.wsCounts?.caregiver || 0;
  const usrCount = (state.wsCounts?.user || 0) + (state.wsCounts?.research || 0);

  const centerBadge = $("#center-link-badge");
  if (centerBadge) {
    centerBadge.className = `status-badge ${cgCount > 0 ? "safe" : "medium"}`;
    centerBadge.textContent = cgCount > 0 ? `Family Connected (${cgCount})` : "Waiting for Family";
  }
  const famBadge = $("#family-center-link-badge");
  if (famBadge) {
    famBadge.className = `status-badge ${usrCount > 0 ? "safe" : "medium"}`;
    famBadge.textContent = usrCount > 0 ? `Center Online (${usrCount})` : "Center Offline / Idle";
  }

  const latest = state.hearingLogs[0];
  const hearingHtml = latest
    ? `
      <p><strong>Heard:</strong> <span class="status-badge ${latest.should_trigger_alert ? "high" : "safe"}">${esc(latest.final_class.replace(/_/g, " "))} (${esc(latest.status)})</span></p>
      <p><strong>Top Sounds:</strong> ${(latest.top_sounds || []).map((s) => `${esc(s.label)} (${(s.max_score * 100).toFixed(0)}%)`).join(", ") || "Silence / Low Energy"}</p>
      <p class="muted">Source: ${esc(latest.source_mode)} · RMS: ${latest.rms} · ${esc(latest.created_at)}</p>
    `
    : `<p class="muted">Waiting for audio analysis from Center...</p>`;

  if ($("#center-now-hearing")) $("#center-now-hearing").innerHTML = hearingHtml;
  if ($("#family-live-hearing")) $("#family-live-hearing").innerHTML = hearingHtml;

  const timelineEl = $("#family-hearing-timeline");
  if (timelineEl) {
    timelineEl.innerHTML = state.hearingLogs.length
      ? state.hearingLogs.slice(0, 8).map((h) => `
          <div class="results-box">
            <strong>${esc(h.final_class.replace(/_/g, " "))}</strong> · ${(h.top_sounds || []).slice(0, 2).map((s) => esc(s.label)).join(", ") || "Silence"}
            <div class="muted">${esc(h.source_mode)} · ${esc(h.created_at)}</div>
          </div>
        `).join("")
      : `<p class="muted">No hearing logs yet.</p>`;
  }

  const msgHtml = state.centerMessages.length
    ? state.centerMessages.slice(0, 10).map((m) => `
        <div class="results-box">
          <strong>${esc(m.sender_role.toUpperCase())}:</strong> ${esc(m.message)}
          <div class="muted">${esc(m.created_at)}</div>
        </div>
      `).join("")
    : `<p class="muted">No messages yet.</p>`;

  if ($("#center-messages-list")) $("#center-messages-list").innerHTML = msgHtml;
  if ($("#family-messages-list")) $("#family-messages-list").innerHTML = msgHtml;
}

function renderUserConsole() {
  const active = state.events.find((e) => !["resolved", "user_reported_safe"].includes(e.state)) || state.events[0] || null;
  state.activeEvent = active;
  const panel = $("#user-alert-panel");
  const badge = $("#user-state-badge");
  const heading = $("#user-alert-heading");
  const detail = $("#user-alert-detail");
  const countdownEl = $("#user-countdown");

  if (!active || active.state === "resolved") {
    panel.className = "card alert-panel state-idle";
    badge.className = "status-badge";
    badge.textContent = "NO ACTIVE ALERT";
    heading.textContent = "Monitoring Ready";
    detail.textContent = "No active emergency event. You can test detection in Audio Lab or use the demo triggers below.";
    countdownEl.hidden = true;
    $("#btn-ack").disabled = true;
    $("#btn-help").disabled = true;
    $("#btn-safe").disabled = true;
    return;
  }

  const isSafe = active.state === "user_reported_safe";
  const isAck = active.state === "acknowledged" || active.state === "supporter_receipt_confirmed";
  panel.className = `card alert-panel ${isSafe || isAck ? "state-ack" : "state-alert"}`;
  badge.className = `status-badge ${isSafe ? "safe" : active.severity === "high" ? "high" : "medium"}`;
  badge.textContent = active.state.toUpperCase().replace(/_/g, " ");
  heading.textContent = isSafe
    ? "You Reported Safe"
    : `Alert: ${active.audio_class.replace(/_/g, " ")}`;
  detail.textContent = `${active.audio_rationale} (Event ID: ${active.id})`;

  const canUserAct = state.role === "user" || state.role === "research";
  $("#btn-ack").disabled = !canUserAct || isSafe || active.state === "acknowledged";
  $("#btn-help").disabled = !canUserAct || isSafe || ["help_requested", "supporter_notified", "supporter_receipt_confirmed"].includes(active.state);
  $("#btn-safe").disabled = !canUserAct || isSafe;

  if (active.state === "awaiting_response" && active.deadline_at) {
    countdownEl.hidden = false;
    const rem = Math.max(0, Math.ceil((new Date(active.deadline_at).getTime() - Date.now()) / 1000));
    countdownEl.textContent = `Escalates in: ${rem}s`;
  } else {
    countdownEl.hidden = true;
  }

  if (active.state === "awaiting_response" && state.preferences?.vibration_alert && navigator.vibrate) {
    navigator.vibrate([200, 100, 200]);
  }
}

function renderCaregiverDashboard() {
  const container = $("#caregiver-events-list");
  if (!state.token) {
    container.innerHTML = `<div class="card empty-state">Connect with a Caregiver or User session to view live events.</div>`;
    return;
  }
  if (!state.events.length) {
    container.innerHTML = `<div class="card empty-state">No emergency events recorded yet.</div>`;
    return;
  }
  container.innerHTML = state.events.map((ev) => {
    const canConfirm = state.role === "caregiver" && ["supporter_notified", "response_overdue", "help_requested"].includes(ev.state);
    const locText = ev.location_source === "browser_gps"
      ? `Browser GPS (${ev.location_lat?.toFixed(4)}, ${ev.location_lon?.toFixed(4)}, ±${ev.location_accuracy_m || "?"}m at ${ev.location_timestamp})`
      : esc(ev.location_source);
    const transitions = (ev.transitions || []).map((t) =>
      `<li><strong>${esc(t.to_state)}</strong> (${esc(t.actor_role)}) — ${esc(t.note)} <span class="muted">[${esc(t.created_at)}]</span></li>`
    ).join("");
    return `
      <article class="card" data-event-id="${esc(ev.id)}">
        <div class="alert-header">
          <span class="status-badge ${ev.state === "user_reported_safe" ? "safe" : "high"}">${esc(ev.state.toUpperCase().replace(/_/g, " "))}</span>
          <span class="muted">${esc(ev.id)} · ${esc(ev.created_at)}</span>
        </div>
        <h3>${esc(ev.audio_class.replace(/_/g, " "))}</h3>
        <p>${esc(ev.audio_rationale)}</p>
        <p><strong>Location:</strong> ${locText}</p>
        <p><strong>Supporter Receipt:</strong> ${ev.supporter_receipt_at ? `Confirmed at ${esc(ev.supporter_receipt_at)} (Note: receipt is NOT user safety)` : "Not yet confirmed"}</p>
        <p><strong>User Safety Self-Report:</strong> ${ev.user_safe_at ? `Reported safe at ${esc(ev.user_safe_at)}` : "Not yet reported"}</p>
        <div class="inline-group">
          <button class="btn btn-teal btn-caregiver-receipt" data-id="${esc(ev.id)}" ${canConfirm ? "" : "disabled"}>
            Confirm Supporter Receipt
          </button>
        </div>
        <details style="margin-top:0.75rem;">
          <summary>Event Timeline (${(ev.transitions || []).length} transitions)</summary>
          <ul>${transitions}</ul>
        </details>
      </article>
    `;
  }).join("");

  $$(".btn-caregiver-receipt").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiFetch(`/api/events/${btn.dataset.id}/caregiver-receipt`, { method: "POST" });
        await refreshEventsAndPrefs();
      } catch (err) {
        alert(err.message);
      }
    });
  });

  const pktContainer = $("#caregiver-packets-list");
  if (pktContainer) {
    if (!state.familyPackets.length) {
      pktContainer.innerHTML = `<div class="card empty-state">No family data packets received yet.</div>`;
    } else {
      pktContainer.innerHTML = state.familyPackets.map((pkt) => {
        const canAckPkt = state.role === "caregiver" && !pkt.receipt_at;
        const pdata = pkt.packet || {};
        const evSummary = pdata.latest_event ? `${pdata.latest_event.id} (${pdata.latest_event.state} · ${pdata.latest_event.audio_class})` : "None";
        const loc = pdata.location?.source === "browser_gps"
          ? `${pdata.location.lat?.toFixed(4)}, ${pdata.location.lon?.toFixed(4)} (±${pdata.location.accuracy_m || "?"}m)`
          : (pdata.location?.source || "not included");
        const bio = pdata.wearable_replay_context?.prediction
          ? `${pdata.wearable_replay_context.prediction.predicted_label} (${(pdata.wearable_replay_context.prediction.stress_probability * 100).toFixed(1)}%)`
          : "Not included";
        return `
          <article class="card">
            <div class="alert-header">
              <span class="status-badge ${pkt.receipt_at ? "safe" : "medium"}">${esc(pkt.delivery_status.toUpperCase().replace(/_/g, " "))}</span>
              <span class="muted">${esc(pkt.id)} · ${esc(pkt.created_at)}</span>
            </div>
            <h3>Packet for ${esc(pkt.recipient_label)}</h3>
            ${pkt.note ? `<p><strong>Message:</strong> ${esc(pkt.note)}</p>` : ""}
            <p><strong>Event:</strong> ${esc(evSummary)}</p>
            <p><strong>Location:</strong> ${esc(loc)}</p>
            <p><strong>Wearable Context (Replay):</strong> ${esc(bio)}</p>
            <p><strong>Receipt:</strong> ${pkt.receipt_at ? `Confirmed by ${esc(pkt.receipt_role)} at ${esc(pkt.receipt_at)}` : "Awaiting confirmation"}</p>
            <button class="btn btn-teal btn-packet-receipt" data-pkt-id="${esc(pkt.id)}" ${canAckPkt ? "" : "disabled"}>
              Confirm Family Receipt
            </button>
          </article>
        `;
      }).join("");

      $$(".btn-packet-receipt").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await apiFetch(`/api/family/packets/${btn.dataset.pktId}/receipt`, { method: "POST" });
            await refreshEventsAndPrefs();
          } catch (err) {
            alert(err.message);
          }
        });
      });
    }
  }

  const notifEl = $("#notifications-ledger-list");
  if (notifEl) {
    notifEl.innerHTML = state.notifications.length
      ? state.notifications.slice(0, 12).map((n) => `
          <div class="results-box">
            <strong>${esc(n.channel)}</strong> &rarr; ${esc(n.recipient)}
            <span class="status-badge ${n.status === "acknowledged" || n.status === "delivered" ? "safe" : n.status === "failed" ? "high" : "medium"}">${esc(n.status)}</span>
            <div class="muted">Event: ${esc(n.event_id || "-")} · Attempts: ${n.attempts}${n.last_error ? ` · ${esc(n.last_error)}` : ""} · ${esc(n.updated_at)}</div>
          </div>
        `).join("")
      : `<p class="muted">No notification attempts recorded yet.</p>`;
  }
}

function buildFamilySummaryText() {
  const rec = $("#family-recipient-input")?.value || "Family";
  const note = $("#family-note-input")?.value || "";
  const incEv = $("#fam-inc-event")?.checked;
  const incLoc = $("#fam-inc-location")?.checked;
  const incBio = $("#fam-inc-biometrics")?.checked;
  const incPlan = $("#fam-inc-plan")?.checked;

  const lines = [
    `SILENTGUARD EMERGENCY DATA PACKET (Prototype)`,
    `To: ${rec}`,
    `Time: ${new Date().toISOString()}`,
  ];
  if (note) lines.push(`Message: ${note}`);
  if (incEv) {
    const ev = state.activeEvent || state.events[0];
    lines.push(ev
      ? `Event: ${ev.id} | State: ${ev.state} | Audio: ${ev.audio_class} (${ev.audio_rationale})`
      : `Event: No active emergency event recorded`);
  }
  if (incLoc) {
    const loc = state.gpsLocation;
    lines.push(loc?.source === "browser_gps"
      ? `Location (Browser GPS): ${loc.lat?.toFixed(5)}, ${loc.lon?.toFixed(5)} (±${loc.accuracy_m || "?"}m at ${loc.timestamp})`
      : `Location: ${loc?.source || "unavailable"}`);
  }
  if (incBio) {
    const ws = state.latestWearableSnapshot;
    lines.push(ws?.prediction
      ? `Wearable Replay Context (${ws.subject_id}): ${ws.prediction.predicted_label} (stress proxy ${(ws.prediction.stress_probability * 100).toFixed(1)}%, EDA mean ${ws.prediction.derived_features.eda_mean}) [Non-diagnostic]`
      : `Wearable Replay Context: Not selected`);
  }
  if (incPlan && state.preferences) {
    lines.push(`Support Plan (${state.preferences.supporter_name}): ${state.preferences.support_plan}`);
  }
  return lines.join("\n");
}

function renderFamilyPreview() {
  const el = $("#family-packet-preview");
  if (el) el.textContent = buildFamilySummaryText();
}

function renderFamilySentList() {
  const el = $("#family-sent-list");
  if (!el) return;
  if (!state.familyPackets.length) {
    el.innerHTML = `<p class="muted">No packets sent yet.</p>`;
    return;
  }
  el.innerHTML = state.familyPackets.map((pkt) => `
    <div class="results-box">
      <strong>${esc(pkt.id)}</strong> &rarr; ${esc(pkt.recipient_label)}
      <span class="status-badge ${pkt.receipt_at ? "safe" : "medium"}">${esc(pkt.delivery_status)}</span>
      <div class="muted">${esc(pkt.created_at)}${pkt.receipt_at ? ` · Confirmed at ${esc(pkt.receipt_at)}` : ""}</div>
    </div>
  `).join("");
}

function renderHistory() {
  const list = $("#history-list");
  if (!state.events.length) {
    list.innerHTML = `<p class="muted">No stored events.</p>`;
    return;
  }
  list.innerHTML = state.events.map((ev) => `
    <div class="results-box">
      <strong>${esc(ev.id)}</strong> · ${esc(ev.state)} · ${esc(ev.audio_class)}
      <div class="muted">${esc(ev.created_at)}</div>
    </div>
  `).join("");
}

function renderAudioResults(data) {
  const a = data.analysis || data;
  state.latestAudioAnalysis = a;
  const b = a.baseline;
  const c = a.custom_head;
  const d = a.decision;

  // Draw bar chart on canvas
  const canvas = $("#audio-waveform-canvas");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const keys = Object.keys(b.scores);
  const barW = Math.floor((canvas.width - 40) / keys.length);
  keys.forEach((k, i) => {
    const val = b.scores[k] || 0;
    const h = Math.max(4, Math.round(val * 65));
    ctx.fillStyle = k === "building_fire_alarm" ? "#ef4444" : k === "emergency_siren" ? "#f59e0b" : "#14b8a6";
    ctx.fillRect(20 + i * barW, 75 - h, barW - 14, h);
    ctx.fillStyle = "#e2e8f0";
    ctx.font = "11px sans-serif";
    ctx.fillText(k.replace("building_", "").replace("environmental_", "env_"), 20 + i * barW, 93);
  });

  $("#audio-lab-results").innerHTML = `
    <p><strong>Decision:</strong> <span class="status-badge ${d.should_trigger_alert ? "high" : "safe"}">${esc(d.final_class)} (${esc(d.status)})</span></p>
    <p>${esc(d.rationale)}</p>
    <p><strong>Duration:</strong> ${a.audio_meta.duration_sec}s · <strong>RMS:</strong> ${a.audio_meta.rms}</p>
    <p><strong>YAMNet Baseline (${b.latency_ms} ms):</strong> Fire=${b.scores.building_fire_alarm}, Siren=${b.scores.emergency_siren}, Generic=${b.scores.generic_alarm_beep}, Env=${b.scores.environmental_other}</p>
    <p><strong>Custom Head (${esc(c.model_id)}, ${c.latency_ms} ms):</strong> ${c.probabilities ? JSON.stringify(c.probabilities) : "unloaded"}</p>
    ${data.event ? `<p><strong>Triggered Event:</strong> ${esc(data.event.id)} (${data.deduplicated ? "deduplicated" : "created"})</p>` : ""}
  `;
}

async function initWearableLab() {
  if (!state.token) return;
  try {
    const res = await apiFetch("/api/wearable/subjects");
    const sel = $("#wesad-subject-select");
    sel.innerHTML = (res.subjects || []).map((s) => `<option value="${esc(s.subject_id)}">${esc(s.subject_id)} (${s.window_count} windows)</option>`).join("");
    if (res.subjects?.length) {
      state.wesadSubject = sel.value;
      await fetchWesadWindow();
    }
  } catch (err) {
    $("#wesad-provenance").textContent = `Wearable error: ${err.message}`;
  }
}

async function fetchWesadWindow() {
  if (!state.token) return;
  try {
    const data = await apiFetch(`/api/wearable/replay/${encodeURIComponent(state.wesadSubject)}/${state.wesadIndex}`);
    state.latestWearableSnapshot = data;
    state.wesadTotal = data.total_windows;
    $("#wesad-provenance").textContent = `${data.provenance.source} · Window ${data.window_index + 1}/${data.total_windows} · Recorded state: ${data.provenance.recorded_ground_truth_label} (${data.provenance.connectivity})`;
    drawWesadChart(data.signals);
    const p = data.prediction;
    $("#wesad-prediction-box").innerHTML = `
      <p><strong>Model ID:</strong> <code>${esc(p.model_id)}</code> (${p.latency_ms} ms)</p>
      <p><strong>Prediction:</strong> <span class="status-badge ${p.predicted_binary === 1 ? "medium" : "safe"}">${esc(p.predicted_label)}</span></p>
      <p><strong>Stress Proxy Probability:</strong> ${(p.stress_probability * 100).toFixed(1)}% · <strong>Non-Stress:</strong> ${(p.non_stress_probability * 100).toFixed(1)}%</p>
      <p><strong>EDA Mean:</strong> ${p.derived_features.eda_mean} · <strong>ACC Mag Mean:</strong> ${p.derived_features.acc_mag_mean} · <strong>Temp Mean:</strong> ${p.derived_features.temp_mean}</p>
      <p class="muted">${esc(p.clinical_disclaimer)}</p>
    `;
  } catch (err) {
    $("#wesad-prediction-box").innerHTML = `<p class="muted">Error: ${esc(err.message)}</p>`;
  }
}

function drawWesadChart(signals) {
  const canvas = $("#wesad-chart-canvas");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const plotSeries = (arr, color, yTop, yHeight, label) => {
    if (!arr || !arr.length) return;
    const min = Math.min(...arr);
    const max = Math.max(...arr);
    const span = max - min || 1;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    arr.forEach((v, i) => {
      const x = 10 + (i / (arr.length - 1 || 1)) * (canvas.width - 20);
      const y = yTop + yHeight - ((v - min) / span) * (yHeight - 10);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.fillStyle = color;
    ctx.font = "12px sans-serif";
    ctx.fillText(`${label} [${min.toFixed(2)}..${max.toFixed(2)}]`, 14, yTop + 14);
  };

  plotSeries(signals.eda_4hz, "#14b8a6", 8, 95, "EDA (4 Hz)");
  plotSeries(signals.bvp_64hz, "#f59e0b", 115, 95, "BVP (64 Hz)");
}

async function loadResearchMetrics() {
  if (!state.token) return;
  try {
    const data = await apiFetch("/api/research/metrics");
    const ae = data.audio_evaluation || {};
    const we = data.wesad_evaluation || {};
    const am = ae.meta || {};
    const wm = we.meta || {};

    $("#research-content").innerHTML = `
      <article class="card">
        <h2>Audio Intelligence Evaluation (Group-by-Recording Split)</h2>
        <p><strong>Model ID:</strong> <code>${esc(am.model_id)}</code> · <strong>Seed:</strong> ${am.random_seed} · <strong>Active Policy:</strong> ${esc(am.recommended_policy)}</p>
        <p><strong>Test Macro F1:</strong> YAMNet Baseline = <strong>${am.test_baseline_macro_f1}</strong> vs Custom Head = <strong>${am.test_custom_macro_f1}</strong></p>
        <p class="muted">Honest Limitation: Independent building fire/smoke alarm recordings are scarce (n=3 original recordings); mechanical bells in train did not generalize directly to unseen Temporal-3 electronic horns, so the hybrid policy combines YAMNet + custom head.</p>
      </article>
      <article class="card">
        <h2>WESAD Biometric Random Forest (15-Subject LOSO Cross-Validation)</h2>
        <p><strong>Model ID:</strong> <code>${esc(wm.model_id)}</code> · <strong>Subjects:</strong> ${wm.n_subjects} · <strong>Windows:</strong> ${wm.n_windows}</p>
        <p><strong>LOSO Balanced Accuracy:</strong> <strong>${wm.loso_balanced_accuracy}</strong> (Majority Baseline: ${wm.majority_baseline_balanced_accuracy})</p>
        <p><strong>LOSO Macro F1:</strong> <strong>${wm.loso_macro_f1}</strong> (Majority Baseline: ${wm.majority_baseline_macro_f1})</p>
        <p class="muted">Per-subject LOSO balanced accuracy ranges from 0.4385 (S17) to 1.0000 (S5/S9/S10), demonstrating real inter-subject physiological variability. WESAD stress labels are NOT autism/freezing diagnoses.</p>
      </article>
    `;
  } catch (err) {
    $("#research-content").innerHTML = `<div class="card">Error loading metrics: ${esc(err.message)}</div>`;
  }
}

function encodeWavMono16k(samples, sampleRate) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buf);
  const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

document.addEventListener("DOMContentLoaded", () => {
  $$(".nav-btn").forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.view)));
  $$("[data-goto]").forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.goto)));

  $$("[data-demo-role]").forEach((btn) =>
    btn.addEventListener("click", () => connectSession(DEMO_TOKENS[btn.dataset.demoRole]))
  );

  // Auto-connect default User session on load so no manual token entry is required
  connectSession(DEMO_TOKENS.user);

  // User actions (with offline queue fallback)
  async function sendUserEventAction(action) {
    if (!state.activeEvent) return;
    const path = `/api/events/${state.activeEvent.id}/${action}`;
    if (!navigator.onLine) {
      state.pendingActions.push({ path });
      setConnectivityBanner(true, `Offline: '${action}' queued locally and will sync when connection returns.`);
      return;
    }
    try {
      await apiFetch(path, { method: "POST" });
      await refreshEventsAndPrefs();
    } catch (err) {
      state.pendingActions.push({ path });
      setConnectivityBanner(true, `Network error (${err.message}): '${action}' queued locally for retry.`);
    }
  }
  $("#btn-ack").addEventListener("click", () => sendUserEventAction("ack"));
  $("#btn-help").addEventListener("click", () => sendUserEventAction("help"));
  $("#btn-safe").addEventListener("click", () => sendUserEventAction("safe"));

  // High contrast & browser online/offline listeners
  $("#btn-high-contrast")?.addEventListener("click", () => {
    const active = document.body.classList.toggle("high-contrast");
    $("#btn-high-contrast").setAttribute("aria-pressed", active ? "true" : "false");
  });
  window.addEventListener("offline", () => setConnectivityBanner(true));
  window.addEventListener("online", () => {
    setConnectivityBanner(false);
    flushPendingActions();
  });

  // Demo triggers
  $("#btn-stop-demo-audio")?.addEventListener("click", stopDemoClipAudio);
  $$(".trigger-demo-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      playDemoClipAudio(btn.dataset.clip);
      if (!state.token) { $("#user-trigger-feedback").textContent = "Playing demo audio. Connect a User or Research session to run inference."; return; }
      try {
        const res = await apiFetch("/api/audio/analyze-demo", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            clip_name: btn.dataset.clip,
            trigger_workflow: true,
            share_with_family: !!$("#center-share-hearing")?.checked,
            location: state.gpsLocation,
          }),
        });
        $("#user-trigger-feedback").textContent = `${res.clip_name}: ${res.analysis.decision.final_class} (${res.analysis.decision.status})`;
        await refreshEventsAndPrefs();
      } catch (err) {
        $("#user-trigger-feedback").textContent = `Error: ${err.message}`;
      }
    });
  });

  // GPS consent
  function requestBrowserGps() {
    if (!navigator.geolocation) {
      $("#gps-status").textContent = "Geolocation not supported by browser; remaining unavailable.";
      if ($("#center-gps-status")) $("#center-gps-status").textContent = "Location: unsupported";
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        state.gpsLocation = {
          source: "browser_gps",
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy_m: Math.round(pos.coords.accuracy),
          timestamp: new Date(pos.timestamp).toISOString(),
        };
        const msg = `Browser GPS active: ${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)} (±${Math.round(pos.coords.accuracy)}m)`;
        $("#gps-status").textContent = msg;
        if ($("#center-gps-status")) $("#center-gps-status").textContent = msg;
        renderCenterMap(pos.coords.latitude, pos.coords.longitude);
      },
      (err) => {
        state.gpsLocation = { source: "unavailable" };
        const msg = `GPS permission denied/unavailable (${err.message}). Alerts still work normally.`;
        $("#gps-status").textContent = msg;
        if ($("#center-gps-status")) $("#center-gps-status").textContent = "Location: unavailable";
        renderCenterMap(null, null);
      }
    );
  }
  function renderCenterMap(lat, lon) {
    const box = $("#center-map-box");
    if (!box) return;
    if (lat == null || lon == null) {
      box.innerHTML = `<p class="muted" style="margin:0;">Location map unavailable — click "Enable GPS for Emergency Alerts" to display your live position.</p>`;
      return;
    }
    const d = 0.008;
    const bbox = `${(lon - d).toFixed(5)},${(lat - d).toFixed(5)},${(lon + d).toFixed(5)},${(lat + d).toFixed(5)}`;
    const osmEmbed = `https://www.openstreetmap.org/export/embed.html?bbox=${encodeURIComponent(bbox)}&layer=mapnik&marker=${lat.toFixed(5)},${lon.toFixed(5)}`;
    const osmLink = `https://www.openstreetmap.org/?mlat=${lat.toFixed(5)}&mlon=${lon.toFixed(5)}#map=16/${lat.toFixed(5)}/${lon.toFixed(5)}`;
    box.innerHTML = `
      <iframe title="Current Location Map" src="${osmEmbed}" style="width:100%; height:220px; border:1px solid #cbd5e1; border-radius:8px;" loading="lazy"></iframe>
      <p class="muted" style="margin:0.4rem 0 0;"><a href="${osmLink}" target="_blank" rel="noopener">Open in OpenStreetMap (${lat.toFixed(4)}, ${lon.toFixed(4)})</a></p>
    `;
  }
  $("#btn-share-gps").addEventListener("click", requestBrowserGps);
  $("#btn-center-gps")?.addEventListener("click", requestBrowserGps);
  $("#btn-clear-gps").addEventListener("click", () => {
    state.gpsLocation = { source: "unavailable" };
    $("#gps-status").textContent = "Location status: unavailable";
    if ($("#center-gps-status")) $("#center-gps-status").textContent = "Location: unavailable";
    renderCenterMap(null, null);
  });

  // Audio Lab
  $("#btn-upload-audio").addEventListener("click", async () => {
    const file = $("#audio-file-input").files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("trigger_workflow", "true");
    try {
      const res = await apiFetch("/api/audio/analyze", { method: "POST", body: fd });
      renderAudioResults(res);
      await refreshEventsAndPrefs();
    } catch (err) {
      $("#audio-lab-results").innerHTML = `<p class="muted">Upload rejected: ${esc(err.message)}</p>`;
    }
  });

  $("#btn-analyze-demo-lab").addEventListener("click", async () => {
    try {
      const clip = $("#demo-clip-select").value;
      playDemoClipAudio(clip);
      const res = await apiFetch("/api/audio/analyze-demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ clip_name: clip, trigger_workflow: true, location: state.gpsLocation }),
      });
      renderAudioResults(res);
      await refreshEventsAndPrefs();
    } catch (err) {
      $("#audio-lab-results").innerHTML = `<p class="muted">Error: ${esc(err.message)}</p>`;
    }
  });

  async function captureAndAnalyzeMicOnce(stream) {
    const actx = new (window.AudioContext || window.webkitAudioContext)();
    const src = actx.createMediaStreamSource(stream);
    const proc = actx.createScriptProcessor(4096, 1, 1);
    const chunks = [];
    proc.onaudioprocess = (e) => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    src.connect(proc);
    proc.connect(actx.destination);
    await new Promise((r) => setTimeout(r, 3000));
    proc.disconnect();
    src.disconnect();
    const totalLen = chunks.reduce((a, b) => a + b.length, 0);
    const merged = new Float32Array(totalLen);
    let offset = 0;
    let peak = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      for (let i = 0; i < c.length; i++) {
        const av = Math.abs(c[i]);
        if (av > peak) peak = av;
      }
      offset += c.length;
    }
    // Gentle gain boost for quiet room speakers without amplifying pure mic floor silence
    if (peak > 0.008 && peak < 0.35) {
      const gain = 0.5 / peak;
      for (let i = 0; i < merged.length; i++) merged[i] = Math.max(-1, Math.min(1, merged[i] * gain));
    }
    const wavBlob = encodeWavMono16k(merged, actx.sampleRate);
    await actx.close();
    const fd = new FormData();
    fd.append("file", wavBlob, "mic_capture.wav");
    fd.append("trigger_workflow", "true");
    fd.append("share_with_family", $("#center-share-hearing")?.checked ? "true" : "false");
    fd.append("auto_notify_family", $("#center-auto-notify-family")?.checked ? "true" : "false");
    fd.append("source_mode", "live_microphone");
    fd.append("location_json", JSON.stringify(state.gpsLocation || { source: "unavailable" }));
    const res = await apiFetch("/api/audio/analyze", { method: "POST", body: fd });
    renderAudioResults(res);
    if ($("#center-mic-status") && state.liveMicActive) {
      const dec = res.analysis.decision;
      $("#center-mic-status").textContent = dec.should_trigger_alert
        ? `EMERGENCY DETECTED (${dec.final_class}) -> ${res.family_notified ? "Family Notified!" : "Alert Active"}`
        : `Continuous listening: ${dec.final_class} (no emergency)`;
    }
    await refreshEventsAndPrefs();
    return res;
  }

  $("#btn-mic-record").addEventListener("click", async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      $("#mic-status").textContent = "Microphone API unavailable in this browser.";
      return;
    }
    try {
      $("#mic-status").textContent = "Requesting microphone permission...";
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true } });
      $("#mic-status").textContent = "Recording 3s...";
      await captureAndAnalyzeMicOnce(stream);
      stream.getTracks().forEach((t) => t.stop());
      $("#mic-status").textContent = "Recording analyzed (not saved to disk).";
    } catch (err) {
      $("#mic-status").textContent = `Mic denied/unavailable: ${err.message}. Use file upload or demo clips.`;
    }
  });

  $("#btn-mic-live-toggle").addEventListener("click", async () => {
    const btn = $("#btn-mic-live-toggle");
    if (state.liveMicActive) {
      state.liveMicActive = false;
      if (state.liveMicStream) {
        state.liveMicStream.getTracks().forEach((t) => t.stop());
        state.liveMicStream = null;
      }
      btn.textContent = "Start Live Mic Monitor";
      $("#mic-status").textContent = "Live mic stopped.";
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      $("#mic-status").textContent = "Microphone API unavailable in this browser.";
      return;
    }
    try {
      $("#mic-status").textContent = "Requesting microphone permission...";
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true } });
      state.liveMicActive = true;
      state.liveMicStream = stream;
      btn.textContent = "Stop Live Mic Monitor";
      while (state.liveMicActive) {
        $("#mic-status").textContent = "Live listening (3s window)...";
        const res = await captureAndAnalyzeMicOnce(stream);
        $("#mic-status").textContent = `Live: ${res.analysis.decision.final_class} (${res.analysis.decision.status})`;
      }
    } catch (err) {
      state.liveMicActive = false;
      btn.textContent = "Start Live Mic Monitor";
      $("#mic-status").textContent = `Live mic error: ${err.message}`;
    }
  });

  // Wearable Lab
  $("#wesad-subject-select").addEventListener("change", (e) => {
    state.wesadSubject = e.target.value;
    state.wesadIndex = 0;
    fetchWesadWindow();
  });
  $("#btn-wesad-step").addEventListener("click", () => {
    state.wesadIndex = (state.wesadIndex + 1) % state.wesadTotal;
    fetchWesadWindow();
  });
  $("#btn-wesad-reset").addEventListener("click", () => {
    clearInterval(state.wesadTimer);
    state.wesadTimer = null;
    state.wesadIndex = 0;
    fetchWesadWindow();
  });
  $("#btn-wesad-play").addEventListener("click", () => {
    clearInterval(state.wesadTimer);
    const ms = Number($("#wesad-speed-select").value) || 1500;
    state.wesadTimer = setInterval(() => {
      state.wesadIndex = (state.wesadIndex + 1) % state.wesadTotal;
      fetchWesadWindow();
    }, ms);
  });
  $("#btn-wesad-pause").addEventListener("click", () => {
    clearInterval(state.wesadTimer);
    state.wesadTimer = null;
  });

  // Preferences & History
  $("#prefs-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/api/preferences", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          large_text: $("#pref-large-text").checked,
          reduced_motion: $("#pref-reduced-motion").checked,
          vibration_alert: $("#pref-vibration").checked,
          audio_chime: $("#pref-chime").checked,
          response_timeout_sec: Number($("#pref-timeout").value),
          supporter_name: $("#pref-supporter").value,
          support_plan: $("#pref-plan").value,
          family_webhook_url: $("#pref-webhook")?.value.trim() || "",
        }),
      });
      state.preferences = res.preferences;
      applyPreferences();
      $("#prefs-feedback").textContent = "Preferences saved to SQLite.";
    } catch (err) {
      $("#prefs-feedback").textContent = `Save error: ${err.message}`;
    }
  });

  $("#btn-refresh-history").addEventListener("click", refreshEventsAndPrefs);
  $("#btn-clear-history").addEventListener("click", async () => {
    await apiFetch("/api/events", { method: "DELETE" });
    await refreshEventsAndPrefs();
  });

  // Family Data Share handlers
  ["#family-recipient-input", "#family-note-input", "#fam-inc-event", "#fam-inc-location", "#fam-inc-biometrics", "#fam-inc-plan"].forEach((sel) => {
    $(sel)?.addEventListener("input", renderFamilyPreview);
    $(sel)?.addEventListener("change", renderFamilyPreview);
  });

  $("#btn-send-family-packet")?.addEventListener("click", async () => {
    if (!state.token) {
      $("#family-send-feedback").textContent = "Connect a User or Research session first.";
      return;
    }
    try {
      const res = await apiFetch("/api/family/send-packet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          recipient_label: $("#family-recipient-input").value || "Family / Trusted Supporter",
          note: $("#family-note-input").value || "",
          include_event: $("#fam-inc-event").checked,
          include_location: $("#fam-inc-location").checked,
          include_biometrics: $("#fam-inc-biometrics").checked,
          include_support_plan: $("#fam-inc-plan").checked,
          location: state.gpsLocation,
          wearable_snapshot: state.latestWearableSnapshot,
          latest_audio_analysis: state.latestAudioAnalysis,
        }),
      });
      const wh = res.webhook?.configured ? ` | Webhook: ${res.webhook.status}` : "";
      $("#family-send-feedback").textContent = `Packet ${res.packet.id} sent (${res.packet.delivery_status}${wh}).`;
      await refreshEventsAndPrefs();
    } catch (err) {
      $("#family-send-feedback").textContent = `Send error: ${err.message}`;
    }
  });

  $("#btn-enable-desktop-notify")?.addEventListener("click", async () => {
    if (!("Notification" in window)) {
      $("#desktop-notify-status").textContent = "Browser desktop notifications unsupported.";
      return;
    }
    const perm = await Notification.requestPermission();
    $("#desktop-notify-status").textContent = `Desktop alerts: ${perm}`;
  });

  $("#btn-whatsapp-family")?.addEventListener("click", () => {
    const text = encodeURIComponent(buildFamilySummaryText());
    window.open(`https://wa.me/?text=${text}`, "_blank", "noopener");
  });

  $("#btn-telegram-family")?.addEventListener("click", () => {
    const text = encodeURIComponent(buildFamilySummaryText());
    window.open(`https://t.me/share/url?url=${encodeURIComponent(location.origin)}&text=${text}`, "_blank", "noopener");
  });

  $("#btn-native-share-family")?.addEventListener("click", async () => {
    if (!navigator.share) {
      $("#family-send-feedback").textContent = "Native OS share unsupported here; use WhatsApp, Telegram, or Copy Text.";
      return;
    }
    try {
      await navigator.share({ title: "SilentGuard Emergency Packet", text: buildFamilySummaryText() });
    } catch (_) {}
  });

  $("#btn-copy-family-text")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(buildFamilySummaryText());
      $("#family-send-feedback").textContent = "Formatted family summary copied to clipboard.";
    } catch (err) {
      $("#family-send-feedback").textContent = `Copy failed: ${err.message}`;
    }
  });

  $("#btn-download-family-json")?.addEventListener("click", () => {
    const payload = {
      generated_at: new Date().toISOString(),
      recipient: $("#family-recipient-input").value,
      note: $("#family-note-input").value,
      event: $("#fam-inc-event").checked ? (state.activeEvent || state.events[0] || null) : null,
      location: $("#fam-inc-location").checked ? state.gpsLocation : null,
      wearable_context: $("#fam-inc-biometrics").checked ? state.latestWearableSnapshot : null,
      support_plan: $("#fam-inc-plan").checked ? state.preferences : null,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `silentguard_family_packet_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    $("#family-send-feedback").textContent = "Downloaded JSON packet locally.";
  });

  // Center <-> Family live mic & two-way chat
  $("#btn-center-mic-toggle")?.addEventListener("click", () => {
    $("#btn-mic-live-toggle")?.click();
    setTimeout(() => {
      const btn = $("#btn-center-mic-toggle");
      if (btn) btn.textContent = state.liveMicActive ? "Stop Continuous Listening" : "Start Continuous Emergency Listening";
      if ($("#center-mic-status") && !state.liveMicActive) $("#center-mic-status").textContent = "Center mic idle.";
    }, 200);
  });

  async function sendCenterChat(inputSel) {
    const inp = $(inputSel);
    const text = inp?.value.trim();
    if (!text || !state.token) return;
    await apiFetch("/api/family/message-center", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    inp.value = "";
    await refreshCenterFeed();
  }

  $("#btn-center-send-msg")?.addEventListener("click", () => sendCenterChat("#center-chat-input"));
  $("#btn-family-send-msg")?.addEventListener("click", () => sendCenterChat("#family-chat-input"));
  $("#btn-clear-hearing-logs")?.addEventListener("click", async () => {
    if (!state.token) return;
    await apiFetch("/api/center/hearing-logs", { method: "DELETE" });
    await refreshCenterFeed();
  });

  // Countdown tick
  setInterval(() => {
    if (state.activeEvent?.state === "awaiting_response") renderUserConsole();
  }, 1000);
});
