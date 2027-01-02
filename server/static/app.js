/* ZENO workspace. Conversation remains in memory; only preferences and the session credential persist. */
"use strict";
const desktopMode = !!window.qt?.webChannelTransport;
let desktopBridge = null;
let desktopServiceError = false;
const $ = (id) => document.getElementById(id);
const storage = {
  get(k) {
    try {
      return (k === "voice_agent_jwt" ? sessionStorage : localStorage).getItem(k);
    } catch {
      return null;
    }
  },
  set(k, v) {
    try {
      (k === "voice_agent_jwt" ? sessionStorage : localStorage).setItem(k, v);
    } catch {}
  },
  remove(k) {
    try {
      (k === "voice_agent_jwt" ? sessionStorage : localStorage).removeItem(k);
    } catch {}
  },
};
// Discard credentials saved by older versions. New sessions last for this tab.
try { localStorage.removeItem("voice_agent_jwt"); } catch {}
const browserDeviceId =
  storage.get("zeno_device_id") ||
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
storage.set("zeno_device_id", browserDeviceId);

let socket,
  reconnectTimer,
  ready = false,
  busy = false,
  activeTask = null,
  permission = null,
  currentRun = null,
  recognition = null,
  recording = false,
  toastTimer;
const runs = [];
const terminal = new Set([
  "unverified",
  "completed",
  "blocked",
  "cancelled",
  "failed",
  "needs_input",
]);
function icons() {
  window.lucide?.createIcons();
}
function notify(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 5000);
}
function renderAccess(items) {
  const root = $("accessGroups");
  if (root.childElementCount) {
    $("accessStatus").textContent = "";
    for (const item of items) {
      const toggle = root.querySelector('[data-feature="' + CSS.escape(item.key) + '"]');
      if (toggle && !toggle.disabled) {
        toggle.checked = item.enabled;
        toggle.defaultChecked = item.enabled;
        toggle.closest("label").querySelector("p").textContent = item.description + (item.account ? " " + item.account : "");
      }
    }
    return;
  }
  const groups = new Map();
  for (const item of items) {
    let panel = groups.get(item.group);
    if (!panel) {
      const heading = document.createElement("h2");
      heading.textContent = item.group;
      panel = document.createElement("section");
      panel.className = "settings glass";
      panel.append(heading);
      groups.set(item.group, panel);
    }
    const row = document.createElement("label");
    row.className = "setting";
    const info = document.createElement("div");
    const name = document.createElement("h3");
    name.textContent = item.label;
    const description = document.createElement("p");
    description.textContent = item.description + (item.account ? " " + item.account : "");
    const toggle = document.createElement("input");
    toggle.type = "checkbox";
    toggle.setAttribute("role", "switch");
    toggle.setAttribute("aria-label", item.label);
    toggle.dataset.feature = item.key;
    toggle.defaultChecked = item.enabled;
    toggle.addEventListener("change", () => {
      toggle.disabled = true;
      if (!send({type: "set_app_access", feature: item.key, enabled: toggle.checked})) {
        toggle.checked = toggle.defaultChecked;
        toggle.disabled = false;
        $("accessStatus").textContent = "Could not reach the desktop controller.";
      }
    });
    info.append(name, description);
    row.append(info, toggle);
    panel.append(row);
  }
  root.replaceChildren(...groups.values());
  $("accessStatus").textContent = "";
}
function view(name) {
  if (desktopMode && name !== "shortcuts" && !$("shortcuts").hidden) send({type:"report", op:"clear"});
  if (desktopMode && name !== "assist" && !$("assist").hidden) send({type:"assist", op:"clear"});
  if (desktopMode && name !== "today" && !$("today").hidden) clearPlan();
  if (desktopMode && name !== "preferences") clearMemoryPanel();
  if (desktopMode && name === "today") send({type: "today"});
  if (desktopMode && ["preferences", "activity","shortcuts"].includes(name)) send({type: "workflows"});
  if (desktopMode && name === "access") send({type: "app_access"});
  if (desktopMode && name === "preferences") send({type: "get_desktop_settings"});
  document
    .querySelectorAll(".view")
    .forEach((el) => (el.hidden = el.id !== name));
  document.querySelectorAll(".nav").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === name);
    if (el.dataset.view === name) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  $("pageTitle").textContent = name === "access" ? "App access" : name[0].toUpperCase() + name.slice(1);
  if (name === "activity") renderActivity();
  if (desktopMode) {
    if (name === "workspace") $("pageTitle").textContent = "Home";
    if (name === "shortcuts") $("pageTitle").textContent = "Saved actions";
    document.querySelector(".workspace-scroll")?.scrollTo(0,0);
  }
}
document
  .querySelectorAll("[data-view]")
  .forEach((button) =>
    button.addEventListener("click", () => view(button.dataset.view)),
  );
