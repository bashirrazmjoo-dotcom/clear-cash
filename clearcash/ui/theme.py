"""Dark theme: navy background, dark-gray cards, blue / turquoise accents."""

BG = "#0A1226"
SIDEBAR = "#0D1733"
CARD = "#1B2433"
CARD_BORDER = "#283449"
INPUT = "#121B2E"
TEXT = "#E6EDF7"
MUTED = "#8A97AB"
BLUE = "#2F7BFF"
TEAL = "#14C8C0"
GREEN = "#2FBF71"
RED = "#E5484D"
AMBER = "#E5A23C"

GRADIENT = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE}, stop:1 {TEAL})"
GRADIENT_HOVER = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4D8DFF, stop:1 #2AD9D1)"

def build_stylesheet(rtl: bool = False) -> str:
    """Return the application stylesheet; ``rtl`` mirrors the sidebar accents for Persian."""
    align = "right" if rtl else "left"
    end = "left" if rtl else "right"
    fonts = (
        '"Vazirmatn", "Segoe UI", "Tahoma", "Noto Sans Arabic", "Noto Sans", sans-serif'
        if rtl else '"Segoe UI", "Inter", "Noto Sans", sans-serif'
    )
    return f"""
* {{ font-family: {fonts}; font-size: 13px; color: {TEXT}; }}
QMainWindow, QWidget#Root, QDialog, QMessageBox {{ background: {BG}; }}
QWidget#Page {{ background: {BG}; }}
QLabel {{ background: transparent; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#PageTitle {{ font-size: 24px; font-weight: 700; }}
QLabel#Brand {{ font-size: 20px; font-weight: 800; color: {TEAL}; letter-spacing: 2px; }}
QLabel#Tagline {{ color: {MUTED}; font-size: 12px; }}
QLabel#StatValue {{ font-size: 24px; font-weight: 700; color: {TEXT}; }}
QLabel#StatTitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#Good {{ color: {GREEN}; }}
QLabel#Warn {{ color: {AMBER}; }}
QLabel#Bad {{ color: {RED}; }}

QFrame#Sidebar {{ background: {SIDEBAR}; border-{end}: 1px solid {CARD_BORDER}; }}
QFrame#Card {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px; }}
QFrame#Banner {{ background: #10304A; border: 1px solid {BLUE}; border-radius: 12px; }}

QPushButton {{
    background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 8px; padding: 8px 16px;
}}
QPushButton:hover {{ border-color: {TEAL}; }}
QPushButton:disabled {{ color: #5B677C; border-color: #1F293A; }}
QPushButton#Primary {{
    background: {GRADIENT}; border: none; color: white; font-weight: 700; padding: 10px 22px;
}}
QPushButton#Primary:hover {{ background: {GRADIENT_HOVER}; }}
QPushButton#Primary:disabled {{ background: #26334A; color: #6D7A90; }}
QPushButton#Danger {{ background: {RED}; border: none; color: white; font-weight: 700; padding: 10px 22px; }}
QPushButton#Danger:hover {{ background: #F0585D; }}
QPushButton#Danger:disabled {{ background: #3A2A33; color: #7E6A72; }}
QPushButton#Nav {{
    background: transparent; border: none; border-radius: 10px; text-align: {align};
    padding: 11px 16px; color: {MUTED}; font-size: 14px;
}}
QPushButton#Nav:hover {{ background: #14203D; color: {TEXT}; }}
QPushButton#Nav:checked {{ background: #12294F; color: white; font-weight: 700; border-{align}: 3px solid {TEAL}; }}

QProgressBar {{
    background: {INPUT}; border: 1px solid {CARD_BORDER}; border-radius: 8px;
    text-align: center; height: 18px; color: {TEXT};
}}
QProgressBar::chunk {{ background: {GRADIENT}; border-radius: 7px; }}

QLineEdit, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {INPUT}; border: 1px solid {CARD_BORDER}; border-radius: 8px; padding: 7px 10px;
    selection-background-color: {BLUE};
}}
QLineEdit:focus, QSpinBox:focus {{ border-color: {TEAL}; }}

QComboBox {{
    background: {INPUT}; border: 1px solid {CARD_BORDER}; border-radius: 8px; padding: 6px 12px; color: {TEXT};
}}
QComboBox:hover, QComboBox:focus {{ border-color: {TEAL}; }}
QComboBox QAbstractItemView {{
    background: {CARD}; color: {TEXT}; border: 1px solid {CARD_BORDER};
    selection-background-color: #1B3A63; selection-color: white; outline: 0;
}}

QTreeWidget, QTableWidget {{
    background: {CARD}; alternate-background-color: #1F2A3B; border: 1px solid {CARD_BORDER};
    border-radius: 10px; gridline-color: {CARD_BORDER}; outline: 0;
}}
QTreeWidget::item, QTableWidget::item {{ padding: 5px 4px; }}
QTreeWidget::item:selected, QTableWidget::item:selected {{ background: #1B3A63; color: white; }}
QHeaderView::section {{
    background: #16202F; color: {MUTED}; border: none; border-bottom: 1px solid {CARD_BORDER};
    padding: 8px 6px; font-weight: 600;
}}
QTreeView::indicator, QCheckBox::indicator {{
    width: 16px; height: 16px; border: 1px solid #44566F; border-radius: 4px; background: {INPUT};
}}
QTreeView::indicator:checked, QCheckBox::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}
QTreeView::indicator:indeterminate {{ background: {BLUE}; border-color: {BLUE}; }}

QTabWidget::pane {{ border: 1px solid {CARD_BORDER}; border-radius: 10px; top: -1px; }}
QTabBar::tab {{ background: transparent; padding: 9px 18px; color: {MUTED}; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: white; border-bottom: 2px solid {TEAL}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #33435E; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #33435E; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {TEAL}; padding: 4px; }}
"""


STYLESHEET = build_stylesheet(False)
