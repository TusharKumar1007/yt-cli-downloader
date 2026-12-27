from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK_QSS = """
QWidget {
  font-family: "Segoe UI", "Noto Sans", sans-serif;
  font-size: 10pt;
  color: #e6edf3;
}
QMainWindow, QDialog { background: #0f1419; }
QWidget#sidebar { background: #161b22; border-right: 1px solid #262c36; }
QLabel#brandTitle { font-size: 13pt; font-weight: 700; color: #f0f6fc; background: transparent; }
QLabel#brandVersion { font-size: 8.5pt; color: #8b949e; background: transparent; }
QLabel[role="title"] { font-size: 15pt; font-weight: 600; color: #f0f6fc; background: transparent; }
QLabel[role="subtitle"] { font-size: 9.5pt; color: #8b949e; background: transparent; }
QLabel[role="hint"] { font-size: 9pt; color: #8b949e; background: transparent; }
QLabel[role="result"] { font-size: 9.5pt; color: #c9d1d9; background: transparent; }
QLabel[role="badge-ok"] { color: #3fb950; font-weight: 600; background: transparent; }
QLabel[role="badge-warn"] { color: #d29922; font-weight: 600; background: transparent; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; spacing: 6px; padding: 2px 0; }
QCheckBox:disabled, QRadioButton:disabled { color: #6e7681; }

QListWidget#navList {
  background: transparent;
  border: none;
  padding: 6px 8px;
  outline: none;
}
QListWidget#navList::item {
  padding: 9px 12px;
  border-radius: 7px;
  margin: 2px 0;
  color: #c9d1d9;
}
QListWidget#navList::item:hover { background: #21262d; color: #f0f6fc; }
QListWidget#navList::item:selected { background: #1f6feb; color: #ffffff; font-weight: 600; }

QGroupBox {
  background: #161b22;
  border: 1px solid #262c36;
  border-radius: 10px;
  margin-top: 12px;
  padding: 14px 14px 12px 14px;
  font-weight: 600;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 14px;
  padding: 0 6px;
  color: #8b949e;
  font-weight: 600;
}

QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #0d1117;
  border: 1px solid #30363d;
  border-radius: 6px;
  padding: 6px 10px;
  color: #e6edf3;
  selection-background-color: #1f6feb;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QSpinBox:focus, QTextEdit:focus {
  border: 1px solid #388bfd;
}
QLineEdit:disabled, QComboBox:disabled, QPlainTextEdit:disabled {
  background: #161b22;
  color: #6e7681;
  border-color: #21262d;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
  background: #161b22;
  border: 1px solid #30363d;
  selection-background-color: #1f6feb;
  selection-color: #ffffff;
}

QPlainTextEdit#logView {
  font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
  font-size: 9pt;
  background: #0d1117;
  border: 1px solid #262c36;
  border-radius: 8px;
}

QPushButton {
  background: #1f6feb;
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 6px;
  padding: 7px 14px;
  font-weight: 600;
}
QPushButton:hover { background: #388bfd; }
QPushButton:pressed { background: #1a56c4; }
QPushButton:disabled { background: #21262d; color: #6e7681; border-color: #30363d; }

QPushButton#secondary {
  background: #21262d;
  color: #c9d1d9;
  border: 1px solid #30363d;
  font-weight: 500;
}
QPushButton#secondary:hover { background: #30363d; color: #f0f6fc; }
QPushButton#secondary:pressed { background: #161b22; }
QPushButton#secondary:disabled { background: #161b22; color: #484f58; border-color: #21262d; }

QPushButton#danger {
  background: #da3633;
  color: #ffffff;
  border: 1px solid transparent;
}
QPushButton#danger:hover { background: #f85149; }
QPushButton#danger:pressed { background: #b62324; }
QPushButton#danger:disabled { background: #21262d; color: #484f58; border-color: #30363d; }

QPushButton#success {
  background: #238636;
  color: #ffffff;
  border: 1px solid transparent;
  font-weight: 600;
}
QPushButton#success:hover { background: #2ea043; }
QPushButton#success:pressed { background: #196c2e; }
QPushButton#success:disabled { background: #21262d; color: #484f58; border-color: #30363d; }

QTabWidget::pane {
  background: #161b22;
  border: 1px solid #262c36;
  border-radius: 8px;
  top: -1px;
  padding: 8px;
}
QTabBar::tab {
  background: transparent;
  color: #8b949e;
  padding: 7px 14px;
  border: 1px solid transparent;
  border-bottom: none;
  border-top-left-radius: 6px;
  border-top-right-radius: 6px;
  margin-right: 2px;
}
QTabBar::tab:hover { color: #e6edf3; background: #161b22; }
QTabBar::tab:selected {
  background: #161b22;
  color: #f0f6fc;
  border-color: #262c36;
  font-weight: 600;
}

QProgressBar {
  border: 1px solid #30363d;
  border-radius: 6px;
  text-align: center;
  background: #0d1117;
  color: #e6edf3;
  min-height: 18px;
  max-height: 18px;
  font-size: 8.5pt;
}
QProgressBar::chunk { background: #2ea043; border-radius: 5px; }

QSplitter::handle { background: #262c36; width: 1px; height: 1px; }
QStatusBar { background: #161b22; color: #8b949e; border-top: 1px solid #262c36; font-size: 9pt; }
QToolTip { background: #21262d; color: #f0f6fc; border: 1px solid #30363d; padding: 4px 6px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #30363d; border-radius: 5px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #484f58; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #30363d; border-radius: 5px; min-width: 24px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QFrame#footerCard {
  background: #161b22;
  border: 1px solid #262c36;
  border-radius: 8px;
}
QMessageBox { background: #161b22; }
"""

