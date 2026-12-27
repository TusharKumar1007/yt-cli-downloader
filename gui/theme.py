from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK_QSS = """
QWidget {
  font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
  font-size: 10pt;
  color: #e6edf3;
}
QMainWindow, QDialog { background: #0d1117; }
QWidget#sidebar { background: #141921; border-right: 1px solid #222934; }
QLabel#brandTitle { font-size: 13.5pt; font-weight: 700; color: #f0f6fc; background: transparent; letter-spacing: 0.3px; }
QLabel#brandVersion { font-size: 8.5pt; color: #8b949e; background: transparent; }
QLabel[role="title"] { font-size: 16pt; font-weight: 700; color: #f0f6fc; background: transparent; }
QLabel[role="subtitle"] { font-size: 9.5pt; color: #8b949e; background: transparent; }
QLabel[role="hint"] { font-size: 9pt; color: #8b949e; background: transparent; }
QLabel[role="result"] { font-size: 9.5pt; color: #c9d1d9; background: transparent; }
QLabel[role="badge-ok"] { color: #3fb950; font-weight: 600; background: transparent; }
QLabel[role="badge-warn"] { color: #d29922; font-weight: 600; background: transparent; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; spacing: 8px; padding: 3px 0; }
QCheckBox:disabled, QRadioButton:disabled { color: #6e7681; }
QRadioButton::indicator {
  width: 14px;
  height: 14px;
  border-radius: 9px;
  border: 2px solid #6e7681;
  background: #0d1117;
}
QRadioButton::indicator:hover {
  border-color: #58a6ff;
}
QRadioButton::indicator:checked {
  width: 8px;
  height: 8px;
  border-radius: 9px;
  border: 5px solid #1f6feb;
  background: #ffffff;
}
QRadioButton::indicator:disabled {
  border-color: #30363d;
  background: #141921;
}
QCheckBox::indicator, QListWidget::indicator {
  width: 14px;
  height: 14px;
  border-radius: 5px;
  border: 2px solid #6e7681;
  background: #0d1117;
}
QCheckBox::indicator:hover, QListWidget::indicator:hover {
  border-color: #58a6ff;
}
QCheckBox::indicator:checked, QListWidget::indicator:checked {
  border-color: #1f6feb;
  background: #1f6feb;
}
QCheckBox::indicator:disabled, QListWidget::indicator:disabled {
  border-color: #30363d;
  background: #141921;
}

QListWidget {
  background: #0d1117;
  border: 1px solid #222934;
  border-radius: 10px;
  padding: 6px;
  outline: none;
}
QListWidget::item {
  padding: 8px 10px;
  border-radius: 8px;
  margin: 1px 0;
  color: #c9d1d9;
}
QListWidget::item:hover { background: #1c222d; color: #f0f6fc; }
QListWidget::item:selected { background: #1f6feb; color: #ffffff; }

QListWidget#navList {
  background: transparent;
  border: none;
  padding: 6px 8px;
  outline: none;
}
QListWidget#navList::item {
  padding: 10px 12px;
  border-radius: 10px;
  margin: 2px 0;
  color: #b1bac4;
  font-weight: 500;
}
QListWidget#navList::item:hover { background: #1d2430; color: #f0f6fc; }
QListWidget#navList::item:selected { background: #1f6feb; color: #ffffff; font-weight: 600; }

QGroupBox {
  background: #141921;
  border: 1px solid #252d3a;
  border-radius: 14px;
  margin-top: 14px;
  padding: 16px 16px 14px 16px;
  font-weight: 600;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 16px;
  padding: 0 8px;
  color: #8b949e;
  font-weight: 600;
}

QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #0d1117;
  border: 1px solid #30363d;
  border-radius: 8px;
  padding: 6px 11px;
  color: #e6edf3;
  selection-background-color: #1f6feb;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {
  border-color: #484f58;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QSpinBox:focus, QTextEdit:focus {
  border: 1px solid #388bfd;
}
QLineEdit:disabled, QComboBox:disabled, QPlainTextEdit:disabled {
  background: #141921;
  color: #6e7681;
  border-color: #21262d;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
  background: #161b22;
  border: 1px solid #30363d;
  border-radius: 8px;
  padding: 4px;
  selection-background-color: #1f6feb;
  selection-color: #ffffff;
  outline: none;
}

QPlainTextEdit#logView {
  font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
  font-size: 9pt;
  background: #0d1117;
  border: 1px solid #252d3a;
  border-radius: 10px;
  padding: 8px 10px;
}

QPushButton {
  background: #1f6feb;
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 7px 15px;
  font-weight: 600;
}
QPushButton:hover { background: #388bfd; }
QPushButton:pressed { background: #1a56c4; }
QPushButton:disabled { background: #1c2128; color: #6e7681; border-color: #2b323d; }

QPushButton#secondary {
  background: #21262d;
  color: #c9d1d9;
  border: 1px solid #30363d;
  font-weight: 500;
}
QPushButton#secondary:hover { background: #2d343e; color: #f0f6fc; border-color: #484f58; }
QPushButton#secondary:pressed { background: #161b22; }
QPushButton#secondary:disabled { background: #141921; color: #484f58; border-color: #21262d; }

QPushButton#danger {
  background: #cf222e;
  color: #ffffff;
  border: 1px solid transparent;
}
QPushButton#danger:hover { background: #f85149; }
QPushButton#danger:pressed { background: #b62324; }
QPushButton#danger:disabled { background: #1c2128; color: #484f58; border-color: #2b323d; }

QPushButton#success {
  background: #238636;
  color: #ffffff;
  border: 1px solid transparent;
  font-weight: 600;
}
QPushButton#success:hover { background: #2ea043; }
QPushButton#success:pressed { background: #196c2e; }
QPushButton#success:disabled { background: #1c2128; color: #484f58; border-color: #2b323d; }

QTabWidget::pane {
  background: #141921;
  border: 1px solid #252d3a;
  border-radius: 12px;
  top: -1px;
  padding: 10px;
}
QTabBar::tab {
  background: transparent;
  color: #8b949e;
  padding: 7px 14px;
  border: 1px solid transparent;
  border-radius: 8px;
  margin: 0 3px 4px 0;
}
QTabBar::tab:hover { color: #e6edf3; background: #1c222d; }
QTabBar::tab:selected {
  background: #1f6feb;
  color: #ffffff;
  font-weight: 600;
}

QProgressBar {
  border: 1px solid #2b323d;
  border-radius: 9px;
  text-align: center;
  background: #0d1117;
  color: #e6edf3;
  min-height: 18px;
  max-height: 18px;
  font-size: 8.5pt;
  font-weight: 600;
}
QProgressBar::chunk { background: #2ea043; border-radius: 8px; }

QSplitter::handle { background: #222934; width: 1px; height: 2px; border-radius: 1px; }
QStatusBar { background: #141921; color: #8b949e; border-top: 1px solid #222934; font-size: 9pt; }
QToolTip { background: #21262d; color: #f0f6fc; border: 1px solid #30363d; border-radius: 6px; padding: 5px 8px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #30363d; border-radius: 5px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #484f58; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #30363d; border-radius: 5px; min-width: 28px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QFrame#footerCard {
  background: #141921;
  border: 1px solid #252d3a;
  border-radius: 12px;
}
QMessageBox { background: #141921; }
"""

