"""
System Audio — enumerates audio output devices and running applications on Windows.

Provides two functions used by the UI server:
  - get_audio_devices()  → list of WASAPI output devices for loopback capture
  - get_audio_apps()     → list of user-facing applications running on the system
"""

import sys

# ── Audio device enumeration (WASAPI via PyAudioWPatch) ────────────────

def get_audio_devices() -> list[dict]:
    """Return a list of audio output devices available for loopback capture."""
    try:
        import pyaudiowpatch as pyaudio
    except ImportError:
        return [{"index": -1, "name": "Default System Audio", "is_default": True,
                 "sample_rate": 48000, "channels": 2, "is_loopback": False}]

    pa = None
    try:
        pa = pyaudio.PyAudio()
        wasapi_info = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
        default_output_idx = wasapi_info["defaultOutputDevice"]

        devices = []
        # Always add a virtual "default" option first
        default_info = pa.get_device_info_by_index(default_output_idx)
        devices.append({
            "index": -1,
            "name": "Default System Audio",
            "is_default": True,
            "sample_rate": int(default_info.get("defaultSampleRate", 48000)),
            "channels": int(default_info.get("maxOutputChannels", 2)),
            "is_loopback": False,
        })

        # Enumerate all WASAPI devices
        seen_names = set()
        for i in range(pa.get_device_count()):
            dev = pa.get_device_info_by_index(i)
            host_api = dev.get("hostApi", -1)

            # Only WASAPI devices
            if host_api != wasapi_info["index"]:
                continue

            # Skip loopback mirrors (users pick output devices; we find loopback internally)
            if dev.get("isLoopbackDevice", False):
                continue

            # Skip input-only devices
            if int(dev.get("maxOutputChannels", 0)) == 0:
                continue

            name = dev.get("name", f"Device {i}")
            if name in seen_names:
                continue
            seen_names.add(name)

            devices.append({
                "index": i,
                "name": name,
                "is_default": (i == default_output_idx),
                "sample_rate": int(dev.get("defaultSampleRate", 48000)),
                "channels": int(dev.get("maxOutputChannels", 2)),
                "is_loopback": False,
            })

        return devices

    except Exception as e:
        print(f"[SystemAudio] Error enumerating devices: {e}", file=sys.stderr)
        return [{"index": -1, "name": "Default System Audio", "is_default": True,
                 "sample_rate": 48000, "channels": 2, "is_loopback": False}]
    finally:
        if pa is not None:
            try:
                pa.terminate()
            except Exception:
                pass


# ── Running app enumeration ────────────────────────────────────────────

# Background/system processes that should never appear in the app list
_SYSTEM_PROCESSES = frozenset({
    "system", "idle", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe",
    "fontdrvhost.exe", "dwm.exe", "conhost.exe", "ctfmon.exe",
    "sihost.exe", "taskhostw.exe", "explorer.exe",
    "runtimebroker.exe", "searchhost.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "textinputhost.exe",
    "applicationframehost.exe", "systemsettings.exe",
    "lockapp.exe", "securityhealthsystray.exe", "securityhealthservice.exe",
    "widgetservice.exe", "widgets.exe", "gamebar.exe",
    "gamebarftserver.exe", "gamebarftserver-x.exe",
    "ntoskrnl.exe", "dllhost.exe", "taskmgr.exe",
    "searchindexer.exe", "msiexec.exe", "spoolsv.exe",
    "wmiprvse.exe", "wudfhost.exe", "dashost.exe",
    "crashpad_handler.exe", "compilerserver.exe",
    "msedgewebview2.exe", "windowsterminal.exe",
    "aggregatorhost.exe", "backgroundtaskhost.exe",
    "appactions.exe", "smartscreen.exe", "searchapp.exe",
    "searchui.exe", "shellhost.exe", "uhssvc.exe",
    "gameinputsvc.exe", "lghub_updater.exe",
    "cmd.exe", "powershell.exe", "pwsh.exe",
    "python.exe", "pythonw.exe", "pip.exe",
    "node.exe", "npm.exe",
    "agy.exe", "git.exe",
    "nvidia share.exe", "nvcontainer.exe", "nvdisplay.container.exe",
    "nvspcaps64.exe", "nvcplui.exe",
    "wlanext.exe", "lsaiso.exe", "sgrmbroker.exe",
    "mpdefender.exe", "msmpeng.exe", "nissrv.exe",
    "memory compression",
})

