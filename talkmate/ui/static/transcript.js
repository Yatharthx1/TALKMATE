document.addEventListener("DOMContentLoaded", () => {
    const log = document.getElementById("log");
    const clearBtn = document.getElementById("clear-btn");
    const exportBtn = document.getElementById("export-btn");

    let activeSpans = {}; // maps utterance_id to the specific text span
    let currentSpeakerGroup = null; // tracks the current speaker div

    function scrollToBottom() {
        log.scrollTop = log.scrollHeight;
    }

    function renderUtterance(payload) {
        if (!payload || !payload.text) return;
        const segId = payload.utterance_id || ("utt_" + Math.random().toString(36).substring(7));
        let textSpan = activeSpans[segId];

        if (!textSpan) {
            const speakerName = payload.speaker_name || "Unknown Speaker";
            const isUnknown = speakerName.toLowerCase().includes("unknown");

            if (!currentSpeakerGroup || currentSpeakerGroup.speakerName !== speakerName) {
                currentSpeakerGroup = document.createElement("div");
                currentSpeakerGroup.className = "message";
                currentSpeakerGroup.speakerName = speakerName;

                let timeStr;
                if (payload.start_time !== undefined) {
                    const totalSec = Math.floor(payload.start_time);
                    const m = Math.floor(totalSec / 60);
                    const s = totalSec % 60;
                    timeStr = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
                } else {
                    const d = new Date();
                    timeStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                }

                const speakerColorId = (payload.speaker_id || 0).toString().replace(/\D/g, '') || 0;
                const speakerHtml = isUnknown
                    ? ''
                    : `<div class="speaker-badge c${speakerColorId % 4}">${speakerName}</div>`;

                currentSpeakerGroup.innerHTML = `
                    ${speakerHtml}
                    <div class="content">
                        <div class="text-blocks"></div>
                        <div class="timestamp">${timeStr}</div>
                    </div>
                `;
                log.appendChild(currentSpeakerGroup);
            }

            textSpan = document.createElement("span");
            textSpan.className = "live-text";
            currentSpeakerGroup.querySelector('.text-blocks').appendChild(textSpan);

            if (currentSpeakerGroup.querySelector('.text-blocks').children.length > 1) {
                textSpan.insertAdjacentHTML('beforebegin', ' ');
            }

            activeSpans[segId] = textSpan;
        }

        const isFinal = payload.status === 'final';
        textSpan.className = isFinal ? 'final-text' : 'live-text';
        textSpan.textContent = payload.text.trim();

        scrollToBottom();
    }

    function connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = new WebSocket(`${protocol}//${window.location.host}/ws`);

        ws.onopen = () => {
            console.log("WebSocket connected to TalkMate server.");
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);

                if (data.type === 'InitialState') {
                    const history = data.payload?.history || [];
                    if (history.length > 0 && Object.keys(activeSpans).length === 0) {
                        history.forEach(renderUtterance);
                    }
                    return;
                }

                if (data.type === 'ConversationCleared') {
                    log.innerHTML = '';
                    activeSpans = {};
                    currentSpeakerGroup = null;
                    return;
                }

                if (data.type === 'TranscriptionCompleted') {
                    renderUtterance(data.payload);
                    return;
                }
            } catch (e) {
                console.error("Error processing WebSocket message:", e);
            }
        };

        ws.onclose = () => {
            console.warn("WebSocket closed. Reconnecting in 2 seconds...");
            setTimeout(connectWebSocket, 2000);
        };

        ws.onerror = (err) => {
            console.error("WebSocket error:", err);
            ws.close();
        };
    }

    // Connect live socket
    connectWebSocket();

    clearBtn.addEventListener("click", async () => {
        log.innerHTML = '';
        activeSpans = {};
        currentSpeakerGroup = null;
        try {
            await fetch('/api/transcript/clear', { method: 'POST' });
        } catch (e) {
            console.warn("Failed to clear remote transcript:", e);
        }
    });

    exportBtn.addEventListener("click", () => {
        let text = "TalkMate Transcript\n===================\n\n";
        document.querySelectorAll(".message").forEach(msg => {
            const speaker = msg.querySelector(".speaker-badge")?.innerText || "Unknown";

            const textBlocksDiv = msg.querySelector(".text-blocks");
            let content = "";
            if (textBlocksDiv) {
                const parts = [];
                textBlocksDiv.querySelectorAll('span.final-text, span.live-text').forEach(span => {
                    const txt = span.innerText.trim();
                    if (txt) parts.push(txt);
                });
                content = parts.join(' ');
            }
            content = content.trim();

            const time = msg.querySelector(".timestamp")?.innerText || "00:00";
            if (content) {
                text += `[${time}] ${speaker}: ${content}\n`;
            }
        });

        const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `TalkMate_Transcript_${new Date().getTime()}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    });
});