LIGHT_QSS = """
QWidget {
  font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
  font-size: 10pt;
  color: #1f2328;
}
QMainWindow, QDialog { background: #f2f5f9; }
QWidget#sidebar { background: #ffffff; border-right: 1px solid #e1e6ed; }
QLabel#brandTitle { font-size: 13.5pt; font-weight: 700; color: #1f2328; background: transparent; letter-spacing: 0.3px; }
QLabel#brandVersion { font-size: 8.5pt; color: #656d76; background: transparent; }
QLabel[role="title"] { font-size: 16pt; font-weight: 700; color: #1f2328; background: transparent; }
QLabel[role="subtitle"] { font-size: 9.5pt; color: #656d76; background: transparent; }
QLabel[role="hint"] { font-size: 9pt; color: #57606a; background: transparent; }
QLabel[role="result"] { font-size: 9.5pt; color: #24292f; background: transparent; }
QLabel[role="badge-ok"] { color: #1a7f37; font-weight: 600; background: transparent; }
QLabel[role="badge-warn"] { color: #9a6700; font-weight: 600; background: transparent; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; spacing: 8px; padding: 3px 0; }
QCheckBox:disabled, QRadioButton:disabled { color: #8c959f; }
QRadioButton::indicator {
  width: 14px;
  height: 14px;
  border-radius: 9px;
  border: 2px solid #656d76;
  background: #ffffff;
}
QRadioButton::indicator:hover {
  border-color: #0969da;
}
QRadioButton::indicator:checked {
  width: 8px;
  height: 8px;
  border-radius: 9px;
  border: 5px solid #0969da;
  background: #ffffff;
}
QRadioButton::indicator:disabled {
  border-color: #d0d7de;
  background: #f6f8fa;
}
QCheckBox::indicator, QListWidget::indicator {
  width: 14px;
  height: 14px;
  border-radius: 5px;
  border: 2px solid #656d76;
  background: #ffffff;
}
QCheckBox::indicator:hover, QListWidget::indicator:hover {
  border-color: #0969da;
}
QCheckBox::indicator:checked, QListWidget::indicator:checked {
  border-color: #0969da;
  background: #0969da;
}
QCheckBox::indicator:disabled, QListWidget::indicator:disabled {
  border-color: #d0d7de;
  background: #f6f8fa;
}

QListWidget {
  background: #ffffff;
  border: 1px solid #d8dee6;
  border-radius: 10px;
  padding: 6px;
  outline: none;
}
QListWidget::item {
  padding: 8px 10px;
  border-radius: 8px;
  margin: 1px 0;
  color: #24292f;
}
QListWidget::item:hover { background: #f0f4f8; color: #1f2328; }
QListWidget::item:selected { background: #0969da; color: #ffffff; }

QListWidget#navList {
  background: transparent;
  border: none;
  padding: 6px 8px;
  outline: none;
}
QListWidget#navList::item {
  padding: 10px 12px;
  border-radius: 10px;
  margin: 2px 0;
  color: #32383f;
  font-weight: 500;
}
QListWidget#navList::item:hover { background: #f0f4f8; color: #1f2328; }
QListWidget#navList::item:selected { background: #0969da; color: #ffffff; font-weight: 600; }

QGroupBox {
  background: #ffffff;
  border: 1px solid #e1e6ed;
  border-radius: 14px;
  margin-top: 14px;
  padding: 16px 16px 14px 16px;
  font-weight: 600;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 16px;
  padding: 0 8px;
  color: #57606a;
  font-weight: 600;
}

QLineEdit, QComboBox, QPlainTextEdit, QSpinBox, QTextEdit {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
  padding: 6px 11px;
  color: #1f2328;
  selection-background-color: #0969da;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {
  border-color: #9aa5b1;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QSpinBox:focus, QTextEdit:focus {
  border: 1px solid #0969da;
}
QLineEdit:disabled, QComboBox:disabled, QPlainTextEdit:disabled {
  background: #f6f8fa;
  color: #8c959f;
  border-color: #e1e6ed;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
  padding: 4px;
  selection-background-color: #0969da;
  selection-color: #ffffff;
  outline: none;
}

QPlainTextEdit#logView {
  font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
  font-size: 9pt;
  background: #ffffff;
  border: 1px solid #e1e6ed;
  border-radius: 10px;
  padding: 8px 10px;
}

QPushButton {
  background: #0969da;
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 7px 15px;
  font-weight: 600;
}
QPushButton:hover { background: #0860ca; }
QPushButton:pressed { background: #0757ba; }
QPushButton:disabled { background: #eaeef2; color: #8c959f; border-color: #d8dee6; }

QPushButton#secondary {
  background: #f6f8fa;
  color: #24292f;
  border: 1px solid #d0d7de;
  font-weight: 500;
}
QPushButton#secondary:hover { background: #eaeef2; border-color: #afb8c1; }
QPushButton#secondary:pressed { background: #dfe5eb; }
QPushButton#secondary:disabled { background: #f6f8fa; color: #8c959f; border-color: #e1e6ed; }

QPushButton#danger {
  background: #cf222e;
  color: #ffffff;
  border: 1px solid transparent;
}
QPushButton#danger:hover { background: #a40e26; }
QPushButton#danger:pressed { background: #82071e; }
QPushButton#danger:disabled { background: #eaeef2; color: #8c959f; border-color: #d8dee6; }

QPushButton#success {
  background: #1a7f37;
  color: #ffffff;
  border: 1px solid transparent;
  font-weight: 600;
}
QPushButton#success:hover { background: #116329; }
QPushButton#success:pressed { background: #0d4a1e; }
QPushButton#success:disabled { background: #eaeef2; color: #8c959f; border-color: #d8dee6; }

QTabWidget::pane {
  background: #ffffff;
  border: 1px solid #e1e6ed;
  border-radius: 12px;
  top: -1px;
  padding: 10px;
}
QTabBar::tab {
  background: transparent;
  color: #57606a;
  padding: 7px 14px;
  border: 1px solid transparent;
  border-radius: 8px;
  margin: 0 3px 4px 0;
}
QTabBar::tab:hover { color: #1f2328; background: #eaeef2; }
QTabBar::tab:selected {
  background: #0969da;
  color: #ffffff;
  font-weight: 600;
}

QProgressBar {
  border: 1px solid #d0d7de;
  border-radius: 9px;
  text-align: center;
  background: #eaeef2;
  color: #1f2328;
  min-height: 18px;
  max-height: 18px;
  font-size: 8.5pt;
  font-weight: 600;
}
QProgressBar::chunk { background: #1a7f37; border-radius: 8px; }

QSplitter::handle { background: #e1e6ed; width: 1px; height: 2px; border-radius: 1px; }
QStatusBar { background: #ffffff; color: #57606a; border-top: 1px solid #e1e6ed; font-size: 9pt; }
QToolTip { background: #24292f; color: #ffffff; border: none; border-radius: 6px; padding: 5px 8px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #c5cdd8; border-radius: 5px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #9aa5b1; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #c5cdd8; border-radius: 5px; min-width: 28px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QFrame#footerCard {
  background: #ffffff;
  border: 1px solid #e1e6ed;
  border-radius: 12px;
}
QMessageBox { background: #ffffff; }
"""