# Known user-facing apps that commonly produce audio
_KNOWN_APPS = frozenset({
    "discord.exe", "spotify.exe", "chrome.exe", "brave.exe",
    "firefox.exe", "msedge.exe", "opera.exe",
    "steam.exe", "steamwebhelper.exe",
    "slack.exe", "telegram.exe", "whatsapp.exe", "signal.exe",
    "skype.exe", "teams.exe",
    "zoom.exe", "obs64.exe", "obs.exe",
    "vlc.exe", "foobar2000.exe", "winamp.exe", "audacity.exe",
    "spotify.exe", "itunes.exe", "musicbee.exe",
    "mpv.exe", "mpc-hc64.exe", "mpc-hc.exe",
    "wmplayer.exe", "groove.exe",
    "valorant.exe", "leagueclient.exe", "riotclientux.exe",
    "fortnite.exe", "minecraft.exe", "javaw.exe",
    "genshinimpact.exe", "starrailbase.exe",
    "cod.exe", "modernwarfare.exe", "apex_r5apex.exe",
    "overwatch.exe", "csgo.exe", "cs2.exe",
    "pubg.exe", "dota2.exe",
})


def get_audio_apps() -> list[dict]:
    """Return a list of user-facing applications running on the system.
    
    Uses psutil to enumerate processes, filtering out system/background processes.
    Returns apps that are either known audio-producing apps or have significant
    memory usage (>50MB), indicating they're real user applications.
    """
    try:
        import psutil
    except ImportError:
        return []

    seen = {}  # name_lower -> dict
    
    try:
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = proc.info["name"]
                if not name:
                    continue
                    
                name_lower = name.lower()
                
                # Skip system processes
                if name_lower in _SYSTEM_PROCESSES:
                    continue
                
                # Skip if we already have this app (group by name)
                if name_lower in seen:
                    continue
                
                # Determine if this is a known app or a large user app
                is_known = name_lower in _KNOWN_APPS
                
                if not is_known:
                    # Check memory usage — real user apps typically use >50MB
                    try:
                        mem = proc.memory_info().rss
                        if mem < 50 * 1024 * 1024:  # Less than 50MB → likely a helper process
                            continue
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                
                seen[name_lower] = {
                    "pid": proc.info["pid"],
                    "name": name,
                    "title": "",  # No window title from psutil, that's fine
                }
                
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    except Exception as e:
        print(f"[SystemAudio] Error enumerating processes: {e}", file=sys.stderr)

    # Try to get window titles via ctypes (best effort, may not work in all contexts)
    _try_attach_window_titles(seen)

    # Sort by name for consistent display
    return sorted(seen.values(), key=lambda x: x["name"].lower())


def _try_attach_window_titles(apps: dict) -> None:
    """Best-effort: try to get window titles for known PIDs via Win32 API."""
    try:
        import ctypes
        import ctypes.wintypes
    except ImportError:
        return

    try:
        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(
            ctypes.wintypes.BOOL,
            ctypes.wintypes.HWND,
            ctypes.wintypes.LPARAM,
        )
        
        # Build a reverse lookup: pid -> name_lower
        pid_to_key = {}
        for key, app in apps.items():
            pid_to_key[app["pid"]] = key

        def enum_callback(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            
            pid = ctypes.wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid_val = pid.value
            
            key = pid_to_key.get(pid_val)
            if key is None or apps[key]["title"]:
                return True  # not our app, or already have a title
            
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return True
            
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            
            if title:
                apps[key]["title"] = title[:80]
            
            return True

        user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
    except Exception:
        pass  # Best effort — don't crash if this fails