function controls() {
  document.body.classList.toggle("task-running", busy);
  $("run").disabled = !ready || busy;
  $("mic").disabled = !ready || busy || (!recognition && !desktopMode);
  $("stop").disabled = !ready || !busy;
  document
    .querySelectorAll("[data-media]")
    .forEach((b) => (b.disabled = !ready || busy));
  $("mode").disabled = busy;
  $("applyAssistantProfile").disabled = !ready || busy;
  $("assistantProfile").disabled = busy;
  if ($("codingWorkspace")) $("codingWorkspace").disabled = busy;
  $("run").firstChild.textContent = busy
    ? "Working…"
    : $("mode").value === "agent"
      ? "Run task"
      : $("mode").value === "chat" ? "Send" : $("mode").value === "coding" ? "Plan code" : "Run command";
  $("command").placeholder = $("mode").value === "chat"
    ? "What's on your mind?" : "What would you like to get done?";
  $("composerStatus").textContent = !ready
    ? "Waiting for connection"
    : busy
      ? "ZENO is working"
      : "Ready when you are";
}
function setConnection(connected, label) {
  ready = connected;
  $("statusText").textContent = label;
  $("connection").classList.toggle("online", connected);
  $("deviceStatus").textContent = connected
    ? "Connected · live telemetry"
    : "Host unavailable";
  if (!connected) {
    for (const key of ["cpu", "ram"]) {
      $(key).value = 0;
      $(key + "Value").textContent = "—";
    }
    $("batteryValue").textContent = "—";
  }
  controls();
}
function send(data) {
  if (desktopMode) {
    if (!desktopBridge) return false;
    desktopBridge.send(JSON.stringify(data));
    return true;
  }
  if (socket?.readyState !== WebSocket.OPEN || (!ready && data.type !== "auth"))
    return false;
  socket.send(JSON.stringify(data));
  return true;
}
function speak(text) {
  if (desktopMode) return; // Native controller owns spoken replies.
  if ($("speech").checked && "speechSynthesis" in window && !recording) {
    speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = $("language").value;
    speechSynthesis.speak(utterance);
  }
}
function message(text, sender = "agent", image) {
  $("chatEmpty")?.remove();
  const div = document.createElement("div");
  div.className = "message " + sender;
  const label = document.createElement("span");
  label.className = "sender";
  label.textContent = sender === "user" ? "YOU" : "ZENO";
  div.append(label, document.createTextNode(text || ""));
  if (typeof image === "string" && image.length <= 4 * 1024 * 1024) {
    const match = /^data:image\/(png|jpeg|webp);base64,([A-Za-z0-9+/]+={0,2})$/.exec(image);
    if (match) {
      try {
        const bytes = Uint8Array.from(atob(match[2]), char => char.charCodeAt(0));
        const url = URL.createObjectURL(new Blob([bytes], {type: "image/" + match[1]}));
        const img = document.createElement("img");
        img.onload = img.onerror = () => URL.revokeObjectURL(url);
        img.src = url;
        img.alt = "Screenshot captured from the connected computer";
        div.append(img);
      } catch { /* Ignore malformed screenshot data. */ }
    }
  }
  $("messages").append(div);
  $("messages").scrollTop = $("messages").scrollHeight;
  if (currentRun && sender === "agent") {
    currentRun.messages.push(text);
    renderActivity();
  }
}
function finish(status) {
  busy = false;
  activeTask = null;
  if (currentRun) currentRun.status = status;
  controls();
  renderActivity();
}
function dismissApproval() {
  permission = null;
  if ($("approval").open) $("approval").close();
}
function microphoneVisual(active) {
  document.body.classList.toggle('mic-active', active);
  $("voiceState").textContent = active ? "MICROPHONE ON" : "MICROPHONE OFF";
  $("voiceTitle").textContent = active ? "Go ahead. I'm listening." : "Ready when you are.";
  $("voiceDescription").textContent = active ? "Speak now. Pause when you're finished." : voiceHint();
  if (!active) document.body.style.setProperty('--mic-level', '0');
}
function voiceHint() {
  return desktopMode ? "Choose Talk to ZENO, wait for Listening, then speak." : "Use your voice or type a request below.";
}
function assistantPhase(state) {
  const phases = {
    Ready: ["Ready when you are.", voiceHint()],
    Preparing: ["Getting ready.", "Preparing your request."],
    "Opening microphone": ["Opening microphone.", "Waiting for your audio device."],
    "Processing audio": ["Processing audio.", "Recording finished. The microphone is off."],
    Transcribing: ["Transcribing your words.", "Transcribing the captured audio."],
    Thinking: ["Thinking it through.", "Interpreting your request."],
    "AI unavailable": ["AI unavailable.", "The request could not be answered. Retry when the service returns."],
    Working: ["On your request.", "Running supported steps. You can stop at any time."],
    "Approval needed": ["Your call.", "Review the action before it runs."],
    Speaking: ["Speaking.", "Select Stop to interrupt playback."],
    Stopping: ["Wrapping up safely.", "New steps are stopped; started work may finish."],
    "Reading project": ["Reading your workspace.", "Preparing the approved project context."],
    "Planning code": ["Working out the code.", "Preparing a proposal. Files are unchanged."],
    "Saving code": ["Saving approved changes.", "Backing up originals and checking saved files."],
    "Opening VS Code": ["Opening your workspace.", "Requesting VS Code to open the project."],
  };
  document.body.dataset.assistantPhase = state.toLowerCase().replaceAll(" ", "-");
  if (document.body.classList.contains("mic-active")) return;
  const copy = phases[state] || [state, "Your request is in progress."];
  $("voiceTitle").textContent = copy[0];
  $("voiceDescription").textContent = copy[1];
}
function handle(data) {
  switch (data.type) {
    case "day_result":
      if (desktopMode && !$("today").hidden) showPlan(data);
      break;
    case "day_error":
      if (desktopMode) clearPlan(data.text);
      break;
    case "day_saved":
      if (desktopMode) {
        clearPlan("Follow-up linked to task #" + data.id + ". Refresh the plan to review changes.");
        taskRequest("list");
      }
      break;
    case "memory_review":
      if (desktopMode && !$("preferences").hidden) renderMemoryPanel(data);
      break;
    case "assist":
      if (desktopMode) renderAssist(data);
      break;
    case "today":
      if (desktopMode) renderToday(data);
      break;
    case "workflow_state":
      renderWorkflows(data);
      break;
    case "workflow_error":
      if (desktopMode) $("routineStatus").textContent = data.text;
      notify(data.text);
      break;
    case "report_state":
      if (desktopMode) reportState(data);
      break;
    case "shortcut_offer":
      if (desktopMode) shortcutOffer(data);
      break;
    case "routine_preview":
    case "routine_started":
    case "routine_saved":
    case "routine_capture":
    case "routine_stop":
      if (desktopMode) routineEvent(data);
      break;
    case "desktop_step":
      if (currentRun) {
        (currentRun.steps ||= []).push(JSON.parse(data.text));
        renderActivity();
      }
      break;
    case "desktop_outcome":
      if (currentRun) currentRun.outcome = data.text;
      break;
    case "desktop_settings":
      $("desktopShortcut").value = data.shortcut || "";
      $("desktopSpoken").checked = data.spoken_replies;
      $("desktopPause").value = String(data.pause_seconds);
      $("speechLanguage").value = data.speech_language || "";
      $("desktopMicrophone").replaceChildren();
      for (const device of data.microphones || []) {
        const option = document.createElement("option");
        option.value = device.id == null ? "default" : String(device.id);
        option.textContent = device.name;
        $("desktopMicrophone").append(option);
      }
      $("desktopMicrophone").value = data.microphone == null ? "default" : String(data.microphone);
      $("desktopSettingsMessage").textContent = data.message || "Changes apply to your next request.";
      break;
    case "desktop_state":
      if (desktopMode && data.state === "Ready" && !$("today").hidden) send({type:"today"});
      if ($("sendReviewedDraft")) {
        $("sendReviewedDraft").disabled = data.state !== "Ready";
        if (["Preparing", "Stopping"].includes(data.state)) $("sendReviewedDraft").hidden = true;
      }
      if (["Ready", "Stopping"].includes(data.state)) microphoneVisual(false);
      if (data.state === "Preparing") {
        if (currentRun?.status !== "running") currentRun = null;
        desktopServiceError = false;
        $("statusText").textContent = "Connected";
      }
      busy = data.state !== "Ready";
      assistantPhase(desktopServiceError ? "AI unavailable" : data.state);
      $("taskState").textContent = desktopServiceError ? "AI UNAVAILABLE" : data.state.toUpperCase();
      if (!busy) {
        dismissApproval();
        finish(desktopServiceError ? "failed" : currentRun?.outcome || "responded");
        if (!$("activity").hidden) send({type: "workflows"});
      }
      controls();
      break;
    case "desktop_microphone":
      microphoneVisual(data.text === 'on');
      break;
    case "desktop_level":
      document.body.style.setProperty('--mic-level', String(Math.max(0, Math.min(1, Number(data.text) || 0))));
      break;
    case "desktop_service_error":
      desktopServiceError = true;
      $("taskState").textContent = "AI UNAVAILABLE";
      $("statusText").textContent = "Connected · AI unavailable";
      break;
    case "desktop_mail_review":
      $("sendReviewedDraft").dataset.code = data.text;
      $("sendReviewedDraft").disabled = busy;
      $("sendReviewedDraft").hidden = false;
      break;
    case "desktop_reply":
      message(data.text);
      $("taskMessage").textContent = data.text;
      break;
    case "desktop_detail":
      $("taskMessage").textContent = data.text;
      break;
    case "desktop_transcript":
      if (currentRun?.status === "running" && currentRun.text === data.text) break;
      message(data.text, "user");
      currentRun = {text: data.text, mode: "agent", status: "running", time: new Date(), messages: []};
      runs.unshift(currentRun);
      $("taskTitle").textContent = data.text;
      renderActivity();
      break;
    case "desktop_draft":
      // The island keeps a standalone request. The dashboard reapplies the mode on Run.
      const prefix = $("mode").value === "coding"
        ? `Coding task in "${$("codingWorkspace").value.trim()}": `
        : $("mode").value === "chat" ? "Chat: " : "";
      $("command").value = data.text.startsWith(prefix) ? data.text.slice(prefix.length) : data.text;
      $("inputHint").textContent = "Choose Talk to repeat, or review this transcript before running it.";
      break;
    case "desktop_clear_approval":
      dismissApproval();
      break;
    case "auth_ok":
      setConnection(true, "Connected");
      if ($("auth").open) $("auth").close();
      if (data.scope === "media") $("inputHint").textContent = "Media only · play, pause, next, previous or stop";
      send({ type: "get_telemetry" });
      break;
    case "app_access":
      if (desktopMode) renderAccess(data.items);
      break;
    case "app_access_saved":
    case "access_error":
      if (desktopMode) {
        if ($("quickPermission").dataset.feature === data.feature) {
          $("quickPermission").textContent = data.type === "app_access_saved" ?
            "Access updated. Repeat your request when ready." : "Could not update access.";
        }
        const toggle = data.feature && $("accessGroups").querySelector('[data-feature="' + CSS.escape(data.feature) + '"]');
        if (toggle) {
          if (data.type === "app_access_saved") toggle.defaultChecked = data.enabled;
          toggle.checked = toggle.defaultChecked;
          toggle.disabled = false;
        }
        $("accessStatus").textContent = data.message || "";
      }
      break;
    case "telemetry":
      for (const key of ["cpu", "ram"]) {
        const value = Number(data[key]);
        if (data[key] != null && Number.isFinite(value)) {
          $(key).value = value;
          $(key + "Value").textContent = Math.round(value) + "%";
        } else {
          $(key).value = 0;
          $(key + "Value").textContent = "Unavailable";
        }
      }
      $("batteryValue").textContent =
        data.battery == null ? "Not available" : Math.round(data.battery) + "%";
      break;
    case "task_progress":
      if (activeTask !== data.task_id) {
        $("steps").replaceChildren();
        activeTask = data.task_id;
      }
      busy = !terminal.has(data.status);
      $("taskState").textContent = data.status
        .replaceAll("_", " ")
        .toUpperCase();
      $("taskTitle").textContent = terminal.has(data.status)
        ? data.status === "completed"
          ? "A little more done."
          : "Task " + data.status.replaceAll("_", " ")
        : currentRun?.text || "Working on your request";
      $("taskMessage").textContent = data.message;
      if (data.steps) {
        $("steps").replaceChildren();
        for (const text of data.steps) {
          const li = document.createElement("li");
          li.textContent =
            typeof text === "string" ? text : JSON.stringify(text);
          $("steps").append(li);
        }
      }
      Array.from($("steps").children).forEach((li, index) =>
        li.classList.toggle("done", index < (data.completed || 0)),
      );
      if (currentRun) currentRun.status = data.status;
      if (terminal.has(data.status)) {
        dismissApproval();
        message(data.message);
        speak(data.message);
        finish(data.status);
      }
      controls();
      renderActivity();
      break;
    case "command_finished":
      if (busy && !activeTask) {
        const status = data.status || "responded";
        if (["failed", "blocked", "unverified"].includes(status)) {
          $("taskState").textContent = status.toUpperCase();
          $("taskTitle").textContent = status === "unverified" ? "Result unverified." : status === "blocked" ? "Request blocked." : "Command failed.";
        }
        finish(status);
      }
      break;
    case "response":
      message(data.message);
      speak(data.message);
      if (["abort", "cancelled"].includes(data.kind)) {
        dismissApproval();
        finish("cancelled");
      } else if (!activeTask) {
        dismissApproval();
        $("taskState").textContent = "RESPONSE RECEIVED";
        $("taskTitle").textContent = "Your request, answered.";
        $("taskMessage").textContent = data.message;
      }
      break;
    case "screenshot":
      message(data.message || "Your desktop screenshot.", "agent", data.data);
      break;
    case "permission_request":
      permission = data;
      busy = true;
      $("risk").textContent =
        (data.risk_level || "Review") + " · APPROVAL REQUIRED";
      $("approvalTitle").textContent = data.message?.startsWith(
        "Final confirmation",
      )
        ? "One final confirmation."
        : "You decide what happens next.";
      $("approvalMessage").textContent = data.message || data.description;
      if (Array.isArray(data.moves)) {
        $("approvalMessage").textContent = "Select the files to move.";
        for (const [index, move] of data.moves.entries()) {
          const label = document.createElement("label");
          const box = document.createElement("input");
          box.type = "checkbox";
          box.checked = true;
          box.dataset.move = index;
          label.append(box, document.createTextNode(move.source + " → " + move.destination + " · " + move.reason));
          $("approvalMessage").append(label);
        }
      }
      $("approvalDetails").textContent = JSON.stringify(
        { action: data.action_type, parameters: data.parameters },
        null,
        2,
      );
      if (!$("approval").open) $("approval").showModal();
      $("deny").focus();
      controls();
      break;
    case "error":
      message(data.message || "Something went wrong. Please try again.");
      dismissApproval();
      finish("failed");
      break;
  }
}
function connect() {
  if (desktopMode) {
    new QWebChannel(qt.webChannelTransport, (channel) => {
      desktopBridge = channel.objects.zeno;
      desktopBridge.notification.connect((raw) => handle(JSON.parse(raw)));
      send({type: "hello"});
      send({type: "get_desktop_settings"});
      send({type: "motion", reduced: $("motion").checked});
    });
    return;
  }
  clearTimeout(reconnectTimer);
  const token = storage.get("voice_agent_jwt");
  if (!token) {
    showAuth();
    return;
  }
  setConnection(false, "Connecting");
  const ws = new WebSocket(
    `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`,
  );
  socket = ws;
  ws.onopen = () => {
    if (ws === socket) send({ type: "auth", token });
  };
  ws.onmessage = (event) => {
    if (ws !== socket) return;
    try {
      handle(JSON.parse(event.data));
    } catch {
      notify("An unreadable response arrived from the host.");
    }
  };
  ws.onclose = (event) => {
    if (ws !== socket) return;
    dismissApproval();
    recognition?.abort();
    if (busy) {
      message(
        "Connection lost. Further steps stop; an action already in progress may finish.",
      );
      finish("disconnected");
      $("taskState").textContent = "CONNECTION LOST";
      $("taskMessage").textContent = "Reconnect before starting another task.";
    }
    setConnection(false, "Disconnected");
    if ([4001, 4003].includes(event.code)) {
      storage.remove("voice_agent_jwt");
      showAuth("Your session expired. Please connect again.");
    } else if (storage.get("voice_agent_jwt")) {
      setConnection(false, "Reconnecting");
      reconnectTimer = setTimeout(connect, 3000);
    }
  };
  ws.onerror = () => {};
}
function showAuth(error = "") {
  setConnection(false, "Not connected");
  $("authError").textContent = error;
  if (!$("auth").open) $("auth").showModal();
  $("token").focus();
}
$("auth").addEventListener("cancel", (event) => event.preventDefault());
$("authForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = $("token").value.trim();
  if (!token) return;
  $("connect").disabled = true;
  $("connect").firstChild.textContent = "Connecting…";
  $("authError").textContent = "";
  try {
    const response = await fetch("/auth", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        token,
        pairing_code: $("pairingCode").value.trim(),
        device_id: browserDeviceId,
        device_label: "ZENO browser",
      }),
      signal: AbortSignal.timeout(40000),
    });
    const data = await response.json();
    if (!response.ok || !data.jwt_token)
      throw new Error(data.detail || "Connection failed. Check your token.");
    storage.set("voice_agent_jwt", data.jwt_token);
    $("token").value = "";
    $("pairingCode").value = "";
    connect();
  } catch (error) {
    $("authError").textContent =
      error.name === "TimeoutError"
        ? "The host took too long to respond. Please retry."
        : error.message;
  } finally {
    $("connect").disabled = false;
    $("connect").firstChild.textContent = "Connect workspace";
  }
});
$("showToken").addEventListener("click", () => {
  const visible = $("token").type === "password";
  $("token").type = visible ? "text" : "password";
  $("showToken").setAttribute(
    "aria-label",
    visible ? "Hide access token" : "Show access token",
  );
});
$("disconnect").addEventListener("click", () => {
  if (desktopMode) {
    view("preferences");
    return;
  }
  if (busy) {
    notify("Stop the active task before disconnecting.");
    return;
  }
  clearTimeout(reconnectTimer);
  storage.remove("voice_agent_jwt");
  const old = socket;
  socket = null;
  old?.close();
  recognition?.abort();
  window.speechSynthesis?.cancel();
  showAuth();
});
function run(text = $("command").value.trim(), mode = $("mode").value) {
  if (!text) return;
  const inputText = text;
  if (mode === "chat") text = "Chat: " + text;
  if (desktopMode && mode === "coding") {
    const workspace = $("codingWorkspace").value.trim();
    if (!workspace || /["\n\r]/.test(workspace)) {
      notify("Enter the full project folder path without quotes.");
      $("codingWorkspace").focus();
      return;
    }
    text = `Coding task in "${workspace}": ${text}`;
  }
  if (!ready || busy) {
    notify(
      busy
        ? "Wait for this task, or stop it first."
        : "Connect to your computer first.",
    );
    return;
  }
  recognition?.abort();
  window.speechSynthesis?.cancel();
  currentRun = {
    text,
    inputText,
    mode,
    workspace: mode === "coding" ? $("codingWorkspace").value : "",
    status: "running",
    time: new Date(),
    messages: [],
  };
  runs.unshift(currentRun);
  busy = true;
  $("steps").replaceChildren();
  $("taskState").textContent = "STARTING";
  $("taskTitle").textContent = text;
  $("taskMessage").textContent = "Sending your request to ZENO.";
  message(text, "user");
  if (!send({ type: "command", text, mode })) {
    finish("failed");
    notify("Could not send the request.");
    return;
  }
  $("command").value = "";
  $("inputHint").textContent = "Enter to run · Shift + Enter for a new line";
  controls();
  renderActivity();
}
$("run").addEventListener("click", () => run());
$("applyAssistantProfile").addEventListener("click", () => {
  const profile = $("assistantProfile").value;
  if (!["focused", "warm", "balanced"].includes(profile)) {
    notify("Choose an assistant profile first.");
    return;
  }
  run("assistant profile " + profile, "command");
});
$("mode").addEventListener("change", () => {
  controls();
  $("inputHint").textContent = $("mode").value === "chat"
    ? "Conversation only · Context is sent to your AI provider · Type ‘clear conversation’ to reset context"
    : "Enter to run · Shift + Enter for a new line";
});
$("command").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    run();
  }
});
document.querySelectorAll("[data-prompt]").forEach((button) =>
  button.addEventListener("click", () => {
    view("workspace");
    $("command").value = button.dataset.prompt;
    $("command").focus();
  }),
);
document.querySelectorAll("[data-media]").forEach((button) =>
  button.addEventListener("click", () => {
    const commands = {
      previous: "previous song",
      next: "next track",
      play_pause: "play pause",
    };
    run(commands[button.dataset.media], "command");
  }),
);
function stop() {
  recognition?.abort();
  window.speechSynthesis?.cancel();
  if (send({ type: "abort" })) {
    $("taskState").textContent = "STOP REQUESTED";
    $("taskMessage").textContent =
      "Stopping further steps. An action in progress may finish.";
  }
  dismissApproval();
}
$("stop").addEventListener("click", stop);
$("approvalStop").addEventListener("click", stop);
function approve(approved) {
  if (!permission) return;
  const selection = {};
  if (approved && Array.isArray(permission.moves)) {
    selection.selected = Array.from($("approvalMessage").querySelectorAll("input:checked"), box => Number(box.dataset.move));
    if (!selection.selected.length) return notify("Select a file or choose Deny.");
  }
  send({
    type: "permission_response",
    request_id: permission.request_id,
    action_id: permission.action_id || null,
    approved,
    ...selection,
  });
  message(approved ? "Action approved." : "Action denied.", "user");
  dismissApproval();
}
$("approve").addEventListener("click", () => approve(true));
$("deny").addEventListener("click", () => approve(false));
$("approval").addEventListener("cancel", (event) => {
  event.preventDefault();
  approve(false);
});
function renderActivity() {
  $("activityCount").textContent = runs.length;
  const list = $("activityList");
  list.replaceChildren();
  const query = $("activitySearch").value.trim().toLowerCase();
  const filtered = runs.filter((run) => [run.text, ...run.messages].some((value) => value.toLowerCase().includes(query)));
  if (!filtered.length) {
    const empty = document.createElement("p");
    empty.textContent = runs.length
      ? "No matching requests. Try another search."
      : "Nothing here yet. Your first request starts the story.";
    list.append(empty);
    return;
  }
  for (const run of filtered) {
    const item = document.createElement("details");
    item.className = "activity-item";
    const summary = document.createElement("summary");
    summary.textContent = run.text;
    const meta = document.createElement("span");
    meta.textContent =
      run.time.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) +
      " · " +
      run.status.replaceAll("_", " ");
    summary.append(meta);
    const p = document.createElement("p");
    p.textContent = run.messages.join("\n\n") || "Waiting for a response.";
    item.append(summary, p);
    for (const step of run.steps || []) {
      const line = document.createElement("p");
      line.textContent = step.title + " · " + step.status + "\n" + step.message;
      item.append(line);
      if (step.recovery) {
        const launches = step.recovery.startsWith("Resume launches: ");
        if (launches && run !== runs[0]) continue;
        const edit = document.createElement("button");
        edit.textContent = launches ? "Review remaining launches" : "Review email step";
        edit.onclick = () => {
          if (busy || $("command").value.trim()) return notify("Finish your current request or draft first.");
          view("workspace");
          $("mode").value = "agent";
          $("mode").dispatchEvent(new Event("change"));
          $("command").value = step.recovery;
          $("command").focus();
        };
        item.append(edit);
      }
    }
    if (run.inputText && Array.from($("mode").options).some(option => option.value === run.mode)) {
      const edit = document.createElement("button");
      edit.type = "button";
      edit.textContent = "Edit request";
      edit.addEventListener("click", () => {
        if (busy) return notify("Wait for the active request to finish.");
        if ($("command").value.trim()) return notify("Finish or clear your current draft first.");
        $("mode").value = run.mode;
        $("mode").dispatchEvent(new Event("change"));
        if (run.mode === "coding") $("codingWorkspace").value = run.workspace;
        $("command").value = run.inputText;
        view("workspace");
        $("command").focus();
      });
      item.append(edit);
    }
    list.append(item);
  }
}
$("activitySearch").addEventListener("input", renderActivity);
$("speech").checked = storage.get("zeno_speech") === "true";
$("motion").checked =
  storage.get("zeno_motion") === "true" ||
  matchMedia("(prefers-reduced-motion: reduce)").matches;