def _ensure_check_svg() -> str:
    """Write a crisp white checkmark SVG for QSS checkbox indicators (PyInstaller-safe)."""
    from core.paths import app_data_dir

    path = app_data_dir() / "check.svg"
    if not path.is_file():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" '
            'fill="none" stroke="#ffffff" stroke-width="2.4" '
            'stroke-linecap="round" stroke-linejoin="round">'
            '<polyline points="3.2,8.4 6.5,11.6 12.8,4.6"/></svg>'
        )
        try:
            path.write_text(svg, encoding="utf-8")
        except OSError:
            return ""
    return path.as_posix()


def apply_theme(app: QApplication, theme: str) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    check_url = _ensure_check_svg()
    check_rule = (
        f'\nQCheckBox::indicator:checked, QListWidget::indicator:checked {{ image: url("{check_url}"); }}'
        if check_url
        else ""
    )
    if theme == "light":
        palette.setColor(QPalette.ColorRole.Window, QColor("#f2f5f9"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#1f2328"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#1f2328"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#f6f8fa"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#24292f"))
        app.setPalette(palette)
        app.setStyleSheet(LIGHT_QSS + check_rule)
    else:
        palette.setColor(QPalette.ColorRole.Window, QColor("#0d1117"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#e6edf3"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#0d1117"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#e6edf3"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#21262d"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#c9d1d9"))
        app.setPalette(palette)
        app.setStyleSheet(DARK_QSS + check_rule)
