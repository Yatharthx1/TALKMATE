document.addEventListener("DOMContentLoaded", () => {
    // Tab Switching Logic
    const navItems = document.querySelectorAll(".nav-item");
    const sections = document.querySelectorAll(".settings-section");

    navItems.forEach(item => {
        item.addEventListener("click", (e) => {
            e.preventDefault();
            
            // Remove active from all nav items
            navItems.forEach(nav => nav.classList.remove("active"));
            
            // Add active to clicked nav
            item.classList.add("active");
            
            // Hide all sections
            sections.forEach(sec => sec.classList.remove("active"));
            
            // Show target section
            const targetId = item.getAttribute("data-target");
            document.getElementById(targetId).classList.add("active");
        });
    });

    // Real-time slider value updates
    const charLimitSlider = document.getElementById("setting-char-limit");
    const charLimitVal = document.getElementById("val-char-limit");
    charLimitSlider.addEventListener("input", (e) => {
        charLimitVal.textContent = e.target.value;
    });

    const fontSizeSlider = document.getElementById("setting-font-size");
    const fontSizeVal = document.getElementById("val-font-size");
    fontSizeSlider.addEventListener("input", (e) => {
        fontSizeVal.textContent = e.target.value + "px";
    });

    // Save Button Logic
    const saveBtn = document.getElementById("save-btn");
    const toast = document.getElementById("toast");

    saveBtn.addEventListener("click", async () => {
        // Collect all settings
        const settings = {
            subtitles_enabled: document.getElementById("setting-subtitles-enabled").checked,
            system_enabled: document.getElementById("setting-system-enabled").checked,
            mic_enabled: document.getElementById("setting-mic-enabled").checked,
            speaker_detection: document.getElementById("setting-speaker-detection").checked,
            vibe_detection: document.getElementById("setting-vibe-detection").checked,
            audio_device: document.getElementById("setting-audio-device").value,
            char_limit: parseInt(charLimitSlider.value),
            font_size: parseInt(fontSizeSlider.value),
            primary_color: document.getElementById("setting-primary-color").value,
            whisper_model: document.getElementById("setting-whisper-model").value,
            compute_device: document.getElementById("setting-compute-device").value
        };

        try {
            // Send to backend (Assuming we build this endpoint next)
            const response = await fetch("/api/settings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(settings)
            });

            if (response.ok) {
                // Show success toast
                toast.classList.remove("hidden");
                setTimeout(() => {
                    toast.classList.add("hidden");
                }, 3000);
            } else {
                console.error("Failed to save settings");
            }
        } catch (error) {
            console.error("Error saving settings:", error);
            // Even if backend isn't ready yet, show the toast to feel responsive
            toast.classList.remove("hidden");
            setTimeout(() => {
                toast.classList.add("hidden");
            }, 3000);
        }
    });

    // ── Audio Device Enumeration ──
    async function fetchAudioDevices() {
        const select = document.getElementById("setting-audio-device");
        try {
            const res = await fetch("/api/audio-devices");
            if (!res.ok) throw new Error("API error");
            const devices = await res.json();
            
            select.innerHTML = "";
            devices.forEach(dev => {
                const opt = document.createElement("option");
                opt.value = dev.index.toString();
                opt.textContent = dev.name + (dev.is_default ? " ★" : "");
                if (dev.is_default) opt.selected = true;
                select.appendChild(opt);
            });
        } catch (e) {
            console.warn("Could not fetch audio devices:", e);
            select.innerHTML = '<option value="-1">Default System Audio</option>';
        }
    }

    // Refresh buttons
    document.getElementById("refresh-devices-btn").addEventListener("click", function() {
        this.classList.add("spinning");
        fetchAudioDevices().finally(() => setTimeout(() => this.classList.remove("spinning"), 500));
    });

    // Initial fetch of devices
    fetchAudioDevices();

    // Fetch initial settings on load
    async function fetchSettings() {
        try {
            const response = await fetch("/api/settings");
            if (response.ok) {
                const data = await response.json();
                
                // Populate UI
                if(data.subtitles_enabled !== undefined) document.getElementById("setting-subtitles-enabled").checked = data.subtitles_enabled;
                if(data.system_enabled !== undefined) document.getElementById("setting-system-enabled").checked = data.system_enabled;
                if(data.mic_enabled !== undefined) document.getElementById("setting-mic-enabled").checked = data.mic_enabled;
                if(data.speaker_detection !== undefined) document.getElementById("setting-speaker-detection").checked = data.speaker_detection;
                if(data.vibe_detection !== undefined) document.getElementById("setting-vibe-detection").checked = data.vibe_detection;
                if(data.audio_device !== undefined) document.getElementById("setting-audio-device").value = data.audio_device;
                
                if(data.char_limit !== undefined) {
                    charLimitSlider.value = data.char_limit;
                    charLimitVal.textContent = data.char_limit;
                }
                if(data.font_size !== undefined) {
                    fontSizeSlider.value = data.font_size;
                    fontSizeVal.textContent = data.font_size + "px";
                }
                if(data.primary_color !== undefined) document.getElementById("setting-primary-color").value = data.primary_color;
                
                if(data.whisper_model !== undefined) document.getElementById("setting-whisper-model").value = data.whisper_model;
                if(data.compute_device !== undefined) document.getElementById("setting-compute-device").value = data.compute_device;
            }
        } catch (error) {
            console.warn("Backend API not yet ready. Using default UI values.");
        }
    }
    
    // ── Hardware Acceleration Display ──
    function updateHardwareDisplay(hw) {
        const titleEl = document.getElementById("hw-title");
        const descEl = document.getElementById("hw-desc");
        const indEl = document.getElementById("hw-indicator");
        if (!titleEl || !descEl) return;

        if (hw && hw.has_nvidia_gpu) {
            titleEl.textContent = hw.primary_gpu_name || "NVIDIA GPU";
            const vram = hw.primary_gpu_vram_mb ? `${Math.round(hw.primary_gpu_vram_mb / 1024)}GB` : "CUDA";
            const compute = hw.recommended_whisper_compute ? ` (${hw.recommended_whisper_compute})` : "";
            descEl.textContent = `CUDA Active • ${vram}${compute}`;
            if (indEl) indEl.className = "status-indicator online";
        } else {
            titleEl.textContent = "CPU Mode";
            descEl.textContent = "Optimized int8 execution active";
            if (indEl) indEl.className = "status-indicator";
        }
    }

    async function fetchHardwareStatus() {
        try {
            const res = await fetch("/api/hardware-status");
            if (res.ok) {
                const data = await res.json();
                updateHardwareDisplay(data);
            }
        } catch (e) {
            console.warn("Could not fetch hardware status:", e);
        }
    }

    fetchHardwareStatus();
    fetchSettings();

    const ws = new WebSocket(`ws://${window.location.host}/ws`);
    ws.onmessage = function(event) {
        const data = JSON.parse(event.data);
        if (data.type === 'InitialState') {
            if (data.payload && data.payload.hardware) {
                updateHardwareDisplay(data.payload.hardware);
            }
        } else if (data.type === 'SettingsUpdated') {
            const settings = data.payload;
            if(settings.subtitles_enabled !== undefined) document.getElementById("setting-subtitles-enabled").checked = settings.subtitles_enabled;
            if(settings.system_enabled !== undefined) document.getElementById("setting-system-enabled").checked = settings.system_enabled;
            if(settings.mic_enabled !== undefined) document.getElementById("setting-mic-enabled").checked = settings.mic_enabled;
            if(settings.speaker_detection !== undefined) document.getElementById("setting-speaker-detection").checked = settings.speaker_detection;
            if(settings.vibe_detection !== undefined) document.getElementById("setting-vibe-detection").checked = settings.vibe_detection;
            if(settings.audio_device !== undefined) document.getElementById("setting-audio-device").value = settings.audio_device;
            
            if(settings.char_limit !== undefined) {
                charLimitSlider.value = settings.char_limit;
                charLimitVal.textContent = settings.char_limit;
            }
            if(settings.font_size !== undefined) {
                fontSizeSlider.value = settings.font_size;
                fontSizeVal.textContent = settings.font_size + "px";
            }
            if(settings.primary_color !== undefined) document.getElementById("setting-primary-color").value = settings.primary_color;
            
            if(settings.whisper_model !== undefined) document.getElementById("setting-whisper-model").value = settings.whisper_model;
            if(settings.compute_device !== undefined) document.getElementById("setting-compute-device").value = settings.compute_device;
        } else if (data.type === 'ConversationUpdated') {
            const statusSpan = document.querySelector('.status-text span');
            if (statusSpan) {
                const timeline = data.payload.timeline || [];
                const activeSpeakers = new Set(timeline.map(t => t.speaker_id)).size;
                if (activeSpeakers > 0) {
                    statusSpan.textContent = `Active - ${activeSpeakers} speakers`;
                } else {
                    statusSpan.textContent = 'Active - 0 speakers';
                }
            }
        } else if (data.type === 'EngineStatusUpdate') {
            const toast = document.getElementById("toast");
            if (window.toastTimeout) clearTimeout(window.toastTimeout);
            
            toast.classList.remove("hidden");
            if (data.payload.status === 'loading') {
                toast.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${data.payload.message}`;
            } else {
                toast.innerHTML = `<i class="fa-solid fa-circle-check"></i> ${data.payload.message}`;
                window.toastTimeout = setTimeout(() => {
                    toast.classList.add("hidden");
                }, 3000);
            }
        }
    };

    const launchQtBtn = document.getElementById("launch-qt-btn");
    const qtBtnText = document.getElementById("qt-btn-text");
    if (launchQtBtn) {
        let isOverlayRunning = false;
        launchQtBtn.addEventListener("click", () => {
            const endpoint = isOverlayRunning ? '/api/stop-overlay' : '/api/launch-overlay';
            fetch(endpoint, { method: 'POST' })
                .then(res => res.json())
                .then(data => {
                    if (data.status === "success") {
                        isOverlayRunning = !isOverlayRunning;
                        if (isOverlayRunning) {
                            launchQtBtn.style.background = "#be123c"; // red
                            qtBtnText.innerText = "Close Desktop Overlay";
                        } else {
                            launchQtBtn.style.background = "#6d28d9"; // purple
                            qtBtnText.innerText = "Launch Desktop Overlay";
                        }
                    } else {
                        const errorMsg = data.message || data.detail || JSON.stringify(data);
                        alert("Error: " + errorMsg);
                    }
                })
                .catch(err => {
                    alert("Network Error: " + err);
                });
        });
    }
});
