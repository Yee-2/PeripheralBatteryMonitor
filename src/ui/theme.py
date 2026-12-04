"""Modern Glass Slate Dark & Light Fluent QSS themes with semantic palettes and 5-tier button system."""

from __future__ import annotations

DARK_PALETTE: dict[str, str] = {
    "bg": "#0B1120",
    "surface": "#111827",
    "card": "#162033",
    "card_hover": "#1B2840",
    "card_selected": "#1E2D47",
    "elevated": "#1E293B",
    "input": "#0F172A",
    "border": "#253349",
    "border_strong": "#334155",
    "accent": "#38BDF8",
    "accent_solid": "#0284C7",
    "text": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "text_dim": "#64748B",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "art_bg": "#0D1526",
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#F1F5F9",
    "surface": "#FFFFFF",
    "card": "#FFFFFF",
    "card_hover": "#F8FAFC",
    "card_selected": "#EFF6FF",
    "elevated": "#F8FAFC",
    "input": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "accent": "#0284C7",
    "accent_solid": "#0284C7",
    "text": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "text_dim": "#64748B",
    "success": "#059669",
    "warning": "#D97706",
    "danger": "#DC2626",
    "art_bg": "#F1F5F9",
}


def get_palette(theme: str = "dark") -> dict[str, str]:
    return LIGHT_PALETTE if theme == "light" else DARK_PALETTE


DARK_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #F1F5F9;
    background-color: #0B1120;
}
QMainWindow, QDialog {
    background-color: #0B1120;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #94A3B8;
    font-size: 11.5px;
}
QLabel[role="hint"] {
    color: #94A3B8;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #38BDF8;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="paramLabel"] {
    color: #F1F5F9;
    font-size: 12.5px;
    font-weight: 600;
}
QLabel[role="valueLabel"] {
    color: #38BDF8;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #FBBF24;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(245, 158, 11, 0.18);
    color: #FBBF24;
    border: 1px solid rgba(245, 158, 11, 0.45);
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: rgba(148, 163, 184, 0.14);
    color: #94A3B8;
    border: 1px solid rgba(148, 163, 184, 0.25);
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #CBD5E1;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: #0F172A;
    color: #CBD5E1;
    border: 1px solid #253349;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: #243247;
    color: #CBD5E1;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel#DeviceArtBox {
    background-color: #0D1526;
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 12px;
}
QFrame#TopBar {
    background-color: #111827;
    border-bottom: 1px solid #1F2937;
}
QLabel#AppTitle {
    font-size: 17.5px;
    font-weight: 700;
    color: #F8FAFC;
}
QLabel#SubtitleLabel {
    font-size: 11.5px;
    color: #94A3B8;
}
QFrame#SummaryPill {
    background-color: #1A2436;
    border: 1px solid #2C3C56;
    border-radius: 10px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #283548;
    border-color: #475569;
}
QPushButton:pressed {
    background-color: #0F172A;
}
QPushButton:disabled {
    background-color: #151E2E;
    color: #475569;
    border-color: #1E293B;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284C7, stop:1 #0EA5E9);
    color: #FFFFFF;
    border: 1px solid #38BDF8;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0EA5E9, stop:1 #38BDF8);
}
QPushButton#PrimaryButton:pressed {
    background-color: #0369A1;
}
QPushButton#PrimaryButton:disabled {
    background: #172538;
    color: #475569;
    border-color: #223047;
}
QPushButton[btnRole="ghost"], QPushButton[btnRole="icon"] {
    background-color: rgba(30, 41, 59, 0.55);
    color: #CBD5E1;
    border: 1px solid #29364B;
    border-radius: 8px;
    padding: 6px 10px;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #253349;
    border-color: #38BDF8;
    color: #FFFFFF;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: rgba(14, 165, 233, 0.20);
    border-color: #38BDF8;
    color: #38BDF8;
}
QPushButton[filterTab="true"] {
    background-color: #151F32;
    color: #94A3B8;
    border: 1px solid #1E293B;
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:hover {
    color: #E2E8F0;
    border-color: #334155;
}
QPushButton[filterTab="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton[segmented="true"] {
    background-color: #0F172A;
    color: #94A3B8;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton[segmented="true"]:hover {
    color: #F8FAFC;
    border-color: #475569;
}
QPushButton[segmented="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton[presetChip="true"] {
    background-color: #0F172A;
    color: #94A3B8;
    border: 1px solid #283548;
    border-radius: 11px;
    padding: 3px 9px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(14, 165, 233, 0.22);
    border-color: #38BDF8;
    color: #38BDF8;
}
QPushButton#PinButton {
    background-color: transparent;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: #94A3B8;
}
QPushButton#PinButton:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
}
QPushButton#PinButton:checked {
    background-color: rgba(14, 165, 233, 0.22);
    border-color: #38BDF8;
    color: #38BDF8;
}

