const chatWindow = document.getElementById("chat-window");
const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const typingIndicator = document.getElementById("typing");
const logsList = document.getElementById("logs-list");
const refreshLogsButton = document.getElementById("refresh-logs");
const statusPill = document.getElementById("status-pill");
const dbPill = document.getElementById("db-pill");
const agentStatus = document.getElementById("agent-status");
const onboardingOverlay = document.getElementById("onboarding-overlay");
const onboardingForm = document.getElementById("onboarding-form");
const userIdInput = document.getElementById("user-id-input");
const onboardingError = document.getElementById("onboarding-error");
const currentUserId = document.getElementById("current-user-id");
const changeUserButton = document.getElementById("change-user-button");

const USER_ID_KEY = "lifelog_user_id";
const USER_ID_PATTERN = /^[a-zA-Z0-9_-]{1,32}$/;
let appInitialized = false;
let welcomeMessageShown = false;

const views = {
    chat: document.getElementById("view-chat"),
    logs: document.getElementById("view-logs"),
    insights: document.getElementById("view-insights"),
    settings: document.getElementById("view-settings"),
    help: document.getElementById("view-help"),
};

function setText(id, value) {
    const node = document.getElementById(id);
    if (node) node.textContent = value;
}

function setPill(pill, text, isGood) {
    if (!pill) return;
    pill.textContent = text;
    pill.classList.toggle("good", Boolean(isGood));
    pill.classList.toggle("bad", !isGood);
}

function getUserId() {
    const value = localStorage.getItem(USER_ID_KEY);
    if (!value) return null;
    const trimmed = value.trim();
    return isValidUserId(trimmed) ? trimmed : null;
}

function isValidUserId(value) {
    return USER_ID_PATTERN.test(value);
}

function showOnboarding() {
    if (!onboardingOverlay) return;
    onboardingOverlay.classList.add("visible");
    onboardingOverlay.setAttribute("aria-hidden", "false");
    if (userIdInput) {
        userIdInput.value = getUserId() || "";
        userIdInput.focus();
    }
}

function hideOnboarding() {
    if (!onboardingOverlay) return;
    onboardingOverlay.classList.remove("visible");
    onboardingOverlay.setAttribute("aria-hidden", "true");
}

function initializeApp() {
    const userId = getUserId();
    if (!userId) {
        showOnboarding();
        return;
    }

    showWelcomeMessage(userId);
    updateIdentitySettings();
    checkHealth();
    loadInsights();
    appInitialized = true;
}

function showWelcomeMessage(userId) {
    if (welcomeMessageShown) return;
    appendMessage(`Welcome back, ${userId}! How can I help you today?`, "agent");
    welcomeMessageShown = true;
}

function updateIdentitySettings() {
    if (currentUserId) currentUserId.textContent = getUserId() || "Not set";
}

function activateView(name) {
    const next = views[name] ? name : "chat";

    Object.entries(views).forEach(([viewName, node]) => {
        node.classList.toggle("active", viewName === next);
    });

    document.querySelectorAll("[data-view-button]").forEach((button) => {
        button.classList.toggle("active", button.dataset.viewButton === next);
    });

    if (next === "logs") loadLogs();
    if (next === "insights") loadInsights();
    if (next === "settings") {
        updateIdentitySettings();
        checkHealth();
    }
    if (next === "chat") messageInput.focus();
}

document.querySelectorAll("[data-view-button]").forEach((button) => {
    button.addEventListener("click", () => activateView(button.dataset.viewButton));
});

document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
        activateView("chat");
        messageInput.value = button.dataset.prompt;
        messageInput.focus();
    });
});

if (refreshLogsButton) {
    refreshLogsButton.addEventListener("click", loadLogs);
}

