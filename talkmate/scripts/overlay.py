import sys
try:
    import webview
except ImportError:
    print("You need to install pywebview first: pip install pywebview")
    sys.exit(1)

import time

print("Launching Transparent Desktop Overlay...")

# Create an invisible, always-on-top window that renders the web UI
window = webview.create_window(
    'TalkMate Overlay', 
    'http://127.0.0.1:8000', 
    transparent=True, 
    frameless=True, 
    on_top=True,
    width=1920,
    height=1080
)

# Start the web engine
webview.start()
