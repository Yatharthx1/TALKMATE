import sys
import time

try:
    from PyQt5.QtCore import Qt, QUrl
    from PyQt5.QtWidgets import QApplication, QMainWindow
    from PyQt5.QtWebEngineWidgets import QWebEngineView
except ImportError:
    print("You need to install the PyQt5 libraries first!")
    print("Run: pip install PyQt5 PyQtWebEngine")
    sys.exit(1)

class TransparentOverlay(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # CRITICAL: Make the window frameless, always on top, AND click-through!
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.WindowTransparentForInput # Let mouse clicks pass through to your game!
        )
        # CRITICAL: Force the window background to be physically transparent
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # Cover the entire screen dynamically
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(0, 0, screen.width(), screen.height())
        
        # Setup the Chromium Web Engine
        self.browser = QWebEngineView()
        # Force the Chromium engine to render transparent CSS properly
        self.browser.page().setBackgroundColor(Qt.transparent)
        
        # Point it to our FastAPI server
        self.browser.setUrl(QUrl("http://127.0.0.1:8000"))
        
        self.setCentralWidget(self.browser)

if __name__ == '__main__':
    print("Waiting 2 seconds for TalkMate UI Server to boot...")
    time.sleep(2)
    
    app = QApplication(sys.argv)
    window = TransparentOverlay()
    window.show()
    
    print("Transparent Overlay launched! To close it, press Ctrl+C in this terminal.")
    sys.exit(app.exec_())