if (onboardingForm) {
    onboardingForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const value = (userIdInput ? userIdInput.value : "").trim();

        if (!isValidUserId(value)) {
            if (onboardingError) {
                onboardingError.textContent = "Use 1-32 letters, numbers, underscores, or hyphens.";
            }
            if (userIdInput) userIdInput.focus();
            return;
        }

        localStorage.setItem(USER_ID_KEY, value);
        if (onboardingError) onboardingError.textContent = "";
        hideOnboarding();
        initializeApp();
    });
}

if (changeUserButton) {
    changeUserButton.addEventListener("click", () => {
        localStorage.removeItem(USER_ID_KEY);
        welcomeMessageShown = false;
        updateIdentitySettings();
        showOnboarding();
    });
}

async function checkHealth() {
    try {
        const response = await fetch("/health");
        const data = await response.json();
        const dbConnected = data.db === "connected";

        setPill(statusPill, "Online", true);
        setPill(dbPill, dbConnected ? "Connected" : "Unavailable", dbConnected);
        if (agentStatus) {
            agentStatus.textContent = dbConnected
                ? "The Flask app is online and MongoDB responded to the health check."
                : "The Flask app is online, but MongoDB did not respond to the health check.";
        }
    } catch (error) {
        setPill(statusPill, "Offline", false);
        setPill(dbPill, "Unknown", false);
        if (agentStatus) agentStatus.textContent = "Health check failed.";
    }
}

function renderMarkdown(text) {
    let html = escapeHtml(text);
    // Convert **bold** to <strong>
    html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    // Convert *italic* to <em>
    html = html.replace(/(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)/g, "<em>$1</em>");
    // Convert newlines to <br>
    html = html.replace(/\n/g, "<br>");
    return html;
}

function appendMessage(text, type) {
    const row = document.createElement("div");
    row.className = `message-row ${type === "user" ? "user-row" : "agent-row"}`;

    if (type !== "user") {
        const meta = document.createElement("div");
        meta.className = "message-meta";

        const avatar = document.createElement("span");
        avatar.className = "agent-avatar";
        avatar.textContent = "✚";

        const label = document.createElement("span");
        label.textContent = "LifeLog AI";

        meta.append(avatar, label);
        row.appendChild(meta);
    }

    const div = document.createElement("div");
    div.className = `message ${type === "user" ? "user-message" : "agent-message"}`;
    div.innerHTML = renderMarkdown(text);
    row.appendChild(div);

    chatWindow.insertBefore(row, typingIndicator);
    scrollToBottom();
}

function scrollToBottom() {
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const userId = getUserId();
    if (!userId) {
        showOnboarding();
        return;
    }

    const text = messageInput.value.trim();
    if (!text) return;

    appendMessage(text, "user");
    messageInput.value = "";
    typingIndicator.classList.add("visible");
    scrollToBottom();

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text, user_id: userId }),
        });

        const data = await response.json();
        typingIndicator.classList.remove("visible");

        if (!response.ok) {
            appendMessage(data.error || "The agent could not process that request.", "agent");
            return;
        }

        appendMessage(data.response || "Error: No response from agent.", "agent");
        loadInsights();
    } catch (error) {
        typingIndicator.classList.remove("visible");
        appendMessage("Error: Failed to send message.", "agent");
    }
});

async function loadLogs() {
    if (!logsList) return;
    const userId = getUserId();
    if (!userId) {
        showOnboarding();
        return;
    }

    logsList.innerHTML = '<div class="empty-state">Loading recent logs...</div>';

    try {
        const response = await fetch(`/api/logs?limit=50&user_id=${encodeURIComponent(userId)}`);
        const data = await response.json();

        if (!response.ok) {
            logsList.innerHTML = `<div class="empty-state">${escapeHtml(data.error || "Could not load logs.")}</div>`;
            return;
        }

        if (!data.logs || data.logs.length === 0) {
            logsList.innerHTML = '<div class="empty-state">No logs found for this demo user. Start with "Log my day" in chat, then refresh.</div>';
            return;
        }

        logsList.innerHTML = "";
        data.logs.forEach((log) => logsList.appendChild(renderLogCard(log)));
    } catch (error) {
        logsList.innerHTML = '<div class="empty-state">Could not load logs right now.</div>';
    }
}

