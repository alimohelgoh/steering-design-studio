"""Visual identity: colour tokens, a fixed light palette and the stylesheet.

The palette is set explicitly so that Windows dark mode cannot turn popups,
menus or dialogs dark while the rest of the window stays light.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

# chrome and surfaces
CHROME = "#F3F3F3"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F7F8FA"
BORDER = "#D4D4D4"
BORDER_LIGHT = "#E4E4E4"
INK = "#1E1E1E"
INK_2 = "#444444"
MUTED = "#6E6E6E"

# accent (File tab, selection)
ACCENT = "#2B65C1"
ACCENT_DARK = "#1F4F9E"
SELECT = "#CCE4F7"
SELECT_BORDER = "#7EB4EA"
HOVER = "#E5F1FB"
HOVER_BORDER = "#A9CFF0"

OK = "#1E7B34"
BAD = "#C42B1C"
WARN = "#8A5A00"

FONT_FAMILY = "Segoe UI"
FONT_PT = 9


def light_palette() -> QPalette:
    p = QPalette()
    c = {
        QPalette.Window: CHROME, QPalette.WindowText: INK, QPalette.Base: SURFACE,
        QPalette.AlternateBase: SURFACE_ALT, QPalette.ToolTipBase: "#FFFFE1",
        QPalette.ToolTipText: INK, QPalette.PlaceholderText: "#8A8A8A", QPalette.Text: INK,
        QPalette.Button: "#FDFDFD", QPalette.ButtonText: INK, QPalette.BrightText: "#FFFFFF",
        QPalette.Light: "#FFFFFF", QPalette.Midlight: "#EAEAEA", QPalette.Mid: "#BDBDBD",
        QPalette.Dark: "#9E9E9E", QPalette.Shadow: "#7A7A7A", QPalette.Highlight: ACCENT,
        QPalette.HighlightedText: "#FFFFFF", QPalette.Link: ACCENT, QPalette.LinkVisited: ACCENT_DARK,
    }
    for role, col in c.items():
        p.setColor(QPalette.All, role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#A0A0A0"))
    p.setColor(QPalette.Disabled, QPalette.Base, QColor("#F4F4F4"))
    return p


STYLESHEET = f"""
QWidget {{ font-family: "{FONT_FAMILY}"; font-size: {FONT_PT}pt; color: {INK}; }}
QMainWindow, #Chrome {{ background: {CHROME}; }}
QToolTip {{ background: #FFFFE1; color: {INK}; border: 1px solid #A0A0A0; padding: 3px 5px; }}

/* tab row */
#TabRow {{ background: {CHROME}; }}
#FileTab {{ color: white; font-weight: 600; padding: 4px 20px; border: 1px solid {ACCENT_DARK};
            border-bottom: none; border-top-left-radius: 3px; border-top-right-radius: 3px;
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4A88E0, stop:1 {ACCENT}); }}
#FileTab:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #5A96EA, stop:1 #3271CF); }}
#FileTab:checked {{ background: {ACCENT_DARK}; }}
#ViewTab {{ background: transparent; border: 1px solid transparent; border-bottom: none; padding: 4px 16px;
            color: {INK_2}; border-top-left-radius: 3px; border-top-right-radius: 3px; }}
#ViewTab:hover {{ color: {ACCENT}; }}
#ViewTab:checked {{ background: {SURFACE}; border-color: {BORDER}; color: {INK}; }}
#ViewTab:disabled {{ color: #A8A8A8; }}
#HelpCorner {{ border: none; background: transparent; padding: 2px; }}
#HelpCorner:hover {{ background: {HOVER}; }}

