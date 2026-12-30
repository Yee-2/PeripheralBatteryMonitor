"""Modern Linear / Fluent 2 Glass Slate Dark & Light QSS themes with micro-borders and semantic palettes."""

from __future__ import annotations

DARK_PALETTE: dict[str, str] = {
    "bg": "#090E1A",
    "surface": "#101726",
    "card": "#172236",
    "card_hover": "#1D2B44",
    "card_selected": "#1F304D",
    "elevated": "#1E293B",
    "input": "#0E1628",
    "border": "#26354C",
    "border_strong": "#374963",
    "accent": "#38BDF8",
    "accent_solid": "#0284C7",
    "text": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#9AA8BE",
    "text_dim": "#64748B",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "art_bg": "#0D1526",
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#EEF2F6",
    "surface": "#FFFFFF",
    "card": "#FFFFFF",
    "card_hover": "#F8FAFC",
    "card_selected": "#EFF6FF",
    "elevated": "#F8FAFC",
    "input": "#FFFFFF",
    "border": "#DCE4EE",
    "border_strong": "#C3CFDE",
    "accent": "#0284C7",
    "accent_solid": "#0284C7",
    "text": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#475569",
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
    background-color: transparent;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #090E1A;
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
    background-color: rgba(245, 158, 11, 0.16);
    color: #FBBF24;
    border: 1px solid rgba(245, 158, 11, 0.45);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: rgba(148, 163, 184, 0.12);
    color: #94A3B8;
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #CBD5E1;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: rgba(30, 41, 59, 0.9);
    color: #CBD5E1;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 1px 8px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: rgba(51, 65, 85, 0.45);
    color: #CBD5E1;
    border: 1px solid rgba(71, 85, 105, 0.45);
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
    border-bottom: 1px solid #1E293B;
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
    background-color: #172133;
    border: 1px solid #2A3A54;
    border-radius: 10px;
}
QFrame#FilterTrack, QFrame#SegmentedGroup {
    background-color: #0F172A;
    border: 1px solid #223047;
    border-radius: 11px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #27354A;
    border-color: #475569;
    color: #FFFFFF;
}
QPushButton:pressed {
    background-color: #141E30;
}
QPushButton:disabled {
    background-color: #151E2E;
    color: #64748B;
    border-color: #1E293B;
}
QPushButton:focus {
    border-color: #7DD3FC;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284C7, stop:1 #0EA5E9);
    color: #FFFFFF;
    border: 1px solid rgba(125, 211, 252, 0.45);
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0EA5E9, stop:1 #38BDF8);
    border-color: #7DD3FC;
}
QPushButton#PrimaryButton:pressed {
    background-color: #0369A1;
}
QPushButton#PrimaryButton:focus {
    border-color: #BAE6FD;
}
QPushButton#PrimaryButton:disabled {
    background: #172436;
    color: #64748B;
    border: 1px solid #223047;
}
QPushButton[btnRole="secondary"] {
    background-color: #192438;
    color: #E2E8F0;
    border: 1px solid #2D3E58;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #223049;
    border-color: #38BDF8;
    color: #FFFFFF;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: #141D2E;
    color: #64748B;
    border-color: #1E293B;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #141D2E;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #7DD3FC;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #CBD5E1;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 0 12px;
}
QPushButton[btnRole="icon"] {
    background-color: rgba(30, 41, 59, 0.38);
    color: #CBD5E1;
    border: 1px solid transparent;
    border-radius: 12px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #253349;
    border-color: #38BDF8;
    color: #FFFFFF;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: #1E293B;
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #7DD3FC;
}
QPushButton[btnRole="icon"]:disabled {
    background-color: transparent;
    border-color: transparent;
    color: #64748B;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: rgba(14, 165, 233, 0.22);
    border-color: #38BDF8;
    color: #38BDF8;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #94A3B8;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:hover {
    color: #F1F5F9;
    background-color: rgba(51, 65, 85, 0.35);
}
QPushButton[filterTab="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: rgba(125, 211, 252, 0.45);
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #94A3B8;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 11px;
    font-size: 12px;
}
QPushButton[segmented="true"]:hover {
    color: #F8FAFC;
    background-color: rgba(51, 65, 85, 0.35);
}
QPushButton[segmented="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: rgba(125, 211, 252, 0.45);
}
QPushButton[presetChip="true"] {
    background-color: #111A2C;
    color: #94A3B8;
    border: 1px solid #28364E;
    border-radius: 8px;
    padding: 3px 10px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
    background-color: #1A2740;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(14, 165, 233, 0.20);
    border-color: #38BDF8;
    color: #38BDF8;
}
QPushButton#PinButton {
    background-color: rgba(15, 23, 42, 0.55);
    border: 1px solid #2E3F5B;
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 11.5px;
    color: #94A3B8;
}
QPushButton#PinButton:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
    background-color: #1E2D47;
}
QPushButton#PinButton:checked {
    background-color: rgba(14, 165, 233, 0.22);
    border-color: #38BDF8;
    color: #38BDF8;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 9px;
}
QFrame#ModernStepper:hover {
    border-color: #475569;
}
QLabel#StepperText {
    color: #F1F5F9;
    font-size: 12px;
    font-weight: 600;
    padding: 0 8px;
}
QPushButton#StepperBtn {
    background-color: #192438;
    border: none;
    border-radius: 6px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #24344F;
}
QPushButton#StepperBtn:pressed {
    background-color: #0284C7;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#SubTabBar {
    border-bottom: 1px solid #1E293B;
}
QFrame#KpiCard {
    background-color: #0F172A;
    border: 1px solid #253349;
    border-radius: 10px;
}
QLabel[role="kpiLabel"] {
    color: #94A3B8;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #F1F5F9;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #94A3B8;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #E2E8F0;
}
QPushButton[subTab="true"]:checked {
    color: #38BDF8;
    border-bottom: 2px solid #38BDF8;
}
QFrame#SettingCard:hover {
    border-color: #334561;
    background-color: #192439;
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
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QTabWidget::pane {
    border: 1px solid #26354D;
    border-radius: 12px;
    background-color: #11192B;
    padding: 8px;
    margin-top: 6px;
}
QTabBar::tab {
    background-color: #162033;
    color: #94A3B8;
    border: 1px solid #253349;
    padding: 7px 14px;
    margin-right: 6px;
    border-radius: 9px;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #F1F5F9;
    border-color: #38BDF8;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QComboBox {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 6px 32px 6px 12px;
    font-size: 12px;
    font-weight: 600;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #38BDF8;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    selection-background-color: rgba(56, 189, 248, 0.18);
    selection-color: #F8FAFC;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 7px;
    color: #E2E8F0;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: rgba(56, 189, 248, 0.18);
    color: #F8FAFC;
}
QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 10px;
}
QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #162033;
    border: 1px solid #26354D;
    border-radius: 10px;
    gridline-color: #1E293B;
}
QHeaderView::section {
    background-color: #1E293B;
    color: #CBD5E1;
    border: none;
    padding: 7px 10px;
    font-weight: 600;
}
QMenu {
    background-color: #111827;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QToolTip {
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px 8px;
}
"""

LIGHT_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #0F172A;
    background-color: transparent;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #EEF2F6;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #475569;
    font-size: 11.5px;
}
QLabel[role="hint"] {
    color: #475569;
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
    background-color: rgba(217, 119, 6, 0.12);
    color: #B45309;
    border: 1px solid rgba(217, 119, 6, 0.40);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #334155;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: #F8FAFC;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 1px 8px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel#DeviceArtBox {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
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
QFrame#FilterTrack, QFrame#SegmentedGroup {
    background-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 11px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #0EA5E9;
    color: #0284C7;
}
QPushButton:pressed {
    background-color: #EFF6FF;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton:focus {
    border-color: #0284C7;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284C7, stop:1 #0EA5E9);
    color: #FFFFFF;
    border: 1px solid #0284C7;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0369A1, stop:1 #0284C7);
}
QPushButton#PrimaryButton:pressed {
    background-color: #075985;
}
QPushButton#PrimaryButton:focus {
    border-color: #BAE6FD;
}
QPushButton#PrimaryButton:disabled {
    background: #E2E8F0;
    color: #94A3B8;
    border: 1px solid #CBD5E1;
}
QPushButton[btnRole="secondary"] {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #F0F9FF;
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #E0F2FE;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #0284C7;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #334155;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 0 12px;
}
QPushButton[btnRole="icon"] {
    background-color: rgba(248, 250, 252, 0.9);
    color: #334155;
    border: 1px solid transparent;
    border-radius: 12px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #EFF6FF;
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: #DBEAFE;
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #0284C7;
}
QPushButton[btnRole="icon"]:disabled {
    background-color: transparent;
    border-color: transparent;
    color: #94A3B8;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: rgba(2, 132, 199, 0.12);
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #475569;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:hover {
    color: #0F172A;
    background-color: rgba(255, 255, 255, 0.55);
}
QPushButton[filterTab="true"]:checked {
    background-color: #FFFFFF;
    color: #0284C7;
    border-color: #CBD5E1;
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #475569;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 11px;
    font-size: 12px;
}
QPushButton[segmented="true"]:hover {
    color: #0F172A;
    background-color: rgba(255, 255, 255, 0.65);
}
QPushButton[segmented="true"]:checked {
    background-color: #FFFFFF;
    color: #0284C7;
    border-color: #CBD5E1;
}
QPushButton[presetChip="true"] {
    background-color: #F8FAFC;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 3px 10px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #0284C7;
    color: #0284C7;
    background-color: #EFF6FF;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(2, 132, 199, 0.12);
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton#PinButton {
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 11.5px;
    color: #475569;
}
QPushButton#PinButton:hover {
    border-color: #0284C7;
    color: #0284C7;
    background-color: #EFF6FF;
}
QPushButton#PinButton:checked {
    background-color: rgba(2, 132, 199, 0.14);
    border-color: #0284C7;
    color: #0284C7;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 9px;
}
QFrame#ModernStepper:hover {
    border-color: #0EA5E9;
}
QLabel#StepperText {
    color: #0F172A;
    font-size: 12px;
    font-weight: 600;
    padding: 0 8px;
}
QPushButton#StepperBtn {
    background-color: #F1F5F9;
    border: none;
    border-radius: 6px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #E0F2FE;
}
QPushButton#StepperBtn:pressed {
    background-color: #BAE6FD;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#DetailHeaderCard, QFrame#ControlSection, QFrame#SettingCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 13px;
}
QFrame#SubTabBar {
    border-bottom: 1px solid #E2E8F0;
}
QFrame#KpiCard {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}
QLabel[role="kpiLabel"] {
    color: #64748B;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #0F172A;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #64748B;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #0F172A;
}
QPushButton[subTab="true"]:checked {
    color: #0284C7;
    border-bottom: 2px solid #0284C7;
}
QFrame#SettingCard:hover {
    border-color: #CBD5E1;
    background-color: #FAFCFF;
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
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QTabWidget::pane {
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    background-color: #F8FAFC;
    padding: 8px;
    margin-top: 6px;
}
QTabBar::tab {
    background-color: #FFFFFF;
    color: #475569;
    border: 1px solid #E2E8F0;
    padding: 7px 14px;
    margin-right: 6px;
    border-radius: 9px;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #0284C7;
    border-color: #0EA5E9;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0284C7;
}
QComboBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 9px;
    padding: 6px 32px 6px 12px;
    font-size: 12px;
    font-weight: 600;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #0284C7;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    selection-background-color: #E0F2FE;
    selection-color: #0369A1;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 7px;
    color: #0F172A;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: #E0F2FE;
    color: #0369A1;
}
QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 10px;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    gridline-color: #E2E8F0;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    border: none;
    padding: 7px 10px;
    font-weight: 600;
}
QMenu {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QToolTip {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px 8px;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_QSS if theme == "light" else DARK_QSS