$("language").value = storage.get("zeno_language") || "en-US";
function preferences(changed = "motion") {
  if (changed === "motion") storage.set("zeno_motion", $("motion").checked);
  $("motion").checked = storage.get("zeno_motion") === "true" || systemReducedMotion.matches;
  if (desktopMode) send({type: "motion", reduced: $("motion").checked});
  storage.set("zeno_speech", $("speech").checked);
  storage.set("zeno_language", $("language").value);
  document.body.classList.toggle("reduce-motion", $("motion").checked);
  if (!$("speech").checked) window.speechSynthesis?.cancel();
  if (recognition) {
    recognition.abort();
    recognition.lang = $("language").value;
  }
}
for (const id of ["speech", "motion", "language"])
  $(id).addEventListener("change", () => {
    preferences(id);
    notify("Preference saved.");
  });
document.body.classList.toggle("reduce-motion", $("motion").checked);
const SpeechRecognition =
  window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition && !desktopMode) {
  recognition = new SpeechRecognition();
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.lang = $("language").value;
  recognition.onstart = () => {
    microphoneVisual(true);
    recording = true;
    $("mic").classList.add("recording");
    $("micLabel").textContent = "Finish listening";
    $("mic").setAttribute("aria-label", "Stop voice input");
    $("inputHint").textContent =
      "Listening… Your words appear here for review before running.";
  };
  recognition.onresult = (event) => {
    $("command").value = Array.from(event.results)
      .map((result) => result[0].transcript)
      .join(" ");
  };
  recognition.onerror = (event) => {
    const messages = {
      "not-allowed":
        "Microphone permission was denied. Allow it in browser settings, or type your request.",
      "audio-capture": "No microphone was found. You can type your request.",
      network:
        "Speech recognition could not connect. Please type your request.",
      "no-speech": "No speech detected. Try again or type your request.",
    };
    if (event.error !== "aborted")
      notify(
        messages[event.error] ||
          "Voice input is unavailable. Please type your request.",
      );
  };
  recognition.onend = () => {
    microphoneVisual(false);
    recording = false;
    $("mic").classList.remove("recording");
    $("micLabel").textContent = "Use your voice";
    $("mic").setAttribute("aria-label", "Start voice input");
    $("inputHint").textContent = $("command").value
      ? "Review your words, then choose Run."
      : "Enter to run · Shift + Enter for a new line";
  };
} else if (desktopMode) {
  // Put the native microphone ahead of the text editor in both visual and tab order.
  $("voiceDescription").after($("mic"));
  $("mic").classList.add("primary");
  $("run").classList.replace("primary", "secondary");
  $("voiceDescription").textContent = voiceHint();
  $("micLabel").textContent = "Talk to ZENO";
  $("mic").setAttribute("aria-label", "Talk to ZENO");
  $("inputHint").textContent = "Prefer typing? Enter to run · Shift + Enter for a new line";
} else {
  $("micLabel").textContent = "Voice unavailable";
  $("inputHint").textContent =
    "Voice recognition is not supported here. Type your request instead.";
}
$("mic").addEventListener("click", () => {
  if (desktopMode) {
    const mode = $("mode").value;
    const workspace = mode === "coding" ? $("codingWorkspace").value.trim() : undefined;
    if (mode === "coding" && !/^[A-Za-z]:[\\/][^"\r\n]+$/.test(workspace)) {
      notify("Enter the full project folder before speaking.");
      $("codingWorkspace").focus();
      return;
    }
    send({type: "listen", mode, workspace});
    return;
  }
  if (!recognition) return;
  if (recording) {
    recognition.stop();
    return;
  }
  window.speechSynthesis?.cancel();
  try {
    recognition.start();
  } catch {
    notify("Voice input is already starting.");
  }
});
function focusCommand() {
  view("workspace");
  $("command").focus();
  $("command").scrollIntoView({
    block: "center",
    behavior: $("motion").checked ? "instant" : "smooth",
  });
}
$("focusCommand").addEventListener("click", focusCommand);
document.addEventListener("keydown", (event) => {
  if (
    (event.ctrlKey || event.metaKey) &&
    event.key.toLowerCase() === "k" &&
    !$("auth").open &&
    !$("approval").open
  ) {
    event.preventDefault();
    focusCommand();
  }
});
$("workspaceDate").textContent = new Date().toLocaleDateString(undefined, {
  weekday: "long",
  month: "long",
  day: "numeric",
});
setInterval(() => {
  if (ready) send({ type: "get_telemetry" });
}, 10000);
window.addEventListener("pagehide", () => {
  clearTimeout(reconnectTimer);
  socket?.close();
  recognition?.abort();
});
icons();
if (desktopMode) {
  $("mode").value = "agent";
  const exitButton = document.createElement("button");
  exitButton.id = "exitDesktop";
  exitButton.className = "secondary";
  exitButton.textContent = "Exit ZENO";
  exitButton.addEventListener("click", () => send({type: "quit"}));
  document.querySelector(".header-actions").append(exitButton);
  const sendDraft = document.createElement("button");
  sendDraft.id = "sendReviewedDraft";
  sendDraft.className = "secondary";
  sendDraft.textContent = "Send reviewed draft";
  sendDraft.hidden = true;
  sendDraft.addEventListener("click", () => {
    sendDraft.disabled = true;
    send({type: "send_reviewed_draft", code: sendDraft.dataset.code});
  });
  $("taskMessage").after(sendDraft);
  const exitApproval = document.createElement("button");
  exitApproval.textContent = "Exit ZENO";
  exitApproval.className = "text-button";
  exitApproval.addEventListener("click", () => send({type: "quit"}));
  $("approvalStop").after(exitApproval);
  $("mode").querySelector('[value="command"]').remove();
  $("mode").add(new Option("Coding task · Codex", "coding"));
  const workspaceLabel = document.createElement("label");
  workspaceLabel.hidden = true;
  workspaceLabel.textContent = "Project folder (full path)";
  workspaceLabel.style.cssText = "display:none;margin:12px 0;font-size:13px;color:var(--muted)";
  const workspaceInput = document.createElement("input");
  workspaceInput.id = "codingWorkspace";
  workspaceInput.className = "workspace-input";
  workspaceInput.type = "text";
  workspaceInput.placeholder = "C:\\Users\\HP\\OneDrive\\Desktop\\etc";
  workspaceInput.style.cssText = "display:block;width:100%;margin-top:8px;padding:12px";
  workspaceLabel.append(workspaceInput);
  document.querySelector(".composer-top").after(workspaceLabel);
  $("mode").addEventListener("change", () => {
    workspaceLabel.hidden = $("mode").value !== "coding";
    workspaceLabel.style.display = workspaceLabel.hidden ? "none" : "block";
  });
  $("disconnect").querySelector("small").textContent = "Preferences";
  $("settingsDisconnect").closest(".setting").hidden = true;
  $("speech").closest(".setting").hidden = true;
  $("language").closest(".setting").hidden = true;
  $("activity").querySelector("h1").textContent = "Activity";
  $("preferences").querySelector("h1").textContent = "Preferences";
  const note = $("preferences").querySelector(".page-heading p");
  note.textContent = "Manage shortcuts, voice and microphone here. Reduced motion applies to the dashboard and island for this session.";
  document.querySelectorAll(".nav").forEach(item => {
    item.title = item.dataset.view === "workspace" ? "Home" : item.dataset.view === "access" ? "App access" :
      item.dataset.view[0].toUpperCase() + item.dataset.view.slice(1);
    item.setAttribute("aria-label",item.title);
  });
  $("desktopShortcut").addEventListener("focus", () => send({type: "shortcut_capture", active: true}));
  $("desktopShortcut").addEventListener("blur", () => send({type: "shortcut_capture", active: false}));
  $("desktopShortcut").addEventListener("keydown", (event) => {
    if (event.key === "Tab") return;
    event.preventDefault();
    if (["Control", "Alt", "Shift", "Meta"].includes(event.key)) return;
    if (event.metaKey) { notify("Choose a shortcut without the Windows key."); return; }
    const parts = [];
    if (event.ctrlKey) parts.push("Ctrl");
    if (event.altKey) parts.push("Alt");
    if (event.shiftKey) parts.push("Shift");
    parts.push(event.key === " " || event.code === "Space" ? "Space" :
      event.key.length === 1 ? event.key.toUpperCase() : event.key);
    $("desktopShortcut").value = parts.join("+");
  });
  $("clearShortcut").addEventListener("click", () => { $("desktopShortcut").value = ""; });
  $("saveDesktopSettings").addEventListener("click", () => {
    send({type: "save_desktop_settings", shortcut: $("desktopShortcut").value,
      spoken_replies: $("desktopSpoken").checked,
      microphone: $("desktopMicrophone").value === "default" ? null : Number($("desktopMicrophone").value),
      speech_language: $("speechLanguage").value, pause_seconds: Number($("desktopPause").value)});
  });
  $("quitDesktop").addEventListener("click", () => send({type: "quit"}));
  document.querySelector(".brand").addEventListener("click", (event) => {
    event.preventDefault();
    view("workspace");
  });
}
controls();
renderActivity();
connect();

$("settingsDisconnect").addEventListener("click", () =>
  $("disconnect").click(),
);

// Violet Swirl by Serafim. Both dashboard entry points use bundled artwork.
const systemReducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const swirl = document.querySelector(".workspace-swirl");
const swirlCanvas = swirl.querySelector("canvas");
const swirlPoster = swirl.querySelector("img");
const frames = new Image();
const paint = swirlCanvas.getContext("2d", {alpha: false});
let animationTimer = 0;
let animationStep = 0;
let scrollTimer = 0;
const themeHues = [266, 204, 165, 322];
let paletteTimer = 0;
let pointerFrame = 0;
let offsetX = 0, offsetY = 0;
function stillBackground() {
  return systemReducedMotion.matches || document.body.classList.contains("reduce-motion");
}
function updatePalette() {
  clearTimeout(paletteTimer);
  if (document.hidden || scrollTimer) return;
  const still = stillBackground();
  const phase = still ? 1 : Date.now() / 16000;
  const index = Math.floor(phase) % themeHues.length;
  const mix = Math.min(1, (phase % 1) * 4);
  const from = themeHues[(index + themeHues.length - 1) % themeHues.length];
  const delta = (themeHues[index] - from + 540) % 360 - 180;
  const hue = Math.round(from + delta * mix * mix * (3 - 2 * mix));
  document.body.style.setProperty("--ribbon-hue", hue);
  if (!still) paletteTimer = setTimeout(updatePalette, mix < 1 ? 125 : Math.ceil((1-phase%1)*16000));
}
function moveSwirl(x, y) {
  offsetX = x;
  offsetY = y;
  if (!pointerFrame) pointerFrame = requestAnimationFrame(() => {
    pointerFrame = 0;
    swirl.style.transform = 'translate(' + offsetX + 'px,' + offsetY + 'px)';
  });
}
document.addEventListener("pointermove", event => {
  if (!scrollTimer && event.pointerType !== "touch" && !stillBackground()) {
    moveSwirl((event.clientX / Math.max(1,innerWidth) - .5)*84,
               (event.clientY / Math.max(1,innerHeight) - .5)*64);
  }
}, {passive:true});
document.documentElement.addEventListener("pointerleave", () => moveSwirl(0, 0));
function syncBackground() {
  clearTimeout(animationTimer);
  animationTimer = 0;
  updatePalette();
  if (!paint || !frames.naturalWidth || document.hidden || stillBackground() || scrollTimer) return;
  drawSwirl();
}

// One small opaque drawing surface keeps video overlays out of the scrolling UI.
function drawSwirl() {
  const frame = animationStep < 60 ? animationStep : 118 - animationStep;
  const {width, height} = swirlCanvas;
  paint.drawImage(frames, frame % 8 * width, Math.floor(frame / 8) * height,
                  width, height, 0, 0, width, height);
  if (swirlCanvas.hidden) {
    swirlCanvas.hidden = false;
    swirlPoster.hidden = true;
  }
  animationStep = (animationStep + 1) % 118;
  animationTimer = setTimeout(drawSwirl, 50);
}

document.addEventListener("scroll", () => {
  clearTimeout(animationTimer);
  clearTimeout(paletteTimer);
  clearTimeout(scrollTimer);
  animationTimer = 0;
  scrollTimer = setTimeout(() => {
    scrollTimer = 0;
    syncBackground();
  }, 150);
}, {capture: true, passive: true});
frames.onload = syncBackground;
frames.src = swirlCanvas.dataset.frames;
document.addEventListener("visibilitychange", syncBackground);
let previousStill = stillBackground();
new MutationObserver(() => {
  const still = stillBackground();
  if (still !== previousStill) {
    previousStill = still;
    moveSwirl(0, 0);
    syncBackground();
  }
}).observe(document.body, {attributes:true, attributeFilter:["class"]});
systemReducedMotion.addEventListener("change", () => {
  $("motion").checked = systemReducedMotion.matches || storage.get("zeno_motion") === "true";
  document.body.classList.toggle("reduce-motion", $("motion").checked);
  if (desktopMode) send({type:"motion", reduced:$("motion").checked});
  updatePalette();
});
syncBackground();

let workflowSnapshot;
let promptedSetup = false;

function chooseRoutine() {
  const name = $("routineChoice").value;
  $("routineName").value = name;
  $("routineSteps").value = (workflowSnapshot?.routines[name] || []).join("\n");
  $("routineDelete").disabled = !name;
  routineFields();
}

function renderWorkflows(data) {
  if (!desktopMode) return;
  const previous = workflowSnapshot;
  workflowSnapshot = data;
  if (data.reusable) lastLaunch(JSON.parse(data.reusable));
  $("screenshotRule").value = data.screenshots;
  if (!previous || JSON.stringify(previous.routines) !== JSON.stringify(data.routines)) {
    drawShortcuts(data.routines);
    const select = $("routineChoice");
    const current = $("routineName").value.trim().toLowerCase() || select.value;
    select.replaceChildren(new Option("New routine", ""));
    for (const name of Object.keys(data.routines)) select.add(new Option(name, name));
    select.value = Object.hasOwn(data.routines, current) ? current : "";
    chooseRoutine();
  }
  $("setupDone").hidden = data.setup_seen;
  $("setupStatus").textContent = Object.entries({microphone:"Microphone", system:"System diagnostics", local_ai:"Local Ollama"})
    .map(([key, label]) => label + (data.access[key] ? " allowed" : " off")).join(" · ");
  const cleanup = $("cleanupSessions");
  cleanup.replaceChildren();
  for (const batch of data.batches) {
    const button = document.createElement("button");
    button.textContent = "Undo cleanup #" + batch.sequence + " (" + batch.count + " files)";
    button.onclick = () => run("undo cleanup " + batch.batch, "agent");
    cleanup.append(button);
  }
  $("nextReminder").textContent = data.reminder
    ? data.reminder.text + " · " + new Date(data.reminder.due * 1000).toLocaleString() : "";
  if (data.show_today) view("today");
  else if (data.show_activity) {
    view("activity");
    const latest = $("activityList").querySelector("details");
    if (latest) latest.open = true;
  }
  else if (!data.setup_seen && !promptedSetup) {
    promptedSetup = true;
    view("preferences");
    $("firstRunPanel").scrollIntoView({block:"start"});
  }
}

if (desktopMode) {
  const cleanup = document.createElement("div");
  cleanup.id = "cleanupSessions";
  const reminder = document.createElement("p");
  reminder.id = "nextReminder";
  $("activityList").before(reminder, cleanup);
  $("setupDone").onclick = () => { send({type:"finish_setup"}); view("workspace"); };
  $("setupAccess").onclick = () => view("access");
  function tryCommand(text) {
    view("workspace");
    run(text, "agent");
  }
  $("setupOffline").onclick = () => tryCommand("check battery");
  $("setupMic").onclick = () => tryCommand("test my microphone");
  $("setupModel").onclick = () => tryCommand("check local model setup");
  $("reviewDesktop").onclick = () => tryCommand("organize my desktop");
  $("screenshotRule").onchange = () => send({type:"screenshot_rule", value:$("screenshotRule").value});
  $("routineChoice").onchange = chooseRoutine;
  $("routineSave").onclick = () => {
    const name = $("routineName").value.trim().toLowerCase();
    const steps = $("routineSteps").value.split("\n").map(line => line.trim()).filter(Boolean);
    if (Object.hasOwn(workflowSnapshot?.routines || {},name) && name !== $("routineChoice").value) {
      $("routineStatus").textContent = "That name is taken. Choose another name or select the saved routine to edit it.";
      return;
    }
    send({type:"save_routine",name,steps});
  };
  $("routineDelete").onclick = () => send({type:"delete_routine", name:$("routineChoice").value});
  $("routineDry").onclick = () => routineRequest("dry_run");
  $("routineRun").onclick = () => routineRequest("run_reviewed");
}


let editingTask = null, taskSnapshot = "";
function taskRequest(op, item, values = {}) {
  if (op !== "list" && $("today").hasAttribute("aria-busy")) return;
  if (op !== "list") $("today").setAttribute("aria-busy", "true");
  send({type:"today", op, id:item?.id, revision:item?.revision, ...values});
}
function editTask(item, alarm = false) {
  editingTask = item;
  $("taskEditor").hidden = alarm;
  $("taskAlarm").hidden = !alarm;
  if (alarm) {
    $("alarmLabel").textContent = "Remind me about " + item.title;
    $("alarmTime").value = "";
  } else {
    $("todayTitle").value = item?.title || "";
    $("taskDate").value = item?.due || "";
    $("taskStep").value = item?.step || "";
  }
  const input = $(alarm ? "alarmTime" : "todayTitle");
  input.scrollIntoView({block:"center"});
  input.focus();
}
function closeTaskEditor() {
  $("taskEditor").hidden = $("taskAlarm").hidden = true;
  editingTask = null;
}
function taskElement(parent, tag, text, style = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = style;
  parent.append(el);
  return el;
}
function renderToday(data) {
  if (data.op !== "list") $("today").removeAttribute("aria-busy");
  const message = $("todayMessage");
  if (data.error) {
    message.textContent = data.error;
    return;
  }
  if (data.op !== "list") {
    clearPlan("Tasks changed. Plan again to see the latest schedule.");
    closeTaskEditor();
    message.textContent = data.op === "delete" ? "Task deleted." : "Saved task #" + data.changed + ".";
    if (data.op === "done") {
      const item = data.groups.Completed.find(t => t.id === data.changed);
      if (item) taskElement(message, "button", "Undo").onclick = () => taskRequest("reopen", item);
    }
    if (data.op === "reopen") message.textContent += " Use Remind to set a new alert.";
  }
  const snapshot = JSON.stringify([data.groups, data.reminders, data.alerts]);
  if (snapshot === taskSnapshot) return;
  taskSnapshot = snapshot;
  const groups = $("taskGroups");
  groups.replaceChildren();
  const due = data.groups.Overdue.length + data.groups.Today.length;
  $("todaySummary").textContent = due ? due + " due or overdue · " + data.groups.Later.length + " later" :
    "Nothing due today · " + data.groups.Later.length + " later";
  $("taskAlerts").textContent = data.alerts ? "Alerts require ZENO running and your PC awake." :
    "Desktop alerts are off. You can still review overdue tasks here.";
  for (const [label, items] of Object.entries(data.groups)) {
    if (!items.length) continue;
    taskElement(groups, "h2", label + " · " + items.length);
    for (const item of items) {
      const row = taskElement(groups, "article", "", "task-row " + label.toLowerCase());
      const body = taskElement(row, "div", "");
      taskElement(body, "strong", "#" + item.id + "  " + item.title);
      if (item.step) taskElement(body, "p", item.step);
      if (item.attached) taskElement(body, "p", item.note || "Note attached · Files access off");
      const detail = [];
      if (item.due) detail.push("Due " + item.due);
      if (item.remind_at) detail.push("Reminder " + new Date(item.remind_at*1000).toLocaleString());
      if (detail.length) taskElement(body, "p", detail.join(" · "));
      const buttons = taskElement(row, "div", "", "task-controls");
      const button = (text, fn, style) => taskElement(buttons, "button", text, style).onclick = fn;
      if (item.attached) button("Detach", () => taskRequest("detach", item));
      if (item.done) button("Reopen", () => taskRequest("reopen", item));
      else {
        button("Done", () => taskRequest("done", item), "primary");
        button("Edit", () => editTask(item));
        button("Attach", () => taskRequest("attach", item));
        if (item.attached || item.step) button("Resume", () => {
          view("workspace");
          run("resume task " + item.id, "agent");
        });
        button("Remind", () => editTask(item, true));
        if (item.remind_at) {
          button("Snooze 10 min", () => taskRequest("snooze", item));
          button("Dismiss", () => taskRequest("dismiss", item));
        }
      }
      button("Delete", () => {
        message.textContent = "Permanently delete task #" + item.id + "? ";
        taskElement(message, "button", "Delete permanently").onclick = () => taskRequest("delete", item);
        taskElement(message, "button", "Cancel").onclick = () => {message.textContent = "";};
        message.scrollIntoView({block:"nearest"});
      });
    }
  }
  if (data.reminders.length) taskElement(groups, "h2", "Other reminders");
  for (const r of data.reminders)
    taskElement(groups, "p", r.text + " · " + new Date(r.due*1000).toLocaleString());
  if (!groups.childElementCount) taskElement(groups, "p", "Add your first task or say “Add a task to finish the report tomorrow”.");
}
if (desktopMode) {
  $("taskNew").onclick = () => editTask(null);
  $("taskCancel").onclick = $("alarmCancel").onclick = closeTaskEditor;
  $("taskEditor").onsubmit = e => {
    e.preventDefault();
    taskRequest(editingTask ? "edit" : "add", editingTask, {title:$("todayTitle").value,
      due:$("taskDate").value, step:$("taskStep").value});
  };
  $("taskAlarm").onsubmit = e => {
    e.preventDefault();
    taskRequest("schedule", editingTask, {time:$("alarmTime").value});
  };
  setInterval(() => {
    if (!document.hidden && !$("today").hidden && ready) taskRequest("list");
  }, 15000);
}


let memoryItems = [];
function clearMemoryPanel() {
  memoryItems = [];
  $("memoryEditor").hidden = true;
  $("memoryValue").value = "";
  $("memoryKey").replaceChildren();
  $("memoryStatus").textContent = "";
}
function selectMemory() {
  $("memoryValue").value = memoryItems[$("memoryKey").selectedIndex]?.value || "";
  $("memoryDelete").textContent = "Delete";
}
function renderMemoryPanel(data) {
  if (data.error) {
    $("memoryStatus").textContent = data.error;
    return;
  }
  const old = memoryItems[$("memoryKey").selectedIndex];
  clearMemoryPanel();
  memoryItems = data.items;
  for (const item of memoryItems) {
    const group = item.category === "facts" ? "Fact" : "Preference";
    $("memoryKey").add(new Option(group + " · " + item.key));
  }
  const index = memoryItems.findIndex(i => i.category === old?.category && i.key === old.key);
  if (index >= 0) $("memoryKey").selectedIndex = index;
  $("memoryEditor").hidden = !memoryItems.length;
  selectMemory();
  $("memoryStatus").textContent = !memoryItems.length ? "No saved facts or preferences." :
    data.op === "list" ? "Choose a saved entry." : "Saved memories updated.";
}
if (desktopMode) {
  $("memoryShow").onclick = () => send({type:"review_memory"});
  $("memoryHide").onclick = clearMemoryPanel;
  $("memoryKey").onchange = selectMemory;
  function changeMemory(op) {
    const item = memoryItems[$("memoryKey").selectedIndex];
    if (item) send({type:"review_memory", op, key:item.key, category:item.category,
      previous:item.value, value:$("memoryValue").value});
  }
  $("memorySave").onclick = () => changeMemory("edit");
  $("memoryDelete").onclick = () => {
    if ($("memoryDelete").textContent === "Delete") $("memoryDelete").textContent = "Confirm deletion";
    else changeMemory("delete");
  };
}


let planExpiry;
function clearPlan(message = "Review your day with the sources enabled in App access.") {
  clearTimeout(planExpiry);
  $("planResults").replaceChildren();
  $("planStatus").textContent = message;
  send({type:"day_plan", mode:"clear"});
}
function loadPlan(mode) {
  $("planResults").replaceChildren();
  clearTimeout(planExpiry);
  $("planStatus").textContent = mode === "evening" ? "Reviewing unfinished tasks…" : "Checking enabled sources…";
  send({type:"day_plan", mode});
}
function reportSuggestions(root, data) {
  const choices = [...(data.tasks || []).map(t => "Task · " + t.title)];
  if (data.calendar?.status === "Updated")
    for (const event of data.calendar.rows) choices.push("Meeting · " + event.title);
  if (!choices.length) return;
  const panel = taskElement(root, "details", "");
  taskElement(panel, "summary", "Use items in a weekly report");
  const inputs = choices.map(title => {
    const label = taskElement(panel, "label", "", "task-row");
    const box = taskElement(label, "input", "");
    box.type = "checkbox";
    taskElement(label, "span", title);
    return box;
  });
  const copy = taskElement(panel, "button", "Copy selected titles to next steps");
  const message = taskElement(panel, "p", "");
  copy.onclick = () => {
    const selected = choices.filter((_, i) => inputs[i].checked).join("\n");
    if (!selected || selected.length > 4000) {
      message.textContent = "Choose at least one item and keep the total under 4,000 characters.";
      return;
    }
    if ($("reportNext").value || $("reportNext").disabled) {
      message.textContent = "Finish or clear your existing report first.";
      return;
    }
    showReport();
    $("reportNext").value = selected;
    reportState({});
  };
}
function showPlan(data) {
  const root = $("planResults");
  root.replaceChildren();
  const clock = seconds => new Date(seconds*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
  const heading = text => taskElement(root, "h2", text);
  const line = text => taskElement(root, "p", text);
  const note = data.count + " due or overdue · " + data.overdue + " overdue";
  $("planStatus").textContent = note + " · Reviewed " + clock(data.created);
  const expiry = Math.min(data.created, data.calendar?.checked || Infinity, data.mail?.checked || Infinity);
  clearTimeout(planExpiry);
  const midnight = new Date().setHours(24,0,0,0);
  planExpiry = setTimeout(() => clearPlan("Review expired. Refresh to check availability."),
    Math.max(0, Math.min(midnight, expiry*1000+300000)-Date.now()));
  if (data.mode === "evening") {
    heading("Carry over to tomorrow");
    line(data.count ? "Moving a task clears its old reminder. Set a new alert with Remind." : "Nothing due. Enjoy your evening.");
    for (const t of data.tasks) {
      const row = taskElement(root, "div", "", "task-row");
      taskElement(row, "strong", t.title);
      const move = taskElement(row, "button", "Move to tomorrow");
      move.onclick = () => taskRequest("tomorrow", t);
    }
    reportSuggestions(root, data);
    return;
  }
  if (data.mode === "morning") {
    heading("Start here");
    for (const task of data.tasks.slice(0,3)) line("#" + task.id + " · " + task.title);
    if (!data.count) line("No tasks due today.");
  }
  const source = s => s.status + (s.checked ? " " + clock(s.checked) : "");
  heading("Google Calendar · " + source(data.calendar));
  for (const e of data.calendar.rows)
    line((e.all_day ? "All day" : clock(e.start) + " – " + clock(e.end)) + " · " + e.title + (e.busy ? "" : " · Free"));
  if (data.calendar.status !== "Updated") line("Free time is unknown. Check Google Calendar in App access.");
  else {
    if (!data.calendar.rows.length) line("No events on your primary calendar today.");
    heading("Suggested focus time");
    line("Based on your primary calendar only. No events will be created.");
    for (const b of data.blocks) line(clock(b.start) + " – " + clock(b.end) + " · " + b.title);
    if (!data.blocks.length) line(data.count ? "No 30-minute openings left before 18:00." : "Add a task due today to see suggestions.");
  }
  heading("Gmail follow-ups · " + source(data.mail));
  if (data.mail.status === "Updated" && !data.mail.rows.length) line("No suggestions among the messages checked.");
  for (const item of data.mail.rows) {
    const row = taskElement(root, "article", "", "task-row");
    const text = taskElement(row, "div", "");
    taskElement(text, "strong", item.subject);
    taskElement(text, "p", item.sender + " · " + item.reason);
    const controls = taskElement(row, "div", "", "task-controls");
    for (const [mode,label] of [["open","Open Gmail"],["save","Add task"]]) {
      taskElement(controls,"button",label).onclick = () => send({type:"day_plan", mode, key:item.key});
    }
  }
  reportSuggestions(root, data);
}
if (desktopMode) {
  $("planDay").onclick = () => loadPlan("plan");
  $("morningPlan").onclick = () => loadPlan("morning");
  $("eveningPlan").onclick = () => loadPlan("evening");
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && !$("today").hidden) clearPlan();
  });
}


