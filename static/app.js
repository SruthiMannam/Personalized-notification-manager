const categories = ["University", "Email", "Calendar", "Team messages", "Social media", "Shopping", "News", "Banking", "Other"];
const priorityMeta = {
  High: { label: "Popup interruption", delivery: "Popup", className: "high" },
  Medium: { label: "Short sound", delivery: "Sound", className: "medium" },
  Low: { label: "Silent inbox", delivery: "Silent", className: "low" }
};
let audioContext;
let toastTimer;
const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) }
  });
  let payload = {};
  try { payload = await response.json(); } catch (_) { /* non-JSON response */ }
  if (!response.ok) throw new Error(payload.detail || `Request failed (${response.status})`);
  return payload;
}

function showToast(message, isError = false) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 3000);
}

function switchTab(name) {
  document.querySelectorAll(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.tab === name));
  document.querySelectorAll(".page").forEach(page => page.classList.toggle("active", page.id === name));
  const titles = { dashboard: "Overview", inbox: "Notification inbox", settings: "Priority settings", demo: "Try a notification", integrations: "Integrations" };
  $("pageTitle").textContent = titles[name] || "Overview";
  if (name === "inbox") refreshInbox();
  if (name === "dashboard") refreshDashboard();
}
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => switchTab(button.dataset.tab)));

function playShortSound() {
  try {
    audioContext = audioContext || new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === "suspended") audioContext.resume();
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.connect(gain); gain.connect(audioContext.destination);
    oscillator.frequency.value = 660;
    gain.gain.setValueAtTime(0.0001, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.10, audioContext.currentTime + 0.025);
    gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + 0.22);
    oscillator.start(); oscillator.stop(audioContext.currentTime + 0.24);
  } catch (error) { console.warn("Browser audio is unavailable", error); }
}

async function enableBrowser() {
  if (!("Notification" in window)) {
    $("browserResult").textContent = "This browser does not support desktop notifications.";
    return;
  }
  const permission = await Notification.requestPermission();
  $("browserResult").textContent = `Browser notification permission: ${permission}.`;
  showToast(`Browser notification permission: ${permission}`);
}

function populateCategorySelects() {
  ["category", "categoryFilter"].forEach(id => {
    const select = $(id);
    if (!select) return;
    const keep = select.value;
    select.innerHTML = id === "categoryFilter" ? '<option value="">All categories</option>' : "";
    categories.forEach(category => {
      const option = document.createElement("option");
      option.value = category; option.textContent = category;
      select.append(option);
    });
    if (keep) select.value = keep;
  });
}

async function loadSettings() {
  const settings = await api("/api/settings");
  const container = $("settingsList");
  container.replaceChildren();
  categories.forEach(category => {
    const priority = settings[category] || "Medium";
    const card = document.createElement("article");
    card.className = "setting-card";
    const top = document.createElement("div"); top.className = "setting-card-top";
    const name = document.createElement("div");
    const heading = document.createElement("strong"); heading.textContent = category;
    const detail = document.createElement("small"); detail.textContent = `Currently delivered as: ${priorityMeta[priority].label}`;
    name.append(heading, detail);
    const icon = document.createElement("span"); icon.className = `category-mark ${priorityMeta[priority].className}`; icon.textContent = category.slice(0, 1).toUpperCase();
    top.append(name, icon);
    const select = document.createElement("select"); select.setAttribute("aria-label", `Priority for ${category}`);
    ["High", "Medium", "Low"].forEach(value => {
      const option = document.createElement("option"); option.value = value; option.textContent = `${value} · ${priorityMeta[value].delivery}`;
      option.selected = value === priority; select.append(option);
    });
    select.addEventListener("change", async () => {
      select.disabled = true;
      try {
        const result = await api(`/api/settings/${encodeURIComponent(category)}`, { method: "PUT", body: JSON.stringify({ priority: select.value }) });
        detail.textContent = `Currently delivered as: ${priorityMeta[result.priority].label}`;
        icon.className = `category-mark ${priorityMeta[result.priority].className}`;
        showToast(`${category} is now ${result.priority.toLowerCase()} priority.`);
      } catch (error) {
        showToast(error.message, true); select.value = priority;
      } finally { select.disabled = false; }
    });
    card.append(top, select);
    container.append(card);
  });
}

