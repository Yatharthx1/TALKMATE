document.addEventListener("DOMContentLoaded", () => {
    const log = document.getElementById("log");
    const clearBtn = document.getElementById("clear-btn");
    const exportBtn = document.getElementById("export-btn");

    let vibeCache = {};
    let activeSpans = {}; // maps utterance_id to the specific text span
    let currentSpeakerGroup = null; // tracks the current speaker div

    // Auto-scroll helper
    function scrollToBottom() {
        log.scrollTop = log.scrollHeight;
    }

    // Connect WebSocket
    const ws = new WebSocket(`ws://${window.location.host}/ws`);

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        
        // ─── Vibe (emoji) ───
        if (data.type === 'VibeDetected') {
            vibeCache[data.payload.utterance_id] = data.payload.emojis;
            const textSpan = activeSpans[data.payload.utterance_id];
            if (textSpan && !textSpan.hasEmoji && textSpan.className === 'final-text') {
                const em = document.createElement('span');
                em.className = 'emoji-punchline';
                em.style.marginLeft = '6px';
                em.style.marginRight = '4px';
                em.textContent = data.payload.emojis;
                textSpan.appendChild(em);
                textSpan.hasEmoji = true;
            }
            return;
        }

        if (data.type !== 'TranscriptionCompleted') return;
        
        const payload = data.payload;
        const segId = payload.utterance_id;
        
        let textSpan = activeSpans[segId];

        if (!textSpan) {
            const speakerName = payload.speaker_name || "Unknown Speaker";
            const isUnknown = speakerName.toLowerCase().includes("unknown");
            
            // Create a new speaker group if speaker changed, OR if there's no current group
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

            // Create a span for this specific utterance
            textSpan = document.createElement("span");
            textSpan.className = "live-text";
            currentSpeakerGroup.querySelector('.text-blocks').appendChild(textSpan);
            
            // Add a space before it if there are other spans in this block
            if (currentSpeakerGroup.querySelector('.text-blocks').children.length > 1) {
                textSpan.insertAdjacentHTML('beforebegin', ' ');
            }
            
            activeSpans[segId] = textSpan;
        }

        // Update the text
        const isFinal = payload.status === 'final';
        textSpan.className = isFinal ? 'final-text' : 'live-text';
        textSpan.textContent = payload.text.trim();

        // Check vibe cache
        if (isFinal && vibeCache[segId]) {
            if (!textSpan.hasEmoji) {
                const em = document.createElement('span');
                em.className = 'emoji-punchline';
                em.style.marginLeft = '6px';
                em.style.marginRight = '4px';
                em.textContent = vibeCache[segId];
                textSpan.appendChild(em);
                textSpan.hasEmoji = true;
            }
            delete vibeCache[segId];
        }

        scrollToBottom();
    };

    clearBtn.addEventListener("click", () => {
        log.innerHTML = '';
        activeMessages = {};
    });

    exportBtn.addEventListener("click", () => {
        let text = "TalkMate Transcript\n===================\n\n";
        document.querySelectorAll(".message").forEach(msg => {
            const speaker = msg.querySelector(".speaker-badge")?.innerText || "Unknown";
            
            // Reconstruct the full text block from the spans
            const textBlocksDiv = msg.querySelector(".text-blocks");
            let content = "";
            if (textBlocksDiv) {
                textBlocksDiv.childNodes.forEach(node => {
                    if (node.nodeType === Node.TEXT_NODE) {
                        content += node.textContent;
                    } else if (node.nodeType === Node.ELEMENT_NODE) {
                        content += node.innerText;
                    }
                });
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