function askAssist(op, values = {}) {
  if (op !== "clear" && $("assist").hasAttribute("aria-busy")) return;
  $("assist").setAttribute("aria-busy", "true");
  $("assistStatus").textContent = "Working…";
  if (op === "read" || op === "apply") $("assistStatus").textContent =
    "Switch to the selected text within 4 seconds. Clear session to cancel.";
  send({type:"assist", op, ...values});
}
function renderAssist(data) {
  if (data.show) view("assist");
  if (data.clear || data.image) {
    $("regionImage").hidden = $("transcribeRegion").hidden = !data.image;
    if (data.image) $("regionImage").src = "data:image/png;base64," + data.image;
    else $("regionImage").removeAttribute("src");
  }
  $("passage").readOnly = false;
  if (data.clear) {
    $("passage").value = $("assistPreview").value = $("targetLanguage").value = "";
    $("applyPreview").hidden = true;
  }
  if (data.passage) $("passage").value = data.passage;
  if (data.preview) {
    $("assistPreview").value = data.preview;
    $("applyPreview").hidden = !data.canApply;
  }
  $("assist").removeAttribute("aria-busy");
  $("assistStatus").textContent = data.error || data.message || "";
  if (data.clear) $("findPassage").reset();
  if (data.clear || "folder" in data) {
    $("folderName").textContent = data.folder || "No folder selected";
    $("fileHits").replaceChildren();
  }
  if (data.rows) {
    $("fileHits").replaceChildren();
    $("assistStatus").textContent = data.rows.length + " matches" +
      (data.partial ? " · Limit reached. Choose a smaller folder." : "") +
      (data.skipped ? " · Incomplete reads: " + data.skipped : "");
    for (const row of data.rows) {
      const hit = taskElement($("fileHits"),"article","");
      taskElement(hit,"strong",row.path);
      taskElement(hit,"p",row.modified + (row.page ? " · Page " + row.page : ""));
      if (row.excerpt) taskElement(hit,"blockquote",row.excerpt);
      if (row.reportId && desktopMode) {
        const report = taskElement(hit,"button","Use in weekly report");
        report.type = "button";
        report.onclick = () => {
          if ($("assist").hasAttribute("aria-busy") || reportFields().some(field => field.disabled || field.value.trim())) {
            return notify("Finish the search or clear the current report first.");
          }
          // Send the selection before changing views clears the Assist session.
          reportRequest("result", row.reportId);
          showReport();
        };
      }
      if (row.excerpt) {
        const use = taskElement(hit,"button","Use excerpt");
        use.type = "button";
        use.onclick = () => {
          if ($("assist").hasAttribute("aria-busy")) return;
          $("passage").value = row.excerpt;
          $("passage").oninput();
          $("passage").focus();
        };
      }
    }
  }
}
if (desktopMode) {
  $("assistClear").onclick = () => askAssist("clear");
  $("passage").oninput = () => {
    $("applyPreview").hidden = true;
    $("assistPreview").value = "";
  };
  for (const op of ["pick","transcribe","read","apply","explain","rewrite","professional","translate"]) {
    const id = {pick:"pickRegion",transcribe:"transcribeRegion",read:"readSelection",apply:"applyPreview"}[op] || op;
    $(id).onclick = () => {
      if ($("assist").hasAttribute("aria-busy")) return;
      if (op !== "apply") $("passage").oninput();
      if (op === "pick" || op === "transcribe") {
        $("regionImage").hidden = $("transcribeRegion").hidden = true;
        $("regionImage").removeAttribute("src");
      }
      $("applyPreview").hidden = true;
      $("passage").readOnly = true;
      askAssist(op, {text:$("passage").value,language:$("targetLanguage").value});
    };
  }
  $("assistFolder").onclick = () => askAssist("folder");
  $("findPassage").onsubmit = e => {
    e.preventDefault();
    if ($("assist").hasAttribute("aria-busy")) return;
    $("fileHits").replaceChildren();
    askAssist("search",{query:$("phrase").value,since:$("modifiedFrom").value,until:$("modifiedTo").value});
  };
}


