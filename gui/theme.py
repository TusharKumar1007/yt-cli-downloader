from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK_QSS = """
QWidget { font-family: "Segoe UI", "Noto Sans", sans-serif; font-size: 10.5pt; }
QMainWindow, QDialog, QWidget { background: #1c1f24; color: #e8eaed; }
QListWidget { background: #15181c; border: none; padding: 8px; outline: none; }
QListWidget::item { padding: 10px 12px; border-radius: 8px; margin: 2px 4px; }
QListWidget::item:selected { background: #2b6cb0; color: white; }
QGroupBox { border: 1px solid #3a4048; border-radius: 10px; margin-top: 12px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #9aa0a6; }
QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #15181c; border: 1px solid #3a4048; border-radius: 6px; padding: 6px 8px; color: #e8eaed;
}
QPushButton { background: #2b6cb0; color: white; border: none; border-radius: 6px; padding: 8px 14px; }
QPushButton:hover { background: #3182ce; }
QPushButton:disabled { background: #3a4048; color: #9aa0a6; }
QPushButton#secondary { background: #2d333b; }
QPushButton#danger { background: #c53030; }
QProgressBar { border: 1px solid #3a4048; border-radius: 6px; text-align: center; background: #15181c; height: 18px; }
QProgressBar::chunk { background: #38a169; border-radius: 5px; }
QStatusBar { background: #15181c; color: #9aa0a6; }
QToolTip { background: #2d333b; color: #e8eaed; border: 1px solid #3a4048; }
"""

LIGHT_QSS = """
QWidget { font-family: "Segoe UI", "Noto Sans", sans-serif; font-size: 10.5pt; }
QMainWindow, QDialog, QWidget { background: #f4f6f8; color: #1a202c; }
QListWidget { background: #ffffff; border: none; padding: 8px; outline: none; }
QListWidget::item { padding: 10px 12px; border-radius: 8px; margin: 2px 4px; }
QListWidget::item:selected { background: #2b6cb0; color: white; }
QGroupBox { border: 1px solid #d0d7de; border-radius: 10px; margin-top: 12px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #57606a; }
QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #ffffff; border: 1px solid #d0d7de; border-radius: 6px; padding: 6px 8px;
}
QPushButton { background: #2b6cb0; color: white; border: none; border-radius: 6px; padding: 8px 14px; }
QPushButton:hover { background: #3182ce; }
QPushButton:disabled { background: #d0d7de; color: #8b949e; }
QPushButton#secondary { background: #e2e8f0; color: #1a202c; }
QPushButton#danger { background: #c53030; color: white; }
QProgressBar { border: 1px solid #d0d7de; border-radius: 6px; text-align: center; background: #ffffff; height: 18px; }
QProgressBar::chunk { background: #38a169; border-radius: 5px; }
QStatusBar { background: #ffffff; color: #57606a; }
QToolTip { background: #1a202c; color: #ffffff; }
"""


def apply_theme(app: QApplication, theme: str) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    if theme == "light":
        palette.setColor(QPalette.ColorRole.Window, QColor("#f4f6f8"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#1a202c"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#1a202c"))
        app.setPalette(palette)
        app.setStyleSheet(LIGHT_QSS)
    else:
        palette.setColor(QPalette.ColorRole.Window, QColor("#1c1f24"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#e8eaed"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#15181c"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#e8eaed"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#2d333b"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e8eaed"))
        app.setPalette(palette)
        app.setStyleSheet(DARK_QSS)