/* ribbon */
#Ribbon {{ background: {SURFACE}; border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER}; }}
#RibbonGroupLabel {{ color: {MUTED}; font-size: 8pt; }}
#RibbonSep {{ background: {BORDER_LIGHT}; }}
QToolButton#RibbonButton {{ border: 1px solid transparent; border-radius: 2px; padding: 2px 4px; background: transparent; }}
QToolButton#RibbonButton:hover {{ background: {HOVER}; border-color: {HOVER_BORDER}; }}
QToolButton#RibbonButton:pressed, QToolButton#RibbonButton:checked {{ background: {SELECT}; border-color: {SELECT_BORDER}; }}
QToolButton#RibbonButton:disabled {{ color: #A8A8A8; }}

/* content */
#Page {{ background: {CHROME}; }}
#PageTitle {{ font-size: 11pt; font-weight: 600; }}
#Muted {{ color: {MUTED}; }}
QGroupBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 2px; margin-top: 18px;
             padding: 4px 8px 6px 8px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 2px; top: 1px;
                    padding: 0 2px; color: {INK}; }}
QGroupBox QLabel, QGroupBox QCheckBox {{ font-weight: normal; }}
#FieldUnit {{ color: {MUTED}; }}
#FieldError {{ color: {BAD}; font-size: 8pt; }}

QLineEdit {{ background: {SURFACE}; border: 1px solid #BDBDBD; border-radius: 2px; padding: 2px 5px;
             selection-background-color: {ACCENT}; min-height: 18px; }}