let recorded = null, lastSteps = [];
function clearRoutinePreview() {
  $("routineRun").disabled = $("routinePreview").hidden = true;
  $("routinePreview").textContent = "";
}
function routineFields() {
  clearRoutinePreview();
  const list = $("launchList");
  list.replaceChildren();
  const lines = $("routineSteps").value.split("\n").filter(x=>x.trim());
  lines.forEach((line,i)=>{
    const item = taskElement(list,"li","");
    taskElement(item,"span",displayStep(line));
    const remove = taskElement(item,"button","Remove");
    remove.setAttribute("aria-label","Remove step " + (i+1));
    remove.onclick = () => {
      lines.splice(i,1);
      $("routineSteps").value = lines.join("\n");
      routineFields();
    };
  });
  $("routineDry").disabled = !$("routineChoice").value;
  $("routineDelete").hidden = $("routineDry").hidden = !$("routineChoice").value;
  const inputs = $("routineInputs");
  inputs.replaceChildren();
  const names = [...$("routineSteps").value.matchAll(/\{([a-z][a-z0-9_]{0,29})\}/g)].map(m => m[1]);
  for (const name of new Set(names)) {
    const field = taskElement(taskElement(inputs,"label",name),"input","");
    field.name = name;
    field.maxLength = 80;
    field.oninput = clearRoutinePreview;
  }
}
function routineRequest(type) {
  clearRoutinePreview();
  const values = Object.fromEntries([...$("routineInputs").querySelectorAll("input")].map(el=>[el.name,el.value.trim()]));
  send({type, name:$("routineName").value.trim().toLowerCase(), values,
    steps:$("routineSteps").value.split("\n").map(x=>x.trim()).filter(Boolean)});
}
function lastLaunch(steps) {
  lastSteps = steps;
  $("useLastRoutine").disabled = !steps.length;
  $("saveLastLaunch").hidden = !steps.length;
}
function importRoutine(steps, proposed="") {
  view("shortcuts");
  $("routineChoice").value = "";
  chooseRoutine();
  let base = proposed || steps.map(displayStep).join(" and ").replace(/[^\w -]/g,"").slice(0,54).trim() || "New routine";
  let name = base, count = 2;
  while (Object.hasOwn(workflowSnapshot?.routines || {},name.toLowerCase())) name = base+" "+count++;
  $("routineName").value = name;
  $("routineSteps").value = steps.join("\n");
  routineFields();
  $("routineName").select();
  $("routineStatus").textContent = "Check the name and steps, then save. Runs only on request.";
}
function stopRecording() {
  if (!recorded) return;
  const steps = recorded;
  recorded = null;
  $("stopRecording").hidden = true;
  $("recordRoutine").textContent = "Start recording";
  if (steps.length) importRoutine(steps);
  else $("routineStatus").textContent = "Recording stopped. No supported launches captured.";
}
function routineEvent(data) {
  switch (data.type) {
    case "routine_saved":
      clearRoutinePreview();
      $("routineStatus").textContent = "Saved. Find it on Home or say “Run routine " + data.name + "”.";
      break;
    case "routine_preview":
      $("routineStatus").textContent = "Preview only. Normal app permissions and approvals still apply.";
      $("routinePreview").textContent = data.lines.map((line,i)=>(i+1)+". "+line).join("\n");
      $("routinePreview").hidden = $("routineRun").disabled = false;
      $("routineRun").scrollIntoView({block:"nearest"});
      break;
    case "routine_started":
      clearRoutinePreview();
      view("workspace");
      break;
    case "routine_capture":
      lastLaunch(data.steps);
      if (recorded) {
        if (recorded.length + data.steps.length > 12) {
          stopRecording();
          notify("Limit reached. The last group was excluded.");
          return;
        }
        recorded.push(...data.steps);
        $("stopRecording").textContent = "Recording launches ("+recorded.length+") · Stop";
      }
      break;
    case "routine_stop":
      clearRoutinePreview();
      stopRecording();
      break;
  }
}
if (desktopMode) {
  const stop = taskElement(document.body,"button","Recording launches · Stop");
  stop.id = "stopRecording";
  stop.hidden = true;
  stop.onclick = stopRecording;
  $("recordRoutine").onclick = () => {
    if (recorded) return stopRecording();
    recorded = [];
    stop.textContent = "Recording launches (0) · Stop";
    stop.hidden = false;
    $("recordRoutine").textContent = "Stop recording";
    view("workspace");
  };
  $("useLastRoutine").onclick = () => importRoutine(lastSteps);
  $("routineName").oninput = clearRoutinePreview;
  $("routineSteps").oninput = routineFields;
}


