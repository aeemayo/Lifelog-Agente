const chatWindow = document.getElementById("chat-window");
const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const typingIndicator = document.getElementById("typing");
const statusDot = document.getElementById("status");

fetch("/health")
    .then((res) => res.json())
    .then((data) => {
        statusDot.className = data.db === "connected"
            ? "status-dot connected"
            : "status-dot error";
    })
    .catch(() => {
        statusDot.className = "status-dot error";
    });

document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
        messageInput.value = button.dataset.prompt;
        messageInput.focus();
    });
});

function appendMessage(text, className) {
    const div = document.createElement("div");
    div.className = `message ${className}`;
    div.textContent = text;
    chatWindow.appendChild(div);
    scrollToBottom();
}

function scrollToBottom() {
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = messageInput.value.trim();
    if (!text) return;

    appendMessage(text, "user-message");
    messageInput.value = "";

    chatWindow.appendChild(typingIndicator);
    typingIndicator.classList.add("visible");
    scrollToBottom();

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text }),
        });

        const data = await response.json();
        typingIndicator.classList.remove("visible");

        if (data.response) {
            appendMessage(data.response, "agent-message");
        } else {
            appendMessage("Error: No response from agent.", "agent-message");
        }
    } catch (err) {
        typingIndicator.classList.remove("visible");
        appendMessage("Error: Failed to send message.", "agent-message");
    }
});