function renderLogCard(log) {
    const card = document.createElement("article");
    card.className = "log-card";

    const header = document.createElement("header");
    const title = document.createElement("h3");
    title.textContent = formatDate(displayDateValue(log));
    const mood = document.createElement("span");
    mood.className = "status-pill";
    mood.textContent = log.mood || "neutral";
    header.append(title, mood);

    const stats = document.createElement("div");
    stats.className = "log-stats";
    [
        ["Sleep", displayNumber(log.sleep_hours, "hrs")],
        ["Energy", displayNumber(log.energy, "/10")],
        ["Water", displayNumber(log.water_litres, "L")],
        ["Exercise", log.exercise ? (log.exercise_type || "yes") : "no"],
    ].forEach(([label, value]) => {
        const item = document.createElement("span");
        item.textContent = `${label}: ${value}`;
        stats.appendChild(item);
    });

    const notes = document.createElement("p");
    notes.textContent = log.notes || "No notes recorded.";

    card.append(header, stats, notes);
    return card;
}

async function loadInsights() {
    const userId = getUserId();
    if (!userId) {
        showOnboarding();
        return;
    }

    try {
        const response = await fetch(`/api/insights?days=7&user_id=${encodeURIComponent(userId)}`);
        const data = await response.json();

        if (!response.ok) {
            setInsightFallback(data.error || "Could not load insights.");
            return;
        }

        const stats = data.stats || {};
        setText("avg-sleep", displayNumber(stats.avg_sleep, "h"));
        setText("avg-energy", displayNumber(stats.avg_energy, "/10"));
        setText("exercise-days", `${stats.exercise_days || 0}/${data.days || 7}`);
        setText("top-mood", topMood(stats.mood_frequency));

        const panel = document.getElementById("latest-insight");
        if (panel) {
            const latest = data.latest_log;
            const copy = latest
                ? `Latest log: ${formatDate(displayDateValue(latest))} with ${latest.mood || "neutral"} mood and ${displayNumber(latest.energy, "/10")} energy.`
                : "No recent logs yet. Use the chat to create your first entry.";
            panel.querySelector("p").textContent = copy;
        }
    } catch (error) {
        setInsightFallback("Could not load insights right now.");
    }
}

function setInsightFallback(message) {
    setText("avg-sleep", "--");
    setText("avg-energy", "--");
    setText("exercise-days", "--");
    setText("top-mood", "--");

    const panel = document.getElementById("latest-insight");
    if (panel) panel.querySelector("p").textContent = message;
}

function displayNumber(value, suffix) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "--";
    const number = Number(value);
    const formatted = Number.isInteger(number) ? String(number) : number.toFixed(1);
    return `${formatted}${suffix}`;
}

function topMood(frequency) {
    if (!frequency || Object.keys(frequency).length === 0) return "--";
    return Object.entries(frequency)
        .sort((a, b) => b[1] - a[1])[0][0];
}

function displayDateValue(log) {
    const loggedDate = parseDateValue(log.date);
    const createdAt = parseDateValue(log.created_at);
    const currentYear = new Date().getFullYear();

    if (loggedDate && loggedDate.getFullYear() === currentYear) return log.date;
    if (createdAt && createdAt.getFullYear() === currentYear) return log.created_at;
    return log.date || log.created_at;
}

function parseDateValue(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(value) {
    if (!value) return "Undated log";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString(undefined, {
        weekday: "short",
        month: "short",
        day: "numeric",
        year: "numeric",
    });
}

function escapeHtml(value) {
    return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

if (getUserId()) {
    hideOnboarding();
    initializeApp();
} else {
    showOnboarding();
}