function reportFields() {
  return [$("reportLabel"), $("reportDone"), $("reportNext"), $("productFirst"), $("productSecond")];
}
function reportBusy(busy) {
  for (const field of reportFields()) field.disabled = busy;
  $("compareProducts").disabled = $("reportDry").disabled = busy;
  $("reportNotes").disabled = busy;
  $("reportWrite").disabled = true;
  $("reportStop").hidden = !busy;
}
function reportState(data) {
  reportBusy(false);
  if (data.clear) for (const field of reportFields()) field.value = "";
  if (data.clear) $("reportFiles").textContent = "Select up to five TXT or Markdown notes, or fill in both sections below.";
  if (data.notes) {
    $("reportFiles").textContent = "Review suggestions from " + data.notes.join(", ") + ". Fill in any missing details.";
    $("reportDone").value = data.done;
    $("reportNext").value = data.next;
  }
  $("reportText").textContent = data.preview || data.draft || data.comparison || "";
  $("reportText").hidden = !$("reportText").textContent;
  $("reportWrite").disabled = !data.preview;
  $("reportStatus").textContent = data.error || (data.comparison ? "Page metadata · Check prices against both sources." :
    data.preview ? "Preview only · " + data.path :
    data.draft ? "Verified · Review draft below. Nothing sent. " + data.path : "");
}
function reportRequest(op, id) {
  if (op !== "clear" && op !== "stop") {
    reportBusy(true);
    $("reportStatus").textContent = "Working…";
  }
  send({type:"report",op,id,label:$("reportLabel").value,done:$("reportDone").value,next:$("reportNext").value,
    urls:[$("productFirst").value.trim(),$("productSecond").value.trim()]});
}
if (desktopMode) {
  for (const field of reportFields()) field.oninput = () => reportState({});
  $("reportDry").onclick = () => reportRequest("preview");
  $("reportNotes").onclick = () => reportRequest("notes");
  $("compareProducts").onclick = () => reportRequest("compare");
  $("reportWrite").onclick = () => reportRequest("write");
  $("reportStop").onclick = () => reportRequest("stop");
  $("reportClear").onclick = () => reportRequest("clear");
}

