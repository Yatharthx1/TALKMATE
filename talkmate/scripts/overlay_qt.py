import sys
import os
import time
import logging

# Configure error logging
log_path = os.path.join(os.path.dirname(__file__), "..", "..", "talkmate_overlay.log")
logging.basicConfig(
    filename=log_path,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# Enable Chromium & QtWebEngine flags for transparent rendering on Windows
os.environ["QTWEBENGINE_DISABLE_NO_SANDBOX"] = "1"

try:
    from PyQt5.QtCore import Qt, QUrl, QCoreApplication
    from PyQt5.QtWidgets import QApplication, QMainWindow
    from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings
except ImportError as e:
    logging.error(f"PyQt5 Import Error: {e}")
    print("You need to install the PyQt5 libraries first!")
    print("Run: pip install PyQt5 PyQtWebEngine")
    sys.exit(1)

# Set OpenGL context sharing before QApplication initialization
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)

class TransparentOverlay(QMainWindow):
    def __init__(self, target_url="http://127.0.0.1:8000"):
        super().__init__()
        
        logging.info("Initializing TransparentOverlay window...")
        
        # Transparent background attribute
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        
        # Make the window frameless, always-on-top, and click-through
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.WindowTransparentForInput
        )
        
        # Cover primary screen geometry
        app_inst = QApplication.instance()
        if app_inst and app_inst.primaryScreen():
            screen_geo = app_inst.primaryScreen().geometry()
            self.setGeometry(0, 0, screen_geo.width(), screen_geo.height())
        else:
            self.setGeometry(0, 0, 1920, 1080)
            
        # Setup Chromium Web Engine
        self.browser = QWebEngineView(self)
        self.browser.page().setBackgroundColor(Qt.transparent)
        
        # Configure WebEngine Settings
        settings = self.browser.settings()
        settings.setAttribute(QWebEngineSettings.ShowScrollBars, False)
        settings.setAttribute(QWebEngineSettings.LocalStorageEnabled, True)
        
        # Navigate to TALKMATE overlay page
        logging.info(f"Navigating QWebEngineView to {target_url}...")
        self.browser.setUrl(QUrl(target_url))
        
        self.setCentralWidget(self.browser)
        logging.info("TransparentOverlay initialized successfully.")

def main():
    target_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    
    app = QApplication(sys.argv)
    window = TransparentOverlay(target_url=target_url)
    window.show()
    
    logging.info("Desktop Overlay process started. Entering Qt event loop...")
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