LIGHT_QSS = """
QWidget {
  font-family: "Segoe UI", "Noto Sans", sans-serif;
  font-size: 10pt;
  color: #1f2328;
}
QMainWindow, QDialog { background: #f6f8fa; }
QWidget#sidebar { background: #ffffff; border-right: 1px solid #d0d7de; }
QLabel#brandTitle { font-size: 13pt; font-weight: 700; color: #1f2328; background: transparent; }
QLabel#brandVersion { font-size: 8.5pt; color: #656d76; background: transparent; }
QLabel[role="title"] { font-size: 15pt; font-weight: 600; color: #1f2328; background: transparent; }
QLabel[role="subtitle"] { font-size: 9.5pt; color: #656d76; background: transparent; }
QLabel[role="hint"] { font-size: 9pt; color: #57606a; background: transparent; }
QLabel[role="result"] { font-size: 9.5pt; color: #24292f; background: transparent; }
QLabel[role="badge-ok"] { color: #1a7f37; font-weight: 600; background: transparent; }
QLabel[role="badge-warn"] { color: #9a6700; font-weight: 600; background: transparent; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; spacing: 6px; padding: 2px 0; }
QCheckBox:disabled, QRadioButton:disabled { color: #8c959f; }

QListWidget#navList {
  background: transparent;
  border: none;
  padding: 6px 8px;
  outline: none;
}
QListWidget#navList::item {
  padding: 9px 12px;
  border-radius: 7px;
  margin: 2px 0;
  color: #24292f;
}
QListWidget#navList::item:hover { background: #f3f4f6; color: #1f2328; }
QListWidget#navList::item:selected { background: #0969da; color: #ffffff; font-weight: 600; }

QGroupBox {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 10px;
  margin-top: 12px;
  padding: 14px 14px 12px 14px;
  font-weight: 600;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 14px;
  padding: 0 6px;
  color: #57606a;
  font-weight: 600;
}

QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 6px;
  padding: 6px 10px;
  color: #1f2328;
  selection-background-color: #0969da;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QSpinBox:focus, QTextEdit:focus {
  border: 1px solid #0969da;
}
QLineEdit:disabled, QComboBox:disabled, QPlainTextEdit:disabled {
  background: #f6f8fa;
  color: #8c959f;
  border-color: #d8dee4;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
  background: #ffffff;
  border: 1px solid #d0d7de;
  selection-background-color: #0969da;
  selection-color: #ffffff;
}

QPlainTextEdit#logView {
  font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
  font-size: 9pt;
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
}

QPushButton {
  background: #0969da;
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 6px;
  padding: 7px 14px;
  font-weight: 600;
}
QPushButton:hover { background: #0860ca; }
QPushButton:pressed { background: #0757ba; }
QPushButton:disabled { background: #eaeef2; color: #8c959f; border-color: #d0d7de; }

QPushButton#secondary {
  background: #f6f8fa;
  color: #24292f;
  border: 1px solid #d0d7de;
  font-weight: 500;
}
QPushButton#secondary:hover { background: #eaeef2; }
QPushButton#secondary:pressed { background: #dfe5eb; }
QPushButton#secondary:disabled { background: #f6f8fa; color: #8c959f; border-color: #d8dee4; }

QPushButton#danger {
  background: #cf222e;
  color: #ffffff;
  border: 1px solid transparent;
}
QPushButton#danger:hover { background: #a40e26; }
QPushButton#danger:pressed { background: #82071e; }
QPushButton#danger:disabled { background: #eaeef2; color: #8c959f; border-color: #d0d7de; }

QPushButton#success {
  background: #1a7f37;
  color: #ffffff;
  border: 1px solid transparent;
  font-weight: 600;
}
QPushButton#success:hover { background: #116329; }
QPushButton#success:pressed { background: #0d4a1e; }
QPushButton#success:disabled { background: #eaeef2; color: #8c959f; border-color: #d0d7de; }

QTabWidget::pane {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
  top: -1px;
  padding: 8px;
}
QTabBar::tab {
  background: transparent;
  color: #57606a;
  padding: 7px 14px;
  border: 1px solid transparent;
  border-bottom: none;
  border-top-left-radius: 6px;
  border-top-right-radius: 6px;
  margin-right: 2px;
}
QTabBar::tab:hover { color: #1f2328; background: #eaeef2; }
QTabBar::tab:selected {
  background: #ffffff;
  color: #1f2328;
  border-color: #d0d7de;
  font-weight: 600;
}

QProgressBar {
  border: 1px solid #d0d7de;
  border-radius: 6px;
  text-align: center;
  background: #eaeef2;
  color: #1f2328;
  min-height: 18px;
  max-height: 18px;
  font-size: 8.5pt;
}
QProgressBar::chunk { background: #1a7f37; border-radius: 5px; }

QSplitter::handle { background: #d0d7de; width: 1px; height: 1px; }
QStatusBar { background: #ffffff; color: #57606a; border-top: 1px solid #d0d7de; font-size: 9pt; }
QToolTip { background: #24292f; color: #ffffff; border: none; padding: 4px 6px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #d0d7de; border-radius: 5px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #afb8c1; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #d0d7de; border-radius: 5px; min-width: 24px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QFrame#footerCard {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
}
QMessageBox { background: #ffffff; }
"""


def apply_theme(app: QApplication, theme: str) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    if theme == "light":
        palette.setColor(QPalette.ColorRole.Window, QColor("#f6f8fa"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#1f2328"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#1f2328"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#f6f8fa"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#24292f"))
        app.setPalette(palette)
        app.setStyleSheet(LIGHT_QSS)
    else:
        palette.setColor(QPalette.ColorRole.Window, QColor("#0f1419"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#e6edf3"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#0d1117"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#e6edf3"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#21262d"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#c9d1d9"))
        app.setPalette(palette)
        app.setStyleSheet(DARK_QSS)