function displayStep(line) {
  return line.replace(/^open https:\/\/mail\.google\.com\/?$/i,"Open Gmail")
             .replace(/^open /i,"Open ");
}
function drawShortcuts(routines) {
  for (const target of ["shortcutShelf","homeSaved"]) {
    const area = $(target);
    area.replaceChildren();
    for (const [name, lines] of Object.entries(routines)) {
      const button = taskElement(area,"button",name);
      button.title = lines.map(displayStep).join("\n");
      button.onclick = () => {
        view("shortcuts");
        $("routineChoice").value = name;
        chooseRoutine();
        if ($("routineInputs").firstChild) $("routineInputs").querySelector("input").focus();
        else routineRequest("dry_run");
      };
    }
  }
}
function showReport() {
  view("shortcuts");
  $("reportLabel").focus({preventScroll:true});
  $("reportPanel").scrollIntoView({block:"start"});
}
function shortcutOffer(data) {
  if (data.target === "routine") importRoutine(data.steps,data.name);
  if (data.target === "report") showReport();
  if (data.target === "search") {
    view("assist");
    $("phrase").value = data.query;
    $("fileHits").replaceChildren();
    $("assistFolder").focus();
  }
  if (data.target === "permission") {
    view("workspace");
    const area = $("quickPermission");
    area.dataset.feature = data.feature;
    area.replaceChildren();
    taskElement(area,"p","Enable "+data.label+" to launch or close apps in this group? This stays on until disabled in App access.");
    taskElement(area,"button","Enable "+data.label).onclick = () =>
      send({type:"set_app_access",feature:data.feature,enabled:true});
    taskElement(area,"button","Dismiss").onclick = () => area.replaceChildren();
    area.scrollIntoView({block:"nearest"});
  }
}
if (desktopMode) {
  for (const [label,step] of [["Notepad","open Notepad"],["Calculator","open Calculator"],
      ["Gmail","open Gmail"],["Documents","open folder Documents"],["Chrome","open Chrome"]]) {
    taskElement($("launchPicker"),"button","+ "+label).onclick = () => {
      const old = $("routineSteps").value.trim();
      $("routineSteps").value = old ? old+"\n"+step : step;
      routineFields();
      if (!$("routineName").value.trim()) $("routineName").value = "Open "+label;
    };
  }
  const quick = document.querySelector("#workspace .suggestions");
  quick.replaceChildren();
  quick.className = "homeShortcuts";
  const tools = taskElement(quick,"div","","routineActions");
  const save = taskElement(tools,"button","Save for later","primary");
  save.id = "saveLastLaunch";
  save.hidden = true;
  save.onclick = () => importRoutine(lastSteps);
  const saved = taskElement(tools,"button","Saved actions");
  saved.id = "savedActions";
  saved.onclick = () => view("shortcuts");
  taskElement(tools,"button","Weekly report").onclick = showReport;
  taskElement(tools,"button","Find a file").onclick = () => {
    view("assist");
    $("assistFolder").focus();
    $("findPassage").scrollIntoView({block:"start"});
  };
  taskElement(quick,"div","","routineActions").id = "homeSaved";
  taskElement(quick,"div","","routineActions").id = "quickPermission";
}