QLineEdit:hover {{ border-color: #8F8F8F; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QLineEdit:disabled {{ background: #F4F4F4; color: #9A9A9A; border-color: #D8D8D8; }}
QLineEdit[error="true"] {{ border-color: {BAD}; background: #FFF5F4; }}
QComboBox {{ background: {SURFACE}; color: {INK}; border: 1px solid #BDBDBD; border-radius: 2px;
             padding: 2px 6px; min-height: 18px; }}
QComboBox:hover {{ border-color: #8F8F8F; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; color: {INK}; border: 1px solid #8F8F8F;
                               selection-background-color: {SELECT}; selection-color: {INK}; outline: 0; }}
QComboBox QAbstractItemView::item {{ min-height: 22px; padding: 0 6px; color: {INK}; background: {SURFACE}; }}
QComboBox QAbstractItemView::item:selected {{ background: {SELECT}; color: {INK}; }}

QPushButton {{ background: #FDFDFD; border: 1px solid #ADADAD; border-radius: 2px; padding: 4px 14px; min-height: 16px; }}
QPushButton:hover {{ background: {HOVER}; border-color: {HOVER_BORDER}; }}
QPushButton:pressed {{ background: {SELECT}; border-color: {SELECT_BORDER}; }}
QPushButton:disabled {{ color: #A8A8A8; background: #F4F4F4; border-color: #D5D5D5; }}
QPushButton:default {{ border-color: {ACCENT}; }}
QPushButton#LinkButton {{ border: none; background: transparent; color: {ACCENT}; padding: 0 4px; }}
QPushButton#LinkButton:hover {{ text-decoration: underline; }}

QListWidget, QTreeWidget, QTableWidget {{ background: {SURFACE}; border: 1px solid {BORDER};
    alternate-background-color: {SURFACE_ALT}; outline: 0; }}
QListWidget::item {{ padding: 5px 8px; border: 1px solid transparent; }}
QListWidget::item:hover, QTreeWidget::item:hover {{ background: {HOVER}; }}
QListWidget::item:selected, QTreeWidget::item:selected {{ background: {SELECT}; color: {INK};
    border: 1px solid {SELECT_BORDER}; }}
QTreeWidget::item {{ padding: 3px 2px; }}
QHeaderView::section {{ background: #F5F5F5; color: {INK_2}; border: none; border-right: 1px solid {BORDER_LIGHT};
                        border-bottom: 1px solid {BORDER}; padding: 4px 6px; }}
QTableWidget {{ gridline-color: {BORDER_LIGHT}; }}
QTableWidget::item:selected {{ background: {SELECT}; color: {INK}; }}

QTabWidget::pane {{ border: 1px solid {BORDER}; background: {SURFACE}; top: -1px; }}
QTabBar::tab {{ background: #ECECEC; border: 1px solid {BORDER}; padding: 4px 12px; margin-right: -1px; }}
QTabBar::tab:selected {{ background: {SURFACE}; border-bottom-color: {SURFACE}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QSplitter::handle {{ background: {CHROME}; }}

/* info bars (Windows style) */
#InfoBar[kind="error"] {{ background: #FDE7E9; border: 1px solid #F1B6BC; }}
#InfoBar[kind="warn"]  {{ background: #FFF4CE; border: 1px solid #EED48A; }}
#InfoBar[kind="info"]  {{ background: #E8F1FB; border: 1px solid #B3D3F2; }}
#InfoBar[kind="ok"]    {{ background: #DFF6DD; border: 1px solid #A8D8A4; }}

/* status bar */
QStatusBar {{ background: #E9E9E9; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ color: {INK_2}; padding: 0 4px; }}
QStatusBar::item {{ border: none; }}
QProgressBar {{ border: 1px solid #BDBDBD; background: white; border-radius: 1px; max-height: 10px; }}
QProgressBar::chunk {{ background: {ACCENT}; }}

/* File menu (backstage) */
#BackstageNav {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #E9F0FA, stop:1 #BED3EF);
                 border-right: 1px solid #A9C2E3; }}
QPushButton#BackItem, QPushButton#BackAction {{ text-align: left; border: none; border-radius: 0;
    background: transparent; color: {INK}; padding: 7px 16px; }}
QPushButton#BackItem {{ font-size: 10pt; padding: 9px 16px; }}
QPushButton#BackItem:hover, QPushButton#BackAction:hover {{ background: rgba(255, 255, 255, 150); }}
QPushButton#BackItem:checked, QPushButton#BackAction:checked {{ background: {ACCENT}; color: white; }}
QPushButton#BackAction:disabled {{ color: #8C99AA; background: transparent; }}
#BackContent {{ background: {SURFACE}; }}
QStackedWidget#BackStack {{ background: {SURFACE}; }}
#BackTitle {{ font-size: 11pt; font-weight: 600; color: #2D2D2D; padding-bottom: 4px;
              border-bottom: 1px dashed #A8A8A8; }}
QPushButton#Tile {{ background: #F4F7FB; border: 1px solid #C5D3E6; border-radius: 2px; padding: 6px; }}
QPushButton#Tile:hover {{ background: {HOVER}; border-color: {HOVER_BORDER}; }}
QPushButton#Tile:disabled {{ color: #A8A8A8; background: #F7F7F7; border-color: #DDDDDD; }}
QFrame#RecentRow {{ background: transparent; border: 1px solid transparent; }}
QFrame#RecentRow:hover {{ background: {HOVER}; border: 1px solid {HOVER_BORDER}; }}
QToolButton#PinButton {{ border: none; background: transparent; padding: 2px; }}
QToolButton#PinButton:hover {{ background: {SELECT}; }}

/* plot toolbar */
QToolButton#PlotTool {{ border: 1px solid transparent; border-radius: 2px; padding: 3px; background: transparent; }}
QToolButton#PlotTool:hover {{ background: {HOVER}; border-color: {HOVER_BORDER}; }}
QToolButton#PlotTool:checked {{ background: {SELECT}; border-color: {SELECT_BORDER}; }}
#Readout {{ color: {INK_2}; }}

/* primary action and quick access */
QPushButton#Primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT_DARK}; padding: 4px 16px; border-radius: 2px; }}
QPushButton#Primary:hover {{ background: {ACCENT_DARK}; }}
QPushButton#Primary:disabled {{ background: #A9B9D6; border-color: #A9B9D6; }}
QToolButton#QuickAccess {{ border: 1px solid transparent; padding: 2px; background: transparent; }}
QToolButton#QuickAccess:hover {{ background: {HOVER}; border-color: {HOVER_BORDER}; }}
"""
