let ws = null;
const container = document.getElementById('subtitles-container');

let vibeCache = {};
let silenceTimer = null;
let charLimit = 70;

function applySettings(settings) {
    if (!settings) return;
    if (settings.char_limit !== undefined) charLimit = settings.char_limit;
    if (settings.font_size !== undefined) document.documentElement.style.setProperty('--sub-font-size', settings.font_size + 'px');
    if (settings.primary_color !== undefined) document.documentElement.style.setProperty('--text-color', settings.primary_color);
}

fetch('/api/settings').then(res => res.json()).then(applySettings).catch(console.error);

// ─── Helpers ───
function killRow(row) {
    row.classList.add('dying');
    setTimeout(() => row.remove(), 350);
}

function clearAll() {
    Array.from(container.children).forEach(killRow);
}

function truncateText(text, maxChars) {
    if (text.length <= maxChars) return text;
    const cut = text.length - maxChars;
    const spaceIdx = text.indexOf(' ', cut);
    if (spaceIdx !== -1) return text.slice(spaceIdx + 1);
    return text.slice(cut);
}

function renderTimeline(timeline) {
    if (!timeline || timeline.length === 0) return;

    const recent = timeline.slice(-4);
    const seen = {};
    const ordered = [];
    for (const item of recent) {
        const sid = item.speaker_id;
        if (sid in seen) {
            ordered[seen[sid]] = item;
        } else {
            seen[sid] = ordered.length;
            ordered.push(item);
        }
    }

    const aliveRowIds = new Set();

    ordered.forEach((item, idx) => {
        const rowId = 'row-' + item.speaker_id;
        aliveRowIds.add(rowId);

        let row = document.getElementById(rowId);

        if (!row) {
            row = document.createElement('div');
            row.className = 'speaker-row';
            row.id = rowId;

            row.classList.add(idx % 2 === 0 ? 'align-left' : 'align-right');

            const badge = document.createElement('div');
            badge.className = 'speaker-badge';
            const m = item.speaker_id.match(/(\d+)/);
            const ci = m ? (parseInt(m[1]) - 1) % 4 : idx % 4;
            badge.classList.add('c' + ci);
            row.appendChild(badge);

            const textEl = document.createElement('div');
            textEl.className = 'sub-text';
            row.appendChild(textEl);

            container.appendChild(row);
        }

        row.classList.remove('dying');

        const badge = row.querySelector('.speaker-badge');
        const name = item.speaker_name;
        if (name && name !== 'Unknown' && name !== 'Unknown Speaker') {
            badge.textContent = name;
            badge.style.display = '';
        } else {
            badge.style.display = 'none';
        }

        const textEl = row.querySelector('.sub-text');
        const rawText = (item.text || '').trim();
        const visibleText = truncateText(rawText, charLimit);

        if (textEl.dataset.lastText !== visibleText || textEl.dataset.lastStatus !== item.status) {
            textEl.dataset.lastText = visibleText;
            textEl.dataset.lastStatus = item.status;

            if (item.status === 'partial') {
                const words = visibleText.split(/\s+/);
                const lastWord = words.pop();
                textEl.innerHTML = '';
                if (words.length > 0) {
                    textEl.appendChild(document.createTextNode(words.join(' ') + ' '));
                }
                const liveSpan = document.createElement('span');
                liveSpan.className = 'live';
                liveSpan.textContent = lastWord;
                textEl.appendChild(liveSpan);
            } else {
                textEl.textContent = visibleText;
            }
        }

        row.dataset.utt = item.utterance_id;
        row.dataset.status = item.status;

        if (vibeCache[item.utterance_id]) {
            let em = textEl.querySelector('.emoji-punchline');
            if (!em) {
                em = document.createElement('span');
                em.className = 'emoji-punchline';
                textEl.appendChild(em);
            }
            const emojis = vibeCache[item.utterance_id];
            if (em.dataset.lastEmojis !== emojis) {
                em.dataset.lastEmojis = emojis;
                em.textContent = emojis;
                if (window.twemoji) twemoji.parse(em, { folder: 'svg', ext: '.svg' });
            }
        }
    });

    Array.from(container.children).forEach(child => {
        if (!aliveRowIds.has(child.id) && !child.classList.contains('dying')) {
            killRow(child);
        }
    });
}

function initWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${window.location.host}/ws`);

    ws.onopen = () => console.log('✅ Connected to TalkMate AI Engine');

    ws.onclose = () => {
        console.warn('❌ Disconnected from TalkMate. Reconnecting in 2s...');
        setTimeout(initWebSocket, 2000);
    };

    ws.onerror = (err) => {
        console.error('WebSocket error:', err);
        ws.close();
    };

    ws.onmessage = function (event) {
        try {
            const data = JSON.parse(event.data);

            if (data.type === 'InitialState') {
                if (data.payload?.settings) applySettings(data.payload.settings);
                if (data.payload?.timeline) renderTimeline(data.payload.timeline);
                return;
            }

            if (data.type === 'SettingsUpdated') {
                applySettings(data.payload);
                return;
            }

            if (data.type === 'ConversationCleared') {
                clearAll();
                return;
            }

            clearTimeout(silenceTimer);
            silenceTimer = setTimeout(clearAll, 3000);

            if (data.type === 'VibeDetected') {
                const payload = data.payload;
                vibeCache[payload.utterance_id] = payload.emojis;
                const row = document.querySelector(`[data-utt="${payload.utterance_id}"]`);
                if (row) {
                    const textEl = row.querySelector('.sub-text');
                    if (textEl) {
                        let em = textEl.querySelector('.emoji-punchline');
                        if (!em) {
                            em = document.createElement('span');
                            em.className = 'emoji-punchline';
                            textEl.appendChild(em);
                        }
                        if (em.dataset.lastEmojis !== payload.emojis) {
                            em.dataset.lastEmojis = payload.emojis;
                            em.textContent = payload.emojis;
                            if (window.twemoji) twemoji.parse(em, { folder: 'svg', ext: '.svg' });
                        }
                    }
                }
                return;
            }

            if (data.type === 'ConversationUpdated') {
                renderTimeline(data.payload.timeline);
            }
        } catch (e) {
            console.error('Error handling WebSocket message in overlay:', e);
        }
    };
}

initWebSocket();
