document.addEventListener("DOMContentLoaded", () => {
    const log = document.getElementById("log");
    const clearBtn = document.getElementById("clear-btn");
    const exportBtn = document.getElementById("export-btn");

    let activeSpans = {}; // maps utterance_id to the specific text span
    let currentSpeakerGroup = null; // tracks the current speaker div

    function scrollToBottom() {
        log.scrollTop = log.scrollHeight;
    }

    const ws = new WebSocket(`ws://${window.location.host}/ws`);

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        
        // Ignore VibeDetected on transcript page (kept exclusively for transparent overlay)
        if (data.type === 'VibeDetected') return;
        if (data.type !== 'TranscriptionCompleted') return;
        
        const payload = data.payload;
        const segId = payload.utterance_id;
        
        let textSpan = activeSpans[segId];

        if (!textSpan) {
            const speakerName = payload.speaker_name || "Unknown Speaker";
            const isUnknown = speakerName.toLowerCase().includes("unknown");
            
            if (!currentSpeakerGroup || currentSpeakerGroup.speakerName !== speakerName) {
                currentSpeakerGroup = document.createElement("div");
                currentSpeakerGroup.className = "message";
                currentSpeakerGroup.speakerName = speakerName;
                
                const d = new Date();
                const timeStr = d.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});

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
    };

    clearBtn.addEventListener("click", () => {
        log.innerHTML = '';
        activeSpans = {};
        currentSpeakerGroup = null;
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
            
            const time = msg.querySelector(".timestamp").innerText;
            text += `[${time}] ${speaker}: ${content}\n`;
        });

        const blob = new Blob([text], { type: "text/plain" });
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