function makeNotificationCard(item, options = {}) {
  const card = document.createElement("article");
  card.className = `notification-card ${item.read ? "is-read" : ""}`;
  const marker = document.createElement("span"); marker.className = `priority-marker ${priorityMeta[item.priority]?.className || "low"}`;
  const body = document.createElement("div"); body.className = "notification-body";
  const heading = document.createElement("div"); heading.className = "notification-heading";
  const title = document.createElement("strong"); title.textContent = item.title;
  const pill = document.createElement("span"); pill.className = `priority-pill ${priorityMeta[item.priority]?.className || "low"}`;
  pill.textContent = `${item.priority} · ${priorityMeta[item.priority]?.delivery || item.delivery}`;
  heading.append(title, pill);
  const message = document.createElement("p"); message.textContent = item.message;
  const meta = document.createElement("div"); meta.className = "notification-meta";
  const date = new Date(item.created_at);
  meta.textContent = `${item.category}  ·  ${item.source}  ·  ${Number.isNaN(date.getTime()) ? item.created_at : date.toLocaleString()}${item.simulated ? "  ·  Demo" : ""}`;
  body.append(heading, message, meta);
  card.append(marker, body);
  if (options.actions) {
    const actions = document.createElement("div"); actions.className = "notification-actions";
    if (!item.read) {
      const readButton = document.createElement("button"); readButton.className = "small-action"; readButton.textContent = "Mark read";
      readButton.addEventListener("click", () => markRead(item.id)); actions.append(readButton);
    }
    const feedback = document.createElement("div"); feedback.className = "feedback-control";
    const select = document.createElement("select"); select.setAttribute("aria-label", `Correct priority for ${item.title}`);
    ["High", "Medium", "Low"].forEach(value => {
      const option = document.createElement("option"); option.value = value; option.textContent = value; option.selected = value === item.priority; select.append(option);
    });
    const updateLabel = document.createElement("label"); updateLabel.className = "update-rule-label";
    const checkbox = document.createElement("input"); checkbox.type = "checkbox";
    updateLabel.append(checkbox, document.createTextNode("Update category setting"));
    const feedbackButton = document.createElement("button"); feedbackButton.className = "small-action feedback-button"; feedbackButton.textContent = "Submit feedback";
    feedbackButton.addEventListener("click", async () => {
      if (select.value === item.priority && !checkbox.checked) { showToast("Choose a different priority or update the category setting.", true); return; }
      feedbackButton.disabled = true;
      try {
        await api(`/api/notifications/${item.id}/feedback`, { method: "POST", body: JSON.stringify({ corrected_priority: select.value, update_preference: checkbox.checked }) });
        showToast(checkbox.checked ? "Feedback saved and category preference updated." : "Your feedback has been saved.");
        await refreshAll();
      } catch (error) { showToast(error.message, true); }
      finally { feedbackButton.disabled = false; }
    });
    feedback.append(select, updateLabel, feedbackButton); actions.append(feedback);
    card.append(actions);
  }
  return card;
}