QFrame#DeviceCard {
    background-color: #162033;
    border: 1px solid #253349;
    border-radius: 14px;
}
QFrame#DeviceCard:hover {
    border-color: #38BDF8;
    background-color: #1B2840;
}
QFrame#DeviceCard[selected="true"] {
    background-color: #1E2D47;
    border: 1.5px solid #38BDF8;
}
QFrame#DetailHeaderCard, QFrame#ControlSection {
    background-color: #162033;
    border: 1px solid #253349;
    border-radius: 14px;
}
QFrame#ParamRow {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(245, 158, 11, 0.06);
    border: 1px solid rgba(245, 158, 11, 0.36);
    border-radius: 10px;
}
QFrame#StickyActionFooter {
    background-color: #131D30;
    border: 1px solid #293852;
    border-radius: 12px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #172338;
    border: 1px solid rgba(245, 158, 11, 0.55);
}
QFrame#EmptyCard {
    background-color: #131C2E;
    border: 1px dashed #334155;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(15, 23, 42, 240);
    border: 1px solid #38BDF8;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #0F172A;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #0EA5E9;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #F8FAFC;
    border: 2px solid #38BDF8;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #38BDF8;
    border-color: #FFFFFF;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QTabWidget::pane {
    border: 1px solid #334155;
    border-radius: 10px;
    background-color: #151F32;
    padding: 8px;
}
QTabBar::tab {
    background-color: #1E293B;
    color: #94A3B8;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 5px 8px;
}
QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #162033;
    border: 1px solid #334155;
    border-radius: 8px;
    gridline-color: #1E293B;
}
QHeaderView::section {
    background-color: #1E293B;
    color: #CBD5E1;
    border: none;
    padding: 6px;
    font-weight: 600;
}
QCheckBox {
    spacing: 8px;
    background-color: transparent;
}
QMenu {
    background-color: #111827;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
"""

LIGHT_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #0F172A;
    background-color: #F1F5F9;
}
QMainWindow, QDialog {
    background-color: #F1F5F9;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #64748B;
    font-size: 11.5px;
}
QLabel[role="hint"] {
    color: #64748B;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #0284C7;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="paramLabel"] {
    color: #0F172A;
    font-size: 12.5px;
    font-weight: 600;
}
QLabel[role="valueLabel"] {
    color: #0284C7;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #D97706;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(217, 119, 6, 0.14);
    color: #B45309;
    border: 1px solid rgba(217, 119, 6, 0.42);
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #334155;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: #F1F5F9;
    color: #334155;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: #E2E8F0;
    color: #334155;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel#DeviceArtBox {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 12px;
}
QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}
QLabel#AppTitle {
    font-size: 17.5px;
    font-weight: 700;
    color: #0F172A;
}
QLabel#SubtitleLabel {
    font-size: 11.5px;
    color: #64748B;
}
QFrame#SummaryPill {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background-color: #E2E8F0;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284C7, stop:1 #0EA5E9);
    color: #FFFFFF;
    border: 1px solid #0284C7;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0369A1, stop:1 #0284C7);
}
QPushButton#PrimaryButton:pressed {
    background-color: #075985;
}
QPushButton#PrimaryButton:disabled {
    background: #E2E8F0;
    color: #94A3B8;
    border-color: #CBD5E1;
}
QPushButton[btnRole="ghost"], QPushButton[btnRole="icon"] {
    background-color: #F8FAFC;
    color: #334155;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 6px 10px;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #EFF6FF;
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: rgba(2, 132, 199, 0.14);
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[filterTab="true"] {
    background-color: #E2E8F0;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:hover {
    color: #0F172A;
    border-color: #94A3B8;
}
QPushButton[filterTab="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0284C7;
}
QPushButton[segmented="true"] {
    background-color: #F8FAFC;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton[segmented="true"]:hover {
    color: #0F172A;
    border-color: #94A3B8;
}
QPushButton[segmented="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0284C7;
}
QPushButton[presetChip="true"] {
    background-color: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 11px;
    padding: 3px 9px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(2, 132, 199, 0.14);
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton#PinButton {
    background-color: transparent;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: #64748B;
}
QPushButton#PinButton:hover {
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton#PinButton:checked {
    background-color: rgba(2, 132, 199, 0.14);
    border-color: #0284C7;
    color: #0284C7;
}

QFrame#DeviceCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}
QFrame#DeviceCard:hover {
    border-color: #0EA5E9;
    background-color: #F8FAFC;
}
QFrame#DeviceCard[selected="true"] {
    background-color: #EFF6FF;
    border: 1.5px solid #0284C7;
}
QFrame#DetailHeaderCard, QFrame#ControlSection {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}
QFrame#ParamRow {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(217, 119, 6, 0.06);
    border: 1px solid rgba(217, 119, 6, 0.35);
    border-radius: 10px;
}
QFrame#StickyActionFooter {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 12px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #FFFBEB;
    border: 1px solid #F59E0B;
}
QFrame#EmptyCard {
    background-color: #FFFFFF;
    border: 1px dashed #CBD5E1;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(15, 23, 42, 240);
    color: #FFFFFF;
    border: 1px solid #0EA5E9;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #E2E8F0;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #0284C7;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2px solid #0284C7;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #0EA5E9;
    border-color: #0284C7;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #CBD5E1;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QTabWidget::pane {
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    background-color: #FFFFFF;
    padding: 8px;
}
QTabBar::tab {
    background-color: #E2E8F0;
    color: #475569;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 5px 8px;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    gridline-color: #E2E8F0;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    border: none;
    padding: 6px;
    font-weight: 600;
}
QCheckBox {
    spacing: 8px;
    background-color: transparent;
}
QMenu {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_QSS if theme == "light" else DARK_QSS