async function refreshDashboard() {
  const [items, stats] = await Promise.all([api("/api/notifications?limit=5"), api("/api/stats")]);
  $("totalCount").textContent = stats.total;
  $("highCount").textContent = stats.High;
  $("mediumCount").textContent = stats.Medium;
  $("lowCount").textContent = stats.Low;
  $("unreadBadge").textContent = stats.unread;
  $("lastUpdated").textContent = `Updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
  const recent = $("recentNotifications"); recent.replaceChildren();
  if (!items.length) recent.innerHTML = '<div class="empty-state">No notifications yet. Try sending a sample notification.</div>';
  else items.forEach(item => recent.append(makeNotificationCard(item)));
  const breakdown = $("breakdown"); breakdown.replaceChildren();
  ["High", "Medium", "Low"].forEach(priority => {
    const count = stats[priority] || 0;
    const row = document.createElement("div"); row.className = "breakdown-row";
    const label = document.createElement("div"); label.className = "breakdown-label";
    const dot = document.createElement("span"); dot.className = `breakdown-dot ${priorityMeta[priority].className}`;
    const name = document.createElement("strong"); name.textContent = priority;
    const value = document.createElement("b"); value.textContent = count;
    label.append(dot, name); row.append(label, value);
    const track = document.createElement("div"); track.className = "bar-track";
    const bar = document.createElement("div"); bar.className = `bar-fill ${priorityMeta[priority].className}`;
    bar.style.width = `${stats.total ? (count / stats.total) * 100 : 0}%`;
    track.append(bar); breakdown.append(row, track);
  });
}

async function refreshInbox() {
  const params = new URLSearchParams({ limit: "250" });
  if ($("searchInput").value.trim()) params.set("search", $("searchInput").value.trim());
  if ($("priorityFilter").value) params.set("priority", $("priorityFilter").value);
  if ($("categoryFilter").value) params.set("category", $("categoryFilter").value);
  if ($("unreadFilter").checked) params.set("unread_only", "true");
  const [items, stats] = await Promise.all([api(`/api/notifications?${params}`), api("/api/stats")]);
  const container = $("inboxNotifications"); container.replaceChildren();
  $("inboxSummary").textContent = `${items.length} shown · ${stats.unread} unread · ${stats.total} total`;
  if (!items.length) container.innerHTML = '<div class="empty-state">No notifications match these filters.</div>';
  else items.forEach(item => container.append(makeNotificationCard(item, { actions: true })));
  $("unreadBadge").textContent = stats.unread;
}

async function markRead(id) {
  try { await api(`/api/notifications/${id}/read`, { method: "POST" }); await refreshAll(); if ($("inbox").classList.contains("active")) await refreshInbox(); }
  catch (error) { showToast(error.message, true); }
}

async function clearInbox() {
  if (!confirm("Delete all notification history and feedback? This cannot be undone.")) return;
  try { await api("/api/notifications", { method: "DELETE" }); await refreshAll(); showToast("Notification history cleared."); }
  catch (error) { showToast(error.message, true); }
}

async function sendDemo(event) {
  if (event) event.preventDefault();
  const payload = { source: $("source").value.trim(), category: $("category").value, title: $("title").value.trim(), message: $("message").value.trim(), simulated: true };
  const button = $("demoForm").querySelector("button[type=submit]"); button.disabled = true;
  try {
    const result = await api("/api/notifications", { method: "POST", body: JSON.stringify(payload) });
    const deliveryText = `${result.priority} priority · ${priorityMeta[result.priority].label}`;
    $("result").textContent = `Saved successfully: ${deliveryText}.`;
    if (result.delivery === "popup" && "Notification" in window && Notification.permission === "granted") new Notification(payload.title, { body: payload.message });
    if (result.delivery === "sound") playShortSound();
    showToast(`Notification delivered using ${result.priority.toLowerCase()} priority.`);
    await refreshAll();
  } catch (error) { $("result").textContent = error.message; showToast(error.message, true); }
  finally { button.disabled = false; }
}

function fill(category, title, message) {
  $("category").value = category; $("source").value = category;
  $("title").value = title; $("message").value = message;
  switchTab("demo");
}

async function seed() {
  try { const result = await api("/api/demo/seed", { method: "POST" }); await refreshAll(); $("result").textContent = `${result.created} fictional demo notifications added using your current settings.`; showToast("Demo examples added."); }
  catch (error) { showToast(error.message, true); }
}

async function pollGoogle() {
  $("googleResult").textContent = "Connecting to Google services...";
  try { const result = await api("/api/integrations/google/poll", { method: "POST" }); $("googleResult").textContent = `Imported ${result.imported} items (${result.gmail_messages} emails, ${result.calendar_events} calendar events).`; await refreshAll(); }
  catch (error) { $("googleResult").textContent = error.message; }
}

async function copyWebhook() {
  const example = `curl -X POST http://127.0.0.1:8000/api/webhook -H 'Content-Type: application/json' -d '{"source":"My App","category":"University","title":"Deadline","message":"Due tonight"}'`;
  try { await navigator.clipboard.writeText(example); $("copyResult").textContent = "Example cURL request copied."; }
  catch (_) { $("copyResult").textContent = example; }
}

async function refreshAll() {
  try { await Promise.all([refreshDashboard(), refreshInbox()]); }
  catch (error) { showToast(`Could not refresh data: ${error.message}`, true); }
}

let searchDebounce;
["searchInput", "priorityFilter", "categoryFilter", "unreadFilter"].forEach(id => {
  $(id).addEventListener(id === "searchInput" ? "input" : "change", () => {
    clearTimeout(searchDebounce); searchDebounce = setTimeout(refreshInbox, id === "searchInput" ? 250 : 0);
  });
});
$("demoForm").addEventListener("submit", sendDemo);

async function initialize() {
  populateCategorySelects();
  try {
    await api("/api/health");
    await loadSettings();
    await refreshAll();
  } catch (error) { showToast(`Application connection error: ${error.message}`, true); }
}
initialize();
